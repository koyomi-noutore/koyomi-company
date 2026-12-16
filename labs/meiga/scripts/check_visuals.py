"""同じ絵・同じカットの繰り返しを、数字で見つけて止める。2026-12-04（Ichiro指摘：叫び・神奈川沖浪裏で同じ絵が何度も出た）。
決まり（knowledge/production_rules.md 4-6）：
  1. 1枚の絵が続けて映るのは 6.0秒まで。長い文は絵を2枚に分ける。
  2. 同じ絵を、続く2つの文に使わない（間に別の絵を挟んでも、3区間以内の再登場は不可）。
  3. 本編で同じ絵を使うのは2回まで。本物の絵（PAINT）は本編で3回まで。
  4. 絵どうしの似ている度合い（0〜1）：0.85以上は「同じ絵」→ どこにも使えない（作り直し）。
     隣り合う区間は 0.70 未満にする。
  5. 絵ごとに camera（引き・中・寄り・見上げ・見下ろし）を必ず書く。同じ場面（同じマスターから続く絵）が
     編集（base）は使わない（12-08 V-13：編集した絵は必ず0.85以上になり、4で使えなくなる）。
使い方: python3 scripts/check_visuals.py 03_wave          （絵ができた後：全部調べる）
        python3 scripts/check_visuals.py 03_wave --plan   （お金を使う前：計画だけ調べる。make_images.py が最初に呼ぶ）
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

HANDS = re.compile(r"\bhands?\b", re.I)
OWNER = re.compile(r"(painter|vermeer|artist|\bman\b|\bmen\b|woman|women|girl|boy|auctioneer|assistant|worker|monk|king|queen|soldier|\bhis\b|\bher\b|their|\w+'s)\W+(\w+\W+){0,3}hands?", re.I)
CAMERAS = {"引き", "中", "寄り", "見上げ", "見下ろし"}

def plan_rules(ep, seg):
    """お金を使う前に分かる決まり（カメラ・系統）"""
    ng = []
    shots = {s["key"]: s for s in json.load(open(os.path.join(ROOT, "plans", ep + ".json"), encoding="utf-8"))["shots"]}
    def root(k, n=0):
        s = shots.get(k, {}); up = s.get("base") or (s.get("refs") or [None])[0]
        return root(up, n + 1) if up and n < 10 else k
    for k, s in shots.items():
        if s.get("camera") not in CAMERAS: ng.append(f"絵 {k} に camera（{'・'.join(sorted(CAMERAS))}）が書かれていない")
        # V-13（12-08）：編集（base）は構図をそのまま残すので、必ず「ほぼ同じ絵（0.85以上）」になり V-5 で使えない
        # できている絵は作り直さない（C-4）ので、まだ無い絵だけを止める（12-14：05で既存の絵まで止めた反省）
        done = os.path.exists(os.path.join(ROOT, "work", ep, k + ".png")) or os.path.exists(os.path.join(ROOT, "assets", ep, k + ".jpg"))
        if s.get("base") and not s.get("crop") and not done:
            ng.append(f"絵 {k} が編集（base: {s['base']}）で作る計画 → 編集は使わない。refs にして新しく描く（場面の説明も prompt に書く）")
        # V-15（12-16 #18）：「手」の絵で持ち主を書かないと、画風の手本（人物画）の人がもう1人描かれる（05：少女が2人）
        if not done and HANDS.search(s.get("prompt", "")) and not OWNER.search(s.get("prompt", "")):
            ng.append(f"絵 {k}：手が出てくるのに、誰の手か書いていない → 「the painter's hands」のように持ち主を名指しする")
    for i in range(1, len(seg)):
        a, b = seg[i - 1][1], seg[i][1]
        if "PAINT" in (a, b) or a not in shots or b not in shots: continue
        if shots[b].get("base") == a or shots[a].get("base") == b:
            ng.append(f"文{seg[i][0]}: 編集で作った {b if shots[b].get('base') == a else a} が元の絵と隣り合っている（構図が同じになる）")
        elif root(a) == root(b) and shots[a].get("camera") == shots[b].get("camera"):
            ng.append(f"文{seg[i][0]}: 同じ場面の {a} と {b} が同じカメラ（{shots[a].get('camera')}）で続く")
    return ng

def check(ep, quiet=False, plan_only=False):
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
    F, S = ({}, {}) if plan_only else similarity(ep)
    ng = plan_rules(ep, seg)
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
    plan_only = "--plan" in sys.argv
    ok = all([check(e, plan_only=plan_only) for e in sys.argv[1:] if not e.startswith("--")])
    sys.exit(0 if ok else 1)
