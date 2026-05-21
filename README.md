# Task Manager MCP Server

A local MCP (Model Context Protocol) server that lets AI agents create, read, update, and delete tasks stored in a SQLite database.

---

## Overview

This project is a custom MCP server — the infrastructure layer that connects AI agents like Claude to real local data. Instead of a chatbot that only knows what you tell it in a message, an MCP server gives Claude persistent, structured access to your actual task list.

The Model Context Protocol acts like a "universal USB-C port" for AI: any compliant client (Claude Desktop, Cursor, etc.) can connect to any compliant server and immediately use its tools, without custom integration work. Building an MCP server means you're working at the infrastructure layer — not just prompting an AI, but extending what it can actually do.

---

## Tech Stack

- **Python 3.14**
- **FastMCP 3.3.1** — handles the MCP protocol automatically so you can define tools as plain Python functions
- **SQLite** — zero-config local database via Python's built-in `sqlite3` module

---

## Features

The server exposes 7 tools to any connected AI agent:

| Tool | Description |
|---|---|
| `add_task` | Create a task with title, description, priority (`low`/`medium`/`high`), and optional due date |
| `list_tasks` | List all tasks or filter by status (`todo`/`in_progress`/`done`). Overdue tasks flagged with ⚠️ |
| `get_task` | Get full details for a specific task by ID |
| `update_task` | Update any field on a task — title, description, status, priority, or due date |
| `delete_task` | Permanently delete a task by ID |
| `get_overdue_tasks` | Return all incomplete tasks whose due date has already passed |
| `get_due_soon` | Return incomplete tasks due within the next N days (default: 3) |

Tasks are sorted by priority (high → medium → low), then by due date, then by creation time.

---

## Installation

### 1. Clone the repository

```bash
git clone https://github.com/your-username/task-manager-mcp.git
cd task-manager-mcp
```

### 2. Install dependencies

```bash
pip install fastmcp
```

### 3. Verify it runs

```bash
python server.py
```

You should see the FastMCP banner and `Starting MCP server 'Task Manager' with transport 'stdio'`. Press `Ctrl+C` to stop — Claude Desktop will manage the process automatically once connected.

---

## Configuration

### Connect to Claude Desktop

Add the following to your Claude Desktop config file:

```json
{
  "mcpServers": {
    "task-manager": {
      "command": "C:\\Users\\YOUR_USERNAME\\AppData\\Local\\Python\\pythoncore-3.14-64\\python.exe",
      "args": ["C:\\Users\\YOUR_USERNAME\\task-manager-mcp\\server.py"]
    }
  }
}
```

Replace `YOUR_USERNAME` with your Windows username and update the Python path if needed (run `where python` to find yours).

### Config file location

> ⚠️ The Windows Store version of Claude Desktop uses a **different config path** than the standard installer.

| Installation type | Config file path |
|---|---|
| Standard installer | `C:\Users\USERNAME\AppData\Roaming\Claude\claude_desktop_config.json` |
| Windows Store | `C:\Users\USERNAME\AppData\Local\Packages\Claude_pzs8sxrjxfjjc\LocalCache\Roaming\Claude\claude_desktop_config.json` |

To find the correct file for your install, go to **Claude Desktop → Settings → Developer → Edit Config**.

### Apply the config

1. Fully quit Claude Desktop (including the system tray)
2. Edit the config file while the app is closed
3. Reopen Claude Desktop
4. Go to **Settings → Developer** — you should see `task-manager` listed under Local MCP servers

---

## Usage

Once connected, just talk to Claude naturally in a new chat. Example prompts:

```
"Add a high priority task to update my resume, due this Friday"
"What tasks do I have?"
"Show me only my in-progress tasks"
"Any overdue tasks?"
"What's due in the next 3 days?"
"Mark task #2 as done"
"Delete task #1"
"Give me full details on task #3"
```

Claude will automatically decide which tool to use and show a card confirming the tool call.

---

## How It Works

### MCP Architecture

Claude Desktop launches `server.py` as a subprocess and communicates with it over **stdio** using the MCP protocol. FastMCP handles the protocol handshake, tool schema registration, and JSON serialization — your tool functions just return strings.

```
Claude Desktop  <──stdio──>  server.py (FastMCP)  <──>  tasks.db (SQLite)
```

When you ask Claude to add a task, it:
1. Selects the `add_task` tool based on your message
2. Sends a structured JSON call to the server
3. The server writes to SQLite and returns a confirmation string
4. Claude relays the result back to you

### SQLite Schema Migration

The database is created automatically on first run via `CREATE TABLE IF NOT EXISTS`. When new columns are added (like `due_date`), the server uses a safe migration pattern:

```python
try:
    conn.execute("ALTER TABLE tasks ADD COLUMN due_date TEXT DEFAULT NULL")
except sqlite3.OperationalError:
    pass  # Column already exists
```

This means you can pull updates and restart the server without losing existing data or running manual migration scripts.

---

## Database Schema

```sql
CREATE TABLE tasks (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    title       TEXT    NOT NULL,
    description TEXT    DEFAULT '',
    status      TEXT    DEFAULT 'todo',
    priority    TEXT    DEFAULT 'medium',
    due_date    TEXT    DEFAULT NULL,
    created_at  TEXT    NOT NULL,
    updated_at  TEXT    NOT NULL
);
```
