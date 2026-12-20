"""ai.py: sends messy notes to Gemini and gets back a summary and action items."""
import os
import time
from datetime import date, datetime
from zoneinfo import ZoneInfo
from typing import Literal, Optional

from dotenv import load_dotenv
from google import genai
from google.genai import errors, types
from pydantic import BaseModel, Field

load_dotenv()  # reads GEMINI_API_KEY and GEMINI_MODEL from the .env file

client = genai.Client(api_key=os.environ["GEMINI_API_KEY"])
MODEL = os.environ.get("GEMINI_MODEL", "gemini-3.5-flash-lite")
# The server runs on UTC time, but "tomorrow" should mean tomorrow in South Africa.
TIMEZONE = ZoneInfo(os.environ.get("TIMEZONE", "Africa/Johannesburg"))


def local_today() -> date:
    return datetime.now(TIMEZONE).date()


def ask_gemini(prompt: str, schema, temperature: float, tries: int = 4):
    """Calls Gemini. If Google is busy (503) or we hit the free limit (429),
    wait a bit and try again: 2s, 4s, 8s. Any other error is raised straight away."""
    for attempt in range(tries):
        try:
            return client.models.generate_content(
                model=MODEL,
                contents=prompt,
                config=types.GenerateContentConfig(
                    response_mime_type="application/json",
                    response_schema=schema,
                    temperature=temperature,
                ),
            )
        except errors.APIError as e:
            if e.code in (429, 503) and attempt < tries - 1:
                wait = 2 ** (attempt + 1)
                print(f"Gemini busy ({e.code}), retrying in {wait}s...")
                time.sleep(wait)
            else:
                raise


# These classes are the "shape" we force the AI's answer into.
class ActionItem(BaseModel):
    task: str = Field(description="What needs to be done, starting with a verb")
    owner: Optional[str] = Field(description="Person responsible, only if the text names one, else null")
    due_date: Optional[str] = Field(description="YYYY-MM-DD, only if the text gives or implies a date, else null")
    due_text: Optional[str] = Field(description="The exact date words from the text, e.g. 'next Friday', else null")
    priority: Literal["high", "medium", "low"]
    project: Optional[str] = Field(description="Project or topic this belongs to, if clear, else null")
    warning: Optional[str] = Field(description="Short warning if something is unclear: conditional task, unsure date, owner disputed. Else null")


class NoteAnalysis(BaseModel):
    summary: str = Field(description="2-4 sentence summary of the notes")
    action_items: list[ActionItem]


PROMPT = """You are an assistant that organises messy notes.
Today's date is {today}.

Read the notes below and return:
1. A short summary (2-4 sentences).
2. Every action item in the notes.

Rules:
- Only use an owner if the notes clearly name one. If not, use null. Never guess.
- If the notes are written in the first person ("I need to", "remind me") and the task is
  for the writer, the owner is "Me".
- Only use a due date if the notes give one or a phrase like "tomorrow" or "next Friday".
  Convert it to YYYY-MM-DD using today's date. If there is no date, use null.
- If a task must happen before an event that has a date in the notes ("before the demo"),
  use the event's date as the due date.
- ALWAYS copy any time words from the notes into due_text, even vague ones like
  "soonish", "at some point" or "maybe next week", even when due_date is null.
- Use "warning" to warn the user when something needs a human decision: the task depends on
  a condition ("if someone gives me the content"), the writer is unsure ("I think"),
  or nobody agreed to do it. Otherwise null.
- Priority: "high" if urgent or due within 2 days, "low" if it's a nice-to-have, else "medium".
- If the notes contain no action items, return an empty list.

NOTES:
\"\"\"
{notes}
\"\"\"
"""


def analyse_notes(notes: str) -> NoteAnalysis:
    prompt = PROMPT.format(today=local_today().isoformat(), notes=notes)
    # temperature 0.2 = more consistent, less "creative" answers
    response = ask_gemini(prompt, NoteAnalysis, temperature=0.2)
    return NoteAnalysis.model_validate_json(response.text)


# ---------------- Plan my day ----------------
class PlannedTask(BaseModel):
    task_id: int = Field(description="The id of the task, copied exactly from the list")
    reason: str = Field(description="One short sentence: why this task today")


class DayPlan(BaseModel):
    overview: str = Field(description="1-2 friendly sentences about the day ahead")
    top_tasks: list[PlannedTask] = Field(description="At most 3 tasks, most important first")
    tip: str = Field(description="One practical tip for getting through the day")


PLAN_PROMPT = """You are a helpful planner. Today is {today} ({weekday}).
The user has about {hours} hours for work today.{focus}

Here are their open tasks (id | task | owner | due date | priority | project):
{task_lines}

Pick AT MOST 3 tasks they should do today, most important first.
Think about: overdue tasks first, then tasks due soon, then high priority.
Tasks owned by someone else are lower priority for the user unless they are overdue.
Only use task ids from the list above. If the list is empty, return no tasks.
"""


def plan_day(tasks: list[dict], hours: int = 6, focus: str = "") -> DayPlan:
    today = local_today()
    task_lines = "\n".join(
        f"{t['id']} | {t['task']} | {t['owner'] or 'Unassigned'} | "
        f"{t['due_date'] or 'no date'} | {t['priority']} | {t['project'] or '-'}"
        for t in tasks
    ) or "(no open tasks)"
    focus_line = f"\nThey want to focus on: {focus}" if focus else ""
    prompt = PLAN_PROMPT.format(
        today=today.isoformat(), weekday=today.strftime("%A"),
        hours=hours, focus=focus_line, task_lines=task_lines,
    )
    response = ask_gemini(prompt, DayPlan, temperature=0.3)
    return DayPlan.model_validate_json(response.text)
