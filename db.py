import os
import sqlite3
import threading

DB_PATH = os.environ.get(
    'COMPANYMINER_DB',
    os.path.join(os.path.dirname(os.path.abspath(__file__)), 'firmy.sqlite')
)
SCHEMA_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'schema.sql')

_init_lock = threading.Lock()
_initialized = False


def connect():
    conn = sqlite3.connect(DB_PATH, timeout=30.0, isolation_level='DEFERRED')
    conn.execute('PRAGMA journal_mode = WAL')
    conn.execute('PRAGMA synchronous = NORMAL')
    conn.execute('PRAGMA foreign_keys = ON')
    conn.execute('PRAGMA busy_timeout = 30000')
    return conn


def init_db():
    global _initialized
    with _init_lock:
        if _initialized:
            return
        with open(SCHEMA_PATH, 'r', encoding='utf-8') as f:
            schema = f.read()
        conn = connect()
        try:
            conn.executescript(schema)
            conn.commit()
        finally:
            conn.close()
        _initialized = True
