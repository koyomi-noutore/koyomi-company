"""違いの案を、すべての回（outputs/*/plan.json と knowledge/episode-index.md）の違いと照らす（2026-12-01：言い換えの重なりの見逃し対策）。
物は scripts/ep_check の _objects_of（言い換え表 _ALIAS つき）、変化は _change_of で比べる。
使い方：python3 scripts/diff_lookup.py "<label>" ["<label>" ...]   → 同じ物の違いを全部出し、同じ変化なら「重なり」
"""
import json
import os
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
os.environ.setdefault("KOYOMI_EPISODE_DIR", str(ROOT / "outputs/2026-11-23_012"))
sys.path.insert(0, str(ROOT / "scripts"))
import ep_check as C


def all_labels():
    out = []
    for p in sorted(ROOT.glob("outputs/*/plan.json")):
        if "prototypes" in p.parts:
            continue
        try:
            P = json.loads(p.read_text(encoding="utf-8"))
        except Exception:
            continue
        for Q in P.get("questions", []):
            for d in Q.get("diffs", []):
                out.append((p.parent.name, Q.get("q"), d.get("label", "")))
    idx = ROOT / "knowledge/episode-index.md"
    if idx.exists():
        for ln in idx.read_text(encoding="utf-8").splitlines():
            m = re.match(r"\| (第\d+回)", ln)
            if not m:
                continue
            for q, body in re.findall(r"(\d+)[^（／|]*（([^）]*)）", ln):
                for lab in body.split("・"):
                    out.append((m.group(1), int(q), lab.strip()))
    return out


def lookup(label):
    o1, c1 = C._objects_of(label), C._change_of(label)
    hits = []
    for ep, q, lab in all_labels():
        o2 = C._objects_of(lab)
        if any(C._same_obj(a, b) for a in o1 for b in o2):
            hits.append((ep, q, lab, C._change_of(lab) == c1))
    return hits


if __name__ == "__main__":
    for lab in sys.argv[1:]:
        hs = lookup(lab)
        same = [h for h in hs if h[3]]
        print(f"「{lab}」：同じ物 {len(hs)} 件、そのうち同じ変化（重なり）{len(same)} 件")
        for ep, q, l2, s in hs:
            print(f"  {'【重なり】' if s else '　'} {ep} 第{q}問「{l2}」")
