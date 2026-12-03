"""フックの音だけを5通りに変えて比べる（モナ・リザ、2026-12-03）。映像・打撃音・吸い込み音・締めF2・声は共通。
カットを1枚足した：絵 → 男が入る → 盗む → 新聞 → 群衆 → トランク → 黒 → 締め（3.25秒）。
カットの切り替わりは0.25秒の目盛りの上（120BPMの拍と8分）に置き、曲の音の頭もそこにそろえる。
使い方: python3 -I scripts/hook_compare.py <作業フォルダ> <声.mp3>
"""
import os, sys
sys.path.insert(0, os.path.dirname(__file__))
import numpy as np, cv2
import bgm, fishvoice as F, hooks5 as h

out = os.path.join(h.ROOT, "out", "hook_compare"); os.makedirs(out, exist_ok=True)
W = h.WORK; SR = h.SR; FPS = h.FPS; B = h.B
h.S["enter"] = h.load("cl_14.5.png")
h.HIT = 6.5 * B; HOOK = h.HIT + 1.5
h.CUTS = [(0, 2 * B, "mona"), (2 * B, 3 * B, "enter"), (3 * B, 4 * B, "steal"), (4 * B, 5 * B, "paper"),
          (5 * B, 5.5 * B, "crowd"), (5.5 * B, 6 * B, "trunk"), (6 * B, h.HIT, "black"), (h.HIT, HOOK, "mona2")]
h.SUB = []; T = HOOK
v = F.load(sys.argv[2], SR)
import re
src = open(os.path.join(os.path.dirname(__file__), "final_monalisa.py"), encoding="utf-8").read()
ALL = [m[1] for m in re.findall(r'\("([^"]+)",\s*"([^"]+)",\s*[01]\)', src)]   # 声の原稿と同じ区切りの文（final_monalisa.py の SENT）
res, sents = F.align(v, SR, ALL)
sp = v[int(sents[0][0] * SR):int(sents[0][1] * SR)]
v = v * (0.11 / (np.sqrt((sp ** 2).mean()) + 1e-9))
n = int(T * SR); voice = np.zeros(n, np.float32)
h.put(voice, v[int(max(0, sents[0][0] - 0.04) * SR):int((sents[0][1] + 0.12) * SR)], 0.01)
raw = os.path.join(W, "hc.mp4"); h.render_video(raw, T)
cut_beats = [s0 / B for s0, _, k in h.CUTS if k not in ("mona", "mona2")]
NAMES = {"S1y2": "S1y2_6回目に高いファを重ねる", "S1y3": "S1y3_6回目に低いレを重ねる", "S1x": "S1x_5回目以降_始まりの和音を2回", "S1y": "S1y_5回目以降_始まりの和音を長く伸ばす", "S1z": "S1z_5回目以降_シ♭から低いレへ", "S1b": "S1b_和音を変えず上の音だけ半音ずつ上がる", "S1c": "S1c_同じ和音のまま強さだけ変える", "S1": "S1_ピアノ高音_今の形", "S2": "S2_ピアノの刻み_だんだん細かく", "S3": "S3_弦のピチカートとピアノ_クラシック風",
         "S4": "S4_ピアノ単音が半音ずつ上がる_不穏", "S5": "S5_チェンバロ_古風"}
wav = os.path.join(W, "hc.wav")
ONLY = sys.argv[3:]   # 例：S1 だけ作る
for st, name in NAMES.items():
    if ONLY and st not in ONLY: continue
    a = np.zeros(n, np.float32)
    m = bgm.hook_music(st, cut_beats, h.HIT / B, h.HIT)
    h.put(a, bgm.duck(m / (np.abs(m).max() + 1e-9) * 0.30, voice[:int(h.HIT * SR)], 0.3), 0)   # 声の下げ幅を小さく（出だしの音が消えないように）
    for s0, _, k in h.CUTS:
        if k in ("enter", "steal", "paper", "crowd", "trunk"): h.put(a, bgm.hit(0.7, 0.45), s0)
    h.put(a, bgm.suckback(0.75), h.HIT - 0.75)
    h.put(a, bgm.stinger2("F2") * 0.6, h.HIT)
    a += voice
    h.write_wav(wav, a); h.mux(raw, wav, os.path.join(out, name + ("_出だし直し" if ONLY else "") + ".mp4")); print("done", name)
os.remove(raw); os.remove(wav)
