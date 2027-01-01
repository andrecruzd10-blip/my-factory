"""The stamp style without a person: one clip of an episode -> finished video.
  auto.py EPISODE.mp4 IN OUT "HOOK LINE 1|LINE 2" OUT.mp4 [--shots]      (run in an empty work folder)
Text on screen is his own words, each at the second he says it. Anything doubtful raises Keep: the plain clip stays."""
import json, os, re, subprocess, sys
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(HERE)); AS = os.path.join(ROOT, "factory", "assets")
sys.path.insert(0, HERE)
import edit
SFACE = "https://github.com/kamaycampos/affiliate-factory/releases/download/models/sface.onnx"
STOP = set("a an the and or but so if of to in on at by for with from as is are was were be been being am do does did have has had i you he she it we they me him her them us my your his its our their this that these those there then than who what which when where how why will would can could should may might must not no just very really also because about into up down out over under all any some get got go going gonna say said says know like well yeah okay right now one thing things".split())
# strong = the thing itself; weak = only when nothing better, once per clip
STRONG = [("acorn", "acorns?"), ("match", "matches|matchbook|matchbooks"), ("bank", "banks?|banking|loans?|mortgages?|lenders?"), ("pizza", "pizzas?"), ("house", "house|houses|home|homes|mansions?|real estate|apartment"),
 ("car", "cars?|ferraris?|rolls|royce|lamborghinis?|mercedes|motorcycle|driving"), ("plane", "planes?|jets?|airplanes?|airport"), ("boat", "boats?|yachts?|ships?|ocean"),
 ("phone", "phones?|telephone|cell"), ("book", "books?|bible|library|novel"), ("pen", "pens?|paper|write|writes|writing|wrote|written|notebook|ink"),
 ("target", "goals?|targets?"), ("brain", "brains?|minds?|subconscious|mindset|thoughts?|thinking"), ("bulb", "ideas?|genius|invent\\w*"), ("moon", "dreams?|dreaming|dreamed|sleep"),
 ("phones", "audios?|listen|listening|listened|tapes?|music|songs?|recordings?"), ("key", "secrets?|keys?|unlock"), ("door", "doors?|opportunity|opportunities"),
 ("flame", "angry|anger|fires?|burning|rage"), ("bolt", "energy|power|powerful|electric\\w*|frequency|vibration"), ("trophy", "success|successful|win|winner|winning|won|champion\\w*|champ"),
 ("down", "failure|failures|fail|failed|broke|poor|poverty|bankrupt|lose|losing"), ("chart", "invest\\w*|stocks?|grow|growth|growing|profits?|sales|market"),
 ("shop", "stores?|shops?|restaurants?|franchis\\w*|company|companies|corporation"), ("case", "jobs?|boss|office|business|businesses|career"), ("hat", "magic|magical|magician|tricks?"),
 ("snake", "snakes?"), ("climb", "mountains?|climb|summit"), ("ladder", "ladders?|steps?|levels?"), ("heart", "love|loves|loved|heart|passion|desires?"), ("globe", "world|earth|universe|planet|countries"),
 ("tree", "trees?|seeds?|forest|plants?|roots?"), ("math", "equations?|mathematic\\w*|math|formula|algebra\\w*"), ("meal", "hamburgers?|burgers?|mcdonald'?s|junk food|lunch|dinner"),
 ("dice", "luck|lucky|gambl\\w*|odds"), ("deal", "deals?|contracts?|negotiat\\w*|agreement|partnership"), ("crown", "king|kings|queen|president|leader|leaders"), ("cap", "school|college|university|students?|course|courses|degree|learn|learned|learning"),
 ("gift", "gifts?|presents?|for free"), ("tv", "tv|television|news"), ("mic", "interview\\w*|radio|microphone"),
 ("$", "money|cash|dollars?|bucks|income|wealth|wealthy|rich|richest|richer|millionaires?|billionaires?|millions?|billions?|paid|expensive|afford")]
WEAK = [("clock", "time|hours?|minutes?|days?|years?|morning|tomorrow|today"), ("people", "people|friends?|everybody|everyone|family|men|women|person"), ("eye", "see|look|vision|watch|picture|image"),
 ("talk", "talk|talking|tell|told|words?|speak|conversation"), ("ask", "question|questions|ask|asked|wonder|don't know|want")]
# several drawings for one idea take turns; each clip starts on a different one. Add second versions here.
VARIANTS = {"$": ["coins", "bills", "gold"]}
COMMON = set("people really want because something everything anything nothing thing things going there here kind being doing these those first second even every never always think thought actually probably talking trying didn't doesn't isn't wasn't couldn't wouldn't haven't that's what's there's they're we're you're make makes made take takes give gives need needs come comes start started kevin trudeau little much many more most than then back good great better best life feel happen happened work works still whole same different through around before after while where other another someone somebody tell told asked says called point".split())


class Keep(Exception):
    pass


def sh(*a):
    return subprocess.run(a, check=True)


def faces(path):
    import cv2
    det = cv2.FaceDetectorYN_create(os.path.join(AS, "yunet.onnx"), "", (960, 540), .6, .3, 5000)
    rec = cv2.FaceRecognizerSF_create(edit.model("sface.onnx", SFACE), "")
    r = np.load(os.path.join(AS, "kevin_face_refs.npy")); r = r / np.linalg.norm(r, axis=1, keepdims=True); c = r.mean(0); c /= np.linalg.norm(c)
    v = cv2.VideoCapture(path); fps = v.get(5); W, H = v.get(3), v.get(4); step = max(1, round(fps / 4)); out = []; n = -1
    while v.grab():
        n += 1
        if n % step: continue
        im = cv2.resize(v.retrieve()[1], (960, 540), interpolation=cv2.INTER_AREA); fs = []
        for f in (lambda d: d if d is not None else [])(det.detect(im)[1]):
            if f[2] < 30: continue
            e = rec.feature(rec.alignCrop(im, f)).flatten(); e /= np.linalg.norm(e) + 1e-9
            fs.append([(f[0] + f[2] / 2) * W / 960, (f[1] + f[3] / 2) * H / 540, f[3] * H / 540, float(e @ c)])
        out.append((n / fps, fs, cv2.resize(cv2.cvtColor(im, cv2.COLOR_BGR2GRAY), (64, 36), interpolation=cv2.INTER_AREA).astype("f4")))
    return out, W, H


def place(seen, W, H, a, b):
    """How to show Kevin for these seconds: ("cut", crop, dx) = cut out; ("win", crop, 0) = the footage in a stamp; or (None, why)."""
    ss = [q for q in seen if a - .1 <= q[0] <= b + .1]
    if len(ss) < 3: return None, "too short"
    jump = max([np.abs(p[2] - q[2]).mean() for p, q in zip(ss, ss[1:])])
    ks = [max(q[1], key=lambda f: f[3]) for q in ss if q[1]]
    if len(ks) < .6 * len(ss): return None, f"face in {len(ks)}/{len(ss)}"
    sim = float(np.mean([k[3] for k in ks]))
    if sim < .22: return None, f"not him {sim:.2f}"
    two = any(f[3] < .15 and f[2] > .6 * max(q[1], key=lambda f: f[3])[2] for q in ss for f in q[1] if len(q[1]) > 1)      # a second big face
    cx, cy, h = (float(np.median([k[i] for k in ks])) for i in range(3))
    move = float(np.ptp([k[0] for k in ks])) / h
    if h < .05 * H or move > 2.2: return None, f"small or moving {h / H:.2f} {move:.1f}"
    top = min(k[1] - .78 * k[2] for k in ks) < 0
    if jump > 22 or two or move > 1.5 or top or h < .07 * H or len(ks) < .8 * len(ss):
        q = int(min(H, max(2.6 * h, 360))) // 2 * 2
        return "win", [round(min(max(0, cx - q / 2), W - q)), round(min(max(0, cy - .46 * q), H - q)), q, q], 0, f"jump {jump:.0f} two {two} move {move:.1f} top {top} seen {len(ks)}/{len(ss)}"
    ch = min(H, max(h / .36, 2.05 * h)); cw = ch * 1340 / 1080
    if cw > W: cw = W; ch = cw * 1080 / 1340
    y = min(max(0, cy - .42 * ch), H - ch); X = min(max(0, cx - cw / 2), W - cw)
    return "cut", [round(X), round(y), int(cw) // 2 * 2, int(ch) // 2 * 2], round((X + cw / 2 - cx) / cw * 1340 * 1.06)


DANG = set("a an the and or but so if of to in on at by for with from as is are was were be my your his our their this that i you he she we they who which when because very not don't can't can will would i'm you're it's he's we're they're i've you've".split())


def pieces(w):
    """Short phrases: first his own pauses and punctuation, then long ones cut in even parts, never on a dangling little word."""
    low = lambda t: t.lower().replace("\u2019", "'").strip(",.;:?!")
    seg, cur = [], []
    for i, (t, s) in enumerate(w):
        cur.append([t, s]); nx = w[i + 1] if i + 1 < len(w) else None
        gap = nx and nx[1] - s > .55 + .06 * len(t)
        if not nx or re.search(r"[.?!]$", t) or (gap and low(t) not in DANG) or (re.search(r"[,;:]$", t) and len(cur) >= 3): seg.append(cur); cur = []
    out = []
    ch = lambda c: sum(len(q[0]) + 1 for q in c)
    for c in seg:
        if out and len(c) <= 2 and ch(out[-1]) + ch(c) < 36 and not re.search(r"[.?!]$", out[-1][-1][0]): out[-1] += c; continue
        n = max(1, -(-ch(c) // 34), -(-len(c) // 8), round((c[-1][1] - c[0][1]) / 2.6))
        while n > 1 and len(c) >= 3 * n - 1 and len(c) > 3:
            want = ch(c) / n
            cost = lambda k: abs(ch(c[:k]) - want) + (14 if low(c[k - 1][0]) in DANG else 0) + (40 if k < 2 or len(c) - k < 2 else 0)
            k = min(range(1, len(c)), key=cost); out.append(c[:k]); c = c[k:]; n -= 1
        out.append(c)
    return out


def drawing(txt, table):
    best = None
    for name, rx in table:
        for m in re.finditer(r"\b(?:" + rx + r")\b", txt, re.I):
            if best is None or m.start() > best[1]: best = (name, m.start(), m.group(0))
    return best


def layout(c, hit):
    """small words / BIG words / small words, in his order."""
    clean = lambda t: re.sub(r"[^a-z0-9$%']", "", t.lower())
    def val(i):
        t = clean(c[i][0])
        return (3 if hit and t in hit.lower().split() else 0) + (0 if t in STOP else 1 + min(len(t), 9) / 9) + (1.2 if re.search(r"\d", t) else 0)
    k = max(range(len(c)), key=lambda i: (val(i), i)); a = b = k
    L = lambda a, b: sum(len(w[0]) + 1 for w in c[a:b + 1]) - 1
    while True:
        g = [(val(i), i) for i in (a - 1, b + 1) if 0 <= i < len(c) and L(min(a, i), max(b, i)) <= 13]
        g = [q for q in g if q[0] > 0 or L(min(a, q[1]), max(b, q[1])) <= 10]
        if not g: break
        i = max(g)[1]; a, b = min(a, i), max(b, i)
    def small(ws):
        o = []
        for w in ws:
            if o and sum(len(q[0]) + 1 for q in o[-1]) + len(w[0]) <= 22: o[-1].append(w)
            else: o.append([w])
        return [{"w": [[t, s] for t, s in q]} for q in o]
    return small(c[:a]) + [{"big": 1, "w": [[t, s, 1] for t, s in c[a:b + 1]]}] + small(c[b + 1:])


def film(hook):
    import soundfile as sf
    if len(hook) == 1 and len(hook[0].split()) > 2:            # one long line would be tiny: two even ones
        q = hook[0].split(); k = min(range(1, len(q)), key=lambda k: abs(len(" ".join(q[:k])) - len(" ".join(q[k:])))); hook = [" ".join(q[:k]), " ".join(q[k:])]
    hook = [h[0].upper() + h[1:] if not i else h for i, h in enumerate(hook)]
    w = json.load(open("words.json")); w = [[re.sub("'", "\u2019", t), s] for t, s in w if re.search(r"[A-Za-z0-9]", t)]
    if len(w) < 40: raise Keep("too few words heard")
    au, sr = sf.read("raw16.wav"); end = len(au) / sr
    rms = lambda a, b: float(np.sqrt(np.mean(au[int(a * sr):max(int(a * sr) + 1, int(b * sr))] ** 2)))
    loud = np.percentile([rms(i / 10, i / 10 + .1) for i in range(int(end * 10))], 75)
    wl = lambda t: .16 + .055 * len(t)
    last = min(end, w[-1][1] + wl(w[-1][0]) + .35); keep = []; a = max(0, w[0][1] - .1)
    for (t, s), (_, n) in zip(w, w[1:]):
        x, y = s + wl(t) + .12, n - .12
        while x < y and rms(x, x + .05) > .12 * loud: x += .05
        if y - x > .35 and rms(x, y) < .12 * loud: keep.append([round(a, 2), round(x + .1, 2)]); a = y
    keep.append([round(a, 2), round(last, 2)])
    seen, W, H = faces("raw.mp4")
    P = [{"w": c, "a": c[0][1] - .08} for c in pieces(w)]
    for p, n in zip(P, P[1:] + [None]): p["b"] = n["a"] if n else last
    P[0]["a"] = keep[0][0]
    T = lambda s: sum(max(0, min(s, b) - a) for a, b in keep)
    used, out, sfx, i, nk, bgk = {}, [], [], 0, 0, 0
    turn = {k: sum(map(ord, "".join(hook))) % len(v) for k, v in VARIANTS.items()}
    while i < len(P):
        group = [P[i]]; j = i + 1; t0 = T(P[i]["a"]); first = not out
        txt = lambda g: " ".join(q[0] for p in g for q in p["w"]).replace("\u2019", "'")
        d = None
        for tb in (STRONG, WEAK):
            d = d or drawing(txt(group), [q for q in tb if t0 - used.get(q[0], -99) > (14 if tb is STRONG else 999)])
        lim = 2.3 if first else 3.9
        while j < len(P) and (T(P[j - 1]["b"]) - t0 < (1.5 if not first else 2.0) or (T(P[j]["b"]) - t0 <= lim and not drawing(txt([P[j]]), STRONG))):
            group.append(P[j]); j += 1
        a, b = group[0]["a"], group[-1]["b"]; kv = place(seen, W, H, a, b)
        why = kv[-1] if kv[0] != "cut" else ""; win = kv[0] == "win"; kv = kv[1:] if kv[0] else None
        if why: print(f"  {a:.1f}-{b:.1f} {'window' if win else 'no Kevin'}: {why}")
        draws = 0
        for q in reversed(out):
            if q["kind"] == "kevin": break
            draws += 1
        if kv and (first or draws >= 2 or not d): kind = "kevin"
        elif d and not first: kind = "draw"
        else: kind = "type"
        if kind == "kevin" and len(out) > 1 and out[-1]["kind"] == out[-2]["kind"] == "kevin": kind = "draw" if d else "type"
        s = {"kind": kind, "a": round(a, 3), "b": round(b, 3), "text": [{"a": round(p["a"], 3), "lines": layout(p["w"], d[2] if d else None)} for p in group]}
        if kind == "kevin":
            s["win"] = win; s["crop"] = kv[0]; s["dx"] = max(-230, min(230, kv[1])); s["bg"] = ["gold", "cream"][nk % 2]; nk += 1
        elif kind == "draw":
            used[d[0]] = t0; n = d[0]
            if n in VARIANTS: turn[n] += 1; n = VARIANTS[n][(turn[n] - 1) % len(VARIANTS[n])]
            s["draw"] = n; s["bg"] = ["navy", "cream"][bgk % 2]; bgk += 1; s["rot"] = [-.03, .03][bgk % 2]; s["paper"] = ["#F3D27E", "#CFE0E6", "#F3EAD5"][bgk % 3]
            sfx.append([round(a, 2), "stamp" if s["bg"] == "navy" else "whoosh"])
        else:
            s["bg"] = "navy" if not out or out[-1]["bg"] != "navy" else "cream"
        if kind != "draw" and out: sfx.append([round(a, 2), "whoosh"])
        if first: s["hook"] = hook; s["text"] = [t for t in s["text"] if T(t["a"]) - t0 > 2.2]
        out.append(s); i = j
    kev = [s for s in out if s["kind"] == "kevin"]
    # for the monthly drawing task: his words that no drawing stands for yet, and which drawings were used
    every = "|".join(r for t in (STRONG, WEAK) for _, r in t); miss = {}
    for t, _ in w:
        q = re.sub(r"[^a-z']", "", t.lower().replace("\u2019", "'"))
        if len(q) > 3 and q not in STOP and q not in COMMON and not re.fullmatch("(?:" + every + ")", q): miss[q] = miss.get(q, 0) + 1
    json.dump({"miss": miss, "used": [s["draw"] for s in out if "draw" in s]}, open("wanted.json", "w"))
    share = sum(T(s["b"]) - T(s["a"]) for s in kev) / T(last)
    print("scenes:", " ".join(f"{s['kind'][0]}{':' + s['draw'] if 'draw' in s else ''}@{s['a']:.1f}" for s in out)); print(f"Kevin {share:.0%}, {T(last):.1f}s, {len(w)} words, {end - T(last):.1f}s of pauses out")
    if share < .12: raise Keep(f"Kevin is clear on camera only {share:.0%} of the time")
    if not 20 <= T(last) <= 170: raise Keep(f"{T(last):.0f}s long")
    shown = sum(len(l["w"]) for s in out for t in s["text"] for l in t["lines"])
    A = {"keep": keep, "kevin": [[s["a"], s["b"]] for s in kev], "crops": [s["crop"] for s in kev], "solid": [s["win"] for s in kev], "scenes": out, "sfx": sfx}
    open("scenes.js", "w").write("const AUTO=" + json.dumps(A, ensure_ascii=False) + ";\n" + open(os.path.join(HERE, "auto.js")).read())
    return out


def make(src, a, b, hook, dst, shots=False):
    sh("ffmpeg", "-v", "error", "-y", "-nostdin", "-ss", f"{a:.3f}", "-i", src, "-t", f"{b - a:.3f}", "-c:v", "libx264", "-crf", "15", "-preset", "veryfast", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "256k", "raw.mp4")
    edit.CRF = "21"; edit.words(); sc = film([h for h in hook.split("|") if h]); edit.matte([])
    edit.shots([s["b"] - .15 for s in sc])
    if shots: return
    edit.render(dst)
    d = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", dst], capture_output=True, text=True).stdout)
    if d < 18 or os.path.getsize(dst) > 115e6: raise Keep(f"finished file looks wrong: {d:.0f}s")


if __name__ == "__main__":
    v = [x for x in sys.argv[1:] if x != "--shots"]
    make(v[0], float(v[1]), float(v[2]), v[3], v[4], "--shots" in sys.argv)
