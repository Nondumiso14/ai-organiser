"""ai.py: sends messy notes to Gemini and gets back a summary and action items."""
import os
from datetime import date
from typing import Literal, Optional

from dotenv import load_dotenv
from google import genai
from google.genai import types
from pydantic import BaseModel, Field

load_dotenv()  # reads GEMINI_API_KEY and GEMINI_MODEL from the .env file

client = genai.Client(api_key=os.environ["GEMINI_API_KEY"])
MODEL = os.environ.get("GEMINI_MODEL", "gemini-2.5-flash")


# These classes are the "shape" we force the AI's answer into.
class ActionItem(BaseModel):
    task: str = Field(description="What needs to be done, starting with a verb")
    owner: Optional[str] = Field(description="Person responsible, only if the text names one, else null")
    due_date: Optional[str] = Field(description="YYYY-MM-DD, only if the text gives or implies a date, else null")
    due_text: Optional[str] = Field(description="The exact date words from the text, e.g. 'next Friday', else null")
    priority: Literal["high", "medium", "low"]
    project: Optional[str] = Field(description="Project or topic this belongs to, if clear, else null")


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
- Only use a due date if the notes give one or a phrase like "tomorrow" or "next Friday".
  Convert it to YYYY-MM-DD using today's date, and copy the original words into due_text.
  If there is no date, use null for both.
- Priority: "high" if urgent or due within 2 days, "low" if it's a nice-to-have, else "medium".
- If the notes contain no action items, return an empty list.

NOTES:
\"\"\"
{notes}
\"\"\"
"""


def analyse_notes(notes: str) -> NoteAnalysis:
    response = client.models.generate_content(
        model=MODEL,
        contents=PROMPT.format(today=date.today().isoformat(), notes=notes),
        config=types.GenerateContentConfig(
            response_mime_type="application/json",
            response_schema=NoteAnalysis,
            temperature=0.2,  # low = more consistent, less "creative" answers
        ),
    )
    return NoteAnalysis.model_validate_json(response.text)
