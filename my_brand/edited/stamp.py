"""GitHub side of the automatic stamp style (stamp.yml).
  stamp.py pick [SLUG,SLUG]   -> matrix of clips to make (slugs given = a private-from-the-queue sample, nothing is changed)
  stamp.py make FILE TEST     -> make it; TEST=1: release "previews" only. Else release "media" + its line in state/manifest.json
The plain clip stays in the queue until the new one is uploaded and checked. Two failed tries = it stays plain."""
import datetime as dt, glob, hashlib, json, os, re, shutil, subprocess, sys, zoneinfo
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(HERE)); sys.path.insert(0, HERE)
MAN, LOG, SER, WANT = (os.path.join(ROOT, *p) for p in (("state", "manifest.json"), ("my_brand", "edited", "auto_log.json"), ("factory", "kt_series.json"), ("my_brand", "edited", "wanted.json")))
REPO = os.environ.get("GITHUB_REPOSITORY", "")
run = lambda *a, **k: subprocess.run(a, check=True, text=True, **k)
load = lambda p, d=None: json.load(open(p)) if os.path.exists(p) else d


def episode(f):
    b, n = f.split("/"); slug = re.sub(r"^\d+_|_\d+s\.mp4$", "", n)
    for p in load(SER).values():
        if p["brand"] == b:
            for c in p["clips"]:
                if c["slug"] == slug: return p["source"][:-4], c
    return None


def pick(only):
    cs = load(MAN)["clips"]; cfg = load(os.path.join(HERE, "auto.json")); log = load(LOG, {})
    if only:
        got = [c["file"] for c in cs if any(s and s in c["file"] for s in only.split(","))]
    else:
        soon = (dt.datetime.now(zoneinfo.ZoneInfo(os.environ.get("KT_TZ") or "America/Guatemala")) + dt.timedelta(hours=4)).strftime("%Y-%m-%dT%H:%M")
        got = [c["file"] for c in sorted(cs, key=lambda c: c.get("scheduled_at") or "") if cfg["live"] and not c.get("done") and not c.get("posted_at") and not c.get("status")
               and (c.get("scheduled_at") or "") > max(cfg["after"], soon) and not c.get("stamp") and log.get(c["file"], {}).get("tries", 0) < 2 and episode(c["file"])]
    return got[:4]


def fetch(v):
    for p in (f"{v}.mp4.enc", f"{v}.mp4.enc.part*"):
        if subprocess.run(["gh", "release", "download", "sources", "-R", REPO, "-p", p, "-D", "/tmp", "--clobber"]).returncode == 0: break
    fs = sorted(glob.glob(f"/tmp/{v}.mp4.enc*"))
    if not fs: raise SystemExit(f"episode {v} is not stocked")
    subprocess.run("cat " + " ".join(fs) + f" | openssl enc -d -aes-256-cbc -pbkdf2 -pass env:FACTORY_KEY -in /dev/stdin -out /tmp/{v}.mp4", shell=True, check=True)
    for f in fs: os.remove(f)
    return f"/tmp/{v}.mp4"


def save(change, msg):
    """Apply one small change on the newest main; another robot may have written in between."""
    for _ in range(8):
        run("git", "fetch", "-q", "origin", "main", cwd=ROOT); run("git", "reset", "-q", "--hard", "origin/main", cwd=ROOT)
        if not change(): return False
        run("git", "add", *[p for p in (MAN, LOG, WANT) if os.path.exists(p)], cwd=ROOT); run("git", "commit", "-qm", msg, cwd=ROOT)
        if subprocess.run(["git", "push", "-q", "origin", "HEAD:main"], cwd=ROOT).returncode == 0: return True
    raise SystemExit("could not save")


def note(f, why):
    def ch():
        l = load(LOG, {}); e = l.setdefault(f, {"tries": 0}); e["tries"] += 1; e["why"] = why[:200]; json.dump(l, open(LOG, "w"), indent=1, ensure_ascii=False)
        if not os.path.exists(MAN): return False
        return True
    save(ch, "stamp style: a clip stays plain")


def make(f, test):
    import auto
    v, c = episode(f); w = "/tmp/stampwork"; shutil.rmtree(w, ignore_errors=True); os.makedirs(w); os.chdir(w)
    try:
        auto.make(fetch(v), max(0, c["in"] - .05), c["out"] + .1, "|".join(c["hook"]), "out.mp4")
    except Exception as e:
        print(f"PLAIN CLIP KEPT: {type(e).__name__}: {e}")
        if not test: note(f, f"{type(e).__name__}: {e}")
        raise SystemExit(1 if test else 0)
    d = float(run("ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", "out.mp4", capture_output=True).stdout)
    if test:
        n = "stamp_" + c["slug"] + ".mp4"; os.rename("out.mp4", n); run("gh", "release", "upload", "previews", n, "-R", REPO, "--clobber"); return
    b, n = f.split("/"); new = f"{b}/{re.sub(r'_[0-9]+s[.]mp4$', '', n)}-STAMP_{round(d)}s.mp4"; asset = new.replace("/", "--"); os.rename("out.mp4", asset)
    run("gh", "release", "upload", "media", asset, "-R", REPO, "--clobber")
    os.makedirs("chk"); run("gh", "release", "download", "media", "-R", REPO, "-p", asset, "-D", "chk")
    h = lambda p: hashlib.sha256(open(p, "rb").read()).hexdigest()
    if h(asset) != h("chk/" + asset): raise SystemExit("the upload is not the same file")
    size = os.path.getsize(asset); got = load("wanted.json", {"miss": {}, "used": []})

    def tally():
        t = load(WANT, {"clips": 0, "miss": {}, "used": {}}); t["clips"] += 1
        for k, n in got["miss"].items(): t["miss"][k] = t["miss"].get(k, 0) + n
        for k in got["used"]: t["used"][k] = t["used"].get(k, 0) + 1
        t["miss"] = dict(sorted(t["miss"].items(), key=lambda q: -q[1])[:400]); t["used"] = dict(sorted(t["used"].items(), key=lambda q: -q[1]))
        json.dump(t, open(WANT, "w"), indent=0, ensure_ascii=False)

    def ch():
        s = open(MAN).read(); m = json.loads(s)
        for k in m["clips"]:
            if k["file"] == f and not k.get("done") and not k.get("posted_at") and not k.get("status"):
                k["file"] = new; k["bytes"] = size; k["stamp"] = f; tally(); open(MAN, "w").write(json.dumps(m, indent=1, ensure_ascii=False) + ("\n" if s.endswith("\n") else "")); return True
        print("the clip left the queue meanwhile - nothing changed")
    save(ch, f"stamp style: {c['slug']}")


if __name__ == "__main__":
    if sys.argv[1] == "pick":
        fs = pick(sys.argv[2] if len(sys.argv) > 2 else ""); print("matrix=" + json.dumps(fs)); print(f"count={len(fs)}")
    else: make(sys.argv[2], sys.argv[3] == "1")
