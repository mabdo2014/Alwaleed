import sqlite3

conn = sqlite3.connect("shop.db")
c = conn.cursor()

# 1. إنشاء جدول جديد بدون quantity
c.execute("""
CREATE TABLE products_new (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    sku TEXT UNIQUE,
    name TEXT,
    price REAL,
    category TEXT
)
""")

# 2. نقل البيانات (بدون quantity)
c.execute("""
INSERT INTO products_new (id, sku, name, price, category)
SELECT id, sku, name, price, category
FROM products
""")

# 3. حذف الجدول القديم
c.execute("DROP TABLE products")

# 4. إعادة تسمية الجدول الجديد
c.execute("ALTER TABLE products_new RENAME TO products")

conn.commit()
conn.close()

print("Products table updated successfully (quantity removed)")