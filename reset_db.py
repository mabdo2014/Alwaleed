import os

# تحقق إذا كان الملف موجودًا، ثم أعد تسميته
if os.path.exists("motor_motor_shop.db"):
    os.rename("motor_motor_shop.db", "shop_old.db")
    print("تمت إعادة تسمية قاعدة البيانات القديمة إلى shop_old.db")
else:
    print("لا يوجد قاعدة بيانات باسم motor_motor_shop.db")

# إنشاء قاعدة جديدة بنفس الاسم
import sqlite3

conn = sqlite3.connect("motor_motor_shop.db")
conn.execute("PRAGMA journal_mode=WAL;")
cursor = conn.cursor()

cursor.execute('''CREATE TABLE IF NOT EXISTS products (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    sku TEXT UNIQUE,
    name TEXT,
    category TEXT,
    price REAL,
    quantity INTEGER
)''')
cursor.execute('''CREATE TABLE IF NOT EXISTS invoices (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    date TEXT,
    total REAL
)''')
cursor.execute('''CREATE TABLE IF NOT EXISTS invoice_items (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    invoice_id INTEGER,
    product_id INTEGER,
    quantity INTEGER,
    price REAL,
    total REAL,
    FOREIGN KEY(invoice_id) REFERENCES invoices(id),
    FOREIGN KEY(product_id) REFERENCES products(id)
)''')

conn.commit()
conn.close()
print("تم إنشاء قاعدة البيانات الجديدة motor_motor_shop.db بنجاح")
