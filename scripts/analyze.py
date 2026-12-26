"""Stage 1: find the newest VOD of a streamer, download audio, transcribe, find loud moments.

Writes out/analysis.json with VOD info, transcript segments and loudness peaks.
"""
import json
import os
import subprocess
import sys

import numpy as np

CHANNELS = [c.strip() for c in os.environ.get("CHANNELS", "brettliftsxp").split(",") if c.strip()]
MAX_SECONDS = int(os.environ.get("MAX_SECONDS", "7200"))
OUT = "out"
os.makedirs(OUT, exist_ok=True)


def run(cmd, timeout=1500):
    print("+", " ".join(cmd), flush=True)
    return subprocess.run(cmd, check=True, capture_output=True, text=True, timeout=timeout).stdout


def recording_ids(channel):
    """VODs that are still being recorded (streamer is live): downloading them hangs until the stream ends."""
    import urllib.request
    q = {"query": 'query { user(login: "%s") { videos(first: 5, type: ARCHIVE, sort: TIME) '
                  '{ edges { node { id status } } } } }' % channel}
    try:
        req = urllib.request.Request("https://gql.twitch.tv/gql", data=json.dumps(q).encode(),
                                     headers={"Client-Id": "kimne78kx3ncx6brgo4mv6wki5h1ko",
                                              "Content-Type": "application/json"})
        d = json.loads(urllib.request.urlopen(req, timeout=30).read())
        nodes = [e["node"] for e in d["data"]["user"]["videos"]["edges"]]
        print("vod status", nodes, flush=True)
        return {n["id"] for n in nodes if n["status"] == "RECORDING"}
    except Exception as exc:
        print("vod status check failed", exc, flush=True)
        return None


def top_clips(channel):
    """Most viewed viewer-made Twitch clips of the last week, with the VOD id and offset they come from."""
    import urllib.request
    q = {"query": 'query { user(login: "%s") { clips(first: 30, criteria: {period: LAST_WEEK, sort: VIEWS_DESC}) '
                  '{ edges { node { title viewCount durationSeconds videoOffsetSeconds url createdAt '
                  'video { id } } } } } }' % channel}
    try:
        req = urllib.request.Request("https://gql.twitch.tv/gql", data=json.dumps(q).encode(),
                                     headers={"Client-Id": "kimne78kx3ncx6brgo4mv6wki5h1ko",
                                              "Content-Type": "application/json"})
        d = json.loads(urllib.request.urlopen(req, timeout=30).read())
        out = []
        for e in d["data"]["user"]["clips"]["edges"]:
            n = e["node"]
            out.append({"title": n["title"], "views": n["viewCount"], "duration": n["durationSeconds"],
                        "vod_id": (n.get("video") or {}).get("id"), "vod_offset": n.get("videoOffsetSeconds"),
                        "url": n["url"], "created": n["createdAt"]})
        return out
    except Exception as exc:
        print("top clips failed", exc)
        return []


def analyze(SPEC):
    # SPEC = "channel" (newest VOD, first MAX_SECONDS) or "channel@<vod_id>:<start>-<end>"
    # (that exact VOD, only seconds start..end; timestamps in the output stay in VOD seconds)
    CHANNEL, _, pin = SPEC.partition("@")
    START = 0
    END = MAX_SECONDS
    # 1. newest VODs
    try:
        listing = run([
            "yt-dlp", "--flat-playlist", "-J", "--playlist-end", "5",
            f"https://www.twitch.tv/{CHANNEL}/videos?filter=archives&sort=time",
        ])
        entries = json.loads(listing).get("entries", [])
    except Exception as exc:
        if not pin:
            raise
        print("VOD listing failed (pinned VOD is used anyway):", exc)
        entries = []
    vods = [{"id": e.get("id"), "title": e.get("title"), "url": e.get("url"),
             "duration": e.get("duration"), "timestamp": e.get("timestamp")} for e in entries]
    print(json.dumps(vods, indent=1))
    if not vods and not pin:
        raise RuntimeError("no VODs found")
    clips = top_clips(CHANNEL)
    vod = vods[0] if vods else None
    if vods and not pin:
        rec = recording_ids(CHANNEL)
        if rec is None:  # status unknown: be safe when more than one VOD exists
            rec = {str(vods[0]["id"]).lstrip("v")} if len(vods) > 1 else set()
        done = [v for v in vods if str(v["id"]).lstrip("v") not in rec]
        # newest finished stream of useful length (skip 1-2 minute stubs)
        vod = next((v for v in done if (v["duration"] or 0) >= 900), done[0] if done else None)
        if vod is None:
            raise RuntimeError("streamer is live and has no finished VOD")
        dur = vod["duration"] or 0
        if dur > MAX_SECONDS:  # long stream: analyse the part around its most viewed viewer clip, else from 20 %
            hits = [c for c in clips if str(c["vod_id"]) == str(vod["id"]).lstrip("v") and c["vod_offset"]]
            START = int(hits[0]["vod_offset"] - MAX_SECONDS / 2) if hits else int(dur * 0.2)
            START = max(0, min(START, int(dur - MAX_SECONDS)))
            END = START + MAX_SECONDS
        vod["window"] = [START, END]
        print("chosen", vod, flush=True)
    if pin:
        vid, _, win = pin.partition(":")
        if win:
            START, END = (int(float(x)) for x in win.split("-"))
        vod = next((v for v in vods if str(v["id"]).lstrip("v") == vid.lstrip("v")),
                   {"id": "v" + vid.lstrip("v"), "title": None, "duration": None, "timestamp": None,
                    "url": f"https://www.twitch.tv/videos/{vid.lstrip('v')}"})
        vod["window"] = [START, END]
    
    # 2. audio only (first MAX_SECONDS)
    run([
        "yt-dlp", "-f", "Audio_Only/audio_only/worst", "--download-sections", f"*{START}-{END}",
        "-x", "--audio-format", "wav", "--postprocessor-args", "ffmpeg:-ac 1 -ar 16000",
        "-o", f"{OUT}/audio.%(ext)s", vod["url"],
    ])
    wav = f"{OUT}/audio.wav"
    
    # 3. loudness peaks (1 s RMS)
    raw = subprocess.run(["ffmpeg", "-loglevel", "error", "-i", wav, "-f", "s16le", "-"],
                         check=True, capture_output=True).stdout
    samples = np.frombuffer(raw, dtype=np.int16).astype(np.float32)
    sec = samples[: len(samples) // 16000 * 16000].reshape(-1, 16000)
    rms = np.sqrt((sec ** 2).mean(axis=1)) + 1e-6
    db = 20 * np.log10(rms)
    baseline = np.median(db)
    peaks = []
    for i in np.argsort(db)[::-1]:
        if all(abs(int(i) + START - p["t"]) > 45 for p in peaks):
            peaks.append({"t": int(i) + START, "db_over_median": round(float(db[i] - baseline), 1)})
        if len(peaks) >= 25:
            break
    
    # 4. transcript
    from faster_whisper import WhisperModel  # noqa: E402
    
    model = WhisperModel("base.en", device="cpu", compute_type="int8")
    segments, _ = model.transcribe(wav, vad_filter=True, word_timestamps=False)
    transcript = [{"s": round(s.start + START, 1), "e": round(s.end + START, 1), "t": s.text.strip()} for s in segments]
    
    json.dump({"channel": CHANNEL, "vod": vod, "vods": vods, "peaks": peaks, "top_clips_7d": clips,
               "transcript": transcript}, open(f"{OUT}/analysis_{CHANNEL}.json", "w"), indent=0)
    os.remove(wav)
    print("done", len(transcript), "segments")
    

for ch in CHANNELS:
    try:
        analyze(ch)
    except Exception as exc:
        print("FAILED", ch, exc, flush=True)
