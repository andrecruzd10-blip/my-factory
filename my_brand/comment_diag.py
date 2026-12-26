"""Read-only: how many comments Instagram counts vs how many it hands to the app. Prints counts, never names or texts."""
import os, re, requests
G = "https://graph.facebook.com/"
ig, page = os.environ["IG_USER_ID"], os.environ["FB_PAGE_ID"]
toks = {"page": os.environ["FB_ACCESS_TOKEN"], "ig": os.environ["IG_ACCESS_TOKEN"]}
kws = [k.strip().upper() for k in os.environ["KT_CTA_KEYWORDS"].split(",")]
hit = lambda t: any(re.search(r"(?<![A-Z0-9])" + k + r"(?![A-Z0-9])", (t or "").upper()) for k in kws)
def get(v, path, tok, **p):
    try:
        j = requests.get(G + v + "/" + path, params={**p, "access_token": tok}, timeout=30).json()
    except Exception as e:
        return {"error": {"message": type(e).__name__}}
    return j
def err(j): return re.sub(r"[A-Za-z0-9]{40,}", "...", str(j["error"].get("message")))[:160] + f" code {j['error'].get('code')}"
print("same token:", toks["page"] == toks["ig"])
for n, t in toks.items():
    j = get("v21.0", "debug_token", t, input_token=t)
    d = j.get("data", {})
    print(n, "type", d.get("type"), "valid", d.get("is_valid"), "scopes", d.get("scopes"), err(j) if "error" in j else "")
for v in ("v21.0", "v24.0"):
    for n, t in toks.items():
        m = get(v, f"{ig}/media", t, fields="id,timestamp,comments_count,like_count,is_comment_enabled", limit=6)
        if "error" in m: print(v, n, "media", err(m)); continue
        for x in m["data"]:
            for fields in ("id,text,timestamp,hidden,replies.limit(50){id,text,timestamp}", "id"):
                c = get(v, f"{x['id']}/comments", t, fields=fields, limit=50)
                if "error" in c: print(v, n, x["id"], "comments", err(c)); continue
                cs = c["data"]; rs = [r for q in cs for r in (q.get("replies") or {}).get("data", [])]
                print(v, n, x["timestamp"][:16], "says", x.get("comments_count"), "likes", x.get("like_count"), "| top", len(cs), "replies", len(rs),
                      "| keyword top", sum(hit(q.get("text")) for q in cs), "in replies", sum(hit(r.get("text")) for r in rs),
                      "hidden", sum(bool(q.get("hidden")) for q in cs), "no text", sum("text" not in q for q in cs), "next", bool((c.get("paging") or {}).get("next")), "times", [q.get("timestamp", "")[5:16] for q in cs])
s = get("v21.0", f"{page}/subscribed_apps", toks["page"]); print("page subscription:", err(s) if "error" in s else [a.get("subscribed_fields") for a in s["data"]])

for v in ("v24.0", "v25.0"):
    m = get(v, f"{ig}/media", toks["page"], fields="id,comments_count,total_comments_count,comments.limit(50){id,text,timestamp}", limit=5)
    if "error" in m: print(v, "nested", err(m)); m = get(v, f"{ig}/media", toks["page"], fields="id,comments_count,comments.limit(50){id,text,timestamp}", limit=5)
    for x in m.get("data", []): print(v, "nested says", x.get("comments_count"), "total", x.get("total_comments_count"), "got", len((x.get("comments") or {}).get("data", [])))
c = get("v24.0", "18087042860364133", toks["page"], fields="id,timestamp,hidden,like_count,replies{id}"); print("v24 known comment by id:", err(c) if "error" in c else {k: c[k] for k in ("timestamp", "hidden", "like_count") if k in c} | {"replies": len((c.get("replies") or {}).get("data", []))})
m = get("v24.0", f"{ig}/conversations".replace(ig, page), toks["page"], platform="instagram", fields="id", limit=20); print("v24 conversations:", err(m) if "error" in m else len(m["data"]))
