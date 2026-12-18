"""Uploads a gameweek folder's videos to YouTube as PRIVATE, using each <video>.json caption.

Nothing is ever made public here: you review the private videos in YouTube Studio and
publish (or schedule) them yourself.

Credentials come from the YOUTUBE_TOKEN env var (GitHub secret) or youtube_token.json
(created once by youtube_auth.py). Progress is kept in <folder>/upload_log.json, so a run
stopped by the daily API quota resumes where it left off.
"""
import json
import os
import sys

from google.oauth2.credentials import Credentials
from google.auth.transport.requests import Request
from googleapiclient.discovery import build
from googleapiclient.errors import HttpError
from googleapiclient.http import MediaFileUpload

from fpl_captions import clean

SCOPES = [
    "https://www.googleapis.com/auth/youtube.upload",
    "https://www.googleapis.com/auth/youtube.readonly",
]
EXPECTED_CHANNEL = os.environ.get("YOUTUBE_CHANNEL_HANDLE", "@FPLTips-EveryGameWeek").lower()
LOG_NAME = "upload_log.json"


def load_credentials():
    raw = os.environ.get("YOUTUBE_TOKEN")
    if not raw and os.path.exists("youtube_token.json"):
        with open("youtube_token.json", encoding="utf-8") as f:
            raw = f.read()
    if not raw:
        return None
    creds = Credentials.from_authorized_user_info(json.loads(raw), SCOPES)
    if not creds.valid:
        creds.refresh(Request())
    return creds


def check_channel(youtube):
    """Refuses to upload unless the token belongs to the expected channel."""
    items = youtube.channels().list(part="snippet", mine=True).execute().get("items", [])
    if not items:
        raise SystemExit("This Google account has no YouTube channel.")
    handle = (items[0]["snippet"].get("customUrl") or "").lower()
    title = items[0]["snippet"]["title"]
    if handle != EXPECTED_CHANNEL:
        raise SystemExit(f"Token is for channel '{title}' ({handle}), expected {EXPECTED_CHANNEL}. "
                         "Re-run youtube_auth.py and pick the right channel.")
    print(f"Uploading to channel: {title} ({handle})")


def load_log(folder):
    path = os.path.join(folder, LOG_NAME)
    if os.path.exists(path):
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    return {"uploaded": {}, "complete": False}


def save_log(folder, log):
    with open(os.path.join(folder, LOG_NAME), "w", encoding="utf-8") as f:
        json.dump(log, f, indent=2)


def pending_videos(folder):
    metas = []
    for f in os.listdir(folder):
        if f.endswith(".json") and f != LOG_NAME:
            with open(os.path.join(folder, f), encoding="utf-8") as fh:
                meta = json.load(fh)
            if os.path.exists(os.path.join(folder, meta.get("video", ""))):
                metas.append(meta)
    return sorted(metas, key=lambda m: m.get("priority", 99))


def upload_folder(folder):
    creds = load_credentials()
    if creds is None:
        print("No YouTube token configured; skipping upload. Captions are in captions.md.")
        return None
    youtube = build("youtube", "v3", credentials=creds, cache_discovery=False)
    check_channel(youtube)

    log = load_log(folder)
    metas = pending_videos(folder)
    for meta in metas:
        name = meta["video"]
        if name in log["uploaded"]:
            continue
        body = {
            "snippet": {
                "title": clean(meta["title"])[:100],
                "description": clean(meta["description"])[:4900],
                "tags": [clean(t) for t in meta["tags"]],
                "categoryId": "17",  # Sports
                "defaultLanguage": "en",
                "defaultAudioLanguage": "en",
            },
            "status": {
                "privacyStatus": "private",  # draft: you publish it yourself in YouTube Studio
                "selfDeclaredMadeForKids": False,
            },
        }
        media = MediaFileUpload(os.path.join(folder, name), mimetype="video/mp4",
                                chunksize=8 * 1024 * 1024, resumable=True)
        print(f"Uploading {name} ...")
        try:
            request = youtube.videos().insert(part="snippet,status", body=body, media_body=media)
            response = None
            while response is None:
                _, response = request.next_chunk()
        except HttpError as e:
            reason = ""
            try:
                reason = json.loads(e.content)["error"]["errors"][0]["reason"]
            except Exception:
                pass
            if reason in ("quotaExceeded", "uploadLimitExceeded", "rateLimitExceeded"):
                print(f"YouTube limit reached ({reason}); the next run will continue from here.")
                break
            raise
        vid = response["id"]
        log["uploaded"][name] = {
            "id": vid,
            "title": meta["title"],
            "studio": f"https://studio.youtube.com/video/{vid}/edit",
        }
        save_log(folder, log)
        print(f"  -> private video {vid}")

    log["complete"] = all(m["video"] in log["uploaded"] for m in metas)
    save_log(folder, log)
    return log


def write_summary(log, gw):
    lines = [f"## GW{gw} uploads (private drafts)", ""]
    if not log:
        lines.append("No YouTube token set, so nothing was uploaded. Videos and captions.md are on the release.")
    else:
        for name, info in log["uploaded"].items():
            lines.append(f"- [{info['title']}]({info['studio']})")
        lines += ["", "Complete." if log["complete"] else "Not finished; the next scheduled run continues.",
                  "", "Review each one in YouTube Studio, then set it to Public or schedule it."]
    text = "\n".join(lines)
    print(text)
    if os.environ.get("GITHUB_STEP_SUMMARY"):
        with open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8") as f:
            f.write(text + "\n")


if __name__ == "__main__":
    folder = sys.argv[1] if len(sys.argv) > 1 else "."
    log = upload_folder(folder)
    write_summary(log, os.path.basename(os.path.abspath(folder)).replace("GW", ""))
