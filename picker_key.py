#!/usr/bin/env python3
"""THE FREE CLIP PICKER'S KEY (kit 1.9.0, 23 Dec 2026).

GitHub picks the member's clips every 6 hours, computer off (.github/workflows/gh_planner.yml), the
same way the live accounts pick theirs. It asks Google's free AI (Google AI Studio, $0, no card) with
the member's OWN key: one key per factory, so nobody shares a daily limit.

    python3 picker_key.py            (the member's Claude starts it in the background)

1. Opens a paste box (key_box.py) for the key: aistudio.google.com/apikey -> Create API key -> copy.
   Never the Terminal, never the chat.
2. Checks the key with Google (lists the models it reaches). Nothing secret is ever printed.
3. Stores it as secret GHP_KEY in their repository and starts the picker once.
"""
import json, re, subprocess, sys, urllib.error, urllib.request

import key_box

HERE = __import__("os").path.dirname(__import__("os").path.abspath(__file__))
MODELS = "https://generativelanguage.googleapis.com/v1beta/openai/models"

url = subprocess.run(["git", "-C", HERE, "remote", "get-url", "origin"], capture_output=True, text=True).stdout.strip()
m = re.search(r"github\.com[:/]+([^/]+)/([^/.]+?)(?:\.git)?/?$", url) or re.search(r"/([^/]+)/([^/.]+?)(?:\.git)?/?$", url)
if not m:
    sys.exit("  Could not tell this repository's name from git.")
REPO = f"{m.group(1)}/{m.group(2)}"


def models(key):
    req = urllib.request.Request(MODELS, headers={"Authorization": "Bearer " + key, "User-Agent": "kit-picker-key/1.0"})
    try:
        return [x.get("id", "") for x in json.loads(urllib.request.urlopen(req, timeout=30).read()).get("data", [])]
    except urllib.error.HTTPError as e:
        return f"HTTP {e.code}"
    except Exception as e:
        return type(e).__name__


print(f"\n  The free clip picker for {REPO}.", flush=True)
for attempt in range(3):
    key = key_box.ask("Paste your free Google AI Studio key", [
        {"name": "key", "label": "Google AI Studio API key", "min": 20,
         "help": "Open aistudio.google.com/apikey (signed in with your own Google account). Click Create API key, "
                 "pick or create any project, then copy the key. It is free: no card."}])["key"].strip()
    got = models(key)
    if isinstance(got, list) and any("gemini" in x for x in got):
        break
    print(f"  Google did not accept that key ({got if isinstance(got, str) else 'no Gemini models'}). A fresh box opens.",
          flush=True)
else:
    sys.exit("  Google refused the key three times. Make a new key at aistudio.google.com/apikey and run this again.")

subprocess.run(["gh", "secret", "set", "GHP_KEY", "-R", REPO], input=key.encode(), check=True, capture_output=True)
subprocess.run(["gh", "workflow", "run", "gh_planner.yml", "-R", REPO], capture_output=True)
print(f"\n  Done. GitHub now picks your clips every 6 hours with your own free key ({REPO}), computer off. "
      "The first pick is running now.", flush=True)
