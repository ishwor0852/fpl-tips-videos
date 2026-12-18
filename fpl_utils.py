import os
import sys
import glob
import shutil
import requests
import asyncio
import edge_tts
from PIL import Image, ImageDraw, ImageFont

# --- Windows ImageMagick Fix (Must run before moviepy) ---
if os.name == 'nt':
    magick_path = shutil.which("magick")
    if not magick_path:
        im_paths = glob.glob(r"C:\Program Files\ImageMagick-*\magick.exe")
        if im_paths:
            magick_path = im_paths[0]
    if magick_path:
        os.environ["IMAGEMAGICK_BINARY"] = magick_path
# ---------------------------------------------------------

from moviepy.editor import ColorClip, ImageClip, AudioFileClip, CompositeAudioClip
import moviepy.audio.fx.all as afx

WATERMARK = "@FPLTips-EveryGameWeek"

_SESSION = requests.Session()
_SESSION.headers.update({
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/128.0.0.0 Safari/537.36"
})

def fpl_get(url, tries=4, timeout=20):
    """GET with a browser User-Agent and retries (the FPL API is flaky from cloud runners)."""
    import time
    last = None
    for attempt in range(tries):
        try:
            res = _SESSION.get(url, timeout=timeout)
            if res.status_code == 200:
                return res
            last = RuntimeError(f"HTTP {res.status_code} for {url}")
        except requests.RequestException as e:
            last = e
        time.sleep(2 * (attempt + 1))
    raise last

def save_caption(video_file, kind, gw, names, bullets):
    """Writes the YouTube title/description/tags sidecar (<video>.json) for a rendered video."""
    import fpl_captions
    try:
        path = fpl_captions.write_caption(video_file, kind, gw, names, bullets)
        print(f"Caption: {path}")
    except Exception as e:
        print(f"Warning: caption not written for {video_file} ({e})")

# AI Voice Pronunciation Dictionary (2026/27 Premier League)
VOICE_NAMES = {
    "ARS": "Arsenal", "AVL": "Aston Villa", "BOU": "Bournemouth",
    "BRE": "Brentford", "BHA": "Brighton", "CHE": "Chelsea",
    "COV": "Coventry City", "CRY": "Crystal Palace", "EVE": "Everton",
    "FUL": "Fulham", "HUL": "Hull City", "IPS": "Ipswich Town",
    "LEE": "Leeds United", "LEI": "Leicester City", "LIV": "Liverpool",
    "MCI": "Manchester City", "MUN": "Manchester United", "NEW": "Newcastle United",
    "NFO": "Nottingham Forest", "SOU": "Southampton", "SUN": "Sunderland",
    "TOT": "Tottenham Hotspur", "WHU": "West Ham United", "WOL": "Wolverhampton Wanderers"
}

# Full-Screen Pitch Center Coordinates (1080x1920)
PITCH_POSITIONS = [
    (540, 95),                                       # GK
    (135, 375), (405, 375), (675, 375), (945, 375),  # DEF
    (135, 675), (405, 675), (675, 675), (945, 675),  # MID
    (340, 975), (740, 975)                           # FWD
]
SUB_X_POSITIONS = [135, 405, 675, 945]
SUB_Y = 1395

# Official FPL FDR Colors: (Background RGBA, Text RGBA)
FDR_STYLES = {
    1: ((20, 110, 50, 255), (255, 255, 255, 255)),
    2: ((1, 252, 122, 255), (15, 15, 20, 255)),
    3: ((231, 231, 231, 255), (15, 15, 20, 255)),
    4: ((255, 23, 81, 255), (255, 255, 255, 255)),
    5: ((128, 7, 45, 255), (255, 255, 255, 255)),
}

def get_bold_font(size):
    """Loads a clean bold TrueType font on Windows/Linux."""
    candidates = [
        "arialbd.ttf",
        r"C:\Windows\Fonts\arialbd.ttf",
        r"C:\Windows\Fonts\segoeuib.ttf",
        "DejaVuSans-Bold.ttf",
    ]
    for path in candidates:
        try:
            return ImageFont.truetype(path, size)
        except Exception:
            pass
    return ImageFont.load_default()

def draw_centered_text(draw, box, text, font, fill):
    """Draws text mathematically centered inside (x1, y1, x2, y2)."""
    x1, y1, x2, y2 = box
    bbox = draw.textbbox((0, 0), text, font=font)
    tw = bbox[2] - bbox[0]
    th = bbox[3] - bbox[1]
    tx = x1 + ((x2 - x1) - tw) // 2 - bbox[0]
    ty = y1 + ((y2 - y1) - th) // 2 - bbox[1]
    draw.text((tx, ty), text, font=font, fill=fill)

def get_bootstrap_data():
    """Fetches base FPL data and identifies target gameweeks."""
    print("Fetching live data from FPL API...")
    bootstrap = fpl_get("https://fantasy.premierleague.com/api/bootstrap-static/").json()

    target_gw = "Next"
    data_gw = 1
    for event in bootstrap['events']:
        if event['is_next']:
            target_gw = event['id']
            data_gw = target_gw - 1
            break

    teams_short = {team['id']: team['short_name'] for team in bootstrap['teams']}
    teams_full = {team['id']: VOICE_NAMES.get(team['short_name'], team['name']) for team in bootstrap['teams']}
    players = {p['id']: p for p in bootstrap['elements']}

    return bootstrap, players, teams_short, teams_full, target_gw, data_gw

def get_fixtures(target_gw, teams_short):
    """Fetches next gameweek opponents for FDR display."""
    fix_url = f"https://fantasy.premierleague.com/api/fixtures/?event={target_gw}"
    fixes = fpl_get(fix_url).json()
    next_fixtures = {}
    for f in fixes:
        h_id = f['team_h']
        a_id = f['team_a']
        h_opp = f"{teams_short[a_id].upper()} (H)"
        a_opp = f"{teams_short[h_id].upper()} (A)"

        next_fixtures[h_id] = next_fixtures.get(h_id, "") + (", " if h_id in next_fixtures else "") + h_opp
        next_fixtures[a_id] = next_fixtures.get(a_id, "") + (", " if a_id in next_fixtures else "") + a_opp

    return next_fixtures

def get_next_5_fixtures(start_gw, teams_short):
    """Returns (detailed_map, fdr_totals) for each team's next 5 fixtures in ALL CAPS."""
    all_fixes = fpl_get("https://fantasy.premierleague.com/api/fixtures/?future=1").json()
    end_gw = start_gw + 4
    upcoming = [f for f in all_fixes if f.get('event') and start_gw <= f['event'] <= end_gw]
    upcoming.sort(key=lambda x: x['event'])

    detailed = {}
    fdr_totals = {}
    for f in upcoming:
        h_id, a_id = f['team_h'], f['team_a']
        if len(detailed.get(h_id, [])) < 5:
            fdr_h = f.get('team_h_difficulty', 3)
            detailed.setdefault(h_id, []).append({'opp': teams_short[a_id].upper(), 'fdr': fdr_h})
            fdr_totals[h_id] = fdr_totals.get(h_id, 0) + fdr_h
        if len(detailed.get(a_id, [])) < 5:
            fdr_a = f.get('team_a_difficulty', 3)
            detailed.setdefault(a_id, []).append({'opp': teams_short[h_id].upper(), 'fdr': fdr_a})
            fdr_totals[a_id] = fdr_totals.get(a_id, 0) + fdr_a

    return detailed, fdr_totals

def get_placeholder_photo(photo_dir):
    """Generates a clean circular player silhouette when PL has no photo yet."""
    placeholder_path = os.path.join(photo_dir, "placeholder.png")
    if os.path.exists(placeholder_path) and os.path.getsize(placeholder_path) > 500:
        return placeholder_path

    img = Image.new("RGBA", (250, 250), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    draw.ellipse((10, 10, 240, 240), fill=(45, 10, 55, 230), outline=(0, 255, 135, 255), width=6)
    draw.ellipse((88, 58, 162, 132), fill=(210, 210, 220, 255))
    draw.pieslice((52, 140, 198, 255), start=180, end=360, fill=(210, 210, 220, 255))
    img.save(placeholder_path, "PNG")
    return placeholder_path

def download_player_photo(code, photo_filename=None, player_name="Unknown"):
    """Downloads official Premier League player cutouts using exact API photo/code assets."""
    photo_dir = os.path.join(os.getcwd(), "player_photos")
    os.makedirs(photo_dir, exist_ok=True)

    asset_id = str(photo_filename).replace(".jpg", "").replace(".png", "") if photo_filename else str(code)
    photo_path = os.path.join(photo_dir, f"{asset_id}.png")

    if os.path.exists(photo_path) and os.path.getsize(photo_path) > 1000:
        return photo_path

    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/128.0.0.0 Safari/537.36"
    }

    urls = [
        # Current PL CDN (no 'p' prefix)
        f"https://resources.premierleague.com/premierleague25/photos/players/500x500/{asset_id}.png",
        f"https://resources.premierleague.com/premierleague25/photos/players/110x140/{asset_id}.png",
        f"https://resources.premierleague.com/premierleague25/photos/players/110x140/{code}.png",
        # Legacy PL CDN (with 'p' prefix)
        f"https://resources.premierleague.com/premierleague/photos/players/250x250/p{asset_id}.png",
        f"https://resources.premierleague.com/premierleague/photos/players/110x140/p{asset_id}.png",
        f"https://resources.premierleague.com/premierleague/photos/players/250x250/p{code}.png",
    ]

    for url in urls:
        try:
            res = requests.get(url, headers=headers, timeout=8)
            if res.status_code == 200 and len(res.content) > 1000:
                with open(photo_path, "wb") as f:
                    f.write(res.content)
                return photo_path
        except Exception:
            pass

    return get_placeholder_photo(photo_dir)

def create_fdr_bar_image(fixtures_list, out_path, width=520, height=44, font_size=21):
    """Renders a horizontal row of up to 5 ALL CAPS, FDR color-coded fixture pills."""
    items = (fixtures_list or [])[:5]
    while len(items) < 5:
        items.append({'opp': 'TBD', 'fdr': 3})

    canvas = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    draw = ImageDraw.Draw(canvas)
    font = get_bold_font(font_size)

    gap = 4
    cell_w = (width - (gap * 4)) // 5

    for i, item in enumerate(items):
        opp = str(item.get('opp', 'TBD')).upper()
        fdr = int(item.get('fdr', 3))
        bg_col, txt_col = FDR_STYLES.get(fdr, FDR_STYLES[3])

        x1 = i * (cell_w + gap)
        x2 = x1 + cell_w
        draw.rounded_rectangle((x1, 0, x2, height - 1), radius=6, fill=bg_col)
        draw_centered_text(draw, (x1, 0, x2, height - 1), opp, font, txt_col)

    canvas.save(out_path, "PNG")
    return out_path

def build_pitch_player_card(
    player,
    tag_prefix="xi",
    photo_height=155,
    card_width=256,
    is_captain=False,
    is_sub=False,
    subtitle_override=None,
):
    """
    Renders a single centered RGBA PNG containing:
      1. Larger player cutout centered horizontally
      2. Centered Name + Price/Ownership plate directly underneath
      3. Centered ALL CAPS 5-fixture FDR color-coded strip directly underneath
    """
    card_dir = os.path.join(os.getcwd(), "temp_cards")
    os.makedirs(card_dir, exist_ok=True)
    out_path = os.path.join(card_dir, f"{tag_prefix}_{player['id']}.png")

    plate_h = 34
    fdr_h = 30
    total_h = photo_height + plate_h + fdr_h + 4

    canvas = Image.new("RGBA", (card_width, total_h), (0, 0, 0, 0))
    draw = ImageDraw.Draw(canvas)

    # 1. Player cutout centered horizontally
    photo_path = download_player_photo(player['code'], player.get('photo'), player.get('name', 'Unknown'))
    p_img = Image.open(photo_path).convert("RGBA")
    aspect = p_img.width / max(1, p_img.height)
    new_w = int(photo_height * aspect)
    p_img = p_img.resize((new_w, photo_height), Image.Resampling.LANCZOS)
    px = (card_width - new_w) // 2
    canvas.paste(p_img, (px, 0), p_img)

    # Captain badge
    if is_captain:
        cap_font = get_bold_font(20)
        bx1, by1, bx2, by2 = max(6, px - 14), 8, max(6, px - 14) + 34, 42
        draw.ellipse((bx1, by1, bx2, by2), fill=(15, 15, 20, 245), outline=(0, 255, 135, 255), width=2)
        draw_centered_text(draw, (bx1, by1, bx2, by2), "C", cap_font, (255, 255, 255, 255))

    # 2. Name & Price plate centered directly below photo
    plate_y1 = photo_height
    plate_y2 = plate_y1 + plate_h
    plate_bg = (225, 228, 232, 250) if is_sub else (255, 255, 255, 252)
    draw.rounded_rectangle((2, plate_y1, card_width - 3, plate_y2), radius=6, fill=plate_bg)

    if subtitle_override:
        label = subtitle_override
    elif is_sub:
        label = f"SUB: {player['name']} £{player['price']}m"
    else:
        label = f"{player['name']} • £{player['price']}m"

    name_font = get_bold_font(18 if len(label) <= 18 else 16)
    draw_centered_text(draw, (4, plate_y1, card_width - 4, plate_y2), label, name_font, (10, 10, 15, 255))

    # 3. Color-coded ALL CAPS 5-fixture strip centered directly below name plate
    fdr_y1 = plate_y2 + 3
    fdr_y2 = fdr_y1 + fdr_h
    items = (player.get('next5_list') or [])[:5]
    while len(items) < 5:
        items.append({'opp': 'TBD', 'fdr': 3})

    gap = 3
    inner_w = card_width - 4
    cell_w = (inner_w - (gap * 4)) // 5
    fdr_font = get_bold_font(15)

    for i, item in enumerate(items):
        opp = str(item.get('opp', 'TBD')).upper()
        fdr = int(item.get('fdr', 3))
        bg_col, txt_col = FDR_STYLES.get(fdr, FDR_STYLES[3])

        cx1 = 2 + i * (cell_w + gap)
        cx2 = cx1 + cell_w
        draw.rounded_rectangle((cx1, fdr_y1, cx2, fdr_y2), radius=4, fill=bg_col)
        draw_centered_text(draw, (cx1, fdr_y1, cx2, fdr_y2), opp, fdr_font, txt_col)

    canvas.save(out_path, "PNG")
    return out_path, card_width, total_h

def generate_voiceover(script, audio_filename="fpl_voice.mp3"):
    """Generates AI British male voiceover."""
    communicate = edge_tts.Communicate(script, "en-GB-RyanNeural")
    asyncio.run(communicate.save(audio_filename))
    return audio_filename

def build_audio_track(voice_path, video_duration):
    """Blends voiceover with beat.mp3 (if available)."""
    voice_clip = AudioFileClip(voice_path)
    beat_path = os.path.join(os.getcwd(), "beat.mp3")
    if os.path.exists(beat_path):
        try:
            bg_music = AudioFileClip(beat_path)
            if bg_music.duration < video_duration:
                bg_music = afx.audio_loop(bg_music, duration=video_duration)
            else:
                bg_music = bg_music.subclip(0, video_duration)
            bg_music = bg_music.volumex(0.12)
            return CompositeAudioClip([voice_clip, bg_music])
        except Exception as e:
            print(f"Warning: Could not load beat.mp3 ({e}).")
    return voice_clip

def get_pitch_background(video_duration):
    """Loads fpl_bg.jpg covering the full 1080x1920 vertical canvas."""
    bg_path = os.path.join(os.getcwd(), "fpl_bg.jpg")
    if os.path.exists(bg_path):
        try:
            return ImageClip(bg_path).resize(newsize=(1080, 1920)).set_duration(video_duration)
        except Exception:
            pass
    return ColorClip(size=(1080, 1920), color=(14, 116, 56)).set_duration(video_duration)

def get_bg_clip(video_duration):
    """Loads fpl_bg.jpg at full brightness for full-screen videos."""
    bg_path = os.path.join(os.getcwd(), "fpl_bg.jpg")
    try:
        return ImageClip(bg_path).resize(newsize=(1080, 1920)).set_duration(video_duration)
    except Exception:
        return ColorClip(size=(1080, 1920), color=(55, 0, 60)).set_duration(video_duration)

def runall():
    """Delegates batch rendering to run_all.py so all videos save inside GW**."""
    import run_all
    run_all.main()

if __name__ == "__main__":
    arg = sys.argv[1].lower().lstrip("-") if len(sys.argv) > 1 else "runall"
    if arg in ("runall", "all"):
        runall()
    else:
        print("Usage: python run_all.py")