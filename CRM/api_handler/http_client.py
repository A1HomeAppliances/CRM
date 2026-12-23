"""Builds the request from the config and sends it (standard library only)."""
import json
import re
import urllib.error
import urllib.parse
import urllib.request

from .config import ConfigError

_VAR = re.compile(r"\{(\w+)\}")
_LOCAL = ("localhost", "127.0.0.1")


def fill(template, values):
    """Replaces {name} placeholders inside strings, lists and objects."""
    if isinstance(template, dict):
        return {k: fill(v, values) for k, v in template.items()}
    if isinstance(template, list):
        return [fill(v, values) for v in template]
    if not isinstance(template, str):
        return template

    def value(match):
        if match[1] not in values:
            raise ConfigError(f"متغیر {{{match[1]}}} مقدار ندارد")
        return str(values[match[1]])

    return _VAR.sub(value, template)


def call(settings, values, timeout):
    """Returns (http_status, response). Raises ConfigError or OSError."""
    if not settings.get("url"):
        raise ConfigError("آدرس (url) در config.json خالی است")

    # values placed inside the URL must be encoded
    url = fill(settings["url"], {
        k: urllib.parse.quote(str(v), safe="") for k, v in values.items()})
    parts = urllib.parse.urlsplit(url)
    if parts.scheme != "https" and parts.hostname not in _LOCAL:
        raise ConfigError("آدرس باید با https شروع شود")

    method = settings.get("method", "POST").upper()
    headers = fill(settings.get("headers", {}), values)
    body = fill(settings.get("body", {}), values)
    data = None

    if method == "GET":
        if body:
            url += ("&" if parts.query else "?") + urllib.parse.urlencode(body)
    elif settings.get("format", "json") == "form":
        data = urllib.parse.urlencode(body).encode()
        headers["Content-Type"] = "application/x-www-form-urlencoded"
    else:
        data = json.dumps(body, ensure_ascii=False).encode("utf-8")
        headers["Content-Type"] = "application/json; charset=utf-8"

    request = urllib.request.Request(url, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            status, raw = response.status, response.read()
    except urllib.error.HTTPError as err:
        status, raw = err.code, err.read()

    text = raw.decode("utf-8", "replace")
    try:
        return status, json.loads(text)
    except ValueError:
        return status, text


def read_field(response, path):
    """read_field(data, "return.status") or "entries.0.messageid"."""
    for key in path.split("."):
        try:
            response = response[int(key)] if isinstance(response, list) else response[key]
        except (KeyError, IndexError, TypeError, ValueError):
            return None
    return response
