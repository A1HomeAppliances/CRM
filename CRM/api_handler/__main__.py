"""Quick test from the project root:  python -m api_handler 09123456789 "سلام" """
import logging
import sys

from .sms import send_sms

logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")

if len(sys.argv) != 3:
    sys.exit('python -m api_handler 09123456789 "متن پیام"')
print(send_sms(sys.argv[1], sys.argv[2]))
