"""テストの記録と集計（2026-12-19 定例の決定・マーケティング部）。knowledge/tests.md のテストを判定するための数字を作る。

  python3 scripts/test_board.py            # departments/analytics/tests/board_<今日>.md と .csv を作る
  python3 scripts/test_board.py before <動画ID> ...   # サムネ・タイトルを変える前の7日分の数字を1行で出す（tests.md に貼る。T1の反省）

記録（1本1行。手で書かず、作った時の記録から自動で読む）：
  長尺：フックの言葉・絵の型（場面全体／1つの物／文字カード）・帯の色・タイトルの型
        ← outputs/<回>/thumbnail.jpg.text.json の hook・band・pic_type（pic_type が無ければ種類から決める）
  ショート：形式・冒頭（A/B）・題名の型
        ← outputs/<回>/short*/timeline.json か plan.json の "opening"（無ければ「—」）、形式は回の種類、題名の型はタイトルから
数字：
  長尺のクリック率 ← Studio の表（departments/analytics/studio/ の最新の「正しい」表データ.csv）。
        流入元別の表（列「トラフィック ソース」を含む CSV）があれば、同じ流入元どうしで集計する。無ければ全体で集計し、そう書く。
  ショートの見た割合（スワイプされなかった割合） ← Studio の表の列（「スワイプ」「視聴した割合」を含む列）。無ければ「—」。
  ショートの最後まで見た割合 ← API に無いので、平均視聴率（Analytics API）で代わりにする（100%超はループ再生）。
  登録/1,000再生 ← Analytics API（departments/analytics/daily/csv/<最新>_videos.csv の subs_net と views）。
API は呼ばない（日報の CSV を使う）。
"""
import csv
import json
import re
import sys
from collections import defaultdict
from datetime import date, datetime
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parent.parent
STUDIO = ROOT / "departments" / "analytics" / "studio"
DAILY = ROOT / "departments" / "analytics" / "daily" / "csv"
OUT = ROOT / "departments" / "analytics" / "tests"
MIN_N, MIN_IMP, WIN = 3, 3000, 1.5   # 判定の条件：1案3本以上・表示3,000以上・1.5倍以上の差（knowledge/tests.md）


def clean_rows(f):
    """Studio の書き出しを読む。先頭の BOM と、列名・値の前後の空白を取る（2026-12-19 事業部長の指示）。"""
    with f.open(encoding="utf-8-sig") as fh:
        return [{(k or "").strip().lstrip("\ufeff"): (v or "").strip() for k, v in r.items()} for r in csv.DictReader(fh)]


def head_of(f):
    with f.open(encoding="utf-8-sig") as fh:
        return [h.strip().lstrip("\ufeff") for h in next(csv.reader(fh), [])]


def num(x):
    try:
        return float(str(x).replace(",", "").replace("%", ""))
    except (TypeError, ValueError):
        return None


def studio_tables():
    """正しい Studio の表（列「コンテンツ」がある表データ.csv）の新しい順。違う中身の表は飛ばす（2026-12-16 の置き場に設計シートが入っていた）。"""
    out = []
    for d in sorted((p for p in STUDIO.iterdir() if p.is_dir()), reverse=True):
        for f in sorted(d.glob("*.csv")):
            head = head_of(f)
            if "コンテンツ" in head and any("インプレッション" in h for h in head) and "日付" not in head:
                out.append(f)
    return out


def traffic_table():
    """流入元別の表（列「トラフィック ソース」と「コンテンツ」）。無ければ None。"""
    for f in sorted(STUDIO.rglob("*.csv"), reverse=True):
        head = head_of(f)
        if any("トラフィック" in h for h in head) and "コンテンツ" in head:
            return f
    return None


def folders():
    m = {}
    for f in ROOT.glob("outputs/**/upload.json"):
        if "prototypes" in f.parts or "old" in "/".join(f.parts):
            continue
        try:
            m.setdefault(json.loads(f.read_text(encoding="utf-8"))["video_id"], f.parent)
        except Exception:
            pass
    return m


def long_attrs(folder, title):
    t = {}
    p = folder / "thumbnail.jpg.text.json" if folder else None
    if p and p.exists():
        t = json.loads(p.read_text(encoding="utf-8"))
    spot = title.startswith("【間違い探し】")
    hook = "".join(t.get("hook", [])) if isinstance(t.get("hook"), list) else (t.get("hook") or "—")
    band = {"yellow": "黄", "black": "黒"}.get(t.get("band"), "—（11/30の標準より前）" if not t.get("std") else t.get("band"))
    if folder is None:
        hook, band = "—", "—（outputs に記録なし）"
    pic = t.get("pic_type") or ("場面全体" if spot else "1つの物" if "虫めがね" in title else "文字カード（1問を大きく）")
    if spot:
        tt = "型B" if "最後は難問" in title else "型C" if "簡単〜難しい" in title else "型A" if "高齢者の認知症予防｜" in title else "旧型"
    else:
        tt = "文字B" if "何問わかる" in title else "文字C" if "高齢者のレク" in title else "文字A" if "高齢者の認知症予防｜" in title else "旧型"
    axis = "案2 難問あり" if hook == "難問あり！" else "案3 満点とれる" if hook == "満点とれる？" else "—" if hook == "—" else "案1 問いかけ"
    return {"種類": "間違い探し" if spot else "文字クイズ", "フック": hook, "フックの軸": axis, "絵の型": pic, "帯の色": band, "タイトルの型": tt}


def short_attrs(folder, title):
    name = folder.parent.name if folder and folder.name.startswith("short") else (folder.name if folder else "")
    fmts = [(r"全3問|3問", "間違い探し3問（切り出し）"), (r"虫めがね|なーんだ", "虫めがね"), (r"ちがう.*どれ", "ちがうのどーれだ"),
            (r"読めますか", "漢字の読み"), (r"都道府県|県庁|県の形", "都道府県"), (r"ひらがな", "ひらがな十字"), (r"漢字.*間違い探し|漢字間違い", "漢字の間違い探し"),
            (r"間違い探し|見つけられる", "間違い探し1問")]
    fmt = next((n for p, n in fmts if re.search(p, title)), "その他" if name else "その他（outputs に記録なし）")
    opening = "—"
    for f in ([folder / "timeline.json", folder / "plan.json", folder.parent / "plan.json"] if folder else []):
        if f.exists():
            try:
                j = json.loads(f.read_text(encoding="utf-8"))
            except Exception:
                continue
            o = j.get("opening") if isinstance(j, dict) else None
            if o:
                opening = str(o)
                break
    rules = [(r"^シニアの間違い探し｜", "シニアの間違い探し｜〇〇の1問"), (r"見つけられる", "◯つ見つけられる？"), (r"なーんだ", "〇〇はなーんだ？"),
             (r"ちがう.*どれ", "ちがう〇〇はどれ？"), (r"漢字間違い探し|漢字の間違い探し", "「〇〇」の漢字間違い探し"), (r"読めますか", "〇〇の漢字、読めますか？"),
             (r"クイズ", "〇〇クイズ"), (r"は？", "〇〇は？（問いかけ）")]
    tt = next((n for p, n in rules if re.search(p, title)), "その他")
    return {"形式": fmt, "冒頭": opening, "題名の型": tt}


def agg(rows, key, imp, clk, extra=None):
    g = defaultdict(lambda: {"n": 0, "imp": 0.0, "clk": 0.0})
    for r in rows:
        if r.get(imp) is None:
            continue
        a = g[r[key]]
        a["n"] += 1
        a["imp"] += r[imp]
        a["clk"] += r[clk]
    return g


def verdict(g):
    ok = {k: v for k, v in g.items() if v["n"] >= MIN_N and v["imp"] >= MIN_IMP}
    short = [f"{k}（{v['n']}本・{v['imp']:,.0f}）" for k, v in g.items() if k not in ok]
    if len(ok) < 2:
        return "判定できない" + (f"：足りない＝{'、'.join(short)}" if short else "")
    rate = {k: v["clk"] / v["imp"] for k, v in ok.items()}
    hi, lo = max(rate, key=rate.get), min(rate, key=rate.get)
    r = rate[hi] / rate[lo] if rate[lo] else float("inf")
    s = f"**{hi} の勝ち**（{r:.2f}倍）" if r >= WIN else f"差なし（{r:.2f}倍）"
    return s + (f"。まだ足りない案：{'、'.join(short)}" if short else "")


def imp_trend(tab):
    """長尺の表示回数の推移（1本あたり）。毎週の定例で出す（2026-12-27 定例の決定）。
    公開後7日の表示回数＝studio/longs_ctr.csv の「168時間」の行（事業部長の 6:19 のタスク）。無い回は48時間・96時間と、
    Studio の28日の表の合計（書き出しの日までの日数つき）を並べる。"""
    from datetime import datetime as _dt
    pts = defaultdict(dict)
    f = STUDIO / "longs_ctr.csv"
    if f.exists():
        for r in clean_rows(f):
            h = next((x for x in ("168", "96", "48") if x in r.get("時点", "")), None)
            if h and num(r.get("表示回数")) is not None:
                pts[r["動画ID"]][h] = num(r["表示回数"])
    exp = None
    try:
        exp = date.fromisoformat(tab.parent.name[:10])
    except Exception:
        pass
    L = ["## 0. 長尺の表示回数の推移（1本あたり）", "",
         f"- 出典：`studio/longs_ctr.csv`（48・96・168時間）と `{tab.relative_to(ROOT)}`（28日の合計＝書き出しの日までの累計）。"
         "公開後7日の数字は「168時間」の行が入ると埋まる。", "",
         "| 公開（米国時間） | 動画ID | タイトル | 48時間 | 96時間 | 7日 | 28日の表の合計 | 書き出しまでの日数 |", "|---|---|---|---|---|---|---|---|"]
    rows = []
    for r in clean_rows(tab):
        if r["コンテンツ"] == "合計" or (num(r.get("長さ")) or 0) <= 300:
            continue
        try:
            d = _dt.strptime(r.get("動画公開時刻", ""), "%b %d, %Y").date()
        except ValueError:
            continue
        if exp and (exp - d).days > 35:
            continue
        rows.append((d, r))
    for d, r in sorted(rows, key=lambda x: x[0], reverse=True):
        p = pts.get(r["コンテンツ"], {})
        f_ = lambda k: f"{p[k]:,.0f}" if k in p else "—"
        L.append(f"| {d} | `{r['コンテンツ']}` | {r['動画のタイトル'][:30]} | {f_('48')} | {f_('96')} | {f_('168')} | "
                 f"{num(r.get('サムネイルのインプレッション')) or 0:,.0f} | {(exp - d).days if exp else '—'} |")
    return L + [""]


def main():
    today = datetime.now(ZoneInfo("Asia/Tokyo")).date()
    vfile = sorted(DAILY.glob("*_videos.csv"))[-1]
    vids = list(csv.DictReader(vfile.open(encoding="utf-8")))
    tabs = studio_tables()
    st = {}
    viewed_col = None
    if tabs:
        rows = clean_rows(tabs[0])
        viewed_col = next((h for h in (rows[0] if rows else {}) if "スワイプ" in h or "視聴した割合" in h or "視聴を継続" in h), None)
        for r in rows:
            st[r["コンテンツ"]] = r
    tr = traffic_table()
    fmap = folders()
    longs, shorts = [], []
    for v in vids:
        vid = v["video"]
        s = st.get(vid, {})
        imp = num(s.get("サムネイルのインプレッション"))
        ctr = num(s.get("サムネイルのクリック率 (%)"))
        base = {"動画ID": vid, "公開": v["published"], "タイトル": v["title"], "再生": int(num(v["views"]) or 0)}
        if v["type"] == "長尺":
            r = dict(base, **long_attrs(fmap.get(vid), v["title"]))
            r.update(imp=imp, clk=(imp * ctr / 100) if imp is not None and ctr is not None else None, ctr=ctr,
                     平均視聴率=num(v["avg_view_pct"]))
            longs.append(r)
        else:
            r = dict(base, **short_attrs(fmap.get(vid), v["title"]))
            views = num(v["views"]) or 0
            r.update(見た割合=num(s.get(viewed_col)) if viewed_col else None, 平均視聴率=num(v["avg_view_pct"]),
                     登録=num(v["subs_net"]) or 0, views=views)
            shorts.append(r)
    OUT.mkdir(parents=True, exist_ok=True)
    L = [f"# テストの集計 {today}（scripts/test_board.py が自動作成）", "",
         f"- 出典：Studio の表 `{tabs[0].relative_to(ROOT) if tabs else 'なし'}`（表示回数・クリック率。28日の合計）／Analytics API `{vfile.relative_to(ROOT)}`（再生・平均視聴率・登録）。",
         f"- 判定の条件：1案{MIN_N}本以上・表示の合計{MIN_IMP:,}以上・{WIN}倍以上の差（knowledge/tests.md）。題材の差が混ざるので、本数が少ないうちは傾向として読む。",
         "- **流入元：** " + (f"流入元別の表 `{tr.relative_to(ROOT)}` あり" if tr else
                            "流入元別の表が無いので、**全体のクリック率**で集計した（同じ流入元どうしの比較はできていない）。Studio の詳細 → トラフィック ソースを動画ごとに書き出して studio/ に置けば、自動で切り替える。"),
         ""]
    if tabs:
        L += imp_trend(tabs[0])
    L += ["## 1. 長尺のサムネ（間違い探し・文字クイズは分けて集計）", ""]
    for kind in ("間違い探し", "文字クイズ"):
        rows = [r for r in longs if r["種類"] == kind and r["imp"] is not None]
        L += [f"### {kind}（数字のある {len(rows)}本）", "", "| 要素 | 案 | 本数 | 表示 | クリック率 |", "|---|---|---|---|---|"]
        for key in ("帯の色", "フックの軸", "絵の型", "タイトルの型"):
            g = agg(rows, key, "imp", "clk")
            for k, a in sorted(g.items()):
                L.append(f"| {key} | {k} | {a['n']} | {a['imp']:,.0f} | {a['clk'] / a['imp'] * 100:.2f}% |" if a["imp"] else f"| {key} | {k} | {a['n']} | 0 | — |")
            L.append(f"| {key} | **判定** | | | {verdict(g)} |")
        L.append("")
    L += ["### 長尺の記録（1本1行）", "", "| 公開 | 動画ID | 種類 | フック | 絵の型 | 帯 | タイトルの型 | 表示 | クリック率 | 平均視聴率 |", "|---|---|---|---|---|---|---|---|---|---|"]
    for r in sorted(longs, key=lambda r: r["公開"], reverse=True):
        imp = "—" if r["imp"] is None else f"{r['imp']:,.0f}"
        ctr = "—" if r["ctr"] is None else f"{r['ctr']}%"
        avp = "—" if r["平均視聴率"] is None else f"{r['平均視聴率']}%"
        L.append(f"| {r['公開']} | `{r['動画ID']}` | {r['種類']} | {r['フック']} | {r['絵の型']} | {r['帯の色']} | {r['タイトルの型']} | {imp} | {ctr} | {avp} |")
    L += ["", "## 2. ショート", "",
          f"- 見た割合（スワイプされなかった割合）：{'Studio の列「' + viewed_col + '」' if viewed_col else '**Studio の表にこの列が無い**（Studio の詳細 → ショートの「視聴した割合」を書き出して studio/ に置く）'}。",
          "- 最後まで見た割合：API に無いので、平均視聴率で代わりにした（100%を超えるのはループ再生）。", "",
          "| 要素 | 案 | 本数 | 再生 | 平均視聴率（再生で重み） | 登録/1,000再生 | 見た割合（1本ずつの平均） |", "|---|---|---|---|---|---|---|"]
    for key in ("形式", "冒頭", "題名の型"):
        g = defaultdict(lambda: {"n": 0, "v": 0.0, "pv": 0.0, "s": 0.0, "w": []})
        for r in shorts:
            a = g[r[key]]
            a["n"] += 1
            a["v"] += r["views"]
            a["pv"] += (r["平均視聴率"] or 0) * r["views"]
            a["s"] += r["登録"]
            if r["見た割合"] is not None:
                a["w"].append(r["見た割合"])
        for k, a in sorted(g.items(), key=lambda x: -x[1]["v"]):
            L.append(f"| {key} | {k} | {a['n']} | {a['v']:,.0f} | {a['pv'] / a['v']:.1f}% | {a['s'] / a['v'] * 1000:.2f} | "
                     f"{sum(a['w']) / len(a['w']):.1f}% |" if a["v"] and a["w"] else
                     f"| {key} | {k} | {a['n']} | {a['v']:,.0f} | {(a['pv'] / a['v']) if a['v'] else 0:.1f}% | {(a['s'] / a['v'] * 1000) if a['v'] else 0:.2f} | — |")
    (OUT / f"board_{today}.md").write_text("\n".join(L) + "\n", encoding="utf-8")
    with (OUT / f"board_{today}.csv").open("w", encoding="utf-8", newline="") as f:
        keys = ["動画ID", "公開", "種類", "フック", "フックの軸", "絵の型", "帯の色", "タイトルの型", "形式", "冒頭", "題名の型", "imp", "ctr", "平均視聴率", "見た割合", "登録", "再生", "タイトル"]
        w = csv.DictWriter(f, fieldnames=keys, extrasaction="ignore")
        w.writeheader()
        w.writerows(longs + shorts)
    print(f"書きました: departments/analytics/tests/board_{today}.md（長尺{len(longs)}・ショート{len(shorts)}）")


def before(ids):
    """変える前の数字：再生・平均視聴時間は Analytics API の直近7日（video_daily）。表示回数・クリック率は Studio の表
    （*_7d のフォルダがあればそれ＝7日、無ければ最新の28日の表で、そう書く）。"""
    vd = sorted(DAILY.glob("*_video_daily.csv"))[-1]
    rows = list(csv.DictReader(vd.open(encoding="utf-8")))
    last = max(r["day"] for r in rows)
    days = sorted({r["day"] for r in rows})[-7:]
    tabs = studio_tables()
    t7 = [f for f in tabs if "_7d" in f.parent.name]
    tab = (t7 or tabs or [None])[0]
    st = {r["コンテンツ"]: r for r in clean_rows(tab)} if tab else {}
    span = "7日" if t7 else "28日（7日の表が無い）"
    print(f"| 動画ID | 再生（{days[0]}〜{last}） | 平均視聴時間 | 表示回数（Studio {span}・{tab.parent.name if tab else 'なし'}） | クリック率 |")
    print("|---|---|---|---|---|")
    for vid in ids:
        rr = [r for r in rows if r["video"] == vid and r["day"] in days]
        v = sum(num(r["views"]) or 0 for r in rr)
        avd = sum((num(r["averageViewDuration"]) or 0) * (num(r["views"]) or 0) for r in rr) / v if v else 0
        s = st.get(vid, {})
        print(f"| `{vid}` | {v:,.0f} | {int(avd) // 60}:{int(avd) % 60:02d} | {s.get('サムネイルのインプレッション', '—') or '—'} | {(s.get('サムネイルのクリック率 (%)') or '—') + ('%' if s.get('サムネイルのクリック率 (%)') else '')} |")


if __name__ == "__main__":
    if len(sys.argv) > 2 and sys.argv[1] == "before":
        before(sys.argv[2:])
    else:
        main()
