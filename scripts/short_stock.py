"""1問のショートに使える「まだ使っていない問題」の在庫表（2026-12-19 定例：同じ問題をショートに2回使わない）。

同じ絵が別の回にも入っている（5問版の絵が10問版・総集編に再利用されている）ため、回と問の番号ではなく
元の絵（q*_a.png）の中身（md5）で「同じ問題」を決める。
使った印：plan.json の short/shorts の question、clip*/clip.json、outputs/2026-12-19_shorts/*/clip.json、
          knowledge/short-used-extra.json（outputs に残っていない3問ショートなど）。

使い方：
  python3 scripts/short_stock.py            # 使った問題の数と、残り（冬の絵・やさしい〜中級）を回ごとに表示
  python3 scripts/short_stock.py check 回のフォルダ 問   # その問題が使用済みかどうか（使用済みなら理由を出して終了コード1）
"""
import glob
import hashlib
import json
import os
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "outputs"
# 12月のショートに使ってよい回（冬の絵・監査合格・長尺が公開済みか予約済み）。秋の絵の回と、ボツ（第35〜41回）は入れない。
SAFE = {"2026-11-23_024", "2026-11-26_w10_005", "2026-11-26_w10_006", "2026-11-26_w10_008", "2026-11-29_043",
        "2026-11-30_042", "2026-11-30_044", "2026-11-30_045", "2026-11-30_046", "2026-11-30_047", "2026-11-30_048",
        "2026-12-14_049", "2026-12-14_050", "2026-12-14_051"}


def hashes():
    h = {}
    for f in glob.glob(str(OUT / "20*/q*_a.png")):
        d = os.path.basename(os.path.dirname(f))
        q = int(os.path.basename(f)[1:].split("_")[0])
        h[(d, q)] = hashlib.md5(open(f, "rb").read()).hexdigest()
    return h


def used_marks(h):
    marks = defaultdict(list)

    def mark(e, q, why):
        k = h.get((e, q))
        if k:
            marks[k].append(why)
    for d in sorted(glob.glob(str(OUT / "20*/"))):
        e = os.path.basename(d.rstrip("/"))
        pj = Path(d) / "plan.json"
        if not pj.exists():
            continue
        try:
            P = json.loads(pj.read_text(encoding="utf-8"))
        except Exception:
            continue
        for i, s in enumerate(P.get("shorts") or ([P["short"]] if P.get("short") else [])):
            if s.get("question"):
                mark(e, s["question"], f"{e}/short{i + 1}")
        for c in glob.glob(str(Path(d) / "clip*/clip.json")):
            for q in json.loads(Path(c).read_text(encoding="utf-8"))["questions"]:
                mark(e, q, f"{e}/{Path(c).parent.name}")
    for c in glob.glob(str(OUT / "2026-12-19_shorts/*/clip.json")):
        J = json.loads(Path(c).read_text(encoding="utf-8"))
        if J.get("intro_variant") == "B" and Path(c).parent.name.endswith("_B"):
            pass
        mark(J["source"], J["questions"][0], f"2026-12-19_shorts/{Path(c).parent.name}")
    ex = ROOT / "knowledge" / "short-used-extra.json"
    if ex.exists():
        for r in json.loads(ex.read_text(encoding="utf-8")):
            mark(r["episode"], r["q"], r["why"])
    return marks


def main():
    a = sys.argv[1:]
    h = hashes()
    marks = used_marks(h)
    if a and a[0] == "check":
        k = h[(Path(a[1]).name, int(a[2]))]
        if k in marks:
            print("使用済み：", marks[k])
            sys.exit(1)
        print("未使用")
        return
    print(f"使った問題（絵の種類）：{len(marks)}")
    by = defaultdict(lambda: defaultdict(list))
    seen = set()
    for d in sorted(glob.glob(str(OUT / "20*/"))):
        e = os.path.basename(d.rstrip("/"))
        if e not in SAFE:
            continue
        pj = Path(d) / "plan.json"
        if not pj.exists():
            continue
        P = json.loads(pj.read_text(encoding="utf-8"))
        for Q in P["questions"]:
            k = h.get((e, Q["q"]))
            if not k or k in marks or k in seen or Q["level"] == "上級":
                continue
            seen.add(k)
            by[e][Q["level"]].append(Q["q"])
    tot = 0
    for e, lv in by.items():
        n = sum(len(v) for v in lv.values())
        tot += n
        print(f"{e}：{n}問  " + " ".join(f"{k}{v}" for k, v in lv.items()))
    print(f"残り（冬の絵・やさしい〜中級）：{tot}問")


if __name__ == "__main__":
    main()
