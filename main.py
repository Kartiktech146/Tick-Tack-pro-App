import os
import sqlite3
from datetime import datetime, date
from typing import Optional
from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

app = FastAPI(title="TickTick Full-Stack Pro")
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(BASE_DIR, "ticktick.db")
STATIC_DIR = os.path.join(BASE_DIR, "static")


def get_db():
    conn = sqlite3.connect(DB_PATH, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    with get_db() as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS tasks (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                title TEXT NOT NULL,
                notes TEXT DEFAULT '',
                list_name TEXT DEFAULT 'Inbox',
                priority INTEGER DEFAULT 0,
                due_date TEXT DEFAULT '',
                due_time TEXT DEFAULT '',
                reminder_sent INTEGER DEFAULT 0,
                completed INTEGER DEFAULT 0,
                created_at TEXT NOT NULL
            )
        """)
        conn.execute("""
            CREATE TABLE IF NOT EXISTS habits (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                emoji TEXT DEFAULT '✅',
                time_of_day TEXT DEFAULT 'Morning',
                created_at TEXT NOT NULL
            )
        """)
        conn.execute("""
            CREATE TABLE IF NOT EXISTS habit_logs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                habit_id INTEGER NOT NULL,
                log_date TEXT NOT NULL,
                UNIQUE(habit_id, log_date),
                FOREIGN KEY(habit_id) REFERENCES habits(id) ON DELETE CASCADE
            )
        """)
        conn.execute("""
            CREATE TABLE IF NOT EXISTS pomodoro_sessions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                task_title TEXT DEFAULT 'Deep Focus',
                duration_minutes INTEGER NOT NULL,
                completed_at TEXT NOT NULL
            )
        """)

        count = conn.execute("SELECT COUNT(*) FROM habits").fetchone()[0]
        if count == 0:
            today_str = date.today().isoformat()
            starter_habits = [
                ("Morning Hydration (500ml)", "💧", "Morning", today_str),
                ("45-Min Deep Study / Coding", "💻", "Afternoon", today_str),
                ("Evening Walk / Stretch", "🏃", "Evening", today_str),
            ]
            conn.executemany(
                "INSERT INTO habits (name, emoji, time_of_day, created_at) VALUES (?, ?, ?, ?)",
                starter_habits,
            )


init_db()


class TaskCreate(BaseModel):
    title: str
    notes: str = ""
    list_name: str = "Inbox"
    priority: int = 0
    due_date: str = ""
    due_time: str = ""


class TaskUpdate(BaseModel):
    title: Optional[str] = None
    notes: Optional[str] = None
    list_name: Optional[str] = None
    priority: Optional[int] = None
    due_date: Optional[str] = None
    due_time: Optional[str] = None
    reminder_sent: Optional[int] = None
    completed: Optional[int] = None


class HabitCreate(BaseModel):
    name: str
    emoji: str = "✅"
    time_of_day: str = "Morning"


class HabitToggle(BaseModel):
    log_date: str


class PomodoroCreate(BaseModel):
    task_title: str = "Deep Focus"
    duration_minutes: int = 25


os.makedirs(STATIC_DIR, exist_ok=True)
app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")


@app.get("/")
def serve_index():
    return FileResponse(os.path.join(STATIC_DIR, "index.html"))


@app.get("/api/tasks")
def list_tasks():
    with get_db() as conn:
        rows = conn.execute(
            "SELECT * FROM tasks ORDER BY completed ASC, priority DESC, id DESC"
        ).fetchall()
        return [dict(r) for r in rows]


@app.post("/api/tasks")
def create_task(task: TaskCreate):
    now_iso = datetime.now().isoformat(timespec="seconds")
    with get_db() as conn:
        cur = conn.execute(
            """
            INSERT INTO tasks (title, notes, list_name, priority, due_date, due_time, reminder_sent, completed, created_at)
            VALUES (?, ?, ?, ?, ?, ?, 0, 0, ?)
            """,
            (
                task.title.strip(),
                task.notes,
                task.list_name,
                task.priority,
                task.due_date,
                task.due_time,
                now_iso,
            ),
        )
        row = conn.execute("SELECT * FROM tasks WHERE id = ?", (cur.lastrowid,)).fetchone()
        return dict(row)


@app.patch("/api/tasks/{task_id}")
def update_task(task_id: int, updates: TaskUpdate):
    fields = updates.model_dump(exclude_unset=True)
    if not fields:
        raise HTTPException(status_code=400, detail="No fields provided")

    if ("due_date" in fields or "due_time" in fields) and "reminder_sent" not in fields:
        fields["reminder_sent"] = 0

    set_clause = ", ".join(f"{k} = ?" for k in fields.keys())
    values = list(fields.values()) + [task_id]

    with get_db() as conn:
        cur = conn.execute(f"UPDATE tasks SET {set_clause} WHERE id = ?", values)
        if cur.rowcount == 0:
            raise HTTPException(status_code=404, detail="Task not found")
        row = conn.execute("SELECT * FROM tasks WHERE id = ?", (task_id,)).fetchone()
        return dict(row)


@app.delete("/api/tasks/{task_id}")
def delete_task(task_id: int):
    with get_db() as conn:
        cur = conn.execute("DELETE FROM tasks WHERE id = ?", (task_id,))
        if cur.rowcount == 0:
            raise HTTPException(status_code=404, detail="Task not found")
        return {"deleted": task_id}


@app.get("/api/reminders/due")
def get_due_reminders():
    now = datetime.now()
    today_str = now.strftime("%Y-%m-%d")
    current_time_str = now.strftime("%H:%M")

    with get_db() as conn:
        rows = conn.execute(
            """
            SELECT * FROM tasks
            WHERE completed = 0
              AND reminder_sent = 0
              AND due_date != ''
              AND due_time != ''
              AND (due_date < ? OR (due_date = ? AND due_time <= ?))
            """,
            (today_str, today_str, current_time_str),
        ).fetchall()
        return [dict(r) for r in rows]


@app.get("/api/habits")
def list_habits():
    with get_db() as conn:
        habits = [dict(r) for r in conn.execute("SELECT * FROM habits ORDER BY id ASC").fetchall()]
        for h in habits:
            logs = conn.execute(
                "SELECT log_date FROM habit_logs WHERE habit_id = ? ORDER BY log_date DESC",
                (h["id"],),
            ).fetchall()
            h["completed_dates"] = [l["log_date"] for l in logs]
        return habits


@app.post("/api/habits")
def create_habit(habit: HabitCreate):
    now_str = date.today().isoformat()
    with get_db() as conn:
        cur = conn.execute(
            "INSERT INTO habits (name, emoji, time_of_day, created_at) VALUES (?, ?, ?, ?)",
            (habit.name.strip(), habit.emoji or "✅", habit.time_of_day, now_str),
        )
        row = dict(conn.execute("SELECT * FROM habits WHERE id = ?", (cur.lastrowid,)).fetchone())
        row["completed_dates"] = []
        return row


@app.post("/api/habits/{habit_id}/toggle")
def toggle_habit(habit_id: int, payload: HabitToggle):
    with get_db() as conn:
        existing = conn.execute(
            "SELECT id FROM habit_logs WHERE habit_id = ? AND log_date = ?",
            (habit_id, payload.log_date),
        ).fetchone()
        if existing:
            conn.execute("DELETE FROM habit_logs WHERE id = ?", (existing["id"],))
            state = False
        else:
            conn.execute(
                "INSERT INTO habit_logs (habit_id, log_date) VALUES (?, ?)",
                (habit_id, payload.log_date),
            )
            state = True
        return {"habit_id": habit_id, "log_date": payload.log_date, "completed": state}


@app.delete("/api/habits/{habit_id}")
def delete_habit(habit_id: int):
    with get_db() as conn:
        conn.execute("DELETE FROM habit_logs WHERE habit_id = ?", (habit_id,))
        conn.execute("DELETE FROM habits WHERE id = ?", (habit_id,))
        return {"deleted": habit_id}


@app.get("/api/pomodoro/stats")
def pomodoro_stats():
    today_prefix = date.today().isoformat()
    with get_db() as conn:
        rows = conn.execute(
            "SELECT * FROM pomodoro_sessions WHERE completed_at LIKE ? ORDER BY id DESC",
            (f"{today_prefix}%",),
        ).fetchall()
        sessions = [dict(r) for r in rows]
        total_minutes = sum(s["duration_minutes"] for s in sessions)
        return {
            "today_sessions": len(sessions),
            "today_minutes": total_minutes,
            "recent": sessions[:10],
        }


@app.post("/api/pomodoro")
def log_pomodoro(session: PomodoroCreate):
    now_iso = datetime.now().isoformat(timespec="seconds")
    with get_db() as conn:
        conn.execute(
            "INSERT INTO pomodoro_sessions (task_title, duration_minutes, completed_at) VALUES (?, ?, ?)",
            (session.task_title, session.duration_minutes, now_iso),
        )
    return pomodoro_stats()
