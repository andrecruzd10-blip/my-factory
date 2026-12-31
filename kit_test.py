#!/usr/bin/env python3
"""THE KIT'S OWN TEST - nothing is released unless this passes (kit 1.9.1, 28 Dec 2026).

Run by kit_sync's workflow before every automatic release, and by hand before any manual one. It works on a
FRESH COPY of the kit (no state, no keys, like a new member's), so it proves what a member receives.
    python3 kit_test.py
"""
import os, shutil, subprocess, sys, tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
FAIL = []


def run(cmd, cwd, timeout=240):
    env = {k: v for k, v in os.environ.items() if k not in ("GHP_KEY", "GROQ_KEY", "GHP_URL", "TRANSCRIPT_KEY")}
    r = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, timeout=timeout, env=env)
    return r.returncode, r.stdout + r.stderr


def check(name, ok, detail=""):
    print(("PASS " if ok else "FAIL ") + name + ("" if ok else f"\n     {detail[-700:]}"))
    if not ok:
        FAIL.append(name)


def main():
    files = subprocess.run(["git", "ls-files", "*.py"], cwd=HERE, capture_output=True, text=True).stdout.split()
    t = tempfile.mkdtemp()
    fresh = os.path.join(t, "my-factory")
    shutil.copytree(HERE, fresh, ignore=shutil.ignore_patterns(".git", "work", "__pycache__"))
    # 1. every Python file compiles
    bad = [f for f in files if run([sys.executable, "-m", "py_compile", f], fresh)[0]]
    check("every Python file compiles", not bad, ", ".join(bad))
    # 2. the engine and pipeline modules import together (a function one file calls exists in the other)
    for mods, path in (("poster, metrics", "engine"), ("kt_hooks, kt_payoff, kt_batch_build", "factory/pipeline")):
        code, out = run([sys.executable, "-c", f"import sys; sys.path[:0]=['{path}','shared']; sys.path.append('factory'); import {mods}"], fresh)
        check(f"imports: {mods}", code == 0 or "SystemExit" in out, out)
    # 3. the free clip picker with no key: a clean stop that says what to do
    code, out = run([sys.executable, "factory/gh_planner.py"], fresh)
    check("free clip picker without a key stops cleanly", code == 0 and "no picker key" in out, out)
    # 4. the planner's first step works on an empty factory
    code, out = run([sys.executable, "factory/queue_gate.py"], fresh)
    check("queue gate on a new factory", code == 0 and out.strip().split()[0] in ("PLAN", "SKIP", "MOVIE"), out)
    # 5. the plan check runs and refuses a known bad hook ("Never miss / 30 people, one week")
    shutil.copy(os.path.join(fresh, "kit_sync", "fixture_plan.json"), os.path.join(fresh, "factory", "plans", "ep_fixture.json"))
    code, out = run([sys.executable, "factory/check_plan.py", "factory/plans/ep_fixture.json"], fresh)
    check("plan check refuses a bad hook", "Traceback" not in out and "ends on 'miss'" in out and "PROBLEMS" in out, out)
    # 5b. the automatic DMs: every silent failure is caught and named (kit 1.9.8)
    for t_ in ("dm/test_dm_reply.py", "dm/test_dm_check.py"):
        code, out = run([sys.executable, t_], fresh)
        check(f"automatic DMs: {t_}", code == 0, out)
    # 5c. Kamay's 2009-2012 shows and their black and white look stay in his own two factories
    check("no old-show vault in the kit", not os.path.exists(os.path.join(fresh, "factory", "vault.py")),
          "factory/vault.py must never ship to members")
    # 6. no live account's name or key leaked into what members receive
    code, out = run(["grep", "-rIl", "-E", "kamaycampos/(kt-machine|wb-factory)|gulyarens|AIza[0-9A-Za-z_-]{30}",
                     "--include=*.py", "."], fresh)
    # the original's own tools name the live accounts on purpose; kt_lock reads KT_LOCK_REPO (set per copy)
    known = {"./engine_sync.py", "./kit_sync.py", "./kit_test.py", "./shared/kt_lock.py"}
    leaks = [l for l in out.split() if l not in known]
    check("no live account's repo or key inside the code", not leaks, " ".join(leaks))
    # 7. the look nobody asked for never appears; asked for without keys, the clip keeps its own look (kit 1.11.0)
    code, out = run([sys.executable, "factory/test_looks.py"], fresh)
    check("looks and clip gates", code == 0, out)
    # 8. the kit's own changes still fit the files it copies whole from the live accounts
    code, out = run(["git", "apply", "-R", "--check", os.path.join(HERE, "kit_sync", "patches", "factory__pipeline__kt_batch_build.py.patch")], HERE)
    check("ending and voice gates are in the build", code == 0, out)
    shutil.rmtree(t, ignore_errors=True)
    print("ALL PASS" if not FAIL else f"{len(FAIL)} FAILED: {', '.join(FAIL)}")
    return 1 if FAIL else 0


if __name__ == "__main__":
    sys.exit(main())
