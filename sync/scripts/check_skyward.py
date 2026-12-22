"""Live check: sign in once, read everything, print a summary."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import household
import main

for student, profile in household.load()[0].items():
    if profile["portal"] != "skyward":
        continue
    book = main.read_skyward(student, profile)
    details = {(d["id"], d["term"]): d for d in book["details"]}
    print(f"\n{profile['name']}")
    for c in book["courses"]:
        for term, letter in c["grades"].items():
            d = details.get((c["id"], term), {})
            print(" ", c["course"], term, letter, d.get("percent") or d.get("score") or "", len(d.get("assignments", [])), "assignments")
    print(" ", len(book["missing"]), "missing")
