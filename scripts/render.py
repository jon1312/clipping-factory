"""Stage 2: cut vertical clips with burned-in captions, hook text and campaign banner.

Reads triggers/render.json:
{"clips": [{
   "id": "c1", "vod_url": "...",
   "segments": [[1234.0, 1236.0], [1210.0, 1240.0]],   # cut list in VOD seconds, played in order
                                                       # (first one can be a 1-2 s cold open of the payoff)
   "hook": "LINE ONE\\nLINE TWO",
   "layout": "split" | "full",                         # split = facecam top + gameplay bottom
   "facecam": {"x":0,"y":0,"w":0.28,"h":0.29},          # optional, fractions of the source frame
   "game": {"x":0.30,"w":0.60},                         # optional
   "banner": "path/to/banner.png" | null}]}
Footage a campaign supplies: use "source_url" (direct video file) or "drive_id" instead of "vod_url"
(segments = seconds in that file). Google refuses most Drive downloads from GitHub's servers.
"layout": "wide" = gameplay crop ("game" box) in the middle on a blurred background, for clips without a facecam.
"caption_fix": {"yards": "ARs"} replaces misheard caption words ("" hides the word).
"caption_words": [[0.4, 0.7, "word"], ...] = own checked captions (seconds in the finished clip) instead of automatic ones.
"captions": false skips the speech captions (footage without talking).
Optional for "split" with a tall (portrait) facecam: "cam_width" (px, default 1080, centred), "game_y" (default 960),
"hook_y" (default 778), "caption_margin" (px from the bottom, default 770).
"notes": [{"start": 2.0, "end": 9.0, "text": "GAME CLOSED", "y": 1500, "size": 60}] = extra on-screen text for part of the clip.
A campaign's "top_graphic" in campaigns.json (e.g. a required map code) is placed below the iPhone camera zone.
Writes out/<id>.mp4 and out/<id>.json.
"""
import json
import os
import re
import subprocess
from types import SimpleNamespace

cfg = json.load(open("triggers/render.json"))
CAMPAIGNS = json.load(open("campaigns.json"))["campaigns"]


def campaign_banner(c):
    """Banner comes only from campaigns.json (never trust the clip spec): a wrong creator's banner gets clips rejected."""
    for camp in CAMPAIGNS:
        if c.get("cr_id") == camp["cr_id"] or c.get("campaign") == camp["name"]:
            b = camp.get("banner")
            return f"assets/{b}" if b else None
    return None


def campaign_top_graphic(c):
    for camp in CAMPAIGNS:
        if (c.get("cr_id") == camp["cr_id"] or c.get("campaign") == camp["name"]) and camp.get("top_graphic"):
            path = f"assets/{camp['top_graphic']}"
            if not os.path.exists(path):  # it is a campaign requirement: a clip without it would be rejected
                raise RuntimeError(f"required graphic missing: {path}")
            return path
    return None


OUT = "out"
os.makedirs(OUT, exist_ok=True)
# iPhone safe zone (1080x1920): the camera cut-out and the app's top tabs cover roughly y < 280, so no text goes there.
CAM_Y, HOOK_Y_SPLIT, GAME_Y, HOOK_Y_FULL = 150, 778, 960, 300
# wide layout: top graphic (y 290-450), hook, then the gameplay crop
TOP_Y, HOOK_Y_WIDE, GAME_Y_WIDE = 290, 480, 680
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
        text = re.sub(r"\bhoe" if w == "hoe" else w, lambda m: m.group(0)[0] + "*" * (len(m.group(0)) - 1), text, flags=re.I)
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
        if c.get("source_url"):  # direct video file from the campaign page
            lo = 0
            run(["curl", "-fsSL", "-o", raw, c["source_url"]])
        elif c.get("drive_id"):
            lo = 0
            run(["gdown", "--quiet", "-O", raw, f"https://drive.google.com/uc?id={c['drive_id']}"])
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
        segs = model.transcribe(src, word_timestamps=True, vad_filter=True)[0] if c.get("captions", True) and not c.get("caption_words") else []
        words = [w for s in segs for w in (s.words or [])
                 if (w.probability or 0) >= 0.55 and w.word.strip()]  # unsure words (game noise) are not shown
        if c.get("caption_words"):  # verified words [[start, end, "word"], ...] in seconds of the finished clip
            words = [SimpleNamespace(start=ws, end=we, word=wt, probability=1.0) for ws, we, wt in c["caption_words"]]
        chunks, cur = [], []
        for w in words:
            if cur and w.start - cur[-1].end > 0.8:  # pause: do not keep an old caption on screen until the next word
                chunks.append(cur)
                cur = []
            cur.append(w)
            if len(cur) == 3 or w.word.strip().endswith((".", "!", "?", ",")):
                chunks.append(cur)
                cur = []
        if cur:
            chunks.append(cur)
        chunks = [ch for ch in chunks if sum(w.probability for w in ch) / len(ch) >= 0.65]
        fixes = {k.lower(): v for k, v in c.get("caption_fix", {}).items()}

        def fix(word):
            word = word.strip()
            return fixes.get(word.strip(".,!?").lower(), word)

        layout = c.get("layout", "split")
        caption_y = c.get("caption_margin", 770 if layout == "split" else 700)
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
                    end = min(end, w.start + 1.5)  # whisper sometimes stretches a word over silence
                    txt = " ".join(("{\\c&H00E5FF&}" + censor(fix(x.word)).upper() + "{\\c&HFFFFFF&}")
                                   if k == j else censor(fix(x.word)).upper() for k, x in enumerate(ch) if fix(x.word))
                    f.write(f"Dialogue: 0,{ts(w.start)},{ts(end)},Cap,{txt}\n")

        # 3. layout
        lines = [l.strip().upper() for l in c.get("hook", "").split("\n") if l.strip()]
        hook_filters = []
        HOOK_Y = {"split": HOOK_Y_SPLIT, "wide": HOOK_Y_WIDE}
        for i, line in enumerate(lines):
            hf = f"{OUT}/{cid}_hook{i}.txt"
            open(hf, "w").write(line)
            hook_filters.append(
                f"drawtext=fontfile={FONT}:textfile={hf}:fontsize=66:fontcolor=white:borderw=7:"
                f"bordercolor=black:x=(w-text_w)/2:y={c.get('hook_y', HOOK_Y.get(layout, HOOK_Y_FULL)) + i * 86}")
        for i, n in enumerate(c.get("notes", [])):
            nf = f"{OUT}/{cid}_note{i}.txt"
            open(nf, "w").write(n["text"])
            hook_filters.append(
                f"drawtext=fontfile={FONT}:textfile={nf}:fontsize={n.get('size', 60)}:fontcolor=white:borderw=5:"
                f"bordercolor=black:x=(w-text_w)/2:y={n['y']}:enable='between(t,{n['start']},{n['end']})'")
        hooks = ",".join(hook_filters) or "null"
        if layout == "split":
            cam = c.get("facecam", {"x": 0.0, "y": 0.0, "w": 0.28, "h": 0.29})
            game = c.get("game", {"x": 0.30, "w": 0.60})
            cam_w, game_y = c.get("cam_width", 1080), c.get("game_y", GAME_Y)
            fc = (
                "[0:v]split=3[a][b][g];"
                "[a]scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,"
                "boxblur=30:5,eq=brightness=-0.25[bg];"
                f"[b]crop=iw*{cam['w']}:ih*{cam['h']}:iw*{cam['x']}:ih*{cam['y']},scale={cam_w}:-2[cam];"
                f"[g]crop=iw*{game['w']}:ih:iw*{game['x']}:0,scale=1080:-2,crop=1080:'min(ih,{1920 - game_y})':0:'ih-oh'[gm];"
                f"[bg][cam]overlay=(W-w)/2:{CAM_Y}[v0];[v0][gm]overlay=0:H-h[v1];"
            )
        elif layout == "wide":
            game = c.get("game", {"x": 0.20, "w": 0.60})
            fc = (
                "[0:v]split=2[a][g];"
                "[a]scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,"
                "boxblur=30:5,eq=brightness=-0.25[bg];"
                f"[g]crop=iw*{game['w']}:ih*{game.get('h', 1)}:iw*{game['x']}:ih*{game.get('y', 0)},scale=1080:-2[gm];"
                f"[bg][gm]overlay=0:{GAME_Y_WIDE}[v1];"
            )
        else:
            fc = ("[0:v]scale=-2:1920,crop=1080:1920[v0];"
                  f"[v0]drawbox=x=0:y={HOOK_Y_FULL - 30}:w=iw:h=220:color=black@0.55:t=fill[v1];")
        fc += f"[v1]{hooks}[v2];[v2]subtitles={ass}[v3]"
        inputs = ["-i", src]
        last = "[v3]"
        banner = campaign_banner(c)
        if banner and os.path.exists(banner):
            inputs += ["-i", banner]
            fc += ";[1:v]scale=560:-2[bn];[v3][bn]overlay=(W-w)/2:H-h-60[v4]"
            last = "[v4]"
        graphic = campaign_top_graphic(c)
        if graphic:
            inputs += ["-i", graphic]
            fc += (f";[{inputs.count('-i') - 1}:v]scale=900:160:force_original_aspect_ratio=decrease[tg];"
                   f"{last}[tg]overlay=(W-w)/2:{TOP_Y}[v5]")
            last = "[v5]"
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
