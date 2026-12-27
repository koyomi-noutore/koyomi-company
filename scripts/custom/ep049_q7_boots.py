"""第49回 第7問 違い2：長ぐつを左右反転（向きの違い。色は変えない）。使い方：python3 <このファイル> <作業フォルダ>
元の絵（q7_a.png）の長ぐつの範囲を左右反転して貼った絵を <作業>/edit_7_3.png に書く（画像APIは使わない）。"""
import sys, os
from pathlib import Path
from PIL import Image, ImageOps
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from make_differences import feather_mask
work = Path(sys.argv[1])
ep = Path(os.environ["KOYOMI_EPISODE_DIR"])
src = work / "q7_a.png" if (work / "q7_a.png").exists() else ep / "q7_a.png"
a = Image.open(src).convert("RGB")
box = (432, 1745, 722, 2080)
flip = ImageOps.mirror(a.crop(box))
out = a.copy()
out.paste(flip, box[:2], feather_mask((box[2] - box[0], box[3] - box[1]), (0, 0, box[2] - box[0], box[3] - box[1]), 10).convert("L"))
out.save(work / "edit_7_3.png")
