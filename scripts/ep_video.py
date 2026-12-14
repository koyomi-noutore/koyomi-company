"""動画を組み立てる（make_episode.py から呼ぶ）。PILでフレームを描き、ffmpeg（libx264）にパイプで渡す。4つに分けて並列に描き、最後につなぐ。
画面のつくり（knowledge/concept.md 2026-11-06）：
  - 出題中・答え合わせ中は、左右の絵（各960×1080）で画面いっぱい。上の端に細い帯（約5%）、セリフがある間だけ下の端に字幕。
    この間、こよみ先生の絵は出さない（声だけ）。
  - こよみ先生（6表情・ゆらゆら・まばたき）は、オープニング・うんちく・エンディングだけに出す（ルール説明にも出さない）。
画面の文字（オープニングの題・うんちくの画面・称号）は plan.json の screens から読む。
答え合わせの赤丸・ヒントの位置は answers.json（= plan.json の diffs）から計算する。
動画の最後の20秒は終了画面の標準（scripts/endscreen_template.py・knowledge/endscreen.md。2026-11-30 CEO）。字幕は subtitle_zone の中だけ。
"""
import json, math, subprocess, sys
from functools import lru_cache
from multiprocessing import Pool
from pathlib import Path
from PIL import Image, ImageChops, ImageDraw, ImageFont, ImageFilter
sys.path.insert(0, str(Path(__file__).parent))
import ep_timeline as T
from episode_plan import plan

W, H, FPS = 1920, 1080, 30
BG = (246, 236, 216)
INK = (59, 47, 37)
# 季節の見た目（scripts/season_theme.json）。setup() が plan.json の theme／season か環境変数 KOYOMI_THEME から選んで、下の色を入れ替える。
# 既定（秋）は、これまでの間違い探しの色そのまま。
BG2 = (250, 240, 222)       # うんちく・登録のお願いの背景
PANEL = (255, 250, 238)     # 札・枠の中・文字のふち取り
ACCENT = (180, 70, 40)
ACCENT2 = (150, 90, 50)
MUTED = (110, 84, 60)
EDGE = (180, 140, 100)
EDGE2 = (150, 115, 80)
DARK = (52, 40, 30)         # 上の帯・字幕の箱
TRACK = (225, 212, 188)     # 残り時間の溝
PARTICLES = {"kind": "leaf", "colors": [[214, 80, 50], [232, 176, 48], [200, 110, 40]],
             "ending_colors": [[214, 80, 50], [232, 176, 48], [96, 150, 90], [90, 120, 200]]}
THEME_NAME = "秋"
REMAP = {}                  # plan.json に直接書かれた秋の色 → 今のテーマの色（完全に同じ値のときだけ置き換える）
THEME_FILE = Path(__file__).parent / "season_theme.json"


def theme_name():
    """環境変数 KOYOMI_THEME > plan.json の theme > plan.json の season の標準 > 秋。"""
    import os
    cfg = json.loads(THEME_FILE.read_text(encoding="utf-8"))
    p = plan()
    name = os.environ.get("KOYOMI_THEME") or p.get("theme") or cfg["season_default"].get(p.get("season"), cfg["fallback"])
    if name not in cfg["themes"]:
        raise SystemExit(f"季節の見た目 {name!r} が season_theme.json にありません")
    return name, cfg["themes"]


def apply_theme():
    global BG, BG2, INK, PANEL, ACCENT, ACCENT2, MUTED, EDGE, EDGE2, DARK, TRACK, PARTICLES, THEME_NAME, REMAP
    name, themes = theme_name()
    t, base = themes[name], themes["秋"]
    c = lambda k: tuple(t[k])
    BG, BG2, INK, PANEL, ACCENT, ACCENT2, MUTED, EDGE, EDGE2, DARK, TRACK = (
        c(k) for k in ("bg", "bg2", "ink", "panel", "accent", "accent2", "muted", "edge", "edge2", "dark", "track"))
    PARTICLES, THEME_NAME = t["particles"], name
    REMAP = {tuple(base[k]): tuple(t[k]) for k in ("ink", "accent", "accent2", "muted", "panel")}


def tc(col):
    """plan.json の文字色（秋の色で書かれている）を今のテーマの色に。"""
    col = tuple(col)
    return REMAP.get(col, col)
PW, PH = 960, 1080                  # 絵1枚の大きさ（画面の半分）
XS = [0, 960]                       # 左の絵・右の絵の左端
BAND_H = 54                         # 上の帯（画面の高さの5%）
SUB_SIZE = 68                       # 字幕の文字の高さ（画面の高さの6.3%）
OWL_SIZE = 420
LEVEL_COLOR = {"やさしい": (70, 140, 190), "初級": (96, 150, 90), "中級": (214, 128, 48), "上級": (176, 62, 52)}
LEVEL_STARS = {"やさしい": "☆☆☆", "初級": "★☆☆", "中級": "★★☆", "上級": "★★★"}
RED = (220, 30, 30)
OWL_SEGMENTS = ("op", "unchiku", "end", "cta")   # こよみ先生の絵を出す場面
# こよみ先生の位置（2026-11-12 CEO指示）：plan.json の screens.owl_layout が "bottom" なら、画面の左下に置き、字幕をそのすぐ右に出す
OWL_BOTTOM = 340


def owl_bottom():
    return plan()["screens"].get("owl_layout") == "bottom"


def draw_owl_and_sub(im, t, default_owl_xy, sub_area):
    """こよみ先生と字幕。bottom なら左下に先生、そのすぐ右に字幕（話している人の位置）。"""
    if owl_bottom():
        draw_owl(im, t, (24, H - OWL_BOTTOM - 8), OWL_BOTTOM)
        draw_subtitle(im, t, (24 + OWL_BOTTOM + 8, W - 30, H - 24), align="left")
    else:
        draw_subtitle(im, t, sub_area)
        draw_owl(im, t, default_owl_xy)

ES_SEC = 20.0                       # 最後の何秒を終了画面にするか（endscreen_template.DURATION と同じ）
OUT = WORK = FONT = None
CTX = {}


def font(size):
    return _font(FONT, size)


@lru_cache(maxsize=64)
def _font(path, size):
    return ImageFont.truetype(path, size)


def setup(out, work, fontp):
    global OUT, WORK, FONT
    OUT, WORK, FONT = Path(out), Path(work), str(fontp)
    apply_theme()
    ans = json.loads((OUT / "answers.json").read_text(encoding="utf-8"))
    CTX["answers"] = {Q["q"]: Q for Q in ans["questions"]}
    CTX["voice"] = {v["id"]: v for v in json.loads((WORK / "voice" / "voice.json").read_text(encoding="utf-8"))}
    CTX["lines"] = T.lines()


def ease(x):
    x = min(max(x, 0.0), 1.0)
    return 1 - (1 - x) ** 3


def text_center(d, xy, s, size, fill=None, stroke=0, stroke_fill=None, anchor="mm"):
    fill = INK if fill is None else fill
    d.text(xy, s, font=font(size), fill=fill, anchor=anchor, stroke_width=stroke, stroke_fill=stroke_fill)


@lru_cache(maxsize=12)
def picture(q, side):
    """8:9 の高解像度の絵（1856×2088）を 960×1080 に縮める（引き伸ばしはしない）。"""
    im = Image.open(OUT / f"q{q}_{side}.png").convert("RGB").crop(tuple(CTX["answers"][q]["content_px"]))
    assert im.width >= PW and im.height >= PH, "絵が画面の大きさより小さい"
    return im.resize((PW, PH), Image.LANCZOS)


# ---------- こよみ先生（オープニング・うんちく・エンディングだけ） ----------
@lru_cache(maxsize=None)
def owl_img(face, angle_q, size=OWL_SIZE):
    im = Image.open(WORK / "owl" / f"koyomi_{face}.png").convert("RGBA").resize((size, size), Image.LANCZOS)
    return im.rotate(angle_q / 4, resample=Image.BICUBIC, center=(size / 2, size * 0.85))


def face_at(t):
    if "faces" not in CTX:
        CTX["faces"] = sorted((ln[1], ln[3]) for ln in CTX["lines"] if ln[0][0] in "ouec")
    f = "smile"
    for t0, face in CTX["faces"]:
        if t0 <= t:
            f = face
        else:
            break
    return f


def draw_owl(im, t, xy, size=OWL_SIZE):
    face = face_at(t)
    if face in ("normal", "think") and (t % 4.1) < 0.14:   # まばたき
        face += "_blink"
    ang = 3.0 * math.sin(2 * math.pi * t / 3.2)             # ゆらゆら
    bob = int(round(6 * math.sin(2 * math.pi * t / 1.6)))
    o = owl_img(face, int(round(ang * 4)), size)
    im.paste(o, (xy[0], xy[1] + bob), o)


# ---------- 字幕 ----------
PUNCT = "、。」）！？"


def wrap(s, maxc):
    """2行に分けられるなら、読点（、）か「の前で、なるべく同じ長さに分ける。だめなら字数で折り返す。"""
    if len(s) <= maxc + (1 if s[-1:] in PUNCT else 0):
        return [s]
    best = None
    for k in range(1, len(s)):
        if s[k - 1] == "、" or s[k] == "「":
            a, b = s[:k], s[k:]
            if len(a) <= maxc + 1 and len(b) <= maxc + 1:
                sc = max(len(a), len(b))
                if best is None or sc < best[0]:
                    best = (sc, [a, b])
    if best:
        return best[1]
    # 読点で分けられないときは、助詞（が・は・を・に・の・と）の後ろで分ける（ことばの途中で切らない）
    for k in range(1, len(s)):
        if s[k - 1] in "がはをにのと" and s[k] not in PUNCT:
            a, b = s[:k], s[k:]
            if len(a) <= maxc + 1 and len(b) <= maxc + 1:
                sc = max(len(a), len(b))
                if best is None or sc < best[0]:
                    best = (sc, [a, b])
    if best:
        return best[1]
    lines, cur = [], ""
    for ch in s:
        if len(cur) >= maxc and ch not in PUNCT:
            lines.append(cur); cur = ""
        cur += ch
    if cur:
        lines.append(cur)
    return lines


def chunks(text, maxc=18):
    """1行18字以内・2行以内のかたまりに分ける。"""
    sents = [x if x.endswith(("？", "！", "?", "!")) else x + "。" for x in text.split("。") if x]   # 「？」「！」で終わる文に「。」を足さない（2026-11-26 監査 W10-3-5）
    out = []
    for s in sents:
        if len(wrap(s, maxc)) <= 2:
            out.append(s); continue
        parts, cur = [], ""
        for p in [x + "、" for x in s.split("、")]:
            if cur and len(wrap(cur + p, maxc)) > 2:
                parts.append(cur); cur = ""
            cur += p
        parts.append(cur)
        out += [x.rstrip("、") if x.endswith("。、") else x for x in parts]
    return [c[:-1] if c.endswith("。、") else c for c in out]


def subtitle_schedule():
    """セリフがある間だけ出す字幕の表。難易度カードの読み上げは、カードの字が字幕の代わり。"""
    if "subs" in CTX:
        return CTX["subs"]
    subs = []
    L = CTX["lines"]
    for lid, t0, text, face, t_end in L:
        if lid.endswith("_card"):
            continue
        dur = CTX["voice"][lid]["dur"]
        cs = chunks(text)
        total = sum(len(c) for c in cs)
        nxt = min([l[1] for l in L if l[1] > t0] + [T.TOTAL])
        tt = t0
        for j, c in enumerate(cs):
            d = dur * len(c) / total
            end = tt + d if j < len(cs) - 1 else min(t0 + dur + 0.6, nxt)
            subs.append((tt, end, c)); tt += d
    CTX["subs"] = subs
    return subs


@lru_cache(maxsize=256)
def sub_img(text, maxc):
    ls = wrap(text, maxc)
    f = font(SUB_SIZE)
    lh = SUB_SIZE + 16
    wmax = max(f.getlength(l) for l in ls)
    bw, bh = int(wmax + 60), int(lh * len(ls) + 26)
    im = Image.new("RGBA", (bw, bh), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle((0, 0, bw - 1, bh - 1), 20, fill=DARK + (235,), outline=(255, 248, 230, 255), width=4)
    for k, l in enumerate(ls):
        d.text((bw / 2, 13 + lh * k + lh / 2), l, font=f, fill=(255, 255, 255), anchor="mm")
    return im


def draw_subtitle(im, t, area, align="center"):
    """area＝(左端, 右端, 下端)。出題・答え合わせでは画面の下の端（下15%の中）に出す。
    align="left" は左端にそろえる（こよみ先生のすぐ横に字幕を出すとき）。"""
    for t0, t1, c in subtitle_schedule():
        if t0 <= t < t1:
            x0, x1, yb = area
            s = sub_img(c, int((x1 - x0 - 80) / (SUB_SIZE * 1.02)))   # 字幕の箱が area からはみ出さない字数で折り返す
            x = x0 if align == "left" else x0 + (x1 - x0 - s.width) // 2
            im.paste(s, (x, yb - s.height), s)
            return


# ---------- 落ち葉（オープニング・うんちく・エンディング） ----------
def leaves(d, t, n=18, seed=3, ending=False):
    """舞う物（テーマの particles：leaf＝落ち葉／petal＝花びら・若葉／snow＝雪）。ending=True はエンディング用の色。"""
    import random
    r = random.Random(seed)
    P = PARTICLES
    if P["kind"] == "snow":     # 2026-11-22 第17回：冬の回に秋の落ち葉が舞っていた。冬は雪のつぶにする
        fill, outline = tuple(P["fill"]), tuple(P["outline"])
        for i in range(n):
            x0, sp, ph, sz = r.uniform(0, W), r.uniform(30, 60), r.uniform(0, 100), r.uniform(8, 16)
            y = ((t + ph) * sp) % (H + 100) - 50
            x = x0 + 30 * math.sin((t + ph) * 0.7)
            d.ellipse((x - sz, y - sz, x + sz, y + sz), fill=fill, outline=outline, width=2)
        return
    colors = [tuple(c) for c in (P.get("ending_colors") if ending else None) or P["colors"]]
    for i in range(n):
        x0, sp, ph, sz = r.uniform(0, W), r.uniform(40, 80), r.uniform(0, 100), r.uniform(18, 34)
        c = colors[i % len(colors)]
        y = ((t + ph) * sp) % (H + 100) - 50
        x = x0 + 40 * math.sin((t + ph) * 0.9)
        a = (t + ph) * 1.3
        if P["kind"] == "petal":     # 花びら・若葉：細長いしずく形
            pts = [(x + sz * 1.1 * math.cos(k * math.pi / 4) * math.cos(a) - sz * 0.55 * math.sin(k * math.pi / 4) * math.sin(a),
                    y + sz * 1.1 * math.cos(k * math.pi / 4) * math.sin(a) + sz * 0.55 * math.sin(k * math.pi / 4) * math.cos(a))
                   for k in range(8)]
        else:
            pts = [(x + sz * math.cos(a + k * math.pi / 2.5) * (1 if k % 2 == 0 else 0.45),
                    y + sz * math.sin(a + k * math.pi / 2.5) * (1 if k % 2 == 0 else 0.45)) for k in range(5)]
        d.polygon(pts, fill=c)


# ---------- 出題・答え合わせ（画面いっぱい） ----------
@lru_cache(maxsize=10)
def question_base(q):
    im = Image.new("RGB", (W, H), BG)
    for x, side in zip(XS, "ab"):
        im.paste(picture(q, side), (x, 0))
    d = ImageDraw.Draw(im)
    d.line((W // 2, 0, W // 2, H), fill=PANEL, width=4)   # 左右の絵の境目
    return im


def q_label(q):
    """上の帯の問題番号。plan.json の screens.show_total（全何問か）があれば「第◯問／全N問」（2026-12-15 CEO：超長尺）。"""
    n = plan()["screens"].get("show_total")
    return f"第{q}問／全{n}問" if n else f"{q}問目"


def draw_band(im, q, t, mode):
    """上の端の細い帯（高さ54px＝5%）。半透明で、絵をなるべく隠さない。"""
    Q = T.QUESTIONS[q]
    layer = Image.new("RGBA", (W, BAND_H), DARK + (165,))
    d = ImageDraw.Draw(layer)
    col = LEVEL_COLOR[Q["level"]]
    lab = q_label(q)      # 超長尺は「第12問／全30問」（screens.show_total）。ふつうは「12問目」
    bw = 150 if lab == f"{q}問目" else int(font(34).getlength(lab)) + 40
    d.rounded_rectangle((10, 7, bw, BAND_H - 7), 18, fill=col + (255,))
    d.text(((10 + bw) // 2, BAND_H // 2), lab, font=font(34), fill=(255, 255, 255), anchor="mm")
    d.text((bw + 18, BAND_H // 2), f"{Q['level']}　{Q['scene']}", font=font(34), fill=(255, 255, 255), anchor="lm")
    if mode == "solve":
        rem = max(0.0, T.SOLVE - (t - T.Q_START[q] - T.CARD))
        bx0, bx1, by0, by1 = 1100, 1790, 15, BAND_H - 15
        d.rounded_rectangle((bx0, by0, bx1, by1), 12, fill=TRACK + (230,))
        frac = rem / T.SOLVE
        c = (110, 180, 100) if rem > 30 else (236, 170, 50) if rem > 10 else (230, 70, 60)
        if frac > 0:
            d.rounded_rectangle((bx0 + 3, by0 + 3, bx0 + 3 + (bx1 - bx0 - 6) * frac, by1 - 3), 9, fill=c + (255,))
        num = math.ceil(rem - 1e-6)
        d.text((1855, BAND_H // 2), f"{num}", font=font(42 if rem <= 10 and (rem % 1) > 0.6 else 36),
               fill=(255, 120, 100) if rem <= 10 else (255, 255, 255), anchor="mm")
    else:
        d.text((W - 30, BAND_H // 2), "答え合わせ", font=font(36), fill=(255, 210, 120), anchor="rm")
    im.paste(layer, (0, 0), layer)


def draw_rule_overlay(im, ro, alpha=1.0):
    """第1問の出題のはじめに、絵の上の中央に「右の絵で 違いを3つ さがそう／1問 90秒」を半透明の札で出す。最後の0.5秒で消える。"""
    w, h, y0 = 1180, 190, 86
    layer = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    d.rounded_rectangle((0, 0, w - 1, h - 1), 36, fill=PANEL + (int(235 * alpha),), outline=ACCENT + (int(255 * alpha),), width=6)
    d.text((w // 2, 72), ro["text"], font=font(76), fill=INK + (int(255 * alpha),), anchor="mm")
    d.text((w // 2, 148), ro.get("sub", ""), font=font(48), fill=ACCENT + (int(255 * alpha),), anchor="mm")
    im.paste(layer, ((W - w) // 2, y0), layer)


def answer_boxes(q, side="b"):
    """絵の上での、赤丸の範囲（絵の左上からの画面の座標）。answers.json の circle_a_screen / circle_b_screen。"""
    return [tuple(a[f"circle_{side}_screen"]) for a in CTX["answers"][q]["answers"]]


def circle_geom(x, box, k=1.0):
    x0, y0, x1, y1 = box
    cx, cy = x + (x0 + x1) / 2, (y0 + y1) / 2
    rx, ry = ((x1 - x0) / 2 + 8) * k, ((y1 - y0) / 2 + 8) * k
    return cx, cy, rx, ry


def draw_circle(d, x, box, k=1.0):
    cx, cy, rx, ry = circle_geom(x, box, k)
    d.ellipse((cx - rx - 3, cy - ry - 3, cx + rx + 3, cy + ry + 3), outline=(255, 255, 255), width=12)
    d.ellipse((cx - rx, cy - ry, cx + rx, cy + ry), outline=RED, width=7)


def badge_pos(x, box, others, k=1.0):
    """番号札の位置。赤丸の左上・右上・右下・左下の順に試し、ほかの答えの範囲（赤丸の中）に重ならない所を選ぶ
    （第1回作り直し版の監査：③の札が②の赤丸の中の物を隠した）。絵の中に収める。"""
    cx, cy, rx, ry = circle_geom(x, box, k)
    best = None
    for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
        bx = min(max(x + 26, cx + sx * (rx * 0.71 + 4)), x + PW - 26)
        by = min(max(BAND_H + 26, cy + sy * (ry * 0.71 + 4)), int(H * 0.85) - 26)
        hit = sum(1 for (ox0, oy0, ox1, oy1) in others
                  if ox0 - 26 < bx - x < ox1 + 26 and oy0 - 26 < by < oy1 + 26)
        if best is None or hit < best[0]:
            best = (hit, bx, by)
        if hit == 0:
            break
    return best[1], best[2]


def draw_badge(d, x, box, num, k=1.0, others=()):
    """番号札。赤丸の線に隠れないよう、赤丸を全部描いたあとに描く（第1回の監査の指摘）。"""
    bx, by = badge_pos(x, box, others, k)
    d.ellipse((bx - 24, by - 24, bx + 24, by + 24), fill=RED, outline=(255, 255, 255), width=3)
    d.text((bx, by + 1), str(num), font=font(34), fill=(255, 255, 255), anchor="mm")


def ans_times(q):
    return [ln[1] for ln in CTX["lines"] if ln[0].startswith(f"q{q}_ans") and not ln[0].endswith("ans0")]


def draw_hint(im, q, dt):
    """45秒のヒント：違いのある辺りを、右の絵の中だけで、うっすら光る輪でそっと示す（7秒）。"""
    Q = CTX["answers"][q]
    b = answer_boxes(q)[Q["hint_diff"] - 1]
    cx, cy = XS[1] + (b[0] + b[2]) / 2, (b[1] + b[3]) / 2
    rx, ry = (b[2] - b[0]) / 2 * 1.2 + 30, (b[3] - b[1]) / 2 * 1.2 + 30
    a = min(1.0, dt / 0.8, (7.0 - dt) / 1.0) * (0.7 + 0.3 * math.sin(dt * 4))
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    ld = ImageDraw.Draw(layer)
    ld.ellipse((cx - rx, cy - ry, cx + rx, cy + ry), outline=(255, 214, 60, int(230 * a)), width=12)
    layer = layer.filter(ImageFilter.GaussianBlur(3))
    clip = Image.new("L", (W, H), 0)
    ImageDraw.Draw(clip).rectangle((XS[1] + 2, BAND_H, W - 1, H - 1), fill=255)
    layer.putalpha(ImageChops.multiply(layer.getchannel("A"), clip))
    im.paste(layer, (0, 0), layer)


def render_question(q, t):
    st = T.Q_START[q] + T.CARD
    im = question_base(q).copy()
    if t < st + T.SOLVE:
        h0 = None if T.HINT_AT is None or not T.QUESTIONS[q]["hint"] else st + T.HINT_AT
        if h0 is not None and h0 <= t < h0 + 7.0:
            draw_hint(im, q, t - h0)
        draw_band(im, q, t, "solve")
        ro = plan()["screens"].get("rule_overlay")      # ルールは独立した場面にせず、第1問の絵の上に短い文字で出す（2026-11-20 CEO決定）
        if ro and q == min(T.Q_START) and t < st + ro["sec"]:
            draw_rule_overlay(im, ro, min(1.0, (st + ro["sec"] - t) / 0.5))
    else:
        d = ImageDraw.Draw(im)
        shown = []
        for x, side in zip(XS, "ab"):
            for i, (ta, b) in enumerate(zip(ans_times(q), answer_boxes(q, side))):
                if t >= ta:
                    shown.append((x, b, i + 1, 1.0 + 0.35 * (1 - ease((t - ta) / 0.3))))
        for x, b, n, k in shown:     # 先に赤丸を全部
            draw_circle(d, x, b, k)
        for x, b, n, k in shown:     # 最後に番号札（ほかの答えの範囲を避ける）
            others = [ob for (ox, ob, on, _) in shown if ox == x and on != n]
            draw_badge(d, x, b, n, k, others)
        draw_band(im, q, t, "answer")
    draw_subtitle(im, t, (20, W - 20, H - 14))
    return im


@lru_cache(maxsize=8)
def card_img(q):
    Q = T.QUESTIONS[q]
    col = LEVEL_COLOR[Q["level"]]
    im = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(im)
    d.rounded_rectangle((340, 170, 1580, 850), 60, fill=PANEL, outline=col, width=16)
    n_all = plan()["screens"].get("show_total")
    if n_all:      # 超長尺：「第12問／全30問」（第12問を大きく・全30問を小さく）
        w1, w2 = font(190).getlength(f"第{q}問"), font(96).getlength(f"／全{n_all}問")
        x0 = 960 - (w1 + w2) / 2
        d.text((x0, 340), f"第{q}問", font=font(190), fill=col, anchor="lm")
        d.text((x0 + w1, 372), f"／全{n_all}問", font=font(96), fill=INK, anchor="lm")
    else:
        text_center(d, (960, 340), f"{q}問目", 190, fill=col)
    text_center(d, (960, 550), f"{Q['level']}　{LEVEL_STARS[Q['level']]}", 120)
    text_center(d, (960, 730), Q["scene"], 120)
    return im


def render_card(q, t):
    """難易度カード：右からスライドして入り、最後の0.4秒で出題画面へフェード。"""
    s = T.Q_START[q]
    dt = t - s
    key = ("prev", q)
    if key not in CTX:
        CTX[key] = render(s - 1 / FPS)
    if dt < 2.6:
        off = int((1 - ease(dt / 0.45)) * W)
        im = CTX[key].copy()
        im.paste(card_img(q).crop((0, 0, W - off, H)), (off, 0))
        return im
    return Image.blend(card_img(q), render_question(q, t), ease((dt - 2.6) / 0.4))


# ---------- オープニング・ルール説明・うんちく・エンディング ----------
@lru_cache(maxsize=1)
def opening_base():
    im = Image.new("RGB", (W, H), BG)
    qs = sorted(T.QUESTIONS)
    qs = qs[::max(1, len(qs) // 5)][:5]       # 5問の回は全部（1〜5）。10問の回は1つおき（1・3・5・7・9）
    thumbs = [picture(q, "a").resize((216, 243), Image.LANCZOS) for q in qs]
    x, y = (420, 460) if owl_bottom() else (60, 560)    # 先生が左下にいるときは、絵を右上へ
    for k, th in enumerate(thumbs):
        th = Image.blend(Image.new("RGB", th.size, BG), th, 0.6)
        im.paste(th, (x + k * 236, y))
    d = ImageDraw.Draw(im)
    SC = plan()["screens"]
    cx = 960 if owl_bottom() else 650
    sz, maxw = 120, 2 * min(cx, W - cx) - 80     # 長い題名は画面からはみ出さないよう縮める（2026-11-22 第19回：18字で左右が切れた）
    while sz > 60 and d.textlength(SC["opening_title"], font=font(sz)) > maxw:
        sz -= 4
    text_center(d, (cx, 200), SC["opening_title"], sz, stroke=6, stroke_fill=PANEL)
    text_center(d, (cx, 340), SC["opening_sub"], 58, fill=ACCENT2)
    return im


@lru_cache(maxsize=1)
def rule_base():
    """ルール説明：左右に絵の枠。こよみ先生は出さない（concept.md の登場場面にないため）。"""
    im = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(im)
    for x, label in zip(XS, ("左の絵", "右の絵")):
        d.rounded_rectangle((x + 40, 60, x + PW - 40, 840), 24, fill=PANEL, outline=EDGE2, width=6)
        text_center(d, (x + PW / 2, 200), label, 100)
    text_center(d, (XS[0] + PW / 2, 480), "くらべて みよう", 84, fill=MUTED)
    text_center(d, (XS[1] + PW / 2, 430), "違いは 3つ", 120, fill=RED)
    text_center(d, (XS[1] + PW / 2, 640), "1問 90秒", 100, fill=INK)
    return im


def render_unchiku(t):
    u = T.UNCHIKU[0]
    im = Image.new("RGB", (W, H), BG2)
    d = ImageDraw.Draw(im)
    leaves(d, t)
    SC = plan()["screens"]
    text_center(d, (80, 80), SC["unchiku_header"], 56, fill=ACCENT2, anchor="lm")
    dt = t - u
    # うんちくの画面：plan.json の screens.unchiku_slides。until（うんちくの頭からの秒）までその画面を出す
    slide = next((x for x in SC["unchiku_slides"] if dt < x["until"]), SC["unchiku_slides"][-1])
    for text, x, y, size, col, stroke in slide["texts"]:
        text_center(d, (x, y), text, size, fill=tc(col), stroke=stroke, stroke_fill=PANEL if stroke else None)
    if slide.get("maple"):
        mx, my, mr, mc = slide["maple"]
        draw_maple(d, mx, my, mr, tuple(mc))
    draw_owl_and_sub(im, t, (W - OWL_SIZE - 40, H - OWL_SIZE - 30), (20, 1400, H - 24))
    return im


def draw_maple(d, cx, cy, r, col):
    """かえでの葉（5つに分かれた形）を簡単に描く。"""
    pts = []
    for k in range(10):
        a = -math.pi / 2 + k * math.pi / 5
        rr = r if k % 2 == 0 else r * 0.45
        pts.append((cx + rr * math.cos(a), cy + rr * math.sin(a) * 0.95))
    d.polygon(pts, fill=col, outline=(120, 30, 25))
    d.line((cx, cy, cx, cy + r * 1.1), fill=(120, 30, 25), width=6)


def render_opening(t):
    im = opening_base().copy()
    leaves(ImageDraw.Draw(im), t, n=12)
    draw_owl_and_sub(im, t, (W - OWL_SIZE - 60, 140), (20, 1400, H - 24))
    return im


def render_rule(t):
    im = rule_base().copy()
    draw_subtitle(im, t, (20, W - 20, H - 24))
    return im


def render_ending(t):
    dt = t - T.ENDING[0]
    es = plan()["screens"].get("endscreen_at")      # エンディングの頭からこの秒数より後は、終了画面の型の画面
    if es is not None and dt >= es:
        return render_endscreen(t, dt)
    im = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(im)
    new_style = plan()["screens"].get("ending_style") == "2026-12-01"   # 2026-12-01 CEO：「おつかれさまでした」の画面はなくす（頭から称号）
    if not new_style and dt < (0 if es is not None else 4.5):
        leaves(d, t, n=40, seed=7, ending=True)
        cx = 1060 if owl_bottom() else 700
        text_center(d, (cx, 380), "おつかれさまでした", 130, stroke=6, stroke_fill=PANEL)
        text_center(d, (cx, 540), f"{len(T.QUESTIONS)}問 おしまい", 90, fill=ACCENT)
    else:
        ox = 360 if owl_bottom() else 0       # 先生が左下にいるときは、称号の表を右へ
        text_center(d, (420 + ox, 80), "今日の称号", 80, fill=ACCENT)
        y = 170
        for i, (cnt, name) in enumerate(T.TITLES):
            d.rounded_rectangle((60 + ox, y, 1160 + ox, y + 100), 24, fill=PANEL, outline=EDGE, width=4)
            text_center(d, (110 + ox, y + 50), cnt, 60, anchor="lm")
            text_center(d, (520 + ox, y + 50), name, 68, fill=ACCENT if i == 0 else INK, anchor="lm")
            y += 118
        text_center(d, (610 + ox, y + 30), T.TITLE_NOTE, 50, fill=MUTED)
        if dt >= 11.5 and not new_style:
            text_center(d, (610 + ox, y + 110), plan()["screens"]["ending_next"], 60, fill=ACCENT2)
    draw_owl_and_sub(im, t, (W - OWL_SIZE - 40, H - OWL_SIZE - 60), (20, 1400, H - 24))
    return im


def render_cta(t):
    """登録の呼びかけ（2026-12-13 CEO決定：5問目の答えのあと・約9.6秒。scripts/cta.py・add_cta.py）。
    画面は、うんちくと同じ通常の背景＋こよみ先生＋字幕だけ。字幕の位置のほかに大きな文字は出さない（古い「毎朝8時半…」の画面はやめた）。"""
    im = Image.new("RGB", (W, H), BG2)
    leaves(ImageDraw.Draw(im), t)
    draw_owl_and_sub(im, t, (W - OWL_SIZE - 40, H - OWL_SIZE - 30), (20, 1400, H - 24))
    return im


def render_endscreen(t, dt):
    """エンディングの最後：YouTubeの終了画面の型「左にチャンネル登録の丸・右に動画の枠」の位置を空けておく（2026-11-14 CEO指示）。
    「おつかれさまでした」は上部中央に小さく。こよみ先生は画面下中央、字幕の横。"""
    im = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(im)
    text_center(d, (W / 2, 70), "おつかれさまでした", 60, fill=ACCENT2)
    ox = 470
    draw_owl(im, t, (ox, H - OWL_BOTTOM - 8), OWL_BOTTOM)
    draw_subtitle(im, t, (ox + OWL_BOTTOM + 8, W - 30, H - 24), align="left")
    return im


def render_endscreen_std(t):
    """動画の最後の20秒：終了画面の標準（knowledge/endscreen.md・2026-11-30 CEO）。季節の背景（scripts/endscreen_template.py）に、
    こよみ先生の声の字幕だけを subtitle_zone の中に出す。枠と丸の中には何も置かない（先生の絵も出さない）。"""
    import endscreen_template as ES
    sub = next((c for t0, t1, c in subtitle_schedule() if t0 <= t < t1), None)
    return ES.frame(theme=THEME_NAME, subtitle=sub)


def segment_of(t):
    if (T.CTA and T.CTA[0] <= t < T.CTA[1]) or any(a <= t < b for a, b in T.CTAS):
        return ("cta",)
    if t < T.OPENING[1]:
        return ("op",)
    if t < T.RULE[1]:
        return ("rule",)
    if T.UNCHIKU[0] <= t < T.UNCHIKU[1]:
        return ("unchiku",)
    if t >= T.ENDING[0]:
        return ("end",)
    for q, s in T.Q_START.items():
        if s <= t < s + T.CARD + T.SOLVE + T.ANSWER:
            return ("card", q) if t < s + T.CARD else ("q", q)
    raise ValueError(t)


def render(t):
    if t >= T.TOTAL - ES_SEC:
        return render_endscreen_std(t)
    seg = segment_of(t)
    return {"op": lambda: render_opening(t), "rule": lambda: render_rule(t), "unchiku": lambda: render_unchiku(t),
            "cta": lambda: render_cta(t),
            "end": lambda: render_ending(t), "card": lambda: render_card(seg[1], t),
            "q": lambda: render_question(seg[1], t)}[seg[0]]()


def encode_part(args):
    out, work, fontp, f0, f1, path = args
    setup(out, work, fontp)
    cmd = ["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS),
           "-i", "-", "-c:v", "libx264", "-preset", "medium", "-crf", "20", "-tune", "animation", "-pix_fmt", "yuv420p",
           "-threads", "2", "-g", "60", path]
    p = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    for i in range(f0, f1):
        p.stdin.write(render(i / FPS).tobytes())
    p.stdin.close()
    assert p.wait() == 0
    return path


def main(out, work, fontp, audio):
    if T.ENDING[1] - T.ENDING[0] < ES_SEC:
        print(f"注意：エンディングが {T.ENDING[1] - T.ENDING[0]:.1f} 秒（20秒より短い）。最後の20秒の終了画面がエンディングより前にかかる。plan.json の timeline.ending を20秒以上にする", flush=True)
    n = int(T.TOTAL * FPS)
    parts = 4
    bounds = [n * k // parts for k in range(parts + 1)]
    paths = [str(Path(work) / f"part{k}.mp4") for k in range(parts)]
    with Pool(parts) as pool:
        pool.map(encode_part, [(out, work, fontp, bounds[k], bounds[k + 1], paths[k]) for k in range(parts)])
    lst = Path(work) / "parts.txt"
    lst.write_text("".join(f"file '{p}'\n" for p in paths))
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", str(lst), "-i", audio,
                    "-map", "0:v", "-map", "1:a", "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-ar", "48000",
                    "-movflags", "+faststart", "-shortest", str(Path(out) / "video.mp4")], check=True)


def frame(t, out, work, fontp, png):
    setup(out, work, fontp)
    render(t).save(png)
