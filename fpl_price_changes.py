import os
import fpl_utils
from moviepy.editor import (
    TextClip,
    CompositeVideoClip,
    AudioFileClip,
    ImageClip,
    ColorClip,
    concatenate_audioclips,
)

def get_price_watchlist():
    bootstrap, _, t_short, _, target_gw, _ = fpl_utils.get_bootstrap_data()
    next5_map, _ = fpl_utils.get_next_5_fixtures(target_gw, t_short)

    players = []
    for p in bootstrap['elements']:
        net = p['transfers_in_event'] - p['transfers_out_event']
        players.append({
            'code': p['code'],
            'photo': p.get('photo'),
            'name': p['web_name'],
            'team': t_short[p['team']],
            'price': p['now_cost'] / 10.0,
            'ownership': float(p['selected_by_percent']),
            'net': net,
            'next5_list': next5_map.get(p['team'], [])
        })

    risers = sorted(players, key=lambda x: x['net'], reverse=True)[:3]
    fallers = sorted(players, key=lambda x: x['net'])[:2]

    watchlist = []
    for r in risers:
        watchlist.append(("RISE", r))
    for f in fallers:
        watchlist.append(("FALL", f))

    return target_gw, watchlist

def main():
    gw, watchlist = get_price_watchlist()

    segments = [
        ("intro", f"Make your transfers before tonight's FPL price changes. These five players are most likely to rise or drop in Gameweek {gw}.")
    ]
    for idx, (direction, p) in enumerate(watchlist):
        action = "rising in price" if direction == "RISE" else "dropping in price"
        segments.append((f"row_{idx}", f"{p['name']} at {p['price']} million, {action}."))
    segments.append(("outro", "Beat the price changes and subscribe for daily FPL alerts!"))

    temp_files, seg_clips, timings = [], [], {}
    current_t = 0.0
    for idx, (tag, text) in enumerate(segments):
        seg_file = f"temp_price_{idx}.mp3"
        fpl_utils.generate_voiceover(text, seg_file)
        temp_files.append(seg_file)
        clip = AudioFileClip(seg_file)
        seg_clips.append(clip)
        timings[tag] = current_t
        current_t += clip.duration

    video_duration = current_t + 1.0
    audio_path = "fpl_voice_price.mp3"
    full_voice = concatenate_audioclips(seg_clips)
    full_voice.write_audiofile(audio_path, fps=44100, logger=None)

    full_voice.close()
    for c in seg_clips:
        c.close()
    for f in temp_files:
        if os.path.exists(f):
            os.remove(f)

    final_audio = fpl_utils.build_audio_track(audio_path, video_duration)
    bg = fpl_utils.get_bg_clip(video_duration)

    header = TextClip(
        f"GW{gw} • TONIGHT'S PRICE WATCHLIST",
        fontsize=46, color='white', font='Arial-Bold', stroke_color='black', stroke_width=2
    ).set_position(('center', 45)).set_duration(video_duration)

    watermark = TextClip(fpl_utils.WATERMARK, fontsize=28, color='white', font='Arial-Bold', stroke_color='black', stroke_width=2).set_opacity(0.85).set_position((55, 1775)).set_duration(video_duration)
    progress = ColorClip(size=(1080, 12), color=(0, 255, 135)).set_duration(video_duration).resize(lambda t: (max(1, int(1080 * (t / video_duration))), 12)).set_position((0, 1908))

    clips = [bg, header, watermark, progress]
    os.makedirs("temp_cards", exist_ok=True)

    start_y = 140
    row_step = 320
    for idx, (direction, p) in enumerate(watchlist):
        y = start_y + (idx * row_step)
        start_t = timings[f"row_{idx}"]

        is_rise = direction == "RISE"
        box_col = (15, 80, 45) if is_rise else (95, 20, 25)
        tag_col = '#00FF87' if is_rise else '#FF4B4B'
        tag_txt_col = 'black' if is_rise else 'white'
        tag_label = f"▲ +£0.1m (Net: +{p['net']:,})" if is_rise else f"▼ -£0.1m (Net: {p['net']:,})"
        fdr_img = fpl_utils.create_fdr_bar_image(p['next5_list'], f"temp_cards/price_fdr_{idx}.png", width=540, height=42, font_size=20)

        box = ColorClip(size=(980, 295), color=box_col).set_opacity(0.92).set_position((50, y)).set_start(start_t).set_end(video_duration)
        photo = ImageClip(fpl_utils.download_player_photo(p['code'], p.get('photo'))).resize(height=260).set_position((80, y + 18)).set_start(start_t).set_end(video_duration)
        name_txt = TextClip(
            f"{p['name']} ({p['team']}) • £{p['price']}m ({p['ownership']}%)",
            fontsize=32, color='white', font='Arial-Bold'
        ).set_position((360, y + 28)).set_start(start_t).set_end(video_duration)
        badge = TextClip(
            tag_label, fontsize=27, color=tag_txt_col, font='Arial-Bold', bg_color=tag_col
        ).set_position((360, y + 95)).set_start(start_t).set_end(video_duration)
        fdr_clip = ImageClip(fdr_img).set_position((360, y + 175)).set_start(start_t).set_end(video_duration)

        clips.extend([box, photo, name_txt, badge, fdr_clip])

    out_name = f"gameweek_{gw}_price_changes.mp4"
    final_video = CompositeVideoClip(clips, size=(1080, 1920)).set_duration(video_duration).set_audio(final_audio)
    final_video.write_videofile(out_name, fps=30, codec="libx264", audio_codec="aac", threads=4, logger=None)

    final_video.close()
    final_audio.close()
    if os.path.exists(audio_path):
        os.remove(audio_path)
    fpl_utils.save_caption(out_name, "price_changes", gw,
        [p['name'] for d, p in watchlist if d == "RISE"],
        [("📈 Rise watch: " if d == "RISE" else "📉 Fall watch: ") + f"{p['name']} ({p['team']}, £{p['price']}m)" for d, p in watchlist])
    print(f"Saved: {out_name}")

if __name__ == "__main__":
    main()