"""フックだけの試作 第3版（モナ・リザ、各6秒前後）。2026-11-30。
目的：最初の2秒で指を止める冒頭を、映像の作り方だけ変えて比べる。ナレーションは4本とも同じ。
  V1 基準      ：本物の絵 → いきなり落ちる（H4）。大きな固定テキストを上部に。
  V2 寄り→引き ：目元の極端な寄りから、効果音と同時に一気に引いて絵の全体へ。文字は中央に大きく。
  V3 結末から  ：空っぽの壁（留め金だけ）から始める。白の一瞬で、絵が掛かっていた時へ戻る。
  V4 盗まれる  ：画面いっぱいの絵が、効果音と同時に下へ引き抜かれ、留め金だけの壁が残る。
共通：1コマ目から文字を出す（フェードインしない）。声は0.15秒から。最後は絵に落ちて白へ（本編につながる所まで）。
使い方: python3 -I scripts/hooks3.py <作業フォルダ>  （作業フォルダに clean22.png, clean37.png を置く）
"""
import os, sys, wave, subprocess
import numpy as np, cv2
from PIL import Image, ImageDraw, ImageFont, ImageFilter
sys.path.insert(0, os.path.dirname(__file__))
import yomi, pyopenjtalk

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WORK = sys.argv[1]
OUT = os.path.join(ROOT, "out", "hooks3"); os.makedirs(OUT, exist_ok=True)
W, H, FPS, SR = 1080, 1920, 30, 48000
SANS = "/usr/share/fonts/opentype/noto/NotoSansCJK-Black.ttc"
LINE = "世界一有名なこの絵を有名にしたのは泥棒です。"
TEXT = ["世界一有名なこの絵を", "有名にしたのは", "泥棒"]  # 最後の行を赤

mona = Image.open(os.path.join(ROOT, "src", "mona_lisa.jpg")).convert("RGB")
wall = Image.open(os.path.join(WORK, "clean37.png")).convert("RGB")  # 空っぽの壁と群衆

def fit_cover(img, w=W, h=H, cx=0.5, cy=0.5, zoom=1.0):
    iw, ih = img.size
    s = max(w / iw, h / ih) * zoom
    nw, nh = int(iw * s), int(ih * s)
    im = img.resize((nw, nh), Image.LANCZOS)
    x = int((nw - w) * cx); y = int((nh - h) * cy)
    x = min(max(x, 0), nw - w); y = min(max(y, 0), nh - h)
    return im.crop((x, y, x + w, y + h))

def view(img, t_cx, t_cy, zoom):
    """画像の点(t_cx,t_cy)(0〜1)を中心に、倍率zoomで縦長画面へ。"""
    iw, ih = img.size
    base = max(W / iw, H / ih)
    s = base * zoom
    hw, hh = W / (2 * s), H / (2 * s)  # 画面が画像の外にはみ出さないよう、中心を制限する
    cx = min(max(t_cx * iw, hw), iw - hw) / iw if 2 * hw < iw else 0.5
    cy = min(max(t_cy * ih, hh), ih - hh) / ih if 2 * hh < ih else 0.5
    t_cx, t_cy = cx, cy
    M = np.float32([[s, 0, W / 2 - s * t_cx * iw], [0, s, H / 2 - s * t_cy * ih]])
    a = cv2.warpAffine(np.array(img), M, (W, H), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE)
    return Image.fromarray(a)

def ease(x):
    x = min(max(x, 0.0), 1.0); return x * x * (3 - 2 * x)

def big_text(im, place="center", alpha=1.0, scale=1.0):
    """T3型：2〜3行、太い黒縁、キーワードは赤。"""
    if alpha <= 0: return im
    im = im.convert("RGBA"); lay = Image.new("RGBA", im.size, (0, 0, 0, 0)); d = ImageDraw.Draw(lay)
    f = ImageFont.truetype(SANS, int(92 * scale)); fk = ImageFont.truetype(SANS, int(150 * scale))
    lines = [(TEXT[0], f, (255, 255, 255)), (TEXT[1], f, (255, 255, 255)), (TEXT[2], fk, (255, 55, 45))]
    hs = [int(118 * scale), int(118 * scale), int(180 * scale)]
    total = sum(hs)
    y = (H - total) // 2 - 120 if place == "center" else 170
    a = int(255 * alpha)
    for (t, ft, col), hh in zip(lines, hs):
        d.text((W // 2, y + hh // 2), t, font=ft, fill=col + (a,), anchor="mm",
               stroke_width=int(13 * scale), stroke_fill=(0, 0, 0, a))
        y += hh
    im.alpha_composite(lay); return im.convert("RGB")

def subtitle(im, text):
    d = ImageDraw.Draw(im); f = ImageFont.truetype(SANS, 54); y = 1450
    for ln in text:
        d.text((W // 2, y), ln, font=f, fill="white", anchor="mm", stroke_width=7, stroke_fill="black"); y += 78
    return im

def fall_into(t, start):
    """本物の絵に落ちていき、白へ。"""
    p = ease((t - start) / 1.1)
    z = 1.0 * (1 + 7 * p ** 2)
    fr = view(mona, 0.5, 0.36, z)
    if p > 0.2:
        fr = fr.filter(ImageFilter.GaussianBlur(radius=10 * (p - 0.2)))
    k = ease((t - start - 0.7) / 0.4)
    return Image.blend(fr, Image.new("RGB", (W, H), "white"), k)

SUB = ["世界一有名なこの絵を", "有名にしたのは泥棒です"]

def frame(v, t):
    if v == "V1":
        if t < 2.6:
            fr = view(mona, 0.5, 0.42, 1.0 + 0.03 * t)
            fr = big_text(fr, "top", 1.0, 0.85)
        else:
            fr = fall_into(t, 2.6)
    elif v == "V2":
        if t < 0.35:   # 目元の極端な寄り
            fr = view(mona, 0.50, 0.25, 6.5)
        elif t < 0.75:  # 一気に引く
            p = ease((t - 0.35) / 0.4); z = 6.5 + (1.0 - 6.5) * p
            fr = view(mona, 0.5, 0.25 + (0.42 - 0.25) * p, z)
        elif t < 2.8:
            fr = view(mona, 0.5, 0.42, 1.0 + 0.02 * (t - 0.75))
        else:
            fr = fall_into(t, 2.8)
        if t >= 0.35 and t < 2.8:
            sc = 1.0 + 0.25 * max(0, 1 - (t - 0.35) / 0.15)  # 文字が少し大きく出て落ち着く
            fr = big_text(fr, "center", 1.0, sc)
        if 0.35 <= t < 0.45:  # 一瞬の白
            fr = Image.blend(fr, Image.new("RGB", (W, H), "white"), 0.6)
    elif v == "V3":
        if t < 1.6:   # 空っぽの壁（留め金）から
            fr = view(wall, 0.48, 0.33, 1.9 - 0.08 * t)
            fr = big_text(fr, "center", 1.0, 0.9)
        elif t < 1.75:
            fr = Image.new("RGB", (W, H), "white")
        elif t < 2.9:  # 絵が掛かっていた時へ（本物の絵）
            fr = view(mona, 0.5, 0.42, 1.06 - 0.04 * (t - 1.75))
            fr = big_text(fr, "center", 1.0, 0.9)
        else:
            fr = fall_into(t, 2.9)
    elif v == "V4":
        bg = view(wall, 0.48, 0.30, 2.1)
        if t < 0.45:
            fr = view(mona, 0.5, 0.42, 1.0)
        elif t < 0.8:  # 下へ引き抜かれる
            p = ease((t - 0.45) / 0.35) ** 1.5
            m = view(mona, 0.5, 0.42, 1.0)
            fr = bg.copy(); off = int(H * 1.1 * p)
            blur = m.filter(ImageFilter.BoxBlur(int(2 + 30 * p)))
            fr.paste(blur, (0, off))
        elif t < 2.7:
            fr = bg
        else:  # 絵に落ちていく本編へ
            fr = fall_into(t, 2.7)
        if 0.8 <= t < 2.7:
            sc = 1.0 + 0.25 * max(0, 1 - (t - 0.8) / 0.15)
            fr = big_text(fr, "center", 1.0, sc)
        if 0.45 <= t < 0.55:
            fr = fr.transform(fr.size, Image.AFFINE, (1, 0, 0, 0, 1, int(18 * np.sin(t * 120))))
    if t < 3.9:
        fr = subtitle(fr, SUB)
    return fr

def tts(text):
    x, sr = pyopenjtalk.tts(yomi.to_tts(text), speed=1.0)
    x = x.astype(np.float32) / 32768
    return np.interp(np.linspace(0, len(x), int(len(x) * SR / sr), endpoint=False), np.arange(len(x)), x) * 1.4

def impact(sec=0.6):
    n = int(sec * SR); t = np.arange(n) / SR
    boom = np.sin(2 * np.pi * (60 + 40 * np.exp(-t * 18)) * t) * np.exp(-t * 6)
    noise = np.random.default_rng(1).normal(size=n) * np.exp(-t * 30) * 0.4
    return (boom + noise).astype(np.float32) * 0.6

def whoosh(sec=1.0):
    n = int(sec * SR); rng = np.random.default_rng(2); x = rng.normal(size=n).astype(np.float32)
    k = np.linspace(0.01, 0.35, n) ** 2; y = np.zeros(n, np.float32); v = 0.0
    for i in range(n): v += k[i] * (x[i] - v); y[i] = v
    return y * np.sin(np.linspace(0, np.pi, n)) ** 2 * 0.35

def build(v, T=5.0):
    raw = os.path.join(WORK, v + ".mp4")
    vw = cv2.VideoWriter(raw, cv2.VideoWriter_fourcc(*"mp4v"), FPS, (W, H))
    for i in range(int(T * FPS)):
        vw.write(cv2.cvtColor(np.array(frame(v, i / FPS)), cv2.COLOR_RGB2BGR))
    vw.release()
    a = np.zeros(int((T + 1) * SR), np.float32)
    def put(x, at):
        s = int(at * SR); a[s:s + len(x)] += x[:len(a) - s]
    put(tts(LINE), 0.15)
    hit = {"V2": 0.35, "V3": 0.0, "V4": 0.45}.get(v)
    if hit is not None: put(impact(), hit)
    if v == "V3": put(impact(0.4) * 0.6, 1.6)
    put(whoosh(1.2), {"V1": 2.5, "V2": 2.7, "V3": 2.8, "V4": 2.6}[v])
    wav = os.path.join(WORK, v + ".wav")
    with wave.open(wav, "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR)
        w.writeframes((np.clip(a, -1, 1) * 32767).astype(np.int16).tobytes())
    names = {"V1": "V1_基準_上部に大きな文字", "V2": "V2_目元の寄りから一気に引く", "V3": "V3_空っぽの壁から始める", "V4": "V4_絵が引き抜かれる"}
    out = os.path.join(OUT, names[v] + ".mp4")
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", raw, "-i", wav, "-c:v", "libx264", "-preset", "veryfast",
                    "-crf", "20", "-pix_fmt", "yuv420p", "-c:a", "aac", "-shortest", out], check=True)
    os.remove(raw); os.remove(wav); print("done", out)

if __name__ == "__main__":
    for v in ["V1", "V2", "V3", "V4"]:
        build(v)
