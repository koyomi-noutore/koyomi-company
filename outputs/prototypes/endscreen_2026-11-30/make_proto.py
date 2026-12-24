"""終了画面の標準の試し（2026-11-30）。完成済みの回は書き出し直さない・アップロードしない。
第44回（outputs/2026-11-30_044、冬）の plan.json を読むだけにして、ep_video.render（make_episode と同じ描き方）で
動画の最後の26秒（エンディングの途中〜終わり。最後の20秒が終了画面）だけを、作業フォルダ（~/.cache/koyomi/endscreen_proto）に書き出す。
声の長さは同じ文の第42回の voice.json から（第44回の作業フォルダは残っていないため）。音は付けない。
そのあと endscreen_check を通し、最後の20秒の1コマを frame.png（1920×1080）として保存する。

使い方：python3 outputs/prototypes/endscreen_2026-11-30/make_proto.py
"""
import json, os, shutil, subprocess, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
EP = ROOT / "outputs/2026-11-30_044"
WORK = Path.home() / ".cache/koyomi/endscreen_proto"
os.environ["KOYOMI_EPISODE_DIR"] = str(EP)
sys.path.insert(0, str(ROOT / "scripts"))
import ep_timeline as T
import ep_video as V
import endscreen_check as C

WORK.mkdir(parents=True, exist_ok=True)
(WORK / "voice").mkdir(exist_ok=True)
if not (WORK / "owl" / "koyomi_yay.png").exists():
    shutil.copytree(Path.home() / ".cache/koyomi/2026-11-03_001/owl", WORK / "owl", dirs_exist_ok=True)
known = {v["id"]: v["dur"] for v in json.loads((Path.home() / ".cache/koyomi/2026-11-29_042/voice/voice.json").read_text(encoding="utf-8"))}
(WORK / "voice" / "voice.json").write_text(json.dumps(
    [{"id": l[0], "dur": known.get(l[0], 0.12 * len(l[2]))} for l in T.lines()], ensure_ascii=False), encoding="utf-8")
FONT = Path.home() / ".cache/koyomi/2026-11-29_042/fontpkg/package/700Bold/ZenMaruGothic_700Bold.ttf"
V.setup(str(EP), str(WORK), str(FONT))

t0, n = T.TOTAL - 26.0, int(26 * V.FPS)
clip = WORK / "video.mp4"
p = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{V.W}x{V.H}", "-r", str(V.FPS),
                      "-i", "-", "-c:v", "libx264", "-preset", "medium", "-crf", "20", "-tune", "animation", "-pix_fmt", "yuv420p", str(clip)],
                     stdin=subprocess.PIPE)
for i in range(n):
    p.stdin.write(V.render(t0 + i / V.FPS).tobytes())
p.stdin.close()
assert p.wait() == 0
at = T.TOTAL - 10.0                    # 最後の20秒の中で、字幕（e4）が出ている時刻
V.render(at).save(HERE / "frame.png")
ok, probs, info = C.check(clip)
info.update(ok=ok, problems=probs, frame_png_at_sec=at, episode=EP.name, note="試しの26秒（音なし）。完成済みの動画は書き出し直していない")
(HERE / "check.json").write_text(json.dumps(info, ensure_ascii=False, indent=1), encoding="utf-8")
print(json.dumps(info, ensure_ascii=False))
