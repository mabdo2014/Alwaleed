import sqlite3

# اسم قاعدة البيانات
DB_FILE = "shop.db"

# الاتصال بقاعدة البيانات
conn = sqlite3.connect(DB_FILE)
cur = conn.cursor()

# محاولة إضافة العمود الجديد
try:
    cur.execute("ALTER TABLE invoices ADD COLUMN status TEXT DEFAULT 'paid';")
    print("✅ تم إضافة العمود 'status' بنجاح")
except sqlite3.OperationalError as e:
    print("⚠️ خطأ: ربما العمود موجود بالفعل")
    print(e)

# حفظ التغييرات وإغلاق الاتصال
conn.commit()
conn.close()
