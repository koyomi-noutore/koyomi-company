"""全体版（フックC2＋静止画v3の本編）で、BGMをR1とR2で聞き比べる。締めはF2（長く伸ばす）。2026-11-30。
使い方: python3 -I scripts/hooks9.py <作業フォルダ>
"""
import os, sys, subprocess
sys.path.insert(0, os.path.dirname(__file__))
import numpy as np, bgm, hooks5 as h

out = os.path.join(h.ROOT, "out", "bgm_compare4"); os.makedirs(out, exist_ok=True)
W = h.WORK; HOOK = h.CUTS[-1][0]; SHIFT = HOOK - 3.3
dur = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", h.V3],
                           capture_output=True, text=True).stdout)
total = dur + SHIFT
enc = ["-c:v", "libx264", "-preset", "veryfast", "-crf", "18", "-pix_fmt", "yuv420p", "-r", str(h.FPS)]
hv = os.path.join(W, "hp.mp4"); h.render_video(hv, HOOK + 0.7)
hv2 = os.path.join(W, "hp2.mp4"); body = os.path.join(W, "body.mp4"); lst = os.path.join(W, "l.txt"); vid = os.path.join(W, "v.mp4")
subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", hv, *enc, hv2], check=True)
subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-ss", "4.0", "-i", h.V3, "-an", *enc, body], check=True)
open(lst, "w").write(f"file '{hv2}'\nfile '{body}'\n")
subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", lst, "-c", "copy", vid], check=True)
pcm = subprocess.run(["ffmpeg", "-loglevel", "error", "-ss", "3.3", "-i", h.V3, "-f", "f32le", "-ac", "1", "-ar", str(h.SR), "-"],
                     capture_output=True).stdout
v3 = np.frombuffer(pcm, np.float32)
h.bgm.braam = lambda sec=2.4, g=0.75: bgm.stinger2("F2")
wav = os.path.join(W, "a.wav")
for st, name in [("R1", "全体_R1_8分の連続_F2"), ("R2", "全体_R2_3拍子_F2")]:
    h.pno = lambda sec, start=0.0, st=st: (lambda x: x / (np.abs(x).max() + 1e-9) * 0.32)(bgm.piano(sec, start, style=st))
    a, _ = h.hook_audio(total + 0.5, True)
    vt = np.zeros_like(a); h.put(vt, v3, HOOK)
    after = int((h.HIT + 0.9) * h.SR)
    a[after:] = bgm.duck(a[after:], vt[after:], 0.6) * 0.75
    end = int(total * h.SR); fade = int(5 * h.SR)
    a[end - fade:end] *= np.linspace(1, 0.4, fade)
    h.write_wav(wav, (a + vt)[:end]); h.mux(vid, wav, os.path.join(out, name + ".mp4")); print("done", name)
for f in [hv, hv2, body, lst, vid, wav]: os.remove(f)
