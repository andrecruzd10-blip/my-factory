#!/usr/bin/env python3
"""THE FREE FOOTAGE KEY, for looks that show what he says (factory/style_auto.py). Optional: without it nothing changes.

    python3 footage_key.py            (the member's Claude starts it in the background)

1. Opens a paste box (key_box.py) for the member's OWN free Pixabay key: pixabay.com/api/docs, signed in, the key stands
   in green under "Parameters". Never the Terminal, never the chat. The member makes the account by hand.
2. Proves it with one real search. Nothing secret is ever printed (the search address holds the key).
3. Stores it as secret PIXABAY_KEY in their repository. It switches no look on.
"""
import json, os, re, subprocess, sys, urllib.error, urllib.parse, urllib.request

import key_box

HERE = os.path.dirname(os.path.abspath(__file__))
url = subprocess.run(["git", "-C", HERE, "remote", "get-url", "origin"], capture_output=True, text=True).stdout.strip()
m = re.search(r"github\.com[:/]+([^/]+)/([^/.]+?)(?:\.git)?/?$", url)
if not m:
    sys.exit("  Could not tell this repository's name from git.")
REPO = f"{m.group(1)}/{m.group(2)}"


def works(key):
    u = "https://pixabay.com/api/videos/?" + urllib.parse.urlencode({"key": key, "q": "golf swing", "per_page": 3})
    try:
        return json.load(urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "Mozilla/5.0 footage-key/1.0"}), timeout=30)).get("totalHits", 0) > 0
    except urllib.error.HTTPError as e:
        print(f"  Pixabay answered HTTP {e.code}.", flush=True)
    except Exception as e:
        print(f"  Pixabay could not be reached ({type(e).__name__}).", flush=True)
    return False


print(f"\n  Free footage for {REPO}.", flush=True)
for attempt in range(3):
    key = key_box.ask("Paste your free Pixabay key", [
        {"name": "key", "label": "Pixabay API key", "min": 20,
         "help": "Open pixabay.com/api/docs, signed in to your own free account. Your key is the green text under "
                 "Parameters. Copy it and paste it here. It is free: no card."}])["key"].strip()
    if works(key):
        break
    print("  That key did not work. A fresh box opens.", flush=True)
else:
    sys.exit("  The key was refused three times. Copy it again from pixabay.com/api/docs and run this again.")
subprocess.run(["gh", "secret", "set", "PIXABAY_KEY", "-R", REPO], input=key.encode(), check=True, capture_output=True)
print(f"\n  Done. The footage key is stored in {REPO}. Your clips look the same until you switch a look on.", flush=True)
