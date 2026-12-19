"""list_models.py: shows which Gemini models your key can use."""
from ai import client

for m in client.models.list():
    if "flash" in m.name:
        print(m.name)
