"""名画見聞録 第7版（2026-12-28）。アイコンは B に決定。バナーは「生成り」の直しと、黒の濃さを変えた候補。
直すこと：①「教科書に載らない、名画の話。」を大きくして、波と重ならない下へ ②黒の背景でも、波に重なる字だけ色を変える
（黒では、波の上の字を背景と同じ色で抜く）。
使い方：python3 -I scripts/channel_art7.py <出力フォルダ>
"""
import os, sys
from PIL import Image, ImageDraw, ImageFont
sys.path.insert(0, os.path.dirname(__file__))
import channel_art as A
from channel_art3 import CREAM, BW, BH, CY
from channel_art6 import banner

LAY = dict(wy=CY + 70, ty=CY - 52, tagy=CY + 132, tags=56)
PLANS = [("生成り（直し）", (238, 229, 210), (214, 202, 178), (32, 30, 34), (92, 86, 78), CREAM, (236, 230, 214))]
for name, bg in (("墨（今までの濃さ）", (34, 32, 30)), ("消炭（少し明るい黒）", (48, 46, 44)), ("鈍色（灰に近い黒）", (64, 62, 60)),
                 ("藍墨（青みの黒）", (30, 36, 48)), ("焦茶墨（赤みの黒）", (48, 40, 36))):
    shelf = tuple(max(0, v - 12) for v in bg)
    PLANS.append((name, bg, shelf, CREAM, (196, 190, 178), CREAM, (196, 190, 178)))   # 黒では、波の上の字も生成りのまま（12-28 Ichiro：抜きはやめて色を戻す）

if __name__ == "__main__":
    out = sys.argv[1]; os.makedirs(out, exist_ok=True)
    f = ImageFont.truetype("/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc", 28)
    W = 1600; rowh = 290; pv = Image.new("RGB", (W, 70 + rowh * len(PLANS)), (18, 18, 18)); d = ImageDraw.Draw(pv)
    d.text((30, 18), "バナー：生成りの直しと、黒の濃さ5案（パソコンの帯）", font=f, fill=(255, 255, 255))
    for k, (t, bg, sh, fg, sub, ow, sow) in enumerate(PLANS):
        b = banner(bg, sh, fg, sub, on_wave=ow, sub_on_wave=sow, **LAY); b.save(os.path.join(out, f"バナー_{t.split('（')[0]}.png"))
        y = 70 + k * rowh; d.text((30, y), t, font=f, fill=(200, 200, 200))
        pv.paste(b.crop((0, A.SAFE[1], BW, A.SAFE[3])).resize((W - 60, int((W - 60) * 423 / 2560))), (30, y + 42))
    pv.save(os.path.join(out, "バナー_生成りと黒5案.jpg"), quality=90); print("ok")
