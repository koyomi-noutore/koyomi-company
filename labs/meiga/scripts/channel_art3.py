"""チャンネルのアイコンとバナー 第3版：参考チャンネルの型を「名画見聞録」に当てはめた5案（2026-12-28）。
Ichiro：シックで大人向け、文字と背景で勝負。キラキラ（金の光・額の装飾）は不要。名画のチャンネルだと分かること。2Dのアイコニックな案も見たい。
案：1 一字の印（社會部部長）／2 文字の窓（考えすぎる葦）／3 余白と線画（Motocrab）／4 平面のアイコン（Geography Now・Kurzgesagt）／5 黒地の太い文字（Great Art Explained）
絵は著作権の切れた名画だけ。案4の小さな絵は、名画を色と形だけに単純化して自分で描いたもの。
使い方：python3 -I scripts/channel_art3.py <出力フォルダ>
"""
import os, sys, math
import numpy as np, cairocffi as cairo
from PIL import Image, ImageDraw, ImageFont
sys.path.insert(0, os.path.dirname(__file__))
import channel_art as A

FD = "/home/claude/fonts"
MIN_B = os.path.join(FD, "ZenOldMincho-Black.ttf"); MIN = os.path.join(FD, "ZenOldMincho-SemiBold.ttf"); SUBF = os.path.join(FD, "ShipporiMincho-Medium.ttf")
BW, BH = 2560, 1440; CY = BH // 2; S = 800
NAME = "名画見聞録"; TAG = "教科書に載らない、名画の話。"

def F(p, s): return ImageFont.truetype(p, s)
def spaced(d, cx, cy, s, f, fill, sp, anchor_x="c"):
    ws = [d.textlength(c, font=f) for c in s]; tot = sum(ws) + sp * (len(s) - 1)
    x = cx - tot / 2 if anchor_x == "c" else cx
    for c, w in zip(s, ws): d.text((x + w / 2, cy), c, font=f, fill=fill, anchor="mm"); x += w + sp
    return tot

def cairo_img(w, h, bg, draw):
    surf = cairo.ImageSurface(cairo.FORMAT_RGB24, w, h); c = cairo.Context(surf)
    c.set_source_rgb(*[v / 255 for v in bg]); c.paint(); draw(c)
    a = np.ndarray((h, w, 4), np.uint8, surf.get_data())[..., :3][..., ::-1].copy()
    return Image.fromarray(a)

def rgb(c, col, a=1.0): c.set_source_rgba(col[0] / 255, col[1] / 255, col[2] / 255, a)

# ---------- 1 一字の印（社會部部長の型） ----------
AI = (30, 46, 76); WHITE = (240, 236, 228)
def seal(c, cx, cy, r, col, lw):
    """四角の印の枠と、四隅の雷文（かぎ形）の飾り。"""
    rgb(c, col); c.set_line_width(lw); c.rectangle(cx - r, cy - r, 2 * r, 2 * r); c.stroke()
    k = r * 0.22
    for sx, sy in ((-1, -1), (1, -1), (-1, 1), (1, 1)):
        x0, y0 = cx + sx * (r - lw * 2.2), cy + sy * (r - lw * 2.2)
        c.move_to(x0, y0 - sy * k); c.line_to(x0, y0); c.line_to(x0 - sx * k, y0)
        c.move_to(x0 - sx * k * 0.45, y0); c.line_to(x0 - sx * k * 0.45, y0 - sy * k * 0.55); c.line_to(x0, y0 - sy * k * 0.55)
    c.set_line_width(lw * 0.6); c.stroke()

def p1_icon():
    img = cairo_img(S, S, AI, lambda c: seal(c, S / 2, S / 2, 250, WHITE, 14)); d = ImageDraw.Draw(img)
    d.text((S / 2, S / 2 - 8), "画", font=F(MIN_B, 330), fill=WHITE, anchor="mm"); return img
def p1_banner():
    img = cairo_img(BW, BH, AI, lambda c: seal(c, 820, CY - 10, 120, WHITE, 8)); d = ImageDraw.Draw(img)
    d.text((820, CY - 14), "画", font=F(MIN_B, 160), fill=WHITE, anchor="mm")
    spaced(d, 1010, CY - 40, NAME, F(MIN, 130), WHITE, 34, "l")
    spaced(d, 1012, CY + 75, TAG, F(SUBF, 40), (170, 180, 200), 10, "l"); return img

# ---------- 2 文字の窓（考えすぎる葦の型）：「名画」の字の中に名画が見える ----------
PAPER = (240, 237, 230); INK = (28, 26, 24)
def grid(c, w, h, step, col=(210, 206, 198)):
    rgb(c, col); c.set_line_width(1)
    for x in range(0, w, step): c.move_to(x + .5, 0); c.line_to(x + .5, h)
    for y in range(0, h, step): c.move_to(0, y + .5); c.line_to(w, y + .5)
    c.stroke()
def painted_text(img, xy, s, font, painting, sp=0):
    """文字の形で名画を切り抜いて置く。"""
    m = Image.new("L", img.size, 0); dm = ImageDraw.Draw(m); spaced(dm, xy[0], xy[1], s, font, 255, sp)
    bb = m.getbbox(); pic = A.pic(painting)
    pw, ph = bb[2] - bb[0], bb[3] - bb[1]; k = max(pw / pic.width, ph / pic.height)
    pic = pic.resize((int(pic.width * k) + 2, int(pic.height * k) + 2), Image.LANCZOS)
    layer = Image.new("RGB", img.size); layer.paste(pic, (bb[0] - (pic.width - pw) // 2, bb[1] - (pic.height - ph) // 2))
    img.paste(layer, (0, 0), m)
def p2_icon():
    img = cairo_img(S, S, PAPER, lambda c: grid(c, S, S, 40)); painted_text(img, (S / 2, S / 2 - 10), "画", F(MIN_B, 470), "starry_night.jpg"); return img
def p2_banner():
    img = cairo_img(BW, BH, PAPER, lambda c: grid(c, BW, BH, 48)); d = ImageDraw.Draw(img); f = F(MIN_B, 170)
    w1 = sum(d.textlength(ch, font=f) for ch in "名画") + 30; w2 = sum(d.textlength(ch, font=f) for ch in "見聞録") + 60
    x0 = BW / 2 - (w1 + w2 + 30) / 2
    painted_text(img, (x0 + w1 / 2, CY - 40), "名画", f, "starry_night.jpg", 30)
    spaced(ImageDraw.Draw(img), x0 + w1 + 30 + w2 / 2, CY - 40, "見聞録", f, INK, 30)
    spaced(ImageDraw.Draw(img), BW / 2, CY + 92, TAG, F(SUBF, 40), (90, 86, 80), 12); return img

# ---------- 3 余白と線画（Motocrabの型） ----------
def viewer(c, x, y, s, col, lw):
    """額の前に立つ人の線画（自分で描いた単純な形）。x,y は足元。"""
    rgb(c, col); c.set_line_width(lw)
    c.rectangle(x + s * 0.55, y - s * 2.05, s * 1.15, s * 1.45); c.stroke()              # 額
    c.set_line_width(lw * 0.6); c.rectangle(x + s * 0.66, y - s * 1.93, s * 0.93, s * 1.21); c.stroke()
    c.set_line_width(lw)
    c.arc(x, y - s * 1.32, s * 0.11, 0, 2 * math.pi); c.fill()                                 # 頭
    c.move_to(x, y - s * 1.2); c.line_to(x, y - s * 0.55); c.stroke()                          # 胴
    c.move_to(x, y - s * 0.55); c.line_to(x - s * 0.1, y); c.move_to(x, y - s * 0.55); c.line_to(x + s * 0.1, y); c.stroke()
    c.move_to(x, y - s * 1.05); c.line_to(x - s * 0.08, y - s * 0.75); c.move_to(x, y - s * 1.05); c.line_to(x + s * 0.06, y - s * 0.78); c.stroke()
    c.move_to(x - s * 0.6, y + lw); c.line_to(x + s * 1.9, y + lw); c.set_line_width(lw * 0.5); c.stroke()  # 床
def p3_icon():
    return cairo_img(S, S, PAPER, lambda c: viewer(c, 270, 610, 230, INK, 9))
def p3_banner():
    img = cairo_img(BW, BH, PAPER, lambda c: viewer(c, 720, CY + 165, 158, INK, 6)); d = ImageDraw.Draw(img)
    spaced(d, 1080, CY - 40, NAME, F(MIN, 130), INK, 34, "l")
    d.line([1082, CY + 40, 1180, CY + 40], fill=(176, 58, 46), width=4)
    spaced(d, 1082, CY + 95, TAG, F(SUBF, 40), (90, 86, 80), 10, "l"); return img

# ---------- 4 平面のアイコン（Geography Now・Kurzgesagtの型） ----------
GREEN = (36, 78, 70); OCHRE = (214, 162, 76); CREAM = (244, 236, 218); DARK = (40, 32, 28); OLIVE = (120, 132, 92); BLUE = (40, 80, 140)
def rrect(c, x, y, w, h, r):
    c.new_sub_path(); c.arc(x + w - r, y + r, r, -math.pi / 2, 0); c.arc(x + w - r, y + h - r, r, 0, math.pi / 2)
    c.arc(x + r, y + h - r, r, math.pi / 2, math.pi); c.arc(x + r, y + r, r, math.pi, 1.5 * math.pi); c.close_path()
def mini(c, kind, x, y, w, h):
    """名画を色と形だけに単純化した小さな絵（額つき）。"""
    rgb(c, OCHRE); rrect(c, x - w * 0.08, y - w * 0.08, w * 1.16, h + w * 0.16, w * 0.06); c.fill()
    c.save(); c.rectangle(x, y, w, h); c.clip()
    if kind == "portrait":   # 肖像（モナ・リザを思わせる単純な形）
        rgb(c, OLIVE); c.paint(); rgb(c, (150, 160, 120)); c.rectangle(x, y + h * 0.55, w, h * 0.45); c.fill()
        rgb(c, DARK); c.move_to(x + w * 0.12, y + h); c.curve_to(x + w * 0.15, y + h * 0.62, x + w * 0.85, y + h * 0.62, x + w * 0.88, y + h); c.fill()
        rgb(c, DARK); c.arc(x + w / 2, y + h * 0.36, w * 0.25, math.pi, 2 * math.pi); c.rectangle(x + w * 0.25, y + h * 0.36, w * 0.5, h * 0.3); c.fill()
        rgb(c, CREAM); c.save(); c.translate(x + w / 2, y + h * 0.42); c.scale(w * 0.125, h * 0.13); c.arc(0, 0, 1, 0, 2 * math.pi); c.restore(); c.fill()
    elif kind == "wave":
        rgb(c, CREAM); c.paint(); rgb(c, BLUE)
        c.move_to(x, y + h); c.curve_to(x + w * 0.1, y + h * 0.3, x + w * 0.55, y + h * 0.05, x + w * 0.62, y + h * 0.35)
        c.curve_to(x + w * 0.5, y + h * 0.3, x + w * 0.42, y + h * 0.6, x + w * 0.6, y + h * 0.75); c.line_to(x + w, y + h); c.close_path(); c.fill()
        rgb(c, (250, 250, 250)); c.arc(x + w * 0.6, y + h * 0.36, w * 0.05, 0, 2 * math.pi); c.fill()
        rgb(c, (150, 160, 170)); c.move_to(x + w * 0.72, y + h * 0.78); c.line_to(x + w * 0.8, y + h * 0.6); c.line_to(x + w * 0.88, y + h * 0.78); c.close_path(); c.fill()
    elif kind == "starry":
        rgb(c, (28, 42, 88)); c.paint(); rgb(c, (238, 204, 80))
        for (px, py, r) in ((0.8, 0.2, 0.09), (0.3, 0.25, 0.05), (0.55, 0.15, 0.04), (0.15, 0.12, 0.035)): c.arc(x + w * px, y + h * py, w * r, 0, 2 * math.pi); c.fill()
        rgb(c, (120, 160, 210)); c.set_line_width(w * 0.04); c.arc(x + w * 0.45, y + h * 0.42, w * 0.14, 0.3, 5.2); c.stroke()
        rgb(c, (20, 30, 24)); c.move_to(x + w * 0.12, y + h); c.curve_to(x + w * 0.1, y + h * 0.6, x + w * 0.2, y + h * 0.3, x + w * 0.22, y + h * 0.25); c.curve_to(x + w * 0.3, y + h * 0.5, x + w * 0.3, y + h * 0.8, x + w * 0.32, y + h); c.fill()
        rgb(c, (40, 60, 70)); c.rectangle(x, y + h * 0.8, w, h * 0.2); c.fill()
    elif kind == "sun":
        rgb(c, (60, 110, 130)); c.paint(); rgb(c, (226, 120, 60)); c.arc(x + w * 0.5, y + h * 0.45, w * 0.12, 0, 2 * math.pi); c.fill()
        rgb(c, (90, 140, 150)); c.rectangle(x, y + h * 0.6, w, h * 0.4); c.fill()
        rgb(c, (30, 50, 60)); c.move_to(x + w * 0.3, y + h * 0.8); c.line_to(x + w * 0.45, y + h * 0.8); c.line_to(x + w * 0.4, y + h * 0.86); c.close_path(); c.fill()
    elif kind == "scream":
        rgb(c, (220, 110, 50)); c.paint(); rgb(c, (40, 70, 110)); c.rectangle(x, y + h * 0.45, w, h * 0.55); c.fill()
        rgb(c, (150, 90, 50)); c.move_to(x, y + h); c.line_to(x + w, y + h * 0.55); c.line_to(x + w, y + h * 0.65); c.line_to(x + w * 0.2, y + h); c.close_path(); c.fill()
        rgb(c, (225, 205, 160)); c.save(); c.translate(x + w * 0.42, y + h * 0.62); c.scale(w * 0.09, h * 0.11); c.arc(0, 0, 1, 0, 2 * math.pi); c.restore(); c.fill()
    c.restore()
def p4_icon():
    def dr(c):
        rgb(c, CREAM); c.arc(S / 2, S / 2, 330, 0, 2 * math.pi); c.fill()
        mini(c, "portrait", 268, 190, 264, 360)
    return cairo_img(S, S, GREEN, dr)
def p4_banner():
    def dr(c):
        rgb(c, (28, 64, 58)); c.rectangle(0, CY + 175, BW, 26); c.fill()       # 棚
        for kind, x, w, h in (("wave", 70, 260, 175), ("starry", 400, 230, 160), ("portrait", 2090, 150, 210), ("scream", 2300, 170, 215)):
            mini(c, kind, x, CY + 160 - h - 6, w, h)
    img = cairo_img(BW, BH, GREEN, dr); d = ImageDraw.Draw(img)
    spaced(d, BW / 2, CY - 40, NAME, F(MIN_B, 140), CREAM, 34)
    spaced(d, BW / 2, CY + 80, TAG, F(SUBF, 40), (200, 214, 200), 10); return img

# ---------- 5 黒地の太い文字（Great Art Explainedの型） ----------
RED = (196, 54, 42)
def p5_icon():
    img = Image.new("RGB", (S, S), (14, 14, 14)); d = ImageDraw.Draw(img)
    d.rectangle([178, 250, 196, 552], fill=RED)
    d.text((222, 330), "名画", font=F(MIN_B, 180), fill=WHITE, anchor="lm")
    d.text((226, 480), "見聞録", font=F(MIN_B, 118), fill=WHITE, anchor="lm"); return img
def p5_banner():
    img = Image.new("RGB", (BW, BH), (14, 14, 14)); d = ImageDraw.Draw(img)
    d.rectangle([700, CY - 110, 716, CY + 110], fill=RED)
    spaced(d, 750, CY - 30, NAME, F(MIN_B, 150), WHITE, 24, "l")
    spaced(d, 754, CY + 85, TAG, F(SUBF, 40), (170, 170, 170), 10, "l"); return img

PLANS = [("案1 一字の印（社會部部長の型）", p1_icon, p1_banner), ("案2 文字の窓（考えすぎる葦の型）", p2_icon, p2_banner),
         ("案3 余白と線画（Motocrabの型）", p3_icon, p3_banner), ("案4 平面のアイコン（Geography Now・Kurzgesagtの型）", p4_icon, p4_banner),
         ("案5 黒地の太い文字（Great Art Explainedの型）", p5_icon, p5_banner)]

def sheet(items, out):
    """5案を1枚に：パソコンの帯（横2560×423）と、丸いアイコン（大・小）。"""
    W = 1600; rowh = 360; pv = Image.new("RGB", (W, 60 + rowh * len(items)), (18, 18, 18)); d = ImageDraw.Draw(pv)
    f = ImageFont.truetype("/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc", 28)
    for k, (title, ic, bn) in enumerate(items):
        y = 30 + k * rowh; d.text((30, y), title, font=f, fill=(235, 235, 235))
        strip = bn.crop((0, A.SAFE[1], BW, A.SAFE[3])).resize((1250, int(1250 * 423 / 2560))); pv.paste(strip, (30, y + 50))
        for s_, xx, yy in ((200, 1320, y + 50), (64, 1340, y + 270), (36, 1430, y + 284)):
            i2 = ic.resize((s_, s_), Image.LANCZOS); m = Image.new("L", (s_, s_), 0); ImageDraw.Draw(m).ellipse([0, 0, s_ - 1, s_ - 1], fill=255); pv.paste(i2, (xx, yy), m)
    pv.save(out, quality=90)

if __name__ == "__main__":
    out = sys.argv[1]; os.makedirs(out, exist_ok=True); items = []
    for title, fi, fb in PLANS:
        ic, bn = fi(), fb(); key = title.split()[0]
        ic.save(os.path.join(out, f"{key}_アイコン.png")); bn.save(os.path.join(out, f"{key}_バナー.png")); items.append((title, ic, bn))
    sheet(items, os.path.join(out, "名画見聞録_デザイン5案.jpg")); print("ok")
