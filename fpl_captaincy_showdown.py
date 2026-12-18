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

def get_captain_trio():
    bootstrap, _, t_short, t_full, target_gw, _ = fpl_utils.get_bootstrap_data()
    fixtures = fpl_utils.get_fixtures(target_gw, t_short)
    next5_map, _ = fpl_utils.get_next_5_fixtures(target_gw, t_short)

    players = []
    for p in bootstrap['elements']:
        if p['status'] == 'a' and p['minutes'] > 90:
            players.append({
                'id': p['id'],
                'code': p['code'],
                'photo': p.get('photo'),
                'name': p['web_name'],
                'team_full': t_full[p['team']],
                'team': t_short[p['team']],
                'price': p['now_cost'] / 10.0,
                'points': p['total_points'],
                'form': float(p['form']),
                'ep_next': float(p.get('ep_next') or 0.0),
                'ownership': float(p['selected_by_percent']),
                'next_fix': fixtures.get(p['team'], "Blank"),
                'next5_list': next5_map.get(p['team'], [])
            })

    safe = max(players, key=lambda x: (x['ownership'] * 0.5) + (x['ep_next'] * 4))
    form_pool = [p for p in players if p['id'] != safe['id']]
    form_pick = max(form_pool, key=lambda x: (x['form'] * 3) + x['ep_next'])
    diff_pool = [p for p in players if p['ownership'] < 10.0 and p['id'] not in {safe['id'], form_pick['id']}]
    diff_pick = max(diff_pool, key=lambda x: (x['form'] * 2) + x['ep_next'])

    return target_gw, [
        ("1. THE SAFE SHIELD", (25, 55, 110), safe),
        ("2. THE FORM PICK", (110, 75, 15), form_pick),
        ("3. THE RANK CLIMBER (<10%)", (15, 95, 55), diff_pick),
    ]

def main():
    gw, trio = get_captain_trio()

    segments = [
        ("intro", f"Don't blindly hand the armband to {trio[0][2]['name']} this week. Compare the numbers on these three Gameweek {gw} captains."),
        ("cap_0", f"First, the safe shield: {trio[0][2]['name']}, owned by {trio[0][2]['ownership']} percent, facing {trio[0][2]['next_fix']}."),
        ("cap_1", f"Second, the form pick: {trio[1][2]['name']}, averaging {trio[1][2]['form']} form ahead of {trio[1][2]['next_fix']}."),
        ("cap_2", f"Third, the rank climber: {trio[2][2]['name']} at just {trio[2][2]['ownership']} percent ownership against {trio[2][2]['next_fix']}."),
        ("outro", f"Who gets your Gameweek {gw} armband? Drop your pick in the comments and subscribe!")
    ]

    temp_files, seg_clips, timings = [], [], {}
    current_t = 0.0
    for idx, (tag, text) in enumerate(segments):
        seg_file = f"temp_cap_{idx}.mp3"
        fpl_utils.generate_voiceover(text, seg_file)
        temp_files.append(seg_file)
        clip = AudioFileClip(seg_file)
        seg_clips.append(clip)
        timings[tag] = current_t
        current_t += clip.duration

    video_duration = current_t + 1.0
    audio_path = "fpl_voice_cap.mp3"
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
        f"GW{gw} • CAPTAINCY SHOWDOWN",
        fontsize=50, color='white', font='Arial-Bold', stroke_color='black', stroke_width=2
    ).set_position(('center', 45)).set_duration(video_duration)

    watermark = TextClip(fpl_utils.WATERMARK, fontsize=28, color='white', font='Arial-Bold', stroke_color='black', stroke_width=2).set_opacity(0.85).set_position((55, 1775)).set_duration(video_duration)
    progress = ColorClip(size=(1080, 12), color=(0, 255, 135)).set_duration(video_duration).resize(lambda t: (max(1, int(1080 * (t / video_duration))), 12)).set_position((0, 1908))

    clips = [bg, header, watermark, progress]
    os.makedirs("temp_cards", exist_ok=True)

    y_positions = [145, 675, 1205]
    for idx, (label, box_color, p) in enumerate(trio):
        y = y_positions[idx]
        start_t = timings[f"cap_{idx}"]

        fdr_img = fpl_utils.create_fdr_bar_image(p['next5_list'], f"temp_cards/cap_fdr_{idx}.png", width=540, height=46, font_size=22)

        box = ColorClip(size=(980, 500), color=box_color).set_opacity(0.92).set_position((50, y)).set_start(start_t).set_end(video_duration)
        badge = TextClip(label, fontsize=30, color='black', font='Arial-Bold', bg_color='#00FF87').set_position((85, y + 20)).set_start(start_t).set_end(video_duration)
        photo = ImageClip(fpl_utils.download_player_photo(p['code'], p.get('photo'))).resize(height=340).set_position((80, y + 85)).set_start(start_t).set_end(video_duration)
        details = TextClip(
            f"{p['name']} ({p['team']}) • £{p['price']}m\n"
            f"Form: {p['form']}  |  xPts: {p['ep_next']}  |  {p['ownership']}%\n"
            f"NEXT 5 FIXTURES:",
            fontsize=30, color='white', font='Arial-Bold', align='West'
        ).set_position((430, y + 105)).set_start(start_t).set_end(video_duration)
        fdr_clip = ImageClip(fdr_img).set_position((430, y + 255)).set_start(start_t).set_end(video_duration)

        clips.extend([box, badge, photo, details, fdr_clip])

    out_name = f"gameweek_{gw}_captaincy_showdown.mp4"
    final_video = CompositeVideoClip(clips, size=(1080, 1920)).set_duration(video_duration).set_audio(final_audio)
    final_video.write_videofile(out_name, fps=30, codec="libx264", audio_codec="aac", threads=4, logger=None)

    final_video.close()
    final_audio.close()
    if os.path.exists(audio_path):
        os.remove(audio_path)
    fpl_utils.save_caption(out_name, "captaincy_showdown", gw,
        [t[2]['name'] for t in trio],
        [f"{t[0].split('. ', 1)[-1].title()}: {t[2]['name']} ({t[2]['team']}, £{t[2]['price']}m) - "
         f"{t[2]['ownership']}% owned, form {t[2]['form']}, xPts {t[2]['ep_next']}, vs {t[2]['next_fix']}" for t in trio])
    print(f"Saved: {out_name}")

if __name__ == "__main__":
    main()