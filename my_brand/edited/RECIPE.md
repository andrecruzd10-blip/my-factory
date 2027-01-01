# Edited clips ("stamp" style)

One film = one clip from the queue, rebuilt with drawings, words that land when Kevin says them, and Kevin cut out on paper backgrounds. Vertical 1080x1920, 30 fps. The approved first film is `example_scenes.js`; `example_closeup.js` (Kevin close up) and `example_stage.js` (Kevin on stage, crop + ledge) show the two other cases.

## Rules
- On-screen text is only what Kevin says at that moment. Skipping words is fine, adding is not. The hook is his words and is complete at frame 0.
- Same filters as every clip: no Nazis, health or medicines; no income or crypto claims. A posted clip is never re-cut.
- Draw everything. No photos from the web, no logos, no portraits or cartoons of real people: a famous name appears only as type.
- Show the member the finished video and get a yes BEFORE changing the queue.
- Never fetch or print FACTORY_KEY. The workflow does the decrypting.

## Steps
1. **Choose.** `git pull --rebase`, then read `state/manifest.json`: queued, not posted, not held. Best are stories with objects or places one can draw. The clip's plan in `factory/plans/` has the episode id and the times. Check the story's words again with `my_brand/hook_filter.py` rules.
2. **Get clean footage** (8-9 min). Make a temporary key pair outside the repo (`openssl genrsa -out k.pem 3072; openssl rsa -in k.pem -pubout -out pub.pem`). Branch `claude/edit-cut` from main with `edit/request.json` = `{"cuts":[{"id":"EPISODE","start":58,"len":73}]}` and `edit/pub.pem`; push. `edited_clip.yml` puts `edit_<id>.enc` and `.key` on release `previews`. Read that workflow for the exact cipher, download, open with `k.pem`, save as `raw.mp4` in a work folder outside the repo.
3. **Words.** In the work folder: `python3 <repo>/my_brand/edited/edit.py words` writes `words.json`. If a word looks odd, listen again before drawing it.
4. **Look at the footage** (a contact sheet, one frame a second): when is Kevin visible, is he centred, is there a mic, are there burned-in titles?
5. **Write `scenes.js`** in the work folder: `const FILM={...}` and `function scene(s)`, s = seconds of the footage.
   - `keep`: pieces that stay (cut pauses over 0.5 s, between words). `kevin`: when he is shown. `flash`: scene changes. `sfx`: sounds.
   - `crop:[x,y,w,h]` in source pixels, when he is small or the source is not 1920x1080; keep w:h near 1.24. Wide stage shot: add `ledge()` after `kevin()` to hide the ragged bottom.
   - New scene every 2-4 s. Alternate gold / cream / navy. Kevin about 30-40 % of the time, drawings the rest; the last scene is the payoff.
   - Text between y 250 and 1570, at most about 950 px wide. Do not reuse a lib.js name (G, W, H, ...) as a constant.
   - Drawings ready in `lib.js`: stamp, bank, motorhome, coin, book, envelope, star, sky, comet, ladder, tree, acorn, matchbook, die, pin, mic, eye, ledge. Add new reusable ones there.
6. `edit.py matte` (add mic boxes if a hole shows by the mic), then `edit.py shots 1.2 5 9 ...` and LOOK at `shots.jpg`. Fix, repeat.
7. `edit.py render "Name.mp4"` once. Check a contact sheet and the sound, then send it to the member and ask.
8. **After the yes:** branch `claude/edit-up` with `edit/up/<BRAND>--<slug>_<sec>s.mp4`; when it is on release `media`, compare it with the local file, then change `file`, `bytes` and, if needed, the caption in `state/manifest.json`. Keep its date and time. Check again right before the push that it is still not posted.
9. **Clean up:** push branch `claude/edit-clean` only after the footage is downloaded.

**Automatic version:** `auto.py` + `auto.js`, run by `.github/workflows/stamp.yml` every 4 hours for clips dated after `after` in `auto.json`. Monthly new drawings: `DRAWINGS.md`.

Budget: about 4 edited clips a week, one new chat per clip.
