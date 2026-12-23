#!/usr/bin/env python3
"""TikTok that POSTS ITSELF, through the member's OWN free Buffer (1.7.0, 5 Dec 2026).

TikTok's own API only drops clips in the member's TikTok drafts, where they tap Post on each one.
Buffer's free plan (3 channels, $0) publishes to TikTok by itself: proven on the live accounts
(WB 4 Dec, KT 5 Dec), and Buffer sends the factory's full-quality copy, so TikTok keeps 1080x1920.

    python3 buffer_key.py            (the member's Claude starts it in the background)

Before this: the member has a free Buffer account (buffer.com, their own email) and has connected
THEIR TikTok in Buffer (Channels -> Connect TikTok; Buffer uses the TikTok account their Chrome is
signed in to).

1. Opens a paste box (key_box.py) for the Buffer API key: publish.buffer.com/settings/api ->
   Create a new API key -> copy. Never the Terminal, never the chat.
2. Asks Buffer which organization and TikTok channel the key reaches (if there are several TikTok
   channels, a second box asks which one).
3. Stores secret BUFFER_API_KEY and variables BUFFER_ORG_ID, BUFFER_TIKTOK_CHANNEL, TIKTOK_VIA=buffer in
   their repository, and prints only the TikTok name it reached. Nothing secret is ever printed.

Off again (back to drafts): gh variable delete TIKTOK_VIA. Any Buffer failure on a post also falls back
to the drafts by itself, so a clip is never lost. The TikTok developer app (tiktok_key.py) stays useful
as that fallback and for the TikTok numbers.
"""
import json, os, re, subprocess, sys, urllib.error, urllib.request

import key_box

HERE = os.path.dirname(os.path.abspath(__file__))
API = "https://api.buffer.com"

url = subprocess.run(["git", "-C", HERE, "remote", "get-url", "origin"], capture_output=True, text=True).stdout.strip()
m = re.search(r"github\.com[:/]+([^/]+)/([^/.]+?)(?:\.git)?/?$", url) or re.search(r"/([^/]+)/([^/.]+?)(?:\.git)?/?$", url)
if not m:
    sys.exit("  Could not tell this repository's name from git.")
REPO = f"{m.group(1)}/{m.group(2)}"


def gql(key, q, v=None):
    req = urllib.request.Request(API, data=json.dumps({"query": q, "variables": v or {}}).encode(),
                                 headers={"Authorization": "Bearer " + key, "Content-Type": "application/json"})
    try:
        return json.loads(urllib.request.urlopen(req, timeout=30).read())
    except urllib.error.HTTPError as e:
        return {"errors": [{"message": f"HTTP {e.code}"}]}


print(f"\n  TikTok through Buffer for {REPO}.", flush=True)
key = None
for attempt in range(3):
    key = key_box.ask("Paste your Buffer API key", [
        {"name": "key", "label": "Buffer API key", "min": 20,
         "help": "Buffer: Settings, then API (publish.buffer.com/settings/api). Click Create a new API key, "
                 "give it any name, then copy the key."}])["key"]
    who = gql(key, "{ account { organizations { id name } } }")
    orgs = ((who.get("data") or {}).get("account") or {}).get("organizations") or []
    if orgs:
        break
    print(f"  Buffer did not accept that key ({str(who.get('errors') or '')[:120]}). A fresh box opens.", flush=True)
else:
    sys.exit("  Buffer refused the key three times. Make a new key in Buffer and run this again.")

chans = []
for o in orgs:
    got = gql(key, "query($o:OrganizationId!){ channels(input:{organizationId:$o}) { id name service } }", {"o": o["id"]})
    chans += [(o["id"], c) for c in ((got.get("data") or {}).get("channels") or []) if c.get("service") == "tiktok"]
if not chans:
    sys.exit("  The key works, but this Buffer has no TikTok connected yet. In Buffer: Channels, Connect TikTok "
             "(with your own TikTok signed in on tiktok.com in this browser), then run this again.")
if len(chans) > 1:
    pick = key_box.choose("Which TikTok is yours for the factory?", [f"@{c['name']}" for _, c in chans])
    chans = [chans[pick]]
org, chan = chans[0]

subprocess.run(["gh", "secret", "set", "BUFFER_API_KEY", "-R", REPO], input=key.encode(), check=True,
               capture_output=True)
for k, v in (("BUFFER_ORG_ID", org), ("BUFFER_TIKTOK_CHANNEL", chan["id"]), ("TIKTOK_VIA", "buffer")):
    subprocess.run(["gh", "variable", "set", k, "-R", REPO, "--body", v], check=True, capture_output=True)
print(f"\n  Done. TikTok @{chan['name']} now posts by itself through your Buffer ({REPO}). "
      "If Buffer ever fails on a clip, that clip goes to your TikTok drafts as before.", flush=True)
