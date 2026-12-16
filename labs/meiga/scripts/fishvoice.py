"""外から受け取った声（Fish Audio など）を、文・句に合わせて切り分ける。2026-12-01。
声の中の無音の区切り（区間）と、原稿の「読点・句点で区切った塊」のモーラ数を、動的計画法で対応づける。
→ 文ごとの音声の切り出しと、字幕用の句の時刻が手に入る。
"""
import numpy as np, subprocess
import karaoke as K

def load(path, sr):
    pcm = subprocess.run(["ffmpeg", "-loglevel", "error", "-i", path, "-f", "f32le", "-ac", "1", "-ar", str(sr), "-"],
                         capture_output=True).stdout
    return np.frombuffer(pcm, np.float32).copy()

def clauses_of(sentences):
    """[(文番号, 塊の文字, モーラ数, その塊の句[(表記, モーラ)])]"""
    out = []
    for si, s in enumerate(sentences):
        cur = []
        for p, m in K.phrases(s):
            cur.append((p, m))
            if p.endswith(("、", "。")):
                out.append((si, "".join(q for q, _ in cur), sum(q for _, q in cur), cur)); cur = []
        if cur: out.append((si, "".join(q for q, _ in cur), sum(q for _, q in cur), cur))
    return out

def align(v, sr, sentences, thr=None):
    """戻り値：塊ごとの（文番号, 句[(表記, 始, 終)]）、文ごとの（始, 終）"""
    if thr is None: thr = max(0.01, np.percentile(np.abs(v), 90) * 0.08)
    runs = K.speech_runs(v, sr, thr=thr, min_gap=0.09)
    cl = clauses_of(sentences)
    R, C = len(runs), len(cl)
    speech = sum(b - a for a, b in runs); rate = speech / max(1, sum(c[2] for c in cl))
    INF = 1e18; dp = np.full((C + 1, R + 1), INF); bk = {}
    dp[0, 0] = 0
    for i in range(C + 1):
        for j in range(R + 1):
            if dp[i, j] >= INF: continue
            for a in (1, 2, 3):
                for b in (1, 2, 3):
                    if i + a > C or j + b > R: continue
                    if len({cl[k][0] for k in range(i, i + a)}) > 1:
                        # 文の区切りを1つの塊にまとめるのは避ける。区間が2つ以上でも、文の境目が声の途中（区間の中）に
                        # 割り振られて字幕が1句ずつずれる（12-16 #19：14 オフィーリア「生と死の…」から後がずれた）
                        pen = 4.0 if b == 1 else 2.0
                    else: pen = 0.0
                    dur = sum(runs[k][1] - runs[k][0] for k in range(j, j + b))
                    exp = rate * sum(cl[k][2] for k in range(i, i + a))
                    c = (dur - exp) ** 2 + pen + 0.05 * (a + b - 2)
                    if dp[i, j] + c < dp[i + a, j + b]:
                        dp[i + a, j + b] = dp[i, j] + c; bk[(i + a, j + b)] = (i, j)
    path, cur = [], (C, R)
    while cur != (0, 0):
        prev = bk[cur]; path.append((prev, cur)); cur = prev
    path.reverse()
    res = []
    for (i0, j0), (i1, j1) in path:
        t0, t1 = runs[j0][0], runs[j1 - 1][1]
        tot = sum(cl[k][2] for k in range(i0, i1)) or 1; t = t0
        for k in range(i0, i1):
            d = (t1 - t0) * cl[k][2] / tot; ph, tt = [], t
            for p, m in cl[k][3]:
                dd = d * m / (cl[k][2] or 1); ph.append((p, tt, tt + dd)); tt += dd
            res.append((cl[k][0], ph)); t += d
    sent = {}
    for si, ph in res:
        a, b = ph[0][1], ph[-1][2]
        sent[si] = (min(a, sent.get(si, (a, b))[0]), max(b, sent.get(si, (a, b))[1]))
    return res, [sent[i] for i in range(len(sentences))]
