"""db.py: connects to PostgreSQL and describes our two tables: notes and tasks."""
import os
from datetime import date, datetime
from typing import Optional

from dotenv import load_dotenv
from sqlalchemy import ForeignKey, String, Text, create_engine
from sqlalchemy.orm import DeclarativeBase, Mapped, Session, mapped_column, relationship

load_dotenv()

engine = create_engine(os.environ["DATABASE_URL"])


class Base(DeclarativeBase):
    pass


class Note(Base):
    """One pasted set of notes, plus the AI's summary of it."""
    __tablename__ = "notes"

    id: Mapped[int] = mapped_column(primary_key=True)
    title: Mapped[str] = mapped_column(String(200))
    raw_text: Mapped[str] = mapped_column(Text)
    summary: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(default=datetime.now)

    tasks: Mapped[list["Task"]] = relationship(back_populates="note", cascade="all, delete-orphan")


class Task(Base):
    """One action item. Every task remembers which note it came from."""
    __tablename__ = "tasks"

    id: Mapped[int] = mapped_column(primary_key=True)
    note_id: Mapped[int] = mapped_column(ForeignKey("notes.id"))
    task: Mapped[str] = mapped_column(Text)
    owner: Mapped[Optional[str]] = mapped_column(String(100))
    due_date: Mapped[Optional[date]]
    due_text: Mapped[Optional[str]] = mapped_column(String(100))
    priority: Mapped[str] = mapped_column(String(10), default="medium")
    project: Mapped[Optional[str]] = mapped_column(String(100))
    done: Mapped[bool] = mapped_column(default=False)

    note: Mapped[Note] = relationship(back_populates="tasks")


def create_tables():
    Base.metadata.create_all(engine)


def get_session():
    with Session(engine) as session:
        yield session
