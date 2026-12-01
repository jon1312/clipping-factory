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


def run(cmd):
    print("+", " ".join(cmd), flush=True)
    return subprocess.run(cmd, check=True, capture_output=True, text=True).stdout


def analyze(CHANNEL):
    # 1. newest VODs
    listing = run([
        "yt-dlp", "--flat-playlist", "-J", "--playlist-end", "5",
        f"https://www.twitch.tv/{CHANNEL}/videos?filter=archives&sort=time",
    ])
    entries = json.loads(listing).get("entries", [])
    vods = [{"id": e.get("id"), "title": e.get("title"), "url": e.get("url"),
             "duration": e.get("duration"), "timestamp": e.get("timestamp")} for e in entries]
    print(json.dumps(vods, indent=1))
    if not vods:
        raise RuntimeError("no VODs found")
    vod = vods[0]
    
    # 2. audio only (first MAX_SECONDS)
    run([
        "yt-dlp", "-f", "Audio_Only/audio_only/worst", "--download-sections", f"*0-{MAX_SECONDS}",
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
        if all(abs(int(i) - p["t"]) > 45 for p in peaks):
            peaks.append({"t": int(i), "db_over_median": round(float(db[i] - baseline), 1)})
        if len(peaks) >= 25:
            break
    
    # 4. transcript
    from faster_whisper import WhisperModel  # noqa: E402
    
    model = WhisperModel("base.en", device="cpu", compute_type="int8")
    segments, _ = model.transcribe(wav, vad_filter=True, word_timestamps=False)
    transcript = [{"s": round(s.start, 1), "e": round(s.end, 1), "t": s.text.strip()} for s in segments]
    
    clips = []
    try:
        cj = json.loads(run(["yt-dlp", "--flat-playlist", "-J", "--playlist-end", "20", f"https://www.twitch.tv/{CHANNEL}/clips?filter=clips&range=7d"]))
        clips = [{"title": e.get("title"), "views": e.get("view_count"), "url": e.get("url"), "duration": e.get("duration")} for e in cj.get("entries", [])]
    except Exception as exc:
        print("clips failed", exc)
    json.dump({"channel": CHANNEL, "vod": vod, "vods": vods, "peaks": peaks, "top_clips_7d": clips,
               "transcript": transcript}, open(f"{OUT}/analysis_{CHANNEL}.json", "w"), indent=0)
    os.remove(wav)
    print("done", len(transcript), "segments")
    

for ch in CHANNELS:
    try:
        analyze(ch)
    except Exception as exc:
        print("FAILED", ch, exc, flush=True)
