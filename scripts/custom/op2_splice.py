"""声の作業ファイルが残っていない超長尺の、オープニングの2行目（op2）と題の下の文だけを差し替える（2026-12-22 CEO指摘）。
全部の声を作り直さずに、完成した video.mp4 の頭（最初のキーフレームで区切れる所まで）の絵と、op2 の区間の音だけを作り直す。
  python3 scripts/custom/op2_splice.py <回> <新しい op2 の wav>
結果は <作業>/<回>_splice/video.mp4（元の video.mp4 は書き換えない）。
"""
import json, os, subprocess, sys, wave
from pathlib import Path
import numpy as np

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE))
ep = Path(sys.argv[1]).resolve()
NEW = Path(sys.argv[2]).resolve()
os.environ["KOYOMI_EPISODE_DIR"] = str(ep)
from koyomi_paths import WORK_ROOT
import make_episode as M
import ep_timeline as T
import ep_video as V
import ep_audio as A

SR = 48000
W = WORK_ROOT / f"{ep.name}_splice"
(W / "voice").mkdir(parents=True, exist_ok=True)
SRC = ep / "video.mp4"


def run(*a):
    subprocess.run(["ffmpeg", "-nostdin", "-y", "-loglevel", "error", *map(str, a)], check=True)


font = M.setup(W)
# ---- 元の音 ----
run("-i", SRC, "-vn", "-ac", "2", "-ar", SR, "-c:a", "pcm_s16le", W / "orig.wav")
with wave.open(str(W / "orig.wav")) as w:
    st = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16).reshape(-1, 2).copy()
orig = st[:, 0].astype(np.float64) / 32767
head = 12 * SR
music = A.bgm()[:head].astype(np.float64)
fade = np.clip(np.arange(head) / SR / 1.5, 0, 1)
bed = music * fade
# 混ぜる前の全体の倍率 k：声も効果音もない区間で合わせる
s0, s1 = int(8.6 * SR), int(9.8 * SR)
k = float(np.dot(orig[s0:s1], bed[s0:s1]) / np.dot(bed[s0:s1], bed[s0:s1]))
res_db = 20 * np.log10(np.std(orig[s0:s1] - k * bed[s0:s1]) / np.std(orig[s0:s1]))
# op の声の終わり（声の間は BGM が 0.45 倍）
hop = SR // 100
e = np.array([np.std(orig[i:i + hop] - 0.45 * k * bed[i:i + hop]) for i in range(0, int(3.9 * SR), hop)])
voiced = np.where(e > 0.03)[0]
op_end = (voiced[voiced > 100].max() + 1) * hop / SR
speech = np.concatenate([orig[i * hop:(i + 1) * hop] - 0.45 * k * bed[i * hop:(i + 1) * hop] for i in voiced if i > 100])
with wave.open(str(NEW)) as w:
    nv = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16).astype(np.float64) / 32768
new_dur = len(nv) / SR
nb = np.concatenate([nv[i:i + hop] for i in range(0, len(nv) - hop, hop) if np.std(nv[i:i + hop]) > 0.05])
scale = float(np.std(speech) / np.std(nb))
line = next(x for x in T.lines() if x[0] == "op2")
at = line[1]
print(f"k={k:.3f} 合わせの残り{res_db:.1f}dB  op の声の終わり {op_end:.2f}秒  新op2 {at}〜{at + new_dur:.2f}秒  声の倍率 {scale:.3f}")
assert res_db < -18, "BGM が合わない"
assert op_end <= at - 0.4 + 0.005, "op と op2 の間が0.4秒未満"
assert at + new_dur <= 9.6
if os.environ.get("DRY"):
    (W / "orig.wav").unlink(); sys.exit(0)
# ---- op2 の区間の音を作り直す ----
voice = np.zeros(head)
a = int(at * SR)
voice[a:a + len(nv)] = nv * scale
from scipy.ndimage import uniform_filter1d
act = np.zeros(head)
act[:int(op_end * SR)] = 1
act = np.maximum(act, (np.abs(voice) > 0.01 * scale / 0.6).astype(float))
act = uniform_filter1d(act, int(0.3 * SR), mode="constant") > 0.02
duck = uniform_filter1d(np.where(act, 0.45, 1.0), int(0.15 * SR), mode="nearest")
sfx = np.zeros(head)
for t, x in A.sfx_events():
    if t < 11:
        i = int(t * SR); j = min(head, i + len(x)); sfx[i:j] += x[:j - i]
mix = voice + k * (sfx + bed * duck)
r0, r1 = int((op_end + 0.05) * SR), int(9.8 * SR)
assert r0 < a
xf = int(0.05 * SR)
g = np.ones(r1 - r0)
g[:xf] = np.linspace(0, 1, xf); g[-xf:] = np.linspace(1, 0, xf)
new = orig[r0:r1] * (1 - g) + mix[r0:r1] * g
st[r0:r1] = np.clip(new * 32767, -32767, 32767).astype(np.int16)[:, None]
with wave.open(str(W / "new.wav"), "wb") as w:
    w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR); w.writeframes(st.tobytes())
(W / "orig.wav").unlink()
# ---- 頭の絵 ----
pk = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v", "-read_intervals", "%+30", "-show_entries",
                     "packet=pts_time,flags", "-of", "csv=p=0", str(SRC)], capture_output=True, text=True, check=True).stdout
keys = sorted(float(l.split(",")[0]) for l in pk.split() if "K" in l.split(",")[1])
K = next(t for t in keys if t >= 11.0)
nf = round(K * V.FPS)
vj = [{"id": l[0], "dur": 1.0} for l in T.lines()]
for r in vj:
    if r["id"] == "op":
        r["dur"] = round(op_end, 2)
    if r["id"] == "op2":
        r["dur"] = round(new_dur, 2)
(W / "voice" / "voice.json").write_text(json.dumps(vj), encoding="utf-8")
print("区切りのキーフレーム", K, "秒（", nf, "コマ）")
V.encode_part((str(ep), str(W), str(font), 0, nf, str(W / "head.mp4")))
run("-i", W / "head.mp4", "-c:v", "copy", "-bsf:v", "h264_mp4toannexb", "-f", "mpegts", W / "head.ts")
run("-ss", f"{K + 0.001:.3f}", "-i", SRC, "-an", "-c:v", "copy", "-bsf:v", "h264_mp4toannexb", "-f", "mpegts", W / "tail.ts")
run("-i", f"concat:{W / 'head.ts'}|{W / 'tail.ts'}", "-i", W / "new.wav", "-map", "0:v", "-map", "1:a", "-c:v", "copy",
    "-c:a", "aac", "-b:a", "192k", "-ar", SR, "-movflags", "+faststart", "-shortest", W / "video.mp4")
for n in ("head.ts", "tail.ts", "head.mp4", "new.wav"):
    (W / n).unlink()
# timeline.json は作り直さない（実際に声にした記録を残す）。op2 の1件だけ書き換える
tl = (ep / "timeline.json").read_text(encoding="utf-8")
J = json.loads(tl)
rows = [r for v in J.values() if isinstance(v, list) for r in v if isinstance(r, dict) and r.get("id") == "op2"]
assert len(rows) == 1
old = dict(rows[0])
from ep_timeline import VOICE_TEXT
new = dict(old, start=line[1], slot_end=line[4], subtitle=line[2], voice_text=VOICE_TEXT["op2"])
for key in ("start", "slot_end", "subtitle", "voice_text"):
    a_ = f'"{key}": {json.dumps(old[key], ensure_ascii=False)}'
    head_, sep, tail_ = tl.partition('"id": "op2"')
    assert a_ in tail_
    tl = head_ + sep + tail_.replace(a_, f'"{key}": {json.dumps(new[key], ensure_ascii=False)}', 1)
(ep / "timeline.json").write_text(tl, encoding="utf-8")
print("OK", W / "video.mp4", "K", K)
