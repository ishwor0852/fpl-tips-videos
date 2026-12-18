"""One-time YouTube login. Run this on your own PC, not in GitHub.

    python youtube_auth.py               # opens a browser, saves youtube_token.json
    python youtube_auth.py --set-secret  # same, then stores it as the YOUTUBE_TOKEN GitHub secret

Needs client_secret.json (an OAuth "Desktop app" client from Google Cloud) in this folder.
When Google asks which account/channel to use, pick @FPLTips-EveryGameWeek.
"""
import json
import subprocess
import sys

from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build

from youtube_upload import SCOPES, check_channel

flow = InstalledAppFlow.from_client_secrets_file("client_secret.json", SCOPES)
creds = flow.run_local_server(port=0, prompt="consent", access_type="offline")

check_channel(build("youtube", "v3", credentials=creds, cache_discovery=False))

token = creds.to_json()
with open("youtube_token.json", "w", encoding="utf-8") as f:
    f.write(token)
print("Saved youtube_token.json (keep it private; it is git-ignored).")

if "--set-secret" in sys.argv:
    subprocess.run(["gh", "secret", "set", "YOUTUBE_TOKEN"], input=token, text=True, check=True)
    print("Stored as GitHub secret YOUTUBE_TOKEN.")
