import os, re, sys
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H); import auto
js = open(os.path.join(H, "auto.js")).read(); D = set(re.findall(r"^ (\w+)\(k[^)]*\)\{", js, re.M))
need = {n for t in (auto.STRONG, auto.WEAK) for n, _ in t if n not in auto.VARIANTS} | {n for v in auto.VARIANTS.values() for n in v}
assert not need - D, f"no drawing for {need - D}"
for t in (auto.STRONG, auto.WEAK):
    for _, r in t: re.compile(r)
print(len(D), "drawings, all found")
