"""Stage 2: cut vertical clips with burned-in captions, hook text and campaign banner.

Reads triggers/render.json:
{"clips": [{
   "id": "c1", "vod_url": "...",                       # Twitch VOD, or "drive_id": "<Google Drive file id>"
   "segments": [[1234.0, 1236.0], [1210.0, 1240.0]],   # cut list in VOD seconds, played in order
                                                       # (first one can be a 1-2 s cold open of the payoff)
   "hook": "LINE ONE\\nLINE TWO",
   "layout": "split" | "full",                         # split = facecam top + gameplay bottom
   "facecam": {"x":0,"y":0,"w":0.28,"h":0.29},          # optional, fractions of the source frame
   "game": {"x":0.30,"w":0.60},                         # optional
   "banner": "path/to/banner.png" | null}]}
Writes out/<id>.mp4 and out/<id>.json.
"""
import json
import os
import re
import subprocess

cfg = json.load(open("triggers/render.json"))
CAMPAIGNS = json.load(open("campaigns.json"))["campaigns"]


def campaign_banner(c):
    """Banner comes only from campaigns.json (never trust the clip spec): a wrong creator's banner gets clips rejected."""
    for camp in CAMPAIGNS:
        if c.get("cr_id") == camp["cr_id"] or c.get("campaign") == camp["name"]:
            b = camp.get("banner")
            return f"assets/{b}" if b else None
    return None
OUT = "out"
os.makedirs(OUT, exist_ok=True)
FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
SWEARS = ["fuck", "shit", "bitch", "nigga", "nigger", "cunt", "dick", "pussy", "hoe", "whore", "slut"]


def run(cmd):
    print("+", " ".join(cmd), flush=True)
    subprocess.run(cmd, check=True)


def ts(t):
    t = max(t, 0)
    h, r = divmod(t, 3600)
    m, s = divmod(r, 60)
    return f"{int(h)}:{int(m):02d}:{s:05.2f}"


def censor(text):
    for w in SWEARS:
        text = re.sub(w, lambda m: m.group(0)[0] + "*" * (len(m.group(0)) - 1), text, flags=re.I)
    return text


from faster_whisper import WhisperModel  # noqa: E402

model = WhisperModel("medium.en", device="cpu", compute_type="int8")

for c in cfg["clips"]:
    cid = c["id"]
    try:
        segs_in = c.get("segments") or [[c["start"], c["end"]]]
        lo = max(min(s for s, _ in segs_in) - 1, 0)
        hi = max(e for _, e in segs_in) + 1
        raw = f"{OUT}/{cid}_raw.mp4"
        if c.get("drive_id"):  # campaign footage from a public Google Drive file (segments = seconds in that file)
            import gdown
            full = f"/tmp/{cid}_full.mp4"
            gdown.download(id=c["drive_id"], output=full, quiet=True)
            run(["ffmpeg", "-y", "-loglevel", "error", "-ss", str(lo), "-i", full, "-t", str(hi - lo),
                 "-c:v", "libx264", "-preset", "veryfast", "-crf", "17", "-c:a", "aac", "-b:a", "192k", raw])
            os.remove(full)
        else:
            run(["yt-dlp", "-f", "best[height<=1080]/best", "--download-sections", f"*{lo}-{hi}",
                 "--force-keyframes-at-cuts", "-o", raw, c["vod_url"]])

        # 1. cut list -> one continuous source
        parts = []
        for i, (s, e) in enumerate(segs_in):
            parts.append(f"[0:v]trim=start={s - lo}:end={e - lo},setpts=PTS-STARTPTS[v{i}];"
                         f"[0:a]atrim=start={s - lo}:end={e - lo},asetpts=PTS-STARTPTS[a{i}];")
        concat = "".join(f"[v{i}][a{i}]" for i in range(len(segs_in))) + \
            f"concat=n={len(segs_in)}:v=1:a=1[v][a]"
        src = f"{OUT}/{cid}_src.mp4"
        run(["ffmpeg", "-y", "-i", raw, "-filter_complex", "".join(parts) + concat, "-map", "[v]", "-map", "[a]",
             "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", "-c:a", "aac", "-b:a", "192k", src])
        os.remove(raw)

        # 2. word-by-word captions: 3-word chunks, the spoken word highlighted yellow
        segs, _ = model.transcribe(src, word_timestamps=True, vad_filter=True)
        words = [w for s in segs for w in (s.words or [])
                 if (w.probability or 0) >= 0.55 and w.word.strip()]  # unsure words (game noise) are not shown
        chunks, cur = [], []
        for w in words:
            cur.append(w)
            if len(cur) == 3 or w.word.strip().endswith((".", "!", "?", ",")):
                chunks.append(cur)
                cur = []
        if cur:
            chunks.append(cur)
        chunks = [ch for ch in chunks if sum(w.probability for w in ch) / len(ch) >= 0.65]
        layout = c.get("layout", "split")
        caption_y = 960 if layout == "split" else 700
        ass = f"{OUT}/{cid}.ass"
        with open(ass, "w") as f:
            f.write("[Script Info]\nScriptType: v4.00+\nPlayResX: 1080\nPlayResY: 1920\n\n"
                    "[V4+ Styles]\nFormat: Name, Fontname, Fontsize, PrimaryColour, OutlineColour, BackColour, "
                    "Bold, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV\n"
                    f"Style: Cap,DejaVu Sans,84,&H00FFFFFF,&H00000000,&H64000000,1,1,7,2,2,60,60,{caption_y}\n\n"
                    "[Events]\nFormat: Layer, Start, End, Style, Text\n")
            for ch in chunks:
                for j, w in enumerate(ch):
                    end = ch[j + 1].start if j + 1 < len(ch) else w.end
                    txt = " ".join(("{\\c&H00E5FF&}" + censor(x.word.strip()).upper() + "{\\c&HFFFFFF&}")
                                   if k == j else censor(x.word.strip()).upper() for k, x in enumerate(ch))
                    f.write(f"Dialogue: 0,{ts(w.start)},{ts(end)},Cap,{txt}\n")

        # 3. layout
        lines = [l.strip().upper() for l in c.get("hook", "").split("\n") if l.strip()]
        hook_filters = []
        for i, line in enumerate(lines):
            hf = f"{OUT}/{cid}_hook{i}.txt"
            open(hf, "w").write(line)
            hook_filters.append(
                f"drawtext=fontfile={FONT}:textfile={hf}:fontsize=66:fontcolor=white:borderw=7:"
                f"bordercolor=black:x=(w-text_w)/2:y={70 + i * 86}")
        hooks = ",".join(hook_filters) or "null"
        if layout == "split":
            cam = c.get("facecam", {"x": 0.0, "y": 0.0, "w": 0.28, "h": 0.29})
            game = c.get("game", {"x": 0.30, "w": 0.60})
            fc = (
                "[0:v]split=3[a][b][g];"
                "[a]scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,"
                "boxblur=30:5,eq=brightness=-0.25[bg];"
                f"[b]crop=iw*{cam['w']}:ih*{cam['h']}:iw*{cam['x']}:ih*{cam['y']},scale=1080:-2[cam];"
                f"[g]crop=iw*{game['w']}:ih:iw*{game['x']}:0,scale=1080:-2[gm];"
                "[bg][cam]overlay=0:260[v0];[v0][gm]overlay=0:H-h[v1];"
            )
        else:
            fc = ("[0:v]scale=-2:1920,crop=1080:1920[v0];"
                  "[v0]drawbox=x=0:y=0:w=iw:h=260:color=black@0.55:t=fill[v1];")
        fc += f"[v1]{hooks}[v2];[v2]subtitles={ass}[v3]"
        inputs = ["-i", src]
        last = "[v3]"
        banner = campaign_banner(c)
        if banner and os.path.exists(banner):
            inputs += ["-i", banner]
            fc += ";[1:v]scale=560:-2[bn];[v3][bn]overlay=(W-w)/2:H-h-60[v4]"
            last = "[v4]"
        out = f"{OUT}/{cid}.mp4"
        run(["ffmpeg", "-y", *inputs, "-filter_complex", fc, "-map", last, "-map", "0:a?",
             "-af", "loudnorm=I=-14:TP=-1.5:LRA=11",
             "-c:v", "libx264", "-preset", "veryfast", "-crf", "21", "-c:a", "aac", "-b:a", "160k",
             "-r", "30", "-movflags", "+faststart", out])
        os.remove(src)
        # small copy for TikTok web upload through Claude in Chrome (limit 3.8 MB per upload)
        dur = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", out],
                                   capture_output=True, text=True).stdout.strip() or 30)
        vbr = max(int((3.4 * 8 * 1024 * 1024 / dur - 96000) / 1000), 300)
        run(["ffmpeg", "-y", "-i", out, "-vf", "scale=720:1280", "-c:v", "libx264", "-preset", "slow",
             "-b:v", f"{vbr}k", "-maxrate", f"{vbr}k", "-bufsize", f"{vbr * 2}k", "-c:a", "aac", "-b:a", "96k",
             "-movflags", "+faststart", f"{OUT}/{cid}_tt.mp4"])
        json.dump({**c, "captions": [" ".join(w.word.strip() for w in ch) for ch in chunks]},
                  open(f"{OUT}/{cid}.json", "w"), indent=1)
    except Exception as exc:  # keep going with the other clips
        print("FAILED", cid, exc, flush=True)
        json.dump({**c, "error": str(exc)}, open(f"{OUT}/{cid}.json", "w"), indent=1)
print("done", [c["id"] for c in cfg["clips"]])
