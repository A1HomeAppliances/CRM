"""Checks the input, sends through api_handler, writes the audit log."""
import logging
import re

from api_handler import client

log = logging.getLogger("sms")

_DIGITS = str.maketrans("۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩", "0123456789" * 2)


def normalize_phone(phone):
    """Any common form -> 09xxxxxxxxx, or None."""
    number = re.sub(r"[\s\-()]", "", str(phone).translate(_DIGITS))
    number = re.sub(r"^(\+98|0098|98)(?=9\d{9}$)", "0", number)
    if re.fullmatch(r"9\d{9}", number):
        number = "0" + number
    return number if re.fullmatch(r"09\d{9}", number) else None


def _failed(detail):
    return {"ok": False, "status": "failed", "detail": detail,
            "data": None, "result": None, "http_status": None}


def send_sms(phone, message):
    """Returns the same dict as call_api; "result" is the message id."""
    number = normalize_phone(phone)
    message = str(message).strip()
    if not number:
        return _failed("شماره موبایل نا معتبر است")
    if not message:
        return _failed("متن پیام خالی است")

    result = client.call_api("sms", "send", phone=number, message=message)
    try:                                   # logging never breaks sending
        from db import queries
        queries.log_event("SMS_" + result["status"].upper(),
                          f"phone={number} id={result['result']}", table_name="sms")
    except Exception as err:
        log.warning("sms audit skipped: %s", err)
    return result
