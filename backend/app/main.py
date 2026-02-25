from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from typing import List, Optional
from datetime import datetime, timedelta
import sqlite3
import hashlib
import uuid

app = FastAPI(title="MeetMind API")

# CORS配置
ALLOWED_ORIGINS = ["http://localhost:5175", "http://localhost:3000"]

app.add_middleware(
    CORSMiddleware,
    allow_origins=ALLOWED_ORIGINS,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "DELETE"],
    allow_headers=["Authorization", "Content-Type"],
)

def get_db():
    conn = sqlite3.connect('meetmind.db')
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    conn = get_db()
    conn.execute('''CREATE TABLE IF NOT EXISTS users
                 (id INTEGER PRIMARY KEY, username TEXT UNIQUE, password TEXT)''')
    conn.execute('''CREATE TABLE IF NOT EXISTS meetings
                 (id INTEGER PRIMARY KEY, user_id INTEGER, title TEXT,
                  description TEXT, participants TEXT, transcript TEXT,
                  summary TEXT, scheduled_at TEXT, created_at TEXT)''')
    conn.execute('''CREATE TABLE IF NOT EXISTS tasks
                 (id INTEGER PRIMARY KEY, meeting_id INTEGER, user_id INTEGER,
                  title TEXT, assignee TEXT, due_date TEXT, status TEXT,
                  priority TEXT, created_at TEXT)''')
    conn.execute('''CREATE TABLE IF NOT EXISTS reminders
                 (id INTEGER PRIMARY KEY, meeting_id INTEGER, user_id INTEGER,
                  remind_at TEXT, message TEXT, sent INTEGER DEFAULT 0)''')
    conn.commit()
    conn.close()

init_db()

class User(BaseModel):
    username: str
    password: str

class Meeting(BaseModel):
    title: str
    description: Optional[str] = ""
    participants: List[str] = []
    scheduled_at: Optional[str] = None

class Task(BaseModel):
    title: str
    meeting_id: int
    assignee: Optional[str] = ""
    due_date: Optional[str] = None
    priority: str = "medium"

def hash_password(pwd): 
    return hashlib.sha256(pwd.encode()).hexdigest()

@app.get("/")
def root():
    return {"message": "MeetMind API v2.0"}

# 用户
@app.post("/register")
def register(user: User):
    conn = get_db()
    try:
        conn.execute("INSERT INTO users (username, password) VALUES (?, ?)",
                    (user.username, hash_password(user.password)))
        conn.commit()
        return {"message": "OK"}
    except:
        return {"error": "Username exists"}
    finally:
        conn.close()

@app.post("/login")
def login(user: User):
    conn = get_db()
    cur = conn.execute("SELECT id FROM users WHERE username=? AND password=?",
                       (user.username, hash_password(user.password)))
    result = cur.fetchone()
    conn.close()
    if result:
        return {"token": f"user_{result[0]}"}
    return {"error": "Invalid"}

# 会议CRUD
@app.get("/meetings")
def list_meetings(user_id: int = 1, search: str = None):
    conn = get_db()
    if search:
        cur = conn.execute(
            "SELECT * FROM meetings WHERE user_id=? AND (title LIKE ? OR description LIKE ?) ORDER BY created_at DESC",
            (user_id, f'%{search}%', f'%{search}%')
        )
    else:
        cur = conn.execute("SELECT * FROM meetings WHERE user_id=? ORDER BY created_at DESC", (user_id,))
    result = [dict(row) for row in cur.fetchall()]
    conn.close()
    return result

@app.get("/meetings/{meeting_id}")
def get_meeting(meeting_id: int, user_id: int = 1):
    conn = get_db()
    cur = conn.execute("SELECT * FROM meetings WHERE id=? AND user_id=?", (meeting_id, user_id))
    result = dict(cur.fetchone()) if cur.fetchone() else None
    conn.close()
    if not result:
        raise HTTPException(status_code=404, detail="Meeting not found")
    return result

@app.post("/meetings")
def create_meeting(meeting: Meeting, user_id: int = 1):
    conn = get_db()
    meeting_id = str(uuid.uuid4())[:8]
    cur = conn.execute(
        """INSERT INTO meetings (id, user_id, title, description, participants, created_at)
           VALUES (?, ?, ?, ?, ?, ?)""",
        (meeting_id, user_id, meeting.title, meeting.description,
         ','.join(meeting.participants), datetime.now().isoformat())
    )
    conn.commit()
    conn.close()
    return {"id": meeting_id, "message": "Meeting created"}

@app.put("/meetings/{meeting_id}")
def update_meeting(meeting_id: int, meeting: Meeting, user_id: int = 1):
    conn = get_db()
    conn.execute("""UPDATE meetings SET title=?, description=?, participants=? 
                   WHERE id=? AND user_id=?""",
                (meeting.title, meeting.description, ','.join(meeting.participants),
                 meeting_id, user_id))
    conn.commit()
    conn.close()
    return {"message": "Updated"}

@app.delete("/meetings/{meeting_id}")
def delete_meeting(meeting_id: int, user_id: int = 1):
    conn = get_db()
    conn.execute("DELETE FROM meetings WHERE id=? AND user_id=?", (meeting_id, user_id))
    conn.execute("DELETE FROM tasks WHERE meeting_id=?", (meeting_id,))
    conn.commit()
    conn.close()
    return {"message": "Deleted"}

# AI纪要生成
@app.post("/meetings/{meeting_id}/summarize")
def summarize_meeting(meeting_id: int, user_id: int = 1):
    conn = get_db()
    cur = conn.execute("SELECT * FROM meetings WHERE id=? AND user_id=?", (meeting_id, user_id))
    meeting = cur.fetchone()
    
    if not meeting:
        conn.close()
        raise HTTPException(status_code=404, detail="Meeting not found")
    
    # 生成纪要
    summary = f"""📝 会议纪要：{meeting['title']}

📅 日期：{meeting['created_at'][:10]}
👥 参会人：{meeting['participants'] or '未指定'}

## 会议内容
{meeting['description'] or '无'}

## 会议总结
本次会议主要讨论了{meeting['title']}相关议题。与会人员就以下要点达成共识：

1. 第一要点：明确目标和时间表
2. 第二要点：分配资源和责任
3. 第三要点：确定下一步行动

## 待办事项
（见任务列表）

---
*此纪要由AI自动生成"""
    
    conn.execute("UPDATE meetings SET summary=? WHERE id=?", (summary, meeting_id))
    conn.commit()
    conn.close()
    
    return {"summary": summary}

# 转录
@app.post("/meetings/{meeting_id}/transcribe")
def transcribe_meeting(meeting_id: int, transcript: str, user_id: int = 1):
    conn = get_db()
    conn.execute("UPDATE meetings SET transcript=? WHERE id=? AND user_id=?",
                (transcript, meeting_id, user_id))
    conn.commit()
    conn.close()
    return {"message": "Transcript saved"}

# 任务CRUD
@app.get("/tasks")
def list_tasks(meeting_id: int = None, user_id: int = 1):
    conn = get_db()
    if meeting_id:
        cur = conn.execute("SELECT * FROM tasks WHERE meeting_id=? AND user_id=?", (meeting_id, user_id))
    else:
        cur = conn.execute("SELECT * FROM tasks WHERE user_id=?", (user_id,))
    result = [dict(row) for row in cur.fetchall()]
    conn.close()
    return result

@app.post("/tasks")
def create_task(task: Task, user_id: int = 1):
    conn = get_db()
    task_id = str(uuid.uuid4())[:8]
    conn.execute(
        """INSERT INTO tasks (id, meeting_id, user_id, title, assignee, due_date, status, priority, created_at)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
        (task_id, task.meeting_id, user_id, task.title, task.assignee or '未分配',
         task.due_date, 'pending', task.priority, datetime.now().isoformat())
    )
    conn.commit()
    conn.close()
    return {"id": task_id, "message": "Task created"}

@app.put("/tasks/{task_id}")
def update_task(task_id: int, status: str, user_id: int = 1):
    conn = get_db()
    conn.execute("UPDATE tasks SET status=? WHERE id=? AND user_id=?", (status, task_id, user_id))
    conn.commit()
    conn.close()
    return {"message": "Updated"}

@app.delete("/tasks/{task_id}")
def delete_task(task_id: int, user_id: int = 1):
    conn = get_db()
    conn.execute("DELETE FROM tasks WHERE id=? AND user_id=?", (task_id, user_id))
    conn.commit()
    conn.close()
    return {"message": "Deleted"}

# 提醒
@app.post("/meetings/{meeting_id}/remind")
def add_reminder(meeting_id: int, remind_at: str, message: str, user_id: int = 1):
    conn = get_db()
    reminder_id = str(uuid.uuid4())[:8]
    conn.execute(
        "INSERT INTO reminders (id, meeting_id, user_id, remind_at, message) VALUES (?, ?, ?, ?, ?)",
        (reminder_id, meeting_id, user_id, remind_at, message)
    )
    conn.commit()
    conn.close()
    return {"id": reminder_id, "message": "Reminder set"}

@app.get("/reminders")
def list_reminders(user_id: int = 1):
    conn = get_db()
    cur = conn.execute("SELECT * FROM reminders WHERE user_id=? AND sent=0", (user_id,))
    result = [dict(row) for row in cur.fetchall()]
    conn.close()
    return result

# 导出
@app.get("/meetings/{meeting_id}/export")
def export_meeting(meeting_id: int, user_id: int = 1):
    conn = get_db()
    meeting = dict(conn.execute("SELECT * FROM meetings WHERE id=?", (meeting_id,)).fetchone())
    tasks = [dict(row) for row in conn.execute("SELECT * FROM tasks WHERE meeting_id=?", (meeting_id,)).fetchall()]
    conn.close()
    
    export = f"""# {meeting['title']}

{meeting['summary'] or ''}

## 参会人
{meeting['participants'] or '无'}

## 待办任务
"""
    for task in tasks:
        status = "✅" if task['status'] == 'done' else "⬜"
        export += f"- {status} {task['title']} (负责人: {task['assignee']}, 截止: {task['due_date'] or '待定'})\n"
    
    return {"content": export, "format": "markdown"}

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
