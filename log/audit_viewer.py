"""Audit log viewer: filters, record history, readable text.

Use these only on an ADMIN screen. Adjust ADMIN_PERMISSION to your own
permission numbers (user_permision in the users table).
"""
from psycopg.rows import dict_row # pyright: ignore[reportMissingImports]

# If your DB module has another name/path, change only this line:
from queries import conn # pyright: ignore[reportMissingImports]

ADMIN_PERMISSION = 1   # users with permission >= this number may view logs
MAX_LIMIT = 1000


def can_view_logs(permission):
    return permission is not None and permission >= ADMIN_PERMISSION


def get_logs(user=None, table=None, action=None,
             date_from=None, date_to=None, limit=100, offset=0):
    """Newest first. Every filter is optional.
    date_from / date_to: datetime.date or 'YYYY-MM-DD' (date_to is inclusive)."""
    where, params = [], []

    if user:
        where.append("actor_name = %s")
        params.append(user)
    if table:
        where.append("table_name = %s")
        params.append(table)
    if action:
        where.append("action = %s")
        params.append(action.upper())
    if date_from:
        where.append("created_at >= %s::date")
        params.append(date_from)
    if date_to:
        where.append("created_at < (%s::date + INTERVAL '1 day')")
        params.append(date_to)

    sql = "SELECT * FROM audit_log"
    if where:
        sql += " WHERE " + " AND ".join(where)
    sql += " ORDER BY audit_id DESC LIMIT %s OFFSET %s"
    params += [min(int(limit), MAX_LIMIT), max(int(offset), 0)]

    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute(sql, params)
        return cur.fetchall()


def get_record_history(table, record_id):
    """Everything that ever happened to one record, oldest first."""
    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute(
            "SELECT * FROM audit_log WHERE table_name = %s AND record_id = %s "
            "ORDER BY audit_id",
            (table, str(record_id)),
        )
        return cur.fetchall()


def describe(row):
    """One readable line for a log row."""
    when = row["created_at"].astimezone().strftime("%Y-%m-%d %H:%M:%S")
    who = row["actor_name"] or "-"
    line = f'{when} | {who} | {row["action"]} {row["table_name"]}'
    if row["record_id"]:
        line += f' #{row["record_id"]}'

    if row["action"] == "UPDATE" and row["changed_fields"]:
        parts = []
        for f in row["changed_fields"]:
            if f == "user_password":
                parts.append("user_password: (changed)")
            else:
                old = (row["old_values"] or {}).get(f)
                new = (row["new_values"] or {}).get(f)
                parts.append(f"{f}: {old} -> {new}")
        line += " | " + "; ".join(parts)
    elif row.get("note"):
        line += " | " + row["note"]
    return line


if __name__ == "__main__":
    # Quick look at the last 20 events:  python audit_viewer.py
    for r in get_logs(limit=20):
        print(describe(r))
