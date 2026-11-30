import sqlite3

import config

SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    username TEXT UNIQUE NOT NULL,
    password_hash TEXT NOT NULL,
    role TEXT NOT NULL CHECK (role IN ('admin', 'staff')),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS faqs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    question TEXT NOT NULL,
    answer TEXT NOT NULL,
    category TEXT DEFAULT '',
    keywords TEXT DEFAULT '',
    is_active INTEGER DEFAULT 1,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS knowledge_base (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    title TEXT NOT NULL,
    content TEXT NOT NULL,
    category TEXT DEFAULT '',
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS conversations (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    session_id TEXT NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS messages (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    conversation_id INTEGER NOT NULL REFERENCES conversations(id),
    role TEXT NOT NULL CHECK (role IN ('customer', 'bot', 'staff')),
    content TEXT NOT NULL,
    answered INTEGER DEFAULT 1,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS feedback (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    message_id INTEGER NOT NULL REFERENCES messages(id),
    rating INTEGER NOT NULL CHECK (rating IN (-1, 1)),
    comment TEXT DEFAULT '',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS escalations (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    conversation_id INTEGER NOT NULL REFERENCES conversations(id),
    question TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'open' CHECK (status IN ('open', 'resolved')),
    staff_response TEXT DEFAULT '',
    resolved_by TEXT DEFAULT '',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    resolved_at TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_messages_conversation ON messages(conversation_id);
CREATE INDEX IF NOT EXISTS idx_escalations_status ON escalations(status);
"""

SEED_FAQS = [
    ("What services do you provide?",
     "We provide customer support services including order tracking, refunds, product information, and technical assistance.",
     "general", "services offer provide"),
    ("What are your working hours?",
     "Our support team is available Monday to Friday, 9:00 AM to 6:00 PM.",
     "general", "hours working time open"),
    ("How can I cancel my order?",
     "You can cancel your order within 24 hours of placing it by visiting your account page or contacting support.",
     "orders", "cancel order"),
    ("How can I request a refund?",
     "To request a refund, go to your order history, select the order, and click 'Request Refund'. Refunds are processed within 5-7 business days.",
     "billing", "refund money return"),
    ("How can I contact support?",
     "You can reach us via this chat, email at support@example.com, or phone at +1-800-555-0100.",
     "general", "contact support email phone"),
    ("How do I track my order?",
     "You can track your order in your account dashboard under 'My Orders', or ask me and I'll help you find it.",
     "orders", "track order shipping status"),
]

SEED_KB = [
    ("Company Overview", "SmartCare provides AI-powered customer support solutions for businesses of all sizes.", "general"),
    ("Shipping Policy", "Orders ship within 2 business days. Standard shipping takes 5-7 days; express shipping takes 2-3 days.", "orders"),
    ("Return Policy", "Items can be returned within 30 days of delivery in their original condition for a full refund.", "billing"),
    ("Privacy Policy", "We never share your personal data with third parties. All data is stored securely and encrypted.", "legal"),
]


def get_connection():
    conn = sqlite3.connect(config.DATABASE)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def init_db():
    conn = get_connection()
    conn.executescript(SCHEMA)

    # Default admin account (admin / admin123) - change in production
    import hashlib
    conn.execute(
        "INSERT OR IGNORE INTO users (username, password_hash, role) VALUES (?, ?, ?)",
        ("admin", hashlib.sha256("admin123".encode()).hexdigest(), "admin"),
    )
    conn.execute(
        "INSERT OR IGNORE INTO users (username, password_hash, role) VALUES (?, ?, ?)",
        ("staff", hashlib.sha256("staff123".encode()).hexdigest(), "staff"),
    )

    faq_count = conn.execute("SELECT COUNT(*) AS c FROM faqs").fetchone()["c"]
    if faq_count == 0:
        conn.executemany(
            "INSERT INTO faqs (question, answer, category, keywords) VALUES (?, ?, ?, ?)",
            SEED_FAQS,
        )
    kb_count = conn.execute("SELECT COUNT(*) AS c FROM knowledge_base").fetchone()["c"]
    if kb_count == 0:
        conn.executemany(
            "INSERT INTO knowledge_base (title, content, category) VALUES (?, ?, ?)",
            SEED_KB,
        )
    conn.commit()
    conn.close()
