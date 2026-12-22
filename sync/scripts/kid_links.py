"""Show or replace the kids' private links. Run it yourself: the links are secrets.

  uv run python scripts/kid_links.py            # print every link
  uv run python scripts/kid_links.py new ava    # turn Ava's old link off and make a new one
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import household
import keychain
import share
from store.firestore import Firestore

students, config = household.load()
site = config["website"] or f"https://{json.loads(keychain.load('firestore-key'))['project_id']}.web.app"
SITE = f"{site.rstrip('/')}/#k="

if sys.argv[1:2] == ["new"] and len(sys.argv) == 3 and sys.argv[2] in students:
    student, store = sys.argv[2], Firestore()
    old = share.key_for(student)
    keychain.store(f"kid-link-{student}", share.new_key())
    share.publish(store, [student])
    store.db.collection("shared").document(old).delete()
    print(f"{student}'s old link no longer works. New link:")
    print(f"  {SITE}{share.key_for(student)}")
elif len(sys.argv) == 1:
    for student in students:
        print(f"{student}: {SITE}{share.key_for(student)}")
else:
    sys.exit(__doc__)
