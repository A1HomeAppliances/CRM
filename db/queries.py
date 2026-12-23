import logging
import os
from contextlib import contextmanager

import bcrypt # pyright: ignore[reportMissingImports]
import psycopg # pyright: ignore[reportMissingImports]

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
log = logging.getLogger("crm")

# ---------------------------------------------------------------
# Connection
# Put the real password in an environment variable, not in code:
#   Windows (cmd):  setx CRM_DB_PASSWORD "your-new-password"
#   Linux / Mac:    export CRM_DB_PASSWORD="your-new-password"
# ---------------------------------------------------------------
DB_CONFIG = dict(
    host=os.environ.get("CRM_DB_HOST", "localhost"),
    port=int(os.environ.get("CRM_DB_PORT", "5432")),
    dbname=os.environ.get("CRM_DB_NAME", "a1crm"),
    user=os.environ.get("CRM_DB_USER", "a1"),
    password=os.environ.get("CRM_DB_PASSWORD", "Change_me"),
)

# autocommit=True: every write below runs inside its own explicit transaction
conn = psycopg.connect(**DB_CONFIG, autocommit=True)
log.info("[PostgreSQL]: Connected Successfully")


# ---------------------------------------------------------------
# Who is using the app right now (the audit log records this)
# Call set_current_user() right after a successful login.
# Note: this is one global user, fine for a desktop app. In a web
# server with many users at once, pass the user per request instead.
# ---------------------------------------------------------------
_actor = {"id": None, "name": None}


def set_current_user(user_id, username):
    _actor["id"] = user_id
    _actor["name"] = username


def clear_current_user():
    _actor["id"] = None
    _actor["name"] = None


@contextmanager
def _tx():
    """One transaction: commits on success, rolls back on any error.
    Also tells PostgreSQL who the app user is, so triggers can log it."""
    with conn.transaction():
        with conn.cursor() as cur:
            cur.execute(
                "SELECT set_config('app.user_id', %s, true), "
                "set_config('app.user_name', %s, true)",
                (str(_actor["id"] or ""), _actor["name"] or ""),
            )
            yield cur


def log_event(action, note=None, table_name="auth"):
    """Manual audit entry (login, logout, export, ...)."""
    try:
        with conn.cursor() as cur:
            cur.execute(
                "INSERT INTO audit_log (actor_id, actor_name, action, table_name, note) "
                "VALUES (%s, %s, %s, %s, %s)",
                (_actor["id"], _actor["name"], action, table_name, note),
            )
    except psycopg.Error as err:
        log.error("audit log error: %s", err)


# ---------------------------------------------------------------
# Passwords (bcrypt)   pip install bcrypt
# ---------------------------------------------------------------
def _hash_password(password):
    return bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")


def _check_password(password, hashed):
    try:
        return bcrypt.checkpw(password.encode("utf-8"), hashed.encode("utf-8"))
    except ValueError:
        return False


# ---------------------------------------------------------------
# Customers
# ---------------------------------------------------------------
def createCustomer(
    first_name,
    last_name,
    phone,
    custommer_address,
    birth_date,
    invoice_date,
    invoice_number,
    total_amount,
    invoice_status,
    mount_payment,
    payment_date,
    payment_method,
    check_number,
    check_amount,
    check_status,
):
    """Creates customer + invoice + payment + check in ONE transaction.
    Returns the new customer_id, or None if something is wrong."""
    phone = str(phone)
    valid = (
        total_amount > 0
        and len(phone) == 11
        and invoice_number > 0
        and mount_payment > 0
        and check_amount > 0
        and check_number > 0
    )
    if not valid:
        log.warning("[python]: invalid amount/phone/number, customer was not created")
        return None

    try:
        with _tx() as cur:
            cur.execute(
                """
                INSERT INTO customers (first_name, last_name, phone, customer_address, birth_date)
                VALUES (%s, %s, %s, %s, %s)
                RETURNING customer_id
                """,
                (first_name, last_name, phone, custommer_address, birth_date),
            )
            customer_id = cur.fetchone()[0]

            cur.execute(
                """
                INSERT INTO invoices
                    (invoice_number, customer_id, invoice_date, invoice_amount, total_amount, invoice_status)
                VALUES (%s, %s, %s, %s, %s, %s)
                RETURNING invoice_id
                """,
                (invoice_number, customer_id, invoice_date, total_amount, total_amount, invoice_status),
            )
            invoice_id = cur.fetchone()[0]

            cur.execute(
                """
                INSERT INTO payments (invoice_id, mount_payment, payment_date, payment_method)
                VALUES (%s, %s, %s, %s)
                """,
                (invoice_id, mount_payment, payment_date, payment_method),
            )

            cur.execute(
                """
                INSERT INTO checks (invoice_id, check_number, check_amount, check_status)
                VALUES (%s, %s, %s, %s)
                """,
                (invoice_id, check_number, check_amount, check_status),
            )

        log.info("[DataBase]: Customer %s created successfully", customer_id)
        return customer_id
    except psycopg.Error as err:
        log.error("ERROR: %s", err)
        return None


def updateCustomerINFO(customer_ID, first_name, last_name, phone, customer_addres, birth_date):
    if not customer_ID:
        return False
    try:
        with _tx() as cur:
            cur.execute(
                """
                UPDATE customers
                SET first_name = %s, last_name = %s, phone = %s,
                    customer_address = %s, birth_date = %s
                WHERE customer_id = %s
                """,
                (first_name, last_name, phone, customer_addres, birth_date, customer_ID),
            )
            return cur.rowcount > 0
    except psycopg.Error as err:
        log.error("UPDATE ERROR: %s", err)
        return False


def selectUser(customer):
    """Returns (customer_id, first_name, last_name), 1 if not found, False if no id."""
    if not customer:
        return False
    with conn.cursor() as cur:
        cur.execute(
            "SELECT customer_id, first_name, last_name FROM customers WHERE customer_id = %s",
            (customer,),
        )
        result = cur.fetchone()
        return 1 if result is None else result


def TotalInvoiceAmount(customer_id):
    """Sum of all invoice amounts for a customer."""
    if not customer_id:
        return 0
    with conn.cursor() as cur:
        cur.execute(
            "SELECT COALESCE(SUM(invoice_amount), 0) FROM invoices WHERE customer_id = %s",
            (customer_id,),
        )
        return cur.fetchone()[0]


# ---------------------------------------------------------------
# Users
# ---------------------------------------------------------------
def createUser(username, user_password, user_permision):
    """Returns the new user_id, or None."""
    if user_permision <= 0 or not username or not user_password:
        return None
    try:
        with _tx() as cur:
            cur.execute(
                """
                INSERT INTO users (username, user_password, user_permision)
                VALUES (%s, %s, %s)
                RETURNING user_id
                """,
                (username, _hash_password(user_password), user_permision),
            )
            user_id = cur.fetchone()[0]
        log.info("[DataBase]: User created. Name: %s, Rank: %s", username, user_permision)
        return user_id
    except psycopg.Error as err:
        log.error("INSERT ERROR: %s", err)
        return None


def updateUserINFO(user_id, username, user_password, user_permision):
    """If user_password is empty/None, the old password is kept."""
    if not user_id:
        return False
    try:
        with _tx() as cur:
            if user_password:
                cur.execute(
                    """
                    UPDATE users
                    SET username = %s, user_password = %s, user_permision = %s
                    WHERE user_id = %s
                    """,
                    (username, _hash_password(user_password), user_permision, user_id),
                )
            else:
                cur.execute(
                    """
                    UPDATE users
                    SET username = %s, user_permision = %s
                    WHERE user_id = %s
                    """,
                    (username, user_permision, user_id),
                )
            return cur.rowcount > 0
    except psycopg.Error as err:
        log.error("UPDATE ERROR: %s", err)
        return False


def checkLogin(username, password):
    """Returns {'user_id', 'username', 'permission'} on success, otherwise None.
    Success and failure are both written to the audit log."""
    if not username or not password:
        return None
    with conn.cursor() as cur:
        cur.execute(
            "SELECT user_id, user_password, user_permision FROM users WHERE username = %s",
            (username,),
        )
        row = cur.fetchone()

    if row and _check_password(password, row[1]):
        set_current_user(row[0], username)
        log_event("LOGIN", "login ok")
        return {"user_id": row[0], "username": username, "permission": row[2]}

    clear_current_user()
    log_event("LOGIN_FAILED", f"username={username}")
    return None


def logout():
    log_event("LOGOUT")
    clear_current_user()
