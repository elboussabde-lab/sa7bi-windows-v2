import sqlite3
from datetime import datetime
from pathlib import Path
from typing import List, Tuple


class LocalMemoryEngine:
    """ذاكرة محلية شفافة وقابلة للإدارة الكاملة: الحافظة، الملاحظات، المهام، وسجل العمليات."""

    def __init__(self, base_dir: Path | None = None):
        root = base_dir or Path(__file__).resolve().parents[2]
        data_dir = root / "sa7bi_data"
        data_dir.mkdir(parents=True, exist_ok=True)
        self.db_path = data_dir / "memory.db"
        self._init_db()

    def _conn(self) -> sqlite3.Connection:
        return sqlite3.connect(str(self.db_path))

    def _init_db(self) -> None:
        with self._conn() as conn:
            conn.execute(
                '''CREATE TABLE IF NOT EXISTS clipboard_history (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    content TEXT NOT NULL,
                    created_at TEXT NOT NULL
                )'''
            )
            conn.execute(
                '''CREATE TABLE IF NOT EXISTS user_notes (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    category TEXT NOT NULL,
                    content TEXT NOT NULL,
                    created_at TEXT NOT NULL
                )'''
            )
            conn.execute(
                '''CREATE TABLE IF NOT EXISTS activity_topics (
                    topic TEXT PRIMARY KEY,
                    hits INTEGER NOT NULL DEFAULT 1,
                    last_seen TEXT NOT NULL
                )'''
            )
            conn.execute(
                '''CREATE TABLE IF NOT EXISTS tasks (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    title TEXT NOT NULL,
                    done INTEGER NOT NULL DEFAULT 0,
                    created_at TEXT NOT NULL
                )'''
            )
            conn.execute(
                '''CREATE TABLE IF NOT EXISTS action_logs (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    created_at TEXT NOT NULL,
                    action_type TEXT NOT NULL,
                    target TEXT NOT NULL,
                    mode TEXT NOT NULL,
                    status TEXT NOT NULL,
                    detail TEXT NOT NULL
                )'''
            )

    # --- Clipboard Memory ---
    def save_clipboard(self, text: str) -> None:
        cleaned = (text or "").strip()
        if not cleaned or len(cleaned) < 2:
            return
        now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        with self._conn() as conn:
            row = conn.execute(
                "SELECT content FROM clipboard_history ORDER BY id DESC LIMIT 1"
            ).fetchone()
            if row and row[0] == cleaned:
                return
            conn.execute(
                "INSERT INTO clipboard_history (content, created_at) VALUES (?, ?)",
                (cleaned[:4000], now),
            )
            conn.execute(
                "DELETE FROM clipboard_history WHERE id NOT IN (SELECT id FROM clipboard_history ORDER BY id DESC LIMIT 500)"
            )

    def get_recent_clipboard(self, limit: int = 10) -> List[Tuple[int, str, str]]:
        with self._conn() as conn:
            return conn.execute(
                "SELECT id, created_at, content FROM clipboard_history ORDER BY id DESC LIMIT ?",
                (limit,),
            ).fetchall()

    def search_clipboard(self, query: str, limit: int = 10) -> List[Tuple[int, str, str]]:
        q = f"%{(query or '').strip()}%"
        with self._conn() as conn:
            return conn.execute(
                "SELECT id, created_at, content FROM clipboard_history WHERE content LIKE ? ORDER BY id DESC LIMIT ?",
                (q, limit),
            ).fetchall()

    def delete_clipboard_item(self, item_id: int) -> None:
        with self._conn() as conn:
            conn.execute("DELETE FROM clipboard_history WHERE id = ?", (item_id,))

    def clear_clipboard(self) -> None:
        with self._conn() as conn:
            conn.execute("DELETE FROM clipboard_history")

    # --- Notes & Companion Learning ---
    def remember_note(self, category: str, content: str) -> None:
        cleaned = (content or "").strip()
        if not cleaned:
            return
        now = datetime.now().strftime("%Y-%m-%d %H:%M")
        with self._conn() as conn:
            conn.execute(
                "INSERT INTO user_notes (category, content, created_at) VALUES (?, ?, ?)",
                (category.strip() or "general", cleaned[:600], now),
            )

    def list_notes(self, limit: int = 50) -> List[Tuple[int, str, str, str]]:
        with self._conn() as conn:
            return conn.execute(
                "SELECT id, category, content, created_at FROM user_notes ORDER BY id DESC LIMIT ?",
                (limit,),
            ).fetchall()

    def delete_note(self, note_id: int) -> None:
        with self._conn() as conn:
            conn.execute("DELETE FROM user_notes WHERE id = ?", (note_id,))

    def clear_all_memory(self) -> None:
        with self._conn() as conn:
            conn.execute("DELETE FROM user_notes")
            conn.execute("DELETE FROM activity_topics")
            conn.execute("DELETE FROM clipboard_history")

    # --- Local Tasks ---
    def add_task(self, title: str) -> int:
        now = datetime.now().strftime("%Y-%m-%d %H:%M")
        with self._conn() as conn:
            cur = conn.execute(
                "INSERT INTO tasks (title, done, created_at) VALUES (?, 0, ?)",
                (title.strip()[:300], now),
            )
            return int(cur.lastrowid)

    def list_tasks(self, include_done: bool = False) -> List[Tuple[int, str, int, str]]:
        with self._conn() as conn:
            if include_done:
                return conn.execute(
                    "SELECT id, title, done, created_at FROM tasks ORDER BY done ASC, id DESC LIMIT 30"
                ).fetchall()
            return conn.execute(
                "SELECT id, title, done, created_at FROM tasks WHERE done = 0 ORDER BY id DESC LIMIT 30"
            ).fetchall()

    def complete_task(self, task_id: int) -> None:
        with self._conn() as conn:
            conn.execute("UPDATE tasks SET done = 1 WHERE id = ?", (task_id,))

    def delete_task(self, task_id: int) -> None:
        with self._conn() as conn:
            conn.execute("DELETE FROM tasks WHERE id = ?", (task_id,))

    # --- Transparent Action Audit Log ---
    def log_action(self, action_type: str, target: str, mode: str, status: str, detail: str = "") -> None:
        now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        with self._conn() as conn:
            conn.execute(
                "INSERT INTO action_logs (created_at, action_type, target, mode, status, detail) VALUES (?, ?, ?, ?, ?, ?)",
                (now, action_type, target[:200], mode, status, detail[:400]),
            )
            conn.execute(
                "DELETE FROM action_logs WHERE id NOT IN (SELECT id FROM action_logs ORDER BY id DESC LIMIT 300)"
            )

    def list_action_logs(self, limit: int = 80) -> List[Tuple[int, str, str, str, str, str, str]]:
        with self._conn() as conn:
            return conn.execute(
                "SELECT id, created_at, action_type, target, mode, status, detail FROM action_logs ORDER BY id DESC LIMIT ?",
                (limit,),
            ).fetchall()

    def clear_action_logs(self) -> None:
        with self._conn() as conn:
            conn.execute("DELETE FROM action_logs")

    def log_activity_from_message(self, user_text: str) -> None:
        t = (user_text or "").lower()
        topic_keywords = {
            "البرمجة والتطوير": ("كود", "برمجة", "python", "javascript", "api", "خطأ", "bug", "تطبيق"),
            "الدراسة والدروس": ("درس", "امتحان", "pdf", "شرح", "ملخص", "تمرين", "دراسة"),
            "الترجمة واللغات": ("ترجم", "ترجمة", "translate", "english", "فرنسية"),
            "البريد والعمل": ("gmail", "إيميل", "بريد", "رسالة", "مشروع", "عمل"),
            "الأهداف والتطوير الذاتي": ("أريد أن أصبح", "هدفي", "حلمي", "مستقبلي", "تنظيم", "يومي", "نصيحة"),
            "الصور والتصميم": ("صورة", "تصميم", "شاشة", "لون"),
        }
        now = datetime.now().strftime("%Y-%m-%d %H:%M")
        with self._conn() as conn:
            for topic, words in topic_keywords.items():
                if any(w in t for w in words):
                    conn.execute(
                        '''INSERT INTO activity_topics (topic, hits, last_seen) VALUES (?, 1, ?)
                           ON CONFLICT(topic) DO UPDATE SET hits = hits + 1, last_seen = excluded.last_seen''',
                        (topic, now),
                    )
            if any(p in t for p in ("أريد أن أصبح", "بغيت نولي", "هدفي", "حلمي", "my goal", "i want to become")):
                conn.execute(
                    "INSERT INTO user_notes (category, content, created_at) VALUES ('goal', ?, ?)",
                    (user_text.strip()[:400], now),
                )

    def build_companion_context(self) -> str:
        with self._conn() as conn:
            topics = conn.execute(
                "SELECT topic, hits FROM activity_topics ORDER BY hits DESC LIMIT 4"
            ).fetchall()
            notes = conn.execute(
                "SELECT category, content FROM user_notes ORDER BY id DESC LIMIT 6"
            ).fetchall()
            tasks = conn.execute(
                "SELECT id, title FROM tasks WHERE done = 0 ORDER BY id DESC LIMIT 5"
            ).fetchall()
            recent_clip = conn.execute(
                "SELECT content FROM clipboard_history ORDER BY id DESC LIMIT 2"
            ).fetchall()

        parts = []
        if topics:
            parts.append("اهتمامات المستخدم: " + "، ".join(f"{t} ({h})" for t, h in topics))
        if notes:
            parts.append("ملاحظات وأهداف محفوظة: " + " | ".join(f"[{c}] {txt}" for c, txt in notes))
        if tasks:
            parts.append("مهام حالية مفتوحة: " + " | ".join(f"#{tid} {title}" for tid, title in tasks))
        if recent_clip:
            parts.append("آخر ما نُسخ في الحافظة: " + " | ".join(r[0][:90].replace("\n", " ") for r in recent_clip))
        return "\n".join(parts)
