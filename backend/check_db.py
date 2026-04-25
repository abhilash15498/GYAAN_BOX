import sqlite3
import sys
import os

try:
    print(f"DB exists: {os.path.exists('data/db.sqlite')}")
    conn = sqlite3.connect('data/db.sqlite')
    res = conn.execute("SELECT name FROM sqlite_master WHERE type='table';").fetchall()
    print("Tables:", res)
except Exception as e:
    print(e)
