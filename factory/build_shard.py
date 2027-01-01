"""Render and check ONE shard of a clip plan (a couple of clips) on this server.

Every gate runs exactly as on the Mac (kt_batch_build in no-queue mode): hook
lint, ending verdict, render, caption sync against the waveform, first/last
seconds - plus the 1080p source gate and word-level edge snapping (run_plans).
Clips that pass are handed to factory/queue.py as an artifact; nothing is
queued from here, so parallel shards never fight over the manifest.

    python factory/build_shard.py <plan> <shard>
"""
import glob, json, os, shutil, sys, time
T0 = time.time()

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.expanduser("~/Kamay"))


def exact_captions():
    """EXACT CAPTION TIMING FOR EVERY MEMBER (31 Dec 2026). kt_align pins each word to the moment it is said, but it needs a
    speech model this factory never installed: captions ran on guesses, up to 1.6 s off. Installed here, on GitHub's
    server only (about 2 minutes, free). If it fails, the clip still renders and the old checks judge it."""
    if os.environ.get("GITHUB_ACTIONS") != "true":
        return
    import importlib.util, subprocess
    try:
        if not (importlib.util.find_spec("torch") and importlib.util.find_spec("torchaudio")):
            subprocess.run([sys.executable, "-m", "pip", "install", "-q", "torch==2.8.0", "torchaudio==2.8.0", "soundfile",
                            "--index-url", "https://download.pytorch.org/whl/cpu", "--extra-index-url",
                            "https://pypi.org/simple"], check=True, timeout=600)
        subprocess.run([sys.executable, "-c", "import torchaudio; torchaudio.pipelines.WAV2VEC2_ASR_BASE_960H.get_model()"],
                       check=True, timeout=300)
        print("captions: exact timing ready", flush=True)
    except Exception as e:
        print(f"captions: exact timing not installed ({type(e).__name__}) - normal timing used", flush=True)


exact_captions()
import run_plans as R  # noqa: E402
from shard import SIZE  # noqa: E402

plan, shard = sys.argv[1], sys.argv[2]
p = json.load(open(os.path.join(R.PLANS, f"{plan}.json")))
key = f"{plan}__s{shard}"
# "v<clip>_<first>" = a TRIAL VARIANT shard (shard.py): VSIZE hook variants of one clip, nothing else.
vshard = shard.startswith("v")
if vshard:
    vclip, vfirst = (int(x) for x in shard[1:].split("_"))
    sub = dict(p, clips=p["clips"][vclip:vclip + 1])
else:
    shard = int(shard)
    sub = dict(p, clips=p["clips"][shard * SIZE:(shard + 1) * SIZE])
json.dump(sub, open(os.path.join(R.PLANS, f"{key}.json"), "w"), indent=1, ensure_ascii=False)

vid = p["source"][:-4]
mp4 = R.fetch_source(vid)
# The renderer reads the episode's transcript from disk, and the lock has to be
# up to date or it refuses to render at all (19 Sept: both stopped every clip).
srt = os.path.join(R.K, "transcripts", f"{vid}.srt")
if not os.path.exists(srt):
    R.sh("gh", "release", "download", "sources", "-R", os.environ.get("GITHUB_REPOSITORY", "andrecruzd10-blip/my-factory"),
         "-p", f"{vid}.srt.enc", "-D", "/tmp", "--clobber")
    for kname in ("TRANSCRIPT_KEY", "FACTORY_KEY"):          # new key first, old transcripts fall back
        if R.sh("openssl", "enc", "-d", "-aes-256-cbc", "-pbkdf2", "-pass", f"env:{kname}",
                "-in", f"/tmp/{vid}.srt.enc", "-out", srt).returncode == 0:
            break
    print("transcript:", os.path.exists(srt), srt)
import kt_lock
import kt_sync_check as _sync
print("locked now published:", kt_lock.sync())
h = R.height(mp4)
out = "/tmp/shard_out"
os.makedirs(out, exist_ok=True)
result = {"plan": plan, "shard": shard, "brand": p["brand"], "source": p["source"],
          "test": bool(p.get("test")), "height": h, "clips": [], "files": [], "variant_shard": vshard}
if p.get("test"):
    os.environ["OPENER_PREVIEW"] = "1"          # a preview build shows the opener before it goes live
if h < 1080:
    print(f"REFUSED: source is {h}p, the gate is 1080p")
else:
    R.fix_edges(key)
    fixed = json.load(open(os.path.join(R.PLANS, f"{key}.json")))["clips"]
    if not vshard:
        R.batch([key], test=True)                   # render + check, never queue here
    bdir = os.path.join(R.K, "POST_TODAY", p["brand"])
    for c in ([] if vshard else fixed):
        hits = [f for f in glob.glob(os.path.join(bdir, f"*_{c['slug']}_*s.mp4")) if "__" not in os.path.basename(f)]
        if not hits:
            continue                                # failed a gate (moved to _failed) or dropped
        # A LOOK THE MEMBER ASKED FOR (30 Dec 2026, Yaren's sync look): the checked clip made again in it, checked again; any
        # doubt keeps it as it is. Never started late: this server has 2 hours, and the checked clips must get out.
        import style_auto
        look = style_auto.wanted(c, p)
        if look and time.time() - T0 > 65 * 60:
            print(f"SYNC LOOK KEPT OFF {os.path.basename(hits[0])}: too little time left on this server", flush=True)
        elif look:
            style_auto.upgrade(hits[0], mp4, c, f"{key}_{c['slug']}", look)
        result["clips"].append(c)
        for f in glob.glob(os.path.join(bdir, os.path.basename(hits[0])[:-4] + "*")):
            shutil.copy(f, out)
            result["files"].append(os.path.basename(f))
# TRIAL REELS (1 Nov 2026, Kamay: "the test of posting 7 clips a day in IG never got delivered").
# Daniel's method: the same clip, ONLY the hook changes, all posted the same day as Instagram
# Trial Reels (non-followers only). The planner gives ONE strong clip a day "trial_hooks"; each is
# rendered here with HOOK_OVERRIDE into its own folder, no story or YouTube cut, and queue.py
# uploads them; run_once.py posts them once the clip itself has posted, then scores them.
# 2 Nov 2026: only a variant shard renders them (see shard.py); queue.py drops variants whose
# clip did not pass.
if h >= 1080 and not p.get("test") and vshard:
    import subprocess as _sp
    from shard import VSIZE
    # kt_render reads the clip from kt_series.json; kt_batch_build fills it on a clip shard
    _sp_path = os.path.join(R.K, "kt_series.json")
    _series = json.load(open(_sp_path))
    _series[key] = {"source": p["source"], "brand": p["brand"], "note": p.get("note", ""),
                    "clips": [{k: c[k] for k in ("slug", "in", "out", "hook", "caption") if k in c} for c in fixed]}
    json.dump(_series, open(_sp_path, "w"), indent=1)
    for c in fixed:
        hooks = (c.get("trial_hooks") or [])[:7]
        for i, hk in list(enumerate(hooks, 1))[vfirst:vfirst + VSIZE]:
            hk = hk if isinstance(hk, list) else [hk]
            vdir = f"/tmp/variants/{c['slug']}/V{i}"
            os.makedirs(vdir, exist_ok=True)
            _vcopy = lambda env: _sp.run([sys.executable, os.path.join(R.K, "kt_render.py"), key, "--apply", "--only", c["slug"]],
                                         cwd=R.K, env=dict(env, HOOK_OVERRIDE="|".join(hk), KT_OUT=vdir, NO_SIDE_CUTS="1"))
            _vcopy(os.environ)
            got = [f for f in glob.glob(os.path.join(vdir, "*.mp4")) if "__" not in os.path.basename(f)]
            got = [f for f in got if _sync.prove(f, _vcopy)]         # its captions are graded too (31 Dec 2026)
            if got:
                name = f"VAR__{p['brand']}__{c['slug']}__V{i}.mp4"
                shutil.copy(got[0], os.path.join(out, name))
                result.setdefault("variants", {}).setdefault(c["slug"], []).append({"file": name, "hook": hk})
        if c.get("trial_hooks"):
            print(f"trial variants for {c['slug']}: {len(result.get('variants', {}).get(c['slug'], []))}")
rep = os.path.join(R.K, "work", "proposals", "BATCH_REPORT.md")
if os.path.exists(rep):
    shutil.copy(rep, os.path.join(out, "report.md"))
json.dump(result, open(os.path.join(out, "result.json"), "w"), indent=1, ensure_ascii=False)
print(f"shard {key}: {len(result['clips'])} of {len(sub['clips'])} clip(s) passed every gate")
