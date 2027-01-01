"""ANDRE'S HOOK FILTER (24 Dec 2026): no clip is planned on a broken or senseless hook.

Asked for after "The only thing you should be focusing" (he says "...focusing on is today"),
"This is why you pushing the gas", "The first one is if you say something" and "The rich lose the rocks".
1. broken(): fixed rules, no AI. Cut-off endings (checked against what Kevin says next), missing verb, list pointers.
2. judge(): the free AI reads ONLY the hook, like a stranger, and says whether it is complete and clear.
factory/gh_planner.py calls problems() while it writes a plan and again before it saves one.
"""
import json
import os
import re

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LOW_QUEUE = 4      # with no AI verdict a clip is skipped, unless fewer clips than this are waiting
_DANGLE = {"the", "a", "an", "your", "my", "his", "her", "our", "their", "and", "or", "but", "if", "because",
           "is", "are", "was", "were", "be", "should", "can", "could", "will", "would", "must", "to", "of", "than",
           "for", "with", "from", "into", "every", "so", "as", "who", "which", "when", "where", "very"}
_BOUND = {"on", "of", "about", "than", "upon", "into"}       # he goes on with one of these = the phrase was cut
_SEEN = {}


# TOPICS THAT GOT ANDRE'S POSTS IN TROUBLE BEFORE (28 Dec 2026): Nazis, health, pharmaceutical drugs.
# Checked on EVERY word said in the clip and on the caption, not only on the hook.
_TOPIC = re.compile(r"\b(nazi\w*|hitler\w*|holocaust|gestapo|third reich|swastika\w*|auschwitz|concentration camps?|"
                    r"big pharma|pharma\w*|drugs?|drugged|medications?|medicines?|medicated|prescriptions?|antidepressants?|opioids?|"
                    r"painkillers?|vaccin\w*|covid\w*|fda|cancers?|tumou?rs?|chemo\w*|diseases?|diabet\w*|cures?|cured|curing|"
                    r"heal(?:s|ed|ing)?|detox\w*|cleanses?|vitamins?|supplements?|testosterone|weight loss|lose weight)\b", re.I)
_HEALTH = re.compile(r"\b(health|healthy|healthier|doctors?|illness\w*|sick|sickness|symptoms?|hospitals?|patients?)\b", re.I)


def sensitive(*parts):
    """The sensitive topic a clip touches, or None. One strong word is enough; everyday health words need three."""
    t = " ".join(str(p or "") for p in parts)
    m = _TOPIC.search(t)
    if m:
        return m.group(0).lower()
    h = _HEALTH.findall(t)
    return h[0].lower() if len(h) >= 3 else None


# 31 Dec 2026: promises of income, accusations and tax/investing advice never go out as a hook; and the picker's
# emergency clips (made with no AI: his raw words pasted, often the interviewer's, with "Would you try this?") wait.
_CLAIM = re.compile(r"\b(fraud\w*|scam\w*|roth|ira|401k|taxes|tax|insider|senators?|congress|get rich|"
                    r"(make|making|earn|earning|made)( over| more than)? (a |an )?\$?\d[\d,.]*|(make|making|earn|earning)( over)? a (million|billion)|"
                    r"\$?\d[\d,.]*( thousand| million)?( dollars)? (a|per|every) (day|week|month|year)|make all my money)\b", re.I)
SPARE_QUEUE = 10


def claim(hook):
    m = _CLAIM.search(text(hook))
    return m.group(0).lower() if m else None


def text(hook):
    return " ".join(str(x).strip() for x in (hook if isinstance(hook, list) else [hook or ""])).strip()


def _toks(s):
    return re.findall(r"[a-z0-9$%']+", str(s).lower().replace("\u2019", "'"))


def broken(hook, spoken=""):
    """Plain reason the hook is incomplete, or None. `spoken` = everything said inside the clip."""
    h = text(hook); t = _toks(h)
    if not t:
        return "the hook is empty"
    if t[-1] in _DANGLE:
        return f"the hook stops at '{t[-1]}', in the middle of the sentence - finish his sentence"
    m = re.search(r"(?:^|(\S+)\s+)(you|we|they|he|she|i)\s+(?!bring\b|sing\b|king\b|thing\b|swing\b)([a-z]+ing)\b", h.lower())
    if m and (m.group(1) or "") not in {"are", "were", "is", "was", "keep", "stop", "am", "without", "of", "see", "from"}:
        return f"'{m.group(2)} {m.group(3)}' is missing a verb (you ARE {m.group(3)})"
    if re.match(r"(the )?(first|second|third|next|last|other) (one|thing)\b", h.lower()) or re.match(r"(number )?one is\b", h.lower()):
        return "the hook points at a list the viewer never saw ('the first one is') - name the thing itself"
    if re.search(r"\b(our|my|this) (\w+ )?(training|program|course|seminar|coaching|mastery|membership|club|event)\b", h.lower()):
        return "the hook advertises a paid program - pick a moment that teaches something"      # 28 Dec 2026
    s, n = _toks(spoken), min(len(t), 4)
    if n >= 3:
        after = [s[i + n] for i in range(len(s) - n) if s[i:i + n] == t[-n:]]
        if after and all(a in _BOUND for a in after):
            return f"the hook cuts his sentence: he goes on '{' '.join(t[-3:])} {after[0]} ...' - finish it or pick other words"
    return None


ASK = """You are the last reader of on-screen hooks for short videos about money, success and mindset. A stranger sees ONLY
the hook for 3 seconds: no sound, no context. Judge each hook strictly on two questions.
complete: is it correct English with nothing cut off or missing? A headline needs no full sentence: "How to ...", "The secret to ...",
"Never ...", "Why you ..." are complete when their thought is finished.
clear: does a stranger understand at once what it is about? Fail riddles, metaphors that need the video, vague words
("something", "the rocks") and word salad. Do not fail a hook for being bold, simple or for not explaining the answer.
Fails: "The only thing you should be focusing" (cut off), "This is why you pushing the gas" (broken),
"The rich lose the rocks" (riddle), "How to control the mind for a million" (word salad).
Passes: "The secret to making money", "Never tell your dreams to other people", "How to control your mind".
Return JSON only: {"verdicts": [{"n": 1, "complete": true, "clear": true, "why": "short reason"}]} - one per hook, same numbers."""


def judge(hooks, ask):
    """{hook text: None if it passes, else the reason}. A hook with no verdict is left out."""
    todo = [h for h in dict.fromkeys(hooks) if h not in _SEEN]
    if todo and ask:
        try:
            r = ask([{"role": "system", "content": ASK},
                     {"role": "user", "content": "HOOKS:\n" + "\n".join(f"{i}. {json.dumps(h)}" for i, h in enumerate(todo, 1))}])
            for v in (r or {}).get("verdicts") or []:
                i = int(v.get("n", 0)) - 1
                if 0 <= i < len(todo) and isinstance(v.get("complete"), bool) and isinstance(v.get("clear"), bool):
                    ok = v["complete"] and v["clear"]
                    _SEEN[todo[i]] = None if ok else (("incomplete" if not v["complete"] else "a stranger does not understand it")
                                                      + f": {str(v.get('why', ''))[:140]}")
        except Exception as e:
            print(f"  (hook reader failed: {type(e).__name__})")
    return {h: _SEEN[h] for h in hooks if h in _SEEN}


def _waiting():
    try:
        cs = json.load(open(os.path.join(ROOT, "state", "manifest.json")))["clips"]
        return sum(1 for c in cs if not c.get("done") and not c.get("posted_at"))
    except Exception:
        return 0


def problems(clips, words, ask, final=False):
    """{slug: reason} for the clips whose hook must not be used. words = (norm, start, end, raw) of the episode."""
    out, left = {}, []
    for c in clips:
        said = ""
        if c.get("in") is not None and c.get("out") is not None:
            said = " ".join(w[3] for w in words if float(c["in"]) - 0.5 <= w[1] and w[2] <= float(c["out"]) + 0.5)
        topic = sensitive(text(c.get("hook")), said, c.get("caption"))
        why = broken(c.get("hook"), said)
        if topic:
            out[c.get("slug")] = (f"sensitive topic ('{topic}') - this page never posts Nazis, health or medicines; "
                                  "pick a DIFFERENT moment about money or success")
        elif claim(c.get("hook")):
            out[c.get("slug")] = (f"hook - '{claim(c.get('hook'))}' is an income, tax or accusation claim - "
                                  "pick a DIFFERENT moment that teaches a mindset or habit")
        elif final and "Would you try this?" in str(c.get("caption") or "") and _waiting() >= SPARE_QUEUE:
            out[c.get("slug")] = "emergency clip made without the AI - the queue is full enough to wait for a good one"
        elif why:
            out[c.get("slug")] = "hook - " + why
        else:
            left.append(c)
    got = judge([text(c.get("hook")) for c in left], ask) if left else {}
    for c in left:
        h = text(c.get("hook"))
        if h in got:
            if got[h]:
                out[c.get("slug")] = f"hook - {got[h]} - write one whole plain sentence from his own words"
        elif final and _waiting() >= LOW_QUEUE:
            out[c.get("slug")] = "hook - no second reading available now; the queue is full enough to wait"
    return out
