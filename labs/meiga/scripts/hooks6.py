"""フックC2の映像のまま、BGMだけを5種類に変えて比べる（2026-11-30）。
P1 現行（いちばん低い） / P2 中音域 / P3 高音域・オルゴール風 / P4 速い16分の刻み / P5 ゆったり3拍子・物憂げ
使い方: python3 -I scripts/hooks6.py <作業フォルダ>
"""
import os, sys
sys.path.insert(0, os.path.dirname(__file__))
import numpy as np, bgm, hooks5 as h

NAMES = {"P1": "P1_現行_低い", "P2": "P2_中音域", "P3": "P3_高音域_オルゴール風", "P4": "P4_速い刻み", "P5": "P5_ゆったり_物憂げ"}
out = os.path.join(h.ROOT, "out", "bgm_compare"); os.makedirs(out, exist_ok=True)
raw = os.path.join(h.WORK, "C.mp4"); h.render_video(raw, h.END)
wav = os.path.join(h.WORK, "C.wav")
for st, name in NAMES.items():
    def pno(sec, start=0.0, st=st):
        x = bgm.piano(sec, start, style=st); return x / (np.abs(x).max() + 1e-9) * 0.32
    h.pno = pno
    a, _ = h.hook_audio(h.END + 0.5, True)
    h.put(a, h.tts("1911年、パリ。"), h.CUTS[-1][0] + 0.3)
    h.write_wav(wav, a); h.mux(raw, wav, os.path.join(out, name + ".mp4")); print("done", name)
os.remove(raw); os.remove(wav)
