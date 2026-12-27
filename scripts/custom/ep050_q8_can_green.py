"""第50回 第8問 違い2：じょうろの青を緑に変える（第49回「じょうろが青」と重ならないように。画像APIは使わない）。
使い方：python3 <このファイル> <作業フォルダ>。edit_8_1.png のじょうろの範囲で、青い所の色相だけ緑へ回し、<作業>/edit_8_g.png に書く。"""
import sys
from pathlib import Path
import numpy as np
from PIL import Image
work = Path(sys.argv[1])
im = Image.open(work / "edit_8_1.png").convert("RGB")
box = (1028, 1144, 1335, 1492)
crop = im.crop(box); H = np.asarray(crop.convert("HSV")).astype(int)
blue = (H[..., 0] > 120) & (H[..., 0] < 185) & (H[..., 1] > 60)
H[..., 0] = np.where(blue, 88, H[..., 0])
im.paste(Image.fromarray(H.astype(np.uint8), "HSV").convert("RGB"), box[:2])
im.save(work / "edit_8_g.png")
