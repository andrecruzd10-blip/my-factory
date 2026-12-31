#!/usr/bin/env python3
"""What the finished-thought check (kt_ending) says about the named plans' endings. Reads only."""
import json, os, sys
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.expanduser("~/Kamay")); sys.path.append(HERE)
from transcribe import fetch_source  # noqa: E402
import kt_ending, kt_payoff  # noqa: E402
plans = [os.path.join(HERE, "plans", x if x.endswith(".json") else x + ".json") for x in sys.argv[1].split()]
n = {"stands": 0, "runs on": 0, "earlier": 0, "dropped": 0}
for f in plans:
    p = json.load(open(f)); src = fetch_source(os.path.basename(p["source"]).split(".")[0])
    for c in p["clips"]:
        out = float(c["out"])
        if c.get("end_words"):
            out = kt_payoff.snap_end(src, out, c["end_words"]) or out
        t, w, why = kt_ending.settle(src, out, c.get("end_words"))
        r = "dropped" if t is None else ("earlier" if t < out else "runs on") if why else "stands"; n[r] += 1
        ws = kt_payoff.heard_words(src, max(0, min(out, t or out) - 9), max(out, t or out) + 7)
        mark = lambda x: next((i for i, w in enumerate(ws) if w[0] >= x - .1), len(ws))
        text = [w[2] for w in ws]; marks = sorted([(mark(out), " [PLANNED]")] + ([(mark(t), " [ENDS HERE]")] if t else []), reverse=True)
        for i, m in marks:
            text[i:i] = [m.strip()]
        print(f"{r:8} {c['slug'][:34]:34} {out:.1f} '{c.get('end_words')}' {why}\n         ... {' '.join(text)} ...", flush=True)
print(n)
