"""Fish Audio の声の聞き比べ（冒頭約23秒）。2026-12-01。
Ichiroが作った声（同じ原稿）を、文と句に切り分けて、フックと本編に置き、字幕もその声に合わせる。
本物の声はフックの一言が約2.8〜3.0秒と、仮の声より長い。締めの「ジャン」に声がかぶらないよう、
予告編のカットを少しのばして、締めを2.75秒→3.25秒にした（カットはどれも拍に合ったまま）。
使い方: python3 -I scripts/voice_compare.py <作業フォルダ> <声1.mp3> <声2.mp3> ...
"""
import os, sys, shutil
sys.path.insert(0, os.path.dirname(__file__))
import numpy as np, cv2
from PIL import Image
import bgm, karaoke as K, fishvoice as F, hooks5 as h

out = os.path.join(h.ROOT, "out", "voice_compare"); os.makedirs(out, exist_ok=True)
W = h.WORK; SR = h.SR; FPS = h.FPS; B = h.B
VOICES = sys.argv[2:]
SCRIPT = ["モナ・リザを有名にしたのは、泥棒です。", "千九百十一年、パリ。", "あなたは今、休館日のルーヴル美術館にいます。",
          "誰もいない展示室は、しんと静まり返っています。", "そこへ、白いさぎょうぎの男が入ってきました。", "この美術館で働く、ガラス職人です。"]
# 声の原稿（読み間違い対策で一部をかな・漢数字に）と、字幕の表記は別。切り分けは字幕の表記で行う（モーラ数はほぼ同じ）
SCRIPT = ["モナ・リザを有名にしたのは、泥棒です。", "1911年、パリ。", "あなたは今、休館日のルーヴル美術館にいます。",
          "誰もいない展示室は、しんと静まり返っています。", "そこへ、白い作業着の男が入ってきました。", "この美術館で働く、ガラス職人です。"]
SHOW = {}
KEYS = ["休館日", "白い作業着の男", "ガラス職人"]

# ---- フックの組み直し（締めを3.25秒に） ----
h.HIT = 6.5 * B
D = 0.75; HOOK = h.HIT + 0.75 + D
h.CUTS = [(0, 2 * B, "mona"), (2 * B, 3 * B, "steal"), (3 * B, 4 * B, "paper"), (4 * B, 5 * B, "crowd"),
          (5 * B, 6 * B, "trunk"), (6 * B, h.HIT, "black"), (h.HIT, HOOK, "mona2")]
h.SUB = []
OFF = HOOK - 3.3; FREEZE = 4.3; BGM_DOWN = 0.7
T = HOOK + 19.0

def clean(fr):
    Hh, Ww = fr.shape[:2]
    y0, y1 = int(Hh * .70), int(Hh * .93); band = fr[y0:y1].copy()
    white = band.min(axis=2) > 200
    dark = cv2.dilate((band.max(axis=2) < 70).astype(np.uint8), np.ones((9, 9), np.uint8)) > 0
    mm = cv2.dilate(((white & dark) * 255).astype(np.uint8), np.ones((17, 17), np.uint8))
    fr[y0:y1] = cv2.inpaint(band, mm, 7, cv2.INPAINT_TELEA)
    cut = int(Hh * .155); nw = int(Ww * Hh / (Hh - cut))
    big = cv2.resize(fr[cut:], (nw, Hh), interpolation=cv2.INTER_CUBIC); x0 = (nw - Ww) // 2
    return np.ascontiguousarray(big[:, x0:x0 + Ww])

# ---- 字幕なしの下地を一度だけ ----
base = os.path.join(W, "vbase"); shutil.rmtree(base, ignore_errors=True); os.makedirs(base)
cap = cv2.VideoCapture(h.V3); VFPS = cap.get(cv2.CAP_PROP_FPS); idx, cur, last = -1, None, None
N = int(T * FPS)
for i in range(N):
    t = i / FPS
    if t < HOOK:
        fr = cv2.cvtColor(np.array(h.frame(t, i)), cv2.COLOR_RGB2BGR)
    else:
        want = int(max(t - OFF, FREEZE) * VFPS)
        while idx < want:
            ok, f = cap.read()
            if not ok: break
            idx += 1; cur = f; last = None
        if last is None: last = clean(cur.copy())
        fr = last
    cv2.imwrite(os.path.join(base, f"{i:05d}.jpg"), fr, [cv2.IMWRITE_JPEG_QUALITY, 95])

def norm(x, g): return x / (np.abs(x).max() + 1e-9) * g
for path in VOICES:
    vid = os.path.basename(path).split("-")[-1][:4]
    v = F.load(path, SR)
    res, sents = F.align(v, SR, SCRIPT)
    sp = np.concatenate([v[int(a * SR):int(b * SR)] for a, b in sents])
    v = v * (0.11 / (np.sqrt((sp ** 2).mean()) + 1e-9))           # 話し声の大きさをそろえる
    # 置き場所：フックの一言は0.05秒、本編は HOOK+0.05 から。文と文のすき間は声のまま
    place = {0: 0.05 - sents[0][0]}
    t = HOOK + 0.05
    for si in range(1, len(SCRIPT)):
        if si > 1: t = max(t, place[si - 1] + sents[si - 1][1] + (sents[si][0] - sents[si - 1][1]))
        place[si] = t - sents[si][0]
    n = int(T * SR); a = np.zeros(n, np.float32); hookv = np.zeros(n, np.float32); body = np.zeros(n, np.float32)
    for si, (s0, s1) in enumerate(sents):
        seg = v[int(max(0, s0 - 0.04) * SR):int((s1 + 0.12) * SR)]
        h.put(hookv if si == 0 else body, seg, s0 - 0.04 + place[si])
    h.put(a, bgm.duck(norm(bgm.piano(h.HIT, 0, style="R2"), 0.32 * BGM_DOWN), hookv[:int(h.HIT * SR)], 0.5), 0)
    for s0, _, k in h.CUTS:
        if k in ("steal", "paper", "crowd", "trunk"): h.put(a, bgm.hit(0.7, 0.45), s0)
    h.put(a, bgm.suckback(0.75), h.HIT - 0.75)
    h.put(a, bgm.stinger2("F2") * 0.6, h.HIT)
    after = HOOK - 0.3
    m = norm(bgm.piano(T - after, 0, style="R1", bpm=80), 0.28 * BGM_DOWN)
    m *= np.minimum(1, np.arange(len(m)) / (2.0 * SR))
    h.put(a, bgm.duck(m, body[int(after * SR):], 0.55), after)
    a += hookv + body
    a[-int(1.5 * SR):] *= np.linspace(1, 0, int(1.5 * SR))
    wav = os.path.join(W, "vc.wav"); h.write_wav(wav, a)
    # 字幕（本編だけ）
    sp_list = {}
    for si, ph in res:
        if si == 0: continue
        sp_list.setdefault(si, [])
        for p, s0, s1 in ph:
            for k2, v2 in SHOW.items(): p = p.replace(k2, v2)
            sp_list[si].append((p, s0 + place[si], s1 + place[si]))
    units = K.unit_list([sp_list[k] for k in sorted(sp_list)], KEYS)
    raw = os.path.join(W, "vc.mp4")
    vw = cv2.VideoWriter(raw, cv2.VideoWriter_fourcc(*"mp4v"), FPS, (h.W, h.H))
    for i in range(N):
        im = Image.open(os.path.join(base, f"{i:05d}.jpg")).convert("RGB")
        if i / FPS >= HOOK: im = K.draw_unit(im, units, i / FPS)
        vw.write(cv2.cvtColor(np.array(im), cv2.COLOR_RGB2BGR))
    vw.release()
    h.mux(raw, wav, os.path.join(out, f"声_{vid}_冒頭.mp4")); os.remove(raw); os.remove(wav)
    print("done", vid, [(round(x, 2), round(y, 2)) for x, y in sents])
shutil.rmtree(base)
