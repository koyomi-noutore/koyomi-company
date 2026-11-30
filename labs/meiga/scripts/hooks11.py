"""冒頭20秒：フック（R2・締めF2）→ 本編（曲B1＝R1を80BPM）。2026-11-30。
Ichiro：間合いは前の全体版と同じ（尺も同じ）。白から目を開く切り替えの演出だけをなくす。
→ フックの最後の絵は3.5秒まで。3.5秒から部屋の絵（v3の4.1秒の一コマ）を、v3の本編が動き出すまで止めて見せる。
  声とv3の映像は、前の全体版と同じく0.2秒ずらしてそろえる（v3の3.3秒＝3.5秒）。
使い方: python3 -I scripts/hooks11.py <作業フォルダ>
"""
import os, sys, subprocess
sys.path.insert(0, os.path.dirname(__file__))
import numpy as np, bgm, hooks5 as h

out = os.path.join(h.ROOT, "out", "hooks11"); os.makedirs(out, exist_ok=True)
W = h.WORK; B = h.B; SR = h.SR; T = 20.0
HOOK = 7 * B                  # 3.5秒：前と同じ
SHIFT = HOOK - 3.3            # v3の時刻＋0.2秒＝出力の時刻
FREEZE = 4.1                  # v3で部屋が見えきるところ
h.CUTS = h.CUTS[:-1]          # 最後の「部屋」カットは使わない
enc = ["-c:v", "libx264", "-preset", "veryfast", "-crf", "18", "-pix_fmt", "yuv420p", "-r", str(h.FPS)]
hv = os.path.join(W, "hp.mp4"); h.render_video(hv, HOOK)
p = lambda n: os.path.join(W, n)
subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", hv, *enc, p("a1.mp4")], check=True)
subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-ss", str(FREEZE), "-i", h.V3, "-frames:v", "1", p("f.png")], check=True)
subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-loop", "1", "-t", f"{FREEZE + SHIFT - HOOK:.3f}", "-i", p("f.png"), *enc, p("a2.mp4")], check=True)
subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-ss", str(FREEZE), "-t", f"{T - FREEZE - SHIFT:.3f}", "-i", h.V3, "-an", *enc, p("a3.mp4")], check=True)
open(p("l.txt"), "w").write("".join(f"file '{p(x)}'\n" for x in ["a1.mp4", "a2.mp4", "a3.mp4"]))
subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", p("l.txt"), "-c", "copy", p("v.mp4")], check=True)
pcm = subprocess.run(["ffmpeg", "-loglevel", "error", "-ss", "3.3", "-i", h.V3, "-f", "f32le", "-ac", "1", "-ar", str(SR), "-"],
                     capture_output=True).stdout
v3 = np.frombuffer(pcm, np.float32)
def norm(x, g=0.32): return x / (np.abs(x).max() + 1e-9) * g
n = int(T * SR); a = np.zeros(n, np.float32); voice = np.zeros(n, np.float32)
h.put(voice, h.tts(h.LINE), 0.05)
h.put(a, bgm.duck(norm(bgm.piano(h.HIT, 0, style="R2")), voice[:int(h.HIT * SR)], 0.5), 0)
for s0, _, k in h.CUTS:
    if k in ("steal", "paper", "crowd", "trunk"): h.put(a, bgm.hit(0.7, 0.45), s0)
h.put(a, bgm.suckback(0.75), h.HIT - 0.75)
h.put(a, bgm.stinger2("F2"), h.HIT)
vt = np.zeros(n, np.float32); h.put(vt, v3, HOOK)
after = h.HIT + 1.2
m = norm(bgm.piano(T - after, 0, style="R1", bpm=80), 0.28)
m *= np.minimum(1, np.arange(len(m)) / (2.0 * SR))
h.put(a, bgm.duck(m, vt[int(after * SR):], 0.55), after)
a += voice + vt
a[-int(1.5 * SR):] *= np.linspace(1, 0, int(1.5 * SR))
h.write_wav(p("a.wav"), a)
h.mux(p("v.mp4"), p("a.wav"), os.path.join(out, "冒頭20秒_フックR2_F2_本編B1.mp4"))
for x in ["hp.mp4", "a1.mp4", "a2.mp4", "a3.mp4", "f.png", "l.txt", "v.mp4", "a.wav"]: os.remove(p(x))
print("done")
