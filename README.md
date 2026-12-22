# FPL Tips, Every Gameweek: automated Shorts

Python scripts that turn live Fantasy Premier League data into 10 voiced vertical videos
(1080×1920) each gameweek, write a YouTube caption for each one, and upload them to
**@FPLTips-EveryGameWeek as Private drafts**. Nothing goes public until you publish it in YouTube Studio.

## How the automation runs

`.github/workflows/gameweek-videos.yml` checks the FPL API every 6 hours.

1. When the next deadline is **within 36 hours** and that gameweek has no release yet, it renders all 10 videos (10 keeps within YouTube's daily upload limit) on a Windows runner.
2. It creates a GitHub release `GW<n>` with the MP4s, a caption JSON per video, `captions.md` (copy-paste ready) and `upload_log.json`.
3. It uploads every video to YouTube as **Private** with its title, description and tags, then lists the YouTube Studio links in the run summary.
4. You review each one in YouTube Studio and switch it to Public (or schedule it).
5. Once a video is on YouTube, its MP4 is deleted from the GitHub release to save space. The captions stay on the release. To get a video back, use YouTube Studio → Content → ⋮ → Download.

If YouTube's daily limit stops the uploads partway, the next run carries on from where it stopped.

Run it by hand from **Actions → Gameweek videos → Run workflow** (tick *force render* to render now, whatever the deadline).
To redo a gameweek, delete its release and run it again.

## One-time YouTube setup

1. In [Google Cloud Console](https://console.cloud.google.com/), create a project and enable **YouTube Data API v3**.
2. **OAuth consent screen:** choose External, add yourself as a test user, then click **Publish app** so it is *In production*. In *Testing* mode Google expires the login every 7 days. An unverified app only shows you a warning screen, which is fine for your own channel.
3. **Credentials → Create OAuth client ID → Desktop app.** Download the JSON as `client_secret.json` into this folder. It is git-ignored.
4. Run:
   ```
   python youtube_auth.py --set-secret
   ```
   Sign in, pick the **@FPLTips-EveryGameWeek** channel, and the script stores the login as the `YOUTUBE_TOKEN` repo secret. It refuses any other channel.
5. **To be able to publish uploads:** Google locks videos uploaded by an *unaudited* API project to Private. Until your project passes the free
   [YouTube API audit](https://support.google.com/youtube/contact/yt_api_form), you can't switch those uploads to Public.
   Meanwhile, use the MP4s and `captions.md` from the GitHub release to upload by hand in YouTube Studio.

Without `YOUTUBE_TOKEN`, the workflow still renders and releases every gameweek, but it skips the upload.

## Running locally

```
pip install -r requirements.txt
python run_all.py            # renders everything into GW<n>/ with captions.md
python youtube_upload.py GW17   # optional: upload that folder as private drafts
```
Requires ImageMagick (for moviepy text).

## Files

| File | What it does |
|---|---|
| `fpl_*.py` | One script per video format |
| `fpl_utils.py` | FPL API access, player cards, fixture strips, voiceover, watermark |
| `fpl_captions.py` | Title, description and tags per format, in the channel's style |
| `run_all.py` | Renders every format into `GW<n>/` |
| `pipeline.py` | GitHub Actions logic: when to render, releases, uploads |
| `youtube_auth.py` / `youtube_upload.py` | One-time login / private uploads |
| `Youtube Description/` | The original hand-written descriptions the captions are modelled on |
