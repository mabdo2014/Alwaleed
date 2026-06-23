import sqlite3
import mysql.connector

# ---------- إعدادات الاتصال ----------
SQLITE_DB = "shop.db"

MYSQL_CONFIG = {
    "host": "localhost",
    "user": "root",
    "password": "admin",  # عدلها
    "database": "shop_system"
}

# ---------- الاتصال ----------
sqlite_conn = sqlite3.connect(SQLITE_DB)
sqlite_conn.row_factory = sqlite3.Row
sqlite_cur = sqlite_conn.cursor()

mysql_conn = mysql.connector.connect(**MYSQL_CONFIG)
mysql_cur = mysql_conn.cursor(dictionary=True)

# ---------- الجداول ----------
tables = [
    "users",
    "products",
    "invoices",
    "invoice_items",
    "reset_tokens"
]

# ---------- نقل البيانات ----------
for table in tables:
    print(f"🔄 نقل جدول: {table}")

    sqlite_cur.execute(f"SELECT * FROM {table}")
    rows = sqlite_cur.fetchall()

    if not rows:
        print(f"⚠️ الجدول {table} فارغ.")
        continue

    columns = rows[0].keys()
    col_str = ", ".join(columns)
    placeholders = ", ".join(["%s"] * len(columns))
    insert_sql = f"INSERT INTO {table} ({col_str}) VALUES ({placeholders})"

    for row in rows:
        values = tuple(row[col] for col in columns)
        mysql_cur.execute(insert_sql, values)

    mysql_conn.commit()
    print(f"✅ تم نقل {len(rows)} سجل إلى {table}")

# ---------- إغلاق ----------
sqlite_conn.close()
mysql_conn.close()

print("\n🎉 تمت عملية النقل بنجاح!")
