"""第50回 差し戻し1回目の直し（q8_b のこぎり跡の金づちを板壁で埋める／q3_b ちりとりの切れ端を壁になじませる）。
q*_b.png を直接直す。make_episode の pictures compose を再実行すると元に戻るので、再実行したらこれも流す。"""
import sys
import numpy as np
from PIL import Image, ImageFilter
E = sys.argv[1]
def feather_paste(b, patch, box, f=8):
    x0, y0, x1, y1 = box
    m = Image.new('L', (x1-x0, y1-y0), 0)
    inner = Image.new('L', (x1-x0-2*f, y1-y0-2*f), 255)
    m.paste(inner, (f, f)); m = m.filter(ImageFilter.GaussianBlur(f/2))
    b.paste(patch, (x0, y0), m)
# R-1
from scipy import ndimage
b = Image.open(f'{E}/q8_b.png').convert('RGB')
A = np.asarray(b).astype(float)
x0, x1, y0, y1 = 940, 1086, 660, 1010
W = x1-x0
band = A[628:648, x0:x1].copy()
dark = band.mean(axis=2).min(axis=0) < 95
for i in np.where(dark)[0]:
    j = i-30 if i-30 >= 0 else i+30
    band[:, i] = band[:, j]
hf = band - band.mean(axis=0, keepdims=True).mean(axis=1, keepdims=True)   # 木目だけ
out = np.zeros((y1-y0, W, 3))
prof = ndimage.gaussian_filter1d(A[y0:y1, 1092:1120].mean(axis=1), 25, axis=0)   # 右の無地の板の色（縦にゆるく変わる）
for k in range(y1-y0):
    t = k % 40; t = t if t < 20 else 39-t
    out[k] = prof[k][None, :] + hf[t]*0.9
# 左下の上着には重ねない
mask = np.ones((y1-y0, W))
for k in range(y1-y0):
    y = y0+k
    if y > 900:
        seg = A[y, x0:x0+80]
        jac = (seg[:, 2] > seg[:, 0]+5) | (seg.min(axis=1) > 205)
        if jac.any():
            mask[k, :np.where(jac)[0].max()+10] = 0
m = Image.fromarray((mask*255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(3))
ed = Image.new('L', (W, y1-y0), 0); ed.paste(Image.new('L', (W-12, y1-y0-12), 255), (6, 6)); ed = ed.filter(ImageFilter.GaussianBlur(3))
m = Image.fromarray((np.asarray(m).astype(float)*np.asarray(ed)/255).astype(np.uint8))
b.paste(Image.fromarray(np.clip(out, 0, 255).astype(np.uint8)), (x0, y0), m)
b.save(f'{E}/q8_b.png')
# R-2
b = Image.open(f'{E}/q3_b.png').convert('RGB')
x0, y0, x1, y1 = 1470, 1530, 1730, 1612
src = np.asarray(b).astype(float)[1450:1470, x0:x1]
rows = []
for k in range(y1-y0):
    t = k % 40; t = t if t < 20 else 39-t
    rows.append(src[t])
feather_paste(b, Image.fromarray(np.stack(rows).astype(np.uint8)), (x0, y0, x1, y1), f=10)
b.save(f'{E}/q3_b.png')
