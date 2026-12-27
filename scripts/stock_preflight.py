"""まだ公開されていない動画（非公開・予約済み）を全部点検する（2026-11-29 CEO）。
①声に渡した文の記録に「だい○もん」が無いか（scripts/preflight.voice_problems）
②このチャンネル自身の動画の、YouTube 上の実際のサムネ（Data API の thumbnails の URL から取り直す）が、
  入っている（手元の thumbnail.jpg と同じ絵か）・左右同じ（thumb_same_check）・右下に文字なし（thumb_badge_check）
ショートのサムネは0秒目の画面なので②の左右・右下は対象外（入っているかだけ、手元の thumb0.jpg と比べる）。
使い方：python3 scripts/stock_preflight.py [出力md]   → 表を書く（既定 departments/production/2026-11-29_preflight_stock.md）
"""
import sys as _sys, pathlib as _pl; _sys.path.insert(0, str(_pl.Path(__file__).resolve().parent))
from koyomi_paths import WORK_ROOT   # 作業ファイルの置き場所（2026-12-20）
import json
import sys
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import youtube_upload as U
import preflight as PF
import thumb_same_check as Tc
import thumb_badge_check as Tb
from PIL import Image, ImageChops, ImageStat

OUT = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "departments/production/2026-11-29_preflight_stock.md"
TMP = WORK_ROOT / "stock_thumbs"
TMP.mkdir(parents=True, exist_ok=True)


def api(path, tok):
    req = urllib.request.Request("https://www.googleapis.com/youtube/v3/" + path, headers={"Authorization": "Bearer " + tok})
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.load(r)


def folders():
    m = {}
    for f in ROOT.glob("outputs/**/upload.json"):
        if "prototypes" in f.parts or "old" in f.parent.name:
            continue
        try:
            j = json.loads(f.read_text(encoding="utf-8"))
        except Exception:
            continue
        if j.get("video_id"):
            m[j["video_id"]] = (f.parent, bool(j.get("short")) or f.parent.name in ("short", "short2"))
    return m


def diff(a, b):
    A = a.convert("RGB").resize((320, 180)); B = b.convert("RGB").resize((320, 180))
    return round(sum(ImageStat.Stat(ImageChops.difference(A, B)).mean) / 3, 1)


def main():
    tok = U.access_token()
    up = api("channels?part=contentDetails&mine=true", tok)["items"][0]["contentDetails"]["relatedPlaylists"]["uploads"]
    ids, page = [], ""
    while True:
        r = api(f"playlistItems?part=contentDetails&maxResults=50&playlistId={up}" + (f"&pageToken={page}" if page else ""), tok)
        ids += [x["contentDetails"]["videoId"] for x in r["items"]]
        page = r.get("nextPageToken")
        if not page:
            break
    vids = []
    for k in range(0, len(ids), 50):
        vids += api("videos?part=snippet,status&id=" + ",".join(ids[k:k + 50]), tok)["items"]
    loc = folders()
    rows = []
    for v in vids:
        st = v["status"]
        if st.get("privacyStatus") == "public":
            continue
        vid = v["id"]; title = v["snippet"]["title"]; pa = st.get("publishAt", "")
        f, short = loc.get(vid, (None, None))
        if short is None:
            short = "#" in title or "1問" in title
        voice = "記録なし（手元のフォルダ不明）" if f is None else ("；".join(PF.voice_problems(f)) or "OK")
        th = v["snippet"].get("thumbnails", {})
        url = (th.get("maxres") or th.get("standard") or th.get("high") or {}).get("url")
        has, same, badge = "なし", "-", "-"
        if url:
            try:
                p = TMP / f"{vid}.jpg"
                p.write_bytes(urllib.request.urlopen(url, timeout=60).read())
                im = Image.open(p)
                if not short:
                    im.convert("RGB").resize((1280, 720)).save(p)
                    ok1, d = Tc.check(p); ok2, n, why = Tb.check(p)
                    same = f"{'OK' if ok1 else 'NG'}（差{d}）"; badge = f"{'OK' if ok2 else 'NG'}（{n}）"
                    local = (f / "thumbnail.jpg") if f is not None else None
                    if local and local.exists():
                        dd = diff(im, Image.open(local))
                        has = f"自作（手元と一致 差{dd}）" if dd < 12 else f"手元と不一致（差{dd}）"
                        # YouTube の画像は再圧縮で左右の差が 4〜6 に上がることがある。手元と一致し、手元が合格なら左右同じと判断（2026-11-29 監査の判断）
                        if dd < 12 and not ok1 and Tc.check(local)[0]:
                            same = f"OK（YouTube {d}・手元 {Tc.check(local)[1]} 合格）"
                    else:
                        has = "手元のサムネなし"
                else:
                    t0 = (f / "thumb0.jpg") if f is not None else None
                    has = "0秒目（対象外）" + (f" 手元thumb0と差{diff(im, Image.open(t0))}" if t0 and t0.exists() else "")
            except Exception as e:
                has = f"取得失敗 {str(e)[:60]}"
        bad = (voice != "OK" and not voice.startswith("記録なし")) or "NG" in same or "NG" in badge or has.startswith(("なし", "手元と不一致", "手元のサムネなし"))
        rows.append((pa or "（予約なし）", vid, "ショート" if short else "長尺", f.relative_to(ROOT) if f else "-", title, voice, has, same, badge, "要修正" if bad else "OK"))
    rows.sort(key=lambda r: (r[0] == "（予約なし）", r[0]))
    L = ["# 在庫の点検（まだ公開されていない動画）2026-11-29", "",
         "scripts/stock_preflight.py で作成（YouTube Data API で非公開・予約の動画を全部取り、実際のサムネを取り直して確かめた）。",
         "①声＝声に渡した文の記録（回のフォルダの json/md・作業フォルダの voice*.json）に「だい○もん」が無いか。②サムネ＝YouTube 上の実際のサムネで、入っているか（手元と一致）・左右同じ・右下に文字なし。ショートのサムネは0秒目の画面なので左右・右下は対象外。", "",
         f"全 {len(rows)} 本、要修正 {sum(r[-1] == '要修正' for r in rows)} 本。予約日時の近い順。", "",
         "| 予約（UTC） | 動画ID | 種類 | フォルダ | タイトル | ①声 | サムネが入っているか | ②左右 | ③右下 | 判定 |", "|---|---|---|---|---|---|---|---|---|---|"]
    for r in rows:
        L.append("| " + " | ".join(str(x).replace("|", "／") for x in r) + " |")
    OUT.write_text("\n".join(L) + "\n", encoding="utf-8")
    print(OUT, len(rows), "本", sum(r[-1] == "要修正" for r in rows), "要修正")


if __name__ == "__main__":
    main()
