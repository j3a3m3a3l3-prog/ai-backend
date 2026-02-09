import sqlite3
import json

def get_db():
    conn = sqlite3.connect("app.db")
    return conn

def init_db():
    conn = get_db()
    conn.execute("""
        CREATE TABLE IF NOT EXISTS items (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            vector TEXT
        )
    """)
    conn.commit()
    conn.close()