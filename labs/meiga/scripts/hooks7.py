"""フックC2の映像のまま、P3（高音域・オルゴール風）のリズム違い5種と、締めの一撃4種を比べる（2026-11-30）。
リズム：R1 8分の連続 / R2 3拍子 / R3 付点 / R4 ゆっくり・間 / R5 だんだん速く（締めはE1で統一）
締め：E1 ピアノの和音の強打 / E2 不協和な強打 / E3 鐘＋ピアノ / E4 弦の一撃＋ピアノ（曲はP3で統一）
使い方: python3 -I scripts/hooks7.py <作業フォルダ>
"""
import os, sys
sys.path.insert(0, os.path.dirname(__file__))
import numpy as np, bgm, hooks5 as h

out = os.path.join(h.ROOT, "out", "bgm_compare2"); os.makedirs(out, exist_ok=True)
raw = os.path.join(h.WORK, "C.mp4"); h.render_video(raw, h.END)
wav = os.path.join(h.WORK, "C.wav")
JOBS = [("R1", "E1", "R1_8分の連続"), ("R2", "E1", "R2_3拍子"), ("R3", "E1", "R3_付点"),
        ("R4", "E1", "R4_ゆっくり_間"), ("R5", "E1", "R5_だんだん速く"),
        ("P3", "E1", "E1_ピアノ和音の強打"), ("P3", "E2", "E2_不協和な強打"),
        ("P3", "E3", "E3_鐘とピアノ"), ("P3", "E4", "E4_弦の一撃とピアノ")]
for st, en, name in JOBS:
    h.pno = lambda sec, start=0.0, st=st: (lambda x: x / (np.abs(x).max() + 1e-9) * 0.32)(bgm.piano(sec, start, style=st))
    h.bgm.braam = lambda sec=2.4, g=0.75, en=en: bgm.stinger(en, 0.7)
    a, _ = h.hook_audio(h.END + 0.5, True)
    h.put(a, h.tts("1911年、パリ。"), h.CUTS[-1][0] + 0.3)
    h.write_wav(wav, a); h.mux(raw, wav, os.path.join(out, name + ".mp4")); print("done", name)
os.remove(raw); os.remove(wav)
