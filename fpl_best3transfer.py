import os
import fpl_utils  # MUST be imported before moviepy
from moviepy.editor import (
    TextClip,
    CompositeVideoClip,
    AudioFileClip,
    ImageClip,
    ColorClip,
    concatenate_audioclips,
)

def main():
    bootstrap, players, t_short, t_full, gw, _ = fpl_utils.get_bootstrap_data()
    next5_map, _ = fpl_utils.get_next_5_fixtures(gw, t_short)

    diffs = []
    for p in bootstrap['elements']:
        own, form, stat = float(p['selected_by_percent']), float(p['form']), p['status']
        if own < 10.0 and form > 4.0 and stat == 'a':
            diffs.append({
                'code': p['code'],
                'photo': p.get('photo'),
                'name': p['web_name'],
                'team_short': t_short[p['team']],
                'team_full': t_full[p['team']],
                'price': p['now_cost'] / 10.0,
                'form': form,
                'own': own,
                'next5_list': next5_map.get(p['team'], [])
            })
    diffs.sort(key=lambda x: x['form'], reverse=True)
    top_3 = diffs[:3]

    # --- Segmented voiceovers for exact visual-to-audio sync ---
    segments = [
        f"Based on live weekly player stats, points, and price changes, here are the top 3 FPL differential picks for Gameweek {gw}."
    ]
    for i, p in enumerate(top_3):
        segments.append(
            f"Number {i+1}. {p['name']} from {p['team_full']}. Priced at {p['price']} million, he has a form rating of {p['form']} and is only owned by {p['own']} percent of managers."
        )
    segments.append("Hit subscribe for more weekly FPL tips!")

    temp_files = []
    seg_clips = []
    appear_times = []
    current_t = 0.0

    for idx, line in enumerate(segments):
        seg_file = f"temp_diffs_seg_{idx}.mp3"
        fpl_utils.generate_voiceover(line, seg_file)
        temp_files.append(seg_file)

        clip = AudioFileClip(seg_file)
        seg_clips.append(clip)

        if 1 <= idx <= len(top_3):
            appear_times.append(current_t)

        current_t += clip.duration

    dur = current_t + 1.0
    audio_path = "fpl_voice_diffs.mp3"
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
            f"TOP 3 FPL • GW{gw} DIFFERENTIALS",
            fontsize=52, color='white', font='Arial-Bold', align='center',
            stroke_color='black', stroke_width=2
        ).set_position(('center', 45)).set_duration(dur),
        TextClip(
            "Under 10% owned • High form & upcoming fixtures",
            fontsize=30, color='#00FF87', font='Arial-Bold', align='center',
            stroke_color='black', stroke_width=2
        ).set_position(('center', 120)).set_duration(dur),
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
    y_positions = [190, 715, 1240]

    for i, p in enumerate(top_3):
        y = y_positions[i]
        start_t = appear_times[i]

        card_bg = (
            ColorClip(size=(980, 490), color=(20, 40, 65))
            .set_opacity(0.92)
            .set_position((50, y))
            .set_start(start_t)
            .set_end(dur)
        )
        badge = (
            TextClip(
                f"#{i+1} DIFFERENTIAL • {p['own']}% OWNED • FORM {p['form']}",
                fontsize=28, color='black', font='Arial-Bold', bg_color='#00FF87'
            )
            .set_position((85, y + 20))
            .set_start(start_t)
            .set_end(dur)
        )
        clips.extend([card_bg, badge])

        photo = fpl_utils.download_player_photo(p['code'], p.get('photo'), p['name'])
        if photo:
            clips.append(
                ImageClip(photo)
                .resize(height=330)
                .set_position((80, y + 85))
                .set_start(start_t)
                .set_end(dur)
                .crossfadein(0.35)
            )

        details = TextClip(
            f"{p['name']} ({p['team_short']}) • £{p['price']:.1f}m\n"
            f"Ownership: {p['own']}%  |  Form: {p['form']}\n"
            f"NEXT 5 FIXTURES:",
            fontsize=32, color='white', font='Arial-Bold', align='West'
        ).set_position((425, y + 105)).set_start(start_t).set_end(dur).crossfadein(0.35)

        fdr_img = fpl_utils.create_fdr_bar_image(
            p['next5_list'], f"temp_cards/best3_fdr_{i}.png", width=550, height=50, font_size=23
        )
        fdr_clip = (
            ImageClip(fdr_img)
            .set_position((425, y + 255))
            .set_start(start_t)
            .set_end(dur)
            .crossfadein(0.35)
        )
        clips.extend([details, fdr_clip])

    out = f"GameWeek{gw}_FPLBest3Transfer.mp4"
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

    fpl_utils.save_caption(out, "best3transfer", gw,
        [p['name'] for p in top_3],
        [f"{p['name']} ({p['team_short']}, £{p['price']}m) - form {p['form']}, only {p['own']}% owned" for p in top_3])
    print(f"Saved: {out}")

if __name__ == "__main__":
    main()