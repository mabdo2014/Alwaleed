from flask import Flask, render_template, request, redirect, session, url_for, flash
import sqlite3
import hashlib
import json
from functools import wraps
from openpyxl import load_workbook
from datetime import datetime
from flask import jsonify

app = Flask(__name__)
app.secret_key = "change-this-secret"

SHOP_NAME = "الوليد لبيع وصيانة الدراجات النارية وقطع غيارها"
DB_FILE = "shop.db"

# -------------------- الترجمات --------------------
with open("translations/ar.json", encoding="utf-8") as f:
    ar = json.load(f)
with open("translations/en.json", encoding="utf-8") as f:
    en = json.load(f)

translations = {"ar": ar, "en": en}

def t(key, lang="ar"):
    return translations.get(lang, translations["ar"]).get(key, key)

def get_lang():
    return request.args.get("lang", session.get("lang", "ar"))

def set_lang(lang):
    session["lang"] = lang


# -------------------- قاعدة البيانات --------------------
def get_db():
    conn = sqlite3.connect(DB_FILE, timeout=10, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    conn = get_db()
    c = conn.cursor()

    c.execute("""CREATE TABLE IF NOT EXISTS users (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        username TEXT UNIQUE,
        password TEXT,
        role TEXT
    )""")

    c.execute("""CREATE TABLE IF NOT EXISTS products (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        sku TEXT UNIQUE,
        name TEXT,
        category TEXT,
        price REAL,
        status TEXT DEFAULT 'active'
    )""")

    c.execute("""CREATE TABLE IF NOT EXISTS stock (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        sku TEXT UNIQUE,
        quantity INTEGER DEFAULT 0,
        min_qty INTEGER DEFAULT 0
    )""")

    c.execute("""CREATE TABLE IF NOT EXISTS invoices (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        date TEXT,
        total REAL,
        status TEXT DEFAULT 'paid'
    )""")

    c.execute("""CREATE TABLE IF NOT EXISTS invoice_items (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        invoice_id INTEGER,
        product_id INTEGER,
        quantity INTEGER,
        price REAL,
        total REAL
    )""")

    c.execute("""
        CREATE TABLE IF NOT EXISTS purchases (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            supplier TEXT,
            sku TEXT,
            product_name TEXT,
            quantity INTEGER,
            cost REAL,
            total REAL,
            date TEXT
        )
    """)

    c.execute("""
        CREATE TABLE IF NOT EXISTS expenses (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            description TEXT,
            amount REAL,
            date TEXT
        )
    """)

    # تحديث expenses القديم
    try:
        c.execute("ALTER TABLE expenses ADD COLUMN description TEXT")
    except sqlite3.OperationalError:
        pass

    # تحديث purchases القديم
    for sql in [
        "ALTER TABLE purchases ADD COLUMN sku TEXT",
        "ALTER TABLE purchases ADD COLUMN product_name TEXT",
        "ALTER TABLE purchases ADD COLUMN quantity INTEGER",
        "ALTER TABLE purchases ADD COLUMN cost REAL",
        "ALTER TABLE purchases ADD COLUMN total REAL",
        "ALTER TABLE purchases ADD COLUMN date TEXT"
    ]:
        try:
            c.execute(sql)
        except sqlite3.OperationalError:
            pass

    c.execute("SELECT * FROM users WHERE username='admin'")
    if not c.fetchone():
        pwd = hashlib.sha256("admin".encode()).hexdigest()
        c.execute(
            "INSERT INTO users (username,password,role) VALUES (?,?,?)",
            ("admin", pwd, "admin")
        )

    conn.commit()
    conn.close()

init_db()


# -------------------- صلاحيات --------------------
def login_required(role=None):
    def wrapper(fn):
        @wraps(fn)
        def decorated(*args, **kwargs):
            if "user_id" not in session:
                return redirect(url_for("login"))
            if role and session.get("role") != role:
                flash("غير مصرح بالدخول")
                return redirect(url_for("pos"))
            return fn(*args, **kwargs)
        return decorated
    return wrapper


# -------------------- تسجيل الدخول --------------------
@app.route("/login", methods=["GET","POST"])
def login():
    if request.method == "POST":
        username = request.form["username"]
        password = hashlib.sha256(request.form["password"].encode()).hexdigest()

        conn = get_db()
        c = conn.cursor()
        c.execute("SELECT * FROM users WHERE username=? AND password=?",
                  (username, password))
        user = c.fetchone()
        conn.close()

        if user:
            session["user_id"] = user["id"]
            session["username"] = user["username"]
            session["role"] = user["role"]
            return redirect(url_for("dashboard" if user["role"] == "admin" else "pos"))

        flash("بيانات الدخول غير صحيحة")

    return render_template("login.html")


@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("login"))


# -------------------- Dashboard --------------------
@app.route("/")
@login_required("admin")
def dashboard():
    lang = get_lang()

    conn = get_db()
    c = conn.cursor()

    # عدد المنتجات
    c.execute("SELECT COUNT(*) FROM products")
    total_products = c.fetchone()[0]

    # المنتجات منخفضة المخزون
    c.execute("""
        SELECT COUNT(*)
        FROM stock
        WHERE quantity <= min_qty
    """)
    low_stock = c.fetchone()[0]

    # مبيعات اليوم
    c.execute("""
        SELECT IFNULL(SUM(total),0)
        FROM invoices
        WHERE date(date)=date('now')
        AND status='paid'
    """)
    today_sales = c.fetchone()[0]

    # إجمالي المصروفات
    c.execute("""
        SELECT IFNULL(SUM(amount),0)
        FROM expenses
    """)
    total_expenses = c.fetchone()[0]

    # الأرباح التقريبية
    profit = today_sales - total_expenses

    # آخر 5 فواتير
    c.execute("""
        SELECT id,date,total
        FROM invoices
        ORDER BY id DESC
        LIMIT 5
    """)
    recent_sales = c.fetchall()

    conn.close()

    return render_template(
        "dashboard.html",
        shop_name=SHOP_NAME,
        lang=lang,
        t=lambda k: t(k, lang),

        total_products=total_products,
        low_stock=low_stock,
        today_sales=today_sales,
        profit=profit,
        recent_sales=recent_sales
    )

# -------------------- POS --------------------
@app.route("/pos", methods=["GET","POST"])
@login_required()
def pos():
    lang = get_lang()
    set_lang(lang)

    conn = get_db()
    c = conn.cursor()

    product = None

    if request.method == "POST":
        q = request.form["query"]

        c.execute("""
            SELECT
                p.*,
                IFNULL(s.quantity, 0) AS quantity
            FROM products p
            LEFT JOIN stock s
                ON p.sku = s.sku
            WHERE p.sku = ?
               OR p.name LIKE ?
        """, (
            q,
            f"%{q}%"
        ))

        product = c.fetchone()

    conn.close()

    cart_items = session.get("cart", [])
    cart_total = sum(i["total"] for i in cart_items)

    return render_template(
        "pos.html",
        product=product,
        cart_items=cart_items,
        cart_total=cart_total,
        shop_name=SHOP_NAME,
        lang=lang,
        t=lambda k: t(k, lang)
    )

# -------------------- إضافة للسلة --------------------
@app.route("/pos/add/<int:pid>", methods=["POST"])
@login_required()
def pos_add_to_cart(pid):
    quantity = int(request.form.get("quantity", 1))

    conn = get_db()
    c = conn.cursor()
    c.execute("SELECT * FROM products WHERE id=?", (pid,))
    product = c.fetchone()
    conn.close()

    if not product:
        flash("المنتج غير موجود")
        return redirect(url_for("pos"))

    cart = session.get("cart", [])

    for item in cart:
        if item["id"] == pid:
            item["quantity"] += quantity
            item["total"] = item["quantity"] * item["price"]
            break
    else:
        cart.append({
            "id": pid,
    "sku": product["sku"],
    "name": product["name"],
    "price": product["price"],
    "quantity": quantity,
    "total": product["price"] * quantity
        })

    session["cart"] = cart
    return redirect(url_for("pos"))


# -------------------- حذف من السلة --------------------
@app.route("/pos/remove/<int:pid>", methods=["POST"])
@login_required()
def pos_remove_from_cart(pid):
    cart = session.get("cart", [])
    session["cart"] = [i for i in cart if i["id"] != pid]
    return redirect(url_for("pos"))


# -------------------- Products --------------------
@app.route("/products")
@login_required()
def products():

    search = request.args.get("search", "").strip()

    conn = get_db()
    c = conn.cursor()

    if search:
        c.execute("""
            SELECT *
            FROM products
            WHERE sku LIKE ?
               OR name LIKE ?
               OR category LIKE ?
            ORDER BY name
        """, (
            f"%{search}%",
            f"%{search}%",
            f"%{search}%"
        ))
    else:
        c.execute("""
            SELECT *
            FROM products
            ORDER BY name
        """)

    data = c.fetchall()
    conn.close()

    return render_template(
        "products.html",
        products=data,
        search=search,
        shop_name=SHOP_NAME,
        lang=get_lang(),
        t=lambda k: t(k, get_lang())
    )


# -------------------- إضافة منتج --------------------
@app.route("/products/add", methods=["GET","POST"])
@login_required("admin")
def add_product():
    lang = get_lang()
    set_lang(lang)

    if request.method == "POST":
        sku = request.form["sku"]
        name = request.form["name"]
        category = request.form["category"]
        price = float(request.form["price"])
        quantity = int(request.form.get("quantity", 0))

        conn = get_db()
        c = conn.cursor()

        try:
            # إدخال المنتج
            c.execute("""
                INSERT INTO products (sku, name, category, price, status)
                VALUES (?, ?, ?, ?, ?)
            """, (sku, name, category, price, "active"))

            # إدخال المخزون باستخدام SKU مباشرة
            c.execute("""
                INSERT INTO stock (sku, quantity, min_qty)
                VALUES (?, ?, ?)
            """, (sku, quantity, 0))

            conn.commit()
            flash("تمت الإضافة بنجاح")

        except sqlite3.IntegrityError:
            flash("SKU موجود مسبقاً")

        conn.close()
        return redirect(url_for("products"))

    return render_template(
        "add_product.html",
        shop_name=SHOP_NAME,
        lang=lang,
        t=lambda k: t(k, lang)
    )

# -------------------- تعديل منتج --------------------
@app.route("/products/edit/<int:pid>", methods=["GET","POST"])
@login_required("admin")
def edit_product(pid):
    conn = get_db()
    c = conn.cursor()

    c.execute("SELECT * FROM products WHERE id=?", (pid,))
    product = c.fetchone()

    if request.method == "POST":
        name = request.form["name"]
        category = request.form["category"]
        price = float(request.form["price"])

        c.execute("""UPDATE products
                     SET name=?, category=?, price=?
                     WHERE id=?""",
                  (name, category, price, pid))

        conn.commit()
        conn.close()

        return redirect(url_for("products"))

    conn.close()
    return render_template("edit_product.html",
                           product=product,
                           shop_name=SHOP_NAME,
                           lang=get_lang(),
                           t=lambda k: t(k, get_lang()))


# -------------------- حذف منتج --------------------
@app.route("/products/delete/<int:pid>", methods=["POST"])
@login_required("admin")
def delete_product(pid):
    conn = get_db()
    c = conn.cursor()
    c.execute("DELETE FROM products WHERE id=?", (pid,))
    conn.commit()
    conn.close()
    return redirect(url_for("products"))


# -------------------- Import Excel --------------------
# -------------------- Import Excel --------------------
@app.route("/products/import", methods=["POST"])
@login_required("admin")
def import_excel():
    file = request.files.get("file")

    if not file:
        flash("لم يتم اختيار ملف")
        return redirect(url_for("products"))

    wb = load_workbook(file)
    sheet = wb.active

    conn = get_db()
    c = conn.cursor()

    for row in sheet.iter_rows(min_row=2, values_only=True):

        sku, name, category, price, quantity = row

        if not sku or not name:
            continue

        # البحث عن المنتج عبر SKU
        c.execute("SELECT * FROM products WHERE sku=?", (sku,))
        existing = c.fetchone()

        # إذا المنتج موجود
        if existing:

            # البحث بالمخزون عبر SKU
            c.execute("SELECT * FROM stock WHERE sku=?", (sku,))
            stock = c.fetchone()

            if stock:

                new_qty = stock["quantity"] + int(quantity)

                c.execute("""
                    UPDATE stock
                    SET quantity=?
                    WHERE sku=?
                """, (new_qty, sku))

            else:

                c.execute("""
                    INSERT INTO stock (sku, quantity, min_qty)
                    VALUES (?, ?, ?)
                """, (sku, quantity, 0))

        # إذا المنتج غير موجود
        else:

            c.execute("""
                INSERT INTO products
                (sku, name, category, price, status)
                VALUES (?, ?, ?, ?, ?)
            """, (sku, name, category, price, "active"))

            c.execute("""
                INSERT INTO stock (sku, quantity, min_qty)
                VALUES (?, ?, ?)
            """, (sku, quantity, 0))

    conn.commit()
    conn.close()

    flash("تم استيراد المنتجات بنجاح")

    return redirect(url_for("products"))

# -------------------- Checkout --------------------
# -------------------- SALES (FIXED) --------------------
@app.route("/sales", methods=["GET", "POST"])
@login_required("admin")
def sales():
    conn = get_db()
    c = conn.cursor()

    sales = []

    if request.method == "POST":
        start_date = request.form.get("start_date")
        end_date = request.form.get("end_date")

        c.execute("""
            SELECT 
                i.id AS invoice_id,
                i.date,
                i.status,
                p.name AS product_name,
                ii.quantity,
                ii.price,
                ii.total
            FROM invoices i
            JOIN invoice_items ii ON i.id = ii.invoice_id
            JOIN products p ON ii.product_id = p.id
            WHERE date(i.date) BETWEEN ? AND ?
            ORDER BY i.date DESC
        """, (start_date, end_date))

        sales = c.fetchall()

    conn.close()

    return render_template("sales.html",
                           sales=sales,
                           shop_name=SHOP_NAME,
                           lang=get_lang(),
                           t=lambda k: t(k, get_lang()))


# -------------------- INVENTORY --------------------
@app.route('/inventory')
@login_required()
def inventory():

    search = request.args.get("search", "").strip()

    conn = get_db()
    c = conn.cursor()

    if search:

        c.execute("""
            SELECT
                p.sku,
                p.name,
                p.category,
                p.price,
                p.status,
                IFNULL(s.quantity,0) AS quantity,
                IFNULL(s.min_qty,0) AS min_qty
            FROM products p
            LEFT JOIN stock s ON p.sku = s.sku
            WHERE p.sku LIKE ?
               OR p.name LIKE ?
               OR p.category LIKE ?
            ORDER BY p.name
        """, (
            f"%{search}%",
            f"%{search}%",
            f"%{search}%"
        ))

    else:

        c.execute("""
            SELECT
                p.sku,
                p.name,
                p.category,
                p.price,
                p.status,
                IFNULL(s.quantity,0) AS quantity,
                IFNULL(s.min_qty,0) AS min_qty
            FROM products p
            LEFT JOIN stock s ON p.sku = s.sku
            ORDER BY p.name
        """)

    items = c.fetchall()
    conn.close()

    return render_template(
        "inventory.html",
        items=items,
        search=search,
        shop_name=SHOP_NAME,
        lang=get_lang(),
        t=lambda k: t(k, get_lang())
    )
        #إضافة مخزون
@app.route("/stock/add", methods=["GET", "POST"])
@login_required("admin")
def add_stock():
    lang = get_lang()

    conn = get_db()
    c = conn.cursor()

    if request.method == "POST":
        sku = request.form["sku"]
        quantity = int(request.form["quantity"])

        # التأكد أن المنتج موجود
        c.execute("SELECT * FROM products WHERE sku=?", (sku,))
        product = c.fetchone()

        if not product:
            flash("المنتج غير موجود")
            conn.close()
            return redirect(url_for("add_stock"))

        # البحث بالمخزون عبر SKU
        c.execute("SELECT * FROM stock WHERE sku=?", (sku,))
        stock = c.fetchone()

        if stock:
            # تحديث الكمية
            new_qty = stock["quantity"] + quantity

            c.execute("""
                UPDATE stock
                SET quantity=?
                WHERE sku=?
            """, (new_qty, sku))

        else:
            # إنشاء سجل مخزون جديد
            c.execute("""
                INSERT INTO stock (sku, quantity, min_qty)
                VALUES (?, ?, ?)
            """, (sku, quantity, 0))

        conn.commit()
        conn.close()

        flash("تمت إضافة الكمية بنجاح")
        return redirect(url_for("inventory"))

    conn.close()

    return render_template(
        "add_stock.html",
        shop_name=SHOP_NAME,
        lang=lang,
        t=lambda k: t(k, lang)
    )

# -------------------- PURCHASES --------------------
@app.route("/purchases")
@login_required()
def purchases():
    conn = get_db()
    c = conn.cursor()

    c.execute("SELECT * FROM purchases ORDER BY date DESC")
    purchases_list = c.fetchall()

    conn.close()

    return render_template(
        "purchases.html",
        purchases=purchases_list,
        shop_name=SHOP_NAME,
        lang=get_lang(),
        t=lambda k: t(k, get_lang())
    )

@app.route("/purchases/add", methods=["POST"])
@login_required("admin")
def add_purchase():
    supplier = request.form["supplier"]
    sku = request.form["sku"]
    quantity = int(request.form["quantity"])
    cost = float(request.form["cost"])

    conn = get_db()
    c = conn.cursor()

    c.execute("SELECT * FROM products WHERE sku=?", (sku,))
    product = c.fetchone()

    if not product:
        flash("المنتج غير موجود")
        conn.close()
        return redirect(url_for("purchases"))

    total = quantity * cost

    c.execute("""
        INSERT INTO purchases
        (supplier, sku, product_name, quantity, cost, total, date)
        VALUES (?, ?, ?, ?, ?, ?, datetime('now'))
    """, (
        supplier,
        sku,
        product["name"],
        quantity,
        cost,
        total
    ))

    c.execute("SELECT * FROM stock WHERE sku=?", (sku,))
    stock = c.fetchone()

    if stock:
        c.execute("""
            UPDATE stock
            SET quantity = quantity + ?
            WHERE sku=?
        """, (quantity, sku))
    else:
        c.execute("""
            INSERT INTO stock (sku, quantity, min_qty)
            VALUES (?, ?, 0)
        """, (sku, quantity))

    conn.commit()
    conn.close()

    flash("تمت إضافة المشتريات بنجاح")
    return redirect(url_for("purchases"))

@app.route("/purchases/delete/<int:pid>", methods=["POST"])
@login_required("admin")
def delete_purchase(pid):
    conn = get_db()
    c = conn.cursor()

    c.execute("SELECT * FROM purchases WHERE id=?", (pid,))
    purchase = c.fetchone()

    if purchase:
        c.execute("""
            UPDATE stock
            SET quantity = quantity - ?
            WHERE sku=?
        """, (purchase["quantity"], purchase["sku"]))

        c.execute("DELETE FROM purchases WHERE id=?", (pid,))

    conn.commit()
    conn.close()

    flash("تم حذف عملية الشراء")
    return redirect(url_for("purchases"))

# -------------------- EXPENSES --------------------
# -------------------- EXPENSES --------------------
@app.route('/expenses', methods=['GET', 'POST'])
@login_required()
def expenses():
    conn = get_db()
    c = conn.cursor()

    if request.method == "POST":
        description = request.form["description"]
        amount = float(request.form["amount"])

        c.execute("""
            INSERT INTO expenses (description, amount, date)
            VALUES (?, ?, datetime('now'))
        """, (description, amount))

        conn.commit()
        flash("تمت إضافة المصروف بنجاح")
        conn.close()
        return redirect(url_for("expenses"))

    c.execute("SELECT * FROM expenses ORDER BY date DESC")
    expenses_list = c.fetchall()
    conn.close()

    return render_template(
        "expenses.html",
        expenses=expenses_list,
        shop_name=SHOP_NAME,
        lang=get_lang(),
        t=lambda k: t(k, get_lang())
    )

# -------------------- REPORTS DASHBOARD (FIXED) --------------------
@app.route("/reports_dashboard")
@login_required("admin")
def reports_dashboard():
    return render_template("reports_dashboard.html",
                           shop_name=SHOP_NAME,
                           lang=get_lang(),
                           t=lambda k: t(k, get_lang()))


@app.route("/users")
@login_required("admin")
def users():
    conn = get_db()
    c = conn.cursor()
    c.execute("SELECT id, username, role FROM users")
    users_list = c.fetchall()
    conn.close()

    return render_template(
        "users.html",
        users=users_list,
        shop_name=SHOP_NAME,
        lang=get_lang(),
        t=lambda k: t(k, get_lang())
    )
@app.route("/invoice/<int:invoice_id>", endpoint="print_invoice")
def invoice(invoice_id):
    conn = get_db()
    c = conn.cursor()

    # الفاتورة
    c.execute("SELECT * FROM invoices WHERE id=?", (invoice_id,))
    invoice = c.fetchone()

    # عناصر الفاتورة
    c.execute("""
        SELECT ii.*, p.name AS product_name
        FROM invoice_items ii
        JOIN products p ON ii.product_id = p.id
        WHERE ii.invoice_id=?
    """, (invoice_id,))
    items = c.fetchall()

    conn.close()

    return render_template(
        "invoice.html",
        invoice=invoice,
        items=items,
        shop_name=SHOP_NAME,
        lang=get_lang(),
        t=lambda k: t(k, get_lang())
    )
@app.route("/invoice/return/<int:invoice_id>")
@login_required("admin")
def return_invoice(invoice_id):

    conn = get_db()
    c = conn.cursor()

    # التحقق أن الفاتورة ليست مرتجعة مسبقاً
    c.execute(
        "SELECT status FROM invoices WHERE id=?",
        (invoice_id,)
    )

    invoice = c.fetchone()

    if not invoice:
        flash("الفاتورة غير موجودة")
        conn.close()
        return redirect(url_for("sales"))

    if invoice["status"] == "returned":
        flash("تم إرجاع هذه الفاتورة مسبقاً")
        conn.close()
        return redirect(
            url_for("print_invoice", invoice_id=invoice_id)
        )

    # جلب عناصر الفاتورة
    c.execute("""
        SELECT
            ii.quantity,
            p.sku
        FROM invoice_items ii
        JOIN products p
            ON ii.product_id = p.id
        WHERE ii.invoice_id = ?
    """, (invoice_id,))

    items = c.fetchall()

    # إعادة الكميات للمخزون
    for item in items:

        c.execute("""
            UPDATE stock
            SET quantity = quantity + ?
            WHERE sku = ?
        """, (
            item["quantity"],
            item["sku"]
        ))

    # تحديث حالة الفاتورة
    c.execute("""
        UPDATE invoices
        SET status='returned'
        WHERE id=?
    """, (invoice_id,))

    conn.commit()
    conn.close()

    flash("تم إرجاع الفاتورة وإعادة الكميات للمخزون")

    return redirect(
        url_for("print_invoice", invoice_id=invoice_id)
    )

@app.route("/add_item", methods=["GET", "POST"])
@login_required("admin")
def add_item():
    return redirect(url_for("add_product"))

@app.route("/users/add", methods=["GET", "POST"])
@login_required("admin")
def add_user():
    lang = get_lang()

    if request.method == "POST":
        username = request.form["username"]
        password = hashlib.sha256(request.form["password"].encode()).hexdigest()
        role = request.form["role"]

        conn = get_db()
        c = conn.cursor()

        try:
            c.execute("""
                INSERT INTO users (username, password, role)
                VALUES (?, ?, ?)
            """, (username, password, role))

            conn.commit()
            flash("تمت إضافة المستخدم بنجاح")

        except sqlite3.IntegrityError:
            flash("اسم المستخدم موجود مسبقاً")

        conn.close()
        return redirect(url_for("users"))

    return render_template("add_user.html", lang=lang)
@app.route("/users/manage/<int:user_id>", methods=["GET", "POST"])
@login_required("admin")
def manage_user(user_id):
    conn = get_db()
    c = conn.cursor()

    user = None

    if user_id != 0:
        c.execute("SELECT * FROM users WHERE id=?", (user_id,))
        user = c.fetchone()

    if request.method == "POST":
        username = request.form["username"]
        role = request.form["role"]
        password = request.form.get("password")

        if user_id == 0:
            hashed = hashlib.sha256(password.encode()).hexdigest()

            try:
                c.execute("""
                    INSERT INTO users (username, password, role)
                    VALUES (?, ?, ?)
                """, (username, hashed, role))

            except sqlite3.IntegrityError:
                flash("اسم المستخدم موجود مسبقاً")
                conn.close()
                return redirect(url_for("manage_user", user_id=0))

        else:
            if password:
                hashed = hashlib.sha256(password.encode()).hexdigest()

                c.execute("""
                    UPDATE users
                    SET username=?, role=?, password=?
                    WHERE id=?
                """, (username, role, hashed, user_id))
            else:
                c.execute("""
                    UPDATE users
                    SET username=?, role=?
                    WHERE id=?
                """, (username, role, user_id))

        conn.commit()
        conn.close()

        return redirect(url_for("users"))

    conn.close()

    return render_template(
        "manage_user.html",
        user=user,
        lang=get_lang()
    )

@app.route("/api/products")
@login_required()
def api_products():

    q = request.args.get("q", "")

    conn = get_db()
    c = conn.cursor()

    c.execute("""
        SELECT id, sku, name
        FROM products
        WHERE sku LIKE ?
           OR name LIKE ?
        LIMIT 10
    """, (f"%{q}%", f"%{q}%"))

    products = [dict(x) for x in c.fetchall()]
    conn.close()

    return products

@app.route("/search_products")
@login_required()
def search_products():

    q = request.args.get("q", "").strip()
    print("SEARCH =", q)
    conn = get_db()
    c = conn.cursor()

    c.execute("""
        SELECT
            id,
            sku,
            name
        FROM products
        WHERE sku LIKE ?
           OR name LIKE ?
        ORDER BY name
        LIMIT 20
    """, (
        f"%{q}%",
        f"%{q}%"
    ))

    products = c.fetchall()
    conn.close()

    return jsonify([
        {
            "id": p["id"],
            "sku": p["sku"],
            "name": p["name"]
        }
        for p in products
    ])

@app.route("/product_details")
@login_required()
def product_details():

    sku = request.args.get("sku")

    conn = get_db()
    c = conn.cursor()

    c.execute("""
        SELECT
            p.*,
            IFNULL(s.quantity,0) AS quantity
        FROM products p
        LEFT JOIN stock s
            ON p.sku = s.sku
        WHERE p.sku = ?
    """, (sku,))

    product = c.fetchone()

    conn.close()

    cart_items = session.get("cart", [])
    cart_total = sum(i["total"] for i in cart_items)

    return render_template(
        "pos.html",
        product=product,
        cart_items=cart_items,
        cart_total=cart_total,
        shop_name=SHOP_NAME,
        lang=get_lang(),
        t=lambda k: t(k, get_lang())
    )

@app.route("/pos/add_by_sku", methods=["POST"])
@login_required()
def add_by_sku():

    sku = request.form["sku"]

    conn = get_db()
    c = conn.cursor()

    c.execute("SELECT * FROM products WHERE sku=?", (sku,))
    product = c.fetchone()

    conn.close()

    if not product:
        return "", 404

    cart = session.get("cart", [])

    for item in cart:
        if item["id"] == product["id"]:
            item["quantity"] += 1
            item["total"] = item["quantity"] * item["price"]
            break
    else:
        cart.append({
            "id": product["id"],
            "sku": product["sku"],
            "name": product["name"],
            "price": product["price"],
            "quantity": 1,
            "total": product["price"]
        })

    session["cart"] = cart

    return "", 200
@app.route("/pos/checkout", methods=["POST"])
@login_required()
def pos_checkout():
    cart = session.get("cart", [])

    if not cart:
        return redirect(url_for("pos"))

    conn = get_db()
    c = conn.cursor()

    total = sum(i["total"] for i in cart)

    # وقت السيرفر المحلي
    current_time = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    c.execute(
        "INSERT INTO invoices (date,total,status) VALUES (?,?,?)",
        (current_time, total, "paid")
    )

    invoice_id = c.lastrowid

    for item in cart:
        c.execute("""
            INSERT INTO invoice_items
            (invoice_id,product_id,quantity,price,total)
            VALUES (?,?,?,?,?)
        """,
        (invoice_id,
         item["id"],
         item["quantity"],
         item["price"],
         item["total"]))

        c.execute("""
            UPDATE stock
            SET quantity = quantity - ?
            WHERE sku=?
        """, (item["quantity"], item["sku"]))

    conn.commit()
    conn.close()

    session["cart"] = []

    return render_template(
        "checkout_done.html",
        shop_name=SHOP_NAME,
        lang=get_lang(),
        t=lambda k: t(k, get_lang()),
        invoice_id=invoice_id
    )

# -------------------- تشغيل --------------------
if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000)
