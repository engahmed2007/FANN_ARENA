# -*- coding: utf-8 -*-
"""
تطبيق "فن أرينا" لإدارة المحل - نقطة البيع
Flask backend + واجهة سطح مكتب عبر pywebview
"""
import os
import sys
import threading
import base64
import logging
import traceback
from io import BytesIO
from datetime import datetime

import qrcode
from flask import Flask, jsonify, request, render_template

from werkzeug.security import generate_password_hash, check_password_hash

import database as db
import printer


def resource_path(relative_path):
    """يرجع مسار الملف صح سواء البرنامج شغال عادي أو متغلف كـ exe بواسطة PyInstaller"""
    if hasattr(sys, "_MEIPASS"):
        base_path = sys._MEIPASS
    else:
        # مكان ملف app.py نفسه (مش مجلد التشغيل الحالي) عشان يشتغل صح من أي مكان
        base_path = os.path.dirname(os.path.abspath(__file__))
    return os.path.join(base_path, relative_path)


# بيانات المحل اللي بتظهر على الفاتورة المطبوعة
SHOP_INFO = {
    "name": "فن أرينا",
    "phone": "01023461197",
    "facebook_url": "https://facebook.com/",  # غيّرها للينك صفحتك الحقيقي
}

app = Flask(__name__, template_folder=resource_path("templates"), static_folder=resource_path("static"))
app.config["SEND_FILE_MAX_AGE_DEFAULT"] = 86400  # كاش يوم كامل لملفات الواجهة (الخط، CSS، JS)

logging.basicConfig(
    filename=os.path.join(db.BASE_DIR, "error_log.txt"),
    level=logging.ERROR,
    format="%(asctime)s - %(message)s",
    encoding="utf-8",
)


@app.errorhandler(Exception)
def handle_unexpected_error(e):
    """أي خطأ داخلي بيتسجل بالتفصيل في error_log.txt عشان نعرف سببه حتى لو البرنامج متغلف exe"""
    logging.error("Unhandled exception on %s:\n%s", request.path, traceback.format_exc())
    if request.path.startswith("/api/"):
        return jsonify({"success": False, "message": "حدث خطأ داخلي، راجع ملف error_log.txt"}), 500
    return "<h2>حدث خطأ غير متوقع</h2><p>راجع ملف error_log.txt جنب البرنامج.</p>", 500


@app.template_filter("money")
def money_filter(value):
    """ينسّق الأرقام في الفاتورة المطبوعة: يشيل الأصفار الزيادة بعد الفاصلة"""
    value = float(value)
    if value == int(value):
        return f"{int(value)} ج.م"
    return f"{value:.2f} ج.م"

# سلة الفاتورة الحالية - محفوظة في الذاكرة (تطبيق سطح مكتب لمستخدم واحد في كل مرة)
current_cart = {}  # product_id (str) -> quantity (float)
current_discount = 0.0
current_user_id = None  # هيتحدد بعد تسجيل الدخول


def public_user(row):
    """يرجع بيانات المستخدم من غير كلمة المرور، عشان ما تتبعتش للواجهة الأمامية"""
    if not row:
        return None
    d = db.dict_from_row(row)
    d.pop("password", None)
    return d


def get_current_user_row():
    if not current_user_id:
        return None
    conn = db.get_connection()
    row = conn.execute("SELECT * FROM users WHERE id = ?", (current_user_id,)).fetchone()
    conn.close()
    return row


def require_login():
    """يرجع (True, None) لو المستخدم مسجل دخول، أو (False, response) لو لأ"""
    if not current_user_id:
        return False, (jsonify({"success": False, "message": "لازم تسجل الدخول الأول"}), 401)
    return True, None


def require_admin():
    """يرجع (True, None) لو المستخدم مدير نظام، أو (False, response) لو لأ"""
    row = get_current_user_row()
    if not row:
        return False, (jsonify({"success": False, "message": "لازم تسجل الدخول الأول"}), 401)
    if row["role"] != "مدير":
        return False, (jsonify({"success": False, "message": "الصلاحية دي متاحة لمدير النظام فقط"}), 403)
    return True, None


# ---------------------------------------------------------------------------
# صفحات الواجهة
# ---------------------------------------------------------------------------
@app.route("/")
def index():
    return render_template("index.html")


# ---------------------------------------------------------------------------
# API: تسجيل الدخول والمستخدم الحالي
# ---------------------------------------------------------------------------
@app.route("/api/login", methods=["POST"])
def login():
    global current_user_id
    data = request.get_json(force=True)
    username = data.get("username", "").strip()
    password = data.get("password", "")

    conn = db.get_connection()
    row = conn.execute(
        "SELECT * FROM users WHERE username = ? AND is_active = 1",
        (username,),
    ).fetchone()
    conn.close()

    if not row or not check_password_hash(row["password"], password):
        return jsonify({"success": False, "message": "اسم المستخدم أو كلمة المرور غير صحيحة"}), 401

    current_user_id = row["id"]
    return jsonify({"success": True, "user": public_user(row)})


@app.route("/api/current_user")
def get_current_user():
    if not current_user_id:
        return jsonify(None)
    conn = db.get_connection()
    row = conn.execute("SELECT * FROM users WHERE id = ?", (current_user_id,)).fetchone()
    conn.close()
    return jsonify(public_user(row))


@app.route("/api/logout", methods=["POST"])
def logout():
    global current_user_id
    current_user_id = None
    current_cart.clear()
    return jsonify({"success": True})


# ---------------------------------------------------------------------------
# API: الأصناف والتصنيفات
# ---------------------------------------------------------------------------
@app.route("/api/categories")
def get_categories():
    conn = db.get_connection()
    rows = conn.execute("SELECT * FROM categories ORDER BY name").fetchall()
    conn.close()
    return jsonify(db.rows_to_list(rows))


@app.route("/api/categories", methods=["POST"])
def add_category():
    ok, resp = require_admin()
    if not ok:
        return resp

    data = request.get_json(force=True)
    name = data.get("name", "").strip()
    if not name:
        return jsonify({"success": False, "message": "اكتب اسم التصنيف"}), 400

    conn = db.get_connection()
    try:
        cur = conn.execute("INSERT INTO categories (name) VALUES (?)", (name,))
        conn.commit()
        new_id = cur.lastrowid
    except db.sqlite3.IntegrityError:
        conn.close()
        return jsonify({"success": False, "message": "التصنيف ده موجود بالفعل"}), 400
    conn.close()
    return jsonify({"success": True, "category": {"id": new_id, "name": name}})


@app.route("/api/products")
def get_products():
    search = request.args.get("search", "").strip()
    category_id = request.args.get("category_id", "").strip()
    include_archived = request.args.get("include_archived", "") == "1"

    query = """
        SELECT p.*, c.name AS category_name
        FROM products p
        LEFT JOIN categories c ON p.category_id = c.id
        WHERE 1=1
    """
    params = []
    if not include_archived:
        query += " AND p.is_archived = 0"
    if search:
        query += " AND p.name LIKE ?"
        params.append(f"%{search}%")
    if category_id:
        query += " AND p.category_id = ?"
        params.append(category_id)
    query += " ORDER BY p.id"

    conn = db.get_connection()
    rows = conn.execute(query, params).fetchall()
    conn.close()
    return jsonify(db.rows_to_list(rows))


def validate_product_payload(data):
    name = (data.get("name") or "").strip()
    if not name:
        return None, "اكتب اسم الصنف"
    try:
        cost_price = float(data.get("cost_price", 0))
        sale_price = float(data.get("sale_price", 0))
        quantity = float(data.get("quantity", 0))
        low_stock_threshold = float(data.get("low_stock_threshold", 5))
    except (TypeError, ValueError):
        return None, "الأسعار والكميات لازم تكون أرقام"

    if cost_price < 0 or sale_price < 0 or quantity < 0:
        return None, "القيم لازم تكون صفر أو أكبر"

    unit = (data.get("unit") or "قطعة").strip()
    category_id = data.get("category_id") or None

    return {
        "name": name,
        "category_id": category_id,
        "cost_price": cost_price,
        "sale_price": sale_price,
        "quantity": quantity,
        "unit": unit,
        "low_stock_threshold": low_stock_threshold,
        "barcode": (data.get("barcode") or "").strip() or None,
    }, None


@app.route("/api/products", methods=["POST"])
def add_product():
    ok, resp = require_admin()
    if not ok:
        return resp

    data = request.get_json(force=True)
    payload, error = validate_product_payload(data)
    if error:
        return jsonify({"success": False, "message": error}), 400

    conn = db.get_connection()
    cur = conn.execute(
        """INSERT INTO products (name, category_id, cost_price, sale_price, quantity, unit, low_stock_threshold, barcode)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
        (
            payload["name"], payload["category_id"], payload["cost_price"], payload["sale_price"],
            payload["quantity"], payload["unit"], payload["low_stock_threshold"], payload["barcode"],
        ),
    )
    conn.commit()
    new_id = cur.lastrowid
    row = conn.execute(
        "SELECT p.*, c.name AS category_name FROM products p LEFT JOIN categories c ON p.category_id = c.id WHERE p.id = ?",
        (new_id,),
    ).fetchone()
    conn.close()
    return jsonify({"success": True, "product": db.dict_from_row(row)})


@app.route("/api/products/<int:product_id>", methods=["PUT"])
def update_product(product_id):
    ok, resp = require_admin()
    if not ok:
        return resp

    data = request.get_json(force=True)
    payload, error = validate_product_payload(data)
    if error:
        return jsonify({"success": False, "message": error}), 400

    conn = db.get_connection()
    existing = conn.execute("SELECT id FROM products WHERE id = ?", (product_id,)).fetchone()
    if not existing:
        conn.close()
        return jsonify({"success": False, "message": "الصنف غير موجود"}), 404

    conn.execute(
        """UPDATE products SET name=?, category_id=?, cost_price=?, sale_price=?, quantity=?, unit=?,
           low_stock_threshold=?, barcode=? WHERE id=?""",
        (
            payload["name"], payload["category_id"], payload["cost_price"], payload["sale_price"],
            payload["quantity"], payload["unit"], payload["low_stock_threshold"], payload["barcode"], product_id,
        ),
    )
    conn.commit()
    row = conn.execute(
        "SELECT p.*, c.name AS category_name FROM products p LEFT JOIN categories c ON p.category_id = c.id WHERE p.id = ?",
        (product_id,),
    ).fetchone()
    conn.close()
    return jsonify({"success": True, "product": db.dict_from_row(row)})


@app.route("/api/products/<int:product_id>/archive", methods=["POST"])
def archive_product(product_id):
    """أرشفة الصنف بدل حذفه نهائيًا، عشان نحافظ على دقة التقارير القديمة"""
    ok, resp = require_admin()
    if not ok:
        return resp

    conn = db.get_connection()
    existing = conn.execute("SELECT id FROM products WHERE id = ?", (product_id,)).fetchone()
    if not existing:
        conn.close()
        return jsonify({"success": False, "message": "الصنف غير موجود"}), 404

    conn.execute("UPDATE products SET is_archived = 1 WHERE id = ?", (product_id,))
    conn.commit()
    conn.close()
    current_cart.pop(str(product_id), None)
    return jsonify({"success": True})


@app.route("/api/products/<int:product_id>/restore", methods=["POST"])
def restore_product(product_id):
    ok, resp = require_admin()
    if not ok:
        return resp

    conn = db.get_connection()
    conn.execute("UPDATE products SET is_archived = 0 WHERE id = ?", (product_id,))
    conn.commit()
    conn.close()
    return jsonify({"success": True})


# ---------------------------------------------------------------------------
# API: الفاتورة الحالية (السلة)
# ---------------------------------------------------------------------------
def build_cart_response():
    conn = db.get_connection()
    items = []
    subtotal = 0.0
    for pid_str, qty in current_cart.items():
        row = conn.execute("SELECT * FROM products WHERE id = ?", (int(pid_str),)).fetchone()
        if not row:
            continue
        line_total = round(row["sale_price"] * qty, 2)
        subtotal += line_total
        items.append(
            {
                "product_id": row["id"],
                "name": row["name"],
                "unit": row["unit"],
                "unit_price": row["sale_price"],
                "quantity": qty,
                "available_quantity": row["quantity"],
                "line_total": line_total,
            }
        )
    conn.close()

    subtotal = round(subtotal, 2)
    discount = round(current_discount, 2)
    total = round(max(subtotal - discount, 0), 2)
    return {
        "items": items,
        "subtotal": subtotal,
        "discount": discount,
        "total": total,
        "is_empty": len(items) == 0,
    }


@app.route("/api/cart")
def get_cart():
    return jsonify(build_cart_response())


@app.route("/api/cart/add", methods=["POST"])
def cart_add():
    data = request.get_json(force=True)
    product_id = str(data.get("product_id"))
    qty_to_add = float(data.get("quantity", 1))

    conn = db.get_connection()
    product = conn.execute("SELECT * FROM products WHERE id = ?", (product_id,)).fetchone()
    conn.close()

    if not product:
        return jsonify({"success": False, "message": "الصنف غير موجود"}), 404

    new_qty = current_cart.get(product_id, 0) + qty_to_add
    if new_qty > product["quantity"]:
        return jsonify(
            {"success": False, "message": f"الكمية المتوفرة من {product['name']} هي {product['quantity']} فقط"}
        ), 400

    current_cart[product_id] = new_qty
    return jsonify({"success": True, "cart": build_cart_response()})


@app.route("/api/cart/update", methods=["POST"])
def cart_update():
    data = request.get_json(force=True)
    product_id = str(data.get("product_id"))
    quantity = float(data.get("quantity", 0))

    if quantity <= 0:
        current_cart.pop(product_id, None)
        return jsonify({"success": True, "cart": build_cart_response()})

    conn = db.get_connection()
    product = conn.execute("SELECT * FROM products WHERE id = ?", (product_id,)).fetchone()
    conn.close()

    if not product:
        return jsonify({"success": False, "message": "الصنف غير موجود"}), 404
    if quantity > product["quantity"]:
        return jsonify(
            {"success": False, "message": f"الكمية المتوفرة من {product['name']} هي {product['quantity']} فقط"}
        ), 400

    current_cart[product_id] = quantity
    return jsonify({"success": True, "cart": build_cart_response()})


@app.route("/api/cart/remove", methods=["POST"])
def cart_remove():
    data = request.get_json(force=True)
    product_id = str(data.get("product_id"))
    current_cart.pop(product_id, None)
    return jsonify({"success": True, "cart": build_cart_response()})


@app.route("/api/cart/clear", methods=["POST"])
def cart_clear():
    global current_discount
    current_cart.clear()
    current_discount = 0.0
    return jsonify({"success": True, "cart": build_cart_response()})


@app.route("/api/cart/discount", methods=["POST"])
def cart_discount():
    global current_discount
    data = request.get_json(force=True)
    current_discount = max(float(data.get("discount", 0)), 0)
    return jsonify({"success": True, "cart": build_cart_response()})


@app.route("/api/checkout", methods=["POST"])
def checkout():
    global current_discount
    ok, resp = require_login()
    if not ok:
        return resp
    if not current_cart:
        return jsonify({"success": False, "message": "الفاتورة فارغة"}), 400

    conn = db.get_connection()
    cur = conn.cursor()

    subtotal = 0.0
    profit = 0.0
    line_items = []
    for pid_str, qty in current_cart.items():
        row = cur.execute("SELECT * FROM products WHERE id = ?", (int(pid_str),)).fetchone()
        if not row or qty > row["quantity"]:
            conn.close()
            name = row["name"] if row else pid_str
            return jsonify({"success": False, "message": f"الكمية المتوفرة من {name} تغيرت، راجع الفاتورة"}), 400
        line_total = round(row["sale_price"] * qty, 2)
        line_profit = round((row["sale_price"] - row["cost_price"]) * qty, 2)
        subtotal += line_total
        profit += line_profit
        line_items.append((row["id"], row["name"], row["sale_price"], row["cost_price"], qty, line_total))

    subtotal = round(subtotal, 2)
    discount = round(current_discount, 2)
    total = round(max(subtotal - discount, 0), 2)
    profit = round(profit - discount, 2)

    invoice_number = "INV-" + datetime.now().strftime("%Y%m%d-%H%M%S")

    cur.execute(
        """INSERT INTO sales (invoice_number, subtotal, discount, total, profit, user_id)
           VALUES (?, ?, ?, ?, ?, ?)""",
        (invoice_number, subtotal, discount, total, profit, current_user_id),
    )
    sale_id = cur.lastrowid

    for product_id, name, price, cost, qty, line_total in line_items:
        cur.execute(
            """INSERT INTO sale_items (sale_id, product_id, product_name, unit_price, unit_cost, quantity, line_total)
               VALUES (?, ?, ?, ?, ?, ?, ?)""",
            (sale_id, product_id, name, price, cost, qty, line_total),
        )
        cur.execute("UPDATE products SET quantity = quantity - ? WHERE id = ?", (qty, product_id))

    conn.commit()
    conn.close()

    current_cart.clear()
    current_discount = 0.0

    # طباعة الفاتورة مباشرة على الطابعة من غير أي مربع حوار (Windows بس)
    # لازم تتحمي بالكامل: أي مشكلة في الطباعة ميّجيش توقف عملية البيع نفسها
    try:
        print_ok, print_error = printer.print_receipt_silently(
            sale={
                "invoice_number": invoice_number,
                "created_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                "subtotal": subtotal,
                "discount": discount,
                "total": total,
            },
            items=[
                {"product_name": name, "quantity": qty, "line_total": lt}
                for (_pid, name, _price, _cost, qty, lt) in line_items
            ],
            shop=SHOP_INFO,
            qr_image=qrcode.make(SHOP_INFO["facebook_url"]).convert("RGB"),
        )
    except Exception as e:
        print_ok, print_error = False, str(e)

    return jsonify(
        {
            "success": True,
            "sale_id": sale_id,
            "invoice_number": invoice_number,
            "subtotal": subtotal,
            "discount": discount,
            "total": total,
            "printed": print_ok,
            "print_error": print_error,
        }
    )


# ---------------------------------------------------------------------------
# API: المستخدمون والصلاحيات
# ---------------------------------------------------------------------------
VALID_ROLES = ["مدير", "كاشير"]


@app.route("/api/users")
def get_users():
    ok, resp = require_admin()
    if not ok:
        return resp
    conn = db.get_connection()
    rows = conn.execute("SELECT id, username, full_name, role, is_active FROM users ORDER BY id").fetchall()
    conn.close()
    return jsonify(db.rows_to_list(rows))


@app.route("/api/users", methods=["POST"])
def add_user():
    ok, resp = require_admin()
    if not ok:
        return resp

    data = request.get_json(force=True)
    username = (data.get("username") or "").strip()
    password = data.get("password") or ""
    full_name = (data.get("full_name") or "").strip()
    role = data.get("role") or "كاشير"

    if not username or not password or not full_name:
        return jsonify({"success": False, "message": "استكمل اسم المستخدم وكلمة المرور والاسم الكامل"}), 400
    if len(password) < 4:
        return jsonify({"success": False, "message": "كلمة المرور لازم تكون 4 أحرف على الأقل"}), 400
    if role not in VALID_ROLES:
        return jsonify({"success": False, "message": "الدور غير صحيح"}), 400

    conn = db.get_connection()
    try:
        cur = conn.execute(
            "INSERT INTO users (username, password, full_name, role) VALUES (?, ?, ?, ?)",
            (username, generate_password_hash(password), full_name, role),
        )
        conn.commit()
        new_id = cur.lastrowid
    except db.sqlite3.IntegrityError:
        conn.close()
        return jsonify({"success": False, "message": "اسم المستخدم ده مستخدم بالفعل"}), 400
    conn.close()
    return jsonify({"success": True, "user_id": new_id})


@app.route("/api/users/<int:user_id>", methods=["PUT"])
def update_user(user_id):
    ok, resp = require_admin()
    if not ok:
        return resp

    data = request.get_json(force=True)
    full_name = (data.get("full_name") or "").strip()
    role = data.get("role") or "كاشير"
    new_password = data.get("password") or ""

    if not full_name:
        return jsonify({"success": False, "message": "اكتب الاسم الكامل"}), 400
    if role not in VALID_ROLES:
        return jsonify({"success": False, "message": "الدور غير صحيح"}), 400

    conn = db.get_connection()
    existing = conn.execute("SELECT id FROM users WHERE id = ?", (user_id,)).fetchone()
    if not existing:
        conn.close()
        return jsonify({"success": False, "message": "المستخدم غير موجود"}), 404

    if new_password:
        if len(new_password) < 4:
            conn.close()
            return jsonify({"success": False, "message": "كلمة المرور لازم تكون 4 أحرف على الأقل"}), 400
        conn.execute(
            "UPDATE users SET full_name=?, role=?, password=? WHERE id=?",
            (full_name, role, generate_password_hash(new_password), user_id),
        )
    else:
        conn.execute("UPDATE users SET full_name=?, role=? WHERE id=?", (full_name, role, user_id))
    conn.commit()
    conn.close()
    return jsonify({"success": True})


@app.route("/api/users/<int:user_id>/toggle-active", methods=["POST"])
def toggle_user_active(user_id):
    ok, resp = require_admin()
    if not ok:
        return resp

    if user_id == current_user_id:
        return jsonify({"success": False, "message": "متقدرش توقف حسابك أنت شخصيًا"}), 400

    conn = db.get_connection()
    row = conn.execute("SELECT is_active FROM users WHERE id = ?", (user_id,)).fetchone()
    if not row:
        conn.close()
        return jsonify({"success": False, "message": "المستخدم غير موجود"}), 404

    new_status = 0 if row["is_active"] else 1
    conn.execute("UPDATE users SET is_active = ? WHERE id = ?", (new_status, user_id))
    conn.commit()
    conn.close()
    return jsonify({"success": True, "is_active": new_status})


# ---------------------------------------------------------------------------
# API: التقارير
# ---------------------------------------------------------------------------
def date_filter_clause(column):
    date_from = request.args.get("from", "").strip()
    date_to = request.args.get("to", "").strip()
    clause = ""
    params = []
    if date_from:
        clause += f" AND date({column}) >= date(?)"
        params.append(date_from)
    if date_to:
        clause += f" AND date({column}) <= date(?)"
        params.append(date_to)
    return clause, params


@app.route("/api/reports/summary")
def report_summary():
    ok, resp = require_admin()
    if not ok:
        return resp

    clause, params = date_filter_clause("created_at")
    conn = db.get_connection()
    row = conn.execute(
        f"""SELECT
                COUNT(*) AS invoice_count,
                COALESCE(SUM(total), 0) AS total_sales,
                COALESCE(SUM(profit), 0) AS total_profit,
                COALESCE(SUM(discount), 0) AS total_discount
            FROM sales
            WHERE 1=1 {clause}""",
        params,
    ).fetchone()
    conn.close()

    result = db.dict_from_row(row)
    result["avg_invoice"] = round(result["total_sales"] / result["invoice_count"], 2) if result["invoice_count"] else 0
    return jsonify(result)


@app.route("/api/reports/top-products")
def report_top_products():
    ok, resp = require_admin()
    if not ok:
        return resp

    clause, params = date_filter_clause("s.created_at")
    limit = request.args.get("limit", 10)
    conn = db.get_connection()
    rows = conn.execute(
        f"""SELECT si.product_name AS name,
                   SUM(si.quantity) AS total_quantity,
                   SUM(si.line_total) AS total_sales
            FROM sale_items si
            JOIN sales s ON si.sale_id = s.id
            WHERE 1=1 {clause}
            GROUP BY si.product_name
            ORDER BY total_sales DESC
            LIMIT ?""",
        params + [limit],
    ).fetchall()
    conn.close()
    return jsonify(db.rows_to_list(rows))


@app.route("/api/reports/sales-by-day")
def report_sales_by_day():
    ok, resp = require_admin()
    if not ok:
        return resp

    clause, params = date_filter_clause("created_at")
    conn = db.get_connection()
    rows = conn.execute(
        f"""SELECT date(created_at) AS day, SUM(total) AS total_sales, SUM(profit) AS total_profit
            FROM sales
            WHERE 1=1 {clause}
            GROUP BY date(created_at)
            ORDER BY day""",
        params,
    ).fetchall()
    conn.close()
    return jsonify(db.rows_to_list(rows))


@app.route("/api/reports/low-stock")
def report_low_stock():
    ok, resp = require_admin()
    if not ok:
        return resp

    conn = db.get_connection()
    rows = conn.execute(
        """SELECT p.*, c.name AS category_name
           FROM products p
           LEFT JOIN categories c ON p.category_id = c.id
           WHERE p.is_archived = 0 AND p.quantity <= p.low_stock_threshold
           ORDER BY p.quantity ASC"""
    ).fetchall()
    conn.close()
    return jsonify(db.rows_to_list(rows))


# ---------------------------------------------------------------------------
# طباعة فاتورة العميل
# ---------------------------------------------------------------------------
def make_qr_data_url(data: str) -> str:
    """يولّد صورة QR ويرجعها كـ data URL عشان تتحط مباشرة في <img src=...>"""
    img = qrcode.make(data, box_size=6, border=1)
    buffer = BytesIO()
    img.save(buffer, format="PNG")
    encoded = base64.b64encode(buffer.getvalue()).decode("ascii")
    return f"data:image/png;base64,{encoded}"


@app.route("/invoice/<int:sale_id>/print")
def print_invoice(sale_id):
    conn = db.get_connection()
    sale = conn.execute("SELECT * FROM sales WHERE id = ?", (sale_id,)).fetchone()
    if not sale:
        conn.close()
        return "الفاتورة غير موجودة", 404

    items = conn.execute(
        "SELECT * FROM sale_items WHERE sale_id = ? ORDER BY id", (sale_id,)
    ).fetchall()
    cashier = None
    if sale["user_id"]:
        cashier = conn.execute("SELECT * FROM users WHERE id = ?", (sale["user_id"],)).fetchone()
    conn.close()

    qr_data_url = make_qr_data_url(SHOP_INFO["facebook_url"])

    return render_template(
        "invoice_print.html",
        sale=db.dict_from_row(sale),
        items=db.rows_to_list(items),
        cashier_name=(cashier["full_name"] if cashier else "—"),
        shop=SHOP_INFO,
        qr_data_url=qr_data_url,
    )


# ---------------------------------------------------------------------------
# التشغيل
# ---------------------------------------------------------------------------
def _wait_for_server(host="127.0.0.1", port=5051, timeout=10):
    """نستنى السيرفر يشتغل فعلاً قبل ما نفتح النافذة، عشان متظهرش صفحة فاضية/خطأ في الأول"""
    import socket
    import time

    end = time.time() + timeout
    while time.time() < end:
        try:
            with socket.create_connection((host, port), timeout=0.2):
                return True
        except OSError:
            time.sleep(0.05)
    return False


def _warm_up():
    """نحمّل مكتبات الطباعة في الخلفية بعد فتح البرنامج، عشان أول عملية بيع متتأخرش"""
    try:
        import PIL.Image, PIL.ImageDraw, PIL.ImageFont  # noqa: F401
        import escpos.printer  # noqa: F401
    except Exception:
        pass


def run_flask():
    app.run(host="127.0.0.1", port=5051, debug=False, use_reloader=False)


if __name__ == "__main__":
    db.init_db()

    RUN_AS_DESKTOP_APP = True  # غيّرها لـ False لو عايز تجربه في المتصفح بس

    if RUN_AS_DESKTOP_APP:
        import webview

        threading.Thread(target=run_flask, daemon=True).start()
        threading.Thread(target=_warm_up, daemon=True).start()
        _wait_for_server()
        webview.create_window("فن أرينا — نقطة البيع", "http://127.0.0.1:5051", width=1500, height=950, min_size=(1100, 700))
        webview.start()
    else:
        run_flask()
