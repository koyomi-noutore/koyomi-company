"""完成動画の音の数値チェック（2026-12-22 CEO：BGMと効果音は必須。考える時間は1問10秒以上）。preflight.py の⑬⑭⑮が呼ぶ。

使い方：python3 scripts/audio_check.py <回のフォルダ> […]（フォルダの video.mp4 を読む。1行に1本の結果。不合格があれば終了コード1）
        python3 scripts/audio_check.py --video <mp4> <回のフォルダ>（別のファイルを、そのフォルダの記録と照らす）

⑬BGM：BGM は ep_audio.bgm の12秒のくり返し（どの仕組みも同じ）。波形の照合で、1秒ごとに「BGM が何倍の大きさで入っているか」を出す
  （声と重なっていても出る。作ったままなら、声の間 0.45・考える時間 0.6〜0.7・それ以外 1.0）。
  不合格：0.2 未満の秒が全体の5％超、または10秒以上つづく。または、BGM そのものと言える2秒の区間（相関 0.8 超＝声の無い区間）が全体の7％未満。
⑭効果音：答えの「ポン」と時間切れの「ピンポン」を、素材との正規化相関（0.35 超）で探す。答えの時刻の記録があれば、その前後1.5秒に
  どちらかがある答えが9割以上。記録が無ければ、ポンが1回以上。
⑮考える時間：全問10秒以上。記録を次の順で読む：mp4 の comment（koyomi_think=秒,秒…）→ clip.json → timeline.json →
  problem.json。読めないときは不合格（確かめられないものは通さない）。
基準の根拠（2026-12-22、手元の完成動画145本の実測）：BGM は声の無い区間で -22.5〜-27.7 dBFS、倍率の下位5％は 0.39 以上、
相関 0.8 超の区間は 12％以上。声と効果音だけに作り直した音では、倍率の中央値がほぼ0、相関 0.8 超の区間が0。
"""
import json
import os
import subprocess
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
ROOT = Path(__file__).resolve().parent.parent
SR = 8000
THINK_MIN = 10.0
BGM_GAIN_MIN, BGM_LOW_FRAC, BGM_LOW_RUN, BGM_CLEAN_MIN = 0.2, 0.05, 10, 0.07
SFX_CORR, SFX_HIT_MIN = 0.35, 0.9
_T = {}


def templates():
    """BGM の12秒と効果音の素材（8kHz）。ep_audio は読み込みに回のフォルダが要るので、無ければ見本の回を使う。"""
    if not _T:
        os.environ.setdefault("KOYOMI_EPISODE_DIR", str(ROOT / "outputs/2026-11-23_012"))
        from scipy.signal import resample_poly
        import ep_audio as A
        ds = lambda x: resample_poly(np.asarray(x, dtype=np.float64), 1, A.SR // SR)
        _T["bgm"] = ds(A.bgm()[:12 * A.SR])
        _T["pon"] = ds(A.pon())
        _T["timeup"] = ds(A.chime((84, 79), 0.25))[:int(1.2 * SR)]
    return _T


def load(video):
    r = subprocess.run(["ffmpeg", "-v", "error", "-i", str(video), "-vn", "-ac", "1", "-ar", str(SR), "-f", "f32le", "-"],
                       capture_output=True, check=True)
    return np.frombuffer(r.stdout, np.float32).astype(np.float64)


def bgm_measure(x):
    """(1秒ごとの BGM の倍率, 2秒の区間ごとの BGM との相関, 声の無い区間の音量 dBFS)"""
    L = templates()["bgm"]
    n = len(L)
    gain = []
    for b in range(0, len(x), 20 * SR):        # 20秒ごとに位相を合わせ直す（長い回は BGM の列のつなぎ目で位相がずれる）
        seg = x[b:b + 20 * SR]
        if len(seg) < SR:
            break
        fold = np.zeros(n)
        for i in range(0, len(seg), n):
            q = seg[i:i + n]
            fold[:len(q)] += q
        lag = int(np.argmax(np.fft.irfft(np.fft.rfft(fold) * np.conj(np.fft.rfft(np.roll(L, -(b % n)))), n)))
        ref = L[(b + np.arange(len(seg)) - lag) % n]
        for s in range(0, len(seg) - SR + 1, SR):
            r = ref[s:s + SR]
            gain.append(float(np.dot(seg[s:s + SR], r) / np.dot(r, r)))
    win = 2 * SR
    ext = np.concatenate([L, L[:win]])
    nfft = 1 << int(np.ceil(np.log2(len(ext) + win)))
    E = np.fft.rfft(ext, nfft)
    en = np.concatenate([[0], np.cumsum(ext ** 2)])
    le = np.sqrt(np.maximum(en[win:win + n] - en[:n], 1e-12))
    corr, clean_db = [], []
    for s in range(0, len(x) - win, SR):
        w = x[s:s + win]
        nw = np.linalg.norm(w)
        if nw < 1e-4 * np.sqrt(win):
            corr.append(0.0)
            continue
        c = np.fft.irfft(E * np.conj(np.fft.rfft(w, nfft)), nfft)[:n]
        corr.append(float(np.max(c / (le * nw))))
        if corr[-1] > 0.9:
            clean_db.append(20 * np.log10(nw / np.sqrt(win)))
    return np.array(gain), np.array(corr), (float(np.median(clean_db)) if clean_db else None)


def bgm_check(x):
    gain, corr, db = bgm_measure(x)
    core = gain[1:-3]                          # 頭と終わりのフェードは見ない
    low = core < BGM_GAIN_MIN
    run = best = 0
    for v in low:
        run = run + 1 if v else 0
        best = max(best, run)
    frac = float(low.mean()) if len(low) else 1.0
    clean = float((corr > 0.8).mean()) if len(corr) else 0.0
    ok = frac <= BGM_LOW_FRAC and best < BGM_LOW_RUN and clean >= BGM_CLEAN_MIN
    note = (f"倍率の中央値 {np.median(core) if len(core) else 0:.2f}・小さい秒 {frac:.0%}（最長 {best} 秒）・声の無い区間 {clean:.0%}"
            + (f"（{db:.1f} dBFS）" if db is not None else ""))
    return bool(ok), note


def find(x, t):
    """素材 t が鳴っている時刻の一覧（正規化相関 SFX_CORR 超）。"""
    from scipy.signal import fftconvolve
    L = len(t)
    tn = t / np.linalg.norm(t)
    out = []
    CH = SR * 120
    for s in range(0, len(x), CH):
        seg = x[s:s + CH + L - 1]
        if len(seg) < L:
            break
        c = fftconvolve(seg, tn[::-1], mode="valid")
        cs = np.concatenate([[0], np.cumsum(seg ** 2)])
        e = np.sqrt(np.maximum(cs[L:] - cs[:-L], 0))
        r = c / np.maximum(e, 0.003 * np.sqrt(L))
        for i in np.where(r > SFX_CORR)[0]:
            tm = (s + i) / SR
            if not out or tm - out[-1] > 0.6:
                out.append(tm)
    return out


def _json(p):
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def answer_times(folder):
    """答えの効果音が鳴るはずの時刻（秒）。記録が無ければ空。"""
    clip = _json(folder / "clip.json")
    if clip.get("segments"):
        return [a for s in clip["segments"] for a in s.get("ans", [])]
    T = _json(folder / "timeline.json")
    if T.get("answer_at"):
        return list(T["answer_at"])
    if isinstance(T.get("questions"), dict):
        return [q["solve"][1] for q in T["questions"].values() if "solve" in q]
    if T.get("solve_sec"):
        return [T["solve_sec"]]
    return []


def sfx_check(x, folder):
    t = templates()
    pon, up = find(x, t["pon"]), find(x, t["timeup"])
    want = answer_times(folder)
    if not want:
        return len(pon) >= 1, f"ポン {len(pon)} 回・時間切れ {len(up)} 回（答えの時刻の記録なし）"
    hit = sum(1 for a in want if any(abs(a - h) <= 1.5 for h in pon + up))
    return bool(hit / len(want) >= SFX_HIT_MIN), f"答え {hit}/{len(want)} 箇所（ポン {len(pon)} 回・時間切れ {len(up)} 回）"


def think_times(folder, video):
    """問ごとの考える時間（秒）と、読んだ記録の名前。読めなければ ([], None)。"""
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format_tags=comment", "-of", "default=nw=1:nk=1", str(video)],
                       capture_output=True, text=True)
    c = r.stdout.strip()
    if c.startswith("koyomi_think="):
        return [float(v) for v in c.split("=", 1)[1].split(",")], "mp4 の記録"
    clip = _json(folder / "clip.json")
    if clip.get("segments"):
        return [s["solve"] - s["start"] - s.get("veil", 0) for s in clip["segments"]], "clip.json"
    T = _json(folder / "timeline.json")
    if isinstance(T.get("questions"), dict):
        v = [q["solve"][1] - q["solve"][0] for q in T["questions"].values() if "solve" in q]
        if v:
            return v, "timeline.json"
    if T.get("solve_sec"):                     # ep_short：最初の幕（3.6秒）のあとから
        return [T["solve_sec"] - 3.6], "timeline.json"
    P = _json(folder / "problem.json")
    qs = P.get("questions")
    if isinstance(qs, list) and qs:
        v = [q.get("think", P.get("think")) for q in qs]
        if all(x is not None for x in v):
            return v, "problem.json"
        if str(P.get("id", "")).startswith("yomi_"):      # 12/22 より前の読み方ショート（3秒で作った。今は mp4 に記録する）
            return [3] * len(qs), "読み方ショートの以前の型"
        if str(P.get("kind", "")).endswith("_long"):      # text_long の既定
            return [15 if x is None else x for x in v], "problem.json"
    if P.get("think") is not None:
        return [P["think"]], "problem.json"
    return [], None


def check(folder, video=None):
    """{"bgm": (合否, 説明), "sfx": (…), "think": (…)}"""
    folder = Path(folder)
    video = Path(video) if video else folder / "video.mp4"
    if not video.exists():
        miss = (False, f"動画が無いので確かめられない（{video}）")
        return {"bgm": miss, "sfx": miss, "think": miss}
    x = load(video)
    v, src = think_times(folder, video)
    if not v:
        think = (False, "考える時間の記録が無く、確かめられない")
    else:
        short = [round(s, 1) for s in v if s < THINK_MIN - 0.05]
        think = (not short, f"{len(v)}問・最短 {min(v):.1f} 秒（{src}）" + (f"・10秒未満 {len(short)} 問" if short else ""))
    return {"bgm": bgm_check(x), "sfx": sfx_check(x, folder), "think": think}


LABEL = {"bgm": "⑬BGM", "sfx": "⑭効果音", "think": "⑮考える時間"}


def main():
    a = sys.argv[1:]
    as_json = "--json" in a
    if as_json:
        a.remove("--json")
    video = None
    if "--video" in a:
        i = a.index("--video")
        video = a[i + 1]
        del a[i:i + 2]
    out = []
    for f in a:
        r = check(f, video)
        out.append(r)
        if not as_json:
            print(f, "｜".join(f"{LABEL[k]} {'OK' if ok else 'NG'} {note}" for k, (ok, note) in r.items()), flush=True)
    if as_json:
        print(json.dumps(out, ensure_ascii=False, default=bool))
    sys.exit(0 if all(ok for r in out for ok, _ in r.values()) else 1)


if __name__ == "__main__":
    main()
