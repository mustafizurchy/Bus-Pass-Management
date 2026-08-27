# =========================================
#  auth_controller.py
#  Handles user authentication (login and
#  registration) and password security using
#  SHA-256 hashing with a random salt.
# =========================================

import hashlib
import logging
import os
from db_connection import run_query

logger = logging.getLogger(__name__)


# ── Password Hashing ────────────────────

def hash_password(plain):
    """Hash password using SHA-256 with a random salt."""
    salt   = os.urandom(32).hex()
    hashed = hashlib.sha256((salt + plain).encode()).hexdigest()
    return f"{salt}${hashed}"


def verify_password(plain, stored):
    """Verify plain text password against stored salt$hash string."""
    try:
        salt, hashed = stored.split("$")
        return hashlib.sha256((salt + plain).encode()).hexdigest() == hashed
    except Exception:
        return False


# ── User DB Queries (was auth_model.py) ─

def get_user_by_email(email):
    """Fetch a single user record by email, or None if not found."""
    rows = run_query(
        "SELECT * FROM users WHERE email = ?",
        (email,), fetch=True
    )
    return rows[0] if rows else None


def email_exists(email):
    """Return True if the email is already registered."""
    rows = run_query(
        "SELECT COUNT(*) AS cnt FROM users WHERE email = ?",
        (email,), fetch=True
    )
    return rows[0]["cnt"] > 0


def mobile_exists(mobile):
    """Return True if the mobile number is already registered."""
    rows = run_query(
        "SELECT COUNT(*) AS cnt FROM users WHERE mobile = ?",
        (mobile,), fetch=True
    )
    return rows[0]["cnt"] > 0


def insert_user(full_name, email, password_hash, mobile, role, gender=None):
    """Insert a new user into the database and return the new user_id."""
    return run_query(
        """INSERT INTO users (full_name, email, password_hash, mobile, role, gender)
           VALUES (?, ?, ?, ?, ?, ?)""",
        (full_name, email, password_hash, mobile, role, gender)
    )


def get_all_commuters():
    return run_query(
        """SELECT user_id, full_name, email, mobile, gender, created_at
           FROM users WHERE role = 'commuter'
           ORDER BY created_at DESC""",
        fetch=True
    )


# ── Login / Register Logic ──────────────

def login(email, password):
    """Returns (True, user_dict) or (False, error_message)"""
    if not email.strip() or not password.strip():
        return False, "Email and password are required."

    user = get_user_by_email(email.strip().lower())
    if not user:
        return False, "No account found with this email."

    if not verify_password(password, user["password_hash"]):
        return False, "Incorrect password."

    return True, user


def register(full_name, email, password, confirm_password, mobile, gender):
    """Returns (True, user_id) or (False, error_message)"""
    full_name = full_name.strip()
    email     = email.strip().lower()
    mobile    = mobile.strip()

    if not full_name:
        return False, "Full name is required."
    if not email or "@" not in email:
        return False, "Enter a valid email address."
    if not password or len(password) < 6:
        return False, "Password must be at least 6 characters."
    if password != confirm_password:
        return False, "Passwords do not match."
    if not mobile or not mobile.isdigit() or len(mobile) != 10:
        return False, "Enter a valid 10-digit mobile number."
    if email_exists(email):
        return False, "This email is already registered."
    if mobile_exists(mobile):
        return False, "This mobile number is already registered."

    uid = insert_user(
        full_name     = full_name,
        email         = email,
        password_hash = hash_password(password),
        mobile        = mobile,
        role          = "commuter",
        gender        = gender if gender else None
    )
    return True, uid
