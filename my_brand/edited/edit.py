"""Hand-edited clips, stamp style. Run inside a work folder that holds raw.mp4. See RECIPE.md.
  words                     -> words.json: every word with its second
  matte [x0,y0,x1,y1 ...]   -> k/*.webp: Kevin cut out, for the FILM.kevin ranges of scenes.js. Boxes = microphone, kept solid
  shots 0 5.2 9 ...         -> shots.jpg: stills to look at (seconds of the FOOTAGE)
  render "Name.mp4"         -> sound + video
"""
import base64, glob, http.server, json, os, re, shutil, subprocess, sys, threading
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__))
MODELS = os.environ.get("EDIT_MODELS", "/tmp/edit_models")
ASR = "sherpa-onnx-nemo-parakeet-tdt-0.6b-v2-int8"
X0, X1 = 330, 1670
CRF = os.environ.get("EDIT_CRF", "18")


def model(name, url, tar=False):
    os.makedirs(MODELS, exist_ok=True)
    p = os.path.join(MODELS, name)
    if not os.path.exists(p):
        t = p + ".part"
        subprocess.run(["curl", "-sfL", "-o", t, url], check=True)
        if tar:
            subprocess.run(["tar", "xjf", t, "-C", MODELS], check=True); os.remove(t)
        else:
            os.rename(t, p)
    return p


def words():
    import sherpa_onnx, soundfile as sf
    d = model(ASR, f"https://github.com/k2-fsa/sherpa-onnx/releases/download/asr-models/{ASR}.tar.bz2", True) + "/"
    subprocess.run("ffmpeg -v error -y -i raw.mp4 -ac 1 -ar 16000 raw16.wav", shell=True, check=True)
    r = sherpa_onnx.OfflineRecognizer.from_transducer(encoder=d + "encoder.int8.onnx", decoder=d + "decoder.int8.onnx",
        joiner=d + "joiner.int8.onnx", tokens=d + "tokens.txt", num_threads=2, model_type="nemo_transducer")
    a, sr = sf.read("raw16.wav", dtype="float32"); s = r.create_stream(); s.accept_waveform(sr, a); r.decode_stream(s)
    W = []
    for t, ts in zip(s.result.tokens, s.result.timestamps):
        if t[0] in " \u2581" or not W: W.append([t.strip(" \u2581"), round(ts, 2)])
        else: W[-1][0] += t
    json.dump(W, open("words.json", "w")); print(" ".join(f"{w}@{t}" for w, t in W))


class Page:
    def __enter__(self):
        for f in ("lib.js", "film.html"): shutil.copy(os.path.join(HERE, f), f)
        shutil.copytree(os.path.join(HERE, "fonts"), "fonts", dirs_exist_ok=True)
        os.makedirs("k", exist_ok=True)
        if not os.path.exists("k/fps.json"): open("k/fps.json", "w").write("29.97")
        H = type("H", (http.server.SimpleHTTPRequestHandler,), {"log_message": lambda *a: None})
        self.s = http.server.ThreadingHTTPServer(("127.0.0.1", 0), H); threading.Thread(target=self.s.serve_forever, daemon=True).start()
        from playwright.sync_api import sync_playwright
        self.p = sync_playwright().start()
        exe = shutil.which("google-chrome") or shutil.which("chromium")
        self.b = self.p.chromium.launch(executable_path=exe, args=["--no-sandbox"]); g = self.b.new_page()
        g.on("pageerror", lambda e: print("PAGE ERROR", e))
        g.goto(f"http://127.0.0.1:{self.s.server_address[1]}/film.html"); g.dur = g.evaluate("init()"); return g

    def __exit__(self, *a):
        self.b.close(); self.p.stop(); self.s.shutdown()


def film():
    with Page() as g: return g.evaluate("FILM"), g.dur


def matte(boxes):
    import cv2, onnxruntime as ort
    m = model("rvm.onnx", "https://github.com/PeterL1n/RobustVideoMatting/releases/download/v1.0.0/rvm_mobilenetv3_fp32.onnx")
    F0 = film()[0]; ranges = F0["kevin"]; crop0 = F0.get("crop"); crops = F0.get("crops"); solid = F0.get("solid")
    o = ort.SessionOptions(); o.intra_op_num_threads = 2; s = ort.InferenceSession(m, o, providers=["CPUExecutionProvider"])
    M = np.zeros((1080, 1920), np.float32)
    for b in boxes: x0, y0, x1, y1 = map(int, b.split(",")); cv2.rectangle(M, (x0, y0), (x1, y1), 1, -1)
    if boxes: M = cv2.GaussianBlur(M, (0, 0), 7)
    M = M[:, X0:X1, None]
    c = cv2.VideoCapture("raw.mp4"); fps = c.get(cv2.CAP_PROP_FPS); step = 2 if fps > 45 else 1
    for f in glob.glob("k/*.webp"): os.remove(f)
    json.dump(fps / step, open("k/fps.json", "w"))
    zero = lambda: [np.zeros([1, 1, 1, 1], np.float32)] * 4
    n, r, prev, done, last = -1, zero(), False, 0, None
    while c.grab():
        n += 1; t = n / fps
        if t > max(b for _, b in ranges): break
        if n % step: continue
        if not any(a - .4 <= t <= b for a, b in ranges): prev = False; continue
        at = next((i for i, (a, b) in enumerate(ranges) if a <= t <= b), None)
        if at is None: at = next(i for i, (a, b) in enumerate(ranges) if a - .4 <= t <= b)
        crop = crops[at] if crops else crop0
        if solid and solid[at]:
            if ranges[at][0] - .05 <= t <= ranges[at][1]:
                f = c.retrieve()[1]; x, y, w, h = crop
                cv2.imwrite(f"k/{n // step:05d}.webp", cv2.resize(f[y:y + h, x:x + w], (760, 760), interpolation=cv2.INTER_AREA if h > 760 else cv2.INTER_CUBIC), [cv2.IMWRITE_WEBP_QUALITY, 88]); done += 1
            prev = False; last = at; continue
        if not prev or (crops and at != last): r = zero()
        last = at
        prev = True; f = c.retrieve()[1]
        if crop: x, y, w, h = crop; f = cv2.copyMakeBorder(cv2.resize(f[y:y + h, x:x + w], (X1 - X0, 1080), interpolation=cv2.INTER_AREA), 0, 0, X0, 1920 - X1, cv2.BORDER_REPLICATE)
        if f.shape[:2] != (1080, 1920): f = cv2.resize(f, (1920, 1080), interpolation=cv2.INTER_CUBIC)
        if crop: f = f[:, X0 - 10:X1 + 10]
        x = cv2.cvtColor(f, cv2.COLOR_BGR2RGB).astype(np.float32).transpose(2, 0, 1)[None] / 255
        fg, a, *r = s.run(None, {"src": x, "r1i": r[0], "r2i": r[1], "r3i": r[2], "r4i": r[3], "downsample_ratio": np.array([.35], np.float32)})
        if not any(p - .05 <= t <= q for p, q in ranges): continue
        L = 10 if crop else X0; R = L + X1 - X0
        A = np.clip((a[0, 0] - .06) / .88, 0, 1)[:, L:R, None]
        F = fg[0].transpose(1, 2, 0)[:, L:R, ::-1] * 255 * (1 - M) + f[:, L:R] * M
        F = np.clip((F - 128) * 1.07 + 134, 0, 255)
        cv2.imwrite(f"k/{n // step:05d}.webp", np.dstack([F, np.maximum(A, M) * 255]).astype(np.uint8), [cv2.IMWRITE_WEBP_QUALITY, 90]); done += 1
    print(done, "frames at", round(fps / step, 2))


def shots(ts):
    import cv2
    I = []
    with Page() as g:
        for t in ts:
            T = g.evaluate("(s)=>{let T=0;for(const[a,b]of FILM.keep){if(s<=b)return T+Math.max(0,s-a);T+=b-a}return T}", float(t))
            I.append(cv2.resize(cv2.imdecode(np.frombuffer(base64.b64decode(g.evaluate(f"frame({T})")), np.uint8), 1), (360, 640), interpolation=cv2.INTER_AREA))
    n = 7; rows = [np.hstack(I[i:i + n] + [I[0] * 0] * (n - len(I[i:i + n]))) for i in range(0, len(I), n)]
    cv2.imwrite("shots.jpg", np.vstack(rows))


def sound(F, dur):
    import soundfile as sf
    from scipy.signal import butter, lfilter
    sr = 48000; g = []
    for i, (a, b) in enumerate(F["keep"]):
        g.append(f"[0:a]atrim={a}:{b},asetpts=N/SR/TB,afade=t=in:d=0.03,afade=t=out:st={b - a - .04}:d=0.04[a{i}]")
    n = len(F["keep"])
    g.append("".join(f"[a{i}]" for i in range(n)) + f"concat=n={n}:v=0:a=1,loudnorm=I=-15:TP=-1.5:LRA=9,aresample={sr}")
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", "raw.mp4", "-filter_complex", ";".join(g), "-ac", "2", "v.wav"], check=True)
    v, _ = sf.read("v.wav"); fx = np.zeros(len(v)); rng = np.random.default_rng(4)

    def T(s):
        t = 0
        for a, b in F["keep"]:
            if s <= b: return t + max(0, s - a)
            t += b - a
        return t

    def add(s, y, k):
        i = max(0, int(T(s) * sr)); y = y[:max(0, len(fx) - i)]; fx[i:i + len(y)] += y * k
    bp = lambda y, a, b: lfilter(*butter(2, [a / (sr / 2), b / (sr / 2)], "band"), y)
    nz = lambda d: rng.normal(size=int(d * sr)); tt = lambda d: np.arange(int(d * sr)) / sr; one = lambda y: y / np.abs(y).max()
    whoosh = lambda d=.34: one(bp(nz(d), 500, 3800) * np.sin(np.linspace(0, np.pi, int(d * sr))) ** 2)
    thump = lambda: one(np.sin(2 * np.pi * (62 * tt(.28) + 4.4 * (1 - np.exp(-tt(.28) * 30)))) * np.exp(-tt(.28) * 20) + .35 * bp(nz(.28), 200, 2400) * np.exp(-tt(.28) * 60))
    ting = lambda f, d=.35: one((np.sin(2 * np.pi * f * tt(d)) + .5 * np.sin(2 * np.pi * f * 2.76 * tt(d))) * np.exp(-tt(d) * 14))
    for t, k, *o in F["sfx"]:
        if k == "whoosh": add(t - .14, whoosh(), .075)
        if k == "stamp": add(t - .16, whoosh(.3), .06); add(t + .14, thump(), .24)
        if k == "thump": add(t, thump(), .32)
        if k == "tick": add(t - .02, np.sin(2 * np.pi * 1500 * tt(.05)) * np.exp(-tt(.05) * 110), .12)
        if k == "bell": add(t, ting(1320, .6), .06); add(t + .12, ting(1320, .6), .045)
        if k == "scratch": add(t, one(bp(nz(.45), 1800, 7000) * np.exp(-tt(.45) * 7)), .1)
        if k == "coins":
            for i in range(int(o[0] * 5)): add(t + i * .2 + rng.random() * .1, ting(2300 + rng.random() * 1500), .025)
    y = v + fx[:, None]; sf.write("mix.wav", y * min(1, .9 / np.abs(y).max()), sr)


def part(a, b, o):
    f = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "image2pipe", "-framerate", "30", "-c:v", "mjpeg", "-i", "-", "-vf",
        "scale=out_color_matrix=bt709:out_range=tv,format=yuv420p", "-c:v", "libx264", "-crf", CRF, "-preset", "veryfast", "-threads", "1",
        "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709", o + ".t.mp4"], stdin=subprocess.PIPE)
    with Page() as g:
        for i in range(a, b): f.stdin.write(base64.b64decode(g.evaluate(f"frame({i / 30})")))
    f.stdin.close(); assert f.wait() == 0; os.rename(o + ".t.mp4", o)


def render(name):
    F, dur = film(); sound(F, dur); n = round(dur * 30); h = n // 2
    ps = [subprocess.Popen([sys.executable, os.path.abspath(__file__), "part", str(a), str(b), o], env=dict(os.environ, EDIT_CRF=CRF)) for a, b, o in ((0, h, "A.mp4"), (h, n, "B.mp4"))]
    assert all(p.wait() == 0 for p in ps)
    open("l.txt", "w").write("file A.mp4\nfile B.mp4\n")
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "concat", "-i", "l.txt", "-i", "mix.wav", "-map", "0:v", "-map", "1:a", "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", name], check=True)
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", name, "-vf", f"fps={27 / dur},scale=240:-1,tile=9x3", "-frames:v", "1", "final.jpg"])
    print(name, round(dur, 2), "s", round(os.path.getsize(name) / 1e6), "MB")


if __name__ == "__main__":
    c, *a = sys.argv[1:]
    {"words": lambda: words(), "matte": lambda: matte(a), "shots": lambda: shots(a), "render": lambda: render(a[0]),
     "part": lambda: part(int(a[0]), int(a[1]), a[2])}[c]()
