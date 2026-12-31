#!/usr/bin/env python3
"""ARE THE DMS REALLY WORKING? (kit 1.9.8, 31 Dec 2026). A member's factory posted fine while none of his DMs went out,
and his Claude had told him they were done. "Set up" is not "working": this proves it, and names the one fix.

By itself: dm_reply.py runs it inside every member's factory (at most every 6 hours, every run while something is red).
It writes "health" in state/dms.json; queue_alarm.py opens one GitHub issue (= an email) on red and closes it when green.

The member's Claude, right after connecting Instagram + Facebook and any time DMs look silent:
    python3 dm/dm_check.py --cloud      # turns on what it can, runs the check where the keys live, prints the verdict
    python3 dm/dm_check.py --watch      # the last proof: waits for one real comment to be answered

It never sends a message: the send test answers a comment that does not exist, so Meta says "no permission" or "no such
comment", and nobody gets anything. It never prints a key, a name or a comment.
"""
import json, os, re, subprocess, sys, time
from datetime import datetime, timedelta, timezone

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "state", "dms.json")      # under "health": every member's post.yml already saves this file
EVERY_H = 6
NEED = ["pages_show_list", "pages_read_engagement", "pages_read_user_content", "pages_manage_engagement", "pages_messaging",
        "instagram_basic", "instagram_manage_comments", "instagram_manage_messages"]
TOKEN_FIX = ("Make a new key: SETUP_META.md step 5, tick EVERY permission in the list, tick BOTH the Page and the Instagram, "
             "then `python3 meta_key.py <APP_ID>`.")
TOGGLE_FIX = ("Instagram app -> Settings and activity -> Messages and story replies -> Message controls -> turn ON "
              "'Allow access to messages'. Only the member can do this one, on the phone (30 seconds).")
LIVE_FIX = ("developers.facebook.com -> their app: it must read Live / Published, not Development (SETUP_META.md step 4). In "
            "Development mode Meta hides strangers' comments from the factory and says nothing.")


def _safe(e):
    s = re.sub(r"access_token=[^&\s'\"]+", "access_token=...", str(e))
    return re.sub(r"EA[A-Za-z0-9]{20,}", "...", s)[:180]


def explain(err):
    """Meta's own error words -> (what it means, who fixes it, the fix)."""
    e = str(err).lower()
    if "validating access token" in e or "session has" in e or "expired" in e or "(#190)" in e or "cannot parse access token" in e:
        return "The Meta key stopped working (password changed, or it expired).", "claude", TOKEN_FIX
    if "allow access" in e or "access to messages" in e or "disabled access to instagram" in e:
        return "Instagram's message access is switched off.", "member", TOGGLE_FIX
    if any(x in e for x in ("(#4)", "(#17)", "(#32)", "(#613)", "rate limit", "too many calls", "timed out", "timeout",
                            "connection", "temporarily", "unknown error", "unexpected error")):
        return "Meta was busy. Nothing to fix; the next run tries again.", "nobody", "wait 20 minutes"
    if "permission" in e or "(#10)" in e or "(#200)" in e or "(#230)" in e or "(#3)" in e or "capability" in e:
        return "The key is missing a permission.", "claude", TOKEN_FIX
    return "Meta refused.", "claude", "Read the error above. If it names nothing you know: " + TOKEN_FIX


def asked_words(root=ROOT):
    """The words the captions really tell viewers to comment."""
    try:
        rows = json.load(open(os.path.join(root, "state", "manifest.json"))).get("clips", [])
    except (OSError, ValueError, AttributeError):
        return set()
    # only what a viewer can still be answered for: waiting clips and posts of the last 7 days (KT's live test, 31 Dec: old
    # September words were a false alarm)
    week = (datetime.now(timezone.utc) - timedelta(days=7)).isoformat()[:16]
    live = lambda c: str(c["posted_at"])[:16] >= week if c.get("posted_at") else not c.get("done")
    return {str(c.get("cta_keyword") or "").strip().upper() for c in rows if c.get("cta_keyword") and live(c)}


def check(env, R, get=None, post=None, root=ROOT):
    """[{id, ok, what, who, fix}]. R = the dm_reply module (same keywords, same Graph version, same reader)."""
    import requests
    out = []
    get = get or R._get

    def _post(url, tok, body):
        r = requests.post(url, timeout=R.T, params={"access_token": tok}, json=body)
        return r.json() if r.content else {}
    post = post or _post

    def add(i, ok, what, who="", fix=""):
        out.append({"id": i, "ok": ok, "what": what, "who": "" if ok else who, "fix": "" if ok else fix})
    link = (env.get("OFFER_URL") or "").strip()
    on = (env.get("DM_AUTO") or "").strip().lower() == "on"
    add("switch", on, "DMs are switched on" if on else "DMs are switched off", "claude", "gh variable set DM_AUTO -b on")
    add("link", link.startswith("https://"), "Their link is stored" if link.startswith("https://") else "Their affiliate link is missing",
        "claude", "gh secret set OFFER_URL (the full link, starting with https://)")
    kws = set(R.keywords())
    lost = sorted(w for w in asked_words(root) if w not in kws)
    add("words", not lost, "The bot listens for the words the captions ask for" if not lost else
        f"Captions ask for {', '.join(lost)} but the bot does not listen for it", "claude",
        f"gh secret set KT_CTA_KEYWORDS -b \"{','.join(sorted(kws | set(lost)))}\"")
    page, tok, ig = env.get("FB_PAGE_ID", ""), env.get("FB_ACCESS_TOKEN", ""), env.get("IG_USER_ID", "")
    if not (page and tok and ig):
        add("keys", False, "Instagram + Facebook are not connected (FB_PAGE_ID, FB_ACCESS_TOKEN, IG_USER_ID)", "claude", TOKEN_FIX)
        return out
    try:
        p = get(f"{R.G}/{page}", {"fields": "instagram_business_account", "access_token": tok})
        linked = (p.get("instagram_business_account") or {}).get("id")
        add("link_ig", linked == ig, "The Page and the Instagram belong together" if linked == ig else
            "The Page is not linked to this Instagram account", "member" if not linked else "claude",
            "Facebook Page -> Settings -> Linked accounts -> Instagram -> Connect. Then: " + TOKEN_FIX)
    except Exception as e:
        w, who, fix = explain(e)
        add("key", False if who != "nobody" else None, f"{w} ({_safe(e)})", who, fix)
        return out
    # CAN IT READ? A key without comment access, or an app still in Development, answers with an EMPTY list, never an error.
    try:
        said = got = 0
        for m in get(f"{R.G}/{ig}/media", {"fields": "id,comments_count", "limit": 15, "access_token": tok}).get("data", []):
            n = m.get("comments_count") or 0
            if n and said < 25:
                said += n
                got += len(get(f"{R.G}/{m['id']}/comments", {"fields": "id", "limit": 50, "access_token": tok}).get("data", []))
        if said >= 2 and not got:
            add("read", False, f"Instagram shows {said} comments but gives the factory none", "claude", LIVE_FIX + " If it is Live: " + TOKEN_FIX)
        else:
            add("read", True, f"It reads the comments ({got} of {said})" if said else "It can read comments (none on the posts yet)")
    except Exception as e:
        w, who, fix = explain(e)
        add("read", False if who != "nobody" else None, f"Reading comments: {w} ({_safe(e)})", who, fix)
    try:
        get(f"{R.G}/{page}/conversations", {"platform": "instagram", "limit": 1, "fields": "id", "access_token": tok})
        add("inbox", True, "Instagram lets it use the messages")
    except Exception as e:
        w, who, fix = explain(e)
        if who == "claude" and "validating" not in str(e).lower():
            fix = TOGGLE_FIX + " Still red after that: " + fix
        add("inbox", False if who != "nobody" else None, f"Instagram messages: {w} ({_safe(e)})", who, fix)
    # CAN IT SEND? A comment that does not exist: "no permission" = broken, "no such comment" = the way is open.
    try:
        r = post(f"{R.G}/{page}/messages", tok, {"recipient": {"comment_id": "1"}, "message": {"text": "test"}})
        e = (r.get("error") or {})
        msg, code = e.get("message", ""), e.get("code")
        blocked = code in (3, 10, 190, 200, 230) or "permission" in msg.lower() or "capability" in msg.lower()
        w, who, fix = explain(f"(#{code}) {msg}") if blocked else ("", "", "")
        add("send", not blocked, "Meta lets it send the DM" if not blocked else f"Sending: {w} ({_safe(msg)})", who, fix)
    except Exception as e:
        add("send", None, f"Meta was busy ({type(e).__name__})", "nobody", "wait 20 minutes")
    # WHAT HAPPENED TO REAL PEOPLE beats every test above.
    try:
        d = json.load(open(os.path.join(root, "state", "dms.json")))
    except (OSError, ValueError):
        d = {}
    since = (datetime.now(timezone.utc) - timedelta(days=2)).isoformat()
    last = max([x.get("sent_at", "") for x in (d.get("sent") or {}).values()] or [""])
    bad = [x for x in d.get("errors", []) if x.get("comment") and x.get("at", "") > max(since, last)]
    if bad:
        w, who, fix = explain(bad[-1].get("error"))
        if who != "nobody":
            add("real", False, f"{len(bad)} real viewer(s) asked and got nothing: {w} ({_safe(bad[-1].get('error'))})", who, fix)
    elif last:
        add("real", True, f"Proven: {len(d['sent'])} real DM(s) sent, the last on {last[:10]}")
    return out


def summary(rows):
    red = [r for r in rows if r["ok"] is False]
    proven = any(r["id"] == "real" and r["ok"] for r in rows)
    return "red" if red else "proven" if proven else "ready"


def auto(env, R):
    """Inside the member's factory, after every DM pass. Never raises, never blocks a post."""
    try:
        whole = json.load(open(OUT))
    except (OSError, ValueError):
        whole = {}
    old = whole.get("health") or {}
    now = datetime.now(timezone.utc)
    if old.get("status") in ("ready", "proven") and old.get("on") == (env.get("DM_AUTO") or "") \
            and str(old.get("at", "")) > (now - timedelta(hours=EVERY_H)).isoformat():
        return
    # OFF ON PURPOSE stays quiet: someone who uses Meta's own rule or ManyChat set DM_AUTO to off, or used the bot before.
    used = bool(whole.get("sent"))
    val = (env.get("DM_AUTO") or "").strip().lower()
    # A NEW MEMBER WHO HAS NOT CONNECTED META YET is not broken either: no key and no switch = quiet.
    if val != "on" and (val or used or not env.get("FB_ACCESS_TOKEN")):
        rows, st = [], "off"
    else:
        rows = check(env, R); st = summary(rows)
    whole["health"] = {"at": now.isoformat(timespec="seconds"), "on": env.get("DM_AUTO") or "", "status": st, "checks": rows}
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    json.dump(whole, open(OUT, "w"), indent=1)
    show(st, rows)


def show(st, rows):
    print(f"DM CHECK: {st.upper()}")
    for r in rows:
        print(f"  {'OK ' if r['ok'] else 'FIX' if r['ok'] is False else '...'} {r['what']}")
        if r["ok"] is False:
            print(f"      who: {'you, Claude, now' if r['who'] == 'claude' else 'the member'} -> {r['fix']}")


def gh(*a, **k):
    return subprocess.run(["gh", *a], capture_output=True, text=True, cwd=ROOT, **k)


def cloud_state(name):
    r = gh("api", f"repos/{{owner}}/{{repo}}/contents/state/{name}", "-H", "Accept: application/vnd.github.raw")
    try:
        return json.loads(r.stdout)
    except ValueError:
        return {}


def cloud():
    if gh("auth", "status").returncode:
        sys.exit("GitHub is not signed in here: run `gh auth login`, then this again.")
    cur = gh("variable", "get", "DM_AUTO").stdout.strip()
    if cur.lower() == "off":
        print("DM_AUTO is 'off' on purpose. If they do NOT use Meta's own rule or ManyChat: gh variable set DM_AUTO -b on, then run this again.")
    elif cur != "on":
        gh("variable", "set", "DM_AUTO", "-b", "on"); print("switched DMs on (DM_AUTO)")
    names = gh("secret", "list", "--json", "name", "-q", ".[].name").stdout.split()
    for n in ("OFFER_URL", "KT_CTA_KEYWORDS", "FB_PAGE_ID", "FB_ACCESS_TOKEN", "IG_USER_ID", "IG_ACCESS_TOKEN"):
        if n not in names:
            print(f"  FIX secret {n} is not stored yet")
    before = (cloud_state("dms.json").get("health") or {}).get("at", "")
    # an old green answer is not news: ask again now
    r = gh("workflow", "run", "post.yml", "-f", "dry_run=false")
    if r.returncode:
        sys.exit("post.yml did not start: " + r.stderr.strip()[:200])
    print("checking inside the factory, about 3 minutes...", flush=True)
    t0 = time.time()
    while time.time() - t0 < 900:
        time.sleep(20)
        h = cloud_state("dms.json").get("health") or {}
        if h.get("at", "") > before:
            show(h.get("status", "?"), h.get("checks", []))
            print({"red": "NOT WORKING YET. Fix the FIX lines (yours first, never the member's homework), then run this again.",
                   "ready": "Everything is open. Last proof: one comment from another account, then: python3 dm/dm_check.py --watch",
                   "proven": "WORKING, proven on real people. Tell the member it is done."}.get(h.get("status"), "DMs are off."))
            return 1 if h.get("status") == "red" else 0
        if before and h.get("status") in ("ready", "proven") and time.time() - t0 > 300:
            show(h["status"], h.get("checks", [])); print("(checked under 6 hours ago, still good)"); return 0
    sys.exit("No answer in 15 minutes: open Actions -> post, read the step 'Comment keyword -> DM with the link'.")


def watch():
    n0 = len(cloud_state("dms.json").get("sent", {}))
    print(f"{n0} DMs sent so far. Now one comment with the keyword, from ANOTHER account (Meta never messages their own).", flush=True)
    t0 = kick = time.time(); time.sleep(45); gh("workflow", "run", "post.yml", "-f", "dry_run=false")
    while time.time() - t0 < 1500:
        time.sleep(30)
        d = cloud_state("dms.json")
        if len(d.get("sent", {})) > n0:
            print("PROVEN: the DM went out. It can sit under Message requests."); return 0
        if time.time() - kick > 420:
            kick = time.time(); gh("workflow", "run", "post.yml", "-f", "dry_run=false")
    print("No DM in 25 minutes. Run --cloud and read the FIX lines. If all are OK: Instagram may have hidden that comment "
          "(new or empty test accounts are hidden often) - try a normal, older account."); return 1


if __name__ == "__main__":
    if "--cloud" in sys.argv:
        sys.exit(cloud())
    if "--watch" in sys.argv:
        sys.exit(watch())
    sys.path.insert(0, os.path.join(ROOT, "dm"))
    import dm_reply
    rows = check(os.environ, dm_reply); show(summary(rows), rows)
