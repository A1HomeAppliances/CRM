import psycopg

conn = psycopg.connect(
    host="localhost",
    port=5432,
    dbname="crm",
    user='a1',
    password="A147CRM"
)

print("[PostgreSQL]: Connected Successfully")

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
        check_status 
    ):
    with conn.cursor() as cursor:
        cursor.execute("""
            INSERT INTO customers VALUES (%s, %s, %s, %s, %s)
        """, (first_name, last_name, phone, custommer_address, birth_date))

        print("[DataBase]: customer Create Sucessfully!")

        cursor.execute("""
            INSERT INTO invoices VALUES (%s, %s, %s, %s)
        """, (invoice_date, invoice_number, total_amount, invoice_status))

        print("[DataBase]: customer invoice information created!")

        cursor.execute("""
            INSERT INTO payments VALUES (%s, %s, %s)
        """, (mount_payment, payment_date, payment_method))

        print("[DataBase]: Payment Information added!")

        cursor.execute("""
            INSERT INTO  checks VALUES (%s, %s, %s)
        """, (check_number, check_amount, check_status))

        print("[DataBase]: checks information added!")
        print("[DataBase]: Customer Create Successfully!")

def createUser(username, user_password, user_permision):
    with conn.cursor() as cursor:
        if user_permision > 0:
            cursor.execute("""
                INSERT INTO users VALUES (%s, %s, %s)
            """, (username, user_password, user_permision))
            print(f"[DataBase]: User Created!\nName:{username}\nRank:{user_permision}")