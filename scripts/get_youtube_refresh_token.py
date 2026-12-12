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

print("\nAdd these as GitHub repository secrets:\n")
print("YT_CLIENT_ID     =", info["client_id"])
print("YT_CLIENT_SECRET =", info["client_secret"])
print("YT_REFRESH_TOKEN =", creds.refresh_token)

# Optional: confirm which channel was linked (direct HTTPS call, short timeout)
try:
    import requests
    r = requests.get(
        "https://www.googleapis.com/youtube/v3/channels",
        params={"part": "snippet", "mine": "true"},
        headers={"Authorization": f"Bearer {creds.token}"}, timeout=20)
    items = r.json().get("items", [])
    if items:
        print(f"\n✅ Linked channel: {items[0]['snippet']['title']}  (id {items[0]['id']})")
    else:
        print("\n⚠️  This Google account has no YouTube channel. Create one, then rerun.")
except Exception as e:
    print(f"\n(Couldn't confirm the channel name: {e}. The values above are still valid.)")
