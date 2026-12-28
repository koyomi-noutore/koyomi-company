"""チャンネルのアイコンとバナーの試作（2026-12-28）。名前の候補：名画見聞録／名画探訪会。
YouTubeの規格：アイコン 800x800（丸く切られる）、バナー 2560x1440（どの画面でも見える範囲は中央の 1546x423）。
絵はすべて著作権の切れた名画（src/ と work/free/）。字体は Shippori Mincho B1（SIL OFL。ロゴに使ってよい。google/fonts の ofl/shipporiminchob1 から /home/claude/fonts に取る）。
使い方：python3 -I scripts/channel_art.py <出力フォルダ>
"""
import os, sys, math
import numpy as np, cv2
from PIL import Image, ImageDraw, ImageFont, ImageFilter

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FONT = os.path.expanduser("/home/claude/fonts/ShipporiMinchoB1-ExtraBold.ttf")
BG = (17, 14, 11); GOLD = (216, 184, 106); GOLD_D = (150, 118, 58); CREAM = (240, 232, 214)
BW, BH = 2560, 1440; SAFE = (507, 509, 2053, 932)  # 中央 1546x423

def pic(name):
    for d in ("src", "work/free/L01"):
        p = os.path.join(ROOT, d, name)
        if os.path.exists(p): return Image.open(p).convert("RGB")
    raise FileNotFoundError(name)

def font(sz): return ImageFont.truetype(FONT, sz)

def wall(w, h, seed=1):
    """暗い壁。ほんの少しのむらと、周りを暗くする。"""
    rng = np.random.default_rng(seed)
    n = cv2.resize(rng.normal(0, 1, (h // 40 + 2, w // 40 + 2)).astype(np.float32), (w, h), interpolation=cv2.INTER_CUBIC)
    base = np.array(BG, np.float32)[None, None, :] * (1 + 0.10 * n[..., None])
    yy, xx = np.mgrid[0:h, 0:w]; r = np.sqrt(((xx - w / 2) / (w / 2)) ** 2 + ((yy - h / 2) / (h / 2)) ** 2)
    base *= np.clip(1.15 - 0.45 * r, 0.45, 1.2)[..., None]
    return Image.fromarray(np.clip(base, 0, 255).astype(np.uint8))

def spotlight(img, cx, cy, rx, ry, k=0.55):
    a = np.asarray(img).astype(np.float32); h, w = a.shape[:2]
    yy, xx = np.mgrid[0:h, 0:w]; d = ((xx - cx) / rx) ** 2 + ((yy - cy) / ry) ** 2
    g = 1 + k * np.exp(-d * 1.6)
    warm = np.array([1.0, 0.93, 0.80], np.float32)
    a = a * (1 + (g[..., None] - 1) * warm)
    return Image.fromarray(np.clip(a, 0, 255).astype(np.uint8))

def framed(im, h, frame=0.07, mat=0.0):
    """金の額に入れた絵を返す（高さ h）。"""
    w = int(im.width * h / im.height); im = im.resize((w, h), Image.LANCZOS)
    f = max(6, int(h * frame)); m = int(h * mat)
    W, H = w + 2 * (f + m), h + 2 * (f + m)
    out = Image.new("RGB", (W, H), (120, 92, 46)); d = ImageDraw.Draw(out)
    for i in range(f):  # 額のふくらみ（内側ほど明るい）
        t = i / f; c = tuple(int(GOLD_D[j] + (GOLD[j] - GOLD_D[j]) * (0.5 - 0.5 * math.cos(math.pi * t))) for j in range(3))
        d.rectangle([i, i, W - 1 - i, H - 1 - i], outline=c)
    d.rectangle([f - 2, f - 2, W - f + 1, H - f + 1], outline=(70, 52, 26), width=2)
    if m: d.rectangle([f, f, W - f - 1, H - f - 1], fill=(225, 214, 190))
    out.paste(im, (f + m, f + m)); return out

def shadowed(canvas, piece, x, y, blur=18, off=(10, 16), alpha=0.65):
    sh = Image.new("L", (piece.width + 80, piece.height + 80), 0); ImageDraw.Draw(sh).rectangle([40, 40, 40 + piece.width, 40 + piece.height], fill=int(255 * alpha))
    sh = sh.filter(ImageFilter.GaussianBlur(blur))
    canvas.paste((0, 0, 0), (x - 40 + off[0], y - 40 + off[1]), sh); canvas.paste(piece, (x, y))

def text_c(d, xy, s, sz, fill, spacing=0, anchor="mm"):
    f = font(sz)
    if not spacing: d.text(xy, s, font=f, fill=fill, anchor=anchor); return
    ws = [d.textlength(c, font=f) for c in s]; tot = sum(ws) + spacing * (len(s) - 1)
    x = xy[0] - tot / 2
    for c, w_ in zip(s, ws):
        d.text((x + w_ / 2, xy[1]), c, font=f, fill=fill, anchor="mm"); x += w_ + spacing

def gold_text(img, xy, s, sz, spacing=0):
    """金の文字：縦に明暗をつけ、うっすら光らせる。"""
    W, H = img.size; m = Image.new("L", (W, H), 0); text_c(ImageDraw.Draw(m), xy, s, sz, 255, spacing)
    glow = m.filter(ImageFilter.GaussianBlur(sz * 0.18))
    grad = np.zeros((H, W, 3), np.float32); y0 = xy[1] - sz * 0.55; y1 = xy[1] + sz * 0.55
    t = np.clip((np.arange(H) - y0) / max(y1 - y0, 1), 0, 1)[:, None]
    top, mid, bot = np.array([246, 226, 160]), np.array(GOLD), np.array([168, 128, 62])
    col = np.where(t < 0.5, top + (mid - top) * (t * 2), mid + (bot - mid) * ((t - 0.5) * 2))
    grad[:] = col[:, None, :] if col.ndim == 2 else col
    a = np.asarray(img).astype(np.float32); g = np.asarray(glow).astype(np.float32)[..., None] / 255 * 0.35; mm = np.asarray(m).astype(np.float32)[..., None] / 255
    a = a * (1 - g) + np.array(GOLD, np.float32) * g
    a = a * (1 - mm) + grad * mm
    return Image.fromarray(np.clip(a, 0, 255).astype(np.uint8))

def rule(d, cx, y, half, fill=GOLD, dot=True):
    d.line([cx - half, y, cx - 14, y], fill=fill, width=2); d.line([cx + 14, y, cx + half, y], fill=fill, width=2)
    if dot: d.polygon([(cx, y - 7), (cx + 7, y), (cx, y + 7), (cx - 7, y)], fill=fill)

TAG = "教科書に載らない、名画の話。"

# ---------------- 名画見聞録：旅の記録帳 ----------------
def map_lines(img, cx, cy, R, a=0.10):
    """古い地図の経線・緯線と方位の線（ごく薄く）。"""
    ov = Image.new("L", img.size, 0); d = ImageDraw.Draw(ov)
    for k in range(-5, 6):
        rx = abs(R * math.cos(math.radians(k * 15))) if k else 1
        d.ellipse([cx - rx, cy - R, cx + rx, cy + R], outline=255, width=2)
    for k in range(-5, 6):
        y = cy + R * math.sin(math.radians(k * 15)); hw = R * math.cos(math.radians(k * 15))
        d.line([cx - hw, y, cx + hw, y], fill=255, width=2)
    d.ellipse([cx - R, cy - R, cx + R, cy + R], outline=255, width=3)
    for ang in range(0, 360, 45):
        L = R * (1.35 if ang % 90 == 0 else 1.15); d.line([cx, cy, cx + L * math.cos(math.radians(ang)), cy + L * math.sin(math.radians(ang))], fill=255, width=1)
    a_ = np.asarray(ov).astype(np.float32)[..., None] / 255 * a; base = np.asarray(img).astype(np.float32)
    return Image.fromarray(np.clip(base * (1 - a_) + np.array(GOLD, np.float32) * a_, 0, 255).astype(np.uint8))

def row(img, items, x0, x1, cy, gap=26, align="left"):
    """額を横に並べる。x0〜x1 に収める。"""
    k = 1.0
    while True:  # x0〜x1 に収まるまで小さくする（スマホで額の端が見えないように）
        frs = [framed(pic(n), int(h * k)) for n, h in items]
        tot = sum(f.width for f in frs) + gap * (len(frs) - 1) + 24  # 影のぶん
        if tot <= x1 - x0 or k < 0.5: break
        k *= 0.95
    x = x0 if align == "left" else (x1 - tot if align == "right" else (x0 + x1 - tot) // 2)
    for f in frs:
        shadowed(img, f, x, cy - f.height // 2); x += f.width + gap
    return x

def icon_ring(img, S, inner=True):
    d = ImageDraw.Draw(img); d.ellipse([14, 14, S - 15, S - 15], outline=GOLD, width=16)
    if inner: d.ellipse([40, 40, S - 41, S - 41], outline=GOLD_D, width=3)

def face_icon(name, box):
    S = 800; im = pic(name); w, h = im.size
    x0, y0, x1, y1 = [int(v) for v in (box[0] * w, box[1] * h, box[2] * w, box[3] * h)]
    face = im.crop((x0, y0, x1, y1)).resize((S, S), Image.LANCZOS)
    a = np.asarray(face).astype(np.float32); yy, xx = np.mgrid[0:S, 0:S]; r = np.sqrt((xx - S / 2) ** 2 + (yy - S / 2) ** 2) / (S / 2)
    a *= np.clip(1.25 - 0.45 * r, 0.6, 1.1)[..., None]
    img = Image.fromarray(np.clip(a, 0, 255).astype(np.uint8)); icon_ring(img, S); return img

def banner_kenbun():
    img = wall(BW, BH, 3); img = map_lines(img, BW // 2, BH // 2, 600, 0.10)
    cy = BH // 2
    # 帯（パソコンで見える）：スマホで見える中央（507〜2053）の外に額を置く
    row(img, [("mona_lisa.jpg", 262), ("the_scream.jpg", 232)], 24, 492, cy)
    row(img, [("pearl_earring.jpg", 236), ("napoleon.jpg", 262)], 2068, 2536, cy, align="right")
    # テレビだけで見える上と下：見て回った名画の記録
    row(img, [("wave.jpg", 200), ("starry_night.jpg", 200), ("birth_of_venus.jpg", 200), ("night_watch.jpg", 200)], 0, BW, 300, gap=60, align="center")
    row(img, [("tower_of_babel.jpg", 200), ("gleaners.jpg", 200), ("ohashi_atake.jpg", 220), ("sunflowers.jpg", 210), ("las_meninas.jpg", 210)], 0, BW, 1130, gap=60, align="center")
    img = spotlight(img, BW / 2, cy, 820, 300, 0.30)
    img = gold_text(img, (BW // 2, cy - 45), "名画見聞録", 188, spacing=30)
    d = ImageDraw.Draw(img); rule(d, BW // 2, cy + 85, 330)
    text_c(d, (BW // 2, cy + 145), TAG, 54, CREAM, spacing=6)
    return img

def icon_kenbun(kind):
    S = 800
    if kind == "絵": return face_icon("mona_lisa.jpg", (0.30, 0.10, 0.70, 0.37))
    img = wall(S, S, 5); img = map_lines(img, S // 2, S // 2, 330, 0.16); icon_ring(img, S)
    img = gold_text(img, (S // 2, 300), "名画", 150, spacing=40)
    d = ImageDraw.Draw(img); rule(d, S // 2, 420, 200)
    img = gold_text(img, (S // 2, 545), "見聞録", 165, spacing=0)
    return img

# ---------------- 名画探訪会：夜の美術館を訪ねる会 ----------------
def banner_tanbou():
    img = wall(BW, BH, 7); cy = BH // 2
    # 天井のライトの列と、床の巾木（テレビで見える）
    d = ImageDraw.Draw(img)
    for x in range(160, BW, 320):
        d.rectangle([x - 26, 0, x + 26, 18], fill=(60, 50, 36)); d.ellipse([x - 16, 10, x + 16, 34], fill=(230, 210, 160))
    for x in range(160, BW, 320): img = spotlight(img, x, 40, 120, 160, 0.8)
    d = ImageDraw.Draw(img); d.rectangle([0, 1210, BW, 1222], fill=(48, 40, 28)); d.rectangle([0, 1222, BW, BH], fill=(12, 10, 8))
    # 帯の左右に額。上からスポットライト
    for x in (130, 380, 2180, 2430): img = spotlight(img, x, cy - 120, 220, 330, 0.95)
    row(img, [("las_meninas.jpg", 250), ("mona_lisa.jpg", 280)], 24, 492, cy, gap=30)
    row(img, [("pearl_earring.jpg", 236), ("the_kiss.jpg", 220)], 2068, 2536, cy, gap=30, align="right")
    # 中央の銘板
    pw, ph = 1180, 340; px, py = BW // 2 - pw // 2, cy - ph // 2
    plate = Image.new("RGB", (pw, ph), (24, 20, 15)); pd = ImageDraw.Draw(plate)
    pd.rectangle([0, 0, pw - 1, ph - 1], outline=GOLD, width=5); pd.rectangle([16, 16, pw - 17, ph - 17], outline=GOLD_D, width=2)
    for cx_, cy_ in ((34, 34), (pw - 35, 34), (34, ph - 35), (pw - 35, ph - 35)): pd.ellipse([cx_ - 6, cy_ - 6, cx_ + 6, cy_ + 6], fill=GOLD_D)
    shadowed(img, plate, px, py, blur=24, off=(0, 18), alpha=0.8)
    img = gold_text(img, (BW // 2, cy - 45), "名画探訪会", 172, spacing=30)
    d = ImageDraw.Draw(img); rule(d, BW // 2, cy + 62, 300)
    text_c(d, (BW // 2, cy + 115), TAG, 50, CREAM, spacing=6)
    return img

def icon_tanbou(kind):
    S = 800
    if kind == "絵": return face_icon("pearl_earring.jpg", (0.20, 0.13, 0.78, 0.62))
    img = wall(S, S, 9); img = spotlight(img, S / 2, 250, 320, 380, 0.6); icon_ring(img, S)
    d = ImageDraw.Draw(img); d.rectangle([170, 200, 630, 600], outline=GOLD, width=10); d.rectangle([190, 220, 610, 580], outline=GOLD_D, width=3)
    img = gold_text(img, (S // 2, 335), "名画", 130, spacing=30)
    img = gold_text(img, (S // 2, 485), "探訪会", 120, spacing=4)
    return img

# ---------------- 見え方の確認（チャンネルページの見本） ----------------
def preview(name, banner, icon, out):
    W = 1600; pv = Image.new("RGB", (W, 1500), (15, 15, 15)); d = ImageDraw.Draw(pv); f = ImageFont.truetype("/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc", 30)
    d.text((40, 30), f"{name}：チャンネルページでの見え方（試作）", font=f, fill=(255, 255, 255))
    # パソコン：横 2560 x 423 の帯
    d.text((40, 90), "パソコン（バナーは横長の帯で表示）", font=f, fill=(180, 180, 180))
    strip = banner.crop((0, SAFE[1], BW, SAFE[3])).resize((W - 80, int((W - 80) * 423 / 2560)))
    pv.paste(strip, (40, 140)); y = 140 + strip.height + 30
    ic = icon.resize((160, 160)); mask = Image.new("L", (160, 160), 0); ImageDraw.Draw(mask).ellipse([0, 0, 159, 159], fill=255)
    pv.paste(ic, (40, y), mask)
    d.text((230, y + 30), name, font=ImageFont.truetype("/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc", 48), fill=(255, 255, 255))
    d.text((230, y + 100), TAG, font=f, fill=(170, 170, 170))
    # スマホ：中央 1546 x 423
    y += 230; d.text((40, y), "スマホ（中央だけ見える）", font=f, fill=(180, 180, 180))
    mob = banner.crop(SAFE).resize((780, int(780 * 423 / 1546))); pv.paste(mob, (40, y + 50))
    ic2 = icon.resize((110, 110)); m2 = Image.new("L", (110, 110), 0); ImageDraw.Draw(m2).ellipse([0, 0, 109, 109], fill=255)
    pv.paste(ic2, (40, y + 60 + mob.height), m2)
    # テレビ：全体
    d.text((880, y), "テレビ（全体が見える）", font=f, fill=(180, 180, 180))
    tv = banner.resize((680, int(680 * BH / BW))); pv.paste(tv, (880, y + 50))
    # 小さなアイコン（コメント欄・検索結果の大きさ）
    yy = y + 70 + max(mob.height + 120, tv.height)
    d.text((40, yy), "アイコンの小さい表示（検索結果・コメント欄）", font=f, fill=(180, 180, 180))
    for k, s in enumerate((88, 48, 32)):
        ic3 = icon.resize((s, s), Image.LANCZOS); m3 = Image.new("L", (s, s), 0); ImageDraw.Draw(m3).ellipse([0, 0, s - 1, s - 1], fill=255)
        pv.paste(ic3, (40 + k * 130, yy + 60), m3)
    pv.crop((0, 0, W, yy + 180)).save(out, quality=90)

if __name__ == "__main__":
    out = sys.argv[1]; os.makedirs(out, exist_ok=True)
    for name, bf, icf in (("名画見聞録", banner_kenbun, icon_kenbun), ("名画探訪会", banner_tanbou, icon_tanbou)):
        b = bf(); b.save(os.path.join(out, f"{name}_バナー.png"))
        for kind in ("絵", "文字"):
            i = icf(kind); i.save(os.path.join(out, f"{name}_アイコン_{kind}.png"))
            preview(name, b, i, os.path.join(out, f"{name}_見え方_アイコン{kind}.jpg"))
    print("ok")
