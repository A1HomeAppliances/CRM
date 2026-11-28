import psycopg

conn = psycopg.connect(
    host="localhost",
    port=5432,
    dbname="crm",
    user='a1',
    password="A147CRM"
)

print("[PostgreSQL]: Connected Successfully")