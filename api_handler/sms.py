"""send_sms() is the only function the rest of the CRM needs."""
import http.client
import logging
import re

from .config import ConfigError, load_provider
from .http_client import call, read_field

log = logging.getLogger("sms")

_DIGITS = str.maketrans("۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩", "0123456789" * 2)


def normalize_phone(phone):
    """Any common form -> 09xxxxxxxxx, or None."""
    number = re.sub(r"[\s\-()]", "", str(phone).translate(_DIGITS))
    number = re.sub(r"^(\+98|0098|98)(?=9\d{9}$)", "0", number)
    if re.fullmatch(r"9\d{9}", number):
        number = "0" + number
    return number if re.fullmatch(r"09\d{9}", number) else None


def _result(status, detail="", message_id=None, provider=None):
    return {"ok": status in ("sent", "test"), "status": status,
            "detail": detail, "message_id": message_id, "provider": provider}


def _audit(result, phone):
    """Writes to the CRM audit log. Never breaks sending."""
    try:
        from db import queries
        queries.log_event(
            "SMS_" + result["status"].upper(),
            f"phone={phone} provider={result['provider']} id={result['message_id']}",
            table_name="sms",
        )
    except Exception as err:                       # no database yet, etc.
        log.warning("sms audit skipped: %s", err)


def send_sms(phone, message, provider=None, **extra):
    """Returns {"ok", "status", "detail", "message_id", "provider"}.

    status: sent / failed / unknown (no answer: it MAY have been sent) / test
    extra:  more placeholders for config.json, e.g. code="1234"
    """
    number = normalize_phone(phone)
    message = str(message).strip()
    if not number:
        return _result("failed", "شماره موبایل نامعتبر است")
    if not message:
        return _result("failed", "متن پیام خالی است")

    name = None
    try:
        name, settings, timeout = load_provider(provider)
        if settings.get("type") == "test":
            log.info("[TEST SMS] %s: %s", number, message)
            result = _result("test", "پیام واقعی ارسال نشد (حالت تست)", provider=name)
        else:
            values = {"api_key": settings.get("api_key", ""),
                      "sender": settings.get("sender", ""),
                      **extra, "phone": number, "message": message}
            code, response = call(settings, values, timeout)

            rule = settings.get("success") or {}
            ok = 200 <= code < 300
            if ok and rule.get("field"):
                ok = str(read_field(response, rule["field"])) == str(rule.get("equals"))

            message_id = None
            if ok and settings.get("message_id_field"):
                message_id = read_field(response, settings["message_id_field"])
            result = _result(
                "sent" if ok else "failed",
                "" if ok else f"HTTP {code}: {str(response)[:300]}",
                message_id, name)
    except ConfigError as err:
        result = _result("failed", str(err), provider=name)
    except (OSError, http.client.HTTPException) as err:
        # No automatic retry: the customer could get the same SMS twice.
        result = _result("unknown", f"ارتباط برقرار نشد: {type(err).__name__}", provider=name)
    except (ValueError, TypeError, AttributeError):
        result = _result("failed", "تنظیمات این سرویس در config.json اشتباه است", provider=name)

    _audit(result, number)
    return result
