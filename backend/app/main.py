from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from typing import List, Optional
from datetime import datetime
import uuid

app = FastAPI(title="MeetMind API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# In-memory storage
meetings = []
tasks = []

class Meeting(BaseModel):
    title: str
    description: Optional[str] = None
    participants: List[str] = []

class Task(BaseModel):
    title: str
    meeting_id: str
    assignee: Optional[str] = None
    due_date: Optional[str] = None

@app.get("/")
def root():
    return {"message": "MeetMind API", "version": "1.0.0"}

@app.get("/meetings")
def list_meetings():
    return meetings

@app.post("/meetings")
def create_meeting(meeting: Meeting):
    new_meeting = {
        "id": str(uuid.uuid4())[:8],
        **meeting.dict(),
        "transcript": "",
        "summary": "",
        "created_at": datetime.now().isoformat(),
    }
    meetings.append(new_meeting)
    return new_meeting

@app.get("/meetings/{meeting_id}")
def get_meeting(meeting_id: str):
    return next((m for m in meetings if m["id"] == meeting_id), None)

@app.post("/meetings/{meeting_id}/transcribe")
def transcribe_meeting(meeting_id: str, transcript: str):
    meeting = next((m for m in meetings if m["id"] == meeting_id), None)
    if meeting:
        meeting["transcript"] = transcript
        # Mock AI summary
        meeting["summary"] = f"会议纪要：\n\n本次会议讨论了{meeting['title']}\n\n主要要点：\n1. 第一要点\n2. 第二要点\n3. 第三要点\n\n下一步行动：\n- 任务1\n- 任务2"
    return meeting

@app.get("/tasks")
def list_tasks(meeting_id: Optional[str] = None):
    if meeting_id:
        return [t for t in tasks if t["meeting_id"] == meeting_id]
    return tasks

@app.post("/tasks")
def create_task(task: Task):
    new_task = {
        "id": str(uuid.uuid4())[:8],
        **task.dict(),
        "status": "pending",
        "created_at": datetime.now().isoformat(),
    }
    tasks.append(new_task)
    return new_task

@app.put("/tasks/{task_id}")
def update_task(task_id: str, status: str):
    task = next((t for t in tasks if t["id"] == task_id), None)
    if task:
        task["status"] = status
    return task

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
