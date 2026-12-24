"""Reads config.json on every call, so editing it needs no restart."""
import json
from pathlib import Path

CONFIG_FILE = Path(__file__).with_name("config.json")


class ConfigError(Exception):
    pass


def load_endpoint(api, endpoint):
    """Returns (api_settings, endpoint_settings, timeout)."""
    try:
        data = json.loads(CONFIG_FILE.read_text(encoding="utf-8-sig"))
        settings = data["apis"][api]
        return settings, settings["endpoints"][endpoint], data.get("timeout", 15)
    except FileNotFoundError:
        raise ConfigError("فایل config.json پیدا نشد")
    except json.JSONDecodeError as err:
        raise ConfigError(f"config.json خط {err.lineno} اشتباه است")
    except (KeyError, TypeError):
        raise ConfigError(f"«{api}.{endpoint}» در config.json تعریف نشده")
