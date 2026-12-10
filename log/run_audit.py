"""Smoke test. Run ONLY on your local / test database:   python test_audit.py

It creates a test user and a test customer, edits the customer and checks that
the audit log recorded everything correctly. Audit rows can't be deleted,
so the test data stays in the test database. That is normal.
"""
import sys
import time
from datetime import date

import queries as db # pyright: ignore[reportMissingImports]
from audit_viewer import get_logs, get_record_history

results = []


def check(name, ok):
    print(("PASS  " if ok else "FAIL  ") + name)
    results.append(bool(ok))


def main():
    n = int(time.time())
    username = f"test_{n}"
    password = "Test1234!"

    uid = db.createUser(username, password, 1)
    check("create user", uid is not None)

    check("login with right password", db.checkLogin(username, password) is not None)
    check("login with wrong password is rejected", db.checkLogin(username, "wrong") is None)
    db.checkLogin(username, password)   # the failed attempt cleared the current user

    cid = db.createCustomer(
        "Test", "Customer", "09120000000", "Tehran", date(1990, 1, 1),
        date.today(), n, 1000000, "open",
        500000, date.today(), "cash",
        n, 500000, "pending",
    )
    check("create customer", cid is not None)

    updated = db.updateCustomerINFO(
        cid, "Test2", "Customer", "09120000001", "Tehran 2", date(1990, 1, 2)
    )
    check("update customer", updated)

    hist = get_record_history("customers", cid)
    check("audit has INSERT then UPDATE for the customer",
          [h["action"] for h in hist] == ["INSERT", "UPDATE"])
    check("audit recorded who did it", all(h["actor_name"] == username for h in hist))
    check("audit recorded changed fields",
          bool(hist) and "first_name" in (hist[-1]["changed_fields"] or []))

    uhist = get_record_history("users", uid)
    text = " ".join(str(h["old_values"]) + str(h["new_values"]) for h in uhist)
    check("password / hash never appears in audit", "user_password" not in text and "$2b$" not in text)

    check("LOGIN and LOGIN_FAILED are logged",
          len(get_logs(user=username, action="LOGIN")) >= 1
          and len(get_logs(action="LOGIN_FAILED", limit=5)) >= 1)

    print()
    print("ALL GOOD" if all(results) else "SOMETHING FAILED, send me the FAIL lines")
    sys.exit(0 if all(results) else 1)


if __name__ == "__main__":
    main()
