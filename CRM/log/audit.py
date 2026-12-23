import logging
from db import queries as Query
from psycopg.types.json import Jsonb # pyright: ignore[reportMissingImports]

log = logging.getLogger("audit")

def record_action(user, action, target, details=None, record_id=None):
    try:
        with Query.conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO audit_log
                    (actor_name, action, table_name, record_id, new_values)
                VALUES (%s, %s, %s, %s, %s)
                """,
                (str(user), action, target,
                 None if record_id is None else str(record_id),
                 Jsonb(details) if details else None),
            )
    except Exception as err:
        log.error("audit error: %s", err)