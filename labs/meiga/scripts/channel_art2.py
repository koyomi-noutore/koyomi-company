"""チャンネルのアイコンとバナー 第2版（2026-12-28）。Ichiro：「もっとシックでシンプルに。キラキラはAI感が出る。文字と背景だけで勝負」。
飾り（金の光・額・地図・影）は使わない。無地の背景に明朝の文字だけ。配色は 生成り地×墨 と 墨地×生成り の2つ。
字体：Zen Old Mincho（題字）、しっぽり明朝（添え書き）。どちらも SIL OFL。google/fonts から /home/claude/fonts に取る。
使い方：python3 -I scripts/channel_art2.py <出力フォルダ>
"""
import os, sys
from PIL import Image, ImageDraw, ImageFont
sys.path.insert(0, os.path.dirname(__file__))
import channel_art as A

FD = "/home/claude/fonts"
TITLE = os.path.join(FD, "ZenOldMincho-SemiBold.ttf"); SUB = os.path.join(FD, "ShipporiMincho-Medium.ttf")
BW, BH = 2560, 1440
PAL = {"生成り": ((236, 231, 221), (30, 27, 24), (110, 102, 92)),   # 地・文字・添え書き
       "墨":   ((27, 26, 24), (234, 228, 216), (160, 152, 140))}
TAG = "教科書に載らない、名画の話。"

def spaced(d, cx, cy, s, f, fill, sp):
    ws = [d.textlength(c, font=f) for c in s]; x = cx - (sum(ws) + sp * (len(s) - 1)) / 2
    for c, w in zip(s, ws): d.text((x + w / 2, cy), c, font=f, fill=fill, anchor="mm"); x += w + sp

def banner(name, pal):
    bg, fg, sub = PAL[pal]; img = Image.new("RGB", (BW, BH), bg); d = ImageDraw.Draw(img); cy = BH // 2
    spaced(d, BW // 2, cy - 38, name, ImageFont.truetype(TITLE, 150), fg, 70)
    spaced(d, BW // 2, cy + 100, TAG, ImageFont.truetype(SUB, 40), sub, 14)
    return img

def icon(name, pal):
    S = 800; bg, fg, _ = PAL[pal]; img = Image.new("RGB", (S, S), bg); d = ImageDraw.Draw(img)
    word = name[2:]  # 見聞録／探訪会 を縦書きで
    f = ImageFont.truetype(TITLE, 205); n = len(word); step = 215; y0 = S / 2 - step * (n - 1) / 2
    for i, c in enumerate(word): d.text((S / 2, y0 + i * step), c, font=f, fill=fg, anchor="mm")
    return img

if __name__ == "__main__":
    out = sys.argv[1]; os.makedirs(out, exist_ok=True)
    for name in ("名画見聞録", "名画探訪会"):
        for pal in PAL:
            b = banner(name, pal); i = icon(name, pal)
            b.save(os.path.join(out, f"{name}_{pal}_バナー.png")); i.save(os.path.join(out, f"{name}_{pal}_アイコン.png"))
            A.TAG = TAG; A.preview(name, b, i, os.path.join(out, f"{name}_{pal}_見え方.jpg"))
    print("ok")
