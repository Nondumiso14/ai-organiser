"""main.py: the FastAPI app. Each function below is one URL the Vue page can call."""
import os
from datetime import date
from typing import Literal, Optional

from fastapi import Depends, FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from ai import analyse_notes, plan_day
from db import Note, Task, create_tables, get_session

app = FastAPI(title="AI Organiser")

# Lets the Vue page (running on port 5173) talk to this API (port 8000).
# FRONTEND_URL is set on the live server; on your PC it falls back to localhost.
allowed = ["http://localhost:5173"]
if os.environ.get("FRONTEND_URL"):
    allowed.append(os.environ["FRONTEND_URL"].rstrip("/"))

app.add_middleware(
    CORSMiddleware,
    allow_origins=allowed,
    allow_methods=["*"],
    allow_headers=["*"],
)

create_tables()  # makes the tables in PostgreSQL the first time the app starts


# ---------- shapes of data going in and out ----------
class NoteIn(BaseModel):
    title: str = ""
    text: str


class PlanIn(BaseModel):
    hours: int = 6
    focus: str = ""


class TaskUpdate(BaseModel):
    done: Optional[bool] = None
    priority: Optional[Literal["high", "medium", "low"]] = None
    owner: Optional[str] = None
    due_date: Optional[date] = None


def parse_date(value: Optional[str]) -> Optional[date]:
    """The AI should send YYYY-MM-DD, but we check instead of trusting it."""
    if not value:
        return None
    try:
        return date.fromisoformat(value)
    except ValueError:
        return None  # bad date from the AI: treat as "no date" instead of crashing


def task_to_dict(t: Task) -> dict:
    return {
        "id": t.id,
        "note_id": t.note_id,
        "note_title": t.note.title,
        "task": t.task,
        "owner": t.owner,
        "due_date": t.due_date.isoformat() if t.due_date else None,
        "due_text": t.due_text,
        "priority": t.priority,
        "project": t.project,
        "warning": t.warning,
        "done": t.done,
    }


# ---------- the API endpoints ----------
@app.post("/notes")
def add_note(note_in: NoteIn, db: Session = Depends(get_session)):
    """Paste notes -> AI reads them -> save the note and its tasks."""
    if not note_in.text.strip():
        raise HTTPException(400, "The notes are empty.")
    try:
        result = analyse_notes(note_in.text)
    except Exception as e:
        raise HTTPException(502, f"The AI could not read these notes: {e}")

    note = Note(
        title=note_in.title.strip() or note_in.text.strip()[:40],
        raw_text=note_in.text,
        summary=result.summary,
    )
    for item in result.action_items:
        note.tasks.append(Task(
            task=item.task,
            owner=item.owner,
            due_date=parse_date(item.due_date),
            due_text=item.due_text,
            priority=item.priority,
            project=item.project,
            warning=item.warning,
        ))
    db.add(note)
    db.commit()
    db.refresh(note)
    return {
        "id": note.id,
        "title": note.title,
        "summary": note.summary,
        "tasks": [task_to_dict(t) for t in note.tasks],
    }


@app.get("/notes")
def list_notes(db: Session = Depends(get_session)):
    notes = db.scalars(select(Note).order_by(Note.created_at.desc())).all()
    return [
        {"id": n.id, "title": n.title, "summary": n.summary,
         "created_at": n.created_at.isoformat(), "task_count": len(n.tasks)}
        for n in notes
    ]


@app.get("/tasks")
def list_tasks(db: Session = Depends(get_session)):
    """All tasks from all notes: not-done first, then by due date (no date last)."""
    tasks = db.scalars(select(Task)).all()
    tasks.sort(key=lambda t: (t.done, t.due_date is None, t.due_date or date.max))
    return [task_to_dict(t) for t in tasks]


@app.patch("/tasks/{task_id}")
def update_task(task_id: int, changes: TaskUpdate, db: Session = Depends(get_session)):
    """Tick a task as done, or fix what the AI got wrong (owner, date, priority)."""
    task = db.get(Task, task_id)
    if not task:
        raise HTTPException(404, "Task not found")
    for field, value in changes.model_dump(exclude_unset=True).items():
        setattr(task, field, value)
    db.commit()
    return task_to_dict(task)


@app.delete("/tasks/{task_id}")
def delete_task(task_id: int, db: Session = Depends(get_session)):
    task = db.get(Task, task_id)
    if not task:
        raise HTTPException(404, "Task not found")
    db.delete(task)
    db.commit()
    return {"deleted": task_id}


@app.post("/plan-day")
def plan_my_day(plan_in: PlanIn, db: Session = Depends(get_session)):
    """The creative twist: the AI picks your top 3 tasks for today and says why."""
    open_tasks = db.scalars(select(Task).where(Task.done == False)).all()  # noqa: E712
    task_dicts = {t.id: task_to_dict(t) for t in open_tasks}
    if not task_dicts:
        return {"overview": "You have no open tasks. Enjoy your day!", "tip": "", "top_tasks": []}
    try:
        plan = plan_day(list(task_dicts.values()), plan_in.hours, plan_in.focus)
    except Exception as e:
        raise HTTPException(502, f"The AI could not plan your day: {e}")

    # Check the AI's work: keep only ids that really exist, no repeats, max 3.
    top, seen = [], set()
    for item in plan.top_tasks:
        if item.task_id in task_dicts and item.task_id not in seen:
            seen.add(item.task_id)
            top.append({**task_dicts[item.task_id], "reason": item.reason})
    return {"overview": plan.overview, "tip": plan.tip, "top_tasks": top[:3]}

@app.get("/")
def home():
    """A friendly message instead of 'Not Found' at the bare address."""
    return {"message": "AI Organiser API is running. Open /docs to try it."}