"""漢字の読み方クイズ ショート（2026-12-15 CEO決定：ショートで先に試す）。画像APIは使わず文字だけ。声は Fish Audio。

使い方（1行）：python3 scripts/yomi_shorts.py outputs/2026-12-16_yomi_short_01   （フォルダの problem.json から video.mp4・frames.jpg・readings_check.md・sources.md を作る）
          python3 scripts/yomi_shorts.py check outputs/*_yomi_short_0*             （読みの確認：ひらがなだけ・出典あり・7本で漢字が重ならない）

problem.json の形：
  {"id": "yomi_01", "kind": "yomi", "theme": "魚", "intro_lines": ["この魚の", "漢字を", ["読めますか？", "accent"]],
   "intro_voice": ["この魚の漢字、読めますか？", "このさかなのかんじ、よめますか？"],
   "questions": [{"level": "初級", "kanji": "鮪", "yomi": "まぐろ", "note": "", "src": "デジタル大辞泉・動植物名よみかた辞典（kotobank.jp）"}, ... 3問]}
流れ：0:00 暗い幕＋題（0秒目＝サムネ。読みは出さない）→ 各問：漢字を大きく＋のこり3・2・1 → 読み（ひらがな・赤）＋声 → 最後の呼びかけ（short_outro.py：コメント→左下をクリック→登録）。
text_shorts.py（声・幕・矢印・こよみ先生）と short_outro.py を部品として使い、どちらも変えない。
"""
import json, re, subprocess, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from PIL import Image, ImageDraw
import text_shorts as T

W, H, FPS = T.W, T.H, T.FPS
THINK = 10   # 2026-12-22 CEO：3秒は短すぎる。10秒に（型の変更・CEO承認）。3問で約58秒
LEVEL_COL = {"初級": (60, 150, 90), "中級": (215, 140, 30), "上級": (200, 60, 50)}
import short_outro as _O
# 2026-12-14 監査R-1：既存の登録の声が「こやみ」と聞こえたため、読点を入れた文にする（この文は「こよみ」と聞こえた実績あり）。cta.py・short_outro.py は変えない
_O.SUBSCRIBE = ("『こよみ先生』で探して、チャンネル登録してね。", "こよみせんせいで、さがして、チャンネルとうろくしてね。")
COMMENT = {"line": ("いくつ読めたか、コメントで教えてくださいね。", "いくつよめたか、コメントで、おしえてくださいね。"),
           "veil": [("いくつ", 130), ("読めたか", 130), ("コメントで", 120)]}


def frame(P, qi, state):
    """qi＝何問目（0〜2）、state＝0なら問題、1なら読みを出す。"""
    q = P["questions"][qi]
    im = Image.new("RGB", (W, H), T.BG)
    d = ImageDraw.Draw(im)
    T.text_c(d, (W // 2, 300), P["title_line"], T.fit(d, P["title_line"], 80), T.INK)
    # 何問目・やさしさ
    chip = LEVEL_COL[q["level"]]
    d.rounded_rectangle((W // 2 - 300, 400, W // 2 + 300, 500), 50, fill=chip)
    T.text_c(d, (W // 2, 450), f"{qi + 1}問目　{q['level']}", 60, (255, 255, 255))
    # 漢字
    d.rounded_rectangle((T.X0 + 20, 560, T.X1 - 20, 1010), 40, fill=T.CARD, outline=T.EDGE, width=4)
    k = q["kanji"]
    size = min(330, 760 // len(k))
    T.text_c(d, (W // 2, 760 if not q.get("note") else 740), k, size, T.INK)
    if q.get("note"):
        T.text_c(d, (W // 2, 940), q["note"], 52, T.SEASON_ACCENT)
    # 読み
    d.rounded_rectangle((T.X0 + 20, 1050, T.X1 - 20, 1260), 40, fill=T.HIT if state else T.CARD, outline=T.EDGE, width=4)
    if state:
        y = q["yomi"]
        T.text_c(d, (W // 2, 1155), y, T.fit(d, y, 140, 780), T.RED)
    else:
        T.text_c(d, (W // 2, 1155), "？" * 3, 120, (170, 170, 170))
    return im


def build(folder):
    folder = Path(folder).resolve()
    P = json.loads((folder / "problem.json").read_text(encoding="utf-8"))
    T.PROBLEM_ID = P["id"]
    P["title_line"] = P.get("title_line") or P["intro_voice"][0]
    seq, voices, ev, t = [], [], {"pon": []}, 0.0

    def say(key, line, at):
        w, dur = T.voice("yomi", key, line[1])
        voices.append((w, at + 0.3, key, line))
        return dur + 0.3

    # 0:00 暗い幕（サムネ）。読みは出さない
    d0 = say("intro", tuple(P["intro_voice"]), t)
    vl = T.intro_lines(P["intro_lines"], explicit=True)
    seq.append((T.speaker(T.veil(frame(P, 0, 0), vl, T.INTRO_GAP), "normal", None), max(3.5, d0 + 0.5)))
    t += seq[-1][1]
    for qi, q in enumerate(P["questions"]):
        for s in range(THINK, 0, -1):
            if s <= THINK:
                ev.setdefault("tick", []).append(t + (THINK - s) + 0.0)
            seq.append((T.timer(T.speaker(frame(P, qi, 0), "think", None), s), 1.0))
        t += THINK
        ev.setdefault("chime", []).append(t)
        ev["pon"].append(t + 0.3)
        line = (q.get("ans_sub") or f"答えは「{q['yomi']}」です。", q.get("ans_voice") or f"こたえは、{q['yomi']}、です。")
        dk = say(f"ans{qi + 1}", line, t)
        n = max(2.6, dk + 0.8)
        seq.append((T.speaker(frame(P, qi, 1), "yay" if qi == 2 else "smile", line[0]), n))
        t += n
    ev["end_at"] = t
    base = frame(P, 2, 1)
    from short_outro import build_outro

    def say_outro(key, line, off):
        w, dur = T.voice("yomi", key, line[1]); voices.append((w, t + off + 0.3, key, line)); return dur + 0.1
    outro, length = build_outro(base, say_outro, T.veil, T.speaker, T.arrow, comment=COMMENT)
    seq.extend(outro)
    t += length
    total = t
    tmp = folder / "_work"; tmp.mkdir(exist_ok=True)
    lst = []
    for i, (im, dt) in enumerate(seq):
        p = tmp / f"{i:03d}.png"; im.save(p); lst.append(f"file '{p}'\nduration {dt}\n")
    (tmp / "list.txt").write_text("".join(lst) + f"file '{tmp / f'{len(seq) - 1:03d}.png'}'\n", encoding="utf-8")
    mix_audio(voices, ev, total, tmp / "mix.wav")
    readings(folder, voices)
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-f", "concat", "-safe", "0", "-i", str(tmp / "list.txt"), "-i", str(tmp / "mix.wav"),
                    "-map", "0:v", "-map", "1:a", "-vf", f"fps={FPS},format=yuv420p", "-c:v", "libx264", "-crf", "20",
                    "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-t", f"{total:.2f}", "-movflags", "+faststart",
                    "-metadata", "comment=koyomi_think=" + ",".join([str(THINK)] * len(P["questions"])),     # preflight ⑮
                    str(folder / "video.mp4")], check=True)
    # 確認用：0:00・各問の答え・最後
    shots = [seq[0][0]] + [im for im, dt in seq if dt > 1.5][1:4] + [outro[0][0], outro[len(outro) // 2][0]]
    S = Image.new("RGB", (len(shots) * 270, 480))
    for i, im_ in enumerate(shots):
        S.paste(im_.resize((270, 480)), (i * 270, 0))
    S.save(folder / "frames.jpg", quality=85)
    sources(folder, P)
    for p in tmp.iterdir():
        p.unlink()
    tmp.rmdir()
    return round(total, 1)


def mix_audio(voices, ev, total, path):
    """音は text_shorts.mix_audio と同じ部品。考える時間が3秒なので、カウント音は各問の3・2・1に鳴らす。"""
    import wave
    import numpy as np
    import ep_audio as A
    from ep_short import VOICE_RMS_DB
    from scipy.ndimage import uniform_filter1d
    SR = A.SR
    n = int(total * SR); tt = np.arange(n) / SR

    def put(track, x, at):
        s0 = int(at * SR); e = min(n, s0 + len(x)); track[s0:e] += x[:e - s0]
    vo = np.zeros(n)
    for w, at, _, _ in voices:
        x = A.read_wav(w)
        x = x * (10 ** (VOICE_RMS_DB / 20) / (np.sqrt(np.mean(x[np.abs(x) > 0.01] ** 2)) + 1e-9))
        put(vo, np.clip(x, -0.9, 0.9), at)
    vo *= 0.6 / max(np.abs(vo).max(), 1e-9)
    sfx = np.zeros(n)
    put(sfx, A.chime((79, 84, 88), 0.18), 0.0)
    for at in ev["tick"]:
        put(sfx, A.tick(), at)
    for at in ev["chime"]:
        put(sfx, A.chime((84, 79), 0.25), at)
    for at in ev["pon"]:
        put(sfx, A.pon(), at)
    put(sfx, A.chime((84, 88), 0.25, 0.16), ev["end_at"])
    music = A.bgm()
    music = np.tile(music, int(np.ceil(n / len(music))))[:n]
    act = uniform_filter1d((np.abs(vo) > 0.01).astype(float), int(0.3 * SR), mode="constant") > 0.02
    duck = uniform_filter1d(np.where(act, 0.45, 1.0), int(0.15 * SR), mode="nearest")
    fade = np.clip(np.minimum(tt / 0.3, (total - tt) / 1.5), 0, 1)
    mix = vo + sfx + music * duck * fade
    mix *= min(1.0, 0.95 / np.abs(mix).max())
    st = np.repeat((mix * 32767).astype(np.int16)[:, None], 2, axis=1)
    with wave.open(str(path), "wb") as wv:
        wv.setnchannels(2); wv.setsampwidth(2); wv.setframerate(SR); wv.writeframes(st.tobytes())


def readings(folder, voices):
    rows = ["# 読みの対照表（字幕の文 → 声に渡した文）\n\n声の文はひらがなだけ。漢字が残っていたら「漢字あり」。\n",
            "| セリフ | 字幕 | 声に渡した文 | 確認 |\n|---|---|---|---|"]
    for _, at, key, (sub, vt) in voices:
        bad = re.findall(r"[一-鿿]", vt)
        rows.append(f"| {key}（{at:.1f}秒） | {sub} | {vt} | {'漢字あり：' + ''.join(bad) if bad else 'OK'} |")
    (folder / "readings_check.md").write_text("\n".join(rows) + "\n", encoding="utf-8")


def sources(folder, P):
    rows = [f"# 読みの出典（{P['theme']}）\n", "| 級 | 漢字 | 読み | 出典 |\n|---|---|---|---|"]
    rows += [f"| {q['level']} | {q['kanji']} | {q['yomi']} | {q['src']} |" for q in P["questions"]]
    (folder / "sources.md").write_text("\n".join(rows) + "\n", encoding="utf-8")


def check(folders):
    """読みの確認：3問・初級→中級→上級・読みはひらがなだけ・出典あり・7本で漢字が重ならない。"""
    seen, bad = {}, []
    for fo in folders:
        P = json.loads((Path(fo) / "problem.json").read_text(encoding="utf-8"))
        qs = P["questions"]
        if [q["level"] for q in qs] != ["初級", "中級", "上級"]:
            bad.append(f"{fo}：級の順が違う")
        for q in qs:
            if not re.fullmatch(r"[ぁ-ゖー]+", q["yomi"]):
                bad.append(f"{fo}：{q['kanji']} の読みがひらがなだけでない")
            if not q.get("src"):
                bad.append(f"{fo}：{q['kanji']} の出典が無い")
            if q["kanji"] in seen:
                bad.append(f"{fo}：{q['kanji']} が {seen[q['kanji']]} と重なる")
            seen[q["kanji"]] = fo
    print("読みの確認：" + ("合格" if not bad else "不合格\n" + "\n".join(bad)))
    return not bad


if __name__ == "__main__":
    a = sys.argv[1:]
    if a and a[0] == "check":
        sys.exit(0 if check(a[1:]) else 1)
    print(a[0], build(a[0]), "秒")
