"""run_samples.py: runs every sample note through the AI and saves the results.

Run: python run_samples.py
It writes ../samples/results.md, which is your proof that you tested it.
Read the results and check them yourself: did the AI guess an owner or date it shouldn't have?
"""
from datetime import date
from pathlib import Path

from ai import analyse_notes

samples = Path(__file__).parent.parent / "samples"
lines = [f"# Sample results (run on {date.today().isoformat()})\n"]

for file in sorted(samples.glob("*.txt")):
    print(f"Reading {file.name}...")
    result = analyse_notes(file.read_text(encoding="utf-8"))
    lines.append(f"## {file.name}\n")
    lines.append(f"**Summary:** {result.summary}\n")
    if not result.action_items:
        lines.append("_No action items found._\n")
    else:
        lines.append("| Task | Owner | Due | Words in notes | Priority | Warning |")
        lines.append("|---|---|---|---|---|---|")
        for i in result.action_items:
            lines.append(
                f"| {i.task} | {i.owner or 'Unassigned'} | {i.due_date or 'No date'} "
                f"| {i.due_text or '-'} | {i.priority} | {i.warning or '-'} |"
            )
    lines.append("\n**My check:** (write here what the AI got right or wrong)\n")

out = samples / "results.md"
out.write_text("\n".join(lines), encoding="utf-8")
print(f"Done. Open {out}")
