import os
import time
import psycopg2
from contextlib import contextmanager

DB_URL = os.getenv("DATABASE_URL")  # Railway подставит это автоматически


@contextmanager
def get_conn():
    conn = psycopg2.connect(DB_URL)
    try:
        yield conn
    finally:
        conn.close()

def wait_for_db(retries: int = 20, delay: int = 3):
    for i in range(retries):
        try:
            conn = psycopg2.connect(DB_URL)
            conn.close()
            print("Database is ready!")
            return
        except Exception as e:
            print(f"Database not ready (try {i+1}/{retries}): {e}")
            time.sleep(delay)
    raise Exception("Could not connect to the database")


def init_db():
    """Создание таблиц, если их нет"""
    with get_conn() as conn:
        with conn.cursor() as cur:
            cur.execute("""
                CREATE TABLE IF NOT EXISTS reminders (
                    id SERIAL PRIMARY KEY,
                    user_id BIGINT NOT NULL,
                    medicine TEXT NOT NULL,
                    time TEXT NOT NULL,         -- HH:MM
                    timezone TEXT NOT NULL DEFAULT 'Europe/Berlin',
                    active BOOLEAN NOT NULL DEFAULT TRUE
                );
            """)

            cur.execute("""
                CREATE TABLE IF NOT EXISTS sent_log (
                    id SERIAL PRIMARY KEY,
                    reminder_id INTEGER NOT NULL REFERENCES reminders(id) ON DELETE CASCADE,
                    sent_on DATE NOT NULL       -- YYYY-MM-DD
                );
            """)

            cur.execute("""
                CREATE TABLE IF NOT EXISTS taken_log (
                    id SERIAL PRIMARY KEY,
                    reminder_id INTEGER NOT NULL REFERENCES reminders(id) ON DELETE CASCADE,
                    taken_at TIMESTAMP NOT NULL -- ISO timestamp
                );
            """)

            conn.commit()


def add_reminder(user_id: int, medicine: str, time_hhmm: str, timezone: str):
    with get_conn() as conn:
        with conn.cursor() as cur:
            cur.execute(
                "INSERT INTO reminders(user_id, medicine, time, timezone) VALUES (%s, %s, %s, %s) RETURNING id",
                (user_id, medicine, time_hhmm, timezone),
            )
            reminder_id = cur.fetchone()[0]
            conn.commit()
            return reminder_id


def list_reminders(user_id: int):
    with get_conn() as conn:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT id, medicine, time, timezone, active FROM reminders WHERE user_id=%s ORDER BY time",
                (user_id,),
            )
            return cur.fetchall()


def list_all_reminders():
    """Получить все напоминания"""
    with get_conn() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT id, user_id, medicine, time, timezone, active FROM reminders")
            return cur.fetchall()


def delete_reminder_by_name(user_id: int, name: str) -> int:
    with get_conn() as conn:
        with conn.cursor() as cur:
            cur.execute(
                "DELETE FROM reminders WHERE user_id=%s AND medicine=%s",
                (user_id, name),
            )
            deleted = cur.rowcount
            conn.commit()
            return deleted


def set_timezone(user_id: int, tz: str):
    with get_conn() as conn:
        with conn.cursor() as cur:
            cur.execute("UPDATE reminders SET timezone=%s WHERE user_id=%s", (tz, user_id))
            conn.commit()


def get_timezone(user_id: int):
    with get_conn() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT timezone FROM reminders WHERE user_id=%s LIMIT 1", (user_id,))
            row = cur.fetchone()
            return row[0] if row and row[0] else None


def mark_taken(reminder_id: int, taken_at_iso: str):
    with get_conn() as conn:
        with conn.cursor() as cur:
            cur.execute(
                "INSERT INTO taken_log(reminder_id, taken_at) VALUES (%s, %s)",
                (reminder_id, taken_at_iso),
            )
            conn.commit()


def get_stats(user_id: int):
    with get_conn() as conn:
        with conn.cursor() as cur:
            # всего напоминаний у пользователя
            cur.execute("SELECT COUNT(*) FROM reminders WHERE user_id=%s", (user_id,))
            total = cur.fetchone()[0]

            # сколько реально отмечено как принято
            cur.execute("""
                SELECT COUNT(*)
                FROM taken_log t
                JOIN reminders r ON t.reminder_id = r.id
                WHERE r.user_id=%s
            """, (user_id,))
            taken = cur.fetchone()[0]

            return total, taken


def get_history(user_id: int, limit: int = 10):
    with get_conn() as conn:
        with conn.cursor() as cur:
            cur.execute("""
                SELECT t.taken_at, r.medicine
                FROM taken_log t
                JOIN reminders r ON r.id = t.reminder_id
                WHERE r.user_id=%s
                ORDER BY t.taken_at DESC
                LIMIT %s
            """, (user_id, limit))
            return cur.fetchall()
