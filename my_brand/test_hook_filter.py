"""Checks for hook_filter.py. `--ai` also asks the free AI (needs the planner's keys)."""
import json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import hook_filter as F
said = ("The only thing you should be focusing on is today, and what is the next logical step? "
        "You're pushing the gas. How to control the mind. Never tell your dreams to other people.")
for h in ("The only thing you should be focusing", "This is why you pushing the gas", "The first one is if you say something",
          "The reason you should", "What occurs when you go through our training", "Stop worrying about the"):
    assert F.broken(h, said), h
GOOD = ["The only thing you should focus on is today", "This is why you're not getting anywhere", "How to control your mind",
        "The first word you start with is wish", "The secret to making money", "Never tell your dreams to other people",
        "The most powerful emotion is disgust", "How to escape the American rat race", "Never say I can't afford that",
        "Stop using that word in deals", "What are you waiting for today", "Why are you wasting money"]
for h in GOOD:
    assert not F.broken(h, said), (h, F.broken(h, said))
W = [(w, i, i + .5, w) for i, w in enumerate(said.split())]
no = {"slug": "A", "in": 0, "out": 99, "hook": ["The secret to", "making money"]}
F._waiting = lambda: 9; assert "A" in F.problems([no], W, lambda m: None, final=True)      # no reader, full queue: wait
F._waiting = lambda: 1; assert not F.problems([no], W, lambda m: None, final=True)         # no reader, low queue: rules decide
assert "A" in F.problems([no], W, lambda m: {"verdicts": [{"n": 1, "complete": True, "clear": False, "why": "x"}]})
for x in ("the Nazis did it", "Big Pharma owns them", "she took a drug for it", "it cures cancer", "sick, see a doctor in the hospital"):
    assert F.sensitive(x), x
for x in ("health, wealth and happiness", "the secret to making money", "the war for talent in my company", "a sick deal"):
    assert not F.sensitive(x), x
N = [(w, i, i + .5, w) for i, w in enumerate((said + " and the drug companies").split())]
assert "sensitive" in F.problems([no], N, None)["A"]          # said inside the clip, clean hook: still refused
for x in ("How to make over 100000 a week", "How to get rich on the internet", "A mortgage is a complete fraud", "The Roth IRA is like a 401k at work", "how I make all my money", "How to have 100,000 a week"):
    assert F.claim(x), x
for x in ("The secret to making money", "The only thing to focus on today", "The secret to success with Bill Gates", "10,000 Bitcoin is worth 1.3 billion today"):
    assert not F.claim(x), x
sp = {**no, "hook": ["You have to", "dream"], "caption": "He says.\n\nWould you try this?"}; ok = lambda m: {"verdicts": [{"n": 1, "complete": True, "clear": True}]}
F._waiting = lambda: 30; assert "emergency" in F.problems([sp], [], ok, final=True)["A"]
F._waiting = lambda: 2; assert not F.problems([sp], [], ok, final=True)
F._SEEN.clear(); print("rules: all checks pass")
if "--ai" in sys.argv:
    sys.path.insert(0, os.path.join(F.ROOT, "factory"))
    import gh_planner as G
    bad = ["The rich lose the rocks", "How to control the mind for a million", "The only thing you should be focusing",
           "This is why you pushing the gas", "The first one is if you say something"]
    q = [c["hook"] for c in json.load(open(os.path.join(F.ROOT, "state", "manifest.json")))["clips"]
         if not c.get("done") and not c.get("posted_at")]
    r = F.judge(bad + GOOD + q, G.ask)
    for name, hs in (("BAD", bad), ("GOOD", GOOD), ("QUEUE", q)):
        for h in hs:
            print(f"{name:6}| {'no verdict' if h not in r else 'pass' if r[h] is None else 'REJECT ' + r[h]} | {h}")
