import os
import fpl_utils  # MUST be imported before moviepy
import requests
import concurrent.futures
from collections import Counter
from moviepy.editor import (
    TextClip,
    CompositeVideoClip,
    AudioFileClip,
    ImageClip,
    ColorClip,
    concatenate_audioclips,
)

def main():
    _, players, t_short, t_full, target_gw, data_gw = fpl_utils.get_bootstrap_data()
    next5_map, _ = fpl_utils.get_next_5_fixtures(target_gw, t_short)

    res = fpl_utils.fpl_get("https://fantasy.premierleague.com/api/leagues-classic/314/standings/?page_standings=1").json()
    res2 = fpl_utils.fpl_get("https://fantasy.premierleague.com/api/leagues-classic/314/standings/?page_standings=2").json()
    top_managers = [e['entry'] for e in res['standings']['results']] + [e['entry'] for e in res2['standings']['results']]
    top_managers = top_managers[:100]

    own_counts, cap_counts = Counter(), Counter()

    def fetch(entry_id):
        try:
            return fpl_utils.fpl_get(f"https://fantasy.premierleague.com/api/entry/{entry_id}/event/{data_gw}/picks/").json()['picks']
        except Exception:
            return []

    with concurrent.futures.ThreadPoolExecutor(max_workers=10) as exe:
        for squad in exe.map(fetch, top_managers):
            for pick in squad:
                own_counts[pick['element']] += 1
                if pick['multiplier'] >= 2:
                    cap_counts[pick['element']] += 1

    top_5 = []
    for pid, count in own_counts.most_common(5):
        p = players[pid]
        top_5.append({
            'code': p['code'],
            'photo': p.get('photo'),
            'name': p['web_name'],
            'team_short': t_short[p['team']],
            'team_full': t_full[p['team']],
            'price': p['now_cost'] / 10.0,
            'own': count,
            'caps': cap_counts[pid],
            'next5_list': next5_map.get(p['team'], [])
        })

    # --- Segmented voiceovers for exact visual-to-audio sync ---
    segments = [
        f"Ever wondered who the best FPL managers are picking ahead of Gameweek {target_gw}? Here are the top 5 most owned players by the Top 100 overall managers."
    ]
    for i, p in enumerate(top_5):
        segments.append(
            f"Number {i+1}. {p['name']} from {p['team_full']}. Owned by {p['own']} percent, and captained by {p['caps']} of them."
        )
    segments.append("Hit subscribe to stay ahead of the curve!")

    temp_files = []
    seg_clips = []
    appear_times = []
    current_t = 0.0

    for idx, line in enumerate(segments):
        seg_file = f"temp_picks_seg_{idx}.mp3"
        fpl_utils.generate_voiceover(line, seg_file)
        temp_files.append(seg_file)

        clip = AudioFileClip(seg_file)
        seg_clips.append(clip)

        if 1 <= idx <= len(top_5):
            appear_times.append(current_t)

        current_t += clip.duration

    dur = current_t + 1.0
    audio_path = "fpl_voice_picks.mp3"
    full_voice = concatenate_audioclips(seg_clips)
    full_voice.write_audiofile(audio_path, fps=44100, logger=None)

    full_voice.close()
    for c in seg_clips:
        c.close()
    for f in temp_files:
        if os.path.exists(f):
            os.remove(f)

    bg = fpl_utils.get_bg_clip(dur)
    clips = [
        bg,
        TextClip(
            f"TOP 100 MANAGERS\nGW{target_gw} TEMPLATE PICKS",
            fontsize=64, color='white', font='Arial-Bold', align='center',
            stroke_color='black', stroke_width=2
        ).set_position(('center', 45)).set_duration(dur),
        TextClip(
            "Most owned & captained by the world's best",
            fontsize=32, color='#00FF87', font='Arial-Bold', align='center',
            stroke_color='black', stroke_width=2
        ).set_position(('center', 205)).set_duration(dur),
        TextClip(
            fpl_utils.WATERMARK,
            fontsize=28, color='white', font='Arial-Bold',
            stroke_color='black', stroke_width=2
        ).set_opacity(0.85).set_position((55, 1785)).set_duration(dur),
        ColorClip(size=(1080, 12), color=(0, 255, 135))
        .set_duration(dur)
        .resize(lambda t: (max(1, int(1080 * (t / dur))), 12))
        .set_position((0, 1908))
    ]

    os.makedirs("temp_cards", exist_ok=True)
    start_y = 275
    row_step = 295

    for i, p in enumerate(top_5):
        y = start_y + (i * row_step)
        start_t = appear_times[i]

        card_bg = (
            ColorClip(size=(980, 272), color=(15, 45, 55))
            .set_opacity(0.92)
            .set_position((50, y))
            .set_start(start_t)
            .set_end(dur)
        )
        clips.append(card_bg)

        photo = fpl_utils.download_player_photo(p['code'], p.get('photo'), p['name'])
        if photo:
            clips.append(
                ImageClip(photo)
                .resize(height=240)
                .set_position((75, y + 16))
                .set_start(start_t)
                .set_end(dur)
                .crossfadein(0.35)
            )

        title_txt = f"#{i+1} {p['name']} ({p['team_short']}) • £{p['price']:.1f}m"
        clips.append(
            TextClip(
                title_txt, fontsize=35, color='white', font='Arial-Bold', align='West',
                stroke_color='black', stroke_width=1
            ).set_position((335, y + 20)).set_start(start_t).set_end(dur).crossfadein(0.35)
        )

        stat_txt = f"Owned: {p['own']}%  |  Captained: {p['caps']}%"
        clips.append(
            TextClip(
                stat_txt, fontsize=28, color='#00FF87', font='Arial-Bold', align='West'
            ).set_position((335, y + 74)).set_start(start_t).set_end(dur).crossfadein(0.35)
        )

        clips.append(
            TextClip(
                "NEXT 5 FIXTURES:", fontsize=22, color='#FFD166', font='Arial-Bold', align='West'
            ).set_position((335, y + 128)).set_start(start_t).set_end(dur).crossfadein(0.35)
        )

        fdr_img = fpl_utils.create_fdr_bar_image(
            p['next5_list'], f"temp_cards/t100_picks_fdr_{i}.png", width=630, height=48, font_size=22
        )
        clips.append(
            ImageClip(fdr_img)
            .set_position((335, y + 164))
            .set_start(start_t)
            .set_end(dur)
            .crossfadein(0.35)
        )

    out = f"GameWeek{target_gw}_FPL_Top100Pics.mp4"
    final_audio = fpl_utils.build_audio_track(audio_path, dur)
    final_video = CompositeVideoClip(clips, size=(1080, 1920)).set_duration(dur).set_audio(final_audio)
    final_video.write_videofile(out, fps=30, codec="libx264", audio_codec="aac", threads=4, logger=None)

    final_video.close()
    final_audio.close()
    if os.path.exists(audio_path):
        try:
            os.remove(audio_path)
        except PermissionError:
            pass

    fpl_utils.save_caption(out, "top100_picks", target_gw,
        [p['name'] for p in top_5],
        [f"{p['name']} ({p['team_short']}, £{p['price']}m) - owned by {p['own']} of the Top 100, captained by {p['caps']}" for p in top_5])
    print(f"Saved: {out}")

if __name__ == "__main__":
    main()