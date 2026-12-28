"""Contact sheets for footage a campaign supplies on Google Drive.

Reads triggers/footage.json: {"name": "bullseye", "files": {"<drive file id or https url>": "<file name>", ...}}
Google refuses anonymous Drive downloads from GitHub's servers (tested 2026-12-26 and 2026-12-28), so Drive ids usually fail here.
Writes out_footage/<n>_<name>.jpg (12 frames with timestamps), images as they are, and index.json (id, name, seconds, size).
"""
import json
import os
import re
import subprocess

import gdown

cfg = json.load(open("triggers/footage.json"))
OUT = "out_footage"
os.makedirs(OUT, exist_ok=True)
index = []
model = None
if cfg.get("speech"):  # write down what is said in the footage, to catch slurs or banned words before posting
    from faster_whisper import WhisperModel
    model = WhisperModel("small.en", device="cpu", compute_type="int8")
for n, (fid, name) in enumerate(cfg["files"].items()):
    item = {"n": n, "drive_id": fid, "name": name}
    index.append(item)
    slug = f"{n:02d}_" + re.sub(r"[^a-z0-9]+", "_", name.rsplit(".", 1)[0].lower())
    try:
        if name.lower().endswith((".png", ".jpg", ".jpeg", ".webp")):
            gdown.download(id=fid, output=f"{OUT}/{slug}.{name.rsplit('.', 1)[1].lower()}", quiet=True)
            continue
        tmp = "footage_tmp.mp4"
        if fid.startswith("https://"):
            subprocess.run(["curl", "-fsSL", "-o", tmp, fid], check=True)
        elif not gdown.download(id=fid, output=tmp, quiet=True):
            raise RuntimeError("download refused")
        info = json.loads(subprocess.run(
            ["ffprobe", "-v", "error", "-show_entries", "format=duration,size:stream=codec_type,width,height,r_frame_rate",
             "-of", "json", tmp], capture_output=True, text=True, check=True).stdout)
        dur = float(info["format"]["duration"])
        v = next(s for s in info["streams"] if s["codec_type"] == "video")
        item.update(seconds=round(dur, 1), size=f"{v['width']}x{v['height']}", fps=v["r_frame_rate"],
                    audio=any(s["codec_type"] == "audio" for s in info["streams"]), mb=int(info["format"]["size"]) // 1048576)
        if model:
            item["speech"] = [[round(x.start, 1), round(x.end, 1), x.text.strip(), round(x.no_speech_prob, 2)]
                              for x in model.transcribe(tmp, vad_filter=True)[0]]
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", tmp, "-vf",
                        f"fps=12/{dur},scale=480:-2,drawtext=fontfile=/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf:"
                        "text='%{pts\\:flt}':fontsize=26:fontcolor=yellow:borderw=3:x=8:y=8,tile=4x3",
                        "-frames:v", "1", "-q:v", "4", f"{OUT}/{slug}.jpg"], check=True)
    except Exception as exc:
        item["error"] = " ".join(str(exc).split())[:120]
        print("FAILED", name, item["error"], flush=True)
    finally:
        if os.path.exists("footage_tmp.mp4"):
            os.remove("footage_tmp.mp4")
json.dump(index, open(f"{OUT}/index.json", "w"), indent=1)
print(json.dumps(index, indent=1))
