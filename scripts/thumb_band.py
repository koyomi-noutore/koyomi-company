"""サムネの標準（thumbnail-title.md「サムネの標準（2026-11-23）」）で、テストと比較の3案を作る。
見本 outputs/prototypes/thumb_band_001/proto.py と同じ作り方（CEOが選んだ CEO_黒帯.png・CEO_黄帯.png）。

  A＝黒帯×上①×下①、B＝黄帯×上①×下①
  C＝黄帯で、奇数の回は上②×下①、偶数の回は上①×下②（回の番号はフォルダ名の末尾）

使い方：python3 scripts/thumb_band.py <回のフォルダ> <問> <上①の強調語> <上①の残り> <C用：上②の強調語,上②の残り  または  下②（例：難問！,間違いさがし）> [出力フォルダ名=ab]
  例：python3 scripts/thumb_band.py outputs/2026-11-22_017 1 70代 の認知症予防 10分で,頭の体操
"""
import sys as _sys, pathlib as _pl; _sys.path.insert(0, str(_pl.Path(__file__).resolve().parent))
from koyomi_paths import WORK_ROOT   # 作業ファイルの置き場所（2026-12-20）
import json, re, sys
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont, ImageEnhance, ImageFilter, ImageStat

F = str(WORK_ROOT / "fonts/package/900Black/NotoSansJP_900Black.ttf")
K, WT, Y, R = (0, 0, 0), (255, 255, 255), (255, 214, 0), (230, 30, 30)
BADGE_W, BADGE_H = 0.25, 0.20   # 右下の角（動画の長さの表示）。ここに文字を置かない（2026-11-28 CEO決定）


def neutral(im, target=1.45):
    """赤みを抑える（赤÷青が target を超えたら、赤を下げ青を上げて半分ずつ寄せる）。"""
    r, g, b = ImageStat.Stat(im.resize((100, 100))).mean
    ratio = r / max(b, 1)
    if ratio <= target:
        return im
    k = (target / ratio) ** 0.5
    R_, G_, B_ = im.split()
    return Image.merge("RGB", (R_.point(lambda v: min(255, int(v * k))), G_, B_.point(lambda v: min(255, int(v / k)))))


def pics(ep, q, sat=1.15):
    a = Image.open(ep / f"q{q}_a.png").convert("RGB"); b = Image.open(ep / f"q{q}_b.png").convert("RGB")
    ans = json.loads((ep / "answers.json").read_text(encoding="utf-8"))
    A = next(x for x in ans["questions"] if x["q"] == q); W, H = a.size
    bx = [x["box_px"] for x in A["answers"]]
    x0 = min(v[0] for v in bx); y0 = min(v[1] for v in bx); x1 = max(v[2] for v in bx); y1 = max(v[3] for v in bx)
    top = 170; ph = 720 - top; pw = 636; r = pw / ph
    w = max(x1 - x0, (y1 - y0) * r) * 1.3; h = w / r
    if w > W: w, h = W, W / r
    if h > H: h, w = H, H * r
    cx = min(max((x0 + x1) / 2, w / 2), W - w / 2); cy = min(max((y0 + y1) / 2 + h * 0.08, h / 2), H - h / 2)
    box = (int(cx - w / 2), int(cy - h / 2), int(cx + w / 2), int(cy + h / 2))

    def prep(im):
        im = neutral(im).crop(box).resize((pw, ph), Image.LANCZOS)
        im = ImageEnhance.Color(im).enhance(sat); im = ImageEnhance.Contrast(im).enhance(1.15)
        return im.filter(ImageFilter.UnsharpMask(2, 130, 2))
    return prep(a), prep(a), top   # 2026-11-23 CEO決定：サムネは左右とも元の絵（違いゼロ）。サムネで答えが見つからないように


def make(out, ep, q, band, top_txt, bottom=("間違いさがし",), bottom_center=None):
    pa, pb, top = pics(ep, q)
    T = Image.new("RGB", (1280, 720), WT); T.paste(pa, (0, top)); T.paste(pb, (644, top))
    d = ImageDraw.Draw(T); d.rectangle([636, top, 644, 720], fill=(25, 25, 25)); d.rectangle([0, 0, 1280, top], fill=band)
    emph, rest = top_txt
    parts = [(emph, R, 10, WT), (rest, WT if band == K else K, 2 if band == K else 0, K)]
    f = ImageFont.truetype(F, 150)
    tw = sum(d.textlength(s, font=f) for s, *_ in parts)
    if tw > 1240:
        f = ImageFont.truetype(F, int(150 * 1240 / tw)); tw = sum(d.textlength(s, font=f) for s, *_ in parts)
    x = (1280 - tw) / 2
    for s, fill, sw, sc in parts:
        d.text((x, top / 2 + 4), s, font=f, fill=fill, anchor="lm", stroke_width=sw, stroke_fill=sc); x += d.textlength(s, font=f)
    g = Image.new("L", (1280, 220), 0); gd = ImageDraw.Draw(g)
    for i in range(220):
        gd.line([(0, i), (1280, i)], fill=int(170 * i / 220))
    T.paste(Image.new("RGB", (1280, 220), K), (0, 500), g)
    # 下の段：右下の角（右25%×下20%＝動画の長さの表示）に文字を置かない（2026-11-28 CEO決定。scripts/thumb_badge_check.py で確かめる）。
    # 文字は左から 75% の幅の中に、縁取りを含めて収める。
    if bottom_center:   # 型1：中央ぞろえ・大きさ bottom_center（x 320〜960 に収まる大きさを make_type1 が決める）
        f2 = ImageFont.truetype(F, bottom_center)
        txt = "".join(bottom)
        d.text((640, T1_CY), txt, font=f2, fill=WT, anchor="mm", stroke_width=T1_STROKE, stroke_fill=K)
        boxes = [[int(v) for v in d.textbbox((640, T1_CY), txt, font=f2, anchor="mm", stroke_width=T1_STROKE)]]
        T.save(out, quality=97, subsampling=0)   # 2026-11-29：細かい絵でJPEGの圧縮差が左右で4を超えないように
        Path(str(out) + ".text.json").write_text(json.dumps({"size": [1280, 720], "boxes": boxes, "bottom_centered": True}, ensure_ascii=False))
        return
    BL, BR = 30, int(1280 * (1 - BADGE_W)) - 30
    f2 = ImageFont.truetype(F, 158)
    bw = sum(d.textlength(s, font=f2) for s in bottom)
    if bw > BR - BL - 28:
        f2 = ImageFont.truetype(F, int(158 * (BR - BL - 28) / bw)); bw = sum(d.textlength(s, font=f2) for s in bottom)
    x = BL + 14 + (BR - BL - 28 - bw) / 2
    boxes = []
    for i, s in enumerate(bottom):
        c = Y if (len(bottom) > 1 and i == 0) else WT
        d.text((x, 618), s, font=f2, fill=c, anchor="lm", stroke_width=14, stroke_fill=K)
        bb = d.textbbox((x, 618), s, font=f2, anchor="lm", stroke_width=14); boxes.append([int(v) for v in bb])
        x += d.textlength(s, font=f2)
    T.save(out, quality=97, subsampling=0)   # 2026-11-29：細かい絵でJPEGの圧縮差が左右で4を超えないように
    Path(str(out) + ".text.json").write_text(json.dumps({"size": [1280, 720], "boxes": boxes}, ensure_ascii=False))   # 文字の位置の記録（thumb_badge_check.py が読む）


# サムネの型1（2026-11-28 CEO決定・標準）：上の黄帯「60代70代 全部見つけられる？」（60代70代を赤）、下の段は「間違いさがし」だけ。
# チャンネル名・キャラ名は入れない。右下の角に文字を置かない。
TYPE1_TOP = ("60代70代", " 全部見つけられる？")
TYPE1_BOTTOM = ("間違いさがし",)


TOP_H = 170                       # 上の帯の高さ
T1_MAXW = (320, 960)              # 型1の下の段の文字は、縁取りを含めてこの横の範囲に収める（中央ぞろえ・画面の半分以下。2026-11-28 CEO）
T1_CY = 650                       # 下の段の文字の縦の中心
T1_SIZE = 96                      # 下の段の文字の大きさ（幅が T1_MAXW に収まらなければ自動で小さくする）
T1_STROKE = 12


def subject_box(pic_path):
    """主役（顔と手に持った物）の位置。絵を作るときの記録 <絵>.subject.json の "box": [x0,y0,x1,y1]（元の絵の画素）を読む。
    記録が無ければ None（呼んだ側で答えの範囲から切り出す。主役が文字にかぶらないかは目で確かめる）。"""
    rec = Path(str(pic_path) + ".subject.json")
    if rec.exists():
        return json.loads(rec.read_text(encoding="utf-8"))["box"]
    return None


def crop_for_subject(W, H, sb, text_top, pw=636, ph=720 - TOP_H):
    """主役 sb を、上の帯の下（パネルの y=0）から下の段の文字の上（パネルの y=text_top-TOP_H）のあいだに収める切り出し（元の絵の画素の箱）。
    絵の幅いっぱいでも収まらないときは、なるべく大きく取り、主役の上を優先して入れる（切り出しを上にずらす）。"""
    r = pw / ph
    avail = (text_top - TOP_H - 12) / ph          # パネルの高さのうち、文字にかぶらない割合
    sx0, sy0, sx1, sy1 = sb
    h = max((sy1 - sy0) / avail, (sx1 - sx0) / r / 0.95)   # 主役の高さが avail に、幅がパネルに収まる切り出しの高さ
    h = min(max(h, 1), H, W / r); w = h * r
    cx = min(max((sx0 + sx1) / 2, w / 2), W - w / 2)
    y0 = sy0 - (h * avail - (sy1 - sy0)) / 2        # 主役を「帯の下〜文字の上」の中央に
    if sy1 - sy0 > h * avail:                       # 収まらないときは主役の上（顔）を帯のすぐ下に合わせる＝切り出しを上にずらす
        y0 = sy0 - h * 0.02
    y0 = min(max(y0, 0), H - h)
    return (int(cx - w / 2), int(y0), int(cx + w / 2), int(y0 + h))


def bottom_size(txt):
    """下の段の文字を中央ぞろえで、縁取りを含めて x 320〜960（画面の半分以下）に収める大きさと、その箱（2026-11-28 CEO）。"""
    probe = ImageDraw.Draw(Image.new("RGB", (10, 10)))
    size = T1_SIZE
    while True:
        f2 = ImageFont.truetype(F, size)
        bb = probe.textbbox((640, T1_CY), txt, font=f2, anchor="mm", stroke_width=T1_STROKE)
        if (bb[0] >= T1_MAXW[0] and bb[2] <= T1_MAXW[1]) or size <= 30:
            return size, bb
        size -= 2


def make_type1(out, ep, q, pic_path=None, sat=1.15):
    """型1のサムネを1枚作る（左右とも元の絵）。2026-11-28 CEO：下の段「間違いさがし」は中央ぞろえ・幅は画面の半分以下（x 320〜960）、
    主役（顔・持っている物）は上の帯と下の段のあいだに収める。主役の位置は <絵>.subject.json（絵を作るときの記録）から。
    pic_path を省くと <回>/q{q}_a.png。作ったあと thumb_same_check と thumb_badge_check で確かめるのは呼んだ側。"""
    ep = Path(ep); pic_path = Path(pic_path) if pic_path else ep / f"q{q}_a.png"
    size, bb = bottom_size(TYPE1_BOTTOM[0])
    sb = subject_box(pic_path)
    if sb is not None:
        a = Image.open(pic_path).convert("RGB")
        box = crop_for_subject(a.size[0], a.size[1], sb, bb[1])
        im = neutral(a).crop(box).resize((636, 720 - TOP_H), Image.LANCZOS)
        im = ImageEnhance.Color(im).enhance(sat); im = ImageEnhance.Contrast(im).enhance(1.15)
        im = im.filter(ImageFilter.UnsharpMask(2, 130, 2))
        global pics
        keep = pics
        pics = lambda ep_, q_, sat=1.15: (im, im, TOP_H)
        try:
            make(out, ep, q, Y, TYPE1_TOP, TYPE1_BOTTOM, bottom_center=size)
        finally:
            pics = keep
    else:
        make(out, ep, q, Y, TYPE1_TOP, TYPE1_BOTTOM, bottom_center=size)
    rec = Path(str(out) + ".text.json"); r = json.loads(rec.read_text(encoding="utf-8"))
    r.update({"type": 1, "subject_box_src": sb, "crop_src": list(box) if sb is not None else None})
    rec.write_text(json.dumps(r, ensure_ascii=False))


def main(E, q, emph, rest, c_arg, sub="ab"):
    ep = Path(E); n = int(re.search(r"_(\d+)$", ep.name).group(1)); q = int(q)
    out = ep / sub; out.mkdir(exist_ok=True)
    c = tuple(c_arg.split(","))
    top1 = (emph, rest)
    make(out / "thumb_A.jpg", ep, q, K, top1)
    make(out / "thumb_B.jpg", ep, q, Y, top1)
    if n % 2:   # 奇数の回：上の文字を比べる
        make(out / "thumb_C.jpg", ep, q, Y, c); cdesc = ("".join(c), "間違いさがし", "上の文字（BとC）")
    else:       # 偶数の回：下の段を比べる
        make(out / "thumb_C.jpg", ep, q, Y, top1, c); cdesc = (emph + rest, "".join(c), "下の段（BとC）")
    rows = [("A", "黒帯", emph + rest, "間違いさがし", "帯の色（AとB）"), ("B", "黄帯", emph + rest, "間違いさがし", "帯の色（AとB）"),
            ("C", "黄帯") + cdesc]
    md = [f"# 第{n}回 サムネ テストと比較の3案（サムネの標準 2026-11-23）", "",
          f"scripts/thumb_band.py で作成。絵は第{q}問（左右とも元の絵＝違いゼロ）、赤みを抑え、色の強め1.15倍、書体 Noto Sans JP Black。"
          f"強調語は赤＋白の縁取り。第{n}回は{'奇数' if n % 2 else '偶数'}の回なので、Cは{'上の文字' if n % 2 else '下の段'}を変える。", "",
          "| 案 | 帯 | 上の文字 | 下の段 | 比べるもの |", "|---|---|---|---|---|"] + [f"| {a} | {b} | {c_} | {d} | {e} |" for a, b, c_, d, e in rows]
    (out / "README.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    print(json.dumps(rows, ensure_ascii=False))


if __name__ == "__main__":
    main(*sys.argv[1:])


# ===== サムネの新しい標準（2026-11-30 CEO決定。knowledge/episode-checklist.md【最新・サムネの標準】）=====
# 見本：outputs/prototypes/thumb_big_2026-11-30/（v6_spot・v7_spot_black・v6_pref・v6_sil）。
# 上の帯：高さ172px・文字170px（帯の幅に収まるまで小さく）。最初の強調の語は赤。文字（字の形）は帯に収め、白い縁取りだけが帯の下にはみ出す。
#   黄帯：赤（白い縁取り）＋黒（白い縁取り）。黒帯：赤（白い縁取り）＋白（縁取りなし）。
# 下の段：120px・白文字＋黒い太い縁取り・中央ぞろえ・8文字まで（9文字以上なら止める）。右下の時間表示に少しかかるのはよい。
# 書体：CEOの指定は Noto Sans CJK JP Black。この機械には無いので、同じ書体の日本語版 NotoSansJP_900Black（F）を使う。
STD_BAND = 172
STD_TOP_SIZE = 170
STD_TOP_MAXW = 1230
STD_BOTTOM_SIZE = 120
STD_BOTTOM_STROKE = 10
STD_BOTTOM_MAX = 8
STD_BOTTOM_BASE = 702             # 下の段の字の下の端（y）
STD_COLORS = {"yellow": (255, 214, 0), "black": (20, 20, 20)}
STD_RED, STD_BLK = (220, 20, 30), (20, 20, 20)
STD_HOOK = ("全部", "見つかる？")
STD_SPOT_BOTTOM = "間違いさがし"
STD_PW = 636                      # 間違い探し：左右の絵の幅（真ん中の8pxは黒い仕切り。thumb_same_check の並べ方と同じ）


def std_band(d, band, hook):
    """上の帯を描き、記録用の箱を返す。hook＝(赤の語, 残り)。"""
    if band not in STD_COLORS:
        raise SystemExit(f"帯の色は yellow か black（{band}）")
    d.rectangle((0, 0, 1280, STD_BAND), fill=STD_COLORS[band])
    emph, rest = hook
    size = STD_TOP_SIZE
    while True:
        ft = ImageFont.truetype(F, size)
        tw = d.textlength(emph + rest, font=ft)
        bb = d.textbbox((0, 0), emph + rest, font=ft)
        h = bb[3] - bb[1]
        if (tw <= STD_TOP_MAXW and h <= STD_BAND - 8) or size <= 60:
            break
        size -= 2
    x = (1280 - tw) / 2
    y = (STD_BAND - h) / 2 - bb[1]            # 字の形を帯の上下の中央に（帯の中に収める）
    glyph_boxes, stroke_boxes = [], []
    for t, c in ((emph, STD_RED), (rest, STD_BLK)):
        if not t:
            continue
        if band == "black" and c == STD_BLK:
            d.text((x, y), t, font=ft, fill=(255, 255, 255)); sw = 0
        else:
            sw = 9
            d.text((x, y), t, font=ft, fill=c, stroke_width=sw, stroke_fill=(255, 255, 255))
        glyph_boxes.append([int(v) for v in d.textbbox((x, y), t, font=ft)])
        stroke_boxes.append([int(v) for v in d.textbbox((x, y), t, font=ft, stroke_width=sw)])
        x += d.textlength(t, font=ft)
    return {"top_size": size, "top_glyph_boxes": glyph_boxes, "top_boxes": stroke_boxes}


def std_bottom(d, txt):
    """下の段（中央ぞろえ）。8文字まで。9文字以上は止める。"""
    if len(txt) > STD_BOTTOM_MAX:
        raise SystemExit(f"下の段は{STD_BOTTOM_MAX}文字まで（「{txt}」は{len(txt)}文字。2026-11-30 CEO）")
    ft = ImageFont.truetype(F, STD_BOTTOM_SIZE)
    gb = d.textbbox((0, 0), txt, font=ft)
    x = (1280 - (gb[2] - gb[0])) / 2 - gb[0]
    y = STD_BOTTOM_BASE - gb[3]
    d.text((x, y), txt, font=ft, fill=(255, 255, 255), stroke_width=STD_BOTTOM_STROKE, stroke_fill=(0, 0, 0))
    return [int(v) for v in d.textbbox((x, y), txt, font=ft, stroke_width=STD_BOTTOM_STROKE)]


def std_bottom_top():
    """下の段の文字（縁取りを含む）の上の端 y。主役をこれより上に収める。"""
    d = ImageDraw.Draw(Image.new("RGB", (10, 10)))
    ft = ImageFont.truetype(F, STD_BOTTOM_SIZE)
    gb = d.textbbox((0, 0), STD_SPOT_BOTTOM, font=ft)
    return STD_BOTTOM_BASE - (gb[3] - gb[1]) - STD_BOTTOM_STROKE


def std_finish(T, out, kind, band, hook, bottom, extra=None):
    """帯と下の段を描いて保存し、<サムネ>.text.json（文字の箱・種類）を書く。kind＝"spot"（間違い探し）か "quiz"（文字クイズ）。"""
    d = ImageDraw.Draw(T)
    rec = {"size": [1280, 720], "std": "2026-11-30", "kind": kind, "band": band, "hook": list(hook), "bottom_text": bottom,
           "pic_type": (extra or {}).get("pic_type") or {"spot": "場面全体", "quiz": "文字カード"}.get(kind, "1つの物")}   # 絵の型（knowledge/tests.md）
    rec.update(std_band(d, band, hook))
    bb = std_bottom(d, bottom)
    rec["bottom_box"] = bb
    rec["boxes"] = rec["top_boxes"] + [bb]
    if extra:
        rec.update(extra)
    out = Path(out)
    T.save(out, quality=97, subsampling=0)
    if out.stat().st_size >= 2_000_000:
        T.save(out, quality=90, subsampling=0)
    Path(str(out) + ".text.json").write_text(json.dumps(rec, ensure_ascii=False))
    return rec


def make_std(out, ep, q=1, band="yellow", hook=STD_HOOK, bottom=STD_SPOT_BOTTOM, pic_path=None, sat=1.15):
    """間違い探しのサムネ（新しい標準）。左右とも元の絵 q{q}_a.png（違いゼロ）。
    主役（<絵>.subject.json の箱）を上の帯の下〜下の段の文字の上に収める。記録が無ければ今の切り出し（答えの範囲から。pics と同じ）。"""
    ep = Path(ep); pic_path = Path(pic_path) if pic_path else ep / f"q{q}_a.png"
    a = Image.open(pic_path).convert("RGB")
    ph = 720 - STD_BAND
    sb = subject_box(pic_path)
    if sb is not None:
        box = crop_for_subject(a.size[0], a.size[1], sb, std_bottom_top() - (STD_BAND - TOP_H), pw=STD_PW, ph=ph)
    else:   # 今の切り出し（pics と同じ：答えの範囲を少し広げ、縦は少し下へ）
        ans = json.loads((ep / "answers.json").read_text(encoding="utf-8"))
        A = next(x for x in ans["questions"] if x["q"] == q); W, H = a.size
        bx = [x["box_px"] for x in A["answers"]]
        x0 = min(v[0] for v in bx); y0 = min(v[1] for v in bx); x1 = max(v[2] for v in bx); y1 = max(v[3] for v in bx)
        r = STD_PW / ph
        w = max(x1 - x0, (y1 - y0) * r) * 1.3; h = w / r
        if w > W: w, h = W, W / r
        if h > H: h, w = H, H * r
        cx = min(max((x0 + x1) / 2, w / 2), W - w / 2); cy = min(max((y0 + y1) / 2 + h * 0.08, h / 2), H - h / 2)
        box = (int(cx - w / 2), int(cy - h / 2), int(cx + w / 2), int(cy + h / 2))
    im = neutral(a).crop(box).resize((STD_PW, ph), Image.LANCZOS)
    im = ImageEnhance.Color(im).enhance(sat); im = ImageEnhance.Contrast(im).enhance(1.15)
    im = im.filter(ImageFilter.UnsharpMask(2, 130, 2))
    T = Image.new("RGB", (1280, 720), WT)
    T.paste(im, (0, STD_BAND)); T.paste(im, (1280 - STD_PW, STD_BAND))
    ImageDraw.Draw(T).rectangle([STD_PW, STD_BAND, 1280 - STD_PW, 720], fill=(30, 30, 30))
    return std_finish(T, out, "spot", band, tuple(hook), bottom,
                      {"q": q, "pic": pic_path.name, "subject_box_src": sb, "crop_src": list(box)})
