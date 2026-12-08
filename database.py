# -*- coding: utf-8 -*-
"""
طبقة قاعدة البيانات لتطبيق "فن أرينا"
تستخدم SQLite لتخزين الأصناف والمبيعات والمستخدمين
"""
import sqlite3
import os
import sys
from datetime import datetime
from werkzeug.security import generate_password_hash

if getattr(sys, "frozen", False):
    # البرنامج شغال كـ exe (متغلف بواسطة PyInstaller) - نحفظ قاعدة البيانات جنب الـ exe نفسه
    BASE_DIR = os.path.dirname(sys.executable)
else:
    BASE_DIR = os.path.dirname(os.path.abspath(__file__))

DB_PATH = os.path.join(BASE_DIR, "fann_arena.db")


def get_connection():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def init_db():
    """إنشاء الجداول لو مش موجودة، وإضافة بيانات تجريبية أول مرة فقط"""
    conn = get_connection()
    cur = conn.cursor()

    cur.executescript(
        """
        CREATE TABLE IF NOT EXISTS categories (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL UNIQUE
        );

        CREATE TABLE IF NOT EXISTS products (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            category_id INTEGER,
            cost_price REAL NOT NULL DEFAULT 0,
            sale_price REAL NOT NULL DEFAULT 0,
            quantity REAL NOT NULL DEFAULT 0,
            unit TEXT NOT NULL DEFAULT 'قطعة',
            low_stock_threshold REAL NOT NULL DEFAULT 5,
            barcode TEXT,
            is_archived INTEGER NOT NULL DEFAULT 0,
            created_at TEXT NOT NULL DEFAULT (datetime('now')),
            FOREIGN KEY (category_id) REFERENCES categories(id)
        );

        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT NOT NULL UNIQUE,
            password TEXT NOT NULL,
            full_name TEXT NOT NULL,
            role TEXT NOT NULL DEFAULT 'كاشير',
            is_active INTEGER NOT NULL DEFAULT 1
        );

        CREATE TABLE IF NOT EXISTS sales (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            invoice_number TEXT NOT NULL,
            created_at TEXT NOT NULL DEFAULT (datetime('now')),
            subtotal REAL NOT NULL DEFAULT 0,
            discount REAL NOT NULL DEFAULT 0,
            total REAL NOT NULL DEFAULT 0,
            profit REAL NOT NULL DEFAULT 0,
            user_id INTEGER,
            FOREIGN KEY (user_id) REFERENCES users(id)
        );

        CREATE TABLE IF NOT EXISTS sale_items (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            sale_id INTEGER NOT NULL,
            product_id INTEGER NOT NULL,
            product_name TEXT NOT NULL,
            unit_price REAL NOT NULL,
            unit_cost REAL NOT NULL,
            quantity REAL NOT NULL,
            line_total REAL NOT NULL,
            FOREIGN KEY (sale_id) REFERENCES sales(id),
            FOREIGN KEY (product_id) REFERENCES products(id)
        );
        """
    )
    conn.commit()

    # بيانات تجريبية أول تشغيل فقط
    cur.execute("SELECT COUNT(*) AS c FROM categories")
    if cur.fetchone()["c"] == 0:
        seed_demo_data(conn)

    conn.close()


def seed_demo_data(conn):
    cur = conn.cursor()
    categories = ["مشروبات", "مقرمشات", "حلويات"]
    cat_ids = {}
    for c in categories:
        cur.execute("INSERT INTO categories (name) VALUES (?)", (c,))
        cat_ids[c] = cur.lastrowid

    demo_products = [
        ("مياه معدنية 600 مل", "مشروبات", 3.5, 5, 120, "زجاجة"),
        ("شيبس بطاطس", "مقرمشات", 5, 8, 40, "علبة"),
        ("عصير برتقال", "مشروبات", 8, 12, 8, "كوب"),
        ("شوكولاتة لبن", "حلويات", 12, 18, 25, "قطعة"),
        ("بسكويت سادة", "حلويات", 4, 7, 60, "علبة"),
    ]
    for name, cat, cost, price, qty, unit in demo_products:
        cur.execute(
            """INSERT INTO products (name, category_id, cost_price, sale_price, quantity, unit, low_stock_threshold)
               VALUES (?, ?, ?, ?, ?, ?, ?)""",
            (name, cat_ids[cat], cost, price, qty, unit, 10),
        )

    cur.execute(
        "INSERT INTO users (username, password, full_name, role) VALUES (?, ?, ?, ?)",
        ("admin", generate_password_hash("admin123"), "مدير النظام", "مدير"),
    )
    conn.commit()


def dict_from_row(row):
    return dict(row) if row else None


def rows_to_list(rows):
    return [dict(r) for r in rows]
