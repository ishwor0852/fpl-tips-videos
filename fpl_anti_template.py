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

def get_anti_template_squad():
    bootstrap, _, t_short, t_full, target_gw, _ = fpl_utils.get_bootstrap_data()
    next5_map, _ = fpl_utils.get_next_5_fixtures(target_gw, t_short)

    active_players = []
    for p in bootstrap['elements']:
        ownership = float(p.get('selected_by_percent', 0))
        if p['status'] == 'a' and ownership < 10.0:
            price = p['now_cost'] / 10.0
            points = p['total_points']
            form = float(p['form'])
            active_players.append({
                'id': p['id'],
                'code': p['code'],
                'photo': p.get('photo'),
                'name': p['web_name'],
                'team_id': p['team'],
                'team': t_short[p['team']],
                'team_full': t_full[p['team']],
                'price': price,
                'points': points,
                'form': form,
                'ownership': ownership,
                'score': points + (form * 2),
                'pos': p['element_type'],
                'next5_list': next5_map.get(p['team'], [])
            })

    value_sorted = sorted(active_players, key=lambda x: (x['points'] / x['price']) + x['form'], reverse=True)

    squad = []
    cost = 0.0
    pos_counts = {1: 0, 2: 0, 3: 0, 4: 0}
    pos_limits = {1: 2, 2: 5, 3: 5, 4: 3}
    team_counts = {}

    for p in value_sorted:
        if len(squad) == 15:
            break
        if pos_counts[p['pos']] >= pos_limits[p['pos']]:
            continue
        if team_counts.get(p['team_id'], 0) >= 3:
            continue
        if round(cost + p['price'] + ((14 - len(squad)) * 4.0), 1) <= 100.0:
            squad.append(p)
            cost = round(cost + p['price'], 1)
            pos_counts[p['pos']] += 1
            team_counts[p['team_id']] = team_counts.get(p['team_id'], 0) + 1

    while True:
        remaining = round(100.0 - cost, 1)
        if remaining <= 0:
            break
        squad_ids = {p['id'] for p in squad}
        best_swap = None
        best_gain = 0.0

        for idx, current_p in enumerate(squad):
            for cand in active_players:
                if cand['pos'] != current_p['pos'] or cand['id'] in squad_ids:
                    continue
                price_diff = round(cand['price'] - current_p['price'], 1)
                if price_diff < 0 or price_diff > remaining:
                    continue
                if cand['team_id'] != current_p['team_id'] and team_counts.get(cand['team_id'], 0) >= 3:
                    continue
                gain = cand['score'] - current_p['score']
                if gain > best_gain:
                    best_gain = gain
                    best_swap = (idx, cand, price_diff)

        if not best_swap:
            break

        idx, new_p, price_diff = best_swap
        old_p = squad[idx]
        team_counts[old_p['team_id']] -= 1
        team_counts[new_p['team_id']] = team_counts.get(new_p['team_id'], 0) + 1
        squad[idx] = new_p
        cost = round(cost + price_diff, 1)

    squad_by_pos = {1: [], 2: [], 3: [], 4: []}
    for p in squad:
        squad_by_pos[p['pos']].append(p)
    for pos in squad_by_pos:
        squad_by_pos[pos].sort(key=lambda x: x['score'], reverse=True)

    starters, subs = [], []
    starters.append(squad_by_pos[1][0]); subs.append(squad_by_pos[1][1])
    starters.extend(squad_by_pos[2][:4]); subs.extend(squad_by_pos[2][4:])
    starters.extend(squad_by_pos[3][:4]); subs.extend(squad_by_pos[3][4:])
    starters.extend(squad_by_pos[4][:2]); subs.extend(squad_by_pos[4][2:])

    captain = max(starters, key=lambda x: x['score'])
    return target_gw, starters, subs, captain

def main():
    gw, starters, subs, captain = get_anti_template_squad()

    segments = [
        ("intro", f"I forced an AI to build a 100 million pound squad with zero players over 10 percent ownership. Would this team beat yours in Gameweek {gw}?"),
        ("gk", f"In goal, {starters[0]['name']}, owned by {starters[0]['ownership']} percent.")
    ]
    for i in range(1, 5):
        segments.append((f"def_{i}", f"{starters[i]['name']}."))
    for i in range(5, 9):
        segments.append((f"mid_{i}", f"{starters[i]['name']}."))
    for i in range(9, 11):
        segments.append((f"fwd_{i}", f"{starters[i]['name']}."))
    for i in range(4):
        segments.append((f"sub_{i}", f"Bench, {subs[i]['name']}."))
    segments.append(("outro", f"Differential captain is {captain['name']}. Comment your Gameweek {gw} captain and hit subscribe!"))

    temp_files, seg_clips, timings = [], [], {}
    current_t = 0.0
    for idx, (tag, text) in enumerate(segments):
        seg_file = f"temp_anti_{idx}.mp3"
        fpl_utils.generate_voiceover(text, seg_file)
        temp_files.append(seg_file)
        clip = AudioFileClip(seg_file)
        seg_clips.append(clip)
        timings[tag] = current_t
        current_t += clip.duration

    video_duration = current_t + 1.0
    audio_path = "fpl_voice_anti.mp3"
    full_voice = concatenate_audioclips(seg_clips)
    full_voice.write_audiofile(audio_path, fps=44100, logger=None)

    full_voice.close()
    for c in seg_clips:
        c.close()
    for f in temp_files:
        if os.path.exists(f):
            os.remove(f)

    final_audio = fpl_utils.build_audio_track(audio_path, video_duration)
    pitch_bg = fpl_utils.get_pitch_background(video_duration)

    title_clip = TextClip(
        f"GW{gw} • ZERO-TEMPLATE XI (<10% OWNED)",
        fontsize=42, color='#00FF87', font='Arial-Bold', align='center',
        stroke_color='black', stroke_width=2
    ).set_position(('center', 24)).set_duration(video_duration)

    bench_banner = TextClip(
        "DIFFERENTIAL BENCH",
        fontsize=24, color='black', font='Arial-Bold', align='center',
        bg_color='#00FF87'
    ).set_position(('center', 1320)).set_duration(video_duration)

    watermark = TextClip(
        fpl_utils.WATERMARK, fontsize=28, color='white', font='Arial-Bold',
        stroke_color='black', stroke_width=2
    ).set_opacity(0.85).set_position((55, 1775)).set_duration(video_duration)

    progress = (
        ColorClip(size=(1080, 12), color=(0, 255, 135))
        .set_duration(video_duration)
        .resize(lambda t: (max(1, int(1080 * (t / video_duration))), 12))
        .set_position((0, 1908))
    )

    clips = [pitch_bg, title_clip, bench_banner, watermark, progress]

    for idx, p in enumerate(starters):
        cx, y = fpl_utils.PITCH_POSITIONS[idx]
        tag = "gk" if idx == 0 else (f"def_{idx}" if idx <= 4 else (f"mid_{idx}" if idx <= 8 else f"fwd_{idx}"))
        p_start = timings.get(tag, 0.5)

        card_path, card_w, _ = fpl_utils.build_pitch_player_card(
            p,
            tag_prefix=f"anti_{idx}",
            photo_height=155,
            card_width=256,
            is_captain=(p['id'] == captain['id']),
            is_sub=False,
            subtitle_override=f"{p['name']} ({p['ownership']}%)",
        )
        clips.append(
            ImageClip(card_path)
            .set_position((cx - card_w // 2, y))
            .set_start(p_start)
            .set_end(video_duration)
            .crossfadein(0.2)
        )

    for idx, p in enumerate(subs):
        cx = fpl_utils.SUB_X_POSITIONS[idx]
        s_start = timings.get(f"sub_{idx}", 0.5)

        card_path, card_w, _ = fpl_utils.build_pitch_player_card(
            p,
            tag_prefix=f"anti_sub_{idx}",
            photo_height=140,
            card_width=256,
            is_captain=False,
            is_sub=True,
            subtitle_override=f"SUB: {p['name']} ({p['ownership']}%)",
        )
        clips.append(
            ImageClip(card_path)
            .set_position((cx - card_w // 2, fpl_utils.SUB_Y))
            .set_start(s_start)
            .set_end(video_duration)
            .crossfadein(0.2)
        )

    out_name = f"gameweek_{gw}_anti_template.mp4"
    final_video = CompositeVideoClip(clips, size=(1080, 1920)).set_duration(video_duration).set_audio(final_audio)
    final_video.write_videofile(out_name, fps=30, codec="libx264", audio_codec="aac", threads=4, logger=None)

    final_video.close()
    final_audio.close()
    if os.path.exists(audio_path):
        os.remove(audio_path)
    fpl_utils.save_caption(out_name, "anti_template", gw,
        [p['name'] for p in sorted(starters, key=lambda x: -x['price'])],
        [f"Captain: {captain['name']}",
         "XI: " + ", ".join(f"{p['name']} ({p['ownership']}%)" for p in starters),
         "Bench: " + ", ".join(p['name'] for p in subs)])
    print(f"Saved: {out_name}")

if __name__ == "__main__":
    main()