"""長尺のサムネの48時間入れ替え（2026-12-21 CEO決定、同日 クリック率で判定・サムネだけに直す）。マーケティング部。
毎朝の自動タスクが analytics_daily.py のあとに実行する。

  python3 scripts/swap48.py                 # 判定して、必要ならサムネを入れ替える／戻す
  python3 scripts/swap48.py --dry-run       # 判定だけ。YouTube にも記録にも何も書かない
  python3 scripts/swap48.py --dry-run --csv <表> --since 2026-12-03   # 試し：別の表と過去の公開分で判定だけ
  （試しで --pretend-b を付けると、B案がある前提で入れ替え・戻しの流れまで見られる）
  python3 scripts/swap48.py studio-list     # Studio の「テストと比較」に回す回（総集編）の一覧を作る（毎週の定例の前）

数字：departments/analytics/studio/longs_ctr.csv（毎朝 6:19 に事業部長のタスクが Studio から記録する）
      列：記録日, 動画ID, 公開日, 時点（48時間／96時間）, 種類, 表示回数, クリック率, 視聴回数, 平均視聴時間, A/B
決まり（departments/analytics/CLAUDE.md）：
  対象：2026-12-22 以降に公開の長尺（間違い探し10問・文字のクイズ）。特別回（12/24・12/25・12/30・1/1）は除く。
        総集編（30問の回）は表示回数が多いので、ここでは入れ替えず Studio の「テストと比較」に回す（事業部長が設定）。
        全5問など今の型でない回は、対象にも基準にも入れない。
  1. 48時間：表示回数300以上、かつクリック率が同じ種類の直近8本の48時間のクリック率の中央値の8割未満なら、
     サムネだけを B案（outputs/<回>/b/thumbnail.jpg）に替える。タイトルは替えない（1回に変えるのは1つ）。
     表示回数300未満・比べる動画が3本未満・B案なし → 据え置き。「未反映」→ 翌朝にもう一度判定。
  2. 96時間：3〜4日目のクリック率＝（96時間のクリック数－48時間のクリック数）÷（96時間の表示回数－48時間の表示回数）。
     B にした動画の3〜4日目を、入れ替えていない同じ種類の動画の3〜4日目の中央値（直近8本）と比べ、上回れば B の勝ち、
     下回れば A の勝ち。入れ替えていない動画の3〜4日目が5本たまるまでは A に戻さない（勝ち負けは記録する）。
記録：logs/video_changes.md（入れ替え・戻し）、knowledge/tests.md「変える前の数字」、knowledge/thumbnail-title.md
      「48時間の入れ替えの記録」、departments/analytics/swap48/state.json、日報 departments/analytics/daily/<今日>.md の末尾。
"""
import csv
import json
import statistics
import sys
from datetime import date, datetime
from pathlib import Path
from zoneinfo import ZoneInfo

sys.path.insert(0, str(Path(__file__).resolve().parent))
ROOT = Path(__file__).resolve().parent.parent
DAILY = ROOT / "departments" / "analytics" / "daily"
CTR_CSV = ROOT / "departments" / "analytics" / "studio" / "longs_ctr.csv"
STATE = ROOT / "departments" / "analytics" / "swap48" / "state.json"
JST = ZoneInfo("Asia/Tokyo")
START = date(2026, 12, 22)
SPECIAL = {date(2026, 12, 24), date(2026, 12, 25), date(2026, 12, 30), date(2027, 1, 1)}
PRETEND_B = False
RATIO, N_BASE, MIN_BASE, MIN_IMP, MIN_POOL = 0.8, 8, 3, 300, 5


def kind(title):
    """種類：間違い探し10問／総集編／文字のクイズ。全5問など今の型でない間違い探しは「その他」（比べない）。"""
    if "間違い探し】" in title and "漢字" not in title:
        if any(k in title for k in ("全30問", "全20問", "総集編")):
            return "総集編"
        return "間違い探し10問" if "全10問" in title else "その他"
    return "文字のクイズ"


def num(x):
    try:
        return float(str(x).replace(",", "").replace("%", "").strip())
    except (TypeError, ValueError):
        return None


def load_ctr(path):
    """{(動画ID, 48|96): {"imp", "ctr", "views", "avd", "ab", "day"}}。同じ動画・時点は記録日の新しい方。クリック率が数字でなければ ctr=None（未反映）。"""
    out = {}
    if not path.exists():
        return out
    with path.open(encoding="utf-8-sig") as fh:
        for r in csv.DictReader(fh):
            r = {(k or "").strip(): (v or "").strip() for k, v in r.items()}
            pt = 48 if "48" in r.get("時点", "") else 96 if "96" in r.get("時点", "") else None
            if not pt or not r.get("動画ID"):
                continue
            key = (r["動画ID"], pt)
            if key in out and out[key]["day"] > r.get("記録日", ""):
                continue
            out[key] = {"imp": num(r.get("表示回数")), "ctr": num(r.get("クリック率")), "views": r.get("視聴回数", ""),
                        "avd": r.get("平均視聴時間", ""), "ab": r.get("A/B", ""), "day": r.get("記録日", "")}
    return out


def d34(ctr, vid):
    """3〜4日目のクリック率（%）。数字がそろわなければ None。"""
    a, b = ctr.get((vid, 48)), ctr.get((vid, 96))
    if not a or not b or None in (a["imp"], a["ctr"], b["imp"], b["ctr"]) or b["imp"] - a["imp"] <= 0:
        return None
    return (b["imp"] * b["ctr"] - a["imp"] * a["ctr"]) / (b["imp"] - a["imp"])


def longs():
    fs = sorted((DAILY / "csv").glob("*_videos.csv"))
    return [r for r in csv.DictReader(fs[-1].open(encoding="utf-8")) if r["type"] == "長尺"]


def load_state():
    return json.loads(STATE.read_text(encoding="utf-8")) if STATE.exists() else {"videos": {}}


def folder_of(vid):
    for f in ROOT.glob("outputs/*/upload.json"):
        try:
            if json.loads(f.read_text(encoding="utf-8")).get("video_id") == vid:
                return f.parent
        except Exception:
            pass
    return None


def thumb_desc(path):
    """サムネの記録（フック・帯・絵の型）から、何を変えたかの短い説明。"""
    p = Path(str(path) + ".text.json")
    if not p.exists():
        return Path(path).name
    t = json.loads(p.read_text(encoding="utf-8"))
    hook = "".join(t.get("hook", [])) if isinstance(t.get("hook"), list) else t.get("hook", "")
    band = {"yellow": "黄", "black": "黒"}.get(t.get("band"), t.get("band", ""))
    return "／".join(x for x in (f"フック「{hook}」" if hook else "", f"帯{band}" if band else "", t.get("pic_type", "")) if x) or Path(path).name


def swapped(st, ctr, vid):
    return st["videos"].get(vid, {}).get("stage") in ("swapped", "b_kept", "a_back") or (ctr.get((vid, 96)) or {}).get("ab") == "B"


def set_thumb(vid, thumb, folder):
    import youtube_upload as U
    U.set_thumbnail(vid, thumb, U.access_token(), folder=folder)   # 送る前に preflight（出口の確認）を通る


def append(path, line, head=None):
    text = path.read_text(encoding="utf-8")
    if head and head[0] not in text:
        text = text.rstrip("\n") + "\n\n" + "\n".join(head) + "\n"
    path.write_text(text.rstrip("\n") + "\n" + line + "\n", encoding="utf-8")


def main(dry, csv_path, since):
    now = datetime.now(JST)
    st = load_state()
    ctr = load_ctr(csv_path)
    rows = sorted(longs(), key=lambda r: r["published"])
    title = {r["video"]: r["title"] for r in rows}
    pub = {r["video"]: r["published"] for r in rows}
    for (vid, _), x in ctr.items():   # 表だけにある動画（日報の CSV に無い）も基準に使う
        pub.setdefault(vid, x["day"])
    lines = []

    def base48(vid, k):
        prev = sorted((v for (v, pt), x in ctr.items() if pt == 48 and x["ctr"] is not None and v != vid and pub.get(v, "") < pub.get(vid, "")
                       and kind(title.get(v, "")) == k), key=lambda v: pub[v], reverse=True)[:N_BASE]
        vals = [ctr[(v, 48)]["ctr"] for v in prev]
        return (statistics.median(vals), len(vals)) if len(vals) >= MIN_BASE else (None, len(vals))

    def pool34(vid, k):
        prev = sorted((v for (v, pt) in ctr if pt == 96 and v != vid and pub.get(v, "") <= pub.get(vid, "") and kind(title.get(v, "")) == k and not swapped(st, ctr, v)
                       and d34(ctr, v) is not None), key=lambda v: pub.get(v, ""), reverse=True)[:N_BASE]
        return [d34(ctr, v) for v in prev]

    for r in rows:
        vid, k = r["video"], kind(r["title"])
        p = date.fromisoformat(r["published"])
        if p < (since or START) or p in SPECIAL or k in ("その他", "総集編"):
            continue
        rec = st["videos"].get(vid) or {"published": r["published"], "kind": k, "stage": "wait"}
        a48 = ctr.get((vid, 48))
        if rec["stage"] == "wait":
            if not a48:
                continue
            if a48["ctr"] is None or a48["imp"] is None:
                lines.append(f"- `{vid}` {k}：48時間の数字が「未反映」→ 翌朝にもう一度判定")
                continue
            base, n = base48(vid, k)
            head = f"- `{vid}` {k}：48時間 表示 {a48['imp']:,.0f}・クリック率 {a48['ctr']:.2f}%"
            rec.update(imp48=a48["imp"], ctr48=a48["ctr"], base48=base, judged=now.strftime("%Y-%m-%d"))
            if a48["imp"] < MIN_IMP:
                rec["stage"] = "kept"
                lines.append(f"{head}（表示{MIN_IMP}未満）→ **据え置き**")
            elif base is None:
                rec["stage"] = "kept"
                lines.append(f"{head}。比べる動画が{n}本（3本未満）→ **据え置き**")
            elif a48["ctr"] >= RATIO * base:
                rec["stage"] = "kept"
                lines.append(f"{head}／基準 {base:.2f}%（直近{n}本の中央値）の{a48['ctr'] / base * 100:.0f}% → **据え置き**")
            else:
                folder = folder_of(vid)
                bth = folder / "b" / "thumbnail.jpg" if folder else None
                if PRETEND_B and folder:
                    bth = folder / "thumbnail.jpg"   # 試し（--pretend-b）：B案がある前提で流れを確かめる
                if not bth or not bth.exists():
                    rec["stage"] = "kept"
                    lines.append(f"{head}／基準 {base:.2f}% の{a48['ctr'] / base * 100:.0f}% → 入れ替えの基準だが **B案のサムネが無い**"
                                 f"（{(folder.relative_to(ROOT) if folder else 'outputs に回のフォルダが無い')}/b/thumbnail.jpg）。制作部へ")
                elif dry:
                    rec.update(stage="swapped", a_thumb=str((folder / "thumbnail.jpg").relative_to(ROOT)), b_thumb=str(bth.relative_to(ROOT)),
                               change="サムネ A → B")
                    lines.append(f"{head}／基準 {base:.2f}% の{a48['ctr'] / base * 100:.0f}% → **B案のサムネに入れ替える**（試しなので送らない）")
                else:
                    ath = folder / "thumbnail.jpg"
                    set_thumb(vid, bth, folder)
                    rec.update(stage="swapped", swapped_at=now.isoformat(timespec="minutes"), a_thumb=str(ath.relative_to(ROOT)), b_thumb=str(bth.relative_to(ROOT)),
                               change=f"サムネ A（{thumb_desc(ath)}）→ B（{thumb_desc(bth)}）")
                    append(ROOT / "logs" / "video_changes.md",
                           f"| {now:%Y-%m-%d %H:%M} | {vid} | 公開済み | サムネ（48時間の入れ替え） | A {rec['a_thumb']} → B {rec['b_thumb']}（タイトルは同じ） | "
                           f"48時間のクリック率 {a48['ctr']:.2f}%（表示 {a48['imp']:,.0f}）が同じ種類の直近{n}本の中央値 {base:.2f}% の8割未満（2026-12-21 CEO決定） | "
                           f"96時間の記録が届いた朝 | マーケティング部（swap48.py） |")
                    append(ROOT / "knowledge" / "tests.md",
                           f"| {now:%Y-%m-%d} | `{vid}` | 48時間の入れ替え（サムネ） | 48時間：表示 {a48['imp']:,.0f}・クリック率 {a48['ctr']:.2f}%・視聴 {a48['views']}・平均視聴時間 {a48['avd']} |")
                    lines.append(f"{head}／基準 {base:.2f}% の{a48['ctr'] / base * 100:.0f}% → **B案のサムネに入れ替えた**")
        st["videos"][vid] = rec   # 試しでも、この回の判定を後の動画の基準に使う（ファイルには書かない）
        if rec["stage"] in ("kept", "swapped") and ctr.get((vid, 96)):
            x = d34(ctr, vid)
            if x is None:
                lines.append(f"- `{vid}`：96時間の数字が「未反映」→ 翌朝にもう一度")
                continue
            rec["ctr34"] = x
            if rec["stage"] == "kept":
                rec["stage"] = "done"   # 入れ替えていない動画の3〜4日目＝B を比べる基準になる
                continue
            pool = pool34(vid, k)
            med = statistics.median(pool) if pool else None
            win = "B" if med is not None and x > med else "A" if med is not None else "—"
            keep_b = win != "A" or len(pool) < MIN_POOL
            note = f"3〜4日目 B {x:.2f}% ／ 入れ替えていない{len(pool)}本の中央値 " + (f"{med:.2f}%" if med is not None else "—")
            if keep_b:
                rec["stage"] = "b_kept"
                lines.append(f"- `{vid}`：{note} → {win}の勝ち。**B のまま**" + ("（比べる動画が5本たまるまで A に戻さない）" if len(pool) < MIN_POOL and win == "A" else ""))
            elif dry:
                rec["stage"] = "a_back"
                lines.append(f"- `{vid}`：{note} → A の勝ち。**A に戻す**（試しなので送らない）")
            else:
                folder = folder_of(vid)
                set_thumb(vid, ROOT / rec["a_thumb"], folder)
                rec["stage"] = "a_back"
                append(ROOT / "logs" / "video_changes.md",
                       f"| {now:%Y-%m-%d %H:%M} | {vid} | 公開済み | サムネ（48時間の入れ替えの戻し） | B {rec['b_thumb']} → A {rec['a_thumb']} | {note}（A の勝ち） | —（終了） | マーケティング部（swap48.py） |")
                lines.append(f"- `{vid}`：{note} → A の勝ち。**A に戻した**")
            rec["winner"] = win
            if not dry:
                b = ctr[(vid, 96)]["imp"] - rec["imp48"]
                append(ROOT / "knowledge" / "thumbnail-title.md",
                       f"| {now:%Y-%m-%d} | `{vid}` | {k} | {rec['change']} → クリック率 {rec['ctr48']:.2f}%（表示 {rec['imp48']:,.0f}）→ {x:.2f}%（表示 {b:,.0f}、3〜4日目） | "
                       f"{'—' if med is None else f'{med:.2f}%（{len(pool)}本）'} | **{win}** | {'B' if rec['stage'] == 'b_kept' else 'A'} |",
                       head=["## 48時間の入れ替えの記録（scripts/swap48.py が書く。2026-12-21 CEO決定）",
                             "- 勝ちパターン（言葉・感情・絵の作り）は、この表からマーケティング部が週の定例でまとめる。", "",
                             "| 判定日 | 動画ID | 種類 | 何を変えたか → クリック率の前後（表示回数） | 入れ替えていない回の3〜4日目 | 勝ち | 残したサムネ |",
                             "|---|---|---|---|---|---|---|"])
    if not dry:
        STATE.parent.mkdir(parents=True, exist_ok=True)
        STATE.write_text(json.dumps(st, ensure_ascii=False, indent=1), encoding="utf-8")
    waiting = [v for v, x in st["videos"].items() if x["stage"] in ("wait", "kept", "swapped")]
    out = [f"## 48時間の入れ替え（{now:%m月%d日 %H:%M}、scripts/swap48.py）", ""]
    if not ctr:
        out.append(f"- **数字の表が無い**（{csv_path.relative_to(ROOT) if csv_path.is_relative_to(ROOT) else csv_path}）。事業部長の 6:19 のタスクを確かめる。")
    out += lines or ["- 今日、判定する動画はありません。"]
    out.append(f"- 判定待ち：{len(waiting)}本" + (f"（{'、'.join(waiting)}）" if waiting else ""))
    text = "\n".join(out) + "\n"
    print(text)
    rep = DAILY / f"{now:%Y-%m-%d}.md"
    if not dry and rep.exists():
        with rep.open("a", encoding="utf-8") as f:
            f.write("\n" + text)


def studio_list():
    """総集編（30問の回）＝Studio の「テストと比較」に回す回の一覧。事業部長が設定する。"""
    today = datetime.now(JST).date()
    L = [f"# Studio の「テストと比較」に回す回（{today}、scripts/swap48.py studio-list）", "",
         "表示回数が多い総集編（30問の回）は、48時間の入れ替えではなく、Studio の「テストと比較」で A と B を同時に比べる（事業部長が設定）。", "",
         "| 公開 | 動画ID | タイトル | A案のサムネ | B案のサムネ |", "|---|---|---|---|---|"]
    for r in sorted(longs(), key=lambda r: r["published"], reverse=True):
        if kind(r["title"]) != "総集編" or date.fromisoformat(r["published"]) < START:
            continue
        f = folder_of(r["video"])
        a = f / "thumbnail.jpg" if f else None
        b = f / "b" / "thumbnail.jpg" if f else None
        L.append(f"| {r['published']} | `{r['video']}` | {r['title'][:40]} | {a.relative_to(ROOT) if a and a.exists() else '**無い**'} | "
                 f"{b.relative_to(ROOT) if b and b.exists() else '**無い（制作部へ）**'} |")
    if len(L) == 6:
        L.append("| — | — | 12/22 以降に公開の総集編はまだ無い（予約中の回は、公開されて日報の表に入ると載る） | — | — |")
    p = ROOT / "departments" / "analytics" / "swap48" / "studio_test_list.md"
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text("\n".join(L) + "\n", encoding="utf-8")
    print(f"書きました: {p.relative_to(ROOT)}")


if __name__ == "__main__":
    a = sys.argv[1:]
    if a[:1] == ["studio-list"]:
        studio_list()
        sys.exit()
    csv_path = Path(a[a.index("--csv") + 1]).resolve() if "--csv" in a else CTR_CSV
    since = date.fromisoformat(a[a.index("--since") + 1]) if "--since" in a else None
    if (since or "--csv" in a) and "--dry-run" not in a:
        sys.exit("--since・--csv は --dry-run と一緒にだけ使う（試し用）")
    if "--pretend-b" in a and "--dry-run" in a:
        PRETEND_B = True
    main("--dry-run" in a, csv_path, since)
