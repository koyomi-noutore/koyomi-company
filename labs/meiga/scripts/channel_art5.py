"""名画見聞録 第5版（2026-12-28）。Ichiro：バナーはロゴA（北斎の波）。富士山も足したい。「画」の字を富士山や波で作り直したい。
アイコンは題字と同じ字体で、星月夜か神奈川沖浪裏。原画のままと、平面にしたものを2つずつ。平面のものは文字なしも。文字は縦書きと横書き。
字体：Zen Old Mincho Black（SIL OFL）。原画は著作権の切れたもの。平面の絵は、名画を色と形だけにして自分で描いたもの。
使い方：python3 -I scripts/channel_art5.py <出力フォルダ>
"""
import os, sys, math
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageEnhance, ImageFilter
sys.path.insert(0, os.path.dirname(__file__))
import channel_art as A
from channel_art3 import cairo_img, rgb, mini, spaced, GREEN, OCHRE, CREAM, DARK, BLUE, BW, BH, CY, S, NAME, TAG
from channel_art4 import shelf_bg, crop_sq

TF = "/home/claude/fonts/ZenOldMincho-Black.ttf"; SUBF = "/home/claude/fonts/ShipporiMincho-Medium.ttf"
NAVY = (24, 38, 82); SKY = (44, 66, 130); YEL = (240, 206, 84); PALE = (150, 186, 226); FUJI = (64, 92, 150); SNOW = (244, 238, 224)
WAVE_D = (28, 58, 116); WAVE_M = (50, 92, 160); FOAM = (244, 240, 228); PAPER = (236, 222, 190)

# ---------- 富士山と波の形 ----------
def fuji(c, cx, base, w, h, body=FUJI, snow=SNOW, cap=0.38):
    """裾の広がる富士山。上に雪。"""
    rgb(c, body); c.move_to(cx - w / 2, base)
    c.curve_to(cx - w * 0.28, base - h * 0.25, cx - w * 0.14, base - h * 0.75, cx - w * 0.07, base - h); c.line_to(cx + w * 0.07, base - h)
    c.curve_to(cx + w * 0.14, base - h * 0.75, cx + w * 0.28, base - h * 0.25, cx + w / 2, base); c.close_path(); c.fill()
    yc = base - h * (1 - cap); xl = cx - w * 0.07 - (w * 0.07) * cap * 1.6; xr = cx + w * 0.07 + (w * 0.07) * cap * 1.6
    rgb(c, snow); c.move_to(cx - w * 0.07, base - h); c.line_to(cx + w * 0.07, base - h); c.line_to(xr, yc)
    n = 4
    for k in range(n * 2 + 1):  # 雪のぎざぎざ
        x = xr - (xr - xl) * k / (n * 2); c.line_to(x, yc + (h * 0.07 if k % 2 else 0))
    c.close_path(); c.fill()

def big_wave(c, x0, y0, s=1.0, body=BLUE, foam=CREAM):
    """ロゴAの波（左下が根元、右上で巻く）。"""
    def P(x, y): return x0 + x * s, y0 + y * s
    rgb(c, body); c.move_to(*P(-40, 0)); c.curve_to(*P(-30, -150), *P(120, -260), *P(300, -250))
    c.curve_to(*P(380, -245), *P(420, -200), *P(400, -165)); c.curve_to(*P(340, -205), *P(250, -190), *P(240, -130))
    c.curve_to(*P(232, -80), *P(270, -40), *P(300, 0)); c.close_path(); c.fill()
    rgb(c, foam)
    for k in range(6):
        a = -2.2 + k * 0.28; x, y = P(385 + 34 * math.cos(a), -190 + 34 * math.sin(a)); c.arc(x, y, 13 * s, 0, 2 * math.pi); c.fill()

# ---------- 作り直した「画」 ----------
def ga_glyph(size, style, fg):
    """「画」の字を描いた RGBA を返す。style: plain / fuji_top（一画目が富士山）/ fuji_in（中が富士山の絵）/ wave_top（一画目が波）。"""
    pad = int(size * 0.35); W = H = size + 2 * pad
    m = Image.new("L", (W, H), 0); ImageDraw.Draw(m).text((W / 2, H / 2), "画", font=ImageFont.truetype(TF, size), fill=255, anchor="mm")
    a = np.asarray(m).copy(); ys = np.where(a.max(1) > 128)[0]; xs = np.where(a.max(0) > 128)[0]
    x0, x1, y0, y1 = xs[0], xs[-1], ys[0], ys[-1]; gw, gh = x1 - x0, y1 - y0
    X = lambda f: x0 + gw * f; Y = lambda f: y0 + gh * f
    if style in ("fuji_top", "wave_top"): a[: int(Y(0.118)), :] = 0                       # 一画目を消す
    if style == "fuji_in": a[int(Y(0.115)): int(Y(0.84)), int(X(0.235)): int(X(0.81))] = 0  # 中の「田」を消す
    surf = Image.new("RGBA", (W, H), (0, 0, 0, 0)); surf.paste(Image.new("RGBA", (W, H), fg + (255,)), (0, 0), Image.fromarray(a))
    def extra(c):
        if style == "fuji_top": fuji(c, X(0.5), Y(0.118), gw * 0.92, gh * 0.36, cap=0.40)
        if style == "fuji_in":
            c.save(); c.rectangle(X(0.235), Y(0.115), X(0.81) - X(0.235), Y(0.84) - Y(0.115)); c.clip()
            fuji(c, X(0.53), Y(0.80), gw * 0.62, gh * 0.42, cap=0.4)
            rgb(c, WAVE_M); c.move_to(X(0.2), Y(0.84)); c.curve_to(X(0.3), Y(0.62), X(0.45), Y(0.6), X(0.5), Y(0.68)); c.curve_to(X(0.44), Y(0.68), X(0.42), Y(0.76), X(0.5), Y(0.84)); c.close_path(); c.fill()
            c.restore()
        if style == "wave_top":
            rgb(c, fg); c.move_to(X(0.0), Y(0.11)); c.line_to(X(0.72), Y(0.11)); c.curve_to(X(0.86), Y(0.11), X(0.98), Y(0.02), X(0.9), Y(-0.08))
            c.curve_to(X(0.84), Y(-0.14), X(0.74), Y(-0.08), X(0.79), Y(-0.02)); c.curve_to(X(0.82), Y(0.02), X(0.8), Y(0.05), X(0.72), Y(0.045)); c.line_to(X(0.0), Y(0.045)); c.close_path(); c.fill()
            for k, (fx, fy) in enumerate(((0.95, -0.1), (1.0, -0.03), (0.88, -0.17))): c.arc(X(fx), Y(fy), gw * 0.025, 0, 2 * math.pi); c.fill()
    ov = cairo_img(W, H, (0, 0, 0), extra); ova = np.asarray(ov).astype(np.int32); msk = (ova.sum(2) > 0).astype(np.uint8) * 255
    surf.paste(ov, (0, 0), Image.fromarray(msk)); return surf

def title(img, cx, cy, ga_style, fg=CREAM, size=140, sp=30):
    """「名画見聞録」を書く。「画」だけ作り直した字に差し替える。"""
    d = ImageDraw.Draw(img); f = ImageFont.truetype(TF, size); ws = [d.textlength(ch, font=f) for ch in NAME]
    x = cx - (sum(ws) + sp * (len(NAME) - 1)) / 2
    for ch, w in zip(NAME, ws):
        if ch == "画" and ga_style != "plain":
            g = ga_glyph(size, ga_style, fg); img.paste(g, (int(x + w / 2 - g.width / 2), int(cy - g.height / 2)), g)
        else: d.text((x + w / 2, cy), ch, font=f, fill=fg, anchor="mm")
        x += w + sp

# ---------- バナー ----------
def banner(ga_style="plain", shelf=True, fuji_right=True):
    def ex(c):
        big_wave(c, 640, CY + 110, 0.92)
        if fuji_right: fuji(c, 1905, CY + 92, 250, 120)
    img = shelf_bg(ex, (("starry", 120, 250, 175), ("portrait", 2160, 150, 210), ("scream", 2360, 160, 210))) if shelf else cairo_img(BW, BH, GREEN, ex)
    title(img, BW / 2 + 40, CY - 40, ga_style)
    spaced(ImageDraw.Draw(img), BW / 2 + 40, CY + 82, TAG, ImageFont.truetype(SUBF, 40), (200, 214, 200), 10); return img

BANNERS = [("バナー1 ロゴA＋右に富士山（棚の絵あり）", dict(shelf=True)), ("バナー2 ロゴA＋右に富士山（棚の絵なし）", dict(shelf=False)),
           ("バナー3 「画」の一画目が富士山", dict(shelf=False, ga_style="fuji_top", fuji_right=False)),
           ("バナー4 「画」の中が富士山の絵", dict(shelf=False, ga_style="fuji_in", fuji_right=False)),
           ("バナー5 「画」の一画目が波＋右に富士山", dict(shelf=False, ga_style="wave_top"))]

# ---------- アイコン ----------
def text_on(img, mode, fg=CREAM, shadow=True, stroke=0):
    """「名画」を縦書き（v）か横書き（h）で重ねる。後ろに薄い影。"""
    f = ImageFont.truetype(TF, 250 if mode == "v" else 230)
    m = Image.new("L", (S, S), 0); d = ImageDraw.Draw(m)
    if mode == "v": d.text((S / 2, S / 2 - 132), "名", font=f, fill=255, anchor="mm"); d.text((S / 2, S / 2 + 132), "画", font=f, fill=255, anchor="mm")
    else: d.text((S / 2 - 125, S / 2), "名", font=f, fill=255, anchor="mm"); d.text((S / 2 + 125, S / 2), "画", font=f, fill=255, anchor="mm")
    if shadow:
        sh = m.filter(ImageFilter.GaussianBlur(18)).point(lambda v: int(v * 0.75)); img.paste((10, 14, 30), (0, 0), sh)
    if stroke:  # 明るい所と暗い所が混ざる絵では、紺のふちを付けて読みやすくする
        st = m.filter(ImageFilter.MaxFilter(stroke * 2 + 1)); img.paste((18, 34, 72), (0, 0), st)
    img.paste(fg, (0, 0), m); return img

def starry_orig(): return ImageEnhance.Brightness(crop_sq("starry_night.jpg", (0.22, 0.0, 0.84, 1.0))).enhance(0.8)
def wave_orig(): return ImageEnhance.Brightness(crop_sq("wave.jpg", (0.02, 0.0, 0.58, 1.0))).enhance(0.85)

def starry_flat():
    def dr(c):
        rgb(c, SKY); c.rectangle(0, 0, S, S * 0.62); c.fill()
        rgb(c, PALE); c.set_line_width(26)
        c.move_to(-40, 300); c.curve_to(150, 200, 300, 380, 470, 290); c.curve_to(560, 240, 560, 150, 470, 160); c.stroke()
        c.set_line_width(16); c.arc(430, 210, 60, 0.5, 5.6); c.stroke()
        for (x, y, r) in ((640, 140, 70), (180, 120, 34), (330, 90, 26), (560, 330, 30), (90, 220, 22)):
            rgb(c, (90, 120, 180)); c.arc(x, y, r * 1.7, 0, 2 * math.pi); c.fill(); rgb(c, YEL); c.arc(x, y, r, 0, 2 * math.pi); c.fill()
        rgb(c, SKY); c.arc(665, 120, 58, 0, 2 * math.pi); c.fill()                       # 三日月にする
        rgb(c, (60, 80, 120)); c.move_to(0, S * 0.62); c.curve_to(200, 450, 500, 520, S, 470); c.line_to(S, S); c.line_to(0, S); c.close_path(); c.fill()
        rgb(c, (30, 44, 70)); c.rectangle(0, 600, S, 200); c.fill()
        for k, x in enumerate(range(260, 760, 70)):                                         # 村の家
            h = 50 + (k % 3) * 14; rgb(c, (24, 30, 46)); c.rectangle(x, 610 - h, 52, h + 10); c.fill(); rgb(c, YEL); c.rectangle(x + 18, 590 - h * 0.4, 14, 14); c.fill()
        rgb(c, (24, 30, 46)); c.move_to(520, 480); c.line_to(535, 600); c.line_to(505, 600); c.close_path(); c.fill()   # 教会の塔
        rgb(c, (16, 26, 22)); c.move_to(90, S); c.curve_to(60, 600, 150, 300, 170, 140); c.curve_to(230, 320, 260, 620, 250, S); c.close_path(); c.fill()  # 糸杉
    return cairo_img(S, S, NAVY, dr)

def wave_flat():
    def dr(c):
        rgb(c, (226, 210, 176)); c.rectangle(0, 0, S, 300); c.fill()
        fuji(c, 560, 600, 300, 150, body=(70, 96, 140))
        rgb(c, WAVE_D); c.move_to(-20, S); c.curve_to(-20, 520, 120, 180, 420, 150); c.curve_to(560, 140, 640, 230, 600, 300)
        c.curve_to(540, 250, 430, 260, 410, 340); c.curve_to(395, 420, 470, 520, 560, 560); c.curve_to(620, 600, 700, 640, S, 620); c.line_to(S, S); c.close_path(); c.fill()
        rgb(c, WAVE_M); c.move_to(0, S); c.curve_to(40, 600, 160, 330, 380, 300); c.curve_to(300, 380, 300, 520, 440, 600); c.curve_to(520, 650, 650, 690, S, 680); c.line_to(S, S); c.close_path(); c.fill()
        rgb(c, FOAM)                                                                          # 波の爪（しぶき）
        for k in range(9):
            a = -2.6 + k * 0.28; x, y = 520 + 95 * math.cos(a), 250 + 95 * math.sin(a); c.arc(x, y, 22 - k, 0, 2 * math.pi); c.fill()
        for (x, y, r) in ((610, 330, 12), (650, 300, 9), (590, 380, 8), (680, 350, 7)): c.arc(x, y, r, 0, 2 * math.pi); c.fill()
        rgb(c, (214, 196, 150)); c.move_to(120, 700); c.curve_to(250, 650, 400, 660, 480, 700); c.line_to(470, 720); c.curve_to(380, 690, 250, 690, 130, 725); c.close_path(); c.fill()  # 舟
    return cairo_img(S, S, (226, 210, 176), dr)

ICONS = [("星月夜・原画・縦", lambda: text_on(starry_orig(), "v")), ("星月夜・原画・横", lambda: text_on(starry_orig(), "h")),
         ("星月夜・平面・縦", lambda: text_on(starry_flat(), "v")), ("星月夜・平面・横", lambda: text_on(starry_flat(), "h")), ("星月夜・平面・文字なし", starry_flat),
         ("浪裏・原画・縦", lambda: text_on(wave_orig(), "v", stroke=7)), ("浪裏・原画・横", lambda: text_on(wave_orig(), "h", stroke=7)),
         ("浪裏・平面・縦", lambda: text_on(wave_flat(), "v", stroke=7)), ("浪裏・平面・横", lambda: text_on(wave_flat(), "h", stroke=7)), ("浪裏・平面・文字なし", wave_flat)]

# ---------- 見本 ----------
def banner_sheet(items, gas, out):
    W = 1600; rowh = 290; top = 520; pv = Image.new("RGB", (W, top + rowh * len(items)), (18, 18, 18)); d = ImageDraw.Draw(pv)
    f = ImageFont.truetype("/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc", 28)
    d.text((30, 18), "「画」の字の作り直し（大きく）", font=f, fill=(255, 255, 255))
    for k, (t, st) in enumerate(gas):
        g = cairo_img(360, 360, GREEN, lambda c: None); gl = ga_glyph(250, st, CREAM); g.paste(gl, (180 - gl.width // 2, 180 - gl.height // 2), gl)
        pv.paste(g, (30 + k * 390, 110)); d.text((30 + k * 390, 480), t, font=ImageFont.truetype("/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc", 24), fill=(200, 200, 200))
    for k, (t, im) in enumerate(items):
        y = top + k * rowh; d.text((30, y), t, font=f, fill=(200, 200, 200))
        s_ = im.crop((0, A.SAFE[1], BW, A.SAFE[3])).resize((W - 60, int((W - 60) * 423 / 2560))); pv.paste(s_, (30, y + 42))
    pv.save(out, quality=90)

def icon_sheet(items, out):
    W = 1600; pv = Image.new("RGB", (W, 860), (18, 18, 18)); d = ImageDraw.Draw(pv)
    f = ImageFont.truetype("/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc", 22)
    d.text((30, 14), "アイコン10案（上：星月夜、下：神奈川沖浪裏。大きい丸と、検索結果の大きさ）", font=ImageFont.truetype("/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc", 26), fill=(255, 255, 255))
    for k, (t, im) in enumerate(items):
        x = 30 + (k % 5) * 310; y = 70 + (k // 5) * 395
        d.text((x, y), t, font=f, fill=(200, 200, 200))
        for s_, dx, dy in ((260, 0, 36), (64, 30, 306), (36, 120, 320)):
            i2 = im.resize((s_, s_), Image.LANCZOS); m = Image.new("L", (s_, s_), 0); ImageDraw.Draw(m).ellipse([0, 0, s_ - 1, s_ - 1], fill=255); pv.paste(i2, (x + dx, y + dy), m)
    pv.save(out, quality=90)

if __name__ == "__main__":
    out = sys.argv[1]; os.makedirs(out, exist_ok=True)
    bs = [(t, banner(**kw)) for t, kw in BANNERS]
    gas = [("元の字", "plain"), ("一画目が富士山", "fuji_top"), ("中が富士山の絵", "fuji_in"), ("一画目が波", "wave_top")]
    banner_sheet(bs, gas, os.path.join(out, "1_バナー5案と画の字.jpg"))
    ic = [(t, f()) for t, f in ICONS]; icon_sheet(ic, os.path.join(out, "2_アイコン10案.jpg"))
    for t, im in bs: im.save(os.path.join(out, t.split()[0] + ".png"))
    for t, im in ic: im.save(os.path.join(out, "アイコン_" + t + ".png"))
    print("ok")
