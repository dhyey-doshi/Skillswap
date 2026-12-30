"""MySQL database connection helper for SkillSwap."""

import os
import mysql.connector
from mysql.connector import Error


def get_db_connection():
    """Create and return a MySQL connection using environment variables."""
    config = {
        "host": os.getenv("DB_HOST", "localhost"),
        "port": int(os.getenv("DB_PORT", "3306")),
        "user": os.getenv("DB_USER", "root"),
        "password": os.getenv("DB_PASSWORD", ""),
        "database": os.getenv("DB_NAME", "skillswap"),
    }

    ssl_ca = os.getenv("DB_SSL_CA", "").strip()
    if ssl_ca:
        config["ssl_ca"] = ssl_ca
        config["ssl_verify_cert"] = True

    return mysql.connector.connect(**config)


def check_db_health():
    """Verify database connectivity and return (ok, detail)."""
    conn = None
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT 1")
        cursor.fetchone()
        cursor.close()
        return True, "connected"
    except Error as exc:
        return False, str(exc)
    finally:
        if conn is not None and conn.is_connected():
            conn.close()
