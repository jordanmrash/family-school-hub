"""Write this family's database access rules to build/firestore.rules, ready to publish."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import household

config = household.load(*sys.argv[1:2])[1]
out = Path(__file__).resolve().parents[2] / "build"
out.mkdir(exist_ok=True)
(out / "firestore.rules").write_text(household.rules(config), encoding="utf-8")
print(f"Access rules written for {len(config['parents'])} parent(s).")
