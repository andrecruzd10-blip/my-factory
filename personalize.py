#!/usr/bin/env python3
"""Day one: make this copy of the Affiliate Factory YOURS.

Your Claude runs this for you during setup. It:
  1. writes your repository's name everywhere the machine needs it
  2. prints two random keys for your GitHub secrets (FACTORY_KEY, TRANSCRIPT_KEY)
  3. prints the exact clicks left for you to do

    python3 personalize.py                  # reads your repo name from git
    python3 personalize.py --repo you/name  # or say it
"""
import json
import os
import re
import secrets
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
PLACEHOLDER = "andrecruzd10-blip/my-factory"
PAGES_PLACEHOLDER = "andrecruzd10-blip.github.io/my-factory"
SKIP_DIRS = {".git", "__pycache__"}


def repo_from_git():
    try:
        url = subprocess.run(["git", "-C", HERE, "remote", "get-url", "origin"],
                             capture_output=True, text=True, check=True).stdout.strip()
    except Exception:
        return None
    m = re.search(r"github\.com[:/]+([^/]+/[^/.]+?)(?:\.git)?/?$", url)
    if not m:  # Claude Code on the web clones through a proxy: .../git/owner/repo
        m = re.search(r"/([^/]+/[^/.]+?)(?:\.git)?/?$", url)
    return m.group(1) if m else None


def rehash_shared(root):
    """Re-hash shared/MANIFEST.json after the repo name is written into shared/.

    setup.sh refuses every factory run when a shared module's hash is wrong
    (30 Sept 2026: the factory sat dead for a day on exactly that). Writing the
    member's repo name into shared/kt_lock.py changes its hash, so the manifest
    is rewritten here, the moment the file changes."""
    import hashlib
    p = os.path.join(root, "shared", "MANIFEST.json")
    if not os.path.exists(p):
        return
    man = json.load(open(p))
    for f in man["files"]:
        man["files"][f] = hashlib.sha1(open(os.path.join(root, "shared", f), "rb").read()).hexdigest()
    json.dump(man, open(p, "w"), indent=1)
    open(p, "a").write("\n")


def main():
    repo = sys.argv[sys.argv.index("--repo") + 1] if "--repo" in sys.argv else repo_from_git()
    if not repo or "/" not in repo:
        sys.exit("Could not tell your repository's name. Run: python3 personalize.py --repo YOURNAME/YOURREPO")
    owner, name = repo.split("/", 1)
    pages = f"{owner.lower()}.github.io/{name}"
    changed = 0
    for base, dirs, files in os.walk(HERE):
        dirs[:] = [d for d in dirs if d not in SKIP_DIRS]
        for f in files:
            p = os.path.join(base, f)
            try:
                s = open(p, encoding="utf-8").read()
            except (UnicodeDecodeError, PermissionError):
                continue
            t = s.replace(PAGES_PLACEHOLDER, pages).replace(PLACEHOLDER, repo)
            if t != s:
                open(p, "w", encoding="utf-8").write(t)
                changed += 1
    rehash_shared(HERE)
    print(f"Your machine now knows it is {repo} ({changed} files).")
    print()
    if "--no-keys" in sys.argv:   # kit_update.py on GitHub: the name only, never the keys
        return
    # THE KEYS ARE NEVER PRINTED (15 Oct 2026, WB rehearsal). They go to a private file
    # on this computer - `plan` needs TRANSCRIPT_KEY to read the transcripts - and
    # straight into GitHub's secrets with `gh`. A key printed into a chat is a leaked key;
    # a key stored only in GitHub is one `plan` can never use.
    # A KEY ALREADY IN GITHUB IS NEVER REPLACED (2 Nov 2026). `update` re-runs this file; on a
    # computer without the private keys file it made two NEW keys and overwrote the secrets,
    # and every encrypted video and transcript the factory had stored could no longer be read.
    def have():
        try:
            r = subprocess.run(["gh", "secret", "list", "-R", repo], capture_output=True, text=True)
        except FileNotFoundError:
            return None
        return {l.split()[0] for l in r.stdout.splitlines() if l.strip()} if r.returncode == 0 else None
    there = have()
    if there is None:
        print("Keys: not checked - `gh` is missing or not signed in (`gh auth login --web`), so nothing was "
              "created or stored. Re-run once it works.")
        print()
        print(f"Your board will live at https://{pages}/")
        return
    missing = [k for k in ("FACTORY_KEY", "TRANSCRIPT_KEY") if k not in there]
    keys = os.path.expanduser(f"~/.{name}.keys")
    if not missing:
        print("Keys: FACTORY_KEY and TRANSCRIPT_KEY are already in GitHub - kept as they are."
              + ("" if os.path.exists(keys) else f" (`plan` on this computer needs them in {keys}: copy that file "
                 "from the computer you set up on.)"))
    else:
        if not os.path.exists(keys):
            old = os.umask(0o077)
            open(keys, "w").write(f"FACTORY_KEY={secrets.token_urlsafe(32)}\nTRANSCRIPT_KEY={secrets.token_urlsafe(32)}\n")
            os.umask(old)
        os.chmod(keys, 0o600)
        vals = dict(l.split("=", 1) for l in open(keys).read().split() if "=" in l)
        stored = []
        for k in missing:
            r = subprocess.run(["gh", "secret", "set", k, "-R", repo], input=vals[k].encode(), capture_output=True)
            stored.append(k if r.returncode == 0 else f"{k} (NOT stored - run `gh auth login --web` and re-run)")
        print(f"Keys saved privately in {keys} (only you can read it) and stored in GitHub: {', '.join(stored)}")
    print("Still to set: OFFER_URL (their affiliate link):  gh secret set OFFER_URL")
    print()
    print("Then: Settings -> Pages -> Deploy from a branch -> main, /docs -> Save")
    print(f"Your board will live at https://{pages}/")


if __name__ == "__main__":
    main()
