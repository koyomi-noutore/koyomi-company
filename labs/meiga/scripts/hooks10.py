"""（hooks11の元）全体の冒頭30秒：フック（曲R2）→ 白から目を開く演出をやめ、すぐ本編（v3）へ → 本編の曲はR1系をナレーションに合わせて遅く。
2026-11-30 Ichiro：R2で決定。0:03〜0:04の切り替えは設計からなくす。本編の曲はR1の音色、ナレーションのテンポに合わせる、不気味さを少し。
本編の曲3案：B1 R1を80BPMに / B2 R1＋低い持続音・半音のずれ（72BPM） / B3 R1＋間・下がる内声（80BPM）
テンポの根拠：試作の声は1秒に約7〜8音（モーラ）。80BPMの8分音符は1秒に約2.7音で、文節（約3モーラ）に1音が当たる。
使い方: python3 -I scripts/hooks10.py <作業フォルダ>
"""
import os, sys, subprocess
sys.path.insert(0, os.path.dirname(__file__))
import numpy as np, bgm, hooks5 as h

out = os.path.join(h.ROOT, "out", "bgm_compare5"); os.makedirs(out, exist_ok=True)
W = h.WORK; B = h.B; SR = h.SR; T = 30.0
CUT = 8 * B          # フックの最後の絵を4.0秒まで見せ、ここで本編へ
V3_IN = 4.1          # v3の映像は、部屋が見えきった所から
V3_AUD = 3.3         # v3の声（「1911年、パリ。」）は3.3秒から
h.CUTS = h.CUTS[:-2] + [(h.HIT, CUT, "mona2")]
_SUB = list(h.SUB); _frame = h.frame
def frame(t, i):
    h.SUB = ["1911年、パリ。"] if t >= CUT - (V3_IN - V3_AUD) + 0.05 else _SUB
    return _frame(t, i)
h.frame = frame

enc = ["-c:v", "libx264", "-preset", "veryfast", "-crf", "18", "-pix_fmt", "yuv420p", "-r", str(h.FPS)]
hv = os.path.join(W, "hp.mp4"); h.render_video(hv, CUT)
hv2 = os.path.join(W, "hp2.mp4"); body = os.path.join(W, "body.mp4"); lst = os.path.join(W, "l.txt"); vid = os.path.join(W, "v.mp4")
subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", hv, *enc, hv2], check=True)
subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-ss", str(V3_IN), "-t", str(T - CUT), "-i", h.V3, "-an", *enc, body], check=True)
open(lst, "w").write(f"file '{hv2}'\nfile '{body}'\n")
subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", lst, "-c", "copy", vid], check=True)
pcm = subprocess.run(["ffmpeg", "-loglevel", "error", "-ss", str(V3_AUD), "-i", h.V3, "-f", "f32le", "-ac", "1", "-ar", str(SR), "-"],
                     capture_output=True).stdout
v3 = np.frombuffer(pcm, np.float32)

def norm(x, g=0.32): return x / (np.abs(x).max() + 1e-9) * g
n = int(T * SR); wav = os.path.join(W, "a.wav")
for style, bpm, name in [("R1", 80, "B1_R1を80BPMに"), ("R1E1", 72, "B2_R1_低い持続音と半音のずれ_72BPM"),
                         ("R1E2", 80, "B3_R1_間と下がる内声_80BPM")]:
    a = np.zeros(n, np.float32); voice = np.zeros(n, np.float32)
    h.put(voice, h.tts(h.LINE), 0.05)
    h.put(a, bgm.duck(norm(bgm.piano(h.HIT, 0, style="R2")), voice[:int(h.HIT * SR)], 0.5), 0)  # フック：R2
    for s0, _, k in h.CUTS:
        if k in ("steal", "paper", "crowd", "trunk"): h.put(a, bgm.hit(0.7, 0.45), s0)
    h.put(a, bgm.suckback(0.75), h.HIT - 0.75)
    h.put(a, bgm.stinger2("F2"), h.HIT)                                                       # 締め：F2
    vt = np.zeros(n, np.float32); h.put(vt, v3, CUT - (V3_IN - V3_AUD))
    after = h.HIT + 1.2
    m = norm(bgm.piano(T - after, 0, style=style, bpm=bpm), 0.28)                             # 本編：R1系
    m *= np.minimum(1, np.arange(len(m)) / (2.0 * SR))
    m = bgm.duck(m, vt[int(after * SR):], 0.55)
    h.put(a, m, after)
    a += voice + vt
    a[-int(1.5 * SR):] *= np.linspace(1, 0, int(1.5 * SR))
    h.write_wav(wav, a); h.mux(vid, wav, os.path.join(out, name + ".mp4")); print("done", name)
for f in [hv, hv2, body, lst, vid, wav]: os.remove(f)
