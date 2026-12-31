"""Every way a member's DMs go silent, simulated. No network, no key. python3 dm/test_dm_check.py"""
import json, os, sys, tempfile
sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import dm_check as C, dm_reply as R
OK = {"OFFER_URL": "https://x.y/?ref=1", "DM_AUTO": "on", "FB_PAGE_ID": "P", "FB_ACCESS_TOKEN": "T", "IG_USER_ID": "I", "KT_CTA_KEYWORDS": "WISH"}


def case(name, want, env=None, said=3, got=3, linked="I", fail=None, send=(100, "no such comment"), clips=None, dms=None):
    e = dict(OK, **(env or {})); os.environ["KT_CTA_KEYWORDS"] = e["KT_CTA_KEYWORDS"]
    root = tempfile.mkdtemp(); os.makedirs(root + "/state")
    json.dump({"clips": clips or []}, open(root + "/state/manifest.json", "w")); json.dump(dms or {}, open(root + "/state/dms.json", "w"))

    def get(url, p):
        if fail and fail[0] in url:
            raise RuntimeError(fail[1])
        if url.endswith("/media"): return {"data": [{"id": "m", "comments_count": said}]}
        if url.endswith("/comments"): return {"data": [{"id": str(k)} for k in range(got)]}
        if url.endswith("/conversations"): return {"data": []}
        return {"instagram_business_account": {"id": linked}} if linked else {}
    rows = C.check(e, R, get, lambda u, t, b: {"error": {"code": send[0], "message": send[1]}}, root)
    red = [r["id"] for r in rows if r["ok"] is False]
    assert red == want, (name, red, rows)
    assert all(r["fix"] and r["who"] for r in rows if r["ok"] is False), name
    print("PASS", name)
    return rows


now = C.datetime.now(C.timezone.utc).isoformat()
case("all good", [])
case("switch never turned on", ["switch"], {"DM_AUTO": ""})
case("no link stored", ["link"], {"OFFER_URL": ""})
r = case("captions ask a word the bot does not know", ["words"], clips=[{"cta_keyword": "BRAIN"}])
assert "WISH" in str(r) and "BRAIN" in str(r)
case("an old word on an old post is no alarm", [], clips=[{"cta_keyword": "LUCKY", "posted_at": "2026-09-13T15:32"}])
case("nothing connected", ["keys"], {"FB_PAGE_ID": ""})
case("key died after a password change", ["key"], fail=("/P", "Error validating access token: The session has been invalidated"))
case("page linked to another instagram", ["link_ig"], linked="other")
case("app in Development: comments come back empty", ["read"], got=0)
case("no comment permission", ["read"], fail=("/I/media", "(#10) Application does not have permission for this action"))
r = case("message access off on the phone", ["inbox"], fail=("conversations", "(#200) permission denied"))
assert "Allow access to messages" in str(r)
case("no message permission", ["send"], send=(230, "Requires pages_messaging permission"))
case("Meta busy is not a fault", [], fail=("conversations", "Read timed out"))
case("a real viewer was refused", ["real"], dms={"sent": {}, "errors": [{"at": now, "comment": "c", "error": "(#200) permission"}]})
assert C.summary(case("a real DM went out", [], dms={"sent": {"c": {"sent_at": now}}, "errors": []})) == "proven"
assert "EAAB" not in C._safe("access_token=EAABsecretsecretsecretsecret bad EAABsecretsecretsecretsecret")
C.OUT = tempfile.mkdtemp() + "/dms.json"
for e_, want_ in (({}, "off"), ({"FB_ACCESS_TOKEN": "T", "DM_AUTO": "off"}, "off"), ({"FB_ACCESS_TOKEN": "T"}, "red")):
    json.dump({"sent": {}}, open(C.OUT, "w")); C.auto(e_, R)
    assert json.load(open(C.OUT))["health"]["status"] == want_, (e_, want_)
print("PASS quiet for a member not connected yet, or off on purpose; red when connected and switched off")
os.environ.update(OK, DM_TEXT="Hi {name} here: {link}")
import unittest.mock as M
with M.patch.object(R, "_get", return_value={"data": []}), M.patch.object(R, "save"):
    assert R.run() == 0
print("PASS a stray { in their own DM text no longer stops the bot\nALL PASS")
