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

def get_flagged_and_replacements():
    bootstrap, _, t_short, _, target_gw, _ = fpl_utils.get_bootstrap_data()
    next5_map, _ = fpl_utils.get_next_5_fixtures(target_gw, t_short)

    flagged, healthy = [], []
    for p in bootstrap['elements']:
        item = {
            'id': p['id'],
            'code': p['code'],
            'photo': p.get('photo'),
            'name': p['web_name'],
            'team': t_short[p['team']],
            'price': p['now_cost'] / 10.0,
            'points': p['total_points'],
            'form': float(p['form']),
            'ownership': float(p['selected_by_percent']),
            'pos': p['element_type'],
            'status': p['status'],
            'chance': p.get('chance_of_playing_next_round'),
            'next5_list': next5_map.get(p['team'], [])
        }
        if p['status'] != 'a' or (item['chance'] is not None and item['chance'] < 100):
            flagged.append(item)
        else:
            healthy.append(item)

    flagged.sort(key=lambda x: x['ownership'], reverse=True)
    top_flagged = flagged[:3]

    pairs = []
    used_ids = set()
    for f_player in top_flagged:
        cands = [
            h for h in healthy
            if h['pos'] == f_player['pos']
            and h['price'] <= f_player['price'] + 0.5
            and h['id'] not in used_ids
        ]
        if not cands:
            cands = [h for h in healthy if h['pos'] == f_player['pos'] and h['id'] not in used_ids]
        best_rep = max(cands, key=lambda x: x['points'] + (x['form'] * 3))
        used_ids.add(best_rep['id'])
        pairs.append((f_player, best_rep))

    return target_gw, pairs

def main():
    gw, pairs = get_flagged_and_replacements()

    segments = [
        ("intro", f"Three heavily owned FPL players are flagged ahead of the Gameweek {gw} deadline. Here is who you should replace them with.")
    ]
    for idx, (flg, rep) in enumerate(pairs):
        chance_txt = f"{flg['chance']} percent chance" if flg['chance'] is not None else "flagged unavailable"
        segments.append((
            f"pair_{idx}",
            f"{flg['name']}, owned by {flg['ownership']} percent, is {chance_txt}. Replace with {rep['name']} at {rep['price']} million."
        ))
    segments.append(("outro", f"Check your team before the Gameweek {gw} lock-in and subscribe for deadline updates!"))

    temp_files, seg_clips, timings = [], [], {}
    current_t = 0.0
    for idx, (tag, text) in enumerate(segments):
        seg_file = f"temp_inj_{idx}.mp3"
        fpl_utils.generate_voiceover(text, seg_file)
        temp_files.append(seg_file)
        clip = AudioFileClip(seg_file)
        seg_clips.append(clip)
        timings[tag] = current_t
        current_t += clip.duration

    video_duration = current_t + 1.0
    audio_path = "fpl_voice_inj.mp3"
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
        f"GW{gw} • INJURY & FLAG REPLACEMENTS",
        fontsize=46, color='#FFD166', font='Arial-Bold', stroke_color='black', stroke_width=2
    ).set_position(('center', 45)).set_duration(video_duration)

    watermark = TextClip(fpl_utils.WATERMARK, fontsize=28, color='white', font='Arial-Bold', stroke_color='black', stroke_width=2).set_opacity(0.85).set_position((55, 1775)).set_duration(video_duration)
    progress = ColorClip(size=(1080, 12), color=(0, 255, 135)).set_duration(video_duration).resize(lambda t: (max(1, int(1080 * (t / video_duration))), 12)).set_position((0, 1908))

    clips = [bg, header, watermark, progress]

    y_rows = [145, 675, 1205]
    left_cx, right_cx = 265, 815

    for idx, (flg, rep) in enumerate(pairs):
        y = y_rows[idx]
        start_t = timings[f"pair_{idx}"]

        row_bg = ColorClip(size=(980, 500), color=(35, 15, 45)).set_opacity(0.92).set_position((50, y)).set_start(start_t).set_end(video_duration)

        chance_str = f"SELL: {flg['chance']}% CHANCE" if flg['chance'] is not None else "SELL: UNAVAILABLE"
        flg_tag = TextClip(chance_str, fontsize=22, color='white', font='Arial-Bold', bg_color='#D90429').set_position((left_cx - 125, y + 18)).set_start(start_t).set_end(video_duration)
        flg_card, flg_w, _ = fpl_utils.build_pitch_player_card(
            flg,
            tag_prefix=f"inj_sell_{idx}",
            photo_height=265,
            card_width=360,
            subtitle_override=f"{flg['name']} ({flg['team']}) • £{flg['price']}m",
        )
        flg_clip = ImageClip(flg_card).set_position((left_cx - flg_w // 2, y + 68)).set_start(start_t).set_end(video_duration)

        arrow = TextClip("->", fontsize=60, color='#00FF87', font='Arial-Bold').set_position((505, y + 205)).set_start(start_t).set_end(video_duration)

        rep_tag = TextClip("BUY REPLACEMENT", fontsize=22, color='black', font='Arial-Bold', bg_color='#00FF87').set_position((right_cx - 115, y + 18)).set_start(start_t).set_end(video_duration)
        rep_card, rep_w, _ = fpl_utils.build_pitch_player_card(
            rep,
            tag_prefix=f"inj_buy_{idx}",
            photo_height=265,
            card_width=360,
            subtitle_override=f"{rep['name']} ({rep['team']}) • £{rep['price']}m",
        )
        rep_clip = ImageClip(rep_card).set_position((right_cx - rep_w // 2, y + 68)).set_start(start_t).set_end(video_duration)

        clips.extend([row_bg, flg_tag, flg_clip, arrow, rep_tag, rep_clip])

    out_name = f"gameweek_{gw}_injured_replacements.mp4"
    final_video = CompositeVideoClip(clips, size=(1080, 1920)).set_duration(video_duration).set_audio(final_audio)
    final_video.write_videofile(out_name, fps=30, codec="libx264", audio_codec="aac", threads=4, logger=None)

    final_video.close()
    final_audio.close()
    if os.path.exists(audio_path):
        os.remove(audio_path)
    fpl_utils.save_caption(out_name, "injured_replacements", gw,
        [flg['name'] for flg, _ in pairs],
        [f"OUT {flg['name']} ({flg['team']}, " + (f"{flg['chance']}% chance" if flg['chance'] is not None else "unavailable")
         + f") -> IN {rep['name']} ({rep['team']}, £{rep['price']}m)" for flg, rep in pairs])
    print(f"Saved: {out_name}")

if __name__ == "__main__":
    main()