"""違いの種類のかたよりの確認（2026-12-01 CEO【厳守・違いの種類のかたより】）。
種類：消える／増える／大きさ／向き・回転／形／色／模様／数／位置。
  - 1問（3つの違い）のうち色は1つまで。3つは別の種類。
  - 1本（全10問・30の違い）のうち色は4分の1（7つ）まで。種類は6つ以上。同じ種類が1本の半分を超えない。
  - 超長尺（全30問・90の違い。2026-12-15）：10問ごとの区切りでも色は7つまで。1本の色は30の違いあたり7つ（30問で21つ）まで。
  - plan.json の各違いに type を必ず書く（無いものは label から判定して「推定」と出す。作る前の確認では type 無しは止める）。
使い方：python3 scripts/diff_types.py <回のフォルダ または plan.json> [--strict]   （--strict＝type の無い違いも止める）
preflight の upload（間違い探し）と make_episode の pictures・check の前で呼ぶ。
"""
import json
import re
import sys
from collections import Counter
from pathlib import Path

TYPES = ("消える", "増える", "大きさ", "向き", "形", "色", "模様", "数", "位置")
ALIAS = {"なくなる": "消える", "ない": "消える", "へる": "消える", "減る": "消える", "いない": "消える", "消えた": "消える",
         "回転": "向き", "向き・回転": "向き", "反転": "向き", "形が違う": "形", "かたち": "形", "サイズ": "大きさ",
         "柄": "模様", "もよう": "模様", "数が違う": "数", "個数": "数", "場所": "位置", "位置が違う": "位置", "増えた": "増える"}
COLORS = "赤|青|緑|黄|黄色|白|黒|茶|紫|ピンク|水色|オレンジ|金|銀|灰|紺|緑色|茶色|むらさき|みどり|あお|あか|きいろ"


def norm(t):
    t = (t or "").strip()
    t = ALIAS.get(t, t)
    if t.startswith("色"):
        return "色"
    return t if t in TYPES else None


def guess(label):
    """type が無い古い回：答えの説明（label）から推定。"""
    s = label or ""
    if re.search(r"(がない|がいない|が消え|なくなる|が減)", s):
        return "消える"
    if re.search(r"(増え|もう1|もうひと|が[2-9２-９]つに|になる$)", s) and "増" in s:
        return "増える"
    if re.search(r"[0-9０-９一二三四五六七八九十]+(つ|個|本|枚|匹|羽|人|段)", s):
        return "数"
    if re.search(r"(大きい|小さい|長い|短い|太い|細い|高い|低い)", s):
        return "大きさ"
    if re.search(r"(向き|横向|逆|反対|回って|傾)", s):
        return "向き"
    if re.search(r"(丸い|四角|三角|ハート|星形|形)", s):
        return "形"
    if re.search(r"(しま|水玉|模様|チェック|格子|花柄|柄)", s):
        return "模様"
    if re.search(r"(位置|場所|移って|ずれ|左に|右に|上に|下に)", s):
        return "位置"
    if re.search(rf"が({COLORS})", s) or re.search(rf"({COLORS})(い|色)?$", s):
        return "色"
    return "?"


def load(target):
    p = Path(target)
    p = p / "plan.json" if p.is_dir() else p
    return json.loads(p.read_text(encoding="utf-8"))


def count(P):
    """[(問, [(label, 種類, 推定か)])]"""
    out = []
    for i, Q in enumerate(P["questions"], 1):
        ds = []
        for d in Q.get("diffs", []):
            t = norm(d.get("type"))
            ds.append((d.get("label", ""), t or guess(d.get("label")), t is None))
        out.append((Q.get("q", i), ds))
    return out


def problems(P, strict=False):
    rows = count(P)
    probs = []
    allt = Counter()
    for q, ds in rows:
        ts = [t for _, t, _ in ds]
        allt.update(ts)
        if strict:
            for lab, t, g in ds:
                if g:
                    probs.append(f"第{q}問「{lab}」に type が無い（{'/'.join(TYPES)} のどれかを書く）")
        c = Counter(ts)
        if c["色"] > 1:
            probs.append(f"第{q}問：色の違いが {c['色']} つ（1問に1つまで）：{[l for l, t, _ in ds if t == '色']}")
        dup = [t for t, n in c.items() if n > 1 and t != "色"]
        if dup:
            probs.append(f"第{q}問：同じ種類が2つ以上（{dup}。3つは別の種類にする）")
    n = sum(allt.values())
    lim = max(7, (7 * n) // 30) if n >= 28 else max(1, n // 4)      # 30の違い（10問）あたり色7つまで。超長尺（30問＝90の違い）は21つまで。端数は切り捨て（44問＝132の違いは30つまで。2026-12-20 CEO承認）
    if len(rows) > 10:        # 超長尺（2026-12-15）：10問ごとの区切りでも、色は7つまで（10問の決まりをそのまま各区切りに当てる）
        for b in range(0, len(rows), 10):
            nc = sum(1 for _q, ds in rows[b:b + 10] for _l, t, _g in ds if t == "色")
            if nc > 7:
                probs.append(f"第{rows[b][0]}問〜第{rows[min(b + 9, len(rows) - 1)][0]}問：色の違いが {nc} つ（10問あたり7つまで）")
    if allt["色"] > lim:
        probs.append(f"1本：色の違いが {allt['色']}／{n}（{lim}つまで）")
    kinds = [t for t in allt if t in TYPES]
    if n >= 28 and len(kinds) < 6:
        probs.append(f"1本：種類が {len(kinds)} つ（6つ以上）：{dict(allt)}")
    big = [t for t, k in allt.items() if k > n / 2]
    if big:
        probs.append(f"1本：{big} が半分を超える（{dict(allt)}）")
    return probs, allt


if __name__ == "__main__":
    a = sys.argv[1:]
    P = load(a[0])
    probs, allt = problems(P, "--strict" in a)
    print("種類：", dict(allt))
    print("違いの種類の確認：" + ("合格" if not probs else "不合格\n  " + "\n  ".join(probs)))
    sys.exit(1 if probs else 0)
