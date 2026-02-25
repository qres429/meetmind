import { useState } from 'react'
import './App.css'

interface Meeting {
  id: string
  title: string
  description: string
  participants: string[]
  summary: string
  created_at: string
}

interface Task {
  id: string
  title: string
  meeting_id: string
  assignee: string
  status: string
}

function App() {
  const [meetings, setMeetings] = useState<Meeting[]>([])
  const [tasks, setTasks] = useState<Task[]>([])
  const [selectedMeeting, setSelectedMeeting] = useState<Meeting | null>(null)
  const [showNewMeeting, setShowNewMeeting] = useState(false)
  const [newMeeting, setNewMeeting] = useState({ title: '', description: '', participants: '' })
  const [theme, setTheme] = useState<'light' | 'dark'>('dark')

  const handleCreateMeeting = () => {
    const meeting: Meeting = {
      id: Date.now().toString(),
      title: newMeeting.title,
      description: newMeeting.description,
      participants: newMeeting.participants.split(',').map(p => p.trim()).filter(Boolean),
      summary: '',
      created_at: new Date().toISOString().split('T')[0]
    }
    setMeetings([meeting, ...meetings])
    setShowNewMeeting(false)
    setNewMeeting({ title: '', description: '', participants: '' })
  }

  const generateSummary = (meeting: Meeting) => {
    const summary = `📝 会议纪要：${meeting.title}

📅 日期：${meeting.created_at}
👥 参会人：${meeting.participants.join(', ') || '未指定'}

## 会议内容
${meeting.description || '无'}

## 总结
本次会议主要讨论了${meeting.title}相关议题。

## 待办任务
- 任务1
- 任务2`

    const updated = meetings.map(m => m.id === meeting.id ? { ...m, summary } : m)
    setMeetings(updated)
    setSelectedMeeting(updated.find(m => m.id === meeting.id) || null)
  }

  const addTask = (meetingId: string) => {
    const task: Task = {
      id: Date.now().toString(),
      title: '新任务',
      meeting_id: meetingId,
      assignee: '未分配',
      status: 'pending'
    }
    setTasks([...tasks, task])
  }

  return (
    <div className={`app ${theme}`}>
      <div className="header">
        <h1>📅 MeetMind</h1>
        <button onClick={() => setTheme(theme === 'dark' ? 'light' : 'dark')}>
          {theme === 'dark' ? '🌞' : '🌙'}
        </button>
      </div>

      <div className="toolbar">
        <button className="primary" onClick={() => setShowNewMeeting(true)}>
          + 新建会议
        </button>
      </div>

      {showNewMeeting && (
        <div className="modal">
          <div className="modal-content">
            <h2>新建会议</h2>
            <input
              placeholder="会议标题"
              value={newMeeting.title}
              onChange={e => setNewMeeting({...newMeeting, title: e.target.value})}
            />
            <textarea
              placeholder="会议描述"
              value={newMeeting.description}
              onChange={e => setNewMeeting({...newMeeting, description: e.target.value})}
            />
            <input
              placeholder="参会人（逗号分隔）"
              value={newMeeting.participants}
              onChange={e => setNewMeeting({...newMeeting, participants: e.target.value})}
            />
            <div className="modal-actions">
              <button onClick={() => setShowNewMeeting(false)}>取消</button>
              <button className="primary" onClick={handleCreateMeeting}>创建</button>
            </div>
          </div>
        </div>
      )}

      <div className="content">
        <div className="meeting-list">
          {meetings.map(meeting => (
            <div
              key={meeting.id}
              className={`meeting-card ${selectedMeeting?.id === meeting.id ? 'active' : ''}`}
              onClick={() => setSelectedMeeting(meeting)}
            >
              <h3>{meeting.title}</h3>
              <p>{meeting.description || '无描述'}</p>
              <div className="meta">
                <span>👥 {meeting.participants.length}</span>
                <span>📅 {meeting.created_at}</span>
              </div>
            </div>
          ))}
          {meetings.length === 0 && (
            <div className="empty">暂无会议，点击"新建会议"开始</div>
          )}
        </div>

        <div className="meeting-detail">
          {selectedMeeting ? (
            <>
              <h2>{selectedMeeting.title}</h2>
              <p className="desc">{selectedMeeting.description}</p>
              <div className="participants">
                <strong>参会人：</strong>
                {selectedMeeting.participants.join(', ') || '无'}
              </div>

              <div className="actions">
                <button onClick={() => generateSummary(selectedMeeting)}>
                  🤖 AI生成纪要
                </button>
                <button onClick={() => addTask(selectedMeeting.id)}>
                  + 添加任务
                </button>
              </div>

              {selectedMeeting.summary && (
                <div className="summary">
                  <h3>会议纪要</h3>
                  <pre>{selectedMeeting.summary}</pre>
                </div>
              )}

              <div className="tasks">
                <h3>待办任务</h3>
                {tasks.filter(t => t.meeting_id === selectedMeeting.id).map(task => (
                  <div key={task.id} className="task-item">
                    <input
                      type="checkbox"
                      checked={task.status === 'done'}
                      onChange={e => {
                        setTasks(tasks.map(t =>
                          t.id === task.id
                            ? { ...t, status: e.target.checked ? 'done' : 'pending' }
                            : t
                        ))
                      }}
                    />
                    <span>{task.title}</span>
                  </div>
                ))}
              </div>
            </>
          ) : (
            <div className="empty">选择一个会议查看详情</div>
          )}
        </div>
      </div>
    </div>
  )
}

export default App
