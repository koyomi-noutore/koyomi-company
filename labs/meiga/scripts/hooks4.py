"""フックだけの試作 第4版（モナ・リザ・予告編型）。2026-11-30。
方針（Ichiroの指摘）：意味のない動き・音・色では人は止まらない。編集は「意味がある」ものだけ。
  → 本編の場面を予告編のように速いカットで見せ、「何が起きる話か」を2秒で伝える。
  → 絵に落ちる（ダイブ）は使わない。本編へは普通の場面転換でつなぐ。
  A 予告編から ：盗む → 新聞 → 空っぽの壁の群衆 → トランク → 本物の絵 → 本編の冒頭へ
  B 絵から     ：本物の絵 → 盗む → 新聞 → 空っぽの壁の群衆 → トランク → 本編の冒頭へ
共通：ナレーション「モナ・リザを有名にしたのは泥棒です。」、大きな固定テキスト（T3型）は1コマ目から。
カットの切り替わりに効果音（低い打撃音）を合わせる。
使い方: python3 -I scripts/hooks4.py <作業フォルダ>  （cl_5.png など本編の静止画・文字消し済みを置く）
"""
import os, sys, wave, subprocess
import numpy as np, cv2
from PIL import Image, ImageDraw, ImageFont, ImageFilter
sys.path.insert(0, os.path.dirname(__file__))
import yomi, pyopenjtalk

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WORK = sys.argv[1]
OUT = os.path.join(ROOT, "out", "hooks4"); os.makedirs(OUT, exist_ok=True)
W, H, FPS, SR = 1080, 1920, 30, 48000
SANS = "/usr/share/fonts/opentype/noto/NotoSansCJK-Black.ttc"
LINE = "モナ・リザを有名にしたのは泥棒です。"
TEXT = ["モナ・リザを", "有名にしたのは", "泥棒"]
SUB = ["モナ・リザを有名にしたのは", "泥棒です"]

def load(n): return Image.open(os.path.join(WORK, n)).convert("RGB")
mona = Image.open(os.path.join(ROOT, "src", "mona_lisa.jpg")).convert("RGB")
S = {"steal": load("cl_21.5.png"), "paper": load("cl_29.5.png"), "crowd": load("cl_36.png"),
     "trunk": load("cl_40.5.png"), "room": load("cl_5.png")}

def push(img, p, z0=1.04, z1=1.12, cy=0.55):
    """ゆっくり寄る（1カットの中で）。"""
    z = z0 + (z1 - z0) * p
    iw, ih = img.size; s = max(W / iw, H / ih) * z
    nw, nh = int(iw * s), int(ih * s); im = img.resize((nw, nh), Image.LANCZOS)
    x = (nw - W) // 2; y = int((nh - H) * cy)
    return im.crop((x, y, x + W, y + H))

def painting(p):
    """本物の絵を縦長画面の下側に置き、上は暗くぼかした絵で埋める（顔に文字を重ねない）。"""
    bg = mona.resize((W, int(W * mona.height / mona.width))).resize((W, H)).filter(ImageFilter.GaussianBlur(40))
    bg = Image.blend(bg, Image.new("RGB", (W, H), "black"), 0.55)
    z = 1.0 + 0.04 * p
    pw = int(W * z); ph = int(pw * mona.height / mona.width)
    im = mona.resize((pw, ph), Image.LANCZOS)
    bg.paste(im, ((W - pw) // 2, H - ph + int(40 * p)))
    return bg

def big_text(im):
    im = im.convert("RGBA"); lay = Image.new("RGBA", im.size, (0, 0, 0, 0)); d = ImageDraw.Draw(lay)
    f = ImageFont.truetype(SANS, 96); fk = ImageFont.truetype(SANS, 170)
    y = 110
    for t, ft, col, hh in [(TEXT[0], f, (255, 255, 255), 120), (TEXT[1], f, (255, 255, 255), 120),
                           (TEXT[2], fk, (255, 55, 45), 200)]:
        d.text((W // 2, y + hh // 2), t, font=ft, fill=col + (255,), anchor="mm", stroke_width=14, stroke_fill=(0, 0, 0, 255))
        y += hh
    im.alpha_composite(lay); return im.convert("RGB")

def subtitle(im, lines):
    d = ImageDraw.Draw(im); f = ImageFont.truetype(SANS, 54); y = 1560
    for ln in lines:
        d.text((W // 2, y), ln, font=f, fill="white", anchor="mm", stroke_width=7, stroke_fill="black"); y += 78
    return im

# 各案のカット表：(開始秒, 終了秒, 中身)
PLAN = {
    "A": [(0.0, 0.5, "steal"), (0.5, 1.0, "paper"), (1.0, 1.5, "crowd"), (1.5, 2.0, "trunk"),
          (2.0, 3.3, "mona"), (3.3, 5.5, "room")],
    "B": [(0.0, 0.7, "mona"), (0.7, 1.2, "steal"), (1.2, 1.7, "paper"), (1.7, 2.2, "crowd"),
          (2.2, 2.9, "trunk"), (2.9, 5.0, "room")],
}
NAMES = {"A": "A_予告編から始める", "B": "B_絵から始めて予告編"}

def frame(v, t):
    for a, b, k in PLAN[v]:
        if a <= t < b: break
    p = (t - a) / (b - a)
    if k == "mona": fr = painting(p)
    elif k == "room": fr = push(S["room"], p, 1.0, 1.05, 0.6)
    else: fr = push(S[k], p)
    if k != "room":
        fr = big_text(fr); fr = subtitle(fr, SUB)
    else:
        fr = subtitle(fr, ["1911年、パリ。"])
    return fr

def tts(text):
    x, sr = pyopenjtalk.tts(yomi.to_tts(text), speed=1.0)
    x = x.astype(np.float32) / 32768
    return np.interp(np.linspace(0, len(x), int(len(x) * SR / sr), endpoint=False), np.arange(len(x)), x) * 1.5

def boom(sec=0.7, g=0.45):
    n = int(sec * SR); t = np.arange(n) / SR
    x = np.sin(2 * np.pi * (48 + 50 * np.exp(-t * 20)) * t) * np.exp(-t * 5)
    x += np.random.default_rng(3).normal(size=n) * np.exp(-t * 40) * 0.3
    return x.astype(np.float32) * g

def build(v):
    T = PLAN[v][-1][1]
    raw = os.path.join(WORK, v + ".mp4")
    vw = cv2.VideoWriter(raw, cv2.VideoWriter_fourcc(*"mp4v"), FPS, (W, H))
    for i in range(int(T * FPS)):
        vw.write(cv2.cvtColor(np.array(frame(v, i / FPS)), cv2.COLOR_RGB2BGR))
    vw.release()
    a = np.zeros(int((T + 1) * SR), np.float32)
    def put(x, at):
        s = int(at * SR); a[s:s + len(x)] += x[:len(a) - s]
    put(tts(LINE), 0.1)
    for s0, _, k in PLAN[v]:
        if k == "room": continue
        put(boom(), s0)
    room0 = PLAN[v][-1][0]
    put(tts("1911年、パリ。"), room0 + 0.3)
    wav = os.path.join(WORK, v + ".wav")
    with wave.open(wav, "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR)
        w.writeframes((np.clip(a, -1, 1) * 32767).astype(np.int16).tobytes())
    out = os.path.join(OUT, NAMES[v] + ".mp4")
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", raw, "-i", wav, "-c:v", "libx264", "-preset", "veryfast",
                    "-crf", "20", "-pix_fmt", "yuv420p", "-c:a", "aac", "-shortest", out], check=True)
    os.remove(raw); os.remove(wav); print("done", out)

if __name__ == "__main__":
    print(yomi.check(LINE))
    for v in ["A", "B"]:
        build(v)
