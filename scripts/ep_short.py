"""ショート動画（knowledge/shorts.md 2026-11-08 CEO決定）。長尺の1問を、縦1080×1920に作り直す。追加の画像費用はゼロ。
make_episode.py の short（作る）・short-check（数値チェック）・short-upload（非公開アップロード）から呼ぶ。

画面（上から）：
  上の帯（0〜200px）  … 「3つ見つけられる？」と問題の情報。セリフがある間は字幕に替わる。帯の下に残り時間のバー
  上の絵（205〜1015）  … 元の絵（a）720×810
  下の絵（1025〜1835）… 違いのある絵（b）720×810
  左右に180pxずつのすき間を空ける（ショートの画面の右側のボタンが絵にかからないように）
流れ（plan.json の short で変えられる）：
  0秒から出題（冒頭で声の問いかけ）→ solve 秒で時間切れ →「答えです」→ 赤丸を1つずつ（上下の絵の両方）→ 長尺への案内（こよみ先生が小さく登場）
成果物：<回>/short/video.mp4（git管理外）・timeline.json・description.md、作業：<作業>/short/
"""
import sys as _sys, pathlib as _pl; _sys.path.insert(0, str(_pl.Path(__file__).resolve().parent))
from koyomi_paths import WORK_ROOT   # 作業ファイルの置き場所（2026-12-20）
import json, math, os, subprocess, sys, wave
from functools import lru_cache
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFont
sys.path.insert(0, str(Path(__file__).parent))
from episode_plan import plan

W, H, FPS = 1080, 1920, 30
BG = (246, 236, 216)        # 季節の背景（apply_season が season_theme.json の bg に入れ替える。2026-11-24 夜 CEO厳守：ショートも長尺と同じ季節の見た目）
FRAME = (255, 250, 238)     # 絵の枠（季節の panel）
INK = (59, 47, 37)
RED = (220, 30, 30)
# 画面の作り（shorts.md「ショートの画面の作り（2026-11-18 夜 CEO決定・最新）」）：初期の形（第1回の台所）に戻す。
# 画面は絵だけ（上の文字の帯・こよみ先生・アイコンなし）。絵は2枚を上下に、画面に収まる範囲でいっぱい、左右中央。
# 最初と最後だけ、画面全体に半透明の暗い幕をかけ、ど真ん中に大きな文字。文字は左右36px・上120pxにかからない。
EDGE_X, TOP_UI = 36, 120
PH = H // 2                  # 8:9 の絵を上下2枚で高さいっぱい（960）
PW = PH * 8 // 9             # 853
PX = (W - PW) // 2
YS = {"a": 0, "b": PH}
CROP = None
VEIL_ALPHA = int(255 * 0.55)  # 暗い幕の不透明度（50〜60%）
INTRO_VEIL = 3.6              # 最初の幕を出す秒（数秒で消す）
HOOK = "1分で脳トレ"          # 最初の幕の訴求の一言（読み上げない）
TEXT_MAXW = 800               # 幕の上の文字の幅の上限（中央 x140〜940。右のいいね等のボタンにかからない）
LEVEL_COLOR = {"やさしい": (70, 140, 190), "初級": (96, 150, 90), "中級": (214, 128, 48), "上級": (176, 62, 52)}
SR = 48000

DEFAULT = {"solve": 25.0, "intro_at": 0.3, "answer_gap": 3.2, "end_len": 8.0,
           "intro": "上と下の絵で、違いが3つあります。見つけられますか。",
           # 2026-11-18 CEO指示（shorts.md）：どこを押すか具体的に言い、矢印で関連動画のリンクの位置を示す
           "end": "続きは長い動画で。左下をクリックして、挑戦してみてくださいね。",
           "end_title": "続きは 長い動画で", "end_sub": "左下を クリック！"}
TEXT_CX = W / 2
LINK_XY = (190, 1760)      # 関連動画のリンク（左下、y 約1700〜1800）。矢印の先


# 1本の長尺から、ショートを複数作る（2026-11-14 CEO決定：1日2本・14:00と18:00）。
# plan.json の "shorts": [{...1本目...}, {...2本目...}]（なければ "short"）。1本目は <回>/short/、2本目は <回>/short2/
SUB = "short"
VARIANT = 1


# 冒頭テスト①（2026-12-20 CEO承認）：環境変数 KOYOMI_INTRO=B で冒頭だけB（最初から2枚の絵＋「3つ見つけたら天才！」、声「3つ、見つけられますか？」。one_short.py --variant B と同じ）。
# KOYOMI_OUT=<フォルダ> で、書き出し先を <回>/short の代わりにそのフォルダにする（今のAの動画を上書きしない）。長さ・問題・最後・BGMは変えない。
INTRO_B = ("3つ、見つけられますか？", "3つ、見つけられますか？")   # (声の字幕, 画面の字幕)
INTRO_B_VOICE = "みっつ、みつけられますか。"          # one_short.py の INTRO_B と同じ読み


def is_b():
    return os.environ.get("KOYOMI_INTRO", "A") == "B"


def outdir(ep):
    return Path(os.environ["KOYOMI_OUT"]) if os.environ.get("KOYOMI_OUT") else Path(ep) / SUB


def apply_season():
    """間違い探しのショートの背景（左右のすき間）と絵の枠を、その長尺と同じ季節の色にする。
    季節の決め方：環境変数 KOYOMI_THEME > plan.json の theme > plan.json の season > 「冬」（winter_A）。"""
    global BG, FRAME
    from season_pick import pick
    p = plan()
    name, t = pick(p.get("season"), p.get("theme"))
    BG, FRAME = t["bg"], t["panel"]
    return name


def use(n):
    global SUB, VARIANT
    VARIANT = int(n)
    SUB = "short" if VARIANT <= 1 else f"short{VARIANT}"


def cfg():
    c = dict(DEFAULT)
    c.update(plan().get("short", {}))
    sh = plan().get("shorts")
    if sh:
        c.update(sh[VARIANT - 1])
    if is_b():
        c["intro"] = INTRO_B[1]
    if os.environ.get("KOYOMI_NO_TAP") == "1":   # 「2回タップ」の声が入る前（2026-11-25 より前）に作った今の動画と同じにする（B の作り直し用）
        c["tap"] = False
    return c


TAP_TEXT = "わかったら、画面を2回タップしてね。"
TAP_VOICE = "わかったら、がめんを、にかいタップしてね。"
TAP_DUR = 2.7                  # 声の長さの見込み（声を作る前に開始秒を決めるため）


def tap_at(solve, c=None):
    """「2回タップ」の声を始める秒。考える時間の残りが約10秒のとき（短いときは真ん中）。残り5〜1秒のカウント音（ピッ）にかからないよう、残り5.5秒より前に終える。
    考える時間は、最初の幕が消える頃（約4秒）から solve まで。plan.json の short に "tap_at" があればその秒。"""
    if c and c.get("tap_at") is not None:
        return c["tap_at"]
    start = 4.0
    think = solve - start
    off = think - 10 if think >= 14 else think / 2
    return round(start + max(0.5, min(off, think - 5.5 - TAP_DUR) - 2.0), 2)   # 2026-11-25 CEO：2秒早く（text_shorts.TAP_EARLY と同じ）


def lines(ep):
    """ショートのセリフ：(id, 開始秒, 字幕, 声に渡す文)。答えのセリフは長尺と同じ文を使う。"""
    import ep_timeline as T
    c = cfg()
    q = c["question"]
    Q = {x["q"]: x for x in plan()["questions"]}[q]
    L = [("s_intro", c["intro_at"], c["intro"])]
    a0 = c["solve"]
    if c.get("tap", True):      # 2026-11-25 CEO：「わかったら、画面を2回タップしてね」は出題中（残り約10秒）に。plan.json の short に "tap": false で外せる
        L.append(("s_tap", tap_at(a0, c), TAP_TEXT))
    L.append(("s_ans0", a0, Q.get("answers_intro", "答えです。")))
    for i, d in enumerate(Q["diffs"]):
        L.append((f"s_ans{i + 1}", a0 + 1.6 + c["answer_gap"] * i + c.get("ans_delay", {}).get(str(i + 1), 0), d.get("short_line", d["line"])))   # ショートだけ短くしたいとき（長尺はそのまま）
    end_at = a0 + 1.6 + c["answer_gap"] * len(Q["diffs"]) + 0.4
    L.append(("s_end", end_at + 0.4, c["end"]))
    total = round(end_at + c["end_len"], 1)
    out = [(lid, t, s, TAP_VOICE if lid == "s_tap" else INTRO_B_VOICE if (lid == "s_intro" and is_b()) else T.to_voice(lid, s)) for lid, t, s in L]
    fix = json.loads(os.environ.get("KOYOMI_LINEFIX", "{}"))   # {"s_ans2": ["声に渡す文", "字幕"]}：聞き違い・読み間違いの行だけ言い方を変える（B の取り直し。2026-12-20 監査 G-2）
    if fix:
        out = [(lid, t, fix[lid][1], fix[lid][0]) if lid in fix else (lid, t, s, vt) for lid, t, s, vt in out]
    left = [(lid, "".join(T.KANJI.findall(vt))) for lid, t, s, vt in out if T.KANJI.search(vt)]
    if left:   # 読み間違いゼロ（2026-11-15）：声に渡す文に漢字を残さない
        raise SystemExit(f"ショートの声に渡す文に漢字が残っている：{left}（plan.json の readings に読みを足す）")
    return out, end_at, total


# ---------- 声 ----------
def plan_regen(ep, work, force=()):
    """作り直しになる行（声は作らない）。(作り直す行, 全部の行)。force の行は必ず作り直す。"""
    vd = Path(work) / SUB
    vj = vd / "voice.json"
    old = {v["id"]: v for v in json.loads(vj.read_text(encoding="utf-8"))} if vj.exists() else {}
    L, _, _ = lines(ep)
    regen = [lid for lid, t0, sub, vt in L
             if lid in force or not ((vd / f"voice_{lid}.wav").exists() and old.get(lid, {}).get("voice_text") == vt)]
    return regen, [x[0] for x in L]


def voice(ep, work, force=(), allow_full=False):
    """force：必ず作り直す行。KOYOMI_ONLY_LINES か force にある行以外が作り直しになりそうなら、1行も作らずに止める（ep_voice.guard）。"""
    import ep_voice as V
    vd = Path(work) / SUB; vd.mkdir(parents=True, exist_ok=True)
    regen, allv = plan_regen(ep, work, force)
    V.guard(f"ショートの声 {vd}", regen, allv, explicit=force, finished=(outdir(ep) / "video.mp4").exists(), allow_full=allow_full)
    vj = vd / "voice.json"
    old = {v["id"]: v for v in json.loads(vj.read_text(encoding="utf-8"))} if vj.exists() else {}
    L, end_at, total = lines(ep)
    res = []
    for i, (lid, t0, sub, vt) in enumerate(L):
        wav = vd / f"voice_{lid}.wav"
        if lid not in force and wav.exists() and old.get(lid, {}).get("voice_text") == vt:
            dur = old[lid]["dur"]
        else:
            dur = V.tts_line(vt, wav)
            import datetime
            with open(vd / "usage.jsonl", "a", encoding="utf-8") as f:   # 声の費用の記録（cost.md 用）
                f.write(json.dumps({"time": datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds"),
                                    "id": lid, "chars": len(vt)}, ensure_ascii=False) + "\n")
        nxt = L[i + 1][1] if i + 1 < len(L) else total
        if lid == "s_intro":
            nxt = cfg()["solve"]
        res.append({"id": lid, "start": t0, "dur": round(dur, 2), "slot": round(nxt - t0, 2), "fits": t0 + dur + (0.25 if lid.startswith("s_ans") and lid != "s_ans0" else 0) <= nxt,   # 答えの行は次の行との間を0.4秒以上あける（dur には後ろの無音0.15秒が入るので、0.25秒の余裕で実際の間が0.4秒）（監査 G-1、2026-12-20）
                    
                    "subtitle": sub, "voice_text": vt})
    vj.write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    return res


# ---------- 音 ----------
VOICE_RMS_DB = -16.0   # セリフごとにそろえる声の大きさ（話している所の平均）


def voice_stats(work):
    """声のファイルごとの、割れ（最大振幅に近いサンプル数）と大きさ。第1回ショートで1セリフだけ割れて大きかった反省（2026-11-08）。"""
    import ep_audio as A
    vd = Path(work) / SUB
    out = {}
    for v in json.loads((vd / "voice.json").read_text(encoding="utf-8")):
        x = A.read_wav(vd / f"voice_{v['id']}.wav")
        sp = x[np.abs(x) > 0.01]
        out[v["id"]] = {"clipped": int((np.abs(x) >= 0.976).sum()), "rms_db": round(float(20 * np.log10(np.sqrt(np.mean(sp ** 2)) + 1e-12)), 1)}
    return out


def remux(ep, work):
    """絵はそのままで、音だけを作り直した mix.wav に入れ替える（動画の映像は再エンコードしない）。"""
    out = outdir(ep)
    tmp = out / "video_newaudio.mp4"
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(out / "video.mp4"), "-i", str(Path(work) / SUB / "mix.wav"),
                    "-map", "0:v", "-map", "1:a", "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-ar", "48000",
                    "-movflags", "+faststart", "-shortest", str(tmp)], check=True)
    tmp.replace(out / "video.mp4")
    return out / "video.mp4"


def audio(ep, work):
    import ep_audio as A
    vd = Path(work) / SUB
    vs = json.loads((vd / "voice.json").read_text(encoding="utf-8"))
    _, end_at, total = lines(ep)
    n = int(total * SR)
    tt = np.arange(n) / SR
    def put(track, x, at):
        s = int(at * SR); e = min(n, s + len(x)); track[s:e] += x[:e - s]
    vo = np.zeros(n)
    for v in vs:
        x = A.read_wav(vd / f"voice_{v['id']}.wav")
        x = x * (10 ** (VOICE_RMS_DB / 20) / (np.sqrt(np.mean(x[np.abs(x) > 0.01] ** 2)) + 1e-9))   # セリフごとに声の大きさをそろえる
        put(vo, np.clip(x, -0.9, 0.9), v["start"])
    vo *= 0.6 / max(np.abs(vo).max(), 1e-9)
    sfx = np.zeros(n)
    c = cfg()
    put(sfx, A.chime((79, 84, 88), 0.18), 0.0)
    for k in range(5):                                  # 残り5秒〜1秒
        put(sfx, A.tick(), c["solve"] - 5 + k)
    put(sfx, A.chime((84, 79), 0.25), c["solve"])
    for v in vs:
        if v["id"].startswith("s_ans") and v["id"] != "s_ans0":
            put(sfx, A.pon(), v["start"])
    put(sfx, A.chime((84, 88), 0.25, 0.16), end_at)
    music = A.bgm()[:n]
    from scipy.ndimage import uniform_filter1d   # np.convolve の移動平均は遅い（2026-11-22）。同じ移動平均を速く計算する
    act = uniform_filter1d((np.abs(vo) > 0.01).astype(float), int(0.3 * SR), mode="constant") > 0.02
    duck = uniform_filter1d(np.where(act, 0.45, 1.0), int(0.15 * SR), mode="nearest")
    gain = np.where(tt < c["solve"], 0.7, 1.0)
    fade = np.clip(np.minimum(tt / 0.3, (total - tt) / 1.5), 0, 1)
    mix = vo + sfx + music * gain * duck * fade
    mix *= min(1.0, 0.95 / np.abs(mix).max())
    st = np.repeat((mix * 32767).astype(np.int16)[:, None], 2, axis=1)
    with wave.open(str(vd / "mix.wav"), "wb") as w:
        w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR); w.writeframes(st.tobytes())


# ---------- 画面 ----------
CTX = {}


@lru_cache(maxsize=64)
def font(size):
    return ImageFont.truetype(CTX["font"], size)


def setup(ep, work, fontp):
    CTX.update(ep=Path(ep), work=Path(work), font=str(fontp), drawn=[])
    c = cfg()
    q = c["question"]
    ans = {Q["q"]: Q for Q in json.loads((Path(ep) / "answers.json").read_text(encoding="utf-8"))["questions"]}[q]
    CTX["Q"] = ans
    CTX["voice"] = json.loads((Path(work) / SUB / "voice.json").read_text(encoding="utf-8"))
    CTX["lines"], CTX["end_at"], CTX["total"] = lines(ep)
    global CROP
    CROP = tuple(ans["content_px"])      # 絵は切り抜かずに全体を出す
    pics = {}
    for side in "ab":
        im = Image.open(Path(ep) / f"q{q}_{side}.png").convert("RGB").crop(CROP)
        pics[side] = im.resize((PW, PH), Image.LANCZOS)
    apply_season()
    base = Image.new("RGB", (W, H), BG)
    for side, y in YS.items():
        base.paste(pics[side], (PX, y))
        ImageDraw.Draw(base).rectangle((PX - 4, y - 4, PX + PW + 3, y + PH + 3), outline=FRAME, width=4)
    CTX["base"] = base
    # 幕の上の大きな文字は太い角ゴシック（Noto Sans JP Black）。CEOが「とても読みやすい」と評価した第8回・第9回のショートと同じ。
    # （サムネは 2026-11-18 夜から Zen Maru Gothic Bold。ショートの書体は変えていない）
    nb = WORK_ROOT / "fonts/package/900Black/NotoSansJP_900Black.ttf"
    if not nb.exists():
        subprocess.run(["npm", "pack", "--silent", "@expo-google-fonts/noto-sans-jp@0.4.4"], cwd=nb.parents[2], stdout=subprocess.DEVNULL)
        for t_ in nb.parents[2].glob("noto*.tgz"):
            subprocess.run(["tar", "xzf", t_.name], cwd=nb.parents[2])
    CTX["bold"] = str(nb)


def circle_box(a, side):
    """answers.json の画面座標（960×1080の絵の上）を、ショートの絵（切り抜いて PW×PH にした物）の上の座標にする。"""
    cx0, cy0, cx1, cy1 = CTX["Q"]["content_px"]
    s_ = 960 / (cx1 - cx0)
    k = PW / (CROP[2] - CROP[0])
    x0, y0, x1, y1 = a[f"circle_{side}_screen"]
    f = lambda v, o, c0: (v / s_ + c0 - o) * k
    return (PX + f(x0, CROP[0], cx0), YS[side] + f(y0, CROP[1], cy0), PX + f(x1, CROP[0], cx0), YS[side] + f(y1, CROP[1], cy0))


def wrap2(s, maxc):
    """2行までに分ける。句読点の後ろを優先し、なければ助詞の後ろ。行の頭に句読点が来ないようにする。"""
    if len(s) <= maxc:
        return [s]
    for marks in ("。", "、", "がはをにのとで"):
        best = None
        for k in range(1, len(s)):
            if s[k - 1] in marks and s[k] not in "、。" and len(s[:k]) <= maxc and len(s[k:]) <= maxc:
                sc = abs(len(s[:k]) - len(s[k:]))
                if best is None or sc < best[0]:
                    best = (sc, [s[:k], s[k:]])
        if best:
            return best[1]
    return [s[:maxc], s[maxc:]]


def current_sub(t):
    for v in CTX["voice"]:
        end = v["start"] + v["dur"] + 0.5
        if v["start"] <= t < min(end, v["start"] + v["slot"]):
            return v["subtitle"]
    return None


def bold(size):
    return ImageFont.truetype(CTX["bold"], size)


def veil(im, lines, alpha, arrow_t=None, ys=None):
    """画面全体に半透明の暗い幕をかけ、ど真ん中に大きな文字を出す。lines = [(文字, 大きさ, 色), ...]。"""
    layer = Image.new("RGBA", (W, H), (0, 0, 0, int(VEIL_ALPHA * alpha)))
    ld = ImageDraw.Draw(layer)
    a = int(255 * alpha)
    hs = [sz for _, sz, _ in lines]
    total = sum(hs) + 40 * (len(lines) - 1)
    y = H / 2 - total / 2
    for li, (s_, sz, colr) in enumerate(lines):
        f = bold(sz)
        while ld.textlength(s_, font=f) > TEXT_MAXW:      # 左右36pxと、右のボタン（x900〜）にかからないように
            sz -= 4; f = bold(sz)
        cy = ys[li] if ys else y + sz / 2      # ys：行ごとの中心の高さを指定（冒頭A/Bでテーマの行の位置をそろえる。2026-12-21）
        ld.text((W / 2, cy), s_, font=f, fill=colr + (a,), anchor="mm", stroke_width=6, stroke_fill=(0, 0, 0, a))
        CTX.setdefault("drawn", []).append(("文字:" + s_, ld.textbbox((W / 2, cy), s_, font=f, anchor="mm", stroke_width=6)))
        y += sz + 40
    im = Image.alpha_composite(im.convert("RGBA"), layer)
    if arrow_t is not None and alpha > 0.9:   # 左下の関連動画のリンクを指す矢印（ゆっくり動かして目を引く）
        d2 = ImageDraw.Draw(im)
        wig = 14 * math.sin(2 * math.pi * arrow_t / 1.0)
        tx, ty = LINK_XY[0] + 50 + wig * 0.7, LINK_XY[1] - 40 + wig * 0.7
        sx, sy = 560, 1280
        ang = math.atan2(ty - sy, tx - sx)
        hx, hy = tx - 90 * math.cos(ang), ty - 90 * math.sin(ang)
        px, py = -math.sin(ang), math.cos(ang)
        for wdt, col in ((46, (255, 255, 255)), (30, (230, 60, 30))):
            d2.line((sx, sy, hx, hy), fill=col, width=wdt)
            e = wdt / 30
            d2.polygon([(tx + 8 * (e - 1) * math.cos(ang), ty + 8 * (e - 1) * math.sin(ang)),
                        (hx + 54 * e * px, hy + 54 * e * py), (hx - 54 * e * px, hy - 54 * e * py)], fill=col)
    return im.convert("RGB")


def render(t):
    c = cfg()
    Q = CTX["Q"]
    im = CTX["base"].copy()
    d = ImageDraw.Draw(im)
    # 答え合わせ（上下の絵の両方に赤丸、番号札）
    shown = [i for i, v in enumerate(v for v in CTX["voice"] if v["id"].startswith("s_ans") and v["id"] != "s_ans0")
             if t >= [v for v in CTX["voice"] if v["id"] == f"s_ans{i + 1}"][0]["start"]]
    for i in shown:
        a = Q["answers"][i]
        for side in "ab":
            x0, y0, x1, y1 = circle_box(a, side)
            d.ellipse((x0 - 10, y0 - 10, x1 + 10, y1 + 10), outline=(255, 255, 255), width=12)
            d.ellipse((x0 - 7, y0 - 7, x1 + 7, y1 + 7), outline=RED, width=8)
    for i in shown:
        a = Q["answers"][i]
        for side in "ab":
            x0, y0, x1, y1 = circle_box(a, side)
            bx, by = min(max(x1 + 4, PX + 26), PX + PW - 26), min(max(y0 - 4, YS[side] + 26), YS[side] + PH - 26)
            d.ellipse((bx - 26, by - 26, bx + 26, by + 26), fill=RED, outline=(255, 255, 255), width=3)
            d.text((bx, by + 1), str(i + 1), font=font(34), fill=(255, 255, 255), anchor="mm")
    # 最初：暗い幕と、ど真ん中の大きな文字（数秒で消す）
    if t < INTRO_VEIL and is_b():
        k = 1.0 if t < INTRO_VEIL - 0.5 else max(0.0, (INTRO_VEIL - t) / 0.5)
        im = veil(im, [("3つ見つけたら", 130, (255, 255, 255)), ("天才！", 170, (255, 214, 0))], k)
    elif t < INTRO_VEIL:
        k = 1.0 if t < INTRO_VEIL - 0.5 else max(0.0, (INTRO_VEIL - t) / 0.5)
        im = veil(im, [("違いは3つ", 170, (255, 214, 0)), ("見つけられますか？", 104, (255, 255, 255)),
                       (c.get("hook", HOOK), 110, (255, 160, 120))], k)   # 訴求の一言は1.3倍（2026-11-18 CEO：1.2〜1.5倍に）
    # 最後：暗い幕の上に「続きは長い動画で」「左下をクリック」と、左下を指す矢印
    e0 = CTX["end_at"]
    if t >= e0:
        k = min(1.0, (t - e0) / 0.5)
        stages = c.get("end_veil")   # 段階で文字を替える（2026-11-22 第13回：コメントの呼びかけ→左下をクリック）。[{"at": 秒, "lines": [[文字, 大きさ, [r,g,b]], ...], "arrow": bool}]
        if stages:
            st = [x for x in stages if t - e0 >= x["at"]][-1]
            k2 = k if st is stages[0] else min(1.0, (t - e0 - st["at"]) / 0.3)
            im = veil(im, [(a, b, tuple(col)) for a, b, col in st["lines"]], max(k2, 0.95 if st is not stages[0] else k2),
                      arrow_t=(t - e0) if st.get("arrow") else None)
        else:
            im = veil(im, [("続きは長い動画で", 116, (255, 255, 255)), ("左下をクリック", 128, (255, 214, 0))], k, arrow_t=t - e0)
    return im


def video(ep, work, fontp):
    setup(ep, work, fontp)
    out = outdir(ep); out.mkdir(parents=True, exist_ok=True)
    total = CTX["total"]
    tmp = Path(work) / SUB / "video_noaudio.mp4"
    cmd = ["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS),
           "-i", "-", "-c:v", "libx264", "-preset", "medium", "-crf", "20", "-tune", "animation", "-pix_fmt", "yuv420p", str(tmp)]
    p = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    for i in range(int(total * FPS)):
        p.stdin.write(render(i / FPS).tobytes())
    p.stdin.close(); assert p.wait() == 0
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(tmp), "-i", str(Path(work) / SUB / "mix.wav"),
                    "-map", "0:v", "-map", "1:a", "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-ar", "48000",
                    "-movflags", "+faststart", "-shortest", str(out / "video.mp4")], check=True)
    tmp.unlink()
    (out / "timeline.json").write_text(json.dumps({
        "size": [W, H], "fps": FPS, "total_sec": total, "question": cfg()["question"], "solve_sec": cfg()["solve"],
        "end_card_at": CTX["end_at"], "pictures": {"a": [PX, YS["a"], PX + PW, YS["a"] + PH], "b": [PX, YS["b"], PX + PW, YS["b"] + PH]},
        "lines": CTX["voice"], "opening": cfg().get("opening", "A")}, ensure_ascii=False, indent=1), encoding="utf-8")
    return out / "video.mp4"


def contact_sheet(ep, work, fontp, path):
    """目で見る確認用：冒頭・出題中・残り3秒・答え合わせ・案内の5枚を縮小して1枚に。"""
    setup(ep, work, fontp)
    c = cfg()
    ts = [0.5, 12.0, c["solve"] - 2.5, CTX["end_at"] - 0.3, CTX["total"] - 1.0]
    sheet = Image.new("RGB", (5 * 360 + 40, 640 + 50), (255, 255, 255))
    d = ImageDraw.Draw(sheet)
    for i, t in enumerate(ts):
        sheet.paste(render(t).resize((360, 640), Image.LANCZOS), (i * 370, 40))
        d.text((i * 370 + 4, 4), f"{t:.1f}s", font=font(30), fill=(0, 0, 0))
    sheet.save(path)
    return path


PHONE_W, PHONE_H = 1125, 2436       # CEOの iPhone 実機スクショの大きさ（19.5:9）
PHONE_K = PHONE_W / (W - 2 * EDGE_X)  # 動画は高さいっぱい（×約1.116）に拡大され、左右が約36pxずつ切れる
UI_OVERLAY = Path(__file__).resolve().parent.parent / "departments/production/reference/iphone_ui_overlay.png"


def phone_mock(frame):
    """動画の1コマを iPhone の画面に置き、実機スクショの画面の部品（時刻・右のボタン・下のチャンネル名とタイトル）を重ねる。"""
    ph = Image.new("RGB", (PHONE_W, PHONE_H), (0, 0, 0))
    fr = frame.resize((round(W * PHONE_K), round(H * PHONE_K)), Image.LANCZOS)
    ph.paste(fr, (-round(EDGE_X * PHONE_K), 0))
    if UI_OVERLAY.exists():
        ui = Image.open(UI_OVERLAY).convert("RGBA")
        ph = Image.alpha_composite(ph.convert("RGBA"), ui).convert("RGB")
    return ph


def safe_check(ep, work, fontp=None):
    """画面の作りの判定（shorts.md「2026-11-18 夜 CEO決定・最新」）：幕の上の文字が左右36px・上120pxにかからないこと。
    確認画像（実機の画面の部品を重ねたもの）：<回>/<short>/phone_intro.png（最初の幕）・phone_question.png（出題中）・phone_end.png（最後）。"""
    if "base" not in CTX:
        setup(ep, work, fontp or CTX.get("font"))
    CTX["drawn"] = []
    c = cfg()
    ti, tq, te = 1.5, c["solve"] - 6, CTX["total"] - 0.5
    frames = {t: render(t) for t in (ti, tq, te)}
    problems, seen = [], set()
    for name, (x0, y0, x1, y1) in CTX["drawn"]:
        bad = []
        if x0 < EDGE_X or x1 > W - EDGE_X:
            bad.append("左右の端（36px）")
        if y0 < TOP_UI:
            bad.append("上の時刻の帯（120px）")
        if bad and name not in seen:
            seen.add(name)
            problems.append(f"{name} が{'・'.join(bad)}にかかる（{x0:.0f},{y0:.0f}〜{x1:.0f},{y1:.0f}）")
    out = outdir(ep)
    out.mkdir(parents=True, exist_ok=True)
    for t, nm in ((ti, "phone_intro.png"), (tq, "phone_question.png"), (te, "phone_end.png")):
        phone_mock(frames[t]).save(out / nm)
    return problems, out / "phone_question.png"


def check(ep, work):
    """数値チェック：大きさ・長さ（15〜45秒）・声が枠に収まるか・画面の作り（safe_check：文字とこよみ先生が端と時刻の帯にかからない、絵が中央）。"""
    out = outdir(ep)
    problems = []
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration:stream=codec_type,width,height", "-of", "json",
                        str(out / "video.mp4")], capture_output=True, text=True, check=True)
    pr = json.loads(r.stdout)
    v = next(s for s in pr["streams"] if s["codec_type"] == "video")
    dur = float(pr["format"]["duration"])
    if (v["width"], v["height"]) != (W, H):
        problems.append(f"大きさが {v['width']}×{v['height']}")
    if not 15 <= dur <= 45:
        problems.append(f"長さ {dur:.1f}秒 が15〜45秒の外")
    vs = json.loads((Path(work) / SUB / "voice.json").read_text(encoding="utf-8"))
    over = [x["id"] for x in vs if not x["fits"]]
    if over:
        problems.append(f"声が枠に収まらない：{over}")
    st = voice_stats(work)
    clipped = [k for k, v in st.items() if v["clipped"] > 0]
    if clipped:
        problems.append(f"声が割れている（元の声のファイル）：{clipped}")
    lv = [v["rms_db"] for v in st.values()]
    if max(lv) - min(lv) > 6:
        problems.append(f"セリフごとの声の大きさの差が6dBを超える（元の声のファイル）：{st}")
    tl = json.loads((out / "timeline.json").read_text(encoding="utf-8"))
    sp, simg = safe_check(ep, work)
    problems += sp
    res = {"voice": st, "duration": round(dur, 2), "size": [v["width"], v["height"]], "question": tl["question"], "problems": problems,
           "safe_check_image": str(simg)}
    (out / "check.json").write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    return res


def description(ep):
    """<回>/short/description.md を書く（長尺のタイトル・URLは <回>/upload.json から）。タイトル・説明欄は youtube_upload が読む。"""
    c = cfg()
    up = json.loads((Path(ep) / "upload.json").read_text(encoding="utf-8"))
    Q = {x["q"]: x for x in plan()["questions"]}[c["question"]]
    star = plan().get("topics", [Q["scene"]])[0]
    title = c.get("title") or f"シニアの間違い探し｜{star}の1問（{Q['scene']}） #間違い探し #脳トレ #シニア"    # 題名は plan で回ごとに変える（2026-12-27）。同じ言葉を2回使わない（2026-11-14 監査）    # shorts.md 2026-11-14
    lv = "やさしい1問" if Q["level"] == "やさしい" else f"{Q['level']}の1問"
    desc = (f"上と下の絵で、違いを3つ探してください。{lv}です。\n\n"
            f"続きの問題は長い動画で（全{len(plan()['questions'])}問）\n{up['title']}\n{up['url']}\n\n"
            "こよみ先生のまいにち脳トレ：毎日朝7時半に新しい問題をお届けします。\n\n"
            "【クレジット】\n音声：Fish Audio\n\n"
            "#Shorts #間違い探し #脳トレ #頭の体操")
    tags = "脳トレ, 間違い探し, 頭の体操, 秋の間違い探し, シニア 脳トレ, ショート, こよみ先生"
    md = (f"# {plan()['episode']} ショート{VARIANT} 投稿用メタデータ（第{c['question']}問 {Q['scene']}）\n\n- 長尺：{up['url']}（関連動画はCEOがStudioで設定する。APIでは設定できない）\n\n"
          f"## タイトル\n```\n{title}\n```\n\n## 説明欄\n```\n{desc}\n```\n\n## タグ\n```\n{tags}\n```\n")
    (outdir(ep) / "description.md").write_text(md, encoding="utf-8")
