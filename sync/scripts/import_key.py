"""Move a downloaded Google credential file into Keychain, then delete the file.

Usage: import_key.py gmail-client|firestore-key <path to JSON>
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import keychain

EXPECTED = {
    "gmail-client": lambda d: "client_secret" in d.get("installed", {}),
    "firestore-key": lambda d: d.get("type") == "service_account" and "private_key" in d,
}

name, path = sys.argv[1], Path(sys.argv[2])
text = path.read_text()
if not EXPECTED[name](json.loads(text)):
    sys.exit(f"{path.name} is not a valid {name} file; nothing stored or deleted")
keychain.store(name, text)
if keychain.load(name) != text:
    sys.exit("Keychain read-back did not match; file kept")
path.unlink()
print(f"{name}: stored in Keychain and verified; downloaded file deleted")
