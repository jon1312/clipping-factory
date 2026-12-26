"""List a public Google Drive folder and make a contact sheet + transcript of every raw clip.

Reads triggers/drive.json: {"batch": "...", "source": "prospering", "folder": "<drive folder id>",
                            "skip_name": "edited", "skip_ids": [...], "max_files": 40}
Writes out/index.json (id, name, duration, size, transcript, loudness peak) and out/<id>.jpg (8 frames).
Nothing is posted; the source files themselves are not committed.
"""
import json
import os
import re
import subprocess

import gdown

cfg = json.load(open("triggers/drive.json"))
os.makedirs("out", exist_ok=True)
files = gdown.download_folder(id=cfg["folder"], skip_download=True, quiet=True) or []
print("files in folder:", len(files), flush=True)
skip = set(cfg.get("skip_ids", []))
todo = [f for f in files if f.id not in skip and cfg.get("skip_name", "\0").lower() not in os.path.basename(f.path).lower()]

from faster_whisper import WhisperModel  # noqa: E402
model = WhisperModel("base.en", device="cpu", compute_type="int8")
index = []
for f in todo[: cfg.get("max_files", 40)]:
    item = {"id": f.id, "name": os.path.basename(f.path)}
    p = f"/tmp/{f.id}.mp4"
    try:
        gdown.download(id=f.id, output=p, quiet=True)
        meta = json.loads(subprocess.run(["ffprobe", "-v", "error", "-show_entries",
                          "format=duration:stream=codec_type,width,height", "-of", "json", p],
                          check=True, capture_output=True, text=True).stdout)
        v = next(s for s in meta["streams"] if s["codec_type"] == "video")
        dur = float(meta["format"]["duration"])
        item.update(duration=round(dur, 1), width=v["width"], height=v["height"])
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", p, "-vf",
                        f"fps=8/{dur},scale=480:-2,tile=4x2", "-frames:v", "1", "-q:v", "5", f"out/{f.id}.jpg"], check=True)
        vol = subprocess.run(["ffmpeg", "-i", p, "-af", "volumedetect", "-vn", "-f", "null", "-"],
                             capture_output=True, text=True).stderr
        m = re.search(r"mean_volume: (\S+)", vol)
        item["mean_db"] = float(m.group(1)) if m else None
        segs, _ = model.transcribe(p, vad_filter=True)
        item["transcript"] = [[round(s.start, 1), round(s.end, 1), s.text.strip()] for s in segs]
    except Exception as exc:
        item["error"] = str(exc)[:300]
    finally:
        if os.path.exists(p):
            os.remove(p)
    print(json.dumps(item)[:200], flush=True)
    index.append(item)
json.dump({"folder": cfg["folder"], "total": len(files), "files": index}, open("out/index.json", "w"), indent=1)
