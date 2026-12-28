#!/usr/bin/env python3
"""ONE LIST OF EVERY FACTORY THAT RUNS THE KIT (kit 1.9.3, 28 Dec 2026).

Kamay, 28 Dec 2026: "can we see a list of the people plugged in and using the factory?" GitHub's own
search does not list these factories (they change too often to stay indexed), so each factory signs in
once: its owner's Claude opens one issue on the original kit, titled "Member: <owner>/<repo>". The kit's
daily members check (members.py) reads those issues and each factory's public files and keeps the list
(kit version, last post) in members.json, which Kamay's money app shows. The list is public, like the
factories themselves: it holds the GitHub name and repository, nothing else.

Runs on the member's computer, signed in to GitHub as the member (`gh`). kit_update.py calls it by itself
after an update on the computer, so setup and every existing member's next `plan` or `update` sign in.
    python3 member_register.py         (does nothing if already signed in)
"""
import datetime, json, os, re, subprocess, sys

HERE = os.path.dirname(os.path.abspath(__file__))
MARK = os.path.join(HERE, "my_brand", "member.json")


def sh(*a):
    return subprocess.run(a, cwd=HERE, capture_output=True, text=True)


def main():
    if os.path.exists(MARK) or os.environ.get("GITHUB_ACTIONS"):
        return 0
    kit = json.load(open(os.path.join(HERE, "KIT.json")))
    up = kit.get("upstream") or "kamaycampos/affiliate-factory"
    url = sh("git", "remote", "get-url", "origin").stdout.strip()
    m = re.search(r"github\.com[:/]+([^/]+/[^/.]+?)(?:\.git)?/?$", url)
    if not m or m.group(1).lower() == up.lower():
        return 0
    repo = m.group(1)
    title = f"Member: {repo}"
    have = sh("gh", "issue", "list", "-R", up, "--state", "all", "--search", f'"{title}" in:title',
              "--json", "number,title,url")
    if have.returncode:
        print(f"member sign-in skipped (gh: {have.stderr.strip()[:120]})")
        return 0
    hit = [i for i in json.loads(have.stdout or "[]") if i.get("title", "").lower() == title.lower()]
    if hit:
        link = hit[0]["url"]
    else:
        body = (f"This factory runs the Affiliate Factory kit (version {kit.get('version')}). Signed in by its "
                f"owner's Claude on {datetime.date.today().isoformat()}. The daily members check reads its "
                f"public files for the kit version and the last post.")
        r = sh("gh", "issue", "create", "-R", up, "-t", title, "-b", body)
        if r.returncode:
            print(f"member sign-in skipped (gh: {r.stderr.strip()[:120]})")
            return 0
        link = r.stdout.strip().splitlines()[-1] if r.stdout.strip() else ""
    os.makedirs(os.path.dirname(MARK), exist_ok=True)
    json.dump({"signed_in": datetime.date.today().isoformat(), "repo": repo, "issue": link}, open(MARK, "w"), indent=1)
    sh("git", "add", MARK)
    sh("git", "commit", "-q", "-m", "member sign-in on the kit's members list")
    sh("git", "push", "-q")
    print(f"Signed in on the kit's members list: {repo}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
