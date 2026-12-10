import sqlite3
from datetime import datetime
from config import DB_PATH


class OriDatabase:
    def __init__(self, db_path=DB_PATH):
        self.db_path = str(db_path)
        try:
            self.init_db()
        except sqlite3.OperationalError:
            from config import BASE_DIR
            self.db_path = str(BASE_DIR / "database" / "ori_history.db")
            self.init_db()

    def init_db(self):
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS task_history (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                timestamp TEXT,
                command_text TEXT,
                action_taken TEXT,
                status TEXT DEFAULT 'SUCCESS'
            )
        """)

        # Purane database mein 'status' column missing ho toh auto-add karein
        cursor.execute("PRAGMA table_info(task_history)")
        columns = [col[1] for col in cursor.fetchall()]
        if "status" not in columns:
            cursor.execute("ALTER TABLE task_history ADD COLUMN status TEXT DEFAULT 'SUCCESS'")

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS system_logs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                timestamp TEXT,
                event_type TEXT,
                message TEXT
            )
        """)

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS user_memory (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                category TEXT DEFAULT 'preference',
                key_fact TEXT UNIQUE,
                value_fact TEXT,
                created_at TEXT,
                updated_at TEXT
            )
        """)

        conn.commit()
        conn.close()

    def log_task(self, command_text: str, action_taken: str, status: str = "SUCCESS"):
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        cursor.execute(
            "INSERT INTO task_history (timestamp, command_text, action_taken, status) VALUES (?, ?, ?, ?)",
            (ts, command_text, action_taken, status)
        )
        conn.commit()
        conn.close()

    def log_event(self, event_type: str, message: str):
        """event_type: 'WAKE_UP', 'INFO', 'ERROR'"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        cursor.execute(
            "INSERT INTO system_logs (timestamp, event_type, message) VALUES (?, ?, ?)",
            (ts, event_type, message)
        )
        conn.commit()
        conn.close()

    def get_stats(self) -> dict:
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        cursor.execute("SELECT COUNT(*) FROM system_logs WHERE event_type = 'WAKE_UP'")
        wake_count = cursor.fetchone()[0]

        cursor.execute("SELECT COUNT(*) FROM task_history")
        task_count = cursor.fetchone()[0]

        cursor.execute("SELECT COUNT(*) FROM system_logs WHERE event_type = 'ERROR'")
        error_count = cursor.fetchone()[0]
        conn.close()
        return {"wake_ups": wake_count, "tasks": task_count, "errors": error_count}

    def get_recent_tasks(self, limit: int = 50) -> list:
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        cursor.execute(
            "SELECT timestamp, command_text, action_taken, COALESCE(status, 'SUCCESS') FROM task_history ORDER BY id DESC LIMIT ?",
            (limit,)
        )
        rows = cursor.fetchall()
        conn.close()
        return rows

    def get_recent_logs(self, limit: int = 60) -> list:
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        cursor.execute(
            "SELECT timestamp, event_type, message FROM system_logs ORDER BY id DESC LIMIT ?",
            (limit,)
        )
        rows = cursor.fetchall()
        conn.close()
        return rows

    # ==========================================
    # PERSISTENT LONG-TERM MEMORY METHODS
    # ==========================================
    def save_memory(self, key_fact: str, value_fact: str, category: str = "preference"):
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        cursor.execute("""
            INSERT INTO user_memory (category, key_fact, value_fact, created_at, updated_at)
            VALUES (?, ?, ?, ?, ?)
            ON CONFLICT(key_fact) DO UPDATE SET
                value_fact = excluded.value_fact,
                category = excluded.category,
                updated_at = excluded.updated_at
        """, (category, key_fact.strip().lower(), value_fact.strip(), now, now))
        conn.commit()
        conn.close()

    def get_all_memories(self) -> list[dict]:
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        cursor.execute("SELECT key_fact, value_fact, category FROM user_memory ORDER BY id ASC")
        rows = cursor.fetchall()
        conn.close()
        return [{"key": r[0], "value": r[1], "category": r[2]} for r in rows]

    def delete_memory(self, key_fact: str) -> bool:
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        cursor.execute("DELETE FROM user_memory WHERE key_fact LIKE ?", (f"%{key_fact.strip().lower()}%",))
        deleted = cursor.rowcount > 0
        conn.commit()
        conn.close()
        return deleted

    def clear_all_memories(self):
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        cursor.execute("DELETE FROM user_memory")
        conn.commit()
        conn.close()

    def get_memory_context(self) -> str:
        memories = self.get_all_memories()
        if not memories:
            return ""
        lines = ["[Known User Preferences & Facts from Long-Term Memory]:"]
        for m in memories:
            lines.append(f"- {m['key'].title()}: {m['value']}")
        return "\n".join(lines)
