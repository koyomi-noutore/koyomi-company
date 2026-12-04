"""同じ絵・同じカットの繰り返しを、数字で見つけて止める。2026-12-04（Ichiro指摘：叫び・神奈川沖浪裏で同じ絵が何度も出た）。
決まり（knowledge/production_rules.md 4-6）：
  1. 1枚の絵が続けて映るのは 6.0秒まで。長い文は絵を2枚に分ける。
  2. 同じ絵を、続く2つの文に使わない（間に別の絵を挟んでも、3区間以内の再登場は不可）。
  3. 本編で同じ絵を使うのは2回まで。本物の絵（PAINT）は本編で3回まで。
  4. 絵どうしの似ている度合い（0〜1）：0.85以上は「同じ絵」→ どこにも使えない（作り直し）。
     隣り合う区間は 0.70 未満にする。
使い方: python3 scripts/check_visuals.py 03_wave   （声がある回は秒数も、絵がある回は似ている度合いも調べる）
"""
import os, sys, re, json, itertools
import numpy as np, cv2
sys.path.insert(0, os.path.dirname(__file__))
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MAX_SEC, SAME, NEAR, MAX_USE, MAX_PAINT, GAP = 6.0, 0.85, 0.70, 2, 3, 3

def feat(p):
    im = cv2.resize(cv2.imread(p), (72, 128), interpolation=cv2.INTER_AREA)
    g = cv2.GaussianBlur(cv2.cvtColor(im, cv2.COLOR_BGR2GRAY).astype(np.float32), (5, 5), 0)
    return (g - g.mean()) / (g.std() + 1e-6)

def similarity(ep):
    """{(a,b): 似ている度合い}（assets/<回>/*.jpg があるものだけ）"""
    d = os.path.join(ROOT, "assets", ep); F = {}
    if os.path.isdir(d):
        for f in sorted(os.listdir(d)):
            if f.endswith(".jpg"): F[f[:-4]] = feat(os.path.join(d, f))
    S = {}
    for a, b in itertools.combinations(F, 2):
        S[(a, b)] = S[(b, a)] = float((F[a] * F[b]).mean())
    return F, S

def check(ep, quiet=False):
    P = json.load(open(os.path.join(ROOT, "plans", ep + "_edit.json"), encoding="utf-8"))
    doc = open(os.path.join(ROOT, "docs", P["script_doc"]), encoding="utf-8").read()
    body = re.search(r"## " + P["script_no"] + r" .*?\n(.*?)(?=\n## |\Z)", doc, re.S).group(1)
    SENT = [l.strip() for l in body.split("\n") if l.strip()]
    # 文の長さ（声があれば声から、なければ1文字0.17秒で見積もり）
    dur = [len(s) * 0.17 for s in SENT]
    vp = os.path.join(ROOT, "assets", "voice", P["voice"])
    if os.path.exists(vp):
        import fishvoice as FV
        v = FV.load(vp, 16000); _, st = FV.align(v, 16000, SENT); dur = [b - a for a, b in st]
    seg = []   # (文番号, 絵, 秒)
    for j, item in enumerate(P["body"], start=1):
        ks = item if isinstance(item, list) else [item]
        for k in ks: seg.append((j, k, dur[j] / len(ks)))
    F, S = similarity(ep)
    ng = []
    for i, (j, k, s) in enumerate(seg):
        if s > MAX_SEC: ng.append(f"文{j}「{SENT[j][:14]}」の絵 {k} が {s:.1f}秒続く（{MAX_SEC}秒まで。絵を足して分ける）")
        for back in range(1, GAP + 1):
            if i - back >= 0 and seg[i - back][1] == k:
                ng.append(f"文{j} の絵 {k} が {back}区間前にも出ている"); break
        if i and k != "PAINT" and seg[i - 1][1] != "PAINT" and S.get((seg[i - 1][1], k), 0) >= NEAR:
            ng.append(f"文{j}: 隣の {seg[i-1][1]} と {k} が似すぎ（{S[(seg[i-1][1], k)]:.2f}）")
    uses = {}
    for _, k, _ in seg: uses[k] = uses.get(k, 0) + 1
    for k, n in uses.items():
        if k == "PAINT" and n > MAX_PAINT: ng.append(f"本物の絵が本編で {n}回（{MAX_PAINT}回まで）")
        if k != "PAINT" and n > MAX_USE: ng.append(f"絵 {k} を本編で {n}回使っている（{MAX_USE}回まで）")
    for (a, b), v in S.items():
        if a < b and v >= SAME: ng.append(f"絵 {a} と {b} がほぼ同じ絵（{v:.2f}）→ どちらかを別の構図で作り直す")
    for k in [k for _, k, _ in seg] + P["hook"]["cuts"]:
        if k != "PAINT" and F and k not in F: ng.append(f"絵 {k} がまだない")
    if not quiet:
        longest = max(s for _, _, s in seg)
        print(f"{ep}: 区間{len(seg)} 最長{longest:.1f}秒 → {'OK' if not ng else 'NG ' + str(len(ng)) + '件'}")
        for x in dict.fromkeys(ng): print("  -", x)
    return not ng

if __name__ == "__main__":
    ok = all([check(e) for e in sys.argv[1:]])
    sys.exit(0 if ok else 1)
