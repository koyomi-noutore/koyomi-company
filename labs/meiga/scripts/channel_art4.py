"""名画見聞録 第4版：案4（平面の2D）を軸に、①題字の字体8種 ②名画のオマージュのロゴ4案 ③アイコン6案（2026-12-28）。
Ichiro：案4が良い。題字の字体を何種類か試したい。名画のオマージュなどでロゴのようにデザインしたい。
アイコンは案2の逆（背景が名画、上に文字）も試したい。
字体はすべて SIL OFL（google/fonts から /home/claude/fonts に取る）。絵は著作権の切れた名画と、それを色と形だけにして自分で描いたもの。
使い方：python3 -I scripts/channel_art4.py <出力フォルダ>
"""
import os, sys, math
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageEnhance
sys.path.insert(0, os.path.dirname(__file__))
import channel_art as A, channel_art3 as C
from channel_art3 import cairo_img, rgb, mini, rrect, spaced, GREEN, OCHRE, CREAM, DARK, OLIVE, BLUE, BW, BH, CY, S, NAME, TAG

FD = "/home/claude/fonts"
FONTS = [("Zen Old Mincho（今の字体）", "ZenOldMincho-Black.ttf", 140), ("Kaisei Tokumin（明朝・装飾）", "KaiseiTokumin-ExtraBold.ttf", 140),
         ("Shippori Antique B1（古い活字）", "ShipporiAntiqueB1-Regular.ttf", 140), ("Kaisei Decol（明朝・やわらか）", "KaiseiDecol-Bold.ttf", 140),
         ("Zen Maru Gothic（丸ゴシック）", "ZenMaruGothic-Black.ttf", 140), ("Kiwi Maru（丸・手書き風）", "KiwiMaru-Medium.ttf", 140),
         ("Zen Kaku Gothic New（角ゴシック）", "ZenKakuGothicNew-Black.ttf", 136), ("Dela Gothic One（太い見出し）", "DelaGothicOne-Regular.ttf", 128)]
SUBF = os.path.join(FD, "ShipporiMincho-Medium.ttf")
def F(name, s): return ImageFont.truetype(os.path.join(FD, name), s)

def shelf_bg(extra=None, items=(("wave", 70, 260, 175), ("starry", 400, 230, 160), ("portrait", 2090, 150, 210), ("scream", 2300, 170, 215))):
    """案4の背景：深緑の地と棚、左右に単純化した名画。"""
    def dr(c):
        rgb(c, (28, 64, 58)); c.rectangle(0, CY + 175, BW, 26); c.fill()
        for kind, x, w, h in items:
            mini(c, kind, x, CY + 160 - h - 6, w, h)
        if extra: extra(c)
    return cairo_img(BW, BH, GREEN, dr)

# ---------- ① 字体 ----------
def font_banner(fn, sz):
    img = shelf_bg(); d = ImageDraw.Draw(img)
    spaced(d, BW / 2, CY - 40, NAME, F(fn, sz), CREAM, 30)
    spaced(d, BW / 2, CY + 82, TAG, ImageFont.truetype(SUBF, 40), (200, 214, 200), 10); return img

# ---------- ② ロゴ（名画のオマージュ） ----------
LOGO_FONT = "ZenOldMincho-Black.ttf"
def logo_wave():
    """北斎の波が、題字の頭に覆いかぶさる。"""
    def ex(c):
        x0, y0 = 830, CY + 100
        rgb(c, BLUE); c.move_to(x0 - 40, y0); c.curve_to(x0 - 30, y0 - 150, x0 + 120, y0 - 260, x0 + 300, y0 - 250)
        c.curve_to(x0 + 380, y0 - 245, x0 + 420, y0 - 200, x0 + 400, y0 - 165); c.curve_to(x0 + 340, y0 - 205, x0 + 250, y0 - 190, x0 + 240, y0 - 130)
        c.curve_to(x0 + 232, y0 - 80, x0 + 270, y0 - 40, x0 + 300, y0); c.close_path(); c.fill()
        rgb(c, CREAM)
        for k in range(6):
            a = -2.2 + k * 0.28; c.arc(x0 + 385 + 34 * math.cos(a), y0 - 190 + 34 * math.sin(a), 13, 0, 2 * math.pi); c.fill()
    img = shelf_bg(ex); d = ImageDraw.Draw(img)
    spaced(d, BW / 2 + 60, CY - 40, NAME, F(LOGO_FONT, 140), CREAM, 30)
    spaced(d, BW / 2 + 60, CY + 82, TAG, ImageFont.truetype(SUBF, 40), (200, 214, 200), 10); return img

def logo_frame():
    """「名画」だけを額に入れて、絵のように掛ける。"""
    f = F(LOGO_FONT, 140); tmp = ImageDraw.Draw(Image.new("RGB", (10, 10)))
    w1 = sum(tmp.textlength(ch, font=f) for ch in "名画") + 24; w2 = sum(tmp.textlength(ch, font=f) for ch in "見聞録") + 60
    tot = w1 + 80 + 40 + w2; x0 = BW / 2 - tot / 2
    def ex(c):
        rgb(c, OCHRE); rrect(c, x0 - 10, CY - 150, w1 + 100, 220, 10); c.fill()
        rgb(c, CREAM); c.rectangle(x0 + 16, CY - 124, w1 + 48, 168); c.fill()
    img = shelf_bg(ex); d = ImageDraw.Draw(img)
    spaced(d, x0 + 40 + w1 / 2, CY - 40, "名画", f, GREEN, 24)
    spaced(d, x0 + w1 + 120 + w2 / 2, CY - 40, "見聞録", f, CREAM, 30)
    spaced(d, BW / 2, CY + 120, TAG, ImageFont.truetype(SUBF, 40), (200, 214, 200), 10); return img

def logo_starry():
    """星月夜の月と渦を、題字の前のしるしにする。"""
    def ex(c):
        cx, cy, r = 760, CY - 30, 110
        rgb(c, (28, 42, 88)); c.arc(cx, cy, r, 0, 2 * math.pi); c.fill()
        rgb(c, (120, 160, 210)); c.set_line_width(12); c.arc(cx - 10, cy + 10, 52, 0.4, 5.4); c.stroke(); c.set_line_width(8); c.arc(cx - 10, cy + 10, 26, 0.8, 5.8); c.stroke()
        rgb(c, (238, 204, 80)); c.arc(cx + 55, cy - 52, 24, 0, 2 * math.pi); c.fill(); rgb(c, (28, 42, 88)); c.arc(cx + 66, cy - 60, 20, 0, 2 * math.pi); c.fill()
        rgb(c, (238, 204, 80))
        for px, py in ((-60, -60), (60, 40), (-75, 35)): c.arc(cx + px, cy + py, 7, 0, 2 * math.pi); c.fill()
    img = shelf_bg(ex); d = ImageDraw.Draw(img)
    spaced(d, 920, CY - 40, NAME, F(LOGO_FONT, 140), CREAM, 30, "l")
    spaced(d, 922, CY + 82, TAG, ImageFont.truetype(SUBF, 40), (200, 214, 200), 10, "l"); return img

def logo_portrait():
    """平面の肖像（アイコンと同じ絵）を、題字の前のしるしにする。"""
    def ex(c):
        rgb(c, CREAM); c.arc(790, CY - 20, 135, 0, 2 * math.pi); c.fill(); mini(c, "portrait", 735, CY - 100, 110, 150)
    img = shelf_bg(ex); d = ImageDraw.Draw(img)
    spaced(d, 970, CY - 40, NAME, F(LOGO_FONT, 140), CREAM, 30, "l")
    spaced(d, 972, CY + 82, TAG, ImageFont.truetype(SUBF, 40), (200, 214, 200), 10, "l"); return img

LOGOS = [("ロゴA 北斎の波が題字にかぶさる", logo_wave), ("ロゴB 「名画」を額に入れて掛ける", logo_frame),
         ("ロゴC 星月夜の月と渦のしるし", logo_starry), ("ロゴD 平面の肖像のしるし", logo_portrait)]

# ---------- ③ アイコン ----------
def dim(im, k):
    return ImageEnhance.Brightness(im).enhance(k)
def crop_sq(name, box, size=S):
    im = A.pic(name); w, h = im.size; x0, y0, x1, y1 = [int(v) for v in (box[0] * w, box[1] * h, box[2] * w, box[3] * h)]
    return im.crop((x0, y0, x1, y1)).resize((size, size), Image.LANCZOS)
def vtext(img, chars, font, fill, size, step, cx=S / 2, cy=S / 2):
    d = ImageDraw.Draw(img); y0 = cy - step * (len(chars) - 1) / 2
    for i, ch in enumerate(chars): d.text((cx, y0 + i * step), ch, font=F(font, size), fill=fill, anchor="mm")

def ic_flat_frame():
    def dr(c): rgb(c, CREAM); c.arc(S / 2, S / 2, 330, 0, 2 * math.pi); c.fill(); mini(c, "portrait", 268, 190, 264, 360)
    return cairo_img(S, S, GREEN, dr)
def ic_flat_full():
    def dr(c): mini(c, "portrait", 40, 20, 720, 860)
    return cairo_img(S, S, OLIVE, dr)
def ic_starry_text():
    img = dim(crop_sq("starry_night.jpg", (0.30, 0.0, 0.92, 1.0)), 0.55); vtext(img, "名画", LOGO_FONT, CREAM, 250, 265); return img
def ic_wave_text():
    img = dim(crop_sq("wave.jpg", (0.0, 0.0, 0.56, 1.0)), 0.6); ImageDraw.Draw(img).text((S / 2, S / 2), "画", font=F(LOGO_FONT, 440), fill=CREAM, anchor="mm"); return img
def ic_flat_starry_text():
    def dr(c): mini(c, "starry", -80, -60, 960, 920)
    img = cairo_img(S, S, (28, 42, 88), dr); vtext(img, "名画", LOGO_FONT, CREAM, 250, 265); return img
def ic_mona_text():
    img = dim(crop_sq("mona_lisa.jpg", (0.22, 0.05, 0.78, 0.43)), 0.45); vtext(img, "名画", LOGO_FONT, CREAM, 250, 265); return img

ICONS = [("アイコン1 平面の肖像（額入り）", ic_flat_frame), ("アイコン2 平面の肖像（大きく）", ic_flat_full),
         ("アイコン3 星月夜の上に「名画」", ic_starry_text), ("アイコン4 北斎の波の上に「画」", ic_wave_text),
         ("アイコン5 平面の星月夜の上に「名画」", ic_flat_starry_text), ("アイコン6 モナ・リザの上に「名画」", ic_mona_text)]

def strips(items, out, title):
    W = 1600; rowh = 300; pv = Image.new("RGB", (W, 70 + rowh * len(items)), (18, 18, 18)); d = ImageDraw.Draw(pv)
    f = ImageFont.truetype("/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc", 28)
    d.text((30, 18), title, font=f, fill=(255, 255, 255))
    for k, (t, im) in enumerate(items):
        y = 70 + k * rowh; d.text((30, y), t, font=f, fill=(200, 200, 200))
        st = im.crop((0, A.SAFE[1], BW, A.SAFE[3])).resize((W - 60, int((W - 60) * 423 / 2560))); pv.paste(st, (30, y + 42))
    pv.save(out, quality=90)

def icon_sheet(items, out):
    W = 1600; pv = Image.new("RGB", (W, 900), (18, 18, 18)); d = ImageDraw.Draw(pv)
    f = ImageFont.truetype("/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc", 24)
    d.text((30, 18), "アイコン6案（大・中・小。丸く切って表示）", font=f, fill=(255, 255, 255))
    for k, (t, im) in enumerate(items):
        x = 30 + (k % 3) * 520; y = 70 + (k // 3) * 410
        d.text((x, y), t, font=f, fill=(200, 200, 200))
        for s_, dx, dy in ((280, 0, 40), (88, 300, 120), (44, 410, 142)):
            i2 = im.resize((s_, s_), Image.LANCZOS); m = Image.new("L", (s_, s_), 0); ImageDraw.Draw(m).ellipse([0, 0, s_ - 1, s_ - 1], fill=255); pv.paste(i2, (x + dx, y + dy), m)
    pv.save(out, quality=90)

if __name__ == "__main__":
    out = sys.argv[1]; os.makedirs(out, exist_ok=True)
    fb = [(t, font_banner(fn, sz)) for t, fn, sz in FONTS]
    strips(fb, os.path.join(out, "1_題字の字体8種.jpg"), "① 題字の字体8種（案4のバナー・パソコンの帯）")
    lg = [(t, f()) for t, f in LOGOS]
    strips(lg, os.path.join(out, "2_ロゴ4案.jpg"), "② 名画のオマージュのロゴ4案（字体は今の Zen Old Mincho）")
    ic = [(t, f()) for t, f in ICONS]; icon_sheet(ic, os.path.join(out, "3_アイコン6案.jpg"))
    for t, im in lg: im.save(os.path.join(out, t.split()[0] + "_バナー.png"))
    for t, im in ic: im.save(os.path.join(out, t.split()[0] + ".png"))
    print("ok")
