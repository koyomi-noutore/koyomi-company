"""「虫めがねクイズ」長尺（20問）を作る（2026-11-30 在庫づくり 43行目：新しい種類の長尺の仕組み）。
虫めがね（mushimegane_shorts.py）の道すじ・虫めがねの絵・ペロッとめくる覆いと、文字クイズの長尺（text_long.py）の
こよみ先生・上の帯・カード・音の鳴らし方・サムネ（左右同じ絵）を import して使い回す。どちらのプログラムも変えていない。

使い方：
  python3 scripts/mushi_long.py check <回のフォルダ>   … 定義（problem.json）の数値チェック（題材の重なり・難しさの順・声の文）
  python3 scripts/mushi_long.py pics  <回のフォルダ>   … 絵（pics/qNN.png）を作る。あれば作り直さない（Vertex・1問1枚）。一覧画像 sheet.jpg
  python3 scripts/mushi_long.py build <回のフォルダ>   … 声・動画（video.mp4）・サムネ・description.md・読みの対照表・frames.jpg
回のフォルダは outputs/YYYY-MM-DD_mlong_NNN（再生リストは「虫めがねクイズ｜この○○なーんだ？」）。

画面（横1920×1080）：上の帯（○問目・難しさ・のこり秒数）、中央の正方形（600px）を黒でおおい、虫めがねが道すじを通って丸い所だけ絵が見える。
右に「この○○ なーんだ？」。考える時間のあと「わかったかな？」→ 覆いを右下からペロッとめくる → 「正解は○○」。
難しさで虫めがねの大きさを変える（problem.json の lens＝正方形に対する直径の割合。やさしい0.36・ふつう0.30・むずかしい0.25）。
"""
import sys as _sys, pathlib as _pl; _sys.path.insert(0, str(_pl.Path(__file__).resolve().parent))
from koyomi_paths import WORK_ROOT   # 作業ファイルの置き場所（2026-12-20）
import json, math, re, subprocess, sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

sys.path.insert(0, str(Path(__file__).parent))
import cta as C                          # 登録の呼びかけ（2026-12-13 CEO決定。5問目の答えのあと）
import endscreen_template as ES
import mushimegane_shorts as M          # 先に読む（M が T.WORK を書きかえるので、あとで直す）
import text_long as TL
import text_shorts as T
from preflight import BAD_VOICE

W, H, FPS = TL.W, TL.H, TL.FPS
S = 600
SX, SY = (W - S) // 2, 215
M.S = S                                  # peel_square・magnifier の大きさをこの画面に合わせる
WORK = WORK_ROOT / "mushi_long"
T.WORK = WORK
LEVELS = ["やさしい", "ふつう", "むずかしい"]
STEP = 0.1                               # 考える時間のコマの長さ（虫めがねの動き）


def load(folder):
    P = json.loads((Path(folder) / "problem.json").read_text(encoding="utf-8"))
    TL.setup(P)
    T.PROBLEM_ID = P["id"]
    return P


def used_answers(folder):
    """これまでの虫めがね（ショートの定義・試作）と、episode-index の虫めがねの行の答え。"""
    used = {d["answer"] for d in M.DEFS}
    for p in Path(__file__).parent.parent.glob("outputs/*_mlong_*/problem.json"):
        P = json.loads(p.read_text(encoding="utf-8"))
        if p.parent.resolve() != Path(folder).resolve() and not Path(folder).name.split("_", 1)[1].startswith("xlong"):   # 超長尺（2026-12-15）は、mlong の絵を使い回してよい
            used |= {Q["answer"] for Q in P["questions"]}
    return used


def lines_of(P):
    L = {"open": tuple(P["opening"]["line"])}
    for i, Q in enumerate(P["questions"], 1):
        num = f"{i}問目。"
        numv = f"{TL.NUM[i]}もんめ。"
        if i == 1:
            L["q01_intro"] = (f"{num}黒い所を、虫めがねでのぞいていきます。この{Q['kind']}、なーんだ？",
                              Q.get("intro_voice") or f"{numv}くろいところを、むしめがねで、のぞいていきます。この{Q['kind_voice']}、なーんだ？")
        else:
            L[f"q{i:02d}_intro"] = (f"{num}この{Q['kind']}、なーんだ？", Q.get("intro_voice") or f"{numv}この{Q['kind_voice']}、なーんだ？")   # intro_voice：声が崩れた問だけ言い換える
        L[f"q{i:02d}_ans"] = (f"正解は、{Q['answer']}でした。", Q.get("ans_voice_full") or f"せいかいは、{Q['answer_voice']}でした。")
    L["ready"] = ("わかったかな？", "わかったかな？")
    for k, br in P.get("breaks", {}).items():
        L[f"break{int(k):02d}"] = tuple(br["line"])
    for j, ln in enumerate(TL.ending_lines(P)):      # cta_last なら最後に「スマホのYouTubeで『こよみ先生』と探して、登録してくださいね」
        L[f"end{j + 1}"] = tuple(ln)
    L["cta"] = C.LONG       # 登録の呼びかけ（2026-12-13 CEO決定）
    return L


def check(folder):
    P = load(folder)
    Qs, bad = P["questions"], []
    if len(Qs) != P["count"]:
        bad.append(f"問題数 {len(Qs)} ≠ {P['count']}")
    lv = [Q["level"] for Q in Qs]
    if lv != sorted(lv, key=LEVELS.index):
        bad.append("難しさの順（やさしい→ふつう→むずかしい）になっていない")
    if len({Q["answer"] for Q in Qs}) != len(Qs) or len({Q["id"] for Q in Qs}) != len(Qs):
        bad.append("同じ答え（id）が2問ある")
    old = used_answers(folder) & {Q["answer"] for Q in Qs}
    if old:
        bad.append(f"これまでの虫めがねと同じ答え：{sorted(old)}")
    for i, Q in enumerate(Qs, 1):
        if not (0.2 <= Q["lens"] <= 0.4):
            bad.append(f"{i}問目：虫めがねの大きさ {Q['lens']}")
        D = route(Q)
        fx, fy = Q["feature"]
        cum = np.r_[0, np.cumsum(np.hypot(*np.diff(D, axis=0).T))]
        early = float(np.hypot(D[:, 0] - fx, D[:, 1] - fy)[cum < 0.6 * cum[-1]].min())
        if early < Q["lens"] / 2:         # 前半6割のうちに、特徴的な所がレンズに入る
            bad.append(f"{i}問目：特徴的な所を早く見せている（近さ {early:.2f} < 半径 {Q['lens'] / 2:.2f}）")
    for key, (sub, vt) in lines_of(P).items():
        if re.search(r"[一-鿿]", vt):
            bad.append(f"{key}：声の文に漢字が残っている：{vt}")
        if "はいる" in vt or "にいる" in vt or BAD_VOICE.search(vt):
            bad.append(f"{key}：読みの決まりに反する：{vt}")
    print("\n".join(bad) if bad else f"OK：{len(Qs)}問（{'・'.join(Q['answer'] for Q in Qs)}）")
    return not bad


# ---------- 絵 ----------
def pic_path(folder, i):
    return Path(folder) / "pics" / f"q{i:02d}.png"


def pictures(folder, limit=None):
    import os, gemini_image as G
    P = load(folder)
    (Path(folder) / "pics").mkdir(exist_ok=True)
    os.environ.setdefault("KOYOMI_IMAGE_USAGE_LOG", str(Path(folder) / "image_usage.jsonl"))
    common = ("Watercolor painting with bold thick dark-brown outlines and soft color washes, a single subject drawn very large, filling most of the square frame, centered, "
              "on a plain off-white paper background. No text, no letters, no numbers, no people, no props other than described, no frame, no shadow on the ground. ")
    jobs = {str(i): {"prompt": common + "Subject: " + Q["prompt_subject"], "aspect": "1:1", "size": "1K"}
            for i, Q in enumerate(P["questions"], 1) if not pic_path(folder, i).exists()}
    if limit:                              # 費用の上限があるとき、足りない絵のうち先頭の limit 枚だけ作る
        jobs = dict(list(jobs.items())[:limit])
    if jobs:
        res = G.generate_batch(jobs)
        for k, im in res.items():
            im.convert("RGB").save(pic_path(folder, int(k)))
        miss = sorted(set(jobs) - set(res), key=int)
        if miss and not limit:
            sys.exit(f"絵ができなかった問：{miss}")
    sheet(folder, P)


def sheet(folder, P):
    """一覧画像：20問の絵（5列×4行）に答えと、特徴的な所（赤）・出発（青）の点。"""
    c = 240
    S_ = Image.new("RGB", (8 * c, ((len(P["questions"]) + 7) // 8) * (c + 40)), (255, 255, 255))
    d = ImageDraw.Draw(S_)
    for i, Q in enumerate(P["questions"], 1):
        x, y = ((i - 1) % 8) * c, ((i - 1) // 8) * (c + 40)
        if not pic_path(folder, i).exists():
            d.text((x + c // 2, y + c // 2), f"{i} 未作成", font=TL.f(22), fill=(150, 0, 0), anchor="mm"); continue
        S_.paste(Image.open(pic_path(folder, i)).convert("RGB").resize((c, c)), (x, y))
        fx, fy = Q["feature"]; sx, sy = Q["start"]
        d.ellipse((x + fx * c - 8, y + fy * c - 8, x + fx * c + 8, y + fy * c + 8), outline=(220, 0, 0), width=4)
        d.ellipse((x + sx * c - 8, y + sy * c - 8, x + sx * c + 8, y + sy * c + 8), outline=(0, 80, 220), width=4)
        d.text((x + c // 2, y + c + 20), f"{i} {Q['answer']}（{Q['level'][:2]}）", font=TL.f(22), fill=(0, 0, 0), anchor="mm")
    S_.save(Path(folder) / "sheet.jpg", quality=85)


# ---------- 道すじ ----------
_R = {}


def route(Q):
    """mushimegane_shorts.make_route（気まぐれな曲線。最後に特徴的な所）を、考える時間に合わせて一定の速さでたどる点の列にする。"""
    if Q["id"] not in _R:
        D = M.make_route(Q, Q["seed"])
        cum = np.r_[0, np.cumsum(np.hypot(*np.diff(D, axis=0).T))]
        n = int(Q["think"] / STEP) + 1
        u = np.linspace(0, 1, n)
        u = u * u * (3 - 2 * u) * 0.3 + u * 0.7          # 最初と最後は少しゆっくり
        s = u * cum[-1]
        _R[Q["id"]] = np.stack([np.interp(s, cum, D[:, 0]), np.interp(s, cum, D[:, 1])], axis=1)
    return _R[Q["id"]]


# ---------- 画面 ----------
def side_text(d, Q, mode):
    x = (SX + S + W) // 2 + 10
    if mode == "answer":
        TL.tc(d, (x, 380), "正解は", 84, TH()["ink"])
        a = f"「{Q['answer']}」"
        TL.tc(d, (x, 500), a, TL.fit(d, a, 120, 600), TH()["alert"])
    elif mode in ("ready", "peel"):
        TL.tc(d, (x, 450), "わかったかな？", TL.fit(d, "わかったかな？", 96, 600), TH()["accent"])
    else:
        k = f"この{Q['kind']}"
        TL.tc(d, (x, 380), k, TL.fit(d, k, 96, 600), TH()["ink"])
        TL.tc(d, (x, 510), "なーんだ？", 96, TH()["accent"])
    lx = SX // 2
    TL.tc(d, (lx, 420), "虫めがねで", 54, TH()["accent2"])
    TL.tc(d, (lx, 500), "のぞいてね", 54, TH()["accent2"])


def TH():
    return TL.TH


def covered(pic, Q, pos):
    """黒い正方形のうち、レンズの円の中だけ絵が見える（正方形の大きさの画像と、レンズの中心 px）。"""
    sq = Image.new("RGB", (S, S), M.BLACK)
    cx, cy = pos[0] * S, pos[1] * S
    r = Q["lens"] * S / 2
    mask = Image.new("L", (S, S), 0)
    ImageDraw.Draw(mask).ellipse((cx - r, cy - r, cx + r, cy + r), fill=255)
    sq.paste(pic, (0, 0), mask)
    return sq, cx, cy


def frame(i, n, Q, pic, mode, k=0, remain=None, sub=None, face="normal", L=None):
    """mode：cover（k＝道すじの何コマ目）／ready／peel（L＝折り目）／answer。"""
    im = Image.new("RGB", (W, H), TH()["bg"])
    d = ImageDraw.Draw(im)
    TL.header(d, i, n, Q, remain, Q["think"])
    side_text(d, Q, mode)
    box = (SX - 4, SY - 4, SX + S + 3, SY + S + 3)
    if mode == "answer":
        im.paste(pic, (SX, SY))
    elif mode == "peel":
        im.paste(M.peel_square(pic, L), (SX, SY))
    else:
        D = route(Q)
        pos = D[-1] if mode == "ready" else D[min(k, len(D) - 1)]
        sq, cx, cy = covered(pic, Q, pos)
        im.paste(sq, (SX, SY))
        d.rectangle(box, outline=TH()["ink"], width=6)
        M.LENS_D = round(Q["lens"] * S)
        M.magnifier(im, SX + cx, SY + cy)
        return TL.speaker(im, face, sub)
    d.rectangle(box, outline=TH()["ink"], width=6)
    return TL.speaker(im, face, sub)


def load_pic(folder, i):
    return Image.open(pic_path(folder, i)).convert("RGB").resize((S, S), Image.LANCZOS)


# ---------- 動画 ----------
class Seq:
    """コマを作ったらすぐ jpg に書く（3,000コマ以上を手元に持つと記憶が足りない）。seq[k][0] で書いた絵を読み直す。"""
    def __init__(self, tmp):
        self.tmp, self.dts = tmp, []

    def append(self, x):
        im, dt = x
        im.save(self.tmp / f"{len(self.dts):05d}.jpg", quality=90)
        self.dts.append(dt)

    def __len__(self):
        return len(self.dts)

    def __getitem__(self, k):
        k = k % len(self.dts)
        return (Image.open(self.tmp / f"{k:05d}.jpg").convert("RGB"), self.dts[k])

    def __iadd__(self, xs):
        for x in xs:
            self.append(x)
        return self


def build(folder):
    folder = Path(folder).resolve()
    if not check(folder):
        sys.exit("check が不合格。直してから作る")
    P = load(folder)
    Qs, n = P["questions"], len(P["questions"])
    for i in range(1, n + 1):
        if not pic_path(folder, i).exists():
            sys.exit(f"絵がない：{pic_path(folder, i)}（pics を先に）")
    V = {key: (*T.voice("mlong", key, line[1]), line) for key, line in lines_of(P).items()}
    tmp = WORK / f"_{P['id']}"
    tmp.mkdir(parents=True, exist_ok=True)
    for p in tmp.iterdir():
        p.unlink()
    seq, voices, chapters = Seq(tmp), [], []
    ev = {"start": [0.0], "solve_end": [], "pon": [], "think": []}
    t = 0.0

    def say(key, at):
        w, dur, line = V[key]
        voices.append((w, at + 0.3, key, line))
        return dur

    cta_qs = [min(q, n) for q in P.get("cta_after_qs", [C.AFTER_Q])]    # 登録の呼びかけを入れる問（その問の答えのあと。超長尺は約10分ごと）
    cta_after, cta_at = cta_qs[0], []

    def add_cta():
        """登録の呼びかけ（2026-12-13 CEO決定）：5問目の答えのあと。その回の背景＋こよみ先生＋字幕（吹き出し）だけ。ほかに大きな文字は出さない。"""
        nonlocal t
        d = say("cta", t)
        ln = max(C.LONG_MIN, 0.3 + d + 0.7)
        cta_at.append((round(t, 2), round(ln, 2)))
        (s1, s2), sw = C.long_subs(), 0.3 + d * C.long_split()      # 字幕は1文ずつ（言葉の途中で改行しない）
        for k in range(int(round(ln * 10))):
            seq.append((TL.card_frame([], "smile", s1 if k / 10 < sw else s2, k / 10), 0.1))
        t += int(round(ln * 10)) / 10

    d = say("open", 0.0)
    o_len = d + 0.9
    op = P["opening"]
    for k in range(int(o_len * 10)):
        seq.append((TL.card_frame([(op["title"], 200, TH()["accent"]), (op["count"], 140, TH()["ink"]), (op["sub"], 72, TH()["accent2"])], "smile", V["open"][2][0], k / 10), 0.1))
    t += int(o_len * 10) / 10
    chapters.append((0.0, "オープニング"))
    for i, Q in enumerate(Qs, 1):
        if (i - 1) in cta_qs and i >= 2:   # 5問目（超長尺は16・33問目）の答えのあと（ひと言のカードより前）に登録の呼びかけ
            add_cta()
        pic = load_pic(folder, i)
        key = f"break{i:02d}"
        if key in V:
            d = say(key, t)
            ln = d + 1.0
            br = P["breaks"][str(i)]
            ev.setdefault("break_at", []).append((t, ln))
            seq.append((TL.card_frame([(br["title"], 150, TH()["accent"]), (br["sub"], 72, TH()["accent2"])], "wink", V[key][2][0], 0, with_snow=False), ln)); t += ln
        think = Q["think"]
        chapters.append((t, f"{i}問目（この{Q['kind']}なーんだ？）"))
        ev["start"].append(t)
        d = say(f"q{i:02d}_intro", t + 0.3)     # 問の頭のピンポンが「○もんめ」の頭にかぶらないよう、声を0.3秒遅らせる（2026-12-15。BGMありで数が聞き取れない問があった）
        ln = d + 1.1
        ev.setdefault("intro_win", []).append((t, t + ln))
        seq.append((frame(i, n, Q, pic, "cover", 0, None, V[f"q{i:02d}_intro"][2][0]), ln)); t += ln
        ev["think"].append((t, t + think))
        for k in range(int(think / STEP)):
            tt = k * STEP
            seq.append((frame(i, n, Q, pic, "cover", k, think - int(tt), None, "think" if tt > 3 else "smile"), STEP))
        t += int(think / STEP) * STEP
        ev["solve_end"].append(t)
        d = say("ready", t)
        ln = max(1.6, d + 0.5)
        seq.append((frame(i, n, Q, pic, "ready", sub=V["ready"][2][0], face="smile"), ln)); t += ln
        for k in range(20):
            u = (k + 1) / 20
            u = u * u * (3 - 2 * u)
            seq.append((frame(i, n, Q, pic, "peel", L=2 * S * (1 - u), face="surprise"), 0.05))
        t += 1.0
        ev["pon"].append(t + 0.1)
        d = say(f"q{i:02d}_ans", t + 0.2)
        ln = 0.2 + d + 0.3 + 1.4
        seq.append((frame(i, n, Q, pic, "answer", sub=V[f"q{i:02d}_ans"][2][0], face="yay"), ln)); t += ln
        ev.setdefault("answer_end", []).append(t)       # 声の確かめ（scripts/transcribe_answers.py）が答えの区間を切り出す
    if n in cta_qs:                        # 問が5問以下の回は、最後の答えのあと
        add_cta()
    ev["end_at"] = t
    TL.ENDING_AT[0] = t
    e0, at, texts = t, t, []
    for j in range(len(TL.ending_lines(P))):
        d = say(f"end{j + 1}", at)
        texts.append((at, at + 0.3 + d + 0.3, V[f"end{j + 1}"][2][0]))
        at += 0.3 + d + 0.7
    # 最後の20秒は終了画面の標準（scripts/endscreen_template.py・knowledge/endscreen.md）。
    # 2026-12-01 CEO：「おつかれさまでした」の画面はなくし、最後の答えのあと、すぐ終了画面。エンディングの声は終了画面の上で流す（20秒以内）
    if at - e0 + 0.5 > ES.DURATION:
        raise SystemExit(f"エンディングの声が {at - e0:.1f} 秒（終了画面の20秒に収まらない）。problem.json の ending.lines を短くする")
    e_len = ES.DURATION
    en = P["ending"]
    e_n, es_k, es_im = int(e_len * 10), 0, {}
    for k in range(e_n):
        tt = k / 10
        cur = next((s for a, b, s in texts if a <= e0 + tt < b), None)
        if k >= es_k:          # 終了画面：季節の背景＋字幕は subtitle_zone の中だけ（枠と丸の中・こよみ先生の絵は出さない）
            if cur not in es_im:
                es_im[cur] = ES.frame(theme=TH(), subtitle=cur)
            seq.append((es_im[cur], 0.1))
            continue
        seq.append((TL.card_frame([(en["title"], 150, TH()["accent"]), (en["sub"], 80, TH()["ink"]), (en["note"], 64, TH()["accent2"])], "smile", cur, tt), 0.1))
    t += int(e_len * 10) / 10
    total = t
    lst = [f"file '{tmp / f'{k:05d}.jpg'}'\nduration {dt:.4f}\n" for k, dt in enumerate(seq.dts)]
    (tmp / "list.txt").write_text("".join(lst) + f"file '{tmp / f'{len(seq) - 1:05d}.jpg'}'\n", encoding="utf-8")
    TL.mix_audio(voices, ev, total, tmp / "mix.wav")
    T.readings_check("mlong", voices, folder)
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-f", "concat", "-safe", "0", "-i", str(tmp / "list.txt"), "-i", str(tmp / "mix.wav"),
                    "-map", "0:v", "-map", "1:a", "-vf", f"fps={FPS},format=yuv420p", "-c:v", "libx264", "-preset", "fast", "-crf", "20",
                    "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-t", f"{total:.2f}", "-movflags", "+faststart", str(folder / "video.mp4")], check=True)
    # 一覧画像：オープニング・1問目（出題・考える途中・わかったかな・答え）・エンディング
    k0 = int(o_len * 10)
    th1 = int(Qs[0]["think"] / STEP)
    shots = [seq[0][0], seq[k0][0], seq[k0 + 1 + th1 // 2][0], seq[k0 + 1 + th1][0], seq[k0 + th1 + 22][0], seq[-30][0]]
    F = Image.new("RGB", (3 * 640, 2 * 360))
    for k, im in enumerate(shots):
        F.paste(im.resize((640, 360)), ((k % 3) * 640, (k // 3) * 360))
    F.save(folder / "frames.jpg", quality=85)
    for p in tmp.iterdir():
        p.unlink()
    tmp.rmdir()
    ce = P.get("chapter_every")      # 超長尺：チャプターを ce 問ごとにまとめる（第1問〜第10問、…）
    if ce:
        starts = [c for c in chapters if c[1] != "オープニング"]
        chapters = [(0.0, f"オープニング・第1問〜第{min(ce, n)}問")] + [(starts[k][0], f"第{k + 1}問〜第{min(k + ce, n)}問") for k in range(ce, n, ce)]
    TL.ENDING_AT[0] = e0
    write_description(P, folder, chapters, total)
    make_thumbnail(P, folder)
    tl = {"total_sec": round(total, 1), "chapters": [[round(a, 1), b] for a, b in chapters],
          "ending_style": "2026-12-01", "ending_start": round(e0, 2),   # preflight ⑧
          "cta_at": cta_at[0][0], "cta_sec": cta_at[0][1], "cta_after_q": cta_after, "cta_style": C.STYLE}   # preflight ⑩（2026-12-13）
    if len(cta_at) > 1 or P.get("cta_after_qs"):
        tl["cta_ats"] = [[a, b] for a, b in cta_at]; tl["cta_after_qs"] = cta_qs
    if P.get("header_style"):
        tl["header_style"] = P["header_style"]
    tl["answer_at"] = [round(x, 2) for x in ev["solve_end"]]
    tl["answer_end"] = [round(x, 2) for x in ev["answer_end"]]
    tl["intro_win"] = [[round(a, 2), round(b, 2)] for a, b in ev["intro_win"]]
    tl["break_at"] = [[round(a, 2), round(b, 2)] for a, b in ev.get("break_at", [])]
    tl["open_sec"] = round(o_len, 2)
    (folder / "timeline.json").write_text(json.dumps(tl, ensure_ascii=False, indent=1), encoding="utf-8")
    return round(total, 1)


def write_description(P, folder, chapters, total):
    TL.write_description(P, folder, chapters, total)
    p = Path(folder) / "description.md"
    s = p.read_text(encoding="utf-8")
    s = s.replace("（文字の脳トレ 長尺）", "（虫めがねクイズ 長尺）").replace("scripts/text_long.py build", "scripts/mushi_long.py build")
    s = s.replace("再生リストは「文字の脳トレ｜毎日1分」（フォルダ名の _tlong_NNN で自動）", "再生リストは「虫めがねクイズ｜この○○なーんだ？」（フォルダ名の _mlong_NNN で自動）")
    s = s.replace("（問題の画面を2枚並べた）", "（黒い覆いを虫めがねでのぞく問題の画面を2枚並べた。答えは見せない）")
    p.write_text(s, encoding="utf-8")


def std_card(d, im, P, Q):
    """新しい標準（2026-11-30）のカード：左に黒い正方形を虫めがねでのぞいた所（答えの全体は見せない）、右に「この○○ なーんだ？」。"""
    Th = P["thumbnail"]
    i = P["questions"].index(Q) + 1
    x0, y0, x1, y1 = TL.CARD
    s2 = (y1 - y0) - 36
    pic = Image.open(pic_path(folder_of(P), i)).convert("RGB").resize((s2, s2), Image.LANCZOS)
    pos = Th.get("pos", [0.42, 0.42])
    sq = Image.new("RGB", (s2, s2), M.BLACK)
    r = Th.get("lens", 0.42) * s2 / 2
    cx, cy = pos[0] * s2, pos[1] * s2
    mask = Image.new("L", (s2, s2), 0)
    ImageDraw.Draw(mask).ellipse((cx - r, cy - r, cx + r, cy + r), fill=255)
    sq.paste(pic, (0, 0), mask)
    ox, oy = x0 + 70, y0 + 18
    im.paste(sq, (ox, oy))
    M.LENS_D = round(2 * r)
    M.magnifier(im, ox + cx, oy + cy)
    d = ImageDraw.Draw(im)
    tx = (ox + s2 + x1) / 2
    k = f"この{Q['kind']}"
    d.text((tx, (y0 + y1) / 2 - 62), k, font=TL.fB(96 if len(k) <= 4 else 80), fill=TL.INK, anchor="mm")
    d.text((tx, (y0 + y1) / 2 + 62), "なーんだ？", font=TL.fB(84), fill=TL.BOXRED, anchor="mm")
    return {"pic": pic_path(folder_of(P), i).name, "answer_hidden": True}


def folder_of(P):
    return P["_folder"]


def make_thumbnail(P, folder):
    """サムネの絵：黒い正方形を虫めがねでのぞいた所（答えの全体は見せない）。左右とも同じ絵で TL.TB_make に渡す。
    2026-11-30：problem.json の thumbnail に "hook" があれば新しい標準（白いカードに虫めがねの1問。TL.std_thumbnail）。"""
    Th = P["thumbnail"]
    if "hook" in Th:
        P["_folder"] = str(folder)
        TL.std_thumbnail(P, folder, card=std_card)
        return
    i = Th["q"]
    Q = P["questions"][i - 1]
    pw, ph, sc = 636, 550, 2
    im = Image.new("RGB", (pw * sc, ph * sc), TH()["bg"])
    s2 = 960
    pic = Image.open(pic_path(folder, i)).convert("RGB").resize((s2, s2), Image.LANCZOS)
    pos = Th.get("pos", [0.42, 0.42])
    sq = Image.new("RGB", (s2, s2), M.BLACK)
    r = Th.get("lens", 0.42) * s2 / 2
    cx, cy = pos[0] * s2, pos[1] * s2
    mask = Image.new("L", (s2, s2), 0)
    ImageDraw.Draw(mask).ellipse((cx - r, cy - r, cx + r, cy + r), fill=255)
    sq.paste(pic, (0, 0), mask)
    ox, oy = (pw * sc - s2) // 2, (ph * sc - s2) // 2
    im.paste(sq, (ox, oy))
    M.LENS_D = round(2 * r)
    M.magnifier(im, ox + cx, oy + cy)
    TL.TB_make(im.resize((pw, ph), Image.LANCZOS), P, folder)


if __name__ == "__main__":
    cmd, folder = sys.argv[1], sys.argv[2]
    WORK.mkdir(parents=True, exist_ok=True)
    if cmd == "check":
        sys.exit(0 if check(folder) else 1)
    elif cmd == "pics":
        pictures(folder, int(sys.argv[3]) if len(sys.argv) > 3 else None)
    elif cmd == "sheet":
        sheet(folder, load(folder))
    elif cmd == "thumb":
        make_thumbnail(load(folder), folder)
    elif cmd == "build":
        print("長さ", build(folder), "秒")
