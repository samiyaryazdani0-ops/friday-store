import os
import sqlite3
import secrets
from functools import wraps
from datetime import datetime
from flask import (
    Flask, request, redirect, url_for, session, flash,
    render_template_string, abort
)

app = Flask(__name__)
app.secret_key = os.environ.get("FLASK_SECRET_KEY") or secrets.token_hex(32)

DB_PATH = os.environ.get("DATABASE_PATH", "web_assistant.db")
ADMIN_USERNAME = os.environ.get("ADMIN_USERNAME", "admin123")
ADMIN_PASSWORD = os.environ.get("ADMIN_PASSWORD")  # Set this in Render Environment Variables.

def db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    with db() as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS product (
                id INTEGER PRIMARY KEY CHECK (id = 1),
                name TEXT NOT NULL,
                description TEXT NOT NULL,
                price INTEGER NOT NULL
            )
        """)
        conn.execute("""
            CREATE TABLE IF NOT EXISTS orders (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                customer_name TEXT NOT NULL,
                product_name TEXT NOT NULL,
                amount INTEGER NOT NULL,
                status TEXT NOT NULL DEFAULT 'در انتظار بررسی',
                created_at TEXT NOT NULL
            )
        """)
        existing = conn.execute("SELECT id FROM product WHERE id=1").fetchone()
        if not existing:
            conn.execute(
                "INSERT INTO product (id, name, description, price) VALUES (1, ?, ?, ?)",
                ("Friday Assistant", "دستیار هوشمند Friday؛ توضیحات محصول را از پنل مدیریت ویرایش کنید.", 1_000_000)
            )

init_db()

def admin_required(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        if not session.get("is_admin"):
            return redirect(url_for("admin_login"))
        return fn(*args, **kwargs)
    return wrapper

BASE_STYLE = """
<style>
*{box-sizing:border-box}body{margin:0;background:#101923;color:#edf3f8;font-family:Tahoma,Arial,sans-serif}
.wrap{max-width:900px;margin:40px auto;padding:20px}.card{background:#1b2a38;border:1px solid #304658;border-radius:16px;padding:24px;margin:16px 0}
h1,h2{color:#fff}p{line-height:2;color:#d4e0e9}.muted{color:#9fb1bf}
.price{font-size:26px;font-weight:bold;color:#8ee0c1}input,textarea{width:100%;padding:12px;margin:8px 0 16px;border-radius:8px;border:1px solid #496174;background:#101923;color:white}
button,.btn{display:inline-block;background:#23866b;color:white;padding:11px 18px;border:0;border-radius:8px;text-decoration:none;cursor:pointer;font:inherit}
.secondary{background:#40576a}.danger{background:#9c4545}label{display:block;color:#dce7ef}
table{width:100%;border-collapse:collapse;margin-top:12px}td,th{padding:10px;border-bottom:1px solid #40576a;text-align:right}
.notice{background:#283d4d;padding:12px;border-radius:8px;margin:12px 0}.nav{display:flex;gap:10px;flex-wrap:wrap}
</style>
"""

HOME = BASE_STYLE + """
<div class="wrap">
  <div class="nav"><span class="muted">Web Assistant</span><span style="margin-right:auto"></span><a class="btn secondary" href="{{ url_for('admin_login') }}">ورود مدیریت</a></div>
  <div class="card">
    <h1>فروشگاه Web Assistant</h1>
    <p class="muted">به فروشگاه خوش آمدید.</p>
    <h2>{{ product['name'] }}</h2>
    <p>{{ product['description'] }}</p>
    <div class="price">{{ '{:,}'.format(product['price']) }} تومان</div>
    <form method="post" action="{{ url_for('create_order') }}">
      <label>نام مشتری</label>
      <input name="customer_name" maxlength="80" required placeholder="نام">
      <button type="submit">ثبت درخواست خرید آزمایشی</button>
    </form>
    <div class="notice">این نسخه برای آزمایش ثبت سفارش است؛ پرداخت واقعی در آن فعال نیست.</div>
  </div>
</div>
"""

LOGIN = BASE_STYLE + """
<div class="wrap"><div class="card">
<h1>ورود مدیر</h1>
{% for msg in get_flashed_messages() %}<div class="notice">{{ msg }}</div>{% endfor %}
<form method="post">
<label>نام کاربری</label><input name="username" required>
<label>رمز عبور</label><input name="password" type="password" required>
<button type="submit">ورود</button>
<a class="btn secondary" href="{{ url_for('home') }}">بازگشت</a>
</form>
</div></div>
"""

ADMIN = BASE_STYLE + """
<div class="wrap">
<div class="nav"><h1>پنل مدیریت</h1><span style="margin-right:auto"></span><a class="btn secondary" href="{{ url_for('home') }}">مشاهده سایت</a><a class="btn danger" href="{{ url_for('admin_logout') }}">خروج</a></div>
{% for msg in get_flashed_messages() %}<div class="notice">{{ msg }}</div>{% endfor %}
<div class="card">
<h2>ویرایش محصول</h2>
<form method="post" action="{{ url_for('update_product') }}">
<label>نام برنامه</label><input name="name" maxlength="120" value="{{ product['name'] }}" required>
<label>توضیحات</label><textarea name="description" rows="4" maxlength="2000" required>{{ product['description'] }}</textarea>
<label>قیمت به تومان</label><input name="price" type="number" min="0" step="1000" value="{{ product['price'] }}" required>
<button type="submit">ذخیره تغییرات</button>
</form>
</div>
<div class="card">
<h2>درخواست‌های خرید</h2>
{% if orders %}
<table><tr><th>شماره</th><th>مشتری</th><th>محصول</th><th>مبلغ</th><th>وضعیت</th><th>تاریخ</th></tr>
{% for order in orders %}
<tr><td>{{ order['id'] }}</td><td>{{ order['customer_name'] }}</td><td>{{ order['product_name'] }}</td><td>{{ '{:,}'.format(order['amount']) }}</td><td>{{ order['status'] }}</td><td>{{ order['created_at'] }}</td></tr>
{% endfor %}</table>
{% else %}<p class="muted">هنوز درخواستی ثبت نشده است.</p>{% endif %}
</div>
</div>
"""

@app.get("/")
def home():
    with db() as conn:
        product = conn.execute("SELECT * FROM product WHERE id=1").fetchone()
    return render_template_string(HOME, product=product)

@app.post("/order")
def create_order():
    customer_name = request.form.get("customer_name", "").strip()
    if not customer_name or len(customer_name) > 80:
        flash("نام واردشده معتبر نیست.")
        return redirect(url_for("home"))
    with db() as conn:
        product = conn.execute("SELECT * FROM product WHERE id=1").fetchone()
        conn.execute(
            """INSERT INTO orders (customer_name, product_name, amount, status, created_at)
               VALUES (?, ?, ?, ?, ?)""",
            (customer_name, product["name"], product["price"], "در انتظار بررسی", datetime.now().strftime("%Y-%m-%d %H:%M"))
        )
    return """
    <div style="font-family:Tahoma;direction:rtl;text-align:center;margin:60px auto;max-width:650px">
      <h2>درخواست آزمایشی ثبت شد.</h2>
      <p>این ثبت سفارش به معنی پرداخت یا خرید قطعی نیست.</p>
      <a href="/">بازگشت به فروشگاه</a>
    </div>
    """

@app.route("/admin/login", methods=["GET", "POST"])
def admin_login():
    if request.method == "POST":
        if not ADMIN_PASSWORD:
            flash("رمز مدیریت در تنظیمات سرور تعریف نشده است. متغیر ADMIN_PASSWORD را در Render اضافه کنید.")
        elif (request.form.get("username") == ADMIN_USERNAME and
              secrets.compare_digest(request.form.get("password", ""), ADMIN_PASSWORD)):
            session.clear()
            session["is_admin"] = True
            return redirect(url_for("admin_panel"))
        else:
            flash("نام کاربری یا رمز عبور اشتباه است.")
    return render_template_string(LOGIN)

@app.get("/admin")
@admin_required
def admin_panel():
    with db() as conn:
        product = conn.execute("SELECT * FROM product WHERE id=1").fetchone()
        orders = conn.execute("SELECT * FROM orders ORDER BY id DESC LIMIT 100").fetchall()
    return render_template_string(ADMIN, product=product, orders=orders)

@app.post("/admin/product")
@admin_required
def update_product():
    name = request.form.get("name", "").strip()
    description = request.form.get("description", "").strip()
    try:
        price = int(request.form.get("price", ""))
    except ValueError:
        price = -1
    if not name or not description or len(name) > 120 or len(description) > 2000 or price < 0:
        flash("اطلاعات محصول معتبر نیست.")
    else:
        with db() as conn:
            conn.execute(
                "UPDATE product SET name=?, description=?, price=? WHERE id=1",
                (name, description, price)
            )
        flash("تغییرات محصول ذخیره شد.")
    return redirect(url_for("admin_panel"))

@app.get("/admin/logout")
def admin_logout():
    session.clear()
    return redirect(url_for("home"))

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 5000)), debug=False)
