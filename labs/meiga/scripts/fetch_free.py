"""無料の素材（ウィキメディア・コモンズ）を、ライセンスを確かめてから取ってくる。2026-12-27（RULEBOOK L-13）。
- 使ってよいのは：パブリックドメイン（PD・PDM）、CC0。CC BY / CC BY-SA は出典を説明欄に書く前提で取る（credits.json に記録）。
- それ以外（NC・ND・不明）は取らない。
使い方：python3 -I scripts/fetch_free.py <素材リスト.json> <保存フォルダ>
素材リスト：[{"key": "beroud", "file": "File:…jpg"} または {"key": …, "search": "検索語"}, …]
"""
import json, os, sys, time, urllib.error, urllib.parse, urllib.request

API = "https://commons.wikimedia.org/w/api.php"
UA = {"User-Agent": "meiga-lab/1.0 (art history channel research; contact via repository)"}
OK = ("public domain", "pd", "cc0", "cc by", "cc-by")
NG = ("nc", "nd")

def get(url, timeout=60):
    """混んでいると言われたら（429）、待ってからやり直す。コモンズに負担をかけないよう、毎回少し間を空ける。"""
    for k in range(6):
        time.sleep(2.0)
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=timeout) as r:
                return r.read()
        except urllib.error.HTTPError as e:
            if e.code not in (429, 503): raise
            wait = int(e.headers.get("Retry-After") or 0) or 10 * (k + 1); print("  混雑のため待つ", wait, "秒"); time.sleep(wait)
    raise RuntimeError("取れなかった: " + url)

def api(params):
    return json.loads(get(API + "?" + urllib.parse.urlencode(dict(params, format="json")), 40))

def info(params, width):
    d = api(dict(params, action="query", prop="imageinfo", iiprop="url|size|extmetadata", iiurlwidth=width))
    out = []
    for p in (d.get("query", {}).get("pages", {}) or {}).values():
        ii = (p.get("imageinfo") or [{}])[0]; m = ii.get("extmetadata", {})
        g = lambda k: (m.get(k, {}) or {}).get("value", "")
        # 縮小版は thumb.wikimedia.org から配られる（許可していない）。原寸が30MB以下なら原寸（upload.wikimedia.org）を取り、手元で縮める。
        big = (ii.get("size") or 0) > 30_000_000
        out.append({"title": p.get("title"), "url": (ii.get("thumburl") if big else ii.get("url")), "size": ii.get("size"), "w": ii.get("width"), "h": ii.get("height"),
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
        data = get(c["url"], 120)
        with open(path, "wb") as f: f.write(data)
        credits[it["key"]] = dict(c, file=os.path.basename(path)); print("OK", it["key"], c["title"], c["license"])
    json.dump(credits, open(os.path.join(outdir, "credits.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)

if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
