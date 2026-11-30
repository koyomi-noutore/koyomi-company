"""モナ・リザ フル版（レビュー用・仮の声）。2026-12-01。
冒頭20秒 第4版の決まりを、最後まで当てはめる。
- フック：本物の絵 → 予告編カット（R2・打撃）→ 締めF2（控えめ）→ 間0.75秒 → 本編
- 本編の映像：静止画v3（焼き込み文字は、下は消し、上は拡大して画面の外へ。本番は制作側が文字なしで書き出す）
- 本編の声：承認済み台本v7の文で作り直す（v3の声は古い文。「その絵こそ、モナ・リザです」「しかし」「〜のです」に直す）。
  文の始まりはv3と同じ時刻に置き、前の文が長くなった分だけ後ろへずらす（映像とのずれは最大0.2秒程度）。
- BGM：本編はR1を80BPM。最後の5秒は少しずつ下げ、冒頭へのループにつなぐ。
- 字幕：B（白・強調は赤・大きさ統一）、区切りは案4。
声は仮（無料の声）。台本と映像のレビューが終わったら、最後に一度だけ本番の声に入れ替える。
使い方: python3 -I scripts/full_monalisa.py <作業フォルダ>
"""
import os, sys
sys.path.insert(0, os.path.dirname(__file__))
import numpy as np, cv2, pyopenjtalk
from PIL import Image
import bgm, karaoke as K, hooks5 as h
from yomi import to_tts

out = os.path.join(h.ROOT, "out", "full"); os.makedirs(out, exist_ok=True)
W = h.WORK; SR = h.SR; FPS = h.FPS
D = 0.75; HOOK = 7 * h.B + D; OFF = 0.2 + D; FREEZE = 4.3; BGM_DOWN = 0.7
h.CUTS = h.CUTS[:-2] + [(h.HIT, HOOK, "mona2")]
h.SUB = []

# (v3の文, 台本v7の文, 後ろに（間）)
SENT = [
    ("世界一有名なこの絵を有名にしたのは泥棒です。", None, 0),
    ("1911年、パリ。", "1911年、パリ。", 0),
    ("あなたは今、休館日のルーヴル美術館にいます。", "あなたは今、休館日のルーヴル美術館にいます。", 0),
    ("誰もいない展示室は、しんと静まり返っています。", "誰もいない展示室は、しんと静まり返っています。", 1),
    ("そこへ、白い作業着の男が入ってきました。", "そこへ、白い作業着の男が入ってきました。", 0),
    ("この美術館で働くガラス職人です。", "この美術館で働くガラス職人です。", 0),
    ("男は迷わず、一枚の絵の前へ向かいます。", "男は迷わず、一枚の絵の前へ向かいます。", 0),
    ("そう、あの絵です。", "その絵こそ、モナ・リザです。", 0),
    ("壁から外して額を捨て、作業着の下に隠すと、何食わぬ顔で出ていきました。", "壁から外して額を捨て、作業着の下に隠すと、何食わぬ顔で出ていきました。", 0),
    ("でも、本当の騒ぎはここからでした。", "しかし、本当の騒ぎはここからでした。", 0),
    ("新聞はこの事件で持ちきりになり、人々は美術館へ押し寄せます。", "新聞はこの事件で持ちきりになり、人々は美術館へ押し寄せます。", 0),
    ("お目当ては絵ではありません。", "お目当ては絵ではありません。", 1),
    ("絵が消えて、空っぽになった壁です。", "絵が消えて、空っぽになった壁です。", 0),
    ("絵が見つかったのは、それから2年後。", "絵が見つかったのは、それから2年後。", 0),
    ("男はイタリアでこの絵を売ろうとして、あっけなく捕まりました。", "男はイタリアでこの絵を売ろうとして、あっけなく捕まりました。", 0),
    ("信じられないかもしれませんが、盗まれる前のモナ・リザは、今ほど有名な絵ではなかったんです。",
     "信じられないかもしれませんが、盗まれる前のモナ・リザは、今ほど有名な絵ではなかったのです。", 0),
    ("世界中の人がこの顔を覚えたのは、事件のあとのことでした。", "世界中の人がこの顔を覚えたのは、事件のあとのことでした。", 0),
    ("つまり、この絵を世界一有名にしたのは、描いたダ・ヴィンチではなく、盗んだ男だったんです。",
     "つまり、この絵を世界一有名にしたのは、描いたダ・ヴィンチではなく、盗んだ男だったのです。", 0),
]
KEYS = ["休館日", "白い作業着の男", "ガラス職人", "モナ・リザです", "本当の騒ぎ", "空っぽになった壁", "2年後", "盗んだ男"]

def v3_tts(text):
    x, sr = pyopenjtalk.tts(to_tts(text).replace("\n", ""), speed=1.2)
    x = x.astype(np.float32) / 32768
    x = np.interp(np.linspace(0, len(x), int(len(x) * SR / sr), endpoint=False), np.arange(len(x)), x)
    x = x / (np.abs(x).max() + 1e-6) * 0.8
    on = np.where(np.abs(x) > 0.02)[0]; pad = int(0.03 * SR)
    return x[max(0, on[0] - pad):on[-1] + pad]

# ---- 本編の声と字幕の時刻 ----
t_old, prev_end, body = 0.1, 0.0, []
for old, new, pause in SENT:
    vo = v3_tts(old)
    if new:
        vn = v3_tts(new)
        st = max(t_old + OFF, prev_end + 0.2)
        body.append((new, vn, st)); prev_end = st + len(vn) / SR
    t_old += len(vo) / SR + 0.2 + (0.5 if pause else 0)
V3_END = t_old + 0.9
DRIFT = max(0.0, prev_end - (t_old - 0.2 + OFF))
T = V3_END + OFF + DRIFT
print(f"全体 {T:.1f}秒（本編の後ろずれ {DRIFT:.2f}秒）")
sents = [[(s, a, b) for s, a, b in K.timed_phrases(text, v, SR, st)] for text, v, st in body]
units = K.unit_list(sents, KEYS)

def clean(fr):
    Hh, Ww = fr.shape[:2]
    y0, y1 = int(Hh * .70), int(Hh * .93); band = fr[y0:y1].copy()
    # 焼き込み字幕＝「白い文字」＋「黒い縁」。白い所だけで探すと、白く飛ぶ切り替えの場面で広い範囲を消してしまう（2026-12-01 修正）
    white = band.min(axis=2) > 200
    dark = cv2.dilate((band.max(axis=2) < 70).astype(np.uint8), np.ones((9, 9), np.uint8)) > 0
    mm = cv2.dilate(((white & dark) * 255).astype(np.uint8), np.ones((17, 17), np.uint8))
    fr[y0:y1] = cv2.inpaint(band, mm, 7, cv2.INPAINT_TELEA)
    cut = int(Hh * .155); nw = int(Ww * Hh / (Hh - cut))
    big = cv2.resize(fr[cut:], (nw, Hh), interpolation=cv2.INTER_CUBIC); x0 = (nw - Ww) // 2
    return np.ascontiguousarray(big[:, x0:x0 + Ww])

# ---- 映像 ----
raw = os.path.join(W, "full.mp4")
vw = cv2.VideoWriter(raw, cv2.VideoWriter_fourcc(*"mp4v"), FPS, (h.W, h.H))
# v3は24fps。出力（30fps）の各コマに、時刻で対応するv3のコマを使う（2026-12-01：1コマずつ読むと1.25倍速になっていた）
cap = cv2.VideoCapture(h.V3); VFPS = cap.get(cv2.CAP_PROP_FPS)
idx, cur, cache = -1, None, {}
def v3_frame(tv):
    global idx, cur
    want = int(tv * VFPS)
    while idx < want:
        ok, f = cap.read()
        if not ok: break
        idx += 1; cur = f
    if idx not in cache: cache.clear(); cache[idx] = clean(cur.copy())
    return cache[idx]
for i in range(int(T * FPS)):
    t = i / FPS
    if t < HOOK:
        vw.write(cv2.cvtColor(np.array(h.frame(t, i)), cv2.COLOR_RGB2BGR)); continue
    fr = v3_frame(max(t - OFF, FREEZE))
    im = K.draw_unit(Image.fromarray(cv2.cvtColor(fr, cv2.COLOR_BGR2RGB)), units, t)
    vw.write(cv2.cvtColor(np.array(im), cv2.COLOR_RGB2BGR))
vw.release()

# ---- 音 ----
def norm(x, g): return x / (np.abs(x).max() + 1e-9) * g
n = int(T * SR); a = np.zeros(n, np.float32); voice = np.zeros(n, np.float32)
h.put(voice, h.tts(h.LINE), 0.05)
h.put(a, bgm.duck(norm(bgm.piano(h.HIT, 0, style="R2"), 0.32 * BGM_DOWN), voice[:int(h.HIT * SR)], 0.5), 0)
for s0, _, k in h.CUTS:
    if k in ("steal", "paper", "crowd", "trunk"): h.put(a, bgm.hit(0.7, 0.45), s0)
h.put(a, bgm.suckback(0.75), h.HIT - 0.75)
h.put(a, bgm.stinger2("F2") * 0.6, h.HIT)
vt = np.zeros(n, np.float32)
for _, v, st in body: h.put(vt, v, st)
after = HOOK - 0.3
m = norm(bgm.piano(T - after, 0, style="R1", bpm=80), 0.28 * BGM_DOWN)
m *= np.minimum(1, np.arange(len(m)) / (2.0 * SR))
h.put(a, bgm.duck(m, vt[int(after * SR):], 0.55), after)
fade = int(5 * SR); a[n - fade:] *= np.linspace(1, 0.4, fade)   # ループへ：少しずつ下げる
a += voice + vt
wav = os.path.join(W, "full.wav"); h.write_wav(wav, a)
h.mux(raw, wav, os.path.join(out, "M1_モナ・リザ_フル版_レビュー用_仮の声.mp4"))
os.remove(raw); os.remove(wav); print("done")
