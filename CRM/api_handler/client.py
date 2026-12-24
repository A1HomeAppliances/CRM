"""call_api() is the only function other folders need."""
import http.client

from .config import ConfigError, load_endpoint
from .http_client import call, read_field


def _result(status, detail="", data=None, result=None, http_status=None):
    return {"ok": status in ("success", "test"), "status": status,
            "detail": detail, "data": data, "result": result,
            "http_status": http_status}


def call_api(api, endpoint, /, **values):
    """call_api("sms", "send", phone="09...", message="...")

    status: success / failed / unknown (no answer: it MAY have been done) / test
    data:   the whole response.   result: the field named by "result_field"
    """
    try:
        settings, target, timeout = load_endpoint(api, endpoint)
        if settings.get("test"):
            return _result("test", "حالت تست: درخواستی ارسال نشد")

        base = settings.get("base_url", "").rstrip("/")
        if not base:
            raise ConfigError(f"base_url برای «{api}» خالی است")
        path = target.get("path", "")
        request = {
            "url": base + ("/" + path.lstrip("/") if path else ""),
            "method": target.get("method", "POST"),
            "format": target.get("format", "json"),
            "headers": {**settings.get("headers", {}), **target.get("headers", {})},
            "body": target.get("body", {}),
        }
        variables = {**settings.get("vars", {}),
                     "api_key": settings.get("api_key", ""), **values}
        code, data = call(request, variables, timeout)

        rule = target.get("success") or {}
        ok = 200 <= code < 300
        if ok and rule.get("field"):
            ok = str(read_field(data, rule["field"])) == str(rule.get("equals"))

        field = target.get("result_field")
        return _result(
            "success" if ok else "failed",
            "" if ok else f"HTTP {code}: {str(data)[:300]}",
            data, read_field(data, field) if ok and field else None, code)
    except ConfigError as err:
        return _result("failed", str(err))
    except (OSError, http.client.HTTPException) as err:
        # No automatic retry: the action could happen twice.
        return _result("unknown", f"ارتباط برقرار نشد: {type(err).__name__}")
    except (ValueError, TypeError, AttributeError):
        return _result("failed", f"تنظیمات «{api}.{endpoint}» در config.json اشتباه است")
