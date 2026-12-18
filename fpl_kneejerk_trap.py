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

def get_trap_vs_smart_pick():
    bootstrap, _, t_short, t_full, target_gw, _ = fpl_utils.get_bootstrap_data()
    next5_map, _ = fpl_utils.get_next_5_fixtures(target_gw, t_short)

    players = []
    for p in bootstrap['elements']:
        if p['status'] == 'a':
            players.append({
                'id': p['id'],
                'code': p['code'],
                'photo': p.get('photo'),
                'name': p['web_name'],
                'team_id': p['team'],
                'team': t_short[p['team']],
                'team_full': t_full[p['team']],
                'price': p['now_cost'] / 10.0,
                'points': p['total_points'],
                'form': float(p['form']),
                'ownership': float(p['selected_by_percent']),
                'transfers_in': p['transfers_in_event'],
                'pos': p['element_type'],
                'next5_list': next5_map.get(p['team'], [])
            })

    trap = max(players, key=lambda x: x['transfers_in'])
    candidates = [
        p for p in players
        if p['pos'] == trap['pos'] and p['id'] != trap['id'] and p['price'] <= trap['price'] + 0.5
    ]
    smart = max(candidates, key=lambda x: (x['form'] * 3) + (x['points'] / x['price']))
    return target_gw, trap, smart

def main():
    gw, trap, smart = get_trap_vs_smart_pick()

    segments = [
        ("intro", f"Stop rushing to buy {trap['name']} before the Gameweek {gw} deadline. Here is what the data actually says."),
        ("trap", f"{trap['name']} is the number one most transferred in player this week with over {trap['transfers_in']:,} new owners, priced at {trap['price']} million pounds."),
        ("smart", f"Instead, look at {smart['name']} from {smart['team_full']} at {smart['price']} million, boasting a {smart['form']} form rating and {smart['points']} total points."),
        ("outro", f"Compare the next five fixtures before locking in your Gameweek {gw} transfer. Hit subscribe for daily FPL alerts!")
    ]

    temp_files, seg_clips, timings = [], [], {}
    current_t = 0.0
    for idx, (tag, text) in enumerate(segments):
        seg_file = f"temp_trap_{idx}.mp3"
        fpl_utils.generate_voiceover(text, seg_file)
        temp_files.append(seg_file)
        clip = AudioFileClip(seg_file)
        seg_clips.append(clip)
        timings[tag] = current_t
        current_t += clip.duration

    video_duration = current_t + 1.0
    audio_path = "fpl_voice_trap.mp3"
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
        f"GW{gw} • KNEE-JERK TRAP ALERT",
        fontsize=50, color='#FF4B4B', font='Arial-Bold', stroke_color='black', stroke_width=2
    ).set_position(('center', 45)).set_duration(video_duration)

    os.makedirs("temp_cards", exist_ok=True)
    trap_fdr_img = fpl_utils.create_fdr_bar_image(trap['next5_list'], "temp_cards/trap_fdr.png", width=520, height=48, font_size=22)
    smart_fdr_img = fpl_utils.create_fdr_bar_image(smart['next5_list'], "temp_cards/smart_fdr.png", width=520, height=48, font_size=22)

    # Top Card: Bandwagon Trap
    t_trap = timings["trap"]
    trap_box = ColorClip(size=(980, 735), color=(90, 15, 25)).set_opacity(0.92).set_position((50, 150)).set_start(t_trap).set_end(video_duration)
    trap_badge = TextClip("THE BANDWAGON TRAP", fontsize=34, color='white', font='Arial-Bold', bg_color='#D90429').set_position((85, 175)).set_start(t_trap).set_end(video_duration)
    trap_photo = ImageClip(fpl_utils.download_player_photo(trap['code'], trap.get('photo'))).resize(height=390).set_position((80, 250)).set_start(t_trap).set_end(video_duration)
    trap_info = TextClip(
        f"{trap['name']} ({trap['team']}) • £{trap['price']}m\n"
        f"Transfers In: +{trap['transfers_in']:,}\n"
        f"Form: {trap['form']}  |  Pts: {trap['points']}\n"
        f"NEXT 5 FIXTURES:",
        fontsize=32, color='white', font='Arial-Bold', align='West'
    ).set_position((455, 270)).set_start(t_trap).set_end(video_duration)
    trap_fdr = ImageClip(trap_fdr_img).set_position((455, 485)).set_start(t_trap).set_end(video_duration)

    # Bottom Card: Smart Alternative
    t_smart = timings["smart"]
    smart_box = ColorClip(size=(980, 735), color=(12, 75, 45)).set_opacity(0.92).set_position((50, 925)).set_start(t_smart).set_end(video_duration)
    smart_badge = TextClip("THE SMARTER ALTERNATIVE", fontsize=34, color='black', font='Arial-Bold', bg_color='#00FF87').set_position((85, 950)).set_start(t_smart).set_end(video_duration)
    smart_photo = ImageClip(fpl_utils.download_player_photo(smart['code'], smart.get('photo'))).resize(height=390).set_position((80, 1025)).set_start(t_smart).set_end(video_duration)
    smart_info = TextClip(
        f"{smart['name']} ({smart['team']}) • £{smart['price']}m\n"
        f"Ownership: {smart['ownership']}%\n"
        f"Form: {smart['form']}  |  Pts: {smart['points']}\n"
        f"NEXT 5 FIXTURES:",
        fontsize=32, color='white', font='Arial-Bold', align='West'
    ).set_position((455, 1045)).set_start(t_smart).set_end(video_duration)
    smart_fdr = ImageClip(smart_fdr_img).set_position((455, 1260)).set_start(t_smart).set_end(video_duration)

    watermark = TextClip(fpl_utils.WATERMARK, fontsize=28, color='white', font='Arial-Bold', stroke_color='black', stroke_width=2).set_opacity(0.85).set_position((55, 1775)).set_duration(video_duration)
    progress = ColorClip(size=(1080, 12), color=(0, 255, 135)).set_duration(video_duration).resize(lambda t: (max(1, int(1080 * (t / video_duration))), 12)).set_position((0, 1908))

    clips = [bg, header, trap_box, trap_badge, trap_photo, trap_info, trap_fdr, smart_box, smart_badge, smart_photo, smart_info, smart_fdr, watermark, progress]
    out_name = f"gameweek_{gw}_kneejerk_trap.mp4"
    final_video = CompositeVideoClip(clips, size=(1080, 1920)).set_duration(video_duration).set_audio(final_audio)
    final_video.write_videofile(out_name, fps=30, codec="libx264", audio_codec="aac", threads=4, logger=None)

    final_video.close()
    final_audio.close()
    if os.path.exists(audio_path):
        os.remove(audio_path)
    fpl_utils.save_caption(out_name, "kneejerk_trap", gw,
        [trap['name'], smart['name']],
        [f"Bandwagon: {trap['name']} ({trap['team']}, £{trap['price']}m) - {trap['transfers_in']:,} transfers in this week",
         f"Smarter pick: {smart['name']} ({smart['team']}, £{smart['price']}m) - form {smart['form']}, {smart['points']} pts"])
    print(f"Saved: {out_name}")

if __name__ == "__main__":
    main()