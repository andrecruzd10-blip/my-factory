# Monthly: new drawings for the automatic stamp style

Goal: about 15 new drawings a month, so the clips do not repeat themselves.

1. `git pull --rebase`. Read `wanted.json` (made by the clips themselves): `miss` = words Kevin says that have no drawing, most frequent first; `used` = how often each drawing came out. Too few clips yet? Read the captions of the queued clips in `state/manifest.json` instead.
2. Choose: about 10 for the most frequent words that are a THING one can draw and mean the same in any sentence, and about 5 second versions of the most used drawings (money, success, mind, goals).
3. Draw them in `auto.js`, inside `const D={...}`, in the same style: flat colours from the palette, INK outline of 8-9 px (`sw(9)`, `F(colour)`), inside about -330..330, centred on 0,0, `k` = seconds since it came in (a small movement is enough). They must read on cream and on light blue.
4. Give each one its words in `STRONG` (`auto.py`). Plain words only, and only when the drawing fits every usual meaning: "match" once drew a matchbook for "a vibrational match". A second version goes in `VARIANTS`, e.g. `"trophy": ["trophy", "medal"]`.
5. Look: `python3 my_brand/edited/sheet.py /tmp/new.jpg name1 name2 ...`. Redraw whatever a stranger would not recognise at once. Then the whole sheet once, without names.
6. Check that it still runs: `python3 -c "import sys;sys.path.insert(0,'my_brand/edited');import auto"`, and that every name in STRONG, WEAK and VARIANTS exists in `D` (`my_brand/edited/test_drawings.py`).
7. In `wanted.json` remove the words that now have a drawing. Commit, push to main. Send the member the sheet of the new ones.

Never: photos or pictures from the web, logos or brands, real people or known characters, health or medicine (pills, syringes, hospitals), Nazis or any political symbol, weapons, drugs.
