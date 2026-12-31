#!/usr/bin/env python3
"""One moment of an episode plus the exact time of every word he says, for building a style sample.
Yaren, 30 Dec 2026. Never queued, never posted.   python factory/style_cut.py <vid> <in> <out>"""
import json, os, subprocess, sys, time
HERE = os.path.dirname(os.path.abspath(__file__))
K = os.path.expanduser("~/Kamay")
sys.path.insert(0, K)
sys.path.append(HERE)
from transcribe import fetch_source  # noqa: E402
sys.path = [x for x in sys.path if os.path.abspath(x or ".") != HERE]   # factory/queue.py hides Python's own queue, and
sys.modules.pop("queue", None)                                           # torch (the word aligner) then refuses to load
import kt_words, vsc_v2_time, kt_align  # noqa: E402
vid, a, b = sys.argv[1], float(sys.argv[2]), float(sys.argv[3])
T0 = time.time()
step = lambda s: print(f"{time.time() - T0:.0f}s {s}", flush=True)
src = fetch_source(vid); step("episode here")
os.makedirs("/tmp/cut", exist_ok=True)
enc = subprocess.Popen([os.path.join(K, "bin/ffmpeg"), "-nostdin", "-y", "-loglevel", "error", "-ss", str(a), "-t", str(b - a), "-i", src,
                        "-vf", "scale=1920:1080:force_original_aspect_ratio=increase:flags=lanczos,crop=1920:1080", "-c:v", "libx264", "-preset", "veryfast", "-crf", "14", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "256k",
                        f"/tmp/cut/{vid}_{int(a)}.mp4"])
words = kt_words.words_for(src, a, b, f"STYLE/{vid}_{int(a)}"); step("words heard")
words = kt_align.align(src, a, b, vsc_v2_time.anchor_words(src, a, b, words)); step("words timed")
json.dump({"vid": vid, "in": a, "out": b, "words": [list(w) for w in words]}, open(f"/tmp/cut/{vid}_{int(a)}.json", "w"))
if enc.wait():
    raise SystemExit("cut failed")
step("cut done")
print(len(words), "words")
