# =========================================
#  db_connection.py
#  Handles all SQLite database operations:
#  connections, queries, transactions, and
#  automatic schema creation on first run.
# =========================================

import hashlib
import logging
import os
import sys
import sqlite3

logger = logging.getLogger(__name__)


def _app_path():
    """Return the folder where the EXE (or .py script) lives."""
    if getattr(sys, 'frozen', False):
        # Running as a PyInstaller EXE — use the folder containing the EXE
        return os.path.dirname(sys.executable)
    return os.path.dirname(os.path.abspath(__file__))


def _bundle_path():
    """Return the folder where bundled data files live (temp dir for --onefile)."""
    if getattr(sys, 'frozen', False):
        return sys._MEIPASS
    return os.path.dirname(os.path.abspath(__file__))


# Database lives next to the EXE so data persists
DB_FILE = os.path.join(_app_path(), "bus_pass_system.db")

def get_db():
    conn = sqlite3.connect(DB_FILE)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    cursor = conn.cursor()
    return conn, cursor

def run_query(sql, params=None, fetch=False):
    conn, cursor = get_db()
    try:
        cursor.execute(sql, params or ())
        if fetch:
            # Convert sqlite3.Row objects to dicts for compatibility with previous MySQL code
            return [dict(row) for row in cursor.fetchall()]
        conn.commit()
        return cursor.lastrowid if cursor.lastrowid else cursor.rowcount
    except sqlite3.Error as e:
        conn.rollback()
        logger.error("Query failed: %s | Error: %s", sql.strip()[:80], e)
        raise e
    finally:
        cursor.close()
        conn.close()

def run_transaction(queries):
    """
    Execute multiple (sql, params) tuples in a single atomic transaction.
    Returns a list of lastrowid / rowcount for each statement.
    """
    conn, cursor = get_db()
    try:
        results = []
        for sql, params in queries:
            cursor.execute(sql, params or ())
            results.append(cursor.lastrowid if cursor.lastrowid else cursor.rowcount)
        conn.commit()
        return results
    except sqlite3.Error as e:
        conn.rollback()
        logger.error("Transaction failed: %s", e)
        raise e
    finally:
        cursor.close()
        conn.close()

def test_connection():
    try:
        conn = sqlite3.connect(DB_FILE)
        conn.close()
        return True
    except sqlite3.Error as e:
        logger.error("Connection test failed: %s", e)
        return False

def _hash_password(plain):
    """Same logic as auth_controller — duplicated here to avoid circular import."""
    salt   = os.urandom(32).hex()
    hashed = hashlib.sha256((salt + plain).encode()).hexdigest()
    return f"{salt}${hashed}"

def run_schema():
    """
    Reads schema.sql and creates all tables automatically.
    Sets default admin password to Admin@123 on first run.
    """
    try:
        conn = sqlite3.connect(DB_FILE)
        cursor = conn.cursor()

        schema_path = os.path.join(_bundle_path(), "schema.sql")
        with open(schema_path, "r") as f:
            sql_script = f.read()

        # execute_script handles multiple statements separated by ';'
        cursor.executescript(sql_script)
        conn.commit()

        # Set real password for default admin if still placeholder
        cursor.execute(
            "SELECT password_hash FROM users WHERE email = 'admin@bussystem.in'"
        )
        row = cursor.fetchone()
        if row and row[0] == "CHANGEME":
            hashed = _hash_password("Admin@123")
            cursor.execute(
                "UPDATE users SET password_hash = ? WHERE email = 'admin@bussystem.in'",
                (hashed,)
            )
            conn.commit()
            logger.info("Default admin password initialised.")

        conn.close()
        logger.info("All tables ready.")
        return True

    except Exception as e:
        logger.error("Schema initialisation failed: %s", e)
        return False
