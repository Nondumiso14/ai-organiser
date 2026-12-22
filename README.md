# 🗂️ AI Organiser

**Live app:** https://ai-organiser-1.onrender.com
**API docs:** https://ai-organiser.onrender.com/docs

> ⏳ The app runs on Render's free plan, which sleeps after 15 minutes without visitors.
> If the first click shows an error, wait about a minute and try again while the backend wakes up.

Paste messy notes (meeting notes, a voice-note transcript, a group chat) and the AI Organiser:

1. **Makes sense of them:** a short summary plus a list of action items, each with an owner and due date *only when the notes actually give one*.
2. **Keeps you organised:** every task from every note in one list, with tabs for **To do / Overdue / Due this week / Done**, sorting by due date or priority, and quick edits to fix anything the AI got wrong.
3. **Plans your day (my creative twist):** tell it how many hours you have and what to focus on, and it picks your **top 3 tasks for today** with a reason for each.

---

## Why I built it this way (my twist)

I am starting Computer Science at Unisa next year, and I am also busy with job applications. I do write my tasks down, but my problem is that I don't know which ones to do first. That is why I built "Plan my day": it looks at all my open tasks, picks the top 3 for today, and tells me why.

---

## How to run it locally

**You need:** Python 3.13, Node.js 20+, PostgreSQL, and a free Gemini API key from https://aistudio.google.com

```bash
# 1. Database
psql -U postgres -c "CREATE DATABASE organiser;"

# 2. Backend
cd backend
python -m venv venv
venv\Scripts\activate          # Windows  (Mac/Linux: source venv/bin/activate)
pip install -r requirements.txt
```

Create `backend/.env` (it is in `.gitignore`, so it never goes to GitHub):

```
GEMINI_API_KEY=your-key-here
GEMINI_MODEL=gemini-3.5-flash-lite
DATABASE_URL=postgresql+psycopg://postgres:YOUR_PASSWORD@localhost:5432/organiser
```

```bash
uvicorn main:app --reload      # API on http://localhost:8000 (test page at /docs)

# 3. Frontend (in a second terminal)
cd frontend
npm install
npm run dev                    # app on http://localhost:5173
```

**Run the sample tests:** `cd backend` then `python run_samples.py`, which writes `samples/results.md`.

---

## How it works

```
Vue page  ──►  FastAPI backend  ──►  Gemini (reads notes / plans the day)
                    │
                    └──►  PostgreSQL (notes + tasks)
```

| Part | Tech | Where it runs live |
|---|---|---|
| Frontend | Vue 3 + Vite | Render Static Site |
| Backend | Python, FastAPI, SQLAlchemy | Render Web Service |
| Database | PostgreSQL | Neon (free) |
| AI | Google Gemini (`gemini-3.5-flash-lite`, free tier) | Google |

---

## Decisions I made and why

- **Structured output instead of free text.** Gemini must answer in a fixed JSON shape (summary, then tasks with `task`, `owner`, `due_date`, `due_text`, `priority`, `project`, `warning`). My code never has to guess what the AI meant, and a bad answer fails loudly instead of silently.
- **"Never guess" for owners and dates.** The prompt says to leave the owner and date empty unless the notes really give them. A wrong owner is worse than "Unassigned", because someone might think a task is handled when it isn't.
- **Keep the original date words (`due_text`).** "Maybe next week" or "soonish" isn't a date, but it's still useful, so it's shown when you hover over the date.
- **⚠️ Warnings for human decisions.** Tasks that depend on a condition ("if someone gives me the content"), that the writer is unsure about ("I think"), or that nobody agreed to do get a yellow "Check" label.
- **The user can always fix the AI.** Owner, date, priority and done can all be edited, because AI output is a first draft, not the truth.
- **Don't trust the AI's output blindly, check it in code:**
  - An invalid date from the AI (e.g. `2026-13-45`) is treated as "no date" instead of crashing.
  - In *Plan my day*, any task id the AI invents, and any repeat, is thrown away, and at most 3 tasks are kept.
  - Empty notes are rejected before calling the AI.
- **Retry with backoff.** The free Gemini tier sometimes answers 503 ("high demand") or 429 ("too many requests"). The backend waits 2s, 4s, then 8s and tries again before giving up.
- **Low temperature (0.2).** This makes answers more consistent from run to run.
- **PostgreSQL + FastAPI + Vue.** These are the tools I already know, and I wanted to build a real full-stack app instead of a single script.
- **Keep it simple.** One user, no login. The brief said a simple app that works beats an ambitious one that doesn't.

---

## Testing: tricky cases

The `samples/` folder has 4 sets of notes, each testing a different difficult case:

| Sample | What it tests |
|---|---|
| `1_team_meeting.txt` | Clear owners and dates, plus a task nobody picked up and dates relative to an event ("before the demo") |
| `2_voice_note.txt` | Messy speech, no names (it's me talking to myself), vague times ("soonish", "maybe next week"), and doubt ("I think") |
| `3_study_group_chat.txt` | People arguing about who does what, and a conditional promise ("I'll do it if...") |
| `4_no_tasks.txt` | Notes with no tasks at all. The app must not invent any |

- `samples/results_v1.md` holds the **first run**, with notes on what the AI got wrong.
- `samples/results.md` holds the **second run**, after I improved the prompt.

---

## How I used AI to build it

I used **Claude** as a step-by-step mentor and pair programmer. It explained each step (setting up the tools, the database, the API, Vue, and deploying), and it wrote first versions of the code, which I put into my project, ran and tested myself.

Learning with Claude was interesting, and I learnt new things along the way. I quickly understood how the API works: I paste in messy notes, and it returns separate tasks, each with its own ID. I needed more help with setting up Git and with deploying, especially environment variables. At one point I copied a placeholder address into Render without replacing it, so my live app could not reach the backend. Claude helped me find the mistake, and I corrected the setting. I ran the app on my own computer, sent Claude the errors I got, and tested the live app myself.

Inside the product, **Gemini** does two jobs: reading notes into structured tasks, and planning the day.

How I checked the AI's work:
- I ran all the samples twice, before and after improving the prompt, and went through the results with Claude (see `results_v1.md` and `results.md`).
- I tested odd inputs: a single word, and notes with no tasks. The app did not invent any.
- I tested the live app just after midnight. Claude spotted the time zone bug below in my screenshot.

---

## Where the AI got it wrong, and what I did

**1. The AI misread my notes (round 1 of testing).** In `results_v1.md`:
- "Fix the login bug **before the demo**" got **no date**, even though the demo was "next Thursday".
- In my own voice note, every task was **"Unassigned"**, although they were obviously mine.
- Vague time words like "soonish" and "maybe next week" were **dropped**.
- Doubts were hidden: "due tomorrow **I think**" and "I'll do the slides **if** someone gives me the content" looked like normal, certain tasks.

**What I did:** With Claude's help, I added four rules to the prompt, one for each mistake, plus a new `warning` field. In round 2 (`results.md`) all four were fixed: the bug is due 24 Dec, my tasks are "Me", the vague words are kept, and the doubts show ⚠️.

**2. The AI coding assistant gave me an outdated model name.** The first code used `gemini-2.5-flash`, and Google answered *404: no longer available to new users*. I sent the error to Claude and switched to `gemini-3.5-flash-lite`. The model name is kept in `.env`, so it can change without touching the code.

**3. A time zone bug that only appeared live.** Just after midnight I typed "tomorrow" into the live app, and it gave me *today's* date. Render's server runs on UTC, 2 hours behind South Africa, so it still thought it was the day before. It never happened on my PC. Claude wrote the fix and I deployed it: the app now uses `Africa/Johannesburg` time in the backend, and the browser's own time zone in the frontend.

---

## What doesn't work yet (being honest)

- **AI results vary between runs.** For example, the same task was "medium" in one run and "high" in the next. That's why every field is editable.
- **Some warnings are noisy.** "Meet up to practise" got a warning that isn't really needed.
- **The free hosting sleeps,** so the first request after a quiet period takes about a minute.
- **One user only, no login.** Anyone with the link sees the same task list.
- **You can't delete or re-read a whole note yet,** only individual tasks.

## What I'd improve with more time

- **Ask my notes:** ask questions like "what did Thabo promise?" across all past notes, using retrieval.
- **Login,** so each person has their own tasks.
- **Smarter duplicates:** if the same task appears in two notes, merge them.
- **Automated tests** for the API, using a fake AI, so they run without an API key.
- **Group by project** view, and calendar export for due dates.

---

## Security

- API keys and database passwords live only in `.env` (ignored by Git) and in Render's environment variables. They are **never** in this repository.
