from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from sqlalchemy.orm import selectinload
from pydantic import BaseModel
from typing import List, Optional
from datetime import datetime
import json

from ..config.settings import settings
from ..config.database import get_db
from ..models.models import Meeting, Task, User
from ..middleware.auth import get_current_user

router = APIRouter()


class MeetingCreate(BaseModel):
    title: str
    description: Optional[str] = None


class TaskResponse(BaseModel):
    id: int
    title: str
    description: Optional[str]
    assignee: Optional[str]
    due_date: Optional[datetime]
    status: str
    priority: str
    
    class Config:
        from_attributes = True


class MeetingResponse(BaseModel):
    id: int
    title: str
    description: Optional[str]
    transcript: Optional[str]
    summary: Optional[str]
    action_items: List[dict]
    status: str
    duration: int
    created_at: datetime
    tasks: List[TaskResponse] = []
    
    class Config:
        from_attributes = True


class MeetingList(BaseModel):
    meetings: List[MeetingResponse]
    total: int


@router.get("", response_model=MeetingList)
async def list_meetings(
    skip: int = 0,
    limit: int = 20,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """获取会议列表"""
    result = await db.execute(
        select(Meeting)
        .where(Meeting.owner_id == current_user.id)
        .order_by(Meeting.created_at.desc())
        .offset(skip)
        .limit(limit)
    )
    meetings = result.scalars().all()
    
    # 获取总数
    result = await db.execute(
        select(Meeting).where(Meeting.owner_id == current_user.id)
    )
    total = len(result.scalars().all())
    
    return MeetingList(
        meetings=[
            MeetingResponse(
                id=m.id,
                title=m.title,
                description=m.description,
                transcript=m.transcript,
                summary=m.summary,
                action_items=json.loads(m.action_items) if m.action_items else [],
                status=m.status,
                duration=m.duration,
                created_at=m.created_at,
                tasks=[]
            )
            for m in meetings
        ],
        total=total
    )


@router.post("", response_model=MeetingResponse)
async def create_meeting(
    meeting_data: MeetingCreate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """创建新会议"""
    meeting = Meeting(
        title=meeting_data.title,
        description=meeting_data.description,
        owner_id=current_user.id
    )
    
    db.add(meeting)
    await db.commit()
    await db.refresh(meeting)
    
    return MeetingResponse(
        id=meeting.id,
        title=meeting.title,
        description=meeting.description,
        transcript=None,
        summary=None,
        action_items=[],
        status=meeting.status,
        duration=meeting.duration,
        created_at=meeting.created_at,
        tasks=[]
    )


@router.get("/{meeting_id}", response_model=MeetingResponse)
async def get_meeting(
    meeting_id: int,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """获取会议详情"""
    result = await db.execute(
        select(Meeting)
        .where(
            Meeting.id == meeting_id,
            Meeting.owner_id == current_user.id
        )
        .options(selectinload(Meeting.tasks))
    )
    meeting = result.scalar_one_or_none()
    
    if not meeting:
        raise HTTPException(status_code=404, detail="会议不存在")
    
    return MeetingResponse(
        id=meeting.id,
        title=meeting.title,
        description=meeting.description,
        transcript=meeting.transcript,
        summary=meeting.summary,
        action_items=json.loads(meeting.action_items) if meeting.action_items else [],
        status=meeting.status,
        duration=meeting.duration,
        created_at=meeting.created_at,
        tasks=[
            TaskResponse(
                id=t.id,
                title=t.title,
                description=t.description,
                assignee=t.assignee,
                due_date=t.due_date,
                status=t.status,
                priority=t.priority
            )
            for t in meeting.tasks
        ]
    )


@router.delete("/{meeting_id}")
async def delete_meeting(
    meeting_id: int,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """删除会议"""
    result = await db.execute(
        select(Meeting).where(
            Meeting.id == meeting_id,
            Meeting.owner_id == current_user.id
        )
    )
    meeting = result.scalar_one_or_none()
    
    if not meeting:
        raise HTTPException(status_code=404, detail="会议不存在")
    
    await db.delete(meeting)
    await db.commit()
    
    return {"success": True}


@router.post("/{meeting_id}/transcribe")
async def transcribe_meeting(
    meeting_id: int,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """转录会议（模拟）"""
    result = await db.execute(
        select(Meeting).where(
            Meeting.id == meeting_id,
            Meeting.owner_id == current_user.id
        )
    )
    meeting = result.scalar_one_or_none()
    
    if not meeting:
        raise HTTPException(status_code=404, detail="会议不存在")
    
    # 模拟转录
    meeting.transcript = "这是会议转录内容的模拟..."
    meeting.status = "completed"
    await db.commit()
    
    return {"success": True, "transcript": meeting.transcript}


@router.post("/{meeting_id}/summarize")
async def summarize_meeting(
    meeting_id: int,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """AI总结会议"""
    result = await db.execute(
        select(Meeting).where(
            Meeting.id == meeting_id,
            Meeting.owner_id == current_user.id
        )
    )
    meeting = result.scalar_one_or_none()
    
    if not meeting:
        raise HTTPException(status_code=404, detail="会议不存在")
    
    # 使用AI生成摘要
    try:
        from openai import AsyncOpenAI
        
        if settings.OPENAI_API_KEY:
            client = AsyncOpenAI(api_key=settings.OPENAI_API_KEY)
            response = await client.chat.completions.create(
                model=settings.DEFAULT_MODEL,
                messages=[
                    {"role": "system", "content": "你是会议纪要助手，请根据会议内容生成简洁的摘要和行动项。"},
                    {"role": "user", "content": f"请总结以下会议内容：\n{meeting.transcript or '暂无转录内容'}"}
                ]
            )
            meeting.summary = response.choices[0].message.content
        else:
            meeting.summary = "请配置 OPENAI_API_KEY"
    except Exception as e:
        meeting.summary = f"AI摘要失败: {str(e)}"
    
    await db.commit()
    
    return {"success": True, "summary": meeting.summary}
