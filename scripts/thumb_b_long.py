"""予約済みの長尺のサムネのB案（2026-12-21 CEO承認のPDCA。サムネだけ入れ替える。1回に変えるのは1つ）。
A案（<回>/thumbnail.jpg）から「上の帯の言葉」だけを変える（絵・帯の色・下の段は同じ）。丸で隠す案だけは、帯の言葉と丸の1組。
  python3 scripts/thumb_b_long.py <回のフォルダ> <hook赤の語> <hook残り> <変えたものの1行> [--circle]
結果：<回>/thumb_B.jpg、<回>/thumb_B.jpg.text.json、<回>/thumb_B.md。YouTube には何も入れない。新しい絵は作らない（Vertex 0円）。
間違い探し(kind=spot)：A の記録 crop_src で同じ切り出しを作り直し、帯だけ描き直す。文字クイズ(kind=quiz)：A の画像の帯だけ描き直す。
--circle：違いの1か所（答えの1つ）を、左右の絵の同じ位置で黄色い丸（赤い縁・？）で隠す（絵は左右同じのまま）。"""
import json, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from PIL import Image, ImageDraw, ImageFont, ImageEnhance, ImageFilter
import thumb_band as TB

SW = TB.STD_PW; BAND = TB.STD_BAND; PH = 720 - BAND


def circle_pos(ep, rec, q=1):
    ans = json.loads((ep / "answers.json").read_text(encoding="utf-8"))
    A = next(x for x in ans["questions"] if x["q"] == q)
    cx0, cy0, cx1, cy1 = rec["crop_src"]
    sx, sy = SW / (cx1 - cx0), PH / (cy1 - cy0)
    bb = rec["bottom_box"]
    for a in A["answers"]:
        x0, y0, x1, y1 = a["box_px"]
        x, y = ((x0 + x1) / 2 - cx0) * sx, BAND + ((y0 + y1) / 2 - cy0) * sy
        r = int(min(max(max(x1 - x0, y1 - y0) * sx * 0.65, 58), 85))
        r = int(min(r, x - 8, SW - 8 - x, y - BAND - 8, bb[1] - 6 - y))   # 絵の中・帯の下・下の段の文字の上に収める
        if r < 34:
            continue
        # 左右の絵の同じ位置（右は 1280-SW ずらす）。右下の角（x≥960,y≥576）にかからない
        if x + (1280 - SW) + r >= 960 and y + r >= 576:
            continue
        return a, int(x), int(y), r
    raise SystemExit("丸を置ける違いの位置が無い")


def main():
    a = sys.argv[1:]
    ep = Path(a[0]); emph, rest, what = a[1], a[2], a[3]; circle = "--circle" in a
    A = Image.open(ep / "thumbnail.jpg").convert("RGB")
    rec = json.loads((ep / "thumbnail.jpg.text.json").read_text(encoding="utf-8"))
    band = rec["band"]; kind = rec["kind"]
    if kind == "spot":
        src = Image.open(ep / rec["pic"]).convert("RGB")
        im = TB.neutral(src).crop(tuple(rec["crop_src"])).resize((SW, PH), Image.LANCZOS)
        im = ImageEnhance.Color(im).enhance(1.15); im = ImageEnhance.Contrast(im).enhance(1.15)
        im = im.filter(ImageFilter.UnsharpMask(2, 130, 2))
        T = Image.new("RGB", (1280, 720), TB.WT)
        T.paste(im, (0, BAND)); T.paste(im, (1280 - SW, BAND))
        ImageDraw.Draw(T).rectangle([SW, BAND, 1280 - SW, 720], fill=(30, 30, 30))
    else:   # 文字クイズ：A の絵をそのまま使い、帯の下に残った古い縁取りを消してから帯を描き直す
        T = A.copy()
        row = T.crop((0, 182, 1280, 183))
        for y in range(BAND, 182):
            T.paste(row, (0, y))
    d = ImageDraw.Draw(T)
    extra = {}
    if circle:
        a_, x, y, r = circle_pos(ep, rec)
        ft = ImageFont.truetype(TB.F, int(r * 1.5))
        for off in (0, 1280 - SW):
            d.ellipse((x + off - r, y - r, x + off + r, y + r), fill=TB.Y, outline=TB.STD_RED, width=10)
            d.text((x + off, y + 4), "？", font=ft, fill=TB.STD_RED, anchor="mm")
        extra = {"circle": {"x": x, "y": y, "r": r, "answer_id": a_["id"], "label": a_.get("label")}}
    out = ep / "thumb_B.jpg"
    r2 = TB.std_finish(T, out, kind, band, (emph, rest), rec["bottom_text"], extra={k: rec[k] for k in ("q", "pic", "crop_src", "subject_box_src", "word", "all_same", "answer_hidden", "cross_style", "puzzle_kind") if k in rec} | extra)
    # クイズは下の段も A と同じ位置に描かれる（std_finish が描く）
    (ep / "thumb_B.md").write_text(f"{what}\n", encoding="utf-8")
    print(ep.name, band, emph + rest, "上の字の大きさ", r2["top_size"])


if __name__ == "__main__":
    main()
