import os
import sys
import time
import shutil
import subprocess
import fpl_utils
import fpl_captions

def get_mp4_snapshots(folder):
    return {
        f: os.path.getmtime(os.path.join(folder, f))
        for f in os.listdir(folder)
        if f.lower().endswith(".mp4") and os.path.isfile(os.path.join(folder, f))
    }

def main():
    work_dir = os.getcwd()
    _, _, _, _, target_gw, _ = fpl_utils.get_bootstrap_data()
    gw_folder_name = f"GW{target_gw}"
    gw_folder_path = os.path.join(work_dir, gw_folder_name)
    os.makedirs(gw_folder_path, exist_ok=True)
    print(f"Output folder ready: {gw_folder_path}")

    excluded = {"fpl_utils.py", "fpl_captions.py", "run_all.py"}
    scripts = sorted([
        f for f in os.listdir(work_dir)
        if f.startswith("fpl_") and f.endswith(".py") and f not in excluded
    ])

    if "fpl_starting11.py" in scripts:
        scripts.remove("fpl_starting11.py")
        scripts.insert(0, "fpl_starting11.py")

    if not scripts:
        print("No fpl_*.py video scripts found in this folder.")
        return

    total = len(scripts)
    print(f"\n=== Starting Batch Render ({total} videos -> {gw_folder_name}/) ===")
    batch_start = time.time()
    succeeded, failed, saved_videos = [], [], []

    for idx, script in enumerate(scripts, start=1):
        print(f"\n[{idx}/{total}] Running {script}...")
        before_mp4s = get_mp4_snapshots(work_dir)
        t0 = time.time()

        result = subprocess.run([sys.executable, script], check=False)
        elapsed = round(time.time() - t0, 1)

        after_mp4s = get_mp4_snapshots(work_dir)
        new_or_updated = [
            f for f, mtime in after_mp4s.items()
            if f not in before_mp4s or mtime > before_mp4s[f]
        ]

        for video_file in new_or_updated:
            src_path = os.path.join(work_dir, video_file)
            dest_path = os.path.join(gw_folder_path, video_file)
            if os.path.exists(dest_path):
                os.remove(dest_path)
            shutil.move(src_path, dest_path)
            saved_videos.append(video_file)
            meta = os.path.splitext(video_file)[0] + ".json"
            if os.path.exists(os.path.join(work_dir, meta)):
                shutil.move(os.path.join(work_dir, meta), os.path.join(gw_folder_path, meta))
            print(f"   -> Saved to {gw_folder_name}\\{video_file}")

        if result.returncode == 0:
            print(f"[{idx}/{total}] Finished {script} in {elapsed}s")
            succeeded.append(script)
        else:
            print(f"[{idx}/{total}] FAILED {script} (exit code {result.returncode})")
            failed.append(script)

    total_time = round(time.time() - batch_start, 1)
    print(f"\n=== Batch Complete in {total_time}s ===")
    print(f"Folder: {gw_folder_path}")
    print(f"Videos saved: {len(saved_videos)} | Scripts succeeded: {len(succeeded)}/{total}")
    if saved_videos:
        print("Captions:", fpl_captions.write_gw_summary(gw_folder_path))
    if failed:
        print("Failed scripts:", ", ".join(failed))
    if os.environ.get("GITHUB_OUTPUT"):
        with open(os.environ["GITHUB_OUTPUT"], "a") as fh:
            fh.write(f"gw={target_gw}\nfolder={gw_folder_name}\n")
    if not saved_videos:
        sys.exit(1)

if __name__ == "__main__":
    main()