"""Stage 2: cut vertical clips with burned-in captions, hook text and campaign banner.

Reads triggers/render.json:
{"vod_url": "...", "banner": "results/analyze/assets/<file>.png" or null,
 "clips": [{"id": "c1", "start": 1234.0, "end": 1262.0, "hook": "HOOK TEXT"}]}
Writes out/<id>.mp4 and out/<id>.json.
"""
import json
import os
import subprocess

cfg = json.load(open("triggers/render.json"))
OUT = "out"
os.makedirs(OUT, exist_ok=True)
FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"


def run(cmd):
    print("+", " ".join(cmd), flush=True)
    subprocess.run(cmd, check=True)


def ts(t):
    h, r = divmod(t, 3600)
    m, s = divmod(r, 60)
    return f"{int(h)}:{int(m):02d}:{s:05.2f}"


SWEARS = ["fuck", "shit", "bitch", "nigga", "cunt", "dick", "pussy", "hoe"]


def censor(text):
    import re
    for w in SWEARS:
        text = re.sub(w, lambda m: m.group(0)[0] + "*" * (len(m.group(0)) - 1), text, flags=re.I)
    return text


def esc(text):
    return text.replace("\\", "\\\\").replace(":", "\\:").replace("'", "’").replace("%", "\\%")


from faster_whisper import WhisperModel  # noqa: E402

model = WhisperModel("small.en", device="cpu", compute_type="int8")

for c in cfg["clips"]:
    cid, start, end = c["id"], float(c["start"]), float(c["end"])
    src = f"{OUT}/{cid}_src.mp4"
    run(["yt-dlp", "-f", "best[height<=1080]/best", "--download-sections",
         f"*{start}-{end}", "--force-keyframes-at-cuts", "-o", src, cfg["vod_url"]])

    # word-level captions, 2-3 words per line, ASS file
    segs, _ = model.transcribe(src, word_timestamps=True, vad_filter=True)
    words = [w for s in segs for w in (s.words or [])]
    events, chunk = [], []
    for w in words:
        chunk.append(w)
        if len(chunk) == 3 or w.word.strip().endswith((".", "!", "?", ",")):
            events.append((chunk[0].start, chunk[-1].end, " ".join(x.word.strip() for x in chunk)))
            chunk = []
    if chunk:
        events.append((chunk[0].start, chunk[-1].end, " ".join(x.word.strip() for x in chunk)))
    ass = f"{OUT}/{cid}.ass"
    with open(ass, "w") as f:
        f.write("[Script Info]\nScriptType: v4.00+\nPlayResX: 1080\nPlayResY: 1920\n\n"
                "[V4+ Styles]\nFormat: Name, Fontname, Fontsize, PrimaryColour, OutlineColour, BackColour, "
                "Bold, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV\n"
                "Style: Cap,DejaVu Sans,78,&H00FFFFFF,&H00000000,&H64000000,1,1,7,2,2,60,60,960\n\n"
                "[Events]\nFormat: Layer, Start, End, Style, Text\n")
        for s, e, t in events:
            f.write(f"Dialogue: 0,{ts(s)},{ts(e)},Cap,{censor(t).upper()}\n")

    # layout (streamer split): hook on top, facecam crop, gameplay crop, captions on the seam
    lines = [l.strip().upper() for l in c.get("hook", "").split("\n") if l.strip()]
    hook_filters = []
    for i, line in enumerate(lines):
        hf = f"{OUT}/{cid}_hook{i}.txt"
        open(hf, "w").write(line)
        hook_filters.append(
            f"drawtext=fontfile={FONT}:textfile={hf}:fontsize=66:fontcolor=white:borderw=7:"
            f"bordercolor=black:x=(w-text_w)/2:y={70 + i * 86}")
    cam = cfg.get("facecam", {"x": 0.0, "y": 0.0, "w": 0.28, "h": 0.29})
    game = cfg.get("game", {"x": 0.30, "w": 0.60})
    fc = (
        "[0:v]split=3[a][b][g];"
        "[a]scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,boxblur=30:5,eq=brightness=-0.25[bg];"
        f"[b]crop=iw*{cam['w']}:ih*{cam['h']}:iw*{cam['x']}:ih*{cam['y']},scale=1080:-2[cam];"
        f"[g]crop=iw*{game['w']}:ih:iw*{game['x']}:0,scale=1080:-2[gm];"
        "[bg][cam]overlay=0:260[v0];"
        "[v0][gm]overlay=0:H-h[v1];"
        f"[v1]{','.join(hook_filters) or 'null'}[v2];"
        f"[v2]subtitles={ass}[v3]"
    )
    inputs = ["-i", src]
    last = "[v3]"
    if cfg.get("banner"):
        inputs += ["-i", cfg["banner"]]
        fc += ";[1:v]scale=560:-2[bn];[v3][bn]overlay=(W-w)/2:H-h-60[v4]"
        last = "[v4]"
    out = f"{OUT}/{cid}.mp4"
    run(["ffmpeg", "-y", *inputs, "-filter_complex", fc, "-map", last, "-map", "0:a?",
         "-c:v", "libx264", "-preset", "veryfast", "-crf", "21", "-af", "loudnorm=I=-14:TP=-1.5:LRA=11", "-c:a", "aac", "-b:a", "160k",
         "-r", "30", "-movflags", "+faststart", out])
    os.remove(src)
    json.dump({**c, "captions": [e[2] for e in events]}, open(f"{OUT}/{cid}.json", "w"), indent=1)
print("rendered", [c["id"] for c in cfg["clips"]])
