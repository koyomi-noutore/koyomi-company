"""1問ショートに使える「まだ使っていない問題」を、違いの種類のかたよりが無いものだけ、上級も含めて一覧にする（2026-12-21 段3）。
  python3 scripts/short_candidates.py [--json 出力]
元の長尺が公開済み（upload.json があり、outputs の予約表で公開済みか予約中）の回だけ。色の違いは1問に1つまで、type が全部ある問だけ。
"""
import json, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
import short_stock as S
import diff_types as D
ROOT = S.ROOT


def main():
    h = S.hashes()
    marks = S.used_marks(h)
    out, seen = [], set()
    for e in sorted(S.SAFE):
        d = S.OUT / e
        if not (d / "plan.json").exists():
            continue
        P = json.loads((d / "plan.json").read_text(encoding="utf-8"))
        up = d / "upload.json"
        long_id = json.loads(up.read_text(encoding="utf-8")).get("video_id") if up.exists() else None
        for Q in P["questions"]:
            k = h.get((e, Q["q"]))
            if not k or k in marks or k in seen:
                continue
            ts = [D.norm(x.get("type")) for x in Q["diffs"]]
            if None in ts or ts.count("色") > 1 or len(set(ts)) < len(ts):
                continue
            seen.add(k)
            out.append({"ep": e, "q": Q["q"], "scene": Q["scene"], "level": Q["level"], "types": ts, "long_id": long_id})
    if "--json" in sys.argv:
        Path(sys.argv[sys.argv.index("--json") + 1]).write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    from collections import Counter
    print(len(out), dict(Counter(x["level"] for x in out)))
    for x in out:
        print(x["ep"], x["q"], x["level"], x["scene"], x["types"], x["long_id"])


if __name__ == "__main__":
    main()
