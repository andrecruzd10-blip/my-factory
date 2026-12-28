#!/usr/bin/env python3
"""EVERY SHARED FIX REACHES EVERY MEMBER BY ITSELF (kit 1.9.1, 28 Dec 2026).

Kamay, 28 Dec 2026: the affiliates' kit had 1.9.0 while the live factories (kt-machine, wb-factory) had
10 newer fixes - moving fixes into the kit waited on a person, so they piled up. "Start it."

engine_sync.py already copies the live accounts' shared/ engine (whole files). This does the rest: it
reads every commit made to the live factories' code since the last run and carries the SHARED ones into
the kit as the same change (a patch, never a whole file, so the kit's own member features stay):
  - a SHARED fix is one made in BOTH live factories (same message), or one listed in "allow" below.
    A change made in one brand only (its own campaign, words, slots, lane) stays in that brand.
  - the change is applied to the kit's own copy of each file it touches (code only: engine/, factory/,
    factory/pipeline/, shared/ files not synced whole, top-level scripts the kit has). Members' own files
    (my_brand/, state/, plans) and workflows are never touched.
  - a change that is already in is skipped; one that does not fit the kit's copy is listed under
    "pending" (and an issue is opened by the workflow) for a person to port by hand.
Then kit_test.py must pass, or nothing is released. On a pass, KIT.json gets the next patch version
with one plain line per fix, and every member's copy installs it within a few hours (kit_update.py).

    python3 kit_sync.py [--dry]          state: kit_sync.json
"""
import json, os, re, subprocess, sys, tempfile, time

HERE = os.path.dirname(os.path.abspath(__file__))
STATE = os.path.join(HERE, "kit_sync.json")
DRY = "--dry" in sys.argv
CODE = re.compile(r"^(engine/[^/]+\.py|factory/[^/]+\.py|factory/pipeline/[^/]+\.py|shared/[^/]+\.py|[a-z_]+\.py)$")
KIT_ONLY = {"kit_update.py", "engine_sync.py", "kit_sync.py", "kit_test.py", "personalize.py", "key_box.py",
            "buffer_key.py", "picker_key.py", "tiktok_key.py"}
BRAND = re.compile(r"^(KT|WB|AR)\b|\((KT|WB|AR)\)|\bKamay\b.*\b(only|for KT|for WB)\b", re.I)


def sh(*a, cwd=HERE, check=True, inp=None):
    r = subprocess.run(a, cwd=cwd, capture_output=True, text=True, input=inp)
    if check and r.returncode:
        raise RuntimeError(f"{' '.join(a[:4])}: {r.stderr.strip()[:300]}")
    return r


def norm(s):
    s = re.sub(r"\([^)]*\)", " ", s.lower())
    return re.sub(r"[^a-z0-9]+", " ", s).strip()[:60]


def clone(src, since):
    d = os.path.join(tempfile.gettempdir(), "kit_sync_" + src["name"])
    if not os.path.isdir(d):
        sh("git", "clone", "-q", "--filter=blob:none", "--no-checkout", f"--shallow-since={since}",
           f"https://github.com/{src['repo']}.git", d, cwd=tempfile.gettempdir())
    else:
        sh("git", "fetch", "-q", f"--shallow-since={since}", "origin", "main", cwd=d)
    return d


def commits(src, d):
    out = sh("git", "log", "--reverse", "--format=%H%x09%ct%x09%s", f"{src['sha']}..origin/main", "--", "*.py",
             cwd=d).stdout
    return [dict(zip(("sha", "t", "subject"), l.split("\t", 2)), name=src["name"], dir=d)
            for l in out.splitlines() if l.count("\t") >= 2]


def files_of(c, whole=()):
    out = sh("git", "show", "--name-only", "--format=", c["sha"], cwd=c["dir"]).stdout.split()
    keep = []
    for f in out:
        if not CODE.match(f) or f in KIT_ONLY or f in whole:
            continue
        if f.startswith("shared/"):            # engine_sync.py copies kt-machine's shared/ whole
            if not os.path.exists(os.path.join(HERE, f)) and c["name"] == "kt":
                continue
            if os.path.exists(os.path.join(HERE, f)):
                continue
        elif not os.path.exists(os.path.join(HERE, f)):
            continue                             # a brand-only script the kit does not ship
        keep.append(f)
    return keep


PLACE = [("kamaycampos.github.io/kt-machine", "YOUR-GITHUB-" + "NAME.github.io/YOUR-REPO"),
         ("kamaycampos/kt-machine", "YOUR-GITHUB-" + "NAME/YOUR-REPO")]


def sync_whole(st, master):
    """Files the kit takes WHOLE from the master factory (the kit's copy was only an older one), with the
    repo name made a placeholder again (kit_update writes each member's own in) and the kit's own small
    change re-applied from kit_sync/patches/. A file whose kit change no longer fits stays as it was."""
    changed, pending = [], []
    for f in st.get("whole", []):
        r = sh("git", "show", f"origin/main:{f}", cwd=master, check=False)
        if r.returncode:
            continue
        new = r.stdout
        for a, b in PLACE:
            new = new.replace(a, b)
        p = os.path.join(HERE, f)
        old = open(p).read() if os.path.exists(p) else None
        kp = os.path.join(HERE, "kit_sync", "patches", f.replace("/", "__") + ".patch")
        if os.path.exists(kp):
            with tempfile.TemporaryDirectory() as t:
                os.makedirs(os.path.dirname(os.path.join(t, f)), exist_ok=True)
                open(os.path.join(t, f), "w").write(new)
                sh("git", "init", "-q", cwd=t)
                r2 = sh("git", "apply", kp, cwd=t, check=False)
                if r2.returncode:
                    pending.append({"repo": "kt", "sha": "whole", "subject": f"{f}: the kit's own change no longer fits",
                                    "files": [f], "why": r2.stderr.strip()[:200]})
                    continue
                new = open(os.path.join(t, f)).read()
        if new != old:
            if not DRY:
                os.makedirs(os.path.dirname(p) or ".", exist_ok=True)
                open(p, "w").write(new)
            changed.append(f)
    return changed, pending


def main():
    st = json.load(open(STATE))
    allow, never = set(st.get("allow", [])), set(st.get("never", []))
    found = []
    for src in st["sources"]:
        d = clone(src, src["since"])
        src["_dir"] = d
        found += commits(src, d)
    found.sort(key=lambda c: (int(c["t"])))
    whole_changed, pending0 = sync_whole(st, st["sources"][0]["_dir"])
    whole = set(st.get("whole", []))
    by_name = {}
    for c in found:
        by_name.setdefault(norm(c["subject"]), set()).add(c["name"])
    done_subj, applied, pending, already = set(), [], list(pending0), []
    for c in found:
        short = c["sha"][:10]
        if any(c["sha"].startswith(x) for x in never):
            continue
        listed = any(c["sha"].startswith(x) for x in allow)
        mirrored = len(by_name.get(norm(c["subject"]), ())) > 1
        if not listed and (not mirrored or BRAND.search(c["subject"])):
            continue
        if norm(c["subject"]) in done_subj:
            continue                             # the same fix from the other factory: already handled
        if mirrored and c["name"] != st["sources"][0]["name"] and not listed:
            continue                             # a fix made in both: take the master factory's copy
        fs = files_of(c, whole)
        if not fs:
            continue
        patch = sh("git", "format-patch", "-1", "--stdout", c["sha"], "--", *fs, cwd=c["dir"]).stdout
        if sh("git", "apply", "--check", "-", inp=patch, check=False).returncode == 0:
            if not DRY:
                sh("git", "apply", "-", inp=patch)
            applied.append(c)
            done_subj.add(norm(c["subject"]))
        elif sh("git", "apply", "-R", "--check", "-", inp=patch, check=False).returncode == 0:
            already.append(c)
            done_subj.add(norm(c["subject"]))
        else:
            err = sh("git", "apply", "--check", "-", inp=patch, check=False).stderr.strip().splitlines()
            pending.append({"repo": c["name"], "sha": short, "subject": c["subject"][:160],
                            "files": fs, "why": (err[0] if err else "does not fit")[:200]})
            done_subj.add(norm(c["subject"]))
    for f in whole_changed:
        print(f"WHOLE    {f}")
    for c in applied:
        print(f"APPLIED  {c['name']} {c['sha'][:10]} {c['subject'][:110]}")
    for c in already:
        print(f"ALREADY  {c['name']} {c['sha'][:10]} {c['subject'][:110]}")
    for p in pending:
        print(f"PENDING  {p['repo']} {p['sha']} {p['subject'][:90]} | {p['why'][:90]}")
    if DRY:
        return 0
    for src in st["sources"]:
        d = src.pop("_dir")
        src["sha"] = sh("git", "rev-parse", "origin/main", cwd=d).stdout.strip()
        src["since"] = time.strftime("%Y-%m-%d", time.gmtime(time.time() - 3 * 86400))
    old = {(p["repo"], p["sha"]) for p in st.get("pending", [])}
    st["pending"] = st.get("pending", []) + [p for p in pending if (p["repo"], p["sha"]) not in old]
    st["last_run"] = time.strftime("%Y-%m-%dT%H:%MZ", time.gmtime())
    st["last_applied"] = [f"{c['name']} {c['sha'][:10]} {c['subject'][:120]}" for c in applied]
    json.dump(st, open(STATE, "w"), indent=1, ensure_ascii=False)
    open(STATE, "a").write("\n")
    if applied or whole_changed:
        k = json.load(open(os.path.join(HERE, "KIT.json")))
        head = json.loads(sh("git", "show", "HEAD:KIT.json").stdout or "{}").get("version", k["version"])
        a, b, n = (int(x) for x in k["version"].split("."))
        bumped = k["version"] != head            # engine_sync.py already made this run's version
        if not bumped:
            k["version"] = f"{a}.{b}.{n + 1}"
        k["old_workflows_ok"] = k["version"]     # code only, never a workflow
        line = "; ".join(re.sub(r"\s*\((Kamay|his)[^)]*\)", "", c["subject"]) for c in applied)
        if whole_changed:
            line = (line + "; " if line else "") + "newest from the live accounts: " + ", ".join(os.path.basename(f) for f in whole_changed)
        if bumped:
            k["changes"][0] = (k["changes"][0] + "; " + line)[:1800]
        else:
            k["changes"].insert(0, f"{k['version']}: from the live accounts, installed by itself: {line}"[:1500])
        open(os.path.join(HERE, "KIT.json"), "w").write(json.dumps(k, indent=1, ensure_ascii=False) + "\n")
        print(f"KIT {k['version']} ready ({len(applied)} fixes)")
    fresh = [p for p in pending if (p["repo"], p["sha"]) not in old]
    if pending:
        print(f"{len(pending)} shared fix(es) need a hand port (kit_sync.json pending)")
    if os.environ.get("GITHUB_OUTPUT"):
        with open(os.environ["GITHUB_OUTPUT"], "a") as o:
            o.write(f"new_pending={len(fresh)}\n")
        if fresh:
            open(os.path.join(tempfile.gettempdir(), "kit_sync_pending.md"), "w").write(
                "These fixes were made in both live factories (or listed as shared) but do not fit the kit's copy, "
                "so they were NOT released. Port each by hand, then remove it from `pending` in kit_sync.json.\n\n"
                + "\n".join(f"- {p['repo']} `{p['sha']}` {p['subject']} ({', '.join(p['files'])}): {p['why']}" for p in fresh))
    return 0


if __name__ == "__main__":
    sys.exit(main())
