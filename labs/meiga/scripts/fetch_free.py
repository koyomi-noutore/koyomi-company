"""無料の素材（ウィキメディア・コモンズ）を、ライセンスを確かめてから取ってくる。2026-12-27（RULEBOOK L-13）。
- 使ってよいのは：パブリックドメイン（PD・PDM）、CC0。CC BY / CC BY-SA は出典を説明欄に書く前提で取る（credits.json に記録）。
- それ以外（NC・ND・不明）は取らない。
使い方：python3 -I scripts/fetch_free.py <素材リスト.json> <保存フォルダ>
素材リスト：[{"key": "beroud", "file": "File:…jpg"} または {"key": …, "search": "検索語"}, …]
"""
import json, os, sys, urllib.parse, urllib.request

API = "https://commons.wikimedia.org/w/api.php"
UA = {"User-Agent": "meiga-lab/1.0 (art history channel research; contact via repository)"}
OK = ("public domain", "pd", "cc0", "cc by", "cc-by")
NG = ("nc", "nd")

def api(params):
    q = API + "?" + urllib.parse.urlencode(dict(params, format="json"))
    with urllib.request.urlopen(urllib.request.Request(q, headers=UA), timeout=40) as r:
        return json.load(r)

def info(params, width):
    d = api(dict(params, action="query", prop="imageinfo", iiprop="url|size|extmetadata", iiurlwidth=width))
    out = []
    for p in (d.get("query", {}).get("pages", {}) or {}).values():
        ii = (p.get("imageinfo") or [{}])[0]; m = ii.get("extmetadata", {})
        g = lambda k: (m.get(k, {}) or {}).get("value", "")
        out.append({"title": p.get("title"), "url": ii.get("thumburl") or ii.get("url"), "w": ii.get("width"), "h": ii.get("height"),
                    "license": g("LicenseShortName"), "artist": g("Artist"), "date": g("DateTimeOriginal"), "desc": g("ImageDescription")[:200],
                    "page": ii.get("descriptionurl")})
    return out

def allowed(lic):
    l = (lic or "").lower()
    return any(k in l for k in OK) and not any(f"-{k}" in l or f" {k}" in l for k in NG)

def main(listfile, outdir):
    os.makedirs(outdir, exist_ok=True); items = json.load(open(listfile, encoding="utf-8")); credits = {}
    for it in items:
        width = it.get("width", 2000)
        cands = info({"titles": it["file"]}, width) if "file" in it else \
            info({"generator": "search", "gsrnamespace": 6, "gsrsearch": it["search"], "gsrlimit": 8}, width)
        cands = [c for c in cands if c.get("url") and allowed(c["license"])]
        if not cands:
            print("見つからない／使えない:", it["key"]); continue
        c = cands[0]; ext = os.path.splitext(urllib.parse.urlparse(c["url"]).path)[1].lower() or ".jpg"
        path = os.path.join(outdir, it["key"] + ext)
        with urllib.request.urlopen(urllib.request.Request(c["url"], headers=UA), timeout=120) as r, open(path, "wb") as f:
            f.write(r.read())
        credits[it["key"]] = dict(c, file=os.path.basename(path)); print("OK", it["key"], c["title"], c["license"])
    json.dump(credits, open(os.path.join(outdir, "credits.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)

if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
