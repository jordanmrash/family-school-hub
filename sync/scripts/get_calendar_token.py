"""One-time sign-in giving the sync read-only access to the family Google calendar. The token goes to Keychain."""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import keychain
from google_auth_oauthlib.flow import InstalledAppFlow

SCOPES = ["https://www.googleapis.com/auth/calendar.readonly"]

flow = InstalledAppFlow.from_client_config(json.loads(keychain.load("gmail-client")), SCOPES)
creds = flow.run_local_server(
    host="127.0.0.1", port=8765, open_browser=False, timeout_seconds=900,
    access_type="offline", prompt="consent",
    authorization_prompt_message="OPEN {url}",
    success_message="Calendar access is set up. You can close this tab.",
)
if not creds.refresh_token:
    sys.exit("Google returned no refresh token; nothing stored")
keychain.store("calendar-token", creds.to_json())
print("calendar-token: stored in Keychain; scopes:", creds.scopes)
