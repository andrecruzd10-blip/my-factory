#!/usr/bin/env python3
"""What must stay true about looks and the two newer clip gates. No network, no keys, no video.   python factory/test_looks.py"""
import json, os, sys, tempfile
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
sys.path[:0] = [os.path.join(HERE, "pipeline"), os.path.join(ROOT, "shared")]
sys.path.append(HERE)
for k in ("PIXABAY_KEY", "GHP_KEY", "GHP_URL"):
    os.environ.pop(k, None)
import kt_ending as E, kt_kevin as V, style_auto as A, style_sync as S  # noqa: E402
bad = []


def is_(name, ok):
    print(("ok   " if ok else "FAIL ") + name)
    if not ok:
        bad.append(name)


def refuses(f, word):
    try:
        f()
    except (SystemExit, A.Keep) as e:
        return word in str(e)
    return False


# nobody gets a look they did not ask for
sw, mine = os.path.join(ROOT, "my_brand", "sync_look.json"), os.path.join(ROOT, "my_brand", "looks")
old = open(sw).read() if os.path.exists(sw) else None; made = not os.path.isdir(mine); own = os.path.join(mine, "zz_test.json")
try:
    is_("the kit ships it off", old is None or HERE.find("my-factory") < 0 or json.loads(old).get("live") is False)
    open(sw, "w").write('{"live": false, "recipe": "sync"}')
    is_("off: no clip gets it, a test plan neither", A.wanted({"slug": "A"}, {"test": True}) is None)
    is_("one clip can ask", A.wanted({"slug": "A", "look": "sync"}, {}) == "sync")
    open(sw, "w").write('{"live": true, "recipe": ["sync", "zz_test"]}')
    is_("on: a list takes turns", {A.wanted({"slug": s}, {}) for s in "ABCD"} == {"sync", "zz_test"})
    is_("on: one clip can stay out", A.wanted({"slug": "A", "look": "off"}, {}) is None)
    open(sw, "w").write("{broken")
    is_("a broken switch means off", A.wanted({"slug": "A"}, {}) is None)
    is_("no keys: the clip keeps its look", refuses(lambda: A.make("x", 0, 9, ["H"], "y"), "footage key"))
    # a member's recipe
    os.makedirs(mine, exist_ok=True)
    put = lambda d: json.dump(d, open(own, "w"))
    put({"colors": {"gold": "#00FFAA"}, "kevin_saturation": 0})
    r = S.recipe("zz_test")
    is_("own recipe: its lines change, the rest stays", r["colors"] == {"plain": "#FFFFFF", "gold": "#00FFAA", "red": "#FF5C52"} and r["kevin_saturation"] == 0)
    for d, w in (({"colour": 1}, "no setting 'colour'"), ({"zoom_kevin": 9}, "zoom_kevin"), ({"colors": {"gold": "gold"}}, "colors.gold"),
                 ({"fonts": {"script": {"file": "none.ttf"}}}, "none.ttf"), ({"fade_seconds": 0}, "fade_seconds"), ({"footage_share": "all"}, "footage_share")):
        put(d); is_(f"wrong recipe refused: {d}", refuses(lambda: S.recipe("zz_test"), w))
    is_("unknown look refused", refuses(lambda: S.recipe("nope"), "no look called"))
    is_("a look's name is never a path", refuses(lambda: S.recipe("../x"), "not a look"))
finally:
    if os.path.exists(own):
        os.remove(own)
    if made and os.path.isdir(mine):
        os.rmdir(mine)
    if old is None:
        os.path.exists(sw) and os.remove(sw)
    else:
        open(sw, "w").write(old)
# nothing can be put in his mouth
W = [(0, .3, "I"), (.3, .6, "never"), (.6, .9, "quit.")]
is_("his words pass", len(S.parse({"phrases": ["[K1] b:I b:never / s:quit."]}, W)[0]) == 1)
is_("a changed word is refused", refuses(lambda: S.parse({"phrases": ["[K1] b:I b:always / s:quit."]}, W), "NOT HIS WORDS"))
is_("a missing word is refused", refuses(lambda: S.parse({"phrases": ["[K1] b:I b:never"]}, W), "missing"))
import types  # noqa: E402
hear = lambda second, i, w: (sys.modules.__setitem__("kt_payoff", types.SimpleNamespace(heard_words=lambda *a: [(k * .4, k * .4 + .3, x) for k, x in enumerate(second.split())])),
                             A.hear_again("x", (ws := [(k * .4, k * .4 + .3, x) for k, x in enumerate("and they use the rather side".split())]), [{"i": i, "word": w}]), " ".join(x[2] for x in ws))[-1]
is_("a repair never doubles the word beside it", hear("and I use the other side", 1, "and") == "and they use the rather side")
is_("a repair the second listen does not hold is left", hear("and I use the rather side", 4, "other") == "and they use the rather side")
is_("a repair both hear is made", hear("and I use the other side", 4, "other") == "and they use the other side")
is_("a repair needs both neighbours", hear("and we other use the lot side", 1, "other") == "and they use the rather side")
sys.modules.pop("kt_payoff")
from PIL import Image as _I, ImageDraw as _D  # noqa: E402
_t = _I.new("RGB", (640, 360), (20, 50, 90)); _D.Draw(_t).rectangle((200, 60, 420, 190), fill=(10, 190, 20))
is_("a television left green for editors is refused", A.green(_t))
is_("grass is not a green screen", not A.green(_I.new("RGB", (640, 360), (86, 140, 50))))
# he has finished his thought
is_("a full stop inside a sentence is not an ending", "goes on" in E.unfinished("happens to you.", "whatever external situations", .3))
is_("a finished sentence with a breath is", E.unfinished("happens to you.", "So the next thing", .4) == "")
is_("no breath, no ending", "does not stop" in E.unfinished("happens to you.", "So the next", .1))
is_("a long silence ends it", E.unfinished("happens to you.", "Because of that", 1.2) == "")
# a moved ending lands on a statement, not on a question he goes on to answer
import numpy as np  # noqa: E402
line = "one two three four five six seven eight nine to be rich. How do you win? You act on it. Then more words follow here".split()
ws = [(20 + i * .8, 20 + i * .8 + (.3 if line[i][-1] in ".?" else .75), w) for i, w in enumerate(line)]
fake = types.SimpleNamespace(heard_words=lambda *a: ws, word_key=lambda w: w.lower().strip(".?,"), sentences=lambda *a: [], depends=lambda *a: "", _clear_fade=lambda o, *a: o)
real, lv = sys.modules.get("kt_payoff"), E.levels
sys.modules["kt_payoff"] = fake; import subprocess as sp; keep = sp.run  # noqa: E401,E402
sp.run = lambda *a, **k: types.SimpleNamespace(stdout=np.zeros(40000, "<f4").tobytes())
sounds = np.full(4000, -60.0)
for a_, b_, _w in ws:
    sounds[int((a_ - 20) / .02):int((b_ - 20) / .02)] = -10
E.levels = lambda *a: sounds
got = E.settle("x", 32.0, None)               # cut at "How do you", 12 s in
ws[-1] = (ws[-1][0], ws[-1][0] + .3, "here."); z = ws[-1][1] + 1.2
ws += [(z + i * .8, z + i * .8 + .75, w) for i, w in enumerate("Now we go on with something new for you".split())]
sounds = np.full(4000, -60.0)
for a_, b_, _w in ws:
    sounds[int((a_ - 20) / .02):int((b_ - 20) / .02)] = -10
room = E.settle("x", 32.0, None)
chosen = E.settle("x", 32.0, "act on it.")
i_ = next(i for i, w in enumerate(ws) if w[2] == "here."); ws[i_] = (*ws[i_][:2], "here,"); fake.sentences = lambda *a: [(0, ws[i_][1], "words follow here.")]
half = E.settle("x", 32.0, None)
sp.run, E.levels = keep, lv; sys.modules.pop("kt_payoff"); real and sys.modules.__setitem__("kt_payoff", real)
is_(f"moved past the question: '{got[1]}'", bool(got[1]) and got[1].endswith("act on it."))
is_(f"an ending with room for the fade goes first: '{room[1]}'", bool(room[1]) and room[1].endswith("follow here."))
is_(f"the planner's own closing words win: '{chosen[1]}'", bool(chosen[1]) and chosen[1].endswith("act on it."))
is_(f"an ending one listener hears going on comes last: '{half[1]}'", bool(half[1]) and half[1].endswith("act on it."))
# a whole sentence he says fast stands; half a sentence never does (1.11.6)
_w = E.unfinished("like the Earth herself.", "We need to follow", .04)
is_("a whole sentence said fast stands when both listeners hear it end", E.fast_talk(_w, "herself.", True) and not E.fast_talk(_w, "herself.", False))
is_("so does one the planner chose, heard by one listener", E.fast_talk(_w, "herself", True, True))
is_("a sentence that goes on never gets that pass", not E.fast_talk(E.unfinished("happens to you.", "whatever external", .04), "you.", True, True)
    and not E.fast_talk(E.unfinished("secrets of how to use", "the mind", .04), "use", False, True))
# a shot with readable writing never passes, whatever the AI's yes says
is_("a book title refuses the shot", not A.passed({"ok": True, "text": "OBRA ANTUMA"})[0])
is_("a shot nobody read is refused", not A.passed({"ok": True})[0])
is_("a clean shot passes", A.passed({"ok": True, "text": ""})[0] and A.passed({"ok": True, "text": "None"})[0])
is_("a wrong shot is refused", not A.passed({"ok": False, "text": ""})[0])
is_("a question without its mark is still a question", bool(E.ASKING.search("So how do you overcome adversity.")) and not E.ASKING.search("What you think about comes about."))
# a turned head
_p = np.zeros((36, 64), "f4"); _him, _guest = (.7, .4, .1, .6), (.2, .4, .1, .05)
_s = A.still_there([(.25, [_him]), (.75, []), (1.25, [_guest]), (1.75, [])], [_p, _p + 3, _p + 3, _p + 90])
is_("a turned head is still him", _s[1][1] == [_him])
is_("the other face stays known", _s[2][1] == [_guest, _him])
is_("another picture is not him", _s[3][1] == [])
A._AI["models"] = ["gemini-3-flash", "gemini-3-flash-lite", "gemma-4-31b"]
_o = []; _u = A.urllib.request.urlopen; os.environ.setdefault("GHP_KEY", "x")
class _R:                                                  # noqa: E302
    def __init__(self, b): self.b = b
    def read(self, *a): b, self.b = self.b, b""; return b
def _open(q, timeout=0):                                   # noqa: E302
    _o.append(json.loads(q.data)["model"]); return _R(json.dumps({"choices": [{"message": {"content": "<thought>{no}</thought>```json\n{\"a\": 1}\n```"}}]}).encode())
A.urllib.request.urlopen = _open
is_("an answer with thoughts around it is read", A.ask("x") == {"a": 1} and A.ask("x", light=True) == {"a": 1})
is_("easy work goes to the small models first", _o == ["gemini-3-flash", "gemini-3-flash-lite"])
A.urllib.request.urlopen = _u; A._AI["models"] = None
# it is Kevin who speaks
is_("Kevin all through passes", V.judge([.7] * 30)[0])
is_("a guest opening is refused", not V.judge([.1, .1] + [.7] * 28)[0])
is_("a guest talking 10 s is refused", not V.judge([.7] * 60 + [.1] * 7 + [.7] * 20)[0])
src = open(os.path.join(HERE, "pipeline", "kt_batch_build.py")).read(); setup = open(os.path.join(HERE, "setup.sh")).read()
jet = [.45, .62, .66, .49, .54, .61, .48, .58, .44, .56, .46, .6, .45, .49, .57]
_r = (V.voice_line, V.on_camera); V.voice_line = lambda f: jet; V.on_camera = lambda f: True
is_("Kevin in a noisy room passes when his face is on screen", V.check("x")[0])
V.on_camera = lambda f: False
is_("the same voice without his face does not", not V.check("x")[0])
V.voice_line = lambda f: [.3] * 30; V.on_camera = lambda f: True
is_("a guest talking over his face is still refused", not V.check("x")[0]); V.voice_line, V.on_camera = _r
is_("both Kevin checks run, face and voice (one guest's voice alone passes)", "kevin_share(mp4)" in src and "kt_kevin.check(mp4)" in src
    and all(f in setup for f in ("kevin_face_refs.npy", "kevin_voice_ref.npy", "sface.onnx", "kevin_spk.onnx")))
print("ALL OK" if not bad else f"{len(bad)} FAILED")
sys.exit(1 if bad else 0)
