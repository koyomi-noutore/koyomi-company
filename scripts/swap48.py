"""長尺の48時間入れ替え（2026-12-21 CEO決定・マーケティング部）。毎朝の自動タスクが analytics_daily.py のあとに実行する。

  python3 scripts/swap48.py            # 判定して、必要なら入れ替え（API でタイトルとサムネを変える）
  python3 scripts/swap48.py --dry-run  # 判定だけ。YouTube には何も送らない（記録も書かない）
  python3 scripts/swap48.py --dry-run --since 2026-12-10   # 試し：過去の公開分で判定だけしてみる

決まり（departments/analytics/CLAUDE.md）：
  対象：2026-12-22 以降に公開の長尺の全部。特別回（12/24・12/25・12/30・1/1 公開）は除く。
  1回目（公開から48時間）：48時間の再生数が、同じ種類（間違い探し10問／総集編／文字のクイズ）の直近8本の
        48時間の中央値の8割未満なら、制作部の B案（outputs/<回>/b/thumbnail.jpg と b/title.txt）に入れ替える。
  2回目（入れ替えから48時間）：入れ替え後48時間の再生数（B）と、公開から48時間の再生数（A）を比べ、多い方を残す
        （A が多ければ A に戻す）。
  48時間の再生数：この仕組みが公開から48時間の時点で Data API の再生数を記録する（state.json）。
        記録が8本に満たない種類は、Analytics API の日別の再生から推定する（1日目＋2日目＋3日目×14.5/24。
        7:30 公開＝太平洋時間の前日 14:30 のため）。
記録：logs/video_changes.md（入れ替え・戻し）、knowledge/tests.md の「変える前の数字」、knowledge/thumbnail-title.md
      の「48時間の入れ替えの記録」、departments/analytics/swap48/state.json、日報 departments/analytics/daily/<今日>.md の末尾。
"""
import csv
import json
import statistics
import sys
import urllib.request
from datetime import date, datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

sys.path.insert(0, str(Path(__file__).resolve().parent))
ROOT = Path(__file__).resolve().parent.parent
DAILY = ROOT / "departments" / "analytics" / "daily"
STATE = ROOT / "departments" / "analytics" / "swap48" / "state.json"
JST = ZoneInfo("Asia/Tokyo")
START = date(2026, 12, 22)
SPECIAL = {date(2026, 12, 24), date(2026, 12, 25), date(2026, 12, 30), date(2027, 1, 1)}
RATIO, N_BASE, HOURS = 0.8, 8, 47.5   # 朝の自動タスク（7:30）と公開（7:30）がほぼ同時なので、47.5時間以上で「48時間」とする
API = "https://www.googleapis.com/youtube/v3/"


def kind(title):
    """種類（2026-12-21 事業部長）：間違い探し10問／総集編／文字のクイズ。全5問など今の型でない間違い探しは比べない（「その他」）。"""
    if "間違い探し】" in title and "漢字" not in title:
        if any(k in title for k in ("全30問", "全20問", "総集編")):
            return "総集編"
        return "間違い探し10問" if "全10問" in title else "その他"
    return "文字のクイズ"


def load_state():
    return json.loads(STATE.read_text(encoding="utf-8")) if STATE.exists() else {"videos": {}}


def save_state(s):
    STATE.parent.mkdir(parents=True, exist_ok=True)
    STATE.write_text(json.dumps(s, ensure_ascii=False, indent=1), encoding="utf-8")


def latest(pattern):
    fs = sorted((DAILY / "csv").glob(pattern))
    return fs[-1] if fs else None


def longs():
    """日報の CSV（analytics_daily.py が毎朝作る）にある長尺。"""
    return [r for r in csv.DictReader(latest("*_videos.csv").open(encoding="utf-8")) if r["type"] == "長尺"]


def est48(vid, published):
    """Analytics の日別の再生から48時間を推定。3日目が無ければ None。"""
    f = latest("*_video_daily.csv")
    d = {r["day"]: float(r["views"] or 0) for r in csv.DictReader(f.open(encoding="utf-8")) if r["video"] == vid}
    p = date.fromisoformat(published) - timedelta(days=1)   # 7:30 JST 公開＝太平洋時間の前日
    days = [(p + timedelta(days=i)).isoformat() for i in range(3)]
    if days[2] not in d:
        return None
    return d.get(days[0], 0) + d.get(days[1], 0) + d[days[2]] * 14.5 / 24


def baseline(target, rows, st):
    """同じ種類の、target より前に公開された直近8本の48時間の中央値。記録（実測）が8本あれば実測だけ、無ければ推定で補う。"""
    k = kind(target["title"])
    prev = sorted((r for r in rows if kind(r["title"]) == k and r["published"] < target["published"] and r["video"] != target["video"]),
                  key=lambda r: r["published"], reverse=True)
    vals, src = [], []
    for r in prev:
        rec = st["videos"].get(r["video"], {})
        v = None if r["video"] in st.get("_dry_new", []) else rec.get("v48_a")
        how = "実測"
        if v is None:
            v, how = est48(r["video"], r["published"]), "推定"
        if v is not None:
            vals.append(v)
            src.append(how)
        if len(vals) == N_BASE:
            break
    if len(vals) < 3:
        return None, f"{k}：比べる動画が{len(vals)}本しかない"
    return statistics.median(vals), f"{k}の直近{len(vals)}本の中央値（実測{src.count('実測')}・推定{src.count('推定')}）"


def folder_of(vid):
    for f in ROOT.glob("outputs/*/upload.json"):
        try:
            if json.loads(f.read_text(encoding="utf-8")).get("video_id") == vid:
                return f.parent
        except Exception:
            pass
    return None


def api(tok, path, body=None, method="GET"):
    req = urllib.request.Request(API + path, data=json.dumps(body).encode() if body else None, method=method,
                                 headers={"Authorization": "Bearer " + tok, "Content-Type": "application/json; charset=UTF-8"})
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.load(r)


def view_counts(tok, ids):
    out = {}
    for i in range(0, len(ids), 50):
        for it in api(tok, "videos?part=statistics&id=" + ",".join(ids[i:i + 50]))["items"]:
            out[it["id"]] = int(it["statistics"].get("viewCount", 0))
    return out


def set_title_thumb(tok, vid, title, thumb, folder):
    """タイトルとサムネを変える。snippet は全体を置き換えるので、いまの snippet を読んでタイトルだけ変える。サムネは出口の確認を通す。"""
    import preflight
    import youtube_upload as U
    if len(title) > 100 or not title.strip():
        raise SystemExit(f"タイトルが空か100文字を超えています：{title}")
    preflight.gate(folder, "thumbnail", thumb=thumb)
    sn = api(tok, f"videos?part=snippet&id={vid}")["items"][0]["snippet"]
    old = sn["title"]
    body = {"id": vid, "snippet": {k: sn[k] for k in ("title", "description", "tags", "categoryId", "defaultLanguage", "defaultAudioLanguage") if k in sn}}
    body["snippet"]["title"] = title
    api(tok, "videos?part=snippet", body, "PUT")
    U.set_thumbnail(vid, thumb, tok, folder=folder)
    return old


def log_change(now, vid, what, before, after, reason, judge):
    p = ROOT / "logs" / "video_changes.md"
    with p.open("a", encoding="utf-8") as f:
        f.write(f"| {now:%Y-%m-%d %H:%M} | {vid} | 公開済み | {what} | {before} → {after} | {reason} | {judge} | マーケティング部（swap48.py） |\n")


def add_before_row(now, vid, rec):
    p = ROOT / "knowledge" / "tests.md"
    with p.open("a", encoding="utf-8") as f:
        f.write(f"| {now:%Y-%m-%d} | `{vid}` | 48時間の入れ替え | 公開から48時間の再生 {rec['v48_a']:,}（基準 {rec['base']:,.0f} の{rec['v48_a'] / rec['base'] * 100:.0f}%）。"
                f"表示回数・クリック率は次の Studio の書き出しで `test_board.py before` を貼る |\n")


def add_result(now, vid, rec):
    p = ROOT / "knowledge" / "thumbnail-title.md"
    text = p.read_text(encoding="utf-8")
    head = "## 48時間の入れ替えの記録（scripts/swap48.py が書く。2026-12-21 CEO決定）"
    if head not in text:
        text = text.rstrip("\n") + f"\n\n{head}\n- 勝ちパターン（言葉・感情・絵の作り）は、この表からマーケティング部が週の定例でまとめる。\n\n" \
               "| 判定日 | 動画ID | 種類 | A（公開時） | B（入れ替え） | A 48時間 | B 48時間 | 勝ち |\n|---|---|---|---|---|---|---|---|\n"
    text = text.rstrip("\n") + (f"\n| {now:%Y-%m-%d} | `{vid}` | {rec['kind']} | {rec['a_title']}（{rec['a_thumb']}） | {rec['b_title']}（{rec['b_thumb']}） | "
                                f"{rec['v48_a']:,} | {rec['v48_b']:,} | **{rec['winner']}** |\n")
    p.write_text(text, encoding="utf-8")


def b_case(folder):
    if folder is None:
        return None, None
    t, th = folder / "b" / "title.txt", folder / "b" / "thumbnail.jpg"
    if t.exists() and th.exists():
        return t.read_text(encoding="utf-8").strip(), th
    return None, None


def main(dry, since=None):
    now = datetime.now(JST)
    start = since or START
    st = load_state()
    rows = longs()
    targets = [r for r in rows if date.fromisoformat(r["published"]) >= start and date.fromisoformat(r["published"]) not in SPECIAL]
    lines = []
    tok = None
    if targets:
        import youtube_upload as U
        tok = U.access_token()
        vc = view_counts(tok, [r["video"] for r in targets])
    for r in targets:
        vid = r["video"]
        if kind(r["title"]) == "その他":
            continue
        if dry and vid not in st["videos"]:
            st.setdefault("_dry_new", []).append(vid)   # 試しの判定の値を、後の動画の基準に混ぜない
        rec = st["videos"].setdefault(vid, {"published": r["published"], "kind": kind(r["title"]), "stage": "wait"})
        pub = datetime.fromisoformat(rec.get("published_at") or f"{r['published']}T07:30:00+09:00")
        age = (now - pub).total_seconds() / 3600
        if rec["stage"] == "wait" and age >= HOURS:
            rec["v48_a"] = vc.get(vid, 0)
            rec["at_a"] = now.isoformat(timespec="minutes")
            base, why = baseline(r, rows, st)
            rec["base"], rec["base_note"] = base, why
            if base is None:
                rec["stage"] = "done"
                lines.append(f"- `{vid}` {rec['kind']}：48時間 {rec['v48_a']:,}。**判定できない**（{why}）→ 据え置き")
                continue
            if rec["v48_a"] >= RATIO * base:
                rec["stage"] = "done"
                rec["winner"] = "A（基準以上で据え置き）"
                lines.append(f"- `{vid}` {rec['kind']}：48時間 {rec['v48_a']:,}／基準 {base:,.0f}（{rec['v48_a'] / base * 100:.0f}%）→ **据え置き**")
                continue
            folder = folder_of(vid)
            bt, bth = b_case(folder)
            if not bt:
                rec["stage"] = "done"
                rec["winner"] = "A（B案が無く入れ替えできない）"
                lines.append(f"- `{vid}` {rec['kind']}：48時間 {rec['v48_a']:,}／基準 {base:,.0f}（{rec['v48_a'] / base * 100:.0f}%）→ 入れ替えの基準だが "
                             f"**B案が無い**（{folder.relative_to(ROOT) if folder else 'outputs に回のフォルダが無い'}/b/）。制作部へ")
                continue
            if dry:
                lines.append(f"- `{vid}` {rec['kind']}：48時間 {rec['v48_a']:,}／基準 {base:,.0f} → 入れ替える予定（--dry-run なので送らない）")
                continue
            old = set_title_thumb(tok, vid, bt, bth, folder)
            rec.update(stage="swapped", swapped_at=now.isoformat(timespec="minutes"), v_at_swap=vc.get(vid, 0),
                       a_title=old, a_thumb=str((folder / "thumbnail.jpg").relative_to(ROOT)), b_title=bt, b_thumb=str(bth.relative_to(ROOT)))
            judge = (now + timedelta(hours=48)).strftime("%Y-%m-%d")
            log_change(now, vid, "タイトル・サムネ（48時間の入れ替え）", f"A「{old}」", f"B「{bt}」（{rec['b_thumb']}）",
                       f"公開48時間の再生 {rec['v48_a']:,} が基準（{why}）{base:,.0f} の8割未満（2026-12-21 CEO決定）", judge)
            add_before_row(now, vid, rec)
            lines.append(f"- `{vid}` {rec['kind']}：48時間 {rec['v48_a']:,}／基準 {base:,.0f}（{rec['v48_a'] / base * 100:.0f}%）→ **B案に入れ替え**（判定 {judge}）")
        elif rec["stage"] == "swapped" and (now - datetime.fromisoformat(rec["swapped_at"])).total_seconds() / 3600 >= HOURS:
            rec["v48_b"] = vc.get(vid, 0) - rec["v_at_swap"]
            folder = folder_of(vid)
            if rec["v48_b"] >= rec["v48_a"]:
                rec["winner"] = "B"
                lines.append(f"- `{vid}`：入れ替え後48時間 B {rec['v48_b']:,} ≧ A {rec['v48_a']:,} → **B を残す**")
            else:
                rec["winner"] = "A"
                if dry:
                    lines.append(f"- `{vid}`：B {rec['v48_b']:,} < A {rec['v48_a']:,} → A に戻す予定（--dry-run なので送らない）")
                    continue
                set_title_thumb(tok, vid, rec["a_title"], ROOT / rec["a_thumb"], folder)
                log_change(now, vid, "タイトル・サムネ（48時間の入れ替えの戻し）", f"B「{rec['b_title']}」", f"A「{rec['a_title']}」（{rec['a_thumb']}）",
                           f"入れ替え後48時間の再生 B {rec['v48_b']:,} が A {rec['v48_a']:,} より少ない（2026-12-21 CEO決定：良い方を残す）", "—（終了）")
                lines.append(f"- `{vid}`：入れ替え後48時間 B {rec['v48_b']:,} < A {rec['v48_a']:,} → **A に戻した**")
            rec["stage"] = "done"
            if not dry:
                add_result(now, vid, rec)
    if not dry:
        save_state(st)
    waiting = [v for v, x in st["videos"].items() if x["stage"] in ("wait", "swapped")]
    st.pop("_dry_new", None)
    out = [f"## 48時間の入れ替え（{now:%m月%d日 %H:%M}、scripts/swap48.py）", ""] + (lines or ["- 今日、判定する動画はありません。"])
    out.append(f"- 判定待ち：{len(waiting)}本" + (f"（{'、'.join(waiting)}）" if waiting else ""))
    text = "\n".join(out) + "\n"
    print(text)
    rep = DAILY / f"{now:%Y-%m-%d}.md"
    if not dry and rep.exists():
        with rep.open("a", encoding="utf-8") as f:
            f.write("\n" + text)


if __name__ == "__main__":
    a = sys.argv[1:]
    since = date.fromisoformat(a[a.index("--since") + 1]) if "--since" in a else None   # 試し用（--dry-run と一緒に使う）
    if since and "--dry-run" not in a:
        sys.exit("--since は --dry-run と一緒にだけ使う")
    main("--dry-run" in a, since)
