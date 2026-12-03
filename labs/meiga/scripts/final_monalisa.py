"""モナ・リザ 本番の声版（Fish Audio 7e33）。2026-12-01。
- 声：Ichiroが作った1本の音声を、文・句に切り分けて置く（scripts/fishvoice.py）。
- 映像の切り替えを本番の声に合わせる：文の始まりごとに「v3の時刻」と「本番の時刻」を対応づけ、その間を直線で伸び縮みさせる。
- フック：本番の声は一言が約2.7秒あるので、締めは3.25秒（voice_compare と同じ組み方）。
- （間）：原稿の空き行の所は、声のすき間に0.5秒足す（Fishは空き行で長く休まなかったため）。
使い方: python3 -I scripts/final_monalisa.py <作業フォルダ> <声.mp3>
"""
import os, sys
sys.path.insert(0, os.path.dirname(__file__))
import numpy as np, cv2, pyopenjtalk
from PIL import Image
import bgm, karaoke as K, fishvoice as F, hooks5 as h
from yomi import to_tts

out = os.path.join(h.ROOT, "out", "final"); os.makedirs(out, exist_ok=True)
W = h.WORK; SR = h.SR; FPS = h.FPS; B = h.B
VOICE = sys.argv[2]
# 文と文のつなぎ方（2026-12-02 Ichiro：ショートは間を詰める／一瞬重ねる手法がある、の検証）
#   base    … 声のすき間のまま（約0.55秒）＋（間）の所に0.5秒
#   tight   … 文と文の間を0.12秒に詰める。（間）の所だけ0.35秒残す
#   overlap … 次の文を、前の文の終わりに0.08秒重ねて始める。（間）の所だけ0.3秒残す
MODE = sys.argv[3] if len(sys.argv) > 3 else "base"
def gap_of(fish_gap, pause, prev_len=9.9):
    if MODE == "tight": return 0.35 if pause else 0.12
    if MODE == "overlap": return 0.3 if pause else (0.15 if prev_len < 2.0 else -0.08)   # 短い文（「1911年、パリ。」など）のあとは重ねない
    return fish_gap + (0.5 if pause else 0)
# フックは決めた形のまま（2026-12-03 Ichiroの決まり：フックは変えない・間も詰めない。12/03朝の作り替えは取り消し）
# 2026-12-04 決定：カットを1枚足した7カット（絵→男が入る→盗む→新聞→群衆→トランク→黒）、曲はS1y3
h.S["enter"] = h.load("cl_14.5.png")
h.HIT = 6.5 * B; D = 0.75; HOOK = h.HIT + 0.75 + D
h.CUTS = [(0, 2 * B, "mona"), (2 * B, 3 * B, "enter"), (3 * B, 4 * B, "steal"), (4 * B, 5 * B, "paper"),
          (5 * B, 5.5 * B, "crowd"), (5.5 * B, 6 * B, "trunk"), (6 * B, h.HIT, "black"), (h.HIT, HOOK, "mona2")]
h.SUB = []; FREEZE = 4.3; BGM_DOWN = 0.7

# (v3の文, 字幕の文＝声の原稿と同じ区切り, 後ろに（間）)
SENT = [
    ("世界一有名なこの絵を有名にしたのは泥棒です。", "モナ・リザを有名にしたのは、泥棒です。", 0),
    ("1911年、パリ。", "1911年、パリ。", 0),
    ("あなたは今、休館日のルーヴル美術館にいます。", "あなたは今、休館日のルーヴル美術館にいます。", 0),
    ("誰もいない展示室は、しんと静まり返っています。", "誰もいない展示室は、しんと静まり返っています。", 1),
    ("そこへ、白い作業着の男が入ってきました。", "そこへ、白い作業着の男が入ってきました。", 0),
    ("この美術館で働くガラス職人です。", "この美術館で働く、ガラス職人です。", 0),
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

# ---- v3の時刻（元の静止画版の声の並び） ----
def v3_len(text):
    x, sr = pyopenjtalk.tts(to_tts(text).replace("\n", ""), speed=1.2)
    x = np.abs(x.astype(np.float32)); x = x / (x.max() + 1e-6)
    on = np.where(x > 0.02)[0]
    return (on[-1] - on[0]) / sr + 0.06
old_start, t = [], 0.1
for old, _, pause in SENT:
    old_start.append(t); t += v3_len(old) + 0.2 + (0.5 if pause else 0)
cap = cv2.VideoCapture(h.V3); VFPS = cap.get(cv2.CAP_PROP_FPS); V3_DUR = cap.get(cv2.CAP_PROP_FRAME_COUNT) / VFPS

# ---- 本番の声を切り分けて置く ----
v = F.load(VOICE, SR)
res, sents = F.align(v, SR, [s[1] for s in SENT])
sp = np.concatenate([v[int(a * SR):int(b * SR)] for a, b in sents])
v = v * (0.11 / (np.sqrt((sp ** 2).mean()) + 1e-9))
place = [0.05 - sents[0][0]]; new_start = [0.05]; t = HOOK + 0.05
for k in range(1, len(SENT)):
    if k > 1:
        gap = gap_of(sents[k][0] - sents[k - 1][1], SENT[k - 1][2], sents[k - 1][1] - sents[k - 1][0])
        t = new_start[k - 1] + (sents[k - 1][1] - sents[k - 1][0]) + gap
    place.append(t - sents[k][0]); new_start.append(t)
END_VOICE = new_start[-1] + (sents[-1][1] - sents[-1][0])
T = END_VOICE + 1.4
if len(sys.argv) > 4 and sys.argv[4] == "hookonly": T = HOOK + 2.5   # フックだけの確認用
print(f"全体 {T:.1f}秒")

# 映像の時刻の対応（本番の時刻 → v3の時刻）
anc_new = [HOOK] + new_start[1:] + [T]
anc_old = [3.3] + old_start[1:] + [V3_DUR - 0.05]
def to_v3(tt): return max(FREEZE, float(np.interp(tt, anc_new, anc_old)))

# 字幕
sp_list = {}
for si, ph in res:
    if si == 0: continue
    sp_list.setdefault(si, []).extend((p, a + place[si], b + place[si]) for p, a, b in ph)
units = K.unit_list([sp_list[k] for k in sorted(sp_list)], KEYS)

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

# ---- 映像 ----
raw = os.path.join(W, f"final_{MODE}.mp4")
vw = cv2.VideoWriter(raw, cv2.VideoWriter_fourcc(*"mp4v"), FPS, (h.W, h.H))
idx, cur, cache_i, cache_f = -1, None, -2, None
for i in range(int(T * FPS)):
    tt = i / FPS
    if tt < HOOK:
        vw.write(cv2.cvtColor(np.array(h.frame(tt, i)), cv2.COLOR_RGB2BGR)); continue
    want = min(int(to_v3(tt) * VFPS), int(V3_DUR * VFPS) - 1)
    while idx < want:
        ok, f = cap.read()
        if not ok: break
        idx += 1; cur = f
    if cache_i != idx: cache_i, cache_f = idx, clean(cur.copy())
    im = K.draw_unit(Image.fromarray(cv2.cvtColor(cache_f, cv2.COLOR_BGR2RGB)), units, tt)
    vw.write(cv2.cvtColor(np.array(im), cv2.COLOR_RGB2BGR))
vw.release()

# ---- 音 ----
def norm(x, g): return x / (np.abs(x).max() + 1e-9) * g
n = int(T * SR); a = np.zeros(n, np.float32); hookv = np.zeros(n, np.float32); body = np.zeros(n, np.float32)
for k, (s0, s1) in enumerate(sents):
    seg = v[int(max(0, s0 - 0.04) * SR):int((s1 + 0.12) * SR)]
    h.put(hookv if k == 0 else body, seg, s0 - 0.04 + place[k])
# フックのピアノ（2026-12-03 直し）：R2の3拍子だとカット（0.5秒ごと）と強拍がずれる。音の頭をカットの切り替わりにそろえた専用の短い曲にする
cut_beats = [s0 / B for s0, _, kk in h.CUTS if kk not in ("mona", "mona2")]
hp = bgm.hook_music("S1y3", cut_beats, h.HIT / B, h.HIT)
h.put(a, bgm.duck(norm(hp, 0.30), hookv[:int(h.HIT * SR)], 0.3), 0)
for s0, _, kk in h.CUTS:
    if kk in ("enter", "steal", "paper", "crowd", "trunk"): h.put(a, bgm.hit(0.7, 0.45), s0)
h.put(a, bgm.suckback(0.75), h.HIT - 0.75)
h.put(a, bgm.stinger2("F2") * 0.6, h.HIT)
# 本編の曲：文の始まりに拍が来るように、文と文のあいだで拍の長さを少しずつ伸び縮みさせる（基本は80BPM＝0.75秒）
BEAT = 0.75
anchors = new_start[1:]
after = anchors[0] - 2 * BEAT
grid = [after]
for a0, a1 in zip([after] + anchors[:-1], anchors):
    nb = max(1, round((a1 - a0) / BEAT))
    grid += list(np.linspace(a0, a1, nb + 1)[1:])
while grid[-1] < T + BEAT: grid.append(grid[-1] + BEAT)
m = norm(bgm.piano(T - after, 0, style="R1", grid=[g - after for g in grid]), 0.28 * BGM_DOWN)
m *= np.minimum(1, np.arange(len(m)) / (2.0 * SR))
h.put(a, bgm.duck(m, body[int(after * SR):], 0.55), after)
if T >= 10:
    fade = int(5 * SR); a[n - fade:] *= np.linspace(1, 0.4, fade)
a += hookv + body
wav = os.path.join(W, f"final_{MODE}.wav"); h.write_wav(wav, a)
NAME0 = {"base": "M1_モナ・リザ_本番の声", "tight": "M1_モナ・リザ_本番の声_間を詰める", "overlap": "M1_モナ・リザ_本番の声_一瞬重ねる"}[MODE]
NAME = NAME0 + ("_フックだけ" if T < 10 else "")
h.mux(raw, wav, os.path.join(out, NAME + ".mp4"))
os.remove(raw); os.remove(wav); print("done")
