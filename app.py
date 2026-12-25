import os
import sqlite3
import secrets
from functools import wraps
from datetime import datetime
from flask import Flask, request, jsonify, session, render_template

app = Flask(__name__)
app.secret_key = os.environ.get("FLASK_SECRET_KEY") or secrets.token_hex(32)
app.config.update(SESSION_COOKIE_HTTPONLY=True, SESSION_COOKIE_SAMESITE="Lax", SESSION_COOKIE_SECURE=True)
DB_PATH = os.environ.get("DATABASE_PATH", "web_assistant.db")
ADMIN_USERNAME = os.environ.get("ADMIN_USERNAME", "admin123")
ADMIN_PASSWORD = os.environ.get("ADMIN_PASSWORD")


def db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    with db() as conn:
        conn.execute("""CREATE TABLE IF NOT EXISTS store_products (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            category TEXT NOT NULL,
            description TEXT NOT NULL,
            price INTEGER NOT NULL DEFAULT 0,
            url TEXT NOT NULL DEFAULT '',
            tag TEXT NOT NULL DEFAULT 'جدید',
            coming_soon INTEGER NOT NULL DEFAULT 0,
            created_at TEXT NOT NULL
        )""")
        conn.execute("""CREATE TABLE IF NOT EXISTS store_orders (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            customer_name TEXT NOT NULL,
            product_id INTEGER,
            product_name TEXT NOT NULL,
            amount INTEGER NOT NULL,
            status TEXT NOT NULL DEFAULT 'در انتظار بررسی',
            created_at TEXT NOT NULL
        )""")
        count = conn.execute("SELECT COUNT(*) AS n FROM store_products").fetchone()["n"]
        if count == 0:
            conn.execute(
                """INSERT INTO store_products
                (name, category, description, price, url, tag, coming_soon, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
                ("Friday AI", "دستیار هوشمند", "دستیار هوشمند فرایدی؛ نسخه در حال توسعه است.",
                 1000000, "", "در حال توسعه", 1, datetime.now().isoformat(timespec="seconds"))
            )


init_db()


def admin_required(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        if not session.get("is_admin"):
            return jsonify({"ok": False, "error": "ابتدا وارد پنل مدیریت شو."}), 401
        return fn(*args, **kwargs)
    return wrapper


def product_dict(row):
    return {
        "id": row["id"], "name": row["name"], "category": row["category"],
        "desc": row["description"], "price": row["price"], "url": row["url"],
        "tag": row["tag"], "comingSoon": bool(row["coming_soon"])
    }


@app.get("/")
def home():
    return render_template("index.html")


@app.get("/api/products")
def api_products():
    with db() as conn:
        rows = conn.execute("SELECT * FROM store_products ORDER BY id DESC").fetchall()
    return jsonify([product_dict(row) for row in rows])


@app.get("/api/admin/status")
def admin_status():
    return jsonify({"isAdmin": bool(session.get("is_admin"))})


@app.post("/api/admin/login")
def admin_login():
    data = request.get_json(silent=True) or {}
    username = str(data.get("username", ""))
    password = str(data.get("password", ""))
    if not ADMIN_PASSWORD:
        return jsonify({"ok": False, "error": "متغیر ADMIN_PASSWORD در تنظیمات Render تعریف نشده است."}), 503
    if secrets.compare_digest(username, ADMIN_USERNAME) and secrets.compare_digest(password, ADMIN_PASSWORD):
        session.clear()
        session["is_admin"] = True
        return jsonify({"ok": True})
    return jsonify({"ok": False, "error": "نام کاربری یا رمز عبور اشتباه است."}), 401


@app.post("/api/admin/logout")
@admin_required
def admin_logout():
    session.clear()
    return jsonify({"ok": True})


@app.post("/api/admin/products")
@admin_required
def add_product():
    data = request.get_json(silent=True) or {}
    name = str(data.get("name", "")).strip()
    category = str(data.get("category", "سایر")).strip() or "سایر"
    description = str(data.get("desc", "")).strip()
    url = str(data.get("url", "")).strip()
    tag = str(data.get("tag", "جدید")).strip() or "جدید"
    try:
        price = int(data.get("price", 0))
    except (TypeError, ValueError):
        return jsonify({"ok": False, "error": "قیمت معتبر نیست."}), 400
    if not name or len(name) > 120 or not description or len(description) > 2000 or price < 0:
        return jsonify({"ok": False, "error": "نام، توضیحات یا قیمت معتبر نیست."}), 400
    if url and not (url.startswith("https://") or url.startswith("http://")):
        return jsonify({"ok": False, "error": "لینک باید با http:// یا https:// شروع شود."}), 400
    with db() as conn:
        cur = conn.execute(
            """INSERT INTO store_products
            (name, category, description, price, url, tag, coming_soon, created_at)
            VALUES (?, ?, ?, ?, ?, ?, 0, ?)""",
            (name, category, description, price, url, tag, datetime.now().isoformat(timespec="seconds"))
        )
        row = conn.execute("SELECT * FROM store_products WHERE id=?", (cur.lastrowid,)).fetchone()
    return jsonify({"ok": True, "product": product_dict(row)}), 201


@app.route("/api/admin/products/<int:product_id>", methods=["PUT", "DELETE"])
@admin_required
def manage_product(product_id):
    with db() as conn:
        existing = conn.execute("SELECT * FROM store_products WHERE id=?", (product_id,)).fetchone()
        if not existing:
            return jsonify({"ok": False, "error": "محصول پیدا نشد."}), 404
        if request.method == "DELETE":
            conn.execute("DELETE FROM store_products WHERE id=?", (product_id,))
            return jsonify({"ok": True})
        data = request.get_json(silent=True) or {}
        name = str(data.get("name", existing["name"])).strip()
        category = str(data.get("category", existing["category"])).strip() or "سایر"
        description = str(data.get("desc", existing["description"])).strip()
        url = str(data.get("url", existing["url"])).strip()
        tag = str(data.get("tag", existing["tag"])).strip() or "جدید"
        try:
            price = int(data.get("price", existing["price"]))
        except (TypeError, ValueError):
            return jsonify({"ok": False, "error": "قیمت معتبر نیست."}), 400
        coming_soon = int(bool(data.get("comingSoon", bool(existing["coming_soon"]))))
        if not name or len(name) > 120 or not description or len(description) > 2000 or price < 0:
            return jsonify({"ok": False, "error": "اطلاعات محصول معتبر نیست."}), 400
        if url and not (url.startswith("https://") or url.startswith("http://")):
            return jsonify({"ok": False, "error": "لینک معتبر نیست."}), 400
        conn.execute(
            """UPDATE store_products SET name=?, category=?, description=?, price=?,
            url=?, tag=?, coming_soon=? WHERE id=?""",
            (name, category, description, price, url, tag, coming_soon, product_id)
        )
        row = conn.execute("SELECT * FROM store_products WHERE id=?", (product_id,)).fetchone()
    return jsonify({"ok": True, "product": product_dict(row)})


@app.post("/api/orders")
def create_order():
    data = request.get_json(silent=True) or {}
    customer = str(data.get("customerName", "")).strip()
    try:
        product_id = int(data.get("productId"))
    except (TypeError, ValueError):
        return jsonify({"ok": False, "error": "محصول معتبر نیست."}), 400
    if not customer or len(customer) > 80:
        return jsonify({"ok": False, "error": "نام مشتری معتبر نیست."}), 400
    with db() as conn:
        product = conn.execute("SELECT * FROM store_products WHERE id=?", (product_id,)).fetchone()
        if not product:
            return jsonify({"ok": False, "error": "محصول پیدا نشد."}), 404
        conn.execute(
            """INSERT INTO store_orders (customer_name, product_id, product_name, amount, status, created_at)
            VALUES (?, ?, ?, ?, ?, ?)""",
            (customer, product_id, product["name"], product["price"], "در انتظار پرداخت", datetime.now().strftime("%Y-%m-%d %H:%M"))
        )
    return jsonify({"ok": True, "message": "درخواست آزمایشی ثبت شد؛ پرداختی انجام نشده است."}), 201


@app.get("/api/admin/orders")
@admin_required
def admin_orders():
    with db() as conn:
        rows = conn.execute("SELECT * FROM store_orders ORDER BY id DESC LIMIT 100").fetchall()
    return jsonify([dict(row) for row in rows])


@app.get("/health")
def health():
    return {"status": "ok"}


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 5000)), debug=False)
