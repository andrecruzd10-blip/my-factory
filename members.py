#!/usr/bin/env python3
"""THE MEMBERS LIST (kit 1.9.3, 28 Dec 2026). Original repo only, every day (members.yml).

Reads every "Member: <owner>/<repo>" issue on this kit (member_register.py opens one per factory) and each
factory's public files, and writes members.json + MEMBERS.md: kit version, last post, posts in the last 7
days, clips waiting. Kamay's money app reads members.json. Free: public files and the workflow's own token.
    python3 members.py
"""
import datetime as dt, json, os, re, subprocess, sys, urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
UP = "kamaycampos/affiliate-factory"


def gh_json(*a):
    r = subprocess.run(["gh", *a], capture_output=True, text=True)
    return json.loads(r.stdout or "[]") if r.returncode == 0 else []


def raw(repo, path):
    req = urllib.request.Request(f"https://raw.githubusercontent.com/{repo}/main/{path}",
                                 headers={"User-Agent": "affiliate-factory-members"})
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.loads(r.read().decode("utf-8"))


def one(repo, since, now):
    m = {"repo": repo, "owner": repo.split("/")[0], "url": f"https://github.com/{repo}"}
    try:
        m["kit_version"] = raw(repo, "KIT.json").get("version")
    except Exception as e:
        m["error"] = f"KIT.json not readable ({type(e).__name__})"
        return m
    try:
        clips = raw(repo, "state/manifest.json").get("clips", [])
        posted = sorted(c["posted_at"] for c in clips if c.get("posted_at"))
        m["last_post"] = posted[-1][:16] if posted else None
        m["posts_7d"] = sum(1 for p in posted if p >= since)
        m["waiting"] = sum(1 for c in clips if not c.get("done") and not c.get("posted_at"))
        m["active"] = bool(posted) and posted[-1] >= (now - dt.timedelta(days=3)).strftime("%Y-%m-%dT%H:%M")
    except Exception as e:
        m["posts_note"] = f"no posting record yet ({type(e).__name__})"
        m["active"] = False
    return m


def main():
    issues = gh_json("issue", "list", "-R", UP, "--state", "open", "--limit", "500", "--search", "Member: in:title",
                     "--json", "title,createdAt")
    repos, signed = [], {}
    for i in issues:
        mm = re.match(r"(?i)^member:\s*([\w.-]+/[\w.-]+)\s*$", i.get("title", ""))
        if mm and mm.group(1).lower() not in (r.lower() for r in repos) and mm.group(1).lower() != UP:
            repos.append(mm.group(1)); signed[mm.group(1)] = i.get("createdAt", "")[:10]
    now = dt.datetime.utcnow()
    since = (now - dt.timedelta(days=7)).strftime("%Y-%m-%dT%H:%M")
    newest = json.load(open(os.path.join(HERE, "KIT.json"))).get("version")
    out = []
    for r in sorted(repos, key=str.lower):
        m = one(r, since, now)
        m["signed_in"] = signed[r]
        m["up_to_date"] = m.get("kit_version") == newest
        out.append(m)
    data = {"at": now.strftime("%Y-%m-%d %H:%M UTC"), "kit_version": newest, "count": len(out),
            "active": sum(1 for m in out if m.get("active")), "members": out}
    json.dump(data, open(os.path.join(HERE, "members.json"), "w"), indent=1)
    lines = [f"# Factories running the kit ({len(out)}, {data['active']} posting in the last 3 days)", "",
             f"Read {data['at']}. Newest kit: {newest}. Each factory signs in once (member_register.py).", "",
             "| Factory | Kit | Last post | Posts, 7 days | Waiting |", "|---|---|---|---|---|"]
    for m in out:
        lines.append(f"| [{m['repo']}]({m['url']}) | {m.get('kit_version') or '?'}{'' if m.get('up_to_date') else ' (old)'} | "
                     f"{m.get('last_post') or '-'} | {m.get('posts_7d', '-')} | {m.get('waiting', '-')} |")
    open(os.path.join(HERE, "MEMBERS.md"), "w").write("\n".join(lines) + "\n")
    print("\n".join(lines))
    return 0


if __name__ == "__main__":
    sys.exit(main())
