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

POS_LABELS = {2: "DEFENDER", 3: "MIDFIELDER", 4: "FORWARD"}

def get_budget_enablers():
    bootstrap, _, t_short, t_full, target_gw, _ = fpl_utils.get_bootstrap_data()
    next5_map, _ = fpl_utils.get_next_5_fixtures(target_gw, t_short)

    budget_pool = []
    for p in bootstrap['elements']:
        price = p['now_cost'] / 10.0
        if p['status'] == 'a' and p['element_type'] in [2, 3, 4] and price <= 5.0 and p['minutes'] > 90:
            points = p['total_points']
            form = float(p['form'])
            ppm = round(points / price, 1)
            budget_pool.append({
                'id': p['id'],
                'code': p['code'],
                'photo': p.get('photo'),
                'name': p['web_name'],
                'team': t_short[p['team']],
                'team_full': t_full[p['team']],
                'price': price,
                'points': points,
                'form': form,
                'ppm': ppm,
                'ict': p.get('ict_index', '0.0'),
                'pos': p['element_type'],
                'pos_name': POS_LABELS[p['element_type']],
                'score': ppm + (form * 2),
                'next5_list': next5_map.get(p['team'], [])
            })

    picks = []
    picked_ids = set()
    for pos_id in [2, 3, 4]:
        pos_cands = [p for p in budget_pool if p['pos'] == pos_id]
        if pos_cands:
            best = max(pos_cands, key=lambda x: x['score'])
            picks.append(best)
            picked_ids.add(best['id'])

    if len(picks) < 3:
        remaining = sorted([p for p in budget_pool if p['id'] not in picked_ids], key=lambda x: x['score'], reverse=True)
        picks.extend(remaining[: 3 - len(picks)])

    return target_gw, picks[:3]

def main():
    gw, enablers = get_budget_enablers()

    segments = [
        ("intro", f"Need funds for a premium attacker in Gameweek {gw}? These three budget enablers under five million pounds are outscoring players twice their price.")
    ]
    for idx, p in enumerate(enablers):
        segments.append((
            f"enab_{idx}",
            f"Number {idx + 1}: {p['name']} from {p['team_full']} at {p['price']} million, delivering {p['points']} points and {p['ppm']} points per million."
        ))
    segments.append(("outro", "Save this video to free up your FPL budget, and subscribe for weekly picks!"))

    temp_files, seg_clips, timings = [], [], {}
    current_t = 0.0
    for idx, (tag, text) in enumerate(segments):
        seg_file = f"temp_enab_{idx}.mp3"
        fpl_utils.generate_voiceover(text, seg_file)
        temp_files.append(seg_file)
        clip = AudioFileClip(seg_file)
        seg_clips.append(clip)
        timings[tag] = current_t
        current_t += clip.duration

    video_duration = current_t + 1.0
    audio_path = "fpl_voice_enab.mp3"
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
        f"GW{gw} • BEST ENABLERS UNDER £5.0M",
        fontsize=46, color='#00FF87', font='Arial-Bold', stroke_color='black', stroke_width=2
    ).set_position(('center', 45)).set_duration(video_duration)

    watermark = TextClip(fpl_utils.WATERMARK, fontsize=28, color='white', font='Arial-Bold', stroke_color='black', stroke_width=2).set_opacity(0.85).set_position((55, 1775)).set_duration(video_duration)
    progress = ColorClip(size=(1080, 12), color=(0, 255, 135)).set_duration(video_duration).resize(lambda t: (max(1, int(1080 * (t / video_duration))), 12)).set_position((0, 1908))

    clips = [bg, header, watermark, progress]
    os.makedirs("temp_cards", exist_ok=True)

    y_positions = [145, 675, 1205]
    for idx, p in enumerate(enablers):
        y = y_positions[idx]
        start_t = timings[f"enab_{idx}"]

        fdr_img = fpl_utils.create_fdr_bar_image(p['next5_list'], f"temp_cards/enab_fdr_{idx}.png", width=540, height=46, font_size=22)

        box = ColorClip(size=(980, 500), color=(20, 45, 70)).set_opacity(0.92).set_position((50, y)).set_start(start_t).set_end(video_duration)
        badge = TextClip(f"#{idx + 1} • {p['pos_name']} • £{p['price']}M", fontsize=28, color='black', font='Arial-Bold', bg_color='#00FF87').set_position((85, y + 20)).set_start(start_t).set_end(video_duration)
        photo = ImageClip(fpl_utils.download_player_photo(p['code'], p.get('photo'))).resize(height=340).set_position((80, y + 85)).set_start(start_t).set_end(video_duration)
        details = TextClip(
            f"{p['name']} ({p['team']})\n"
            f"Total Pts: {p['points']}  |  PPM: {p['ppm']}  |  Form: {p['form']}\n"
            f"NEXT 5 FIXTURES:",
            fontsize=30, color='white', font='Arial-Bold', align='West'
        ).set_position((430, y + 105)).set_start(start_t).set_end(video_duration)
        fdr_clip = ImageClip(fdr_img).set_position((430, y + 255)).set_start(start_t).set_end(video_duration)

        clips.extend([box, badge, photo, details, fdr_clip])

    out_name = f"gameweek_{gw}_budget_enablers.mp4"
    final_video = CompositeVideoClip(clips, size=(1080, 1920)).set_duration(video_duration).set_audio(final_audio)
    final_video.write_videofile(out_name, fps=30, codec="libx264", audio_codec="aac", threads=4, logger=None)

    final_video.close()
    final_audio.close()
    if os.path.exists(audio_path):
        os.remove(audio_path)
    fpl_utils.save_caption(out_name, "budget_enablers", gw,
        [p['name'] for p in enablers],
        [f"{p['pos_name'].title()}: {p['name']} ({p['team']}, £{p['price']}m) - {p['points']} pts, {p['ppm']} pts per £m" for p in enablers])
    print(f"Saved: {out_name}")

if __name__ == "__main__":
    main()