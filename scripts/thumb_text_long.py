"""間違い探し以外の長尺（文字のクイズ）のサムネ（2026-12-21 CEO承認の型。knowledge/thumbnail-title.md）。
  上の黄色い帯：「種類＋全N問・N分」／真ん中：動画の中の1問そのものを大きく（答えは ○ で字数だけ見せる）／下の黒い帯：挑戦の一言。
  色は黄・黒・赤（と白）の3色。新しい絵は作らない（動画の画面の素材だけ）。右下の角（動画の長さの表示）には文字を置かない。
使い方：python3 scripts/thumb_text_long.py <spec.json> <出力.jpg>
  spec: {"band":["ひらがな十字","全40問・25分"], "bottom":"思い出せる？", "kind":"yomi|cross|mushi|chigau", ...種類ごとの項目}
    yomi  : {"word":"山葵","n":3}                  （読みの字数 n を ○ で）
    cross : {"across":"□ぶとん","down":"ひ□"}
    mushi : {"pic":"<png>","feature":[0.5,0.25],"side":0.45,"n":4}
    pref  : {"old":"讃岐","n":3}                   （答えの字数 n を ○ で。県を含む）
    chigau: {"main":"待","odd":"持","cols":4,"rows":2,"seed":3}
"""
import json, random, sys
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, str(Path(__file__).resolve().parent))
from koyomi_paths import WORK_ROOT   # noqa: E402

FONT = str(WORK_ROOT / "fonts/package/900Black/NotoSansJP_900Black.ttf")
Y, K, R, WT = (255, 214, 0), (24, 24, 24), (225, 30, 30), (255, 255, 255)
BG = (255, 252, 240)
W, H = 1280, 720
BAND, BOT = 150, 140


def F(s):
    return ImageFont.truetype(FONT, int(s))


def text(d, xy, s, size, fill, stroke=0, sf=WT, anchor="mm"):
    d.text(xy, s, font=F(size), fill=fill, stroke_width=stroke, stroke_fill=sf, anchor=anchor)


def fit(d, s, size, maxw):
    while d.textlength(s, font=F(size)) > maxw:
        size -= 2
    return size


def band(d, kind, rest):
    d.rectangle((0, 0, W, BAND), fill=Y)
    full = f"{kind}{rest}"
    size = fit(d, full, 96, 1220)
    x = (W - d.textlength(full, font=F(size))) / 2
    d.text((x, BAND / 2), kind, font=F(size), fill=R, stroke_width=8, stroke_fill=WT, anchor="lm")
    b1 = d.textbbox((x, BAND / 2), kind, font=F(size), anchor="lm")
    x += d.textlength(kind, font=F(size))
    d.text((x, BAND / 2), rest, font=F(size), fill=K, anchor="lm")
    b2 = d.textbbox((x, BAND / 2), rest, font=F(size), anchor="lm")
    return [[int(v) for v in b1], [int(v) for v in b2]]


def bottom(d, s):
    d.rectangle((0, H - BOT, W, H), fill=K)
    size = fit(d, s, 96, 640)   # 中央ぞろえで右端が x≤960（右下の角にかけない）
    text(d, (W / 2, H - BOT / 2), s, size, WT)      # 中央ぞろえ（thumb_badge_check の新しい標準の確認に合わせる。右下の時間表示に少しかかるのは許される）
    return [int(v) for v in d.textbbox((W / 2, H - BOT / 2), s, font=F(size), anchor="mm")]


def circles(d, n, y, size=92):
    s = "○" * n
    text(d, (W / 2, y), "答え： " + s, size, R, 6, WT)


def mid_yomi(d, sp):
    s = sp["word"]
    size = fit(d, s, 270, 1160)
    text(d, (W / 2, 275), s, size, K)
    circles(d, sp["n"], 510)


def mid_pref(d, sp):
    """旧国名→今の県：大きな旧国名＋「今の何県？」＋答えの字数（県を含む）を ○ で。上の帯が「むかしの国名」。"""
    text(d, (W / 2, 305), sp["old"], fit(d, sp["old"], 200, 1000), K)
    text(d, (W / 2, 455), "今の何県？", 76, K)
    circles(d, sp["n"], 540, 62)


def mid_ga(d, sp):
    """「○がつく県、2つ言える？」：大きな「字」＋がつく県、2つ言える？＋答えの県の数だけ ○○県。"""
    text(d, (W / 2, 290), f"「{sp['ji']}」", fit(d, f"「{sp['ji']}」", 230, 900), K)
    text(d, (W / 2, 450), "がつく県、2つ言える？", 70, K)
    text(d, (W / 2, 540), "答え：" + "  ".join(["○○県"] * sp["n"]), fit(d, "答え：" + "  ".join(["○○県"] * sp["n"]), 62, 1180), R, 5, WT)


def mid_cross(d, sp):
    ac, dn = list(sp["across"]), list(sp["down"])
    ia, idn = ac.index("□"), dn.index("□")
    cs = int(min(190, 1150 / len(ac), 400 / len(dn)))
    cells = [((k - ia) * cs, 0, ch) for k, ch in enumerate(ac)] + [(0, (k - idn) * cs, ch) for k, ch in enumerate(dn) if k != idn]
    cx, cy = W / 2, BAND + (H - BOT - BAND) / 2
    mid_y = cy - ((min(y for _, y, _ in cells) + max(y for _, y, _ in cells)) / 2)
    cx = W / 2 - ((min(x for x, _, _ in cells) + max(x for x, _, _ in cells)) / 2)
    for x, y, ch in cells:
        X, Y_ = cx + x, mid_y + y
        d.rounded_rectangle((X - cs / 2 + 5, Y_ - cs / 2 + 5, X + cs / 2 - 5, Y_ + cs / 2 - 5), 18, fill=WT, outline=K, width=7)
        text(d, (X, Y_), ch, cs * 0.72, K)
    X, Y_ = cx, mid_y
    d.rounded_rectangle((X - cs / 2 + 5, Y_ - cs / 2 + 5, X + cs / 2 - 5, Y_ + cs / 2 - 5), 18, fill=Y, outline=R, width=10)
    text(d, (X, Y_), "？", cs * 0.72, R)


def mid_mushi(d, sp):
    im = Image.open(sp["pic"]).convert("RGB")
    w = im.size[0]
    fx, fy = sp["feature"]
    s = sp["side"] * w
    box = (int(fx * w - s / 2), int(fy * w - s / 2), int(fx * w + s / 2), int(fy * w + s / 2))
    box = (max(0, box[0]), max(0, box[1]), min(w, box[2]), min(w, box[3]))
    crop = im.crop(box).resize((340, 340), Image.LANCZOS)
    m = Image.new("L", (340, 340), 0)
    ImageDraw.Draw(m).ellipse((0, 0, 339, 339), fill=255)
    cx, cy = 380, BAND + (H - BOT - BAND) / 2
    d.ellipse((cx - 180, cy - 180, cx + 180, cy + 180), fill=K)
    d.bitmap((0, 0), Image.new("1", (1, 1)))
    d._image.paste(crop, (int(cx - 170), int(cy - 170)), m)
    text(d, (880, cy - 110), "これ", 120, K)
    text(d, (880, cy + 10), "なーんだ？", 100, K)
    text(d, (880, cy + 120), "○" * sp["n"], 84, R, 6, WT)


def mid_chigau(d, sp):
    rnd = random.Random(sp.get("seed", 3))
    cols, rows = sp["cols"], sp["rows"]
    cw, ch = 1160 / cols, (H - BOT - BAND - 30) / rows
    odd = rnd.randrange(cols * rows)
    for i in range(cols * rows):
        x, y = 60 + (i % cols + 0.5) * cw, BAND + 15 + (i // cols + 0.5) * ch
        text(d, (x, y), sp["odd"] if i == odd else sp["main"], min(ch, cw) * 0.95, K)


def make(spec, out):
    im = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(im)
    {"ga": mid_ga, "pref": mid_pref, "yomi": mid_yomi, "cross": mid_cross, "mushi": mid_mushi, "chigau": mid_chigau}[spec["kind"]](d, spec)
    tb = band(d, *spec["band"])
    bb = bottom(d, spec["bottom"])
    im.save(out, quality=92)
    pk = {"yomi": "yomi_long", "cross": "cross_long", "mushi": "mushi_long", "chigau": "chigau_long", "pref": "pref_long", "ga": "ga_long"}[spec["kind"]]
    rec = {"size": [W, H], "std": "2026-12-21", "kind": "quiz", "band": "yellow", "hook": list(spec["band"]), "bottom_text": spec["bottom"],
           "bottom_max": max(8, len(spec["bottom"])), "bottom_box": bb, "top_glyph_boxes": tb, "top_boxes": tb, "boxes": tb + [bb],
           "puzzle_kind": pk, "answer_hidden": True, "all_same": spec["kind"] == "chigau", "type": "text_long"}
    Path(str(out) + ".text.json").write_text(json.dumps(rec, ensure_ascii=False), encoding="utf-8")
    return out


if __name__ == "__main__":
    make(json.loads(Path(sys.argv[1]).read_text(encoding="utf-8")), sys.argv[2])
