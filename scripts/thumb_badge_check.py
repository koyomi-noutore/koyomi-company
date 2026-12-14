"""サムネの右下の角（動画の長さの表示が重なる所）に文字が入っていないかを確かめる（2026-11-28 CEO決定）。
使い方：python3 scripts/thumb_badge_check.py <サムネ画像> [...]
  角＝横の右25%×縦の下20%（1280×720 なら x≥960・y≥576）。
  1) 作るときの記録（<画像>.text.json の文字の箱。scripts/thumb_band.py が書く）があれば、箱が角に1画素でもかかれば不合格。
     記録が型1（"type": 1）なら、下の段の文字が中央ぞろえで、縁取りを含めて x 320〜960（画面の半分以下）に収まっているかも確かめる（2026-11-28 CEO）。
  2) 記録の有無にかかわらず画像も見る：角の中で「白・黄・赤の文字の色」で、すぐ近く（4画素以内）に黒い縁取りがある画素を数え、
     LIMIT を超えたら不合格（文字の縁取りの形。絵の雪や線だけでは、ほとんど0になる）。
  3) 新しい標準（2026-11-30 CEO。記録に "std"）：下の段は中央ぞろえ・8文字まで・画面の中に収まる。右下の時間表示に少しかかるのはよいので、
     下の段の箱が角に入るのは許し、2) の画素の判定は使わない。上の帯の字の形（縁取りを除く）は帯（高さ172px）の中に収まること。
不合格が1枚でもあれば終了コード1。make_episode.py の thumb_guard（サムネを作った直後・アップロードの前）と
youtube_upload.upload（長尺のサムネを付けるとき）、text_long.py のサムネ作成で、thumb_same_check.py と一緒に呼ぶ。"""
import json
import sys
from pathlib import Path

import numpy as np
from PIL import Image
from scipy import ndimage

BADGE_W, BADGE_H = 0.25, 0.20
LIMIT = 150      # 文字の画素の数の上限（1280×720 に直した値）


def corner(W=1280, H=720):
    return int(W * (1 - BADGE_W)), int(H * (1 - BADGE_H)), W, H


def text_pixels(im):
    a = np.asarray(im.convert("RGB").resize((1280, 720))).astype(int)
    x0, y0, x1, y1 = corner()
    c = a[y0:y1, x0:x1]
    black = c.max(axis=2) < 25
    near = ndimage.binary_dilation(black, iterations=4)
    white = c.min(axis=2) > 235
    yellow = (c[..., 0] > 230) & (c[..., 1] > 190) & (c[..., 2] < 60)
    red = (c[..., 0] > 200) & (c[..., 1] < 70) & (c[..., 2] < 70)
    return int(((white | yellow | red) & near & ~black).sum())


def check(path):
    path = Path(path)
    im = Image.open(path)
    W, H = im.size
    why = []
    rec = Path(str(path) + ".text.json")
    if rec.exists():
        r = json.loads(rec.read_text(encoding="utf-8"))
        sw, sh = r.get("size", [W, H])
        if r.get("std"):
            return check_std(r, sw, sh)
        x0, y0, x1, y1 = corner(sw, sh)
        for b in r.get("boxes", []):
            if b[2] > x0 and b[3] > y0:
                why.append(f"記録の文字の箱 {b} が右下の角（x≥{x0}・y≥{y0}）にかかる")
        if r.get("type") == 1 or r.get("bottom_centered"):   # 型1（2026-11-28 CEO）：下の段は中央ぞろえ・幅は画面の半分以下（x 320〜960 の中）
            lo, hi = sw * 0.25, sw * 0.75
            for b in [b for b in r.get("boxes", []) if b[1] > sh / 2]:
                c = (b[0] + b[2]) / 2
                if b[0] < lo or b[2] > hi:
                    why.append(f"型1の下の段の文字 {b} が x {int(lo)}〜{int(hi)}（画面の半分）からはみ出す")
                if abs(c - sw / 2) > 4:
                    why.append(f"型1の下の段の文字 {b} が中央ぞろえでない（中心 x={c:.0f}）")
    n = text_pixels(im)
    if n > LIMIT:
        why.append(f"右下の角に文字らしい画素が {n} 個（上限 {LIMIT}）")
    return not why, n, why


STD_BAND = 172
STD_BOTTOM_MAX = 8


def check_std(r, sw, sh):
    """新しい標準（2026-11-30）の記録を確かめる。戻り値は check と同じ形（文字の画素は使わないので -1）。"""
    why = []
    if r.get("kind") not in ("spot", "quiz"):
        why.append(f"種類（kind）が spot／quiz でない（{r.get('kind')}）")
    t = r.get("bottom_text", "")
    mx = r.get("bottom_max", STD_BOTTOM_MAX)     # 型B（2026-12-15 CEO：テストのため長い下の段を許す）は記録に bottom_max を書く
    if not t or len(t) > mx:
        why.append(f"下の段「{t}」が{len(t)}文字（1〜{mx}文字）")
    b = r.get("bottom_box")
    if not b:
        why.append("下の段の箱の記録がない")
    else:
        if abs((b[0] + b[2]) / 2 - sw / 2) > 4:
            why.append(f"下の段 {b} が中央ぞろえでない")
        if b[0] < 0 or b[2] > sw or b[3] > sh or b[1] < sh / 2:
            why.append(f"下の段 {b} が画面の下半分の中に収まらない")
    tops = r.get("top_glyph_boxes") or []
    if not tops:
        why.append("上の帯の文字の記録がない")
    for g in tops:
        if g[1] < 0 or g[3] > STD_BAND or g[0] < 0 or g[2] > sw:
            why.append(f"上の帯の字 {g} が帯（高さ{STD_BAND}）からはみ出す")
    if r.get("band") not in ("yellow", "black"):
        why.append(f"帯の色が yellow／black でない（{r.get('band')}）")
    # 2026-11-30 CEO：間違い探し（絵）以外のクイズは、サムネに答え（違う方）を載せない
    if r.get("kind") == "quiz":
        if r.get("puzzle_kind") in HIDE_KINDS and not r.get("answer_hidden"):
            why.append(f"答えがサムネに出ている（{r.get('puzzle_kind')}）")
        if r.get("puzzle_kind") in SAME_KINDS and not r.get("all_same"):
            why.append(f"どれが違う系（{r.get('puzzle_kind')}）のサムネが、すべて一致した絵でない（？の枠や動画の問題をそのまま使わない）")
        for k in ("odd", "odd_word", "answer", "a"):
            if r.get(k):
                why.append(f"サムネの記録に答え（{k}={r.get(k)}）がある。答えはサムネに載せない")
    return not why, -1, why


SAME_KINDS = ("kanji_long", "chigau_long")   # どれが違う系：サムネはすべて一致した絵（2026-11-30 CEO）
HIDE_KINDS = ("yomi_long", "kanji_long", "chigau_long", "pref_long", "sil_long", "cross_long", "mushi_long")


if __name__ == "__main__":
    bad = 0
    for f in sys.argv[1:]:
        ok, n, why = check(f)
        print(("合格 " if ok else "不合格（右下の角に文字） ") + f + f"  文字の画素={n}" + ("" if ok else "  " + "／".join(why)))
        bad += not ok
    sys.exit(1 if bad else 0)
