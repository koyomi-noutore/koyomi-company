"""名画見聞録 第6版（2026-12-28）。Ichiro の決定：アイコンは「星月夜・平面・縦」、バナーは「ロゴA」。
直すこと：①アイコンの文字は縁取りなしで、大きさなどを変えて見やすく（3案） ②バナー左の小さな北斎を「真珠の耳飾りの少女」に替える
③背景の深緑が濃く、北斎の波が目立たないので、背景の色を変えた案を比べる。
使い方：python3 -I scripts/channel_art6.py <出力フォルダ>
"""
import os, sys, math
from PIL import Image, ImageDraw, ImageFont
sys.path.insert(0, os.path.dirname(__file__))
import channel_art as A
from channel_art3 import cairo_img, rgb, mini, rrect, spaced, OCHRE, CREAM, BLUE, BW, BH, CY, S, NAME, TAG
from channel_art5 import big_wave, starry_flat, SKY, NAVY, PALE, YEL

TF = "/home/claude/fonts/ZenOldMincho-Black.ttf"; SUBF = "/home/claude/fonts/ShipporiMincho-Medium.ttf"

# ---------- バナー ----------
def pearl(c, x, y, w, h):
    """真珠の耳飾りの少女を、色と形だけにした小さな絵（額つき）。"""
    rgb(c, OCHRE); rrect(c, x - w * 0.08, y - w * 0.08, w * 1.16, h + w * 0.16, w * 0.06); c.fill()
    c.save(); c.rectangle(x, y, w, h); c.clip()
    rgb(c, (22, 20, 18)); c.paint()
    rgb(c, (176, 142, 70)); c.move_to(x + w * 0.2, y + h); c.curve_to(x + w * 0.25, y + h * 0.72, x + w * 0.75, y + h * 0.7, x + w * 0.9, y + h); c.fill()   # 黄色い服
    rgb(c, (236, 226, 204)); c.move_to(x + w * 0.42, y + h * 0.78); c.curve_to(x + w * 0.5, y + h * 0.72, x + w * 0.62, y + h * 0.74, x + w * 0.66, y + h * 0.8); c.line_to(x + w * 0.6, y + h * 0.84); c.close_path(); c.fill()  # 白い襟
    rgb(c, (226, 196, 160)); c.save(); c.translate(x + w * 0.5, y + h * 0.5); c.scale(w * 0.2, h * 0.19); c.arc(0, 0, 1, 0, 2 * math.pi); c.restore(); c.fill()   # 顔
    rgb(c, (60, 96, 160)); c.save(); c.translate(x + w * 0.45, y + h * 0.34); c.scale(w * 0.27, h * 0.13); c.arc(0, 0, 1, math.pi * 0.95, math.pi * 2.05); c.restore(); c.fill()  # 青いターバン
    rgb(c, (214, 182, 96)); c.move_to(x + w * 0.62, y + h * 0.3); c.curve_to(x + w * 0.82, y + h * 0.3, x + w * 0.86, y + h * 0.55, x + w * 0.8, y + h * 0.72); c.line_to(x + w * 0.7, y + h * 0.7); c.curve_to(x + w * 0.74, y + h * 0.5, x + w * 0.7, y + h * 0.4, x + w * 0.6, y + h * 0.36); c.close_path(); c.fill()  # 垂れた布
    rgb(c, (250, 250, 246)); c.arc(x + w * 0.42, y + h * 0.62, w * 0.04, 0, 2 * math.pi); c.fill()   # 真珠
    c.restore()

BGS = [("今の深緑", (36, 78, 70), (28, 64, 58), CREAM, (200, 214, 200)),
       ("墨", (34, 32, 30), (24, 22, 21), CREAM, (186, 180, 168)),
       ("生成り", (238, 229, 210), (214, 202, 178), (32, 30, 34), (98, 92, 84)),
       ("弁柄", (122, 54, 42), (100, 42, 32), CREAM, (226, 200, 186)),
       ("黄土", (190, 140, 66), (160, 114, 50), (24, 30, 48), (60, 52, 40)),
       ("灰茶", (98, 90, 80), (80, 73, 65), CREAM, (214, 206, 194))]

def banner(bg, shelf, fg, sub, on_wave=CREAM, sub_on_wave=(236, 230, 214), wy=CY + 80, ty=CY - 40, tagy=CY + 82, tags=40, tagf=None):
    def dr(c):
        rgb(c, shelf); c.rectangle(0, CY + 175, BW, 26); c.fill()
        pearl(c, 90, CY + 160 - 200 - 6, 170, 200)
        mini(c, "starry", 400, CY + 160 - 160 - 6, 230, 160)
        mini(c, "portrait", 2090, CY + 160 - 210 - 6, 150, 210)
        mini(c, "scream", 2300, CY + 160 - 215 - 6, 170, 215)
        big_wave(c, 830, wy, 1.0, body=BLUE, foam=CREAM if fg == CREAM else (250, 248, 240))
    img = cairo_img(BW, BH, bg, dr)
    # 文字が波に重なる所だけは生成りにする（明るい背景で文字が濃い色のとき、波の上でも読めるように）
    wave = cairo_img(BW, BH, (0, 0, 0), lambda c: big_wave(c, 830, wy, 1.0, body=(255, 255, 255), foam=(255, 255, 255))).convert("L")
    m = Image.new("L", (BW, BH), 0); dm = ImageDraw.Draw(m)
    spaced(dm, BW / 2 + 60, ty, NAME, ImageFont.truetype(TF, 140), 255, 30)
    ms = Image.new("L", (BW, BH), 0); spaced(ImageDraw.Draw(ms), BW / 2 + 60, tagy, TAG, ImageFont.truetype(tagf or SUBF, tags), 255, int(tags * 0.25))
    from PIL import ImageChops
    on_wave_m = ImageChops.multiply(m, wave); off_wave = ImageChops.subtract(m, on_wave_m)
    img.paste(fg, (0, 0), off_wave); img.paste(on_wave, (0, 0), on_wave_m)
    s_on = ImageChops.multiply(ms, wave); img.paste(sub, (0, 0), ImageChops.subtract(ms, s_on)); img.paste(sub_on_wave, (0, 0), s_on)
    return img

# ---------- アイコン ----------
def starry_clean():
    """文字が乗る中央をすっきりさせた平面の星月夜（月は右上、糸杉は左の端、渦は文字の後ろを避ける）。"""
    def dr(c):
        rgb(c, SKY); c.rectangle(0, 0, S, S * 0.66); c.fill()
        rgb(c, PALE); c.set_line_width(20)
        c.move_to(-40, 560); c.curve_to(120, 470, 200, 560, 290, 500); c.stroke()
        c.move_to(510, 500); c.curve_to(600, 430, 700, 520, 860, 450); c.stroke()
        for (x, y, r) in ((650, 150, 66), (150, 150, 30), (680, 360, 26), (110, 360, 20)):
            rgb(c, (70, 96, 160)); c.arc(x, y, r * 1.7, 0, 2 * math.pi); c.fill(); rgb(c, YEL); c.arc(x, y, r, 0, 2 * math.pi); c.fill()
        rgb(c, SKY); c.arc(676, 128, 55, 0, 2 * math.pi); c.fill()
        rgb(c, (60, 80, 120)); c.move_to(0, 540); c.curve_to(200, 500, 520, 560, S, 520); c.line_to(S, S); c.line_to(0, S); c.close_path(); c.fill()
        rgb(c, (30, 44, 70)); c.rectangle(0, 640, S, 160); c.fill()
        for k, x in enumerate(range(300, 760, 66)):
            h = 44 + (k % 3) * 12; rgb(c, (24, 30, 46)); c.rectangle(x, 650 - h, 48, h + 10); c.fill(); rgb(c, YEL); c.rectangle(x + 17, 632 - h * 0.4, 13, 13); c.fill()
        rgb(c, (16, 26, 22)); c.move_to(40, S); c.curve_to(20, 640, 90, 420, 110, 300); c.curve_to(160, 440, 190, 660, 185, S); c.close_path(); c.fill()
    return cairo_img(S, S, NAVY, dr)

def vtext(img, size, step, fill, cy=S / 2):
    d = ImageDraw.Draw(img); f = ImageFont.truetype(TF, size)
    d.text((S / 2, cy - step / 2), "名", font=f, fill=fill, anchor="mm"); d.text((S / 2, cy + step / 2), "画", font=f, fill=fill, anchor="mm"); return img

ICONS = [("アイコンA 今の絵のまま・文字を大きく（縁取りなし）", lambda: vtext(starry_flat(), 300, 300, CREAM)),
         ("アイコンB 中央をすっきりさせた絵・文字をさらに大きく", lambda: vtext(starry_clean(), 330, 320, CREAM, cy=S / 2 - 20)),
         ("アイコンC Bの絵・文字を星の黄色に", lambda: vtext(starry_clean(), 330, 320, (246, 222, 128), cy=S / 2 - 20))]

def sheets(out):
    f = ImageFont.truetype("/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc", 28); f2 = ImageFont.truetype("/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc", 22)
    # バナー
    W = 1600; rowh = 290; pv = Image.new("RGB", (W, 70 + rowh * len(BGS)), (18, 18, 18)); d = ImageDraw.Draw(pv)
    d.text((30, 18), "バナー：ロゴA・左の絵を真珠の耳飾りの少女に・背景の色6案（パソコンの帯）", font=f, fill=(255, 255, 255))
    bans = []
    for k, (t, bg, sh, fg, sub) in enumerate(BGS):
        b = banner(bg, sh, fg, sub); bans.append((t, b)); y = 70 + k * rowh
        d.text((30, y), f"背景：{t}", font=f, fill=(200, 200, 200))
        pv.paste(b.crop((0, A.SAFE[1], BW, A.SAFE[3])).resize((W - 60, int((W - 60) * 423 / 2560))), (30, y + 42))
    pv.save(os.path.join(out, "1_バナー_背景の色6案.jpg"), quality=90)
    # アイコン
    pv = Image.new("RGB", (W, 560), (18, 18, 18)); d = ImageDraw.Draw(pv)
    d.text((30, 14), "アイコン：星月夜・平面・縦（縁取りなし）3案", font=f, fill=(255, 255, 255)); ics = []
    for k, (t, fn) in enumerate(ICONS):
        im = fn(); ics.append((t, im)); x = 30 + k * 520
        d.text((x, 66), t.split()[0], font=f2, fill=(200, 200, 200)); d.text((x, 96), " ".join(t.split()[1:]), font=f2, fill=(160, 160, 160))
        for s_, dx, dy in ((330, 0, 140), (88, 350, 300), (44, 450, 322)):
            i2 = im.resize((s_, s_), Image.LANCZOS); m = Image.new("L", (s_, s_), 0); ImageDraw.Draw(m).ellipse([0, 0, s_ - 1, s_ - 1], fill=255); pv.paste(i2, (x + dx, dy), m)
    pv.save(os.path.join(out, "2_アイコン3案.jpg"), quality=90)
    for t, b in bans: b.save(os.path.join(out, f"バナー_{t}.png"))
    for t, im in ics: im.save(os.path.join(out, t.split()[0] + ".png"))

if __name__ == "__main__":
    out = sys.argv[1]; os.makedirs(out, exist_ok=True); sheets(out); print("ok")
