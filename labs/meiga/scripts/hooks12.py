"""冒頭20秒 第2版（2026-11-30 Ichiro の指摘を反映）
- フックから本編の声までの間を 0.75 秒のばす（フックの最後の絵を長く見せ、締めの余韻を聞かせる）。
- フック中の下の字幕はなし。フックの後の上段の固定テキストもなし（v3に焼き込まれた文字は消して使う）。
- BGMを少し下げる（約3dB）。
- 字幕を、声に合わせて言葉が色づく形（カラオケ字幕）に。2種類：karaoke（文を出して今の句を黄色）／pop（今の句だけ大きく）。
使い方: python3 -I scripts/hooks12.py <作業フォルダ>
"""
import os, sys, subprocess, shutil
sys.path.insert(0, os.path.dirname(__file__))
import numpy as np, cv2, pyopenjtalk
from PIL import Image
import bgm, karaoke as K, hooks5 as h
from yomi import to_tts

out = os.path.join(h.ROOT, "out", "hooks12"); os.makedirs(out, exist_ok=True)
W = h.WORK; SR = h.SR; FPS = h.FPS; T = 20.0
D = 0.75                      # のばす間
HOOK = 7 * h.B + D            # フックの最後の絵はここまで
OFF = 0.2 + D                 # v3の時刻 + OFF = 出力の時刻
FREEZE = 4.1                  # v3で部屋が見えきるところ（ここまでは止めた一コマ）
BGM_DOWN = 0.7
h.CUTS = h.CUTS[:-2] + [(h.HIT, HOOK, "mona2")]
h.SUB = []                    # フック中の下の字幕はなし

# ---- 本編の文と時刻（v3と同じ作り方で声を作り直し、時刻だけを使う） ----
SENT = [("世界一有名なこの絵を有名にしたのは泥棒です。", 0), ("1911年、パリ。", 0),
        ("あなたは今、休館日のルーヴル美術館にいます。", 0), ("誰もいない展示室は、しんと静まり返っています。", 1),
        ("そこへ、白い作業着の男が入ってきました。", 0), ("この美術館で働くガラス職人です。", 0),
        ("男は迷わず、一枚の絵の前へ向かいます。", 0), ("そう、あの絵です。", 0),
        ("壁から外して額を捨て、作業着の下に隠すと、何食わぬ顔で出ていきました。", 0)]
def v3_tts(text):
    x, sr = pyopenjtalk.tts(to_tts(text).replace("\n", ""), speed=1.2)
    x = x.astype(np.float32) / 32768
    x = np.interp(np.linspace(0, len(x), int(len(x) * SR / sr), endpoint=False), np.arange(len(x)), x)
    x = x / (np.abs(x).max() + 1e-6) * 0.8
    on = np.where(np.abs(x) > 0.02)[0]; pad = int(0.03 * SR)
    return x[max(0, on[0] - pad):on[-1] + pad]
sents, t = [], 0.1
for text, pause in SENT:
    v = v3_tts(text)
    if text != SENT[0][0]:
        sents.append([(s, a + OFF, b + OFF) for s, a, b in K.timed_phrases(text, v, SR, t)])
    t += len(v) / SR + 0.2 + (0.5 if pause else 0)
all_ph = [p for s in sents for p in s]

# ---- v3の焼き込み文字を消す ----
def clean(fr):
    Hh, Ww = fr.shape[:2]
    top = fr[:int(Hh * .16)].copy(); m = np.zeros(top.shape[:2], np.uint8)
    cv2.rectangle(m, (int(Ww * .12), int(Hh * .055)), (int(Ww * .90), int(Hh * .105)), 255, -1)   # 上段の固定テキスト
    cv2.rectangle(m, (0, int(Hh * .105)), (int(Ww * .40), int(Hh * .145)), 255, -1)               # 左上の時と場所
    fr[:int(Hh * .16)] = cv2.inpaint(top, m, 9, cv2.INPAINT_TELEA)
    y0, y1 = int(Hh * .70), int(Hh * .93); band = fr[y0:y1].copy()
    mm = ((band.min(axis=2) > 185).astype(np.uint8) * 255)
    mm = cv2.dilate(mm, np.ones((15, 15), np.uint8))
    fr[y0:y1] = cv2.inpaint(band, mm, 7, cv2.INPAINT_TELEA)
    return fr

# ---- 字幕なしの下地を一度だけ作る ----
base = os.path.join(W, "base"); shutil.rmtree(base, ignore_errors=True); os.makedirs(base)
cap = cv2.VideoCapture(h.V3); cap.set(cv2.CAP_PROP_POS_MSEC, FREEZE * 1000)
ok, f0 = cap.read(); frz = clean(f0.copy()); nxt = f0
N = int(T * FPS)
for i in range(N):
    t = i / FPS
    if t < HOOK:
        fr = cv2.cvtColor(np.array(h.frame(t, i)), cv2.COLOR_RGB2BGR)
    elif t - OFF < FREEZE:
        fr = frz
    else:
        fr = clean(nxt.copy()); ok, n2 = cap.read(); nxt = n2 if ok else nxt
    cv2.imwrite(os.path.join(base, f"{i:05d}.jpg"), fr, [cv2.IMWRITE_JPEG_QUALITY, 95])

# ---- 音 ----
pcm = subprocess.run(["ffmpeg", "-loglevel", "error", "-ss", "3.3", "-i", h.V3, "-f", "f32le", "-ac", "1", "-ar", str(SR), "-"],
                     capture_output=True).stdout
v3 = np.frombuffer(pcm, np.float32)
def norm(x, g): return x / (np.abs(x).max() + 1e-9) * g
n = int(T * SR); a = np.zeros(n, np.float32); voice = np.zeros(n, np.float32)
h.put(voice, h.tts(h.LINE), 0.05)
h.put(a, bgm.duck(norm(bgm.piano(h.HIT, 0, style="R2"), 0.32 * BGM_DOWN), voice[:int(h.HIT * SR)], 0.5), 0)
for s0, _, k in h.CUTS:
    if k in ("steal", "paper", "crowd", "trunk"): h.put(a, bgm.hit(0.7, 0.45), s0)
h.put(a, bgm.suckback(0.75), h.HIT - 0.75)
h.put(a, bgm.stinger2("F2"), h.HIT)
vt = np.zeros(n, np.float32); h.put(vt, v3, 3.3 + OFF)
after = HOOK - 0.3
m = norm(bgm.piano(T - after, 0, style="R1", bpm=80), 0.28 * BGM_DOWN)
m *= np.minimum(1, np.arange(len(m)) / (2.0 * SR))
h.put(a, bgm.duck(m, vt[int(after * SR):], 0.55), after)
a += voice + vt
a[-int(1.5 * SR):] *= np.linspace(1, 0, int(1.5 * SR))
wav = os.path.join(W, "a.wav"); h.write_wav(wav, a)

# ---- 字幕を重ねて書き出す ----
for style, name in [("karaoke", "冒頭20秒_v2_カラオケ字幕_文を出して今の句を黄色"), ("pop", "冒頭20秒_v2_カラオケ字幕_今の句だけ大きく")]:
    raw = os.path.join(W, "v.mp4")
    vw = cv2.VideoWriter(raw, cv2.VideoWriter_fourcc(*"mp4v"), FPS, (h.W, h.H))
    for i in range(N):
        t = i / FPS
        im = Image.open(os.path.join(base, f"{i:05d}.jpg")).convert("RGB")
        if t >= HOOK:
            if style == "karaoke":
                cur = next((s for s in sents if s[0][1] - 0.05 <= t < s[-1][2] + 0.35), None)
                im = K.draw_karaoke(im, cur, t)
            else:
                im = K.draw_pop(im, all_ph, t)
        vw.write(cv2.cvtColor(np.array(im), cv2.COLOR_RGB2BGR))
    vw.release()
    h.mux(raw, wav, os.path.join(out, name + ".mp4")); os.remove(raw); print("done", name)
shutil.rmtree(base); os.remove(wav)
