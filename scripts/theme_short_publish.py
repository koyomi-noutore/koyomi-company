"""監査に合格した季節のテーマの1問ショートを、非公開でアップロード→予約→サムネ確認→入れ替え元の予約を外す（2026-12-21）。
  python3 scripts/theme_short_publish.py <計画json> <名前,名前...> [--old old.json] [--dry-run]
  old.json：{"x01_A": "入れ替え元の動画ID", ...}（予約を外して非公開のまま残す。削除しない）
各フォルダに audit_passed が無ければ飛ばす。結果は logs/video_changes.md に1行ずつ書き、関連動画（CEOがStudioで入れる分）の一覧を
<計画jsonの隣>/related_<日付>.tsv に追記する。
"""
import datetime, json, os, subprocess, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
YT = "/home/user/.koyomi_tools/yt.py"
LOG = ROOT / "logs/video_changes.md"


def jst(utc):
    t = datetime.datetime.fromisoformat(utc.replace("Z", "+00:00")) + datetime.timedelta(hours=9)
    return f"{t.month}/{t.day} {t.hour}:{t:%M}"


def book(U, vid, utc):
    """予約を入れて、入っているか確かめる（videos.list/update だけ。予定表シートの同期は search の割り当てを使うので、ここではしない）。"""
    import urllib.request
    import auto_schedule
    auto_schedule.check_short_time(utc)   # 2026-12-27：ショートは1日1本（13:00）
    H = {"Authorization": "Bearer " + U.access_token(), "Content-Type": "application/json"}
    base = "https://www.googleapis.com/youtube/v3/videos"
    s = json.load(urllib.request.urlopen(urllib.request.Request(f"{base}?part=status&id={vid}", headers=H)))["items"][0]["status"]
    assert s["privacyStatus"] == "private", vid
    st = {k: s[k] for k in ["embeddable", "license", "publicStatsViewable", "selfDeclaredMadeForKids", "containsSyntheticMedia"] if k in s}
    st.update(privacyStatus="private", publishAt=utc)
    urllib.request.urlopen(urllib.request.Request(f"{base}?part=status", data=json.dumps({"id": vid, "status": st}).encode(), headers=H, method="PUT"))
    import time
    for _ in range(6):
        time.sleep(10)
        s = json.load(urllib.request.urlopen(urllib.request.Request(f"{base}?part=status&id={vid}", headers=H)))["items"][0]["status"]
        if s.get("publishAt", "").replace(".000Z", "Z") == utc:
            return
    raise SystemExit(f"予約が入っていない {vid}")


def main():
    a = sys.argv[1:]
    plan = {x["name"]: x for x in json.loads(Path(a[0]).read_text(encoding="utf-8"))}
    names = a[1].split(",")
    old = json.loads(Path(a[a.index("--old") + 1]).read_text(encoding="utf-8")) if "--old" in a else {}
    moves = json.loads(Path(a[a.index("--moves") + 1]).read_text(encoding="utf-8")) if "--moves" in a else {}
    dry = "--dry-run" in a
    os.environ["KOYOMI_NO_SCHEDULE"] = "1"
    import youtube_upload as U
    import preflight
    import short_thumb0
    lines = []
    rel = Path(a[0]).parent / f"related_{datetime.date.today():%m%d}.tsv"
    for n in names:
        j = plan[n]
        folder = ROOT / j["out"] / n
        if not (folder / "audit_passed").exists():
            print(n, "audit_passed が無い。飛ばす"); continue
        if dry:
            print(n, "→", jst(j["utc"]), "old=", old.get(n), "→", jst(moves[old[n]]) if old.get(n) in moves else "外すだけ"); continue
        o0 = old.get(n)
        if o0:
            import urllib.request
            H = {"Authorization": "Bearer " + U.access_token()}
            st = json.load(urllib.request.urlopen(urllib.request.Request(f"https://www.googleapis.com/youtube/v3/videos?part=status&id={o0}", headers=H)))["items"][0]["status"]
            if st.get("publishAt", "").replace(".000Z", "Z") != j["utc"]:
                print(n, "元の動画の予約が枠と違う。飛ばす", o0, st.get("publishAt")); continue
        up = folder / "upload.json"
        if not up.exists():
            U.upload(folder, short=True)
        vid = json.loads(up.read_text(encoding="utf-8"))["video_id"]
        try:
            book(U, vid, j["utc"])
        except SystemExit as e:
            print(n, e); continue
        try:
            thumb_st = preflight.gate_scheduled_thumb(vid, folder, when=j["utc"])
        except SystemExit as e:
            print(n, e); continue
        now = (datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(hours=9)).strftime("%Y-%m-%d %H:%M")
        title = j["title"].split(" #")[0]
        lines.append(f"| {now} | {vid} | 新規・ショート 1問（{title}・冒頭{j['variant']}・{j['tag']}） | 非公開でアップロードし公開の予約を入れた（サムネの表示の確認：{thumb_st}） | 予約なし → {jst(j['utc'])} | {j.get('note') or '12/21 事業部長指示 ■B：ショートは1/1まで季節のテーマの間違い探し（' + j['tag'] + '）'} | 2027-01-05（冒頭A/B）※12/26〜は冒頭テスト① | 制作部 |")
        with open(rel, "a", encoding="utf-8") as f:
            f.write(f"{vid}\t{j['slot']}\t{title}\thttps://youtu.be/{j['long_id']}\t{j['theme']}\n")
        o = old.get(n)
        if o and o in moves:
            book(U, o, moves[o])
            short_thumb0.redate(o, moves[o])
            lines.append(f"| {now} | {o} | 予約済み・ショート（{j['slot']} の元の予約） | 公開の予約を移した（非公開のまま） | {jst(j['utc'])} → {jst(moves[o])} | 12/21 事業部長指示 ■B：枠を季節のテーマのショート（新：{vid}）に入れ替え。割り当て表（departments/production/shorts_1222/schedule_0104_0131.md）の枠へ移した | — | 制作部 |")
        elif o:
            preflight.unbook(o)
            short_thumb0.redate(o, None)
            lines.append(f"| {now} | {o} | 予約済み・ショート（{j['slot']} の元の予約） | 予約を外した（非公開のまま。削除はしない） | {jst(j['utc'])} → 予約なし | {('12/21 事業部長指示：その枠に間違い探しのショート（新：' + vid + '）を予約したため外した。文字のクイズは移さず、非公開のまま残す（削除しない）') if j.get('note') else '12/21 事業部長指示 ■B：枠を季節のテーマのショート（新：' + vid + '）に入れ替え。1/4以降の空き枠へ移す（移す先は割り当て表で決める）'} | — | 制作部 |")
        print(n, vid, jst(j["utc"]), "old", o, flush=True)
        with open(LOG, "a", encoding="utf-8") as f:
            f.write("\n".join(lines) + "\n")
        lines = []


if __name__ == "__main__":
    main()
