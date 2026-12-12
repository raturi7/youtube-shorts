"""Run ONCE on your own computer to authorise uploads to your channel.

1. Google Cloud Console → enable "YouTube Data API v3".
2. OAuth consent screen → External → add yourself as a test user,
   then click "Publish app" (otherwise the token expires after 7 days).
3. Credentials → Create OAuth client ID → "Desktop app" → download JSON
   and save it next to this script as client_secret.json.
4. pip install google-auth-oauthlib && python scripts/get_youtube_refresh_token.py
5. Sign in, and if you have several channels pick the one to upload to.
   The script prints the linked channel name so you can confirm it.
Copy the printed values into your GitHub repo secrets.
"""
import json
from pathlib import Path

from google_auth_oauthlib.flow import InstalledAppFlow

SCOPES = [
    "https://www.googleapis.com/auth/youtube.upload",
    "https://www.googleapis.com/auth/youtube.readonly",  # to confirm which channel
]
secret = Path(__file__).with_name("client_secret.json")

flow = InstalledAppFlow.from_client_secrets_file(str(secret), SCOPES)
creds = flow.run_local_server(port=0, access_type="offline", prompt="consent")
info = json.loads(secret.read_text())
info = info.get("installed") or info.get("web")

from googleapiclient.discovery import build

me = build("youtube", "v3", credentials=creds).channels().list(
    part="snippet", mine=True).execute().get("items", [])
if not me:
    raise SystemExit("This Google account has no YouTube channel. Create one first, then rerun.")
print(f"\n✅ Linked channel: {me[0]['snippet']['title']}  (id {me[0]['id']})")
print("   If this is the wrong channel, rerun and pick the right account/brand channel.")

print("\nAdd these as GitHub repository secrets:\n")
print("YT_CLIENT_ID     =", info["client_id"])
print("YT_CLIENT_SECRET =", info["client_secret"])
print("YT_REFRESH_TOKEN =", creds.refresh_token)
