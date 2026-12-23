#!/usr/bin/env python3
"""THE LIVE ACCOUNTS' ENGINE REACHES EVERY MEMBER BY ITSELF (12 Dec 2026).

Kamay: "find a way through github ... to always live or almost live deliver all upgrades, ideas,
improvements, fixes, breakthroughs to all." The member side already existed (kit_update.py, 1.5.0:
every copy pulls this repo's KIT.json version a few times a day; keep.json protects what a member
changed). The gap was THIS side: the shared engine here was copied from kt-machine by hand, and on
12 Dec it was 1-2 months old (kt_render 3 Nov, kt_qc 28 Oct, kt_layout 17 Oct, vsc_v2_onscreen 27 Sep).

This runs on GitHub in the ORIGINAL only (engine_sync.yml, every 6 h). It reads kt-machine's public
shared/ folder, and when any file differs it: copies the folder, re-hashes MANIFEST.json, checks every
file compiles and imports, refuses if a function or command-line option the kit uses disappeared,
then bumps KIT.json one patch version with a plain change line. Every member's copy installs that
version on its next kit_update run (a few hours, no one at a keyboard).

    python3 engine_sync.py [--dry]
"""
import hashlib, json, os, re, subprocess, sys, urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = "https://raw.githubusercontent.com/kamaycampos/kt-machine/main/shared/"
DRY = "--dry" in sys.argv
API = re.compile(r'add_argument\("[^"]+"|^def [a-z_]+\(', re.M)


def get(name):
    with urllib.request.urlopen(SRC + name, timeout=60) as r:
        return r.read()


def main():
    up = json.loads(get("MANIFEST.json"))
    names = sorted(set(up["files"]) | {n for n in os.listdir(os.path.join(HERE, "shared"))
                                       if n.endswith(".py")})
    # kt_render imports these helpers inside functions; the manifest may not list them yet
    names = sorted(set(names) | {"kt_cover.py", "kt_label.py", "kt_textsafe.py"})
    changed, new = [], {}
    for n in names:
        try:
            b = get(n)
        except Exception:
            continue                                   # not in kt-machine: keep the kit's own
        p = os.path.join(HERE, "shared", n)
        old = open(p, "rb").read() if os.path.exists(p) else None
        if b != old:
            if old is not None:                         # never take away what the kit's pipeline calls
                gone = set(API.findall(old.decode("utf-8", "ignore"))) - set(API.findall(b.decode("utf-8", "ignore")))
                if gone:
                    print(f"REFUSED {n}: the new copy drops {sorted(gone)[:5]} - port it by hand")
                    return 1
            new[n] = b
            changed.append(n)
    if not changed:
        print("engine already current")
        return 0
    print("engine files newer on the live accounts: " + ", ".join(changed))
    if DRY:
        return 0
    for n, b in new.items():
        open(os.path.join(HERE, "shared", n), "wb").write(b)
    m = json.load(open(os.path.join(HERE, "shared", "MANIFEST.json")))
    for n in m["files"]:
        m["files"][n] = hashlib.sha1(open(os.path.join(HERE, "shared", n), "rb").read()).hexdigest()
    open(os.path.join(HERE, "shared", "MANIFEST.json"), "w").write(json.dumps(m, indent=1) + "\n")
    for n in os.listdir(os.path.join(HERE, "shared")):   # every file compiles and imports
        if n.endswith(".py"):
            r = subprocess.run([sys.executable, "-c", f"import sys; sys.path.insert(0, 'shared'); "
                                f"import importlib; importlib.import_module('{n[:-3]}')"],
                               cwd=HERE, capture_output=True, text=True)
            if r.returncode and "argv" not in r.stderr and "SystemExit" not in r.stderr:
                print(f"REFUSED: shared/{n} does not import:\n{r.stderr[-600:]}")
                subprocess.run(["git", "-C", HERE, "checkout", "--", "shared"])
                return 1
    k = json.load(open(os.path.join(HERE, "KIT.json")))
    a, b_, c = (int(x) for x in k["version"].split("."))
    k["version"] = f"{a}.{b_}.{c + 1}"
    k["old_workflows_ok"] = k["version"]               # engine files only, no workflow change
    k["changes"].insert(0, f"{k['version']}: newest caption and render engine from the live accounts, "
                           f"installed by itself ({', '.join(changed)})")
    open(os.path.join(HERE, "KIT.json"), "w").write(json.dumps(k, indent=1, ensure_ascii=False) + "\n")
    print(f"KIT {k['version']} ready")
    return 0


if __name__ == "__main__":
    sys.exit(main())
