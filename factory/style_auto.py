#!/usr/bin/env python3
"""THE SYNC LOOK, BY ITSELF (Yaren, 30 Dec 2026: "Yes, use it"). A clip that passed every gate in the old look is made
again in the sync look (style_sync.py), checked again, and only then takes the old one's place. Anything that goes wrong
keeps the old, already checked clip: a style never costs a post.

Who does what: the AI (the planner's free Gemini key) only gives WORD NUMBERS, which words are large and what each shot
should show. The words on screen are written by code from what he really says. Shots come from Pixabay (free for
commercial use, no credit: pixabay.com/service/license-summary). The AI looks at every shot twice, first the search
results, then the exact seconds used; brands, logos, writing, cartoons and anything not literally what he says are
refused and Kevin stays on screen instead.

OFF unless the member asks. Three ways, smallest first: "look": "sync" on one clip of a plan; the same line on a whole plan;
my_brand/sync_look.json {"live": true} for every new clip. "look": "off" keeps one clip out. "sync" is a RECIPE's name
(factory/looks/, my_brand/looks/); a list of names in the switch takes turns.

    python factory/style_auto.py <episode.mp4> <in> <out> <out.mp4> "HOOK LINE 1|LINE 2"      # by hand
"""
import base64, glob, hashlib, json, os, re, shutil, subprocess, sys, time, urllib.error, urllib.parse, urllib.request
HERE = os.path.dirname(os.path.abspath(__file__)); K = os.path.expanduser("~/Kamay")
sys.path = [x for x in sys.path if os.path.abspath(x or ".") != HERE]      # factory/queue.py hides Python's own queue
_q = sys.modules.get("queue")
if _q is not None and os.path.dirname(os.path.abspath(getattr(_q, "__file__", "") or "")) == HERE:
    del sys.modules["queue"]
import queue  # noqa: E402,F401  the real one, kept
sys.path.insert(0, K); sys.path.append(HERE)               # style_sync; at the end, so nothing here hides a real module
FF = os.path.join(K, "bin", "ffmpeg")
UA = "Mozilla/5.0 (Macintosh; Intel Mac OS X 14_0) kt-editor/1.0"
MAX_WORDS, MIN_SHOT, MIN_SHOTS = 9, 1.0, 3
AI_URL = "https://generativelanguage.googleapis.com/v1beta/openai/chat/completions"        # the picker's own default (gh_planner.yml)
AI = lambda: os.environ.get("GHP_URL") or AI_URL
SEEK = os.path.expanduser("~/.cache/footage_search")       # Pixabay's rule: a search is remembered for 24 hours
STYLE = {"script": "s", "serif": "S", "heavy": "H"}


class Keep(Exception):
    """The old look stays, and why."""


def wanted(clip, plan):
    """The recipe this clip is asked to have, or None: nobody gets a new look they did not ask for."""
    look = clip.get("look") or plan.get("look")
    if not look:
        try:
            s = json.load(open(os.path.join(HERE, "..", "my_brand", "sync_look.json")))
            look = (s.get("recipe") or "sync") if s.get("live") is True else None
        except (OSError, ValueError, AttributeError):
            return None
    if isinstance(look, list):
        look = look[sum(map(ord, str(clip.get("slug")))) % len(look)] if look else None
    return None if not look or str(look).lower() in ("off", "none", "standard") else str(look)


# ---- the AI: the picker's free key. A busy model is left at once for the next one; nobody waits minutes for it ----
LIGHT = re.compile(r"lite|gemma")                          # small models with a daily allowance of their own
_AI = {"models": None, "out": set(), "calls": 0}
CLOCK = [time.time()]; LIMIT = 15 * 60                     # seconds one clip may spend on words and footage


def models():
    """Full flash models, newest first, then the light ones."""
    if _AI["models"] is None:
        try:
            q = urllib.request.Request(AI().rsplit("/chat/", 1)[0] + "/models", headers={"Authorization": "Bearer " + os.environ["GHP_KEY"], "User-Agent": UA})
            ids = [m["id"].split("/")[-1] for m in json.load(urllib.request.urlopen(q, timeout=60)).get("data", [])]
        except Exception as e:
            print(f"    AI model list failed ({type(e).__name__})"); ids = []
        ids = [i for i in ids if re.search(r"flash|gemma-[4-9]", i) and not re.search(r"image|tts|audio|live|native|exp|thinking|latest|omni|robot|gemini-[12]\.", i)]
        ver = lambda i: float((re.findall(r"\d+(?:\.\d+)?", i) or ["0"])[0])
        _AI["models"] = sorted(ids, key=lambda i: (not LIGHT.search(i), "lite" in i, ver(i), "31b" in i), reverse=True)[:12] or ["gemini-flash-latest"]
        print("    AI models:", ", ".join(_AI["models"]), flush=True)
    return _AI["models"]


def ask(text, images=(), light=False):
    """light = work a small model does well: the few daily calls of the big ones stay for the words and the last check."""
    if not os.environ.get("GHP_KEY"):
        raise Keep("no AI key on this server")
    body = [{"type": "text", "text": text}] + [{"type": "image_url", "image_url": {"url": "data:image/jpeg;base64," + base64.b64encode(b).decode()}} for b in images]
    for turn in range(5):
        for m in sorted(models(), key=lambda m: bool(LIGHT.search(m)) != light):
            if m in _AI["out"]:
                continue
            if time.time() - CLOCK[0] > LIMIT + 240:
                raise Keep("the AI took too long")
            pay = {"model": m, "messages": [{"role": "user", "content": body if images else text}], "temperature": 0.4, "max_tokens": 16384,
                   "response_format": {"type": "json_object"}, "reasoning_effort": "low"}
            _AI["calls"] += 1; t0 = time.time()
            try:
                q = urllib.request.Request(AI(), json.dumps(pay).encode(), {"Authorization": "Bearer " + os.environ["GHP_KEY"], "Content-Type": "application/json", "User-Agent": UA})
                x = json.load(urllib.request.urlopen(q, timeout=150))["choices"][0]["message"].get("content") or ""
                x = re.sub(r"(?s)<thought>.*?</thought>", "", x); j = json.loads(x[x.index("{"):x.rindex("}") + 1])
                if isinstance(j, dict) and j:
                    print(f"    AI {m} answered in {time.time() - t0:.0f}s", flush=True); return j
                why = "empty answer"
            except urllib.error.HTTPError as e:
                msg = e.read().decode(errors="replace")[:3000]; why = f"HTTP {e.code}"
                if e.code in (400, 401, 403, 404) or (e.code == 429 and re.search(r"PerDay|per day|limit: 0", msg)):
                    _AI["out"].add(m); why += " - not used again today"
            except (OSError, ValueError, KeyError, IndexError) as e:
                why = type(e).__name__
            print(f"    AI {m}: {why} after {time.time() - t0:.0f}s", flush=True)
        if all(m in _AI["out"] for m in models()):
            break
        time.sleep(20)
    raise Keep("the AI gave no usable answer (busy or out for today)")


# ---- his words and his face ----
def heard(src, a, b, key, fix):
    import kt_words, vsc_v2_time, kt_align
    ws = kt_words.words_for(src, a, b, "SYNC/" + key)
    ws = kt_align.align(src, a, b, vsc_v2_time.anchor_words(src, a, b, ws))
    low = {k.lower(): v for k, v in (fix or {}).items()}
    ws = [(float(x), float(y), low.get(w.lower().strip(), w).strip()) for x, y, w in ws]
    return [w for w in ws if re.search(r"[A-Za-z0-9]", w[2])]


def faces(cut, secs):
    """[(t, [(cx, cy, width, is Kevin)])] twice a second; all as fractions of the picture."""
    import cv2, numpy as np
    det = cv2.FaceDetectorYN_create(os.path.join(K, "bin", "yunet.onnx"), "", (960, 540), 0.6, 0.3, 5000)
    rec = cv2.FaceRecognizerSF_create(os.path.join(K, "bin", "sface.onnx"), "")
    r = np.load(os.path.join(K, "bin", "kevin_face_refs.npy")); r = r / np.linalg.norm(r, axis=1, keepdims=True); c = r.mean(0); c /= np.linalg.norm(c)
    p = subprocess.run([FF, "-nostdin", "-loglevel", "error", "-t", f"{secs:.2f}", "-i", cut, "-an", "-vf", "fps=2,scale=960:540", "-f", "rawvideo", "-pix_fmt", "bgr24", "-"], capture_output=True).stdout
    out, n, small = [], 960 * 540 * 3, []
    for i in range(len(p) // n):
        im = np.frombuffer(p[i * n:(i + 1) * n], np.uint8).reshape(540, 960, 3)
        _, found = det.detect(im); fs = []
        for f in (found if found is not None else []):
            if f[2] / 960 < 0.035:
                continue
            e = rec.feature(rec.alignCrop(im, f)).flatten(); e = e / (np.linalg.norm(e) + 1e-9)
            fs.append(((f[0] + f[2] / 2) / 960, (f[1] + f[3] / 2) / 540, f[2] / 960, float(e @ c)))
        out.append((i / 2 + .25, fs)); small.append(cv2.resize(cv2.cvtColor(im, cv2.COLOR_BGR2GRAY), (64, 36), interpolation=cv2.INTER_AREA).astype("f4"))
    return still_there(out, small)


def still_there(out, small):
    """HE TURNED HIS HEAD, HE IS NOT GONE (Yaren, 31 Dec 2026): his face is not found, but it is the same camera picture as up to
    5 s away where it was. His place is added; another face in the picture stays, so words never cover that one either."""
    import numpy as np
    his = [i for i, (_t, fs) in enumerate(out) if any(f[3] >= .3 for f in fs)]; new = list(out)
    for i, (t, fs) in enumerate(out):
        near = [] if any(f[3] >= .22 for f in fs) else [(float(np.abs(small[i] - small[j]).mean()), j) for j in his if abs(i - j) <= 10]
        if near and min(near)[0] < 10:
            me = max(out[min(near)[1]][1], key=lambda f: f[3])
            new[i] = (t, [f for f in fs if abs(f[0] - me[0]) > .1] + [me])
    return new


def him(seen, t0, t1):
    """Kevin's place in these seconds (cx, cy, width) if he is there all the time and stays put, else None."""
    ss = [fs for t, fs in seen if t0 - .3 <= t <= t1 + .3]
    ks = [max(fs, key=lambda f: f[3] + f[2]) for fs in ss if fs]
    if not ks or len(ks) < .75 * len(ss):
        return None
    if sum(k[3] for k in ks) / len(ks) < .22:                       # a face, but not his
        return None
    xs = sorted(k[0] for k in ks)
    if xs[-1] - xs[0] > .13 or max(k[2] for k in ks) > 1.6 * min(k[2] for k in ks):      # the episode cuts inside
        return None
    m = len(ks) // 2
    return xs[m], sorted(k[1] for k in ks)[m], sorted(k[2] for k in ks)[m]


def wide(seen, t0, t1):
    """The whole picture, words low, for seconds where he is there all the time but he or the camera moves."""
    ss = [fs for t, fs in seen if t0 - .3 <= t <= t1 + .3]
    ks = [max(fs, key=lambda f: f[3] + f[2]) for fs in ss if fs]
    if not ks or len(ks) < len(ss) or min(k[3] for k in ks) < .15 or sum(k[3] for k in ks) / len(ks) < .25:
        return None
    cs = [crop(k[:3], "KC") for k in ks]
    return [10, 0, 1900] if all(cs) and max(k[1] + k[2] * 1.33 for k in ks) < .72 else None


def crop(face, side):
    """The window on the 1920x1080 picture with room for words on that side of his face, or None."""
    cx, cy, fw = face[0] * 1920, face[1] * 1080, face[2] * 1920
    if side == "KC":
        w = 1500 if fw < 330 else 1900; h = w * 608 / 1080
        x = min(max(0, cx - w / 2), 1920 - w); y = min(max(0, cy - h * .32), 1080 - h)
        return [round(x), round(y), w] if (cy + fw * .75 - y) / h < .70 else None
    for w in (1600, 1450, 1300, 1160, 1080):
        x = min(max(0, cx - w * (.72 if side == "K1" else .28)), 1920 - w); f, r = (cx - x) / w, .62 * fw / w
        if (f - r > .50) if side == "K1" else (f + r < .50):
            h = w * 608 / 1080
            return [round(x), round(min(max(0, cy - h * .42), 1080 - h)), w]
    return None


# ---- what is on screen when ----
RULES = """You are the editor of a short vertical video. Kevin Trudeau speaks; there is no music. Every word appears on
screen the moment he says it, and the picture cuts to the very thing he names.

His words, numbered:
%s

The headline above the picture is already: %s

Return JSON: {"phrases":[{"a":first word number,"b":last word number,"big":[word numbers],"style":"script|serif|heavy",
"color":"none|gold|red","strike":false,"shot":"kevin" or a shot name}],
"shots":{"s1":{"show":"the thing or action alone, 2 to 6 plain words","q":["search words","other search words"]}},
"misheard":[{"i":word number,"word":"what he must have said"}]}
"misheard": his words come from speech to text. List a word only when it makes no sense there and one that sounds nearly the same does.

PHRASES cover every word once, in order. 2 to 7 words each, one breath, never across the end of a sentence.
"big": 1 or 2 neighbouring words that carry the phrase (a noun, a verb, a number), never "the", "and", "of", "is". Some
phrases may have none. script = feeling or a person, serif = things and places, heavy = numbers, brands, hard facts. Mix them.
gold = money, wealth, winning. red = loss, fear, a mistake. Most are "none". strike = only for something he rejects.
SHOTS: LITERAL. If he says he was playing golf, a man hits a golf ball. If he says a restaurant, a restaurant. Show the
thing, person, place or action he is naming in those very words, something a camera can film. Never a symbol, a mood or a
guess: when he explains an idea nobody could film, use "kevin". A shot starts exactly at the phrase that names the thing
and may stay for the next phrase if it still fits. The first phrase and the last phrase are "kevin". EVERY thing, place or action he
names that can be filmed gets its own shot, also in a quick list ("a car", "a boat", "a piece of art"): miss none. At most 14 shots,
spread over the clip; usually %s percent of the phrases. The same thing named twice uses the same "show" and "q". "show" names only what he names ("a man hits a golf ball", "a television in a living
room"), with no extra colours, materials, light or mood: every extra detail makes it impossible to find. "q": three different
searches of 1 to 3 plain words for a stock video site ("golf swing", "golfer", "golf course"). No brand names, no famous people, no writing on screen, nothing medical or violent.%s"""


def bigs(p, words, t):
    a, b = p["a"], p["b"]; g = sorted({int(x) for x in p.get("big") or [] if str(x).isdigit() and a <= int(x) <= b})
    g = [i for i in g if len(re.sub(r"\W", "", t[i])) > 2 or re.search(r"\d", t[i])]
    if len(g) > 1 and g[1] != g[0] + 1:
        g = g[:1]
    g = g[:2]
    if len(g) == 2 and len(t[g[0]] + t[g[1]]) > 15:
        g = [max(g, key=lambda i: len(t[i]))]
    return g


def tidy(r, words):
    """The AI's phrases made whole: every word once, no phrase over a sentence end, none too long."""
    n = len(words); t = [w[2] for w in words]; ends = lambda i: bool(re.search(r"[.!?][\"')]*$", t[i]))
    raw = []
    for p in r.get("phrases") or []:
        try:
            raw.append(dict(p, a=int(p["a"]), b=int(p["b"])))
        except (KeyError, TypeError, ValueError):
            pass
    raw.sort(key=lambda p: p["a"]); at = 0; ps = []
    for i, p in enumerate(raw):
        nxt = raw[i + 1]["a"] if i + 1 < len(raw) else n
        a, b = at, min(n, max(at, nxt)) - 1
        if b >= a:
            ps.append(dict(p, a=a, b=b)); at = b + 1
    if not ps or at < n or len(ps) < n / 12:
        raise Keep("the AI's phrases do not cover his words")
    out = []
    for p in ps:
        a = p["a"]
        for i in range(a, p["b"] + 1):
            last = i == p["b"]
            gap = not last and words[i + 1][0] - words[i][1] > .9
            if last or ends(i) or gap or i - a + 1 >= MAX_WORDS:
                out.append(dict(p, a=a, b=i)); a = i + 1
    # a lone small word joins its neighbour inside the same sentence
    i = 1
    while i < len(out):
        p, q = out[i - 1], out[i]
        if q["a"] == q["b"] and not ends(p["b"]) and p["b"] - p["a"] + 2 <= MAX_WORDS and len(t[q["a"]]) < 6:
            p["b"] = q["b"]; out.pop(i)
        else:
            i += 1
    for p in out:
        p["big"] = bigs(p, words, t); p["t0"] = max(0, words[p["a"]][0] - .05)
        p["shot"] = str(p.get("shot") or "kevin")
    for p, q in zip(out, out[1:] + [None]):
        p["t1"] = q["t0"] if q else words[-1][1] + 2.2
    return out


def tokens(p, t):
    """One phrase in style_sync's own spelling; large words get a line of their own."""
    st = STYLE.get(str(p.get("style")).lower(), "S"); c = {"gold": "g", "red": "r"}.get(str(p.get("color")).lower(), "")
    x = "-" if p.get("strike") is True else ""; lines, cur = [], []
    if st == "s" and any(re.search(r"\d", t[i]) for i in p["big"]):
        st = "H"
    small = lambda ws: [" ".join("b:" + w for w in ws[k:k + 4]) for k in range(0, len(ws), 4)] if len(ws) != 5 else [" ".join("b:" + w for w in ws[:3]), " ".join("b:" + w for w in ws[3:])]
    for i in range(p["a"], p["b"] + 1):
        if i in p["big"]:
            if cur:
                lines += small(cur); cur = []
            tok = f"{st}{c}{x}:{t[i]}"
            if i - 1 in p["big"]:
                lines[-1] += " " + tok
            else:
                lines.append(tok)
        else:
            cur.append(t[i])
    return " / ".join(lines + (small(cur) if cur else []))


# ---- the footage ----
def pixabay(q, need):
    """Real filmed, wide, sharp and long enough; the search itself is safe-search."""
    ask_ = {"q": q[:90].lower().strip(), "per_page": 30, "safesearch": "true", "video_type": "film"}
    kept = os.path.join(SEEK, hashlib.sha1(json.dumps(ask_).encode()).hexdigest() + ".json"); hits = None
    try:
        if time.time() - os.path.getmtime(kept) < 86400:
            hits = json.load(open(kept))
    except (OSError, ValueError):
        pass
    u = "https://pixabay.com/api/videos/?" + urllib.parse.urlencode(dict(ask_, key=os.environ["PIXABAY_KEY"]))
    for go in range(3) if hits is None else ():
        try:
            hits = json.load(urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": UA}), timeout=30)).get("hits", [])
            os.makedirs(SEEK, exist_ok=True); json.dump(hits, open(kept + ".part", "w")); os.replace(kept + ".part", kept)
            time.sleep(1); break                                     # at most 100 searches a minute, all servers together
        except urllib.error.HTTPError as e:                          # never print the address: the key is in it
            print(f"    search '{q}' failed (HTTP {e.code})")
            if e.code != 429 or go == 2:
                return []
            time.sleep(min(60, int(e.headers.get("X-RateLimit-Reset") or 30) + 1))
        except Exception as e:
            print(f"    search '{q}' failed ({type(e).__name__})"); return []
    out = []
    for h in hits:
        vs = [v for v in h["videos"].values() if v.get("url") and v["width"] >= 1600 and v["width"] > v["height"]]
        if vs and (h.get("duration") or 0) >= need + .8 and not h.get("isAiGenerated") and not re.search(r"\bai\b|ai.generated|animation|3d|render|cartoon|green.?screen|chroma|blue.?screen|mock.?up", h.get("tags", ""), re.I):
            v = min(vs, key=lambda v: v["width"]); th = (h["videos"].get("medium") or v).get("thumbnail") or v.get("thumbnail")
            if th:
                out.append({"id": h["id"], "url": v["url"], "thumb": th, "secs": h["duration"], "page": h.get("pageURL"), "tags": h.get("tags", "")})
    return out


def get(url, dst=None):
    b = urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": UA}), timeout=180).read()
    if dst:
        open(dst + ".part", "wb").write(b); os.replace(dst + ".part", dst)
    return b


def sheet(ims, labels, w=400):
    from io import BytesIO
    from PIL import Image, ImageDraw, ImageFont
    f = ImageFont.truetype(os.path.join(HERE, "assets", "sync_heavy.ttf"), 26); h = w * 9 // 16
    S = Image.new("RGB", (w * len(ims), h + 34), "white"); d = ImageDraw.Draw(S)
    for i, (im, l) in enumerate(zip(ims, labels)):
        S.paste(im.convert("RGB").resize((w, h)), (i * w, 34)); d.text((i * w + 8, 2), l, font=f, fill="black")
    b = BytesIO(); S.save(b, "JPEG", quality=84); return b.getvalue()


STRICT = ("Refuse: any readable brand name, logo, watermark or writing, also small on a watch, car, shirt, screen or sign; a famous person; cartoons, 3D or computer-made pictures; an empty green or blue screen (a television, phone or wall left blank for editing); "
          "nudity, violence, needles, pills; a child as the main subject; anything that shows something else, or only hints at it.")


def green(im):
    """True when a part of the picture is the plain bright green left for editors to fill (a television showing nothing but green). Leaves and grass are never that pure."""
    import numpy as np
    a = np.asarray(im.convert("RGB").resize((160, 90))).astype(int); r, g, b = a[..., 0], a[..., 1], a[..., 2]
    return float(((g > 110) & (g > 2.2 * r) & (g > 2.2 * b)).mean()) > .02


def passed(v):
    """(good, why) of one checked shot. Asked "is there writing?" a small model says no without looking; asked WHAT is written,
    it reads, and any answer refuses the shot (31 Dec 2026: a pile of books with a real book's title had been waved through)."""
    v = v if isinstance(v, dict) else {}
    t = v.get("text"); t = " ".join(map(str, t)) if isinstance(t, list) else str(t if t is not None else "not looked at")
    t = "" if re.sub(r"[^a-z]", "", t.lower()) in ("", "none", "no", "notext", "nothing", "na", "null") and not re.search(r"\d", t) else t.strip()
    if t:
        return False, f"writing in it: {t[:60]}"
    return v.get("ok") is True, str(v.get("why"))[:90]


def footage(shots, B):
    """{shot name: {"id","at","side"}} for the shots that truly show it. Three rounds: what fails is searched again in other words."""
    from io import BytesIO
    from PIL import Image
    ok, seen, taken, qs = {}, {s: set() for s in shots}, set(), {s: d["q"] for s, d in shots.items()}

    found = {}

    def options(s):
        pool = []
        for q in qs.get(s) or []:
            if q not in found:
                found[q] = pixabay(q, 0)
            pool += [h for h in found[q] if h["secs"] >= shots[s]["need"] + .8 and h["id"] not in seen[s] | taken | {x["id"] for x in pool}][:5]
        out = []
        for h in pool[:10]:
            seen[s].add(h["id"])
            try:
                h["im"] = Image.open(BytesIO(get(h["thumb"]))); h["im"].load(); out.append(h)
            except Exception:
                pass
        print(f"    {s}: {shots[s]['show'][:60]} {qs.get(s)} -> {len(out)} found", flush=True)
        return out

    def moments(s, h):
        f = os.path.join(B, f"P{h['id']}.mp4"); need = shots[s]["need"]
        try:
            if not os.path.exists(f):
                get(h["url"], f)
        except Exception as e:
            print(f"    {s}: download failed ({type(e).__name__})"); return None
        at = round(max(.2, min(1.5, (h["secs"] - need) / 2)), 1); ims = []
        for k in (.08, .5, .92):
            b = subprocess.run([FF, "-nostdin", "-loglevel", "error", "-ss", f"{at + need * k:.2f}", "-i", f, "-frames:v", "1", "-vf", "scale=640:360:force_original_aspect_ratio=increase,crop=640:360", "-f", "image2", "-c:v", "mjpeg", "-"], capture_output=True).stdout
            if b:
                ims.append(Image.open(BytesIO(b)))
        if any(green(im) for im in ims):
            print(f"    {s}: P{h['id']} has an empty green screen in it", flush=True); return None
        return (at, ims) if len(ims) == 3 else None

    def more(*a, **k):
        """The AI again; when it is out for today the shots already approved are kept, and they decide."""
        try:
            return ask(*a, **k)
        except Keep as e:
            if not ok:
                raise
            print(f"    {e}: going on with the {len(ok)} approved shots", flush=True)

    for turn in range(3):
        left = [s for s in shots if s not in ok and qs.get(s)]
        cand = {s: options(s) for s in left}; names = [s for s in left if cand[s]]
        if names:
            r = more("Pick stock shots for a video. One picture per shot, each with numbered options. The shots:\n"
                    + "\n".join(f"{s}: {shots[s]['show']} (he says: \"{shots[s]['says']}\")" for s in names)
                    + "\nThe pictures come in that order. " + STRICT + ' Return JSON {"picks":{"s1":[best number, second best], "s2":[]}}: at most 3 numbers for each shot, '
                    "best first. A viewer hearing his words must see that thing; it need not match every detail. An empty list when none shows it.",
                    [sheet([h["im"] for h in cand[s]], [f"{s}   {i + 1}" for i in range(len(cand[s]))]) for s in names], light=True)
            if r is None:
                break
            picks = r.get("picks") or {}; look = []
            for s in names:
                p = picks.get(s); n = 0
                for x in p if isinstance(p, list) else [p]:
                    h = cand[s][int(x) - 1] if str(x).isdigit() and 0 < int(x) <= len(cand[s]) else None
                    m = moments(s, h) if h and h["id"] not in taken and n < 2 else None
                    if m:
                        n += 1; taken.add(h["id"]); look.append((s, h) + m)
            print(f"    picks {picks}", flush=True)
            if look:
                r = more("Check these stock shots before they go into a video. One picture each: its first, middle and last moment.\n"
                        + "\n".join(f"{i}: must show: {shots[x[0]]['show']}" for i, x in enumerate(look, 1)) + "\nThe pictures come in that order. " + STRICT
                        + ' Return JSON {"check":{"1":{"text":"","sees":"what the three moments show","ok":true,"why":"few words","words":"middle|left|right|top|low"}}}. Look closely first: "text" = every word, title, '
                        'letter or number that can be read anywhere in the picture (book covers and spines, signs, screens, clothes, packages, also upside down), copied as it stands; "" only when there is none. "ok" when the thing itself is clearly '
                        'seen in all three moments (small details may differ) and nothing refused is in them. "words" = where large words would cover no face and not the main thing.',
                        [sheet(ims, [str(i), "", ""], 720) for i, (_s, _h, _a, ims) in enumerate(look, 1)])
                if r is None:
                    break
                ch = r.get("check") or {}
                for i, (s, h, at, _) in enumerate(look, 1):
                    v = ch.get(str(i)); v = v if isinstance(v, dict) else {}; good, why = passed(v)
                    print(f"    {s}: {'yes' if good else 'no'} P{h['id']} {why}", flush=True)
                    if good and s not in ok:
                        ok[s] = {"id": f"P{h['id']}", "at": at, "page": h["page"], "secs": h["secs"],
                                 "side": {"left": "<left> ", "right": "<right> ", "top": "<top> ", "low": "<low> "}.get(v.get("words"), "")}
        left = [s for s in shots if s not in ok]
        if not left or turn == 2 or (turn and len(ok) >= .75 * len(shots)) or time.time() - CLOCK[0] > LIMIT * (.55 if turn else .7):
            break
        r = more("A stock video site had nothing good for these shots. Give three NEW searches of 1 to 3 plain words for each: the same thing under other names, "
                "simpler, or the most common way it is filmed. Never a different thing or a symbol.\n"
                + "\n".join(f"{s}: {shots[s]['show']} (he says: \"{shots[s]['says']}\"; already tried: {', '.join(qs.get(s) or [])})" for s in left)
                + '\nReturn JSON {"q":{"s1":["...","...","..."]}}.', light=True)
        if r is None:
            break
        new = r.get("q") or {}
        qs = {s: [str(x) for x in new.get(s) or []][:3] if isinstance(new.get(s), list) else [] for s in left}
    return ok


# ---- one clip ----
def hear_again(cut, words, said):
    """A word the AI finds impossible is changed only when a second, short listen hears the better one itself."""
    import kt_payoff
    n = lambda w: re.sub(r"[^a-z0-9']", "", w.lower())
    for m in (said if isinstance(said, list) else [])[:4]:
        try:
            i, w = int(m["i"]), str(m["word"]).strip(); a, b, old = words[i]
        except (KeyError, TypeError, ValueError, IndexError):
            continue
        if " " in w or not n(w) or n(w) == n(old):
            continue
        # the second listen must hold it BETWEEN the same two neighbours; "they" once became the "and" beside it ("and and use")
        near = [n(words[k][2]) if 0 <= k < len(words) else None for k in (i - 1, i + 1)]
        hs = [(h[0], n(h[2])) for h in kt_payoff.heard_words(cut, max(0, a - 5), b + 4) if n(h[2])]
        hit = n(w) not in near and any(x == n(w) and abs(t - a) < .7 and (near[0] is None or (k and hs[k - 1][1] == near[0]))
                                       and (near[1] is None or (k + 1 < len(hs) and hs[k + 1][1] == near[1])) for k, (t, x) in enumerate(hs))
        print(f"    misheard? '{old}' -> '{w}': {'yes, heard again' if hit else 'not confirmed, left'}", flush=True)
        if hit:
            words[i] = (a, b, (w[0].upper() if old[0].isupper() else w[0]) + w[1:] + re.search(r"[^A-Za-z0-9']*$", old).group(0))


OPENING = 2.6           # seconds that stay on his face


def plan(cut, words, end, hook, B, look):
    """style_sync's spec for this clip."""
    t = [w[2] for w in words]; r = None; seen = faces(cut, end + 1.5); gone = []
    for i, w in enumerate(words):
        if not him(seen, w[0], w[1]) and not wide(seen, w[0], w[1]):
            gone += [i]
    spans = []
    for i in gone:
        if spans and i <= spans[-1][1] + 2:
            spans[-1][1] = i
        else:
            spans.append([i, i])
    print(f"    Kevin not on screen at words {spans}", flush=True)
    note = ("\nKEVIN IS NOT ON SCREEN during words " + ", ".join(f"{a}-{b}" for a, b in spans) + ": every phrase that touches them MUST have a shot (never \"kevin\"), "
            "of the nearest thing he names there; begin and end phrases at these numbers where you can.") if spans else ""
    for go in range(2):
        r = ask(RULES % (" ".join(f"{i}:{w}" for i, w in enumerate(t)), " / ".join(hook), look["footage_share"], note))
        try:
            hear_again(cut, words, r.get("misheard")); t[:] = [w[2] for w in words]
            ps = tidy(r, words); break
        except Keep:
            if go:
                raise
    sh = r.get("shots") or {}
    for p in ps:
        p["him"] = him(seen, p["t0"], min(p["t1"], end + 1.2))
        p["wide"] = None if p["him"] else wide(seen, p["t0"], min(p["t1"], end + 1.2))
        if p["shot"] not in sh:
            p["shot"] = "kevin"
    if not ps[0]["him"]:
        raise Keep("Kevin is not clearly on screen when the clip opens")
    if not (ps[-1]["him"] or ps[-1]["wide"]):
        raise Keep("Kevin is not clearly on screen when the clip ends")
    ps[0]["shot"] = ps[-1]["shot"] = "kevin"
    # the covers are taken from the first 2.4 s, and a viewer meets him before anything else: his face holds until then
    for p in ps:
        if p["t0"] - ps[0]["t0"] < OPENING and (p["him"] or p["wide"]):
            p["shot"] = "kevin"
    # runs of one shot: too short to read, or so long it goes stale -> Kevin
    runs, i = [], 0
    while i < len(ps):
        j = i
        while j + 1 < len(ps) and ps[j + 1]["shot"] == ps[i]["shot"]:
            j += 1
        if ps[i]["shot"] != "kevin":
            while j > i and ps[j]["t1"] - ps[i]["t0"] > look["longest_shot"]:
                ps[j]["shot"] = "kevin"; j -= 1
            if ps[j]["t1"] - ps[i]["t0"] < MIN_SHOT:
                for q in ps[i:j + 1]:
                    q["shot"] = "kevin"
            else:
                runs.append((i, j))
        i = j + 1
    want = {}
    for n, (i, j) in enumerate(runs, 1):
        d = sh[ps[i]["shot"]]
        if not isinstance(d, dict):
            continue
        q = d.get("q") or []; q = [q] if isinstance(q, str) else [str(x) for x in q][:3]
        if not d.get("show") or not q:
            continue
        want[f"s{n}"] = {"show": str(d["show"]), "q": q, "need": ps[j]["t1"] - ps[i]["t0"] + .4, "says": " ".join(t[ps[i]["a"]:ps[j]["b"] + 1]), "run": (i, j)}
    got = footage(want, B)
    for p in ps:
        p["pic"] = None
    for s, g in got.items():
        i, j = want[s]["run"]
        for p in ps[i:j + 1]:
            p["pic"] = g
    # seconds without Kevin and without a shot of their own: the shot beside them runs on, if it is long enough
    for order in (range(1, len(ps)), range(len(ps) - 2, 0, -1)):
        for n in order:
            p, o = ps[n], ps[n - 1 if order.step > 0 else n + 1]
            if p["pic"] or p["him"] or p["wide"] or not o["pic"]:
                continue
            run = [q for q in ps if q["pic"] is o["pic"]] + [p]; long = max(q["t1"] for q in run) - min(q["t0"] for q in run)
            if long <= 9 and o["pic"]["at"] + long + .8 <= o["pic"]["secs"]:
                p["pic"] = o["pic"]
    kev, spec, last, flip, src = {}, [], None, 0, {}
    for n, p in enumerate(ps):
        if p["pic"]:
            name = f"{p['pic']['id']}@{p['pic']['at']}"; src[p["pic"]["id"]] = p["pic"]["page"]; side = p["pic"]["side"]
        else:
            if not p["him"] and not p["wide"]:
                raise Keep(f"no shot for '{' '.join(t[p['a']:p['b'] + 1])}', where the episode does not show Kevin")
            side = ""; c = None
            if not p["him"]:
                name, face, t0 = f"KC{len(kev)}", (9, 9, 9), p["t0"]; kev[name] = p["wide"]
            elif last and last[0][0] == "K" and abs(last[1][0] - p["him"][0]) < .05 and abs(last[1][2] / p["him"][2] - 1) < .25 and p["t0"] - last[2] < 7:
                name, face, t0 = last
            else:
                order = (["K1", "K2"] if flip % 2 == 0 else ["K2", "K1"]) + ["KC"]; flip += 1
                kind, c = next(((k, crop(p["him"], k)) for k in order if crop(p["him"], k)), (None, None))
                if not c:
                    raise Keep("Kevin fills the picture: no room for words beside him")
                name = f"{kind}{len(kev)}"; kev[name] = c; face, t0 = p["him"], p["t0"]
            last = (name, face, t0)
        if p["pic"]:
            last = (name, None, p["t0"])
        head = "" if spec and spec[-1][1] == name else f"[{name}] "
        spec.append((side + head + tokens(p, t), name))
    share = sum(p["t1"] - p["t0"] for p in ps if p["pic"]) / (ps[-1]["t1"] - ps[0]["t0"])
    print(f"    {len(got)} of {len(want)} shots approved, {share:.0%} of the clip")
    if len(got) < MIN_SHOTS or share < .18:
        raise Keep(f"only {len(got)} shots truly show what he says")
    return {"headline": hook, "broll": B, "kev": kev, "phrases": [x[0] for x in spec], "sources": src,
            "licence": "Pixabay Content License: free for commercial use, no credit needed (pixabay.com/service/license-summary)"}, ps


def caps(ps, words, off=0.0):
    out = []
    for p, q in zip(ps, ps[1:] + [None]):
        out.append([round(p["t0"] - off, 3), round((q["t0"] if q else words[p["b"]][1] + .3) - off, 3), " ".join(w[2] for w in words[p["a"]:p["b"] + 1])])
    return out


def black_or_stuck(mp4, secs):
    """The picture window only: seconds that are black or do not move, before the fade."""
    r = subprocess.run([FF, "-nostdin", "-hide_banner", "-t", f"{secs:.2f}", "-i", mp4, "-an", "-vf", "crop=1080:608:0:656,blackdetect=d=0.15:pix_th=0.08,freezedetect=n=0.0005:d=1.2", "-f", "null", "-"], capture_output=True, text=True).stderr
    return re.findall(r"black_start:[\d.]+|freeze_start: [\d.]+", r)


def make(src, t_in, t_out, hook, out, key="clip", fix=None, work=None, recipe="sync", end_words=None):
    """The sync-look clip at `out`. Raises Keep when the old look must stay."""
    if not os.environ.get("PIXABAY_KEY"):
        raise Keep("no footage key (python3 footage_key.py)")
    if not os.environ.get("GHP_KEY"):
        raise Keep("no AI key (python3 picker_key.py)")
    import style_sync
    look = style_sync.recipe(recipe)
    work = work or os.path.join("/tmp/sync", re.sub(r"\W", "_", key)); B = os.path.join(work, "px"); os.makedirs(B, exist_ok=True)
    cut, T = os.path.join(work, "cut.mp4"), t_out - t_in
    subprocess.run([FF, "-nostdin", "-y", "-loglevel", "error", "-ss", f"{t_in:.3f}", "-t", f"{T + 5:.3f}", "-i", src, "-vf",
                    "scale=1920:1080:force_original_aspect_ratio=increase:flags=lanczos,crop=1920:1080,fps=30", "-c:v", "libx264", "-preset", "veryfast", "-crf", "14",
                    "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "256k", cut], check=True)
    allw = heard(src, t_in, t_out + 5, key, fix)
    import kt_render as R
    # the clip ends on its named last words; this listener's clock may put the next sentence's first word inside the cut
    key_ = lambda w: re.sub(r"[^a-z0-9]", "", w.lower()); want = [key_(w) for w in (end_words or "").split() if key_(w)][-2:]
    last = next((i for i in range(len(allw) - 1, len(want) - 2, -1) if want and T - 4 < allw[i][1] < T + .8 and [key_(w[2]) for w in allw[i + 1 - len(want):i + 1]] == want), None)
    if last is None:
        last = max((i for i, w in enumerate(allw) if w[0] < T - .02), default=-1)
    said, after = R.drop_stutters(allw[:last + 1]), allw[last + 1:]
    if len(said) < 15:
        raise Keep("too few words heard")
    CLOCK[0] = time.time(); spec, ps = plan(cut, said, said[-1][1], hook, B, look); spec["recipe"] = recipe; print(f"    words and footage in {time.time() - CLOCK[0]:.0f}s", flush=True)
    wp = os.path.join(work, "words.json"); json.dump({"words": [list(w) for w in said + after]}, open(wp, "w"))
    spec.update(video=cut, words=wp, t_in=0.0, t_out=round(max(said[-1][0] + .02, min([T - .02] + [w[0] - .01 for w in after[:1]])), 3))
    json.dump(spec, open(os.path.join(work, "spec.json"), "w"), indent=1)
    render(spec, out); json.dump(caps(ps, said), open(os.path.splitext(out)[0] + "__caps.json", "w"))
    bad = black_or_stuck(out, said[-1][1] - .1)
    if bad:
        raise Keep("picture fault: " + ", ".join(bad[:3]))
    return spec, ps, said


def render(spec, out):
    p = os.path.splitext(out)[0] + ".spec.json"; json.dump(spec, open(p, "w"))
    r = subprocess.run([sys.executable, os.path.join(HERE, "style_sync.py"), p, out], capture_output=True, text=True, timeout=1500, env=dict(os.environ, WF_FFMPEG=FF))
    os.remove(p)
    if r.returncode or not os.path.exists(out):
        raise Keep("render: " + (r.stderr.strip().splitlines() or ["?"])[-1][:160])


def short_cut(spec, ps, said, ys, ye, out):
    """The under-60-second YouTube cut in the same look, from the same shots (ys, ye: seconds of the clip)."""
    q = [i for i, p in enumerate(ps) if p["t0"] >= ys - .12 and said[p["b"]][1] <= ye + .12]
    if not q or q != list(range(q[0], q[-1] + 1)) or ps[q[0]]["pic"] or ps[q[-1]]["pic"]:
        return False
    ph = spec["phrases"][q[0]:q[-1] + 1]
    if "[" not in ph[0]:
        ph[0] = next(re.search(r"\[[^\]]+\] ", x).group(0) for x in reversed(spec["phrases"][:q[0]]) if "[" in x) + ph[0]
    a, b = max(0, ps[q[0]]["t0"] - .1), said[ps[q[-1]]["b"]][1] - .01
    render(dict(spec, phrases=ph, t_in=a, t_out=b), out)
    json.dump(caps(ps[q[0]:q[-1] + 1], said, a), open(os.path.splitext(out)[0] + "__caps.json", "w"))
    return True


def upgrade(mp4, src, c, key, recipe="sync"):
    """Called by build_shard.py for a clip that passed every gate. True = `mp4` is now the sync look."""
    stem = os.path.splitext(mp4)[0]; t0 = time.time(); keep = f"/tmp/sync/old_{os.path.basename(stem)}"
    try:
        import kt_render as R, kt_snap, kt_kevin
        import kt_batch_build as BB
        a, b = float(c["in"]), float(c["out"]); hook = [h.upper() for h in c["hook"] if h.strip()][:3]
        new = f"/tmp/sync/{os.path.basename(mp4)}"; os.makedirs("/tmp/sync", exist_ok=True)
        spec, ps, said = make(src, a, b, hook, new, key, c.get("fix"), recipe=recipe, end_words=c.get("end_words"))
        # THE SAME GATES AS EVERY CLIP, on the new file
        s = subprocess.run([sys.executable, os.path.join(K, "kt_sync_check.py"), new], capture_output=True, text=True, cwd=K)
        if s.returncode:
            raise Keep("caption timing: " + s.stdout.strip()[-160:])
        ok, why = kt_kevin.check(new)
        if not ok:
            raise Keep(why)
        v = subprocess.run([sys.executable, os.path.join(K, "kt_verify_render.py"), new], capture_output=True, text=True, cwd=K).stdout
        why = BB.opens_wrong(src, a, v, c.get("start_words")) or BB.closes_wrong(v, c.get("end_words"))
        if why:
            raise Keep(why)
        yt = None
        if R.duration_of(new) > R.YT_MAX:
            win = R.yt_window(kt_snap.silences(src), a, b); yt = os.path.splitext(new)[0] + "__yt59.mp4"
            if not (win and short_cut(spec, ps, said, win[0] - a, win[1] - a, yt) and R.duration_of(yt) < 60):
                raise Keep("no clean under-60-second cut for YouTube in the new look")
        # everything stands: the new files take the old ones' names
        for f in glob.glob(glob.escape(stem) + "*"):
            os.makedirs(keep, exist_ok=True); shutil.move(f, keep)
        for f in glob.glob(glob.escape(os.path.splitext(new)[0]) + "*"):
            shutil.move(f, os.path.dirname(mp4))
        R.thumb(mp4)
        if yt:
            R.thumb(stem + "__yt59.mp4")
        R.make_story(mp4)
        print(f"SYNC LOOK ({recipe}): {os.path.basename(mp4)} made in {time.time() - t0:.0f}s", flush=True)
        return True
    except BaseException as e:                                       # a style never costs a clip
        if isinstance(e, KeyboardInterrupt):
            raise
        if os.path.isdir(keep):
            for f in glob.glob(glob.escape(stem) + "*"):
                os.remove(f)
            for f in os.listdir(keep):
                shutil.move(os.path.join(keep, f), os.path.dirname(mp4))
        print(f"SYNC LOOK KEPT OFF {os.path.basename(mp4)}: {e if isinstance(e, (Keep, SystemExit)) else type(e).__name__ + ': ' + str(e)[:200]}", flush=True)
        return False


if __name__ == "__main__":
    sys.stdout.reconfigure(line_buffering=True)
    s_, a_, b_, o_, h_ = sys.argv[1:6]
    make(s_, float(a_), float(b_), h_.split("|"), o_, os.path.basename(o_)[:-4], recipe=(sys.argv[6:] or ["sync"])[0])
