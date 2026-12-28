"""名画見聞録 第8版（2026-12-28）。バナーは「藍墨（青みの黒）」に決定。添え書き「教科書に載らない、名画の話。」を太くして見やすくした3案。
使い方：python3 -I scripts/channel_art8.py <出力フォルダ>
"""
import os, sys
from PIL import Image, ImageDraw, ImageFont
sys.path.insert(0, os.path.dirname(__file__))
import channel_art as A
from channel_art3 import CREAM, BW, BH, CY
from channel_art6 import banner

FD = "/home/claude/fonts"; BG = (30, 36, 48); SHELF = (18, 24, 36)
LAY = dict(wy=CY + 70, ty=CY - 52, tagy=CY + 132)
PLANS = [("今の添え書き（細い）", dict(tags=56, sub=(196, 190, 178))),
         ("案1 しっぽり明朝の太字・明るく", dict(tags=56, tagf=f"{FD}/ShipporiMincho-ExtraBold.ttf", sub=(226, 220, 206))),
         ("案2 題字と同じ字体（Zen Old Mincho Black）", dict(tags=54, tagf=f"{FD}/ZenOldMincho-Black.ttf", sub=(226, 220, 206))),
         ("案3 題字と同じ字体・少し大きく・題字と同じ色", dict(tags=60, tagf=f"{FD}/ZenOldMincho-Black.ttf", sub=CREAM))]

if __name__ == "__main__":
    out = sys.argv[1]; os.makedirs(out, exist_ok=True)
    f = ImageFont.truetype("/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc", 28)
    W = 1600; rowh = 290; pv = Image.new("RGB", (W, 70 + rowh * len(PLANS)), (18, 18, 18)); d = ImageDraw.Draw(pv)
    d.text((30, 18), "バナー（藍墨）：添え書きを太くした3案（パソコンの帯）", font=f, fill=(255, 255, 255))
    for k, (t, kw) in enumerate(PLANS):
        sub = kw.pop("sub"); b = banner(BG, SHELF, CREAM, sub, on_wave=CREAM, sub_on_wave=sub, **LAY, **kw)
        b.save(os.path.join(out, f"バナー_藍墨_{t.split()[0]}.png"))
        y = 70 + k * rowh; d.text((30, y), t, font=f, fill=(200, 200, 200))
        pv.paste(b.crop((0, A.SAFE[1], BW, A.SAFE[3])).resize((W - 60, int((W - 60) * 423 / 2560))), (30, y + 42))
    pv.save(os.path.join(out, "バナー_藍墨_添え書き3案.jpg"), quality=90); print("ok")
