"""GitHub Actions entry point.

    python pipeline.py check   # decides what to do; writes gw/action to GITHUB_OUTPUT
    python pipeline.py run     # renders (if needed), stores the GW as a GitHub release, uploads private drafts

Each gameweek is one GitHub release tagged GW<n> holding the MP4s, caption JSONs, captions.md
and upload_log.json. A release that exists means that GW has been rendered.
To re-render a gameweek, delete its release (and any private uploads you don't want twice).
"""
import datetime as dt
import glob
import json
import os
import subprocess
import sys

import requests

RENDER_WINDOW_HOURS = float(os.environ.get("RENDER_WINDOW_HOURS", "36"))
FORCE = os.environ.get("FORCE_RENDER", "false").lower() == "true"


def gh(*args, check=True):
    return subprocess.run(["gh", *args], capture_output=True, text=True, check=check)


def next_gameweek():
    data = requests.get("https://fantasy.premierleague.com/api/bootstrap-static/",
                        headers={"User-Agent": "Mozilla/5.0"}, timeout=30).json()
    for ev in data["events"]:
        if ev["is_next"]:
            deadline = dt.datetime.fromisoformat(ev["deadline_time"].replace("Z", "+00:00"))
            hours = (deadline - dt.datetime.now(dt.timezone.utc)).total_seconds() / 3600
            return ev["id"], deadline, hours
    return None, None, None


def release_exists(tag):
    return gh("release", "view", tag, check=False).returncode == 0


def uploads_complete(tag, tmp="_log"):
    os.makedirs(tmp, exist_ok=True)
    r = gh("release", "download", tag, "-p", "upload_log.json", "-D", tmp, "--clobber", check=False)
    path = os.path.join(tmp, "upload_log.json")
    if r.returncode != 0 or not os.path.exists(path):
        return False
    with open(path, encoding="utf-8") as f:
        return json.load(f).get("complete", False)


def output(**kv):
    print(kv)
    if os.environ.get("GITHUB_OUTPUT"):
        with open(os.environ["GITHUB_OUTPUT"], "a") as f:
            for k, v in kv.items():
                f.write(f"{k}={v}\n")


def check():
    gw, deadline, hours = next_gameweek()
    if gw is None:
        return output(action="none", gw="", reason="season over")
    tag = f"GW{gw}"
    has_yt = bool(os.environ.get("HAS_YOUTUBE_TOKEN") == "true")
    if release_exists(tag):
        if has_yt and hours > 0 and not uploads_complete(tag):
            return output(action="resume", gw=gw, reason="uploads unfinished")
        return output(action="none", gw=gw, reason=f"{tag} already done")
    if FORCE or 0 < hours <= RENDER_WINDOW_HOURS:
        return output(action="render", gw=gw, reason=f"deadline {deadline:%a %d %b %H:%M} UTC in {hours:.0f}h")
    return output(action="none", gw=gw, reason=f"deadline in {hours:.0f}h, outside {RENDER_WINDOW_HOURS:.0f}h window")


def remove_uploaded_videos(tag, log_path):
    """Deletes each MP4 from the GitHub release once YouTube has it (it stays downloadable from
    YouTube Studio). Captions, captions.md and upload_log.json stay on the release as a record."""
    with open(log_path, encoding="utf-8") as f:
        uploaded = json.load(f).get("uploaded", {})
    on_release = set(gh("release", "view", tag, "--json", "assets", "-q", ".assets[].name").stdout.split())
    for name in uploaded:
        if name in on_release:
            gh("release", "delete-asset", tag, name, "-y", check=False)
            print(f"Removed {name} from GitHub (it is on YouTube).")


def run():
    action, gw = os.environ["ACTION"], os.environ["GW"]
    tag, folder = f"GW{gw}", f"GW{gw}"
    if action == "render":
        r = subprocess.run([sys.executable, "run_all.py"])
        files = glob.glob(f"{folder}/*.mp4") + glob.glob(f"{folder}/*.json") + glob.glob(f"{folder}/captions.md")
        if not glob.glob(f"{folder}/*.mp4"):
            raise SystemExit("No videos rendered.")
        notes = (f"Gameweek {gw} videos, rendered automatically. Captions for each video are in captions.md.\n"
                 "Uploaded to YouTube as PRIVATE drafts; publish them yourself in YouTube Studio.\n"
                 "Each MP4 is removed from this release once YouTube has it.")
        gh("release", "create", tag, *files, "--title", f"Gameweek {gw}", "--notes", notes)
        if r.returncode != 0:
            print("Some scripts failed; uploading the videos that did render.")
    else:
        gh("release", "download", tag, "-D", folder, "--clobber")

    import youtube_upload
    try:
        log = youtube_upload.upload_folder(folder)
        youtube_upload.write_summary(log, gw)
    finally:
        # always record what did upload, so a failed run never re-uploads those videos
        if os.path.exists(f"{folder}/upload_log.json"):
            gh("release", "upload", tag, f"{folder}/upload_log.json", "--clobber")
            remove_uploaded_videos(tag, f"{folder}/upload_log.json")


if __name__ == "__main__":
    {"check": check, "run": run}[sys.argv[1]]()
