"""アップロードした動画を、空いている枠に予約する（2026-11-27 CEO決定：今後はアップロードのときに予約まで済ませる）。

youtube_upload.upload() がアップロードの直後に book() を呼ぶ。手で呼ぶとき：
  python3 scripts/auto_schedule.py <フォルダ>           # そのフォルダの upload.json の動画を予約
  python3 scripts/auto_schedule.py <フォルダ> --dry-run  # 入れる枠を表示するだけ

決まり（knowledge/schedule.md 2026-11-27）：
  - 枠は 長尺 7:30／ショート 13:00 の1日1本（2026-12-28〜、フィードが戻るまで。12/27 CEO。SHORTS_PER_DAY_ONE）。
    元の枠（13:00・17:00 と 20:00）に戻すときは SHORTS_PER_DAY_ONE を False にする。
  - 長尺：いちばん後ろの長尺の次の日の 7:30（あいだに空きがあればそこ）。明日より前には入れない。
  - ショート：ショートが1本も無い日の 13:00 のうち一番早い日。ただし
      ・間違い探しのショートは、元の長尺（と、その回を使った10問版）の公開日か、それより後
      ・種類で枠を決めない（2026-12-15 CEO決定。隣に同じ種類を並べない決まりは廃止）
  - 予約は YouTube の status.publishAt（非公開のまま。時刻になると公開）。予定表の E・F 列は schedule_sync が YouTube の時刻で埋める。
  - 環境変数 KOYOMI_NO_SCHEDULE=1 のときは予約しない（作り直しの差し替え用など）。
"""
import datetime as dt
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import schedule_sync as SS   # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
JST = SS.JST
LONG_SLOT, SHORT_SLOTS = SS.SLOTS[0], SS.SLOTS[1:]
# 2026-12-17 CEO：13:00・17:00 は間違い探しのショート、20:00（12/18〜）は間違い探し以外のショート。
SPOT_SLOTS = ["13:00", "17:00"]
TEXT_SLOT, TEXT_FROM = "20:00", dt.date(2026, 12, 18)
# 2026-12-27 CEO：12/28 からフィードが戻るまで、ショートは1日1本（13:00）。戻すときは False。
SHORTS_PER_DAY_ONE, ONE_SLOT, ONE_FROM = True, "13:00", dt.date(2026, 12, 28)


def check_short_time(utc):
    """日時を指定してショートを予約するスクリプト用：1日1本の間は 13:00 以外を通さない。"""
    t = dt.datetime.fromisoformat(utc.replace("Z", "+00:00")).astimezone(JST)
    if SHORTS_PER_DAY_ONE and t.date() >= ONE_FROM and t.strftime("%H:%M") != ONE_SLOT:
        raise SystemExit(f"ショートは1日1本（{ONE_SLOT}）の期間なので {t:%m/%d %H:%M} には予約しない（knowledge/shorts.md）")


def fmt_of(title):
    """20:00 の枠で「同じ形式を2日続けない」ための形式の名前（題名から）。"""
    import re
    for name, pat in (("ちがうのどーれだ", r"ちがう.*どれ|ちがうのどーれだ"), ("漢字の間違い探し", r"漢字間違い探し|違う字"),
                      ("読み方", r"読め"), ("ひらがな十字", r"十字|1文字は|あてはまる"), ("虫めがね", r"なーんだ|虫めがね"),
                      ("都道府県", r"県|都道府県|国の名前")):
        if re.search(pat, title):
            return name
    return "文字"
HORIZON = 120


def at(day, slot):
    h, m = map(int, slot.split(":"))
    return dt.datetime(day.year, day.month, day.day, h, m, tzinfo=JST)


def taken(videos, skip=None):
    """予約・公開済みの (日時 → 種類)。"""
    out = {}
    for vid, v in videos.items():
        if vid == skip:
            continue
        st, t = SS.state(v)
        if st in ("予約", "公開済み") and t:
            out[t.replace(second=0, microsecond=0)] = SS.kind(v)
    return out


def earliest_for_short(folder, videos):
    """間違い探しのショート：元の長尺と、その回を使った10問版の、予約・公開の日（遅いほう）。"""
    ep = folder.parent
    ids = []
    up = ep / "upload.json"
    if up.exists():
        ids.append(json.loads(up.read_text(encoding="utf-8"))["video_id"])
    for p in ROOT.glob("outputs/*/plan.json"):
        try:
            c = json.loads(p.read_text(encoding="utf-8")).get("combined") or {}
        except Exception:
            continue
        if ep.name in c.get("sources", []) and (p.parent / "upload.json").exists():
            ids.append(json.loads((p.parent / "upload.json").read_text(encoding="utf-8"))["video_id"])
    days = []
    for i in ids:
        v = videos.get(i)
        if v:
            st, t = SS.state(v)
            if t:
                days.append(t.date())
    return max(days) if days else None


def choose(vid, short, folder, videos, now=None):
    now = now or dt.datetime.now(JST)
    start = now.date() + dt.timedelta(days=1)   # 明日から
    busy = taken(videos, skip=vid)
    me = SS.kind(videos[vid])
    if not short:
        longs = sorted(t.date() for t, k in busy.items() if k == "長尺")
        last = max([d for d in longs] + [start - dt.timedelta(days=1)])
        d = start
        while d <= last + dt.timedelta(days=1):
            if at(d, LONG_SLOT) not in busy:
                return at(d, LONG_SLOT)
            d += dt.timedelta(days=1)
        raise SystemExit("長尺の空き枠が見つからない")
    lo = earliest_for_short(folder, videos) if me == "間違い探しショート" else None
    d0 = max(start, lo) if lo else start
    if SHORTS_PER_DAY_ONE:   # ショートがある日（時刻を問わない）は使わない
        d0 = max(d0, ONE_FROM)
        days = {t.date() for t, k in busy.items() if k != "長尺"}
        seq = [at(d0 + dt.timedelta(days=i), ONE_SLOT) for i in range(HORIZON * 2)]
        free = [t for t in seq if t.date() not in days and t not in busy]
        if me != "間違い探しショート":   # 文字の脳トレは、隣の日と同じ形式をできるだけ避ける
            fm = {t.date(): fmt_of(videos[v]["snippet"]["title"]) for v in videos
                  for t in [SS.state(videos[v])[1]] if t and v != vid and SS.kind(videos[v]) not in ("長尺", "間違い探しショート")}
            mine = fmt_of(videos[vid]["snippet"]["title"])
            free = [t for t in free if mine not in (fm.get(t.date() - dt.timedelta(days=1)), fm.get(t.date() + dt.timedelta(days=1)))] or free
        if not free:
            raise SystemExit("ショートの空き枠が見つからない")
        return free[0]
    if me == "間違い探しショート":
        seq = [at(d0 + dt.timedelta(days=i), s) for i in range(HORIZON) for s in SPOT_SLOTS]
    else:   # 2026-12-17：間違い探し以外は 20:00。同じ形式を2日続けない
        d0 = max(d0, TEXT_FROM)
        fm = {t.date(): fmt_of(videos[v]["snippet"]["title"]) for v in videos
              for t in [SS.state(videos[v])[1]] if t and t.strftime("%H:%M") == TEXT_SLOT and v != vid}
        mine = fmt_of(videos[vid]["snippet"]["title"])
        seq = [at(d0 + dt.timedelta(days=i), TEXT_SLOT) for i in range(HORIZON)]
        seq = [t for t in seq if mine not in (fm.get(t.date() - dt.timedelta(days=1)), fm.get(t.date() + dt.timedelta(days=1)))]
    free = [t for t in seq if t not in busy]
    if not free:
        raise SystemExit("ショートの空き枠が見つからない")
    # 2026-12-15 CEO決定：種類で枠を決めない（隣に同じ種類を並べない決まりは廃止）。空いている枠の早い順だけ。
    # 切り出し元の長尺の公開日以降という決まり（earliest_for_short）は残す。
    return free[0]


def book(vid, short, folder, dry=False):
    import os
    if os.environ.get("KOYOMI_NO_SCHEDULE") == "1":
        return None
    from youtube_upload import access_token
    videos = SS.youtube_videos([vid])
    t = choose(vid, short, Path(folder), videos)
    if dry:
        return t.isoformat()
    import preflight   # 2026-11-29 CEO：出口の確認を通らないものは予約しない（サムネの無い長尺は予約・公開の対象にしない）
    preflight.gate(folder, "schedule", short=short)
    tok = access_token()
    st = videos[vid]["status"]
    if st["privacyStatus"] != "private":
        raise SystemExit(f"非公開ではないので予約しない：{vid} {st['privacyStatus']}")
    body = {"id": vid, "status": {k: st[k] for k in ("embeddable", "license", "publicStatsViewable", "selfDeclaredMadeForKids", "containsSyntheticMedia") if k in st}}
    body["status"].update(privacyStatus="private", publishAt=t.astimezone(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"))
    r = SS.call("https://www.googleapis.com/youtube/v3/videos?part=status", tok, body, "PUT")
    if short:   # 2026-12-22：予約のあと logs/short_thumbs.csv に足し、⑪を確かめる（サムネは Studio で差し替える。予約は外さない）
        preflight.gate_scheduled_thumb(vid, folder, when=t.astimezone(dt.timezone.utc).isoformat())
    return r["status"].get("publishAt") and t.isoformat()


if __name__ == "__main__":
    f = Path(sys.argv[1]).resolve()
    j = json.loads((f / "upload.json").read_text(encoding="utf-8"))
    print(book(j["video_id"], bool(j.get("short")), f, dry="--dry-run" in sys.argv))
