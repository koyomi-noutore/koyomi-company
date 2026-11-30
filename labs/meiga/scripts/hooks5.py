"""フック第5版：絵から始める予告編・サスペンス調（モナ・リザ）。2026-11-30。
Ichiroの指摘：1コマ目は必ず本物の絵。予告編型はよいが安っぽい。サスペンス調に。BGMを入れる。
予告編の編集の決まりごと（調査）を当てはめる：
  - 編集はリズム。カットを音楽の拍に合わせ、だんだん速くして、最後に大きな打撃と白い光で締める。
  - 打撃の前に吸い込み音（suckback）、打撃の後に一瞬の無音。
  - カットの境目に黒い1コマを挟む。場面の絵は暗め・彩度低め・周辺を暗く・粒子をのせる（事件ものの色）。
出力：
  C_絵から予告編_サスペンス.mp4         … フックだけ（本編の入り口まで）
  M1_モナ・リザ_フックC_BGM入り.mp4    … 静止画v3の本編にフックCとBGMをつないだ全体
使い方: python3 -I scripts/hooks5.py <作業フォルダ>
"""
import os, sys, wave, subprocess
import numpy as np, cv2
from PIL import Image, ImageDraw, ImageFont, ImageFilter
sys.path.insert(0, os.path.dirname(__file__))
import yomi, pyopenjtalk, bgm

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WORK = sys.argv[1]
OUT = os.path.join(ROOT, "out", "hooks5"); os.makedirs(OUT, exist_ok=True)
V3 = os.path.join(ROOT, "out", "world", "M1_モナ・リザ_静止画v3.mp4")
W, H, FPS, SR = 1080, 1920, 30, bgm.SR
SANS = "/usr/share/fonts/opentype/noto/NotoSansCJK-Black.ttc"
LINE = "モナ・リザを有名にしたのは泥棒です。"
SUB = ["モナ・リザを有名にしたのは", "泥棒です"]
B = bgm.BEAT

def load(n): return Image.open(os.path.join(WORK, n)).convert("RGB")
mona = Image.open(os.path.join(ROOT, "src", "mona_lisa.jpg")).convert("RGB")
S = {"steal": load("cl_21.5.png"), "paper": load("cl_29.5.png"), "crowd": load("cl_36.png"),
     "trunk": load("cl_40.5.png"), "room": load("cl_5.png")}

# カット表（拍に合わせて、だんだん短く）
HIT = 5.5 * B           # 大きな打撃（2.75秒）
CUTS = [(0, 2 * B, "mona"), (2 * B, 3 * B, "steal"), (3 * B, 4 * B, "paper"), (4 * B, 4.5 * B, "crowd"),
        (4.5 * B, 5 * B, "trunk"), (5 * B, HIT, "black"), (HIT, 7 * B, "mona2"), (7 * B, 10 * B, "room")]
END = CUTS[-1][1]

_y, _x = np.mgrid[0:H, 0:W]
VIG = (1 - 0.55 * np.clip(((_x - W / 2) / (W * 0.62)) ** 2 + ((_y - H / 2) / (H * 0.6)) ** 2, 0, 1)).astype(np.float32)[..., None]

def grade(im, dark=True, i=0):
    a = np.asarray(im).astype(np.float32)
    if dark:  # 事件ものの色：彩度を下げ、影を青緑に、少し暗く・硬く
        g = a.mean(axis=2, keepdims=True); a = g + (a - g) * 0.6
        a = (a - 128) * 1.12 + 118
        a[..., 2] += (255 - a[..., 2]) * 0.0 + (a.mean(axis=2) < 90) * 8
        a[..., 0] -= 6
    a = a * VIG
    a += np.random.default_rng(i).normal(0, 7, (H // 2, W // 2, 1)).repeat(2, 0).repeat(2, 1)  # 粒子
    return Image.fromarray(np.clip(a, 0, 255).astype(np.uint8))

def push(img, p, z0=1.02, z1=1.14, cy=0.55):
    p = 1 - (1 - p) ** 2  # 速く寄って、ゆっくり止まる
    z = z0 + (z1 - z0) * p
    iw, ih = img.size; s = max(W / iw, H / ih) * z
    nw, nh = int(iw * s), int(ih * s); im = img.resize((nw, nh), Image.LANCZOS)
    x = (nw - W) // 2; y = int((nh - H) * cy)
    return im.crop((x, y, x + W, y + H))

def painting(p, z0=1.0, z1=1.04):
    bg = mona.resize((W, H)).filter(ImageFilter.GaussianBlur(40))
    bg = Image.blend(bg, Image.new("RGB", (W, H), "black"), 0.6)
    z = z0 + (z1 - z0) * p
    pw = int(W * z); ph = int(pw * mona.height / mona.width)
    bg.paste(mona.resize((pw, ph), Image.LANCZOS), ((W - pw) // 2, H - ph + int(30 * p)))
    return bg

def big_text(im, pop=1.0):
    im = im.convert("RGBA"); lay = Image.new("RGBA", im.size, (0, 0, 0, 0)); d = ImageDraw.Draw(lay)
    f = ImageFont.truetype(SANS, 96); fk = ImageFont.truetype(SANS, int(170 * pop))
    y = 110
    for t, ft, col, hh in [("モナ・リザを", f, (255, 255, 255), 120), ("有名にしたのは", f, (255, 255, 255), 120),
                           ("泥棒", fk, (255, 45, 40), 200)]:
        d.text((W // 2, y + hh // 2), t, font=ft, fill=col + (255,), anchor="mm", stroke_width=14, stroke_fill=(0, 0, 0, 255))
        y += hh
    im.alpha_composite(lay); return im.convert("RGB")

def subtitle(im, lines):
    d = ImageDraw.Draw(im); f = ImageFont.truetype(SANS, 54); y = 1560
    for ln in lines:
        d.text((W // 2, y), ln, font=f, fill="white", anchor="mm", stroke_width=7, stroke_fill="black"); y += 78
    return im

def frame(t, i):
    for a, b, k in CUTS:
        if a <= t < b: break
    p = (t - a) / (b - a)
    if k == "black":
        return Image.new("RGB", (W, H), "black")
    if k == "mona": fr = grade(painting(p), False, i)
    elif k == "mona2": fr = grade(painting(p, 1.06, 1.08), False, i)
    elif k == "room": fr = push(S["room"], p, 1.0, 1.04, 0.6)  # 本編は絵の世界の色のまま（色をのせない）
    else:
        fr = grade(push(S[k], p), True, i)
        if t - a < 1 / FPS: return Image.new("RGB", (W, H), "black")  # 境目の黒い1コマ
    if k == "room":
        return subtitle(fr, ["1911年、パリ。"])
    pop = 1.0 + 0.35 * max(0, 1 - (t - HIT) / 0.2) if k == "mona2" else 1.0
    fr = subtitle(big_text(fr, pop), SUB)
    if k == "mona2" and t - HIT < 0.18:  # 白い光
        fr = Image.blend(fr, Image.new("RGB", (W, H), "white"), 1 - (t - HIT) / 0.18)
    return fr

def tts(text, gain=1.5):
    x, sr = pyopenjtalk.tts(yomi.to_tts(text), speed=1.0)
    x = x.astype(np.float32) / 32768
    return np.interp(np.linspace(0, len(x), int(len(x) * SR / sr), endpoint=False), np.arange(len(x)), x) * gain

def put(a, x, at):
    s = int(at * SR)
    if s < len(a): a[s:s + len(x)] += x[:len(a) - s]

def pno(sec, start=0.0):
    x = bgm.piano(sec, start); return x / (np.abs(x).max() + 1e-9) * 0.32

def hook_audio(total, narrate=True):
    """フックの音：時計とドローンで始め、カットごとに打撃、吸い込み→braam→無音→BGMが戻る。"""
    a = np.zeros(int(total * SR), np.float32)
    voice = np.zeros_like(a); put(voice, tts(LINE), 0.05)
    m = pno(HIT)
    m = bgm.duck(m, voice[:len(m)], 0.5)
    put(a, m, 0)
    for s0, _, k in CUTS:
        if k in ("steal", "paper", "crowd", "trunk"): put(a, bgm.hit(0.7, 0.45), s0)
    put(a, bgm.suckback(5 * B - 4 * B + 0.25), HIT - 0.75)
    put(a, bgm.braam(2.4, 0.75), HIT)
    after = HIT + 0.9  # 打撃の余韻のあと、BGMが静かに戻る
    rest = pno(total - after, 16 * B)
    rest *= np.minimum(1, np.arange(len(rest)) / (1.2 * SR))
    put(a, rest * 0.8, after)
    if narrate: a += voice
    return a, voice

def write_wav(path, a):
    with wave.open(path, "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR)
        w.writeframes((np.clip(a, -1, 1) * 32767).astype(np.int16).tobytes())

def render_video(path, T):
    vw = cv2.VideoWriter(path, cv2.VideoWriter_fourcc(*"mp4v"), FPS, (W, H))
    for i in range(int(round(T * FPS))):
        vw.write(cv2.cvtColor(np.array(frame(i / FPS, i)), cv2.COLOR_RGB2BGR))
    vw.release()

def mux(v, a, out, extra=()):
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", *extra, "-i", v, "-i", a, "-c:v", "libx264", "-preset", "veryfast",
                    "-crf", "20", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k", "-shortest", out], check=True)

def main():
    # 1) フックだけ
    raw = os.path.join(WORK, "C.mp4"); render_video(raw, END)
    wav = os.path.join(WORK, "C.wav")
    for narrate, name in [(True, "C2_ナレーションあり_ピアノ"), (False, "C2_文字だけ_ピアノ")]:
        a, voice = hook_audio(END + 0.5, narrate)
        put(a, tts("1911年、パリ。"), CUTS[-1][0] + 0.3)
        write_wav(wav, a); mux(raw, wav, os.path.join(OUT, name + ".mp4"))
    # 2) 本編とつなぐ：フック（部屋の手前まで）＋部屋の静止画0.7秒＋v3の4.0秒以降。v3の声は3.3秒から使う。
    HOOK = CUTS[-1][0]; SHIFT = HOOK - 3.3
    dur = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", V3],
                               capture_output=True, text=True).stdout)
    total = dur + SHIFT
    hv = os.path.join(WORK, "hook_part.mp4"); render_video(hv, HOOK + 0.7)
    body = os.path.join(WORK, "body.mp4")
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-ss", "4.0", "-i", V3, "-an", "-c:v", "libx264", "-preset", "veryfast",
                    "-crf", "18", "-pix_fmt", "yuv420p", "-r", str(FPS), body], check=True)
    hv2 = os.path.join(WORK, "hook_part2.mp4")
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", hv, "-c:v", "libx264", "-preset", "veryfast", "-crf", "18",
                    "-pix_fmt", "yuv420p", "-r", str(FPS), hv2], check=True)
    lst = os.path.join(WORK, "list.txt")
    open(lst, "w").write(f"file '{hv2}'\nfile '{body}'\n")
    vid = os.path.join(WORK, "full.mp4")
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", lst, "-c", "copy", vid], check=True)
    # 音：フックの音（BGM込み）＋v3の声（3.3秒以降）＋本編のBGM（声で下げる）
    pcm = subprocess.run(["ffmpeg", "-loglevel", "error", "-ss", "3.3", "-i", V3, "-f", "f32le", "-ac", "1", "-ar", str(SR), "-"],
                         capture_output=True).stdout
    v3 = np.frombuffer(pcm, np.float32)
    a, _ = hook_audio(total + 0.5, True)
    vt = np.zeros_like(a); put(vt, v3, HOOK)
    # 本編のBGMは声の下に：hook_audio の「戻ってくるBGM」を声で下げる
    after = int((HIT + 0.9) * SR)
    a[after:] = bgm.duck(a[after:], vt[after:], 0.6) * 0.75
    # 最後の5秒はBGMを少しずつ下げ、ループで冒頭に戻れる余白を残す
    fade = int(5 * SR); end = int(total * SR)
    a[end - fade:end] *= np.linspace(1, 0.4, fade)
    a = a + vt
    wav2 = os.path.join(WORK, "full.wav"); write_wav(wav2, a[:end])
    mux(vid, wav2, os.path.join(OUT, "M1_モナ・リザ_フックC2_ピアノBGM.mp4"))
    for f in [raw, wav, hv, hv2, body, lst, vid, wav2]: os.remove(f)
    print("done")

if __name__ == "__main__":
    main()
