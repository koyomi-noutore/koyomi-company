"""監査に合格した1問ショート（outputs/2026-12-19_shorts/sNN_A）を、非公開でアップロードして予約する（2026-12-19 定例）。

  python3 scripts/one_short_publish.py <番号,番号,...>      # 例：1,2,3
  python3 scripts/one_short_publish.py <番号,...> --dry-run   # 何をするかだけ表示

やること（1本ずつ）：
  1. outputs/2026-12-19_shorts/sNN_A/audit_passed があるか確かめる（無ければその1本は飛ばす。監査に合格するまで予約しない）
  2. youtube_upload.upload(short=True) で非公開アップロード（予約はしない：KOYOMI_NO_SCHEDULE=1。サムネは0秒目の画面・カテゴリ27・再生リスト）
  3. 予約：/home/user/.koyomi_tools/yt.py（予定表のシートも直す）
  4. plan.json の replaces（古い3問ショート）があれば、その予約を外す（非公開のまま。削除はしない。unbook.py）
  5. logs/video_changes.md に1行ずつ記録
予約の日時・題名・入れ替え元は departments/production/shorts_1219/plan.json。冒頭は A（B は承認後）。
"""
import datetime
import json
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
PLAN = json.loads((ROOT / "departments/production/shorts_1219/plan.json").read_text(encoding="utf-8"))
YT = "/home/user/.koyomi_tools/yt.py"
UNBOOK = "/tmp/claude-0/s/875598834620/scratchpad/me/unbook.py"
LOG = ROOT / "logs/video_changes.md"


def jst(utc):
    t = datetime.datetime.fromisoformat(utc.replace("Z", "+00:00")) + datetime.timedelta(hours=9)
    return f"{t.month}/{t.day} {t.hour}:{t.minute:02d}"


def booked(vid, utc):
    """videos.list で publishAt が入っているか確かめる。"""
    import urllib.request
    import youtube_upload as U
    req = urllib.request.Request(f"https://www.googleapis.com/youtube/v3/videos?part=status&id={vid}", headers={"Authorization": "Bearer " + U.access_token()})
    st = json.load(urllib.request.urlopen(req))["items"][0]["status"]
    return st.get("publishAt", "").replace(".000Z", "Z") == utc


def main():
    a = sys.argv[1:]
    dry = "--dry-run" in a
    nums = [int(x) for x in a[0].split(",")]
    variant = "A"
    os.environ["KOYOMI_NO_SCHEDULE"] = "1"
    import youtube_upload as U
    lines = []
    for n in nums:
        j = next(x for x in PLAN if x["n"] == n)
        import auto_schedule
        auto_schedule.check_short_time(j["utc"])   # 2026-12-27：ショートは1日1本（13:00）
        folder = ROOT / "outputs/2026-12-19_shorts" / f"s{n:02d}_{variant}"
        if not (folder / "audit_passed").exists():
            print(f"s{n:02d}：監査合格（audit_passed）が無いので飛ばす")
            continue
        if (folder / "upload.json").exists():
            vid = json.loads((folder / "upload.json").read_text(encoding="utf-8"))["video_id"]
            print(f"s{n:02d}：アップロード済み {vid}")
        elif dry:
            print(f"s{n:02d}：アップロード→{j['utc']}（{jst(j['utc'])}）に予約。入れ替え元={j.get('replaces')}")
            continue
        else:
            U.upload(folder, short=True)
            vid = json.loads((folder / "upload.json").read_text(encoding="utf-8"))["video_id"]
        r = subprocess.run(["python3", YT, f"{vid}={j['utc']}"])
        if r.returncode != 0 and not booked(vid, j["utc"]):   # yt.py のシート同期が上限で失敗しても、YouTube に予約が入っていれば先へ進む
            print(f"s{n:02d}：予約が入っていない（{vid}）。止める")
            continue
        try:   # 2026-12-22：予約のあと logs/short_thumbs.csv に足して⑪を確かめる
            import preflight
            preflight.gate_scheduled_thumb(vid, folder, when=j["utc"])
        except SystemExit as e:
            print(f"s{n:02d}：{e}")
            continue
        now = (datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(hours=9)).strftime("%Y-%m-%d %H:%M")
        scene = json.loads((folder / "clip.json").read_text(encoding="utf-8"))
        lines.append(f"| {now} | {vid} | 新規・ショート 1問（{j['title'].split(' #')[0]}・冒頭{variant}） | 1問の型で作って非公開アップロードし、公開の予約を入れた | 予約なし → {jst(j['utc'])} | 12/19 定例 ■1・■2：今の型（1問・45秒以内・コメント→左下の長尺→登録のお願い） | 冒頭A/Bテストの判定時 | 制作部 |")
        old = j.get("replaces")
        if old:
            subprocess.run(["python3", UNBOOK, old])
            import short_thumb0
            short_thumb0.redate(old, None)
            lines.append(f"| {now} | {old} | 予約済み・ショート 3問（{j['theme']}） | 予約を外した（非公開のまま。削除はしない） | {jst(j['utc'])} → 予約なし | 12/19 定例 ■1：3問・約2分の型は作らない。同じ絵から1問ずつの型に入れ替え（新：{vid}） | — | 制作部 |")
    if lines and not dry:
        with open(LOG, "a", encoding="utf-8") as f:
            f.write("\n".join(lines) + "\n")
        print("\n".join(lines))


if __name__ == "__main__":
    main()
