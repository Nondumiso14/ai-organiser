
"""try_ai.py: a quick test. Run: python try_ai.py"""
from ai import analyse_notes

notes = """Team sync Monday. Thabo will send the budget draft by Friday.
We need to book the venue for the workshop, nobody picked it up yet.
Lerato to call the client tomorrow about the contract. Also someone should update the website at some point."""

result = analyse_notes(notes)
print("SUMMARY:", result.summary)
print()
for item in result.action_items:
    print(f"- {item.task} | owner: {item.owner or 'Unassigned'} | due: {item.due_date or 'No date'} ({item.due_text}) | {item.priority}")