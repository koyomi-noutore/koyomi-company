"""終了画面の確認（knowledge/endscreen.md。2026-11-30 CEO：長尺の最後の20秒は終了画面の標準。2026-12-13 CEO承認：登録の丸つきの形）。数値だけで確かめる（画像は見ない）。

video.mp4 の最後の20秒から数コマ取り（ffmpeg -loglevel error）、季節の背景（scripts/endscreen_template.py で作り直したもの）と比べる：
  ① 動画が25秒以上（YouTube の終了画面の条件）
  ② 枠（video_left・video_right）の中が背景のまま（紺色の枠の中に、ほかの画素が無い）。2026-12-01：登録の丸はなくした（丸のある古い終了画面は③で不合格になる）
  ③ 字幕（白い字・縁取り）やほかの文字・絵が subtitle_zone の外に出ていない（zone の外は背景と同じ）
季節は回のフォルダの plan.json／problem.json の theme・season から。分からないときは season_theme.json の全テーマから一番近いもの。

使い方：python3 scripts/endscreen_check.py <回のフォルダ または video.mp4> [--png <コマを保存するフォルダ>]
preflight.py の upload（長尺）から呼ばれる（不合格なら送らない）。
"""
import json
import subprocess
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).parent))
import endscreen_template as ES

W, H = ES.W, ES.H
AT = (19.5, 15.0, 10.0, 5.0, 0.6)      # 終わりから何秒前のコマを見るか
TOL = 48                               # 画素の差（最大のチャンネル）。圧縮のにじみより大きい差だけ数える
MAX_IN = 0.002                         # 枠・丸の中で背景と違ってよい割合
MAX_OUT = 0.001                        # subtitle_zone の外で背景と違ってよい割合
MAX_WHITE_OUT = 150                    # subtitle_zone の外の、背景に無い白い画素（字幕の字）の数


def duration(video):
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(video)],
                       capture_output=True, text=True, check=True)
    return float(r.stdout.strip())


def grab(video, t):
    r = subprocess.run(["ffmpeg", "-loglevel", "error", "-ss", f"{t:.3f}", "-i", str(video), "-frames:v", "1", "-s", f"{W}x{H}",
                        "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], capture_output=True, check=True)
    return np.frombuffer(r.stdout, np.uint8).reshape(H, W, 3).astype(np.int16)


def themes_for(folder):
    """確かめるテーマの候補（先頭が回の季節）。"""
    from season_pick import pick
    cfg = json.loads((Path(__file__).parent / "season_theme.json").read_text(encoding="utf-8"))
    names = []
    for fn in ("plan.json", "problem.json"):
        p = Path(folder) / fn if folder else None
        if p and p.exists():
            j = json.loads(p.read_text(encoding="utf-8"))
            try:
                names.append(pick(season=j.get("season"), theme=j.get("theme"))[0])
            except SystemExit:
                pass
    return names + [n for n in cfg["themes"] if n not in names]


def masks():
    yy, xx = np.mgrid[0:H, 0:W]
    inside = {}
    for k in ("video_left", "video_right"):
        x0, y0, x1, y1 = ES.SPEC[k]["box"]
        inside[k] = (xx >= x0 + 12) & (xx < x1 - 12) & (yy >= y0 + 12) & (yy < y1 - 12)
    if "subscribe" in ES.SPEC:    # 2026-12-13：登録の丸（白い円の中）も背景のまま
        (cx, cy), r = ES.SPEC["subscribe"]["center"], ES.SPEC["subscribe"]["diameter"] / 2
        inside["subscribe"] = (xx - cx) ** 2 + (yy - cy) ** 2 <= (r - 10) ** 2
    x0, y0, x1, y1 = ES.SPEC["subtitle_zone"]["box"]
    zone = (xx >= x0 - 4) & (xx < x1 + 4) & (yy >= y0 - 4) & (yy < y1 + 4)
    return inside, ~zone


def frame_problems(fr, ref, ref_white, inside, outside, a):
    """1コマの確かめ。差は 3×3 の開き（opening）で、圧縮で色の境目に出る1〜2画素の細いにじみを消してから数える。"""
    from scipy.ndimage import binary_opening
    diff = binary_opening(np.abs(fr - ref).max(2) > TOL, np.ones((3, 3), bool))
    row, probs = {"from_end": a}, []
    for k, m in inside.items():
        row[k] = round(float(diff[m].mean()), 5)
        if row[k] > MAX_IN:
            probs.append(f"終了画面：終わりの {a} 秒前、{k} の中に背景以外の画素（{row[k] * 100:.2f}%）")
    row["outside_zone"] = round(float(diff[outside].mean()), 5)
    white_new = int(((fr.min(2) >= 225) & ~ref_white & outside).sum())
    row["white_outside_zone"] = white_new
    if row["outside_zone"] > MAX_OUT:
        probs.append(f"終了画面：終わりの {a} 秒前、字幕のスペースの外が背景と違う（{row['outside_zone'] * 100:.2f}%）")
    if white_new > MAX_WHITE_OUT:
        probs.append(f"終了画面：終わりの {a} 秒前、字幕のスペースの外に白い字（{white_new} 画素）")
    return row, probs


def check(target, save_png=None):
    """(合格か, 問題のリスト, 詳しい数値)。"""
    target = Path(target)
    video = target / "video.mp4" if target.is_dir() else target
    folder = target if target.is_dir() else target.parent
    if not video.exists():
        return False, [f"終了画面：動画がない（{video}）"], {}
    dur = duration(video)
    probs, info = [], {"video": str(video), "sec": round(dur, 2)}
    if dur < ES.MIN_VIDEO_SEC:
        probs.append(f"終了画面：動画が {dur:.1f} 秒（25秒以上にする）")
        return False, probs, info
    frames = [(a, grab(video, dur - a)) for a in AT]
    inside, outside = masks()
    cand = themes_for(folder)
    refs = {}
    best = None
    for name in cand:              # 回の季節を先に。合わなければ一番近いテーマ（季節の書き間違いで止めない。中身の確認が目的）
        ref = np.asarray(ES.background(theme=name)).astype(np.int16)
        refs[name] = ref
        m = float(np.mean(np.abs(frames[0][1] - ref).max(2)[outside]))
        if best is None or m < best[1]:
            best = (name, m)
        if name == cand[0] and m < 3.0:
            break
    name = best[0]
    ref = refs[name]
    ref_white = ref.min(2) >= 225
    info["theme"] = name
    info["frames"] = []
    for a, fr in frames:
        row, pr = frame_problems(fr, ref, ref_white, inside, outside, a)
        probs += pr
        info["frames"].append(row)
        if save_png:
            from PIL import Image
            Path(save_png).mkdir(parents=True, exist_ok=True)
            Image.fromarray(fr.astype(np.uint8)).save(Path(save_png) / f"end_minus_{a}.png")
    return not probs, probs, info


if __name__ == "__main__":
    a = sys.argv[1:]
    png = a[a.index("--png") + 1] if "--png" in a else None
    pos = [x for i, x in enumerate(a) if not x.startswith("--") and (i == 0 or a[i - 1] != "--png")]
    ok, probs, info = check(pos[0], png)
    print(json.dumps(info, ensure_ascii=False))
    print("終了画面の確認：合格" if ok else "終了画面の確認：不合格\n  " + "\n  ".join(probs))
    sys.exit(0 if ok else 1)
