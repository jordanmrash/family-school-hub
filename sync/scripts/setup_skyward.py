"""Type a Skyward login once. It goes straight into this Mac's Keychain.

  setup_skyward.py        the parent's sign-in, for one kid at OPRFHS
  setup_skyward.py ava    a kid's own sign-in, needed when two kids are at OPRFHS
"""
import getpass
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import keychain

print("\nSkyward login for the Family School Hub. Nothing you type is shown or sent anywhere.\n")
name = "skyward" + "".join(f"-{kid}" for kid in sys.argv[1:2])
username = input("Skyward username: ").strip()
password = getpass.getpass("Skyward password (hidden while you type): ")
if not password or password != getpass.getpass("Type it once more to confirm: "):
    sys.exit("\nThe two entries were empty or didn't match. Nothing saved. Please run this again.")
secret = json.dumps({"username": username, "password": password})
keychain.store(name, secret)
if keychain.load(name) != secret:
    sys.exit("\nKeychain check failed. Please try again.")
print("\nSaved to Keychain.")
