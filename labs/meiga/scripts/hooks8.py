"""フックC2の映像・R1（8分の連続）の曲のまま、締めの「ジャン」だけを5種類に変えて比べる（2026-11-30）。
和音はE1より少し低く（D3〜D5）。F1 短く切る / F2 長く伸ばす / F3 下から転がす / F4 大きな残響 / F5 2回叩く
使い方: python3 -I scripts/hooks8.py <作業フォルダ>
"""
import os, sys
sys.path.insert(0, os.path.dirname(__file__))
import numpy as np, bgm, hooks5 as h

out = os.path.join(h.ROOT, "out", "bgm_compare3"); os.makedirs(out, exist_ok=True)
raw = os.path.join(h.WORK, "C.mp4"); h.render_video(raw, h.END)
wav = os.path.join(h.WORK, "C.wav")
h.pno = lambda sec, start=0.0: (lambda x: x / (np.abs(x).max() + 1e-9) * 0.32)(bgm.piano(sec, start, style="R1"))
for en, name in [("F1", "F1_短く切る"), ("F2", "F2_長く伸ばす"), ("F3", "F3_下から転がす"),
                 ("F4", "F4_大きな残響"), ("F5", "F5_2回叩く")]:
    h.bgm.braam = lambda sec=2.4, g=0.75, en=en: bgm.stinger2(en)
    a, _ = h.hook_audio(h.END + 1.5, True)
    h.put(a, h.tts("1911年、パリ。"), h.CUTS[-1][0] + 0.3)
    h.write_wav(wav, a); h.mux(raw, wav, os.path.join(out, name + ".mp4")); print("done", name)
os.remove(raw); os.remove(wav)
