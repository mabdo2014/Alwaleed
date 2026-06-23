import sqlite3
import hashlib

new_password = hashlib.sha256("admin".encode()).hexdigest()

conn = sqlite3.connect("shop.db")
c = conn.cursor()

c.execute("UPDATE users SET password=? WHERE username='admin'", (new_password,))
conn.commit()
conn.close()

print("Admin password reset to: admin")