from fastmcp import FastMCP
import sqlite3
from pathlib import Path
from datetime import datetime, date

DB_PATH = Path(__file__).parent / "tasks.db"

mcp = FastMCP("Task Manager")


def get_db() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db() -> None:
    with get_db() as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS tasks (
                id          INTEGER PRIMARY KEY AUTOINCREMENT,
                title       TEXT    NOT NULL,
                description TEXT    DEFAULT '',
                status      TEXT    DEFAULT 'todo',
                priority    TEXT    DEFAULT 'medium',
                due_date    TEXT    DEFAULT NULL,
                created_at  TEXT    NOT NULL,
                updated_at  TEXT    NOT NULL
            )
        """)
        # Migrate existing tables that don't have due_date yet
        try:
            conn.execute("ALTER TABLE tasks ADD COLUMN due_date TEXT DEFAULT NULL")
        except sqlite3.OperationalError:
            pass  # Column already exists
        conn.commit()


def _format_due(due_date: str | None) -> str:
    """Return a human-readable due date string with overdue flag."""
    if not due_date:
        return ""
    try:
        due = date.fromisoformat(due_date)
        today = date.today()
        diff = (due - today).days
        if diff < 0:
            return f"  ⚠️  OVERDUE by {abs(diff)} day{'s' if abs(diff) != 1 else ''} (due {due_date})"
        elif diff == 0:
            return f"  🔔 Due TODAY ({due_date})"
        elif diff == 1:
            return f"  📅 Due TOMORROW ({due_date})"
        else:
            return f"  📅 Due in {diff} days ({due_date})"
    except ValueError:
        return f"  📅 Due: {due_date}"


init_db()


@mcp.tool()
def add_task(
    title: str,
    description: str = "",
    priority: str = "medium",
    due_date: str = None,
) -> str:
    """Create a new task.
    - priority: low | medium | high
    - due_date: ISO format date string, e.g. 2026-05-25 (optional)
    """
    now = datetime.now().isoformat()
    with get_db() as conn:
        cur = conn.execute(
            "INSERT INTO tasks (title, description, status, priority, due_date, created_at, updated_at)"
            " VALUES (?, ?, 'todo', ?, ?, ?, ?)",
            (title, description, priority, due_date, now, now),
        )
        conn.commit()
        task_id = cur.lastrowid
    due_str = f" | due {due_date}" if due_date else ""
    return f"Task #{task_id} created: {title}{due_str}"


@mcp.tool()
def list_tasks(status: str = "all") -> str:
    """List tasks filtered by status. status: all | todo | in_progress | done.
    Overdue tasks are flagged with ⚠️.
    """
    with get_db() as conn:
        if status == "all":
            rows = conn.execute(
                "SELECT * FROM tasks ORDER BY"
                " CASE priority WHEN 'high' THEN 0 WHEN 'medium' THEN 1 ELSE 2 END,"
                " due_date ASC NULLS LAST, created_at ASC"
            ).fetchall()
        else:
            rows = conn.execute(
                "SELECT * FROM tasks WHERE status = ? ORDER BY"
                " CASE priority WHEN 'high' THEN 0 WHEN 'medium' THEN 1 ELSE 2 END,"
                " due_date ASC NULLS LAST, created_at ASC",
                (status,),
            ).fetchall()

    if not rows:
        return f"No tasks found (status={status})"

    lines = []
    for r in rows:
        due_str = _format_due(r["due_date"])
        lines.append(
            f"[#{r['id']}] {r['title']}  |  {r['status']}  |  {r['priority']} priority{due_str}"
        )
        if r["description"]:
            lines.append(f"        {r['description']}")
    return "\n".join(lines)


@mcp.tool()
def get_task(task_id: int) -> str:
    """Get full details for a task by its ID."""
    with get_db() as conn:
        row = conn.execute("SELECT * FROM tasks WHERE id = ?", (task_id,)).fetchone()
    if not row:
        return f"Task #{task_id} not found."
    due_str = _format_due(row["due_date"])
    return (
        f"ID:          {row['id']}\n"
        f"Title:       {row['title']}\n"
        f"Description: {row['description']}\n"
        f"Status:      {row['status']}\n"
        f"Priority:    {row['priority']}\n"
        f"Due date:    {row['due_date'] or 'none'}{due_str}\n"
        f"Created:     {row['created_at']}\n"
        f"Updated:     {row['updated_at']}"
    )


@mcp.tool()
def update_task(
    task_id: int,
    title: str = None,
    description: str = None,
    status: str = None,
    priority: str = None,
    due_date: str = None,
) -> str:
    """Update one or more fields on a task.
    - status: todo | in_progress | done
    - priority: low | medium | high
    - due_date: ISO format date e.g. 2026-05-25, or pass 'none' to clear it
    """
    now = datetime.now().isoformat()
    with get_db() as conn:
        row = conn.execute("SELECT * FROM tasks WHERE id = ?", (task_id,)).fetchone()
        if not row:
            return f"Task #{task_id} not found."
        new_due = None if due_date == "none" else (due_date if due_date is not None else row["due_date"])
        conn.execute(
            "UPDATE tasks SET title=?, description=?, status=?, priority=?, due_date=?, updated_at=? WHERE id=?",
            (
                title if title is not None else row["title"],
                description if description is not None else row["description"],
                status if status is not None else row["status"],
                priority if priority is not None else row["priority"],
                new_due,
                now,
                task_id,
            ),
        )
        conn.commit()
    return f"Task #{task_id} updated."


@mcp.tool()
def delete_task(task_id: int) -> str:
    """Permanently delete a task by ID."""
    with get_db() as conn:
        result = conn.execute("DELETE FROM tasks WHERE id = ?", (task_id,))
        conn.commit()
    if result.rowcount == 0:
        return f"Task #{task_id} not found."
    return f"Task #{task_id} deleted."


@mcp.tool()
def get_overdue_tasks() -> str:
    """Return all incomplete tasks whose due date has already passed."""
    today = date.today().isoformat()
    with get_db() as conn:
        rows = conn.execute(
            "SELECT * FROM tasks"
            " WHERE due_date IS NOT NULL AND due_date < ? AND status != 'done'"
            " ORDER BY due_date ASC",
            (today,),
        ).fetchall()
    if not rows:
        return "No overdue tasks!"
    lines = ["Overdue tasks:"]
    for r in rows:
        due_str = _format_due(r["due_date"])
        lines.append(f"[#{r['id']}] {r['title']}  |  {r['priority']} priority{due_str}")
        if r["description"]:
            lines.append(f"        {r['description']}")
    return "\n".join(lines)


@mcp.tool()
def get_due_soon(days: int = 3) -> str:
    """Return incomplete tasks due within the next N days (default 3).
    Includes tasks due today.
    """
    from datetime import timedelta
    today = date.today()
    cutoff = (today + timedelta(days=days)).isoformat()
    today_str = today.isoformat()
    with get_db() as conn:
        rows = conn.execute(
            "SELECT * FROM tasks"
            " WHERE due_date IS NOT NULL AND due_date >= ? AND due_date <= ? AND status != 'done'"
            " ORDER BY due_date ASC, CASE priority WHEN 'high' THEN 0 WHEN 'medium' THEN 1 ELSE 2 END",
            (today_str, cutoff),
        ).fetchall()
    if not rows:
        return f"No tasks due in the next {days} day{'s' if days != 1 else ''}."
    lines = [f"Tasks due in the next {days} day{'s' if days != 1 else ''}:"]
    for r in rows:
        due_str = _format_due(r["due_date"])
        lines.append(f"[#{r['id']}] {r['title']}  |  {r['priority']} priority{due_str}")
    return "\n".join(lines)


if __name__ == "__main__":
    mcp.run()
