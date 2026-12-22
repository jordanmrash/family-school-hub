"""One-time sign-in giving the sync read-only Gmail access. The token goes to Keychain."""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import keychain
from google_auth_oauthlib.flow import InstalledAppFlow

SCOPES = ["https://www.googleapis.com/auth/gmail.readonly"]

flow = InstalledAppFlow.from_client_config(json.loads(keychain.load("gmail-client")), SCOPES)
creds = flow.run_local_server(
    host="127.0.0.1", port=8765, open_browser=False, timeout_seconds=900,
    access_type="offline", prompt="consent",
    authorization_prompt_message="OPEN {url}",
    success_message="Gmail access is set up. You can close this tab.",
)
if not creds.refresh_token:
    sys.exit("Google returned no refresh token; nothing stored")
keychain.store("gmail-token", creds.to_json())
print("gmail-token: stored in Keychain; scopes:", creds.scopes)
