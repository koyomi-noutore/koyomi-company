"""departments/production/koyomi_notes_1227.md の状態「未」の行を、YouTube の説明欄・題名に反映する（2026-12-27 定例C の残り）。
  python3 scripts/custom/koyomi_notes_1227_apply.py [--limit 40] [--dry]
videos.update は1本50。snippet を読んでから説明欄の先頭と題名だけを変える（status・publishAt には触らない）。quotaExceeded で止まる。
"""
import datetime, json, re, sys, urllib.error, urllib.request
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
import koyomi_note as K
import youtube_upload as U

MD = ROOT / "departments/production/koyomi_notes_1227.md"
JST = datetime.timezone(datetime.timedelta(hours=9))
B = "https://www.googleapis.com/youtube/v3/videos?part=snippet"


def main():
    dry = "--dry" in sys.argv
    limit = int(sys.argv[sys.argv.index("--limit") + 1]) if "--limit" in sys.argv else 100
    folder = {}
    for f in ROOT.glob("outputs/**/upload.json"):
        try:
            folder[json.loads(f.read_text(encoding="utf-8"))["video_id"]] = f.parent
        except (ValueError, KeyError):
            pass
    lines = MD.read_text(encoding="utf-8").split("\n")
    todo = [(i, [c.strip() for c in l.split("|")[1:-1]]) for i, l in enumerate(lines) if "| 未 |" in l][:limit]
    tok = U.access_token()

    def call(url, body=None):
        r = urllib.request.Request(url, data=json.dumps(body).encode() if body else None, method="PUT" if body else "GET",
                                   headers={"Authorization": "Bearer " + tok, "Content-Type": "application/json; charset=UTF-8"})
        return json.load(urllib.request.urlopen(r, timeout=60))

    n = 0
    for i, (when, vid, kind, _, note, titles) in todo:
        new = titles.split(" → ")[-1]
        day = when[:10]
        probs = K.note_problems(note, folder.get(vid), vid) + K.title_problems(new)
        if probs:
            sys.exit(f"{vid} {probs}")
        if dry:
            print(when, vid, new)
            continue
        sn = call(f"{B}&id={vid}")["items"][0]["snippet"]
        body = {"id": vid, "snippet": {k: sn[k] for k in ("title", "description", "tags", "categoryId", "defaultLanguage", "defaultAudioLanguage") if k in sn}}
        desc = K.compose(sn["description"], note)
        old_note = "一言の直し" if sn["description"].startswith(K.PREFIX) else "一言なし"   # 監査の直し（反映済みの書き直し）もある
        body["snippet"].update(title=new, description=desc)
        try:
            call(B, body)
        except urllib.error.HTTPError as e:
            print("HTTP", e.code, vid, e.read()[:400])
            break
        n += 1
        K.record(folder.get(vid), vid, day, note, new)
        f = folder.get(vid)
        if f and (f / "description.md").exists():
            x = (f / "description.md").read_text(encoding="utf-8")
            x = K.DESC_BLOCK.sub(lambda m: m.group(1) + desc + m.group(3), x, count=1)
            x = re.sub(r"(^## タイトル.*?\n```\n)(.*?)(\n```)", lambda m: m.group(1) + new + m.group(3), x, count=1, flags=re.S | re.M)
            (f / "description.md").write_text(x, encoding="utf-8")
        lines[i] = lines[i].replace("| 未 |", "| 済 |", 1)
        MD.write_text("\n".join(lines), encoding="utf-8")
        now = datetime.datetime.now(JST).strftime("%Y-%m-%d %H:%M")
        with open(ROOT / "logs/video_changes.md", "a", encoding="utf-8") as fh:
            fh.write(f"| {now} | {vid} | {when[5:]} 公開予定の{kind} | 説明欄の先頭に一言・題名 | {old_note} → 「{note[:24]}…」／題名「{sn['title'].replace('|', '｜')}」→「{new}」 "
                     "| 12/27 定例 C（独自性の守り・CEO承認） | — | 制作部 |\n")
    print("updated", n, "/ 残り", sum("| 未 |" in l for l in lines))


if __name__ == "__main__":
    main()
