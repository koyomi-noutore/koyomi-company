"""名画ショート1本を、場面画像＋本番の声から組み立てる（2026-12-04、モナ・リザ完成版の決まりをそのまま使う）。
編集の計画は plans/<回>_edit.json に書く（このファイルは書き直さない）。
- フック：本物の絵1.0秒 → 場面0.5秒×3 → 0.25秒×2 → 黒0.25秒 → 締め（3.25秒）→ 間 → 本編。曲S1y3、打撃音、吸い込み音、締めF2。
  フックはどの回もモナ・リザと完全に同じ長さ・曲（12-11）。声が3.05秒を超える回は止める（フックの声だけ作り直す）。
- 本編：声は「一瞬重ねる」つなぎ（短い文のあとは0.15秒、（間）は0.3秒）。文ごとに画像を割り当て、ゆっくり寄る・引く。
- 字幕B（白・強調は赤・案4の区切り）。本編のピアノR1は文の始まりに拍をそろえる。最後は本物の絵で止めてループ。
使い方: python3 -I scripts/build_episode.py plans/02_starry_edit.json
"""
import os, sys, json, re
sys.path.insert(0, os.path.dirname(__file__))
import numpy as np, cv2
from PIL import Image, ImageDraw, ImageFont, ImageFilter
import bgm, karaoke as K, fishvoice as F, hook_text

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
P = json.load(open(sys.argv[1], encoding="utf-8"))
EP = P["ep"]; W, H, FPS, SR = 1080, 1920, 30, bgm.SR; B = bgm.BEAT
OUT = os.path.join(ROOT, "out", "episodes"); os.makedirs(OUT, exist_ok=True)
TMP = os.path.join(ROOT, "work", "build_" + EP); os.makedirs(TMP, exist_ok=True)
SANS = "/usr/share/fonts/opentype/noto/NotoSansCJK-Black.ttc"
LIMIT = float(sys.argv[2]) if len(sys.argv) > 2 else None   # 確認用に先頭だけ書き出す秒数

# ---- 台本（声にした版・字幕の表記）----
doc = open(os.path.join(ROOT, "docs", P["script_doc"]), encoding="utf-8").read()
body = re.search(r"## " + P["script_no"] + r" .*?\n(.*?)(?=\n## |\Z)", doc, re.S).group(1)
lines = body.split("\n")
SENT, PAUSE = [], []
for i, l in enumerate(lines):
    if l.strip():
        SENT.append(l.strip()); PAUSE.append(i + 1 < len(lines) and lines[i + 1].strip() == "" and len(SENT) > 1)
assert len(P["body"]) == len(SENT) - 1, f"本編の割り当て {len(P['body'])} と文の数 {len(SENT) - 1} が合いません"

# ---- 画像 ----
def load_img(key):
    if key == "PAINT": return PAINT
    return Image.open(os.path.join(ROOT, "assets", EP, key + ".jpg")).convert("RGB")
PAINT = Image.open(os.path.join(ROOT, P["painting"])).convert("RGB")
CACHE = {}
def img(key):
    if key not in CACHE: CACHE[key] = load_img(key)
    return CACHE[key]

def cover(im, z=1.0, fx=0.5, fy=0.5):
    iw, ih = im.size; s = max(W / iw, H / ih) * z
    nw, nh = int(iw * s + 0.5), int(ih * s + 0.5); r = im.resize((nw, nh), Image.BILINEAR)
    x = int((nw - W) * fx); y = int((nh - H) * fy)
    return r.crop((x, y, x + W, y + H))

BG = cover(PAINT).filter(ImageFilter.GaussianBlur(40))
BG = Image.blend(BG, Image.new("RGB", (W, H), "black"), 0.55)
def painting(p, z0=1.0, z1=1.04):
    """本物の絵：横幅いっぱいに置き、まわりはぼかした絵で埋める（縦長の絵は画面いっぱい）。"""
    z = z0 + (z1 - z0) * p; iw, ih = PAINT.size
    if ih / iw > H / W * 0.9:
        return cover(PAINT, z)
    pw = int(W * z); ph = int(pw * ih / iw)
    fr = BG.copy(); fr.paste(PAINT.resize((pw, ph), Image.LANCZOS), ((W - pw) // 2, (H - ph) // 2 + int(H * 0.05)))
    return fr

MOTIONS = [(1.0, 1.08, 0.5, 0.55, 0.5, 0.45), (1.08, 1.0, 0.5, 0.45, 0.5, 0.55), (1.04, 1.1, 0.35, 0.5, 0.65, 0.5),
           (1.1, 1.04, 0.65, 0.5, 0.35, 0.5)]
def shot(key, p, n):
    if key == "PAINT": return painting(p)
    z0, z1, x0, y0, x1, y1 = MOTIONS[n % len(MOTIONS)]; e = p * p * (3 - 2 * p)
    return cover(img(key), z0 + (z1 - z0) * e, x0 + (x1 - x0) * e, y0 + (y1 - y0) * e)

_y, _x = np.mgrid[0:H, 0:W]
VIG = (1 - 0.55 * np.clip(((_x - W / 2) / (W * 0.62)) ** 2 + ((_y - H / 2) / (H * 0.6)) ** 2, 0, 1)).astype(np.float32)[..., None]
def grade(im, i):   # フックの予告編カットだけ：事件ものの色
    a = np.asarray(im).astype(np.float32); g = a.mean(axis=2, keepdims=True); a = g + (a - g) * 0.6
    a = (a - 128) * 1.12 + 118; a[..., 0] -= 6; a = a * VIG
    a += np.random.default_rng(i).normal(0, 7, (H // 2, W // 2, 1)).repeat(2, 0).repeat(2, 1)
    return Image.fromarray(np.clip(a, 0, 255).astype(np.uint8))

def big_text(im, pop=1.0):
    im = im.convert("RGBA"); lay = Image.new("RGBA", im.size, (0, 0, 0, 0)); d = ImageDraw.Draw(lay)
    y = 110   # 文字の大きさは hook_text.py（画面の幅に収める。12-08）
    for t, size, red in hook_text.layout(P["hook"]):
        if not red:
            d.text((W // 2, y + 60), t, font=ImageFont.truetype(SANS, size), fill=(255, 255, 255, 255), anchor="mm", stroke_width=14, stroke_fill=(0, 0, 0, 255)); y += 120
        else:
            d.text((W // 2, y + 100), t, font=ImageFont.truetype(SANS, hook_text.fit(t, int(size * pop))), fill=(255, 45, 40, 255), anchor="mm", stroke_width=14, stroke_fill=(0, 0, 0, 255)); y += size + 20
    im.alpha_composite(lay); return im.convert("RGB")

# ---- 声を切り分ける ----
v = F.load(os.path.join(ROOT, "assets", "voice", P["voice"]), SR)
res, sents = F.align(v, SR, SENT)
hn = P.get("hook_new")   # フックの声だけ録り直した回（12-11）：新しいフックの声＋もとの声の本編をつなぎ、切り分け直す
if hn:
    hv = F.load(os.path.join(ROOT, "assets", "voice", hn["voice"]), SR)
    on = np.where(np.abs(hv) > 0.02 * np.abs(hv).max())[0]
    hv = hv[max(0, on[0] - int(0.03 * SR)):on[-1] + int(0.08 * SR)]
    v = np.concatenate([hv, np.zeros(int(0.5 * SR), np.float32), v[int(max(0, sents[1][0] - 0.05) * SR):]])
    SENT[0] = hn["text"]
    res, sents = F.align(v, SR, SENT)
# V-16（12-16 #19）：文の始まりが声の途中（無音でない所）に割り振られたら、字幕と声がずれるので止める
_runs = K.speech_runs(v, SR, thr=max(0.01, np.percentile(np.abs(v), 90) * 0.08), min_gap=0.09)
_mid = [j for j, (a, b) in enumerate(sents) if j > 0 and any(r0 + 0.05 < a < r1 - 0.05 for r0, r1 in _runs)]
if _mid:
    sys.exit(f"{EP}: 文 {_mid} の始まりが声の途中になりました（字幕と声がずれる）。fishvoice.align を見直してください")
sp = np.concatenate([v[int(a * SR):int(b * SR)] for a, b in sents]); v = v * (0.11 / (np.sqrt((sp ** 2).mean()) + 1e-9))
hook_end = 0.05 + (sents[0][1] - sents[0][0])
# 12-11 Ichiroの決定：フックの曲・テンポ・リズムは全回モナ・リザと完全に同じ（音のブランディング）。フックはのばさない。
# 声が入りきらない回は止める → フックの声だけ短く作り直す（plans の hook_new）。RULEBOOK A-5
if hook_end + 0.15 > 3.25 + 0.02:
    sys.exit(f"{EP}: フックの声が {hook_end - 0.05:.2f}秒 で長すぎます（3.05秒まで）。フックの曲はのばせないので、"
             "フックの文を20拍以内に短くし、フックの声だけ作り直してください（make_voice.py --hook）。")
k = 1.0
HIT = 6.5 * B * k; D = 0.75; HOOK = HIT + 0.75 + D
hc = P["hook"]["cuts"]
CUTS = [(0, 2 * B * k, "PAINT"), (2 * B * k, 3 * B * k, hc[0]), (3 * B * k, 4 * B * k, hc[1]), (4 * B * k, 5 * B * k, hc[2]),
        (5 * B * k, 5.5 * B * k, hc[3]), (5.5 * B * k, 6 * B * k, hc[4]), (6 * B * k, HIT, "BLACK"), (HIT, HOOK, "PAINT2")]

def gap_of(pause, prev_len):
    return 0.3 if pause else (0.15 if prev_len < 2.0 else -0.08)
place = [0.05 - sents[0][0]]; new_start = [0.05]; t = HOOK + 0.05
for j in range(1, len(SENT)):
    if j > 1:
        t = new_start[j - 1] + (sents[j - 1][1] - sents[j - 1][0]) + gap_of(PAUSE[j - 1], sents[j - 1][1] - sents[j - 1][0])
    place.append(t - sents[j][0]); new_start.append(t)
END = new_start[-1] + (sents[-1][1] - sents[-1][0]); T = END + 1.6
if LIMIT: T = min(T, LIMIT)
print(f"{EP} 全体 {T:.1f}秒（フックの比率 {k:.2f}）")

# 本編の画像の割り当て：文 j の始まり〜次の文の始まり（最後は終わりまで）
SEG = []
for j, item in enumerate(P["body"], start=1):
    keys = item if isinstance(item, list) else [item]
    a0 = HOOK if j == 1 else new_start[j]; a1 = new_start[j + 1] if j + 1 < len(SENT) else T + 1
    for q, key in enumerate(keys):
        SEG.append((a0 + (a1 - a0) * q / len(keys), a0 + (a1 - a0) * (q + 1) / len(keys), key))

sp_list = {}
for si, ph in res:
    if si == 0: continue
    sp_list.setdefault(si, []).extend((p, a + place[si], b + place[si]) for p, a, b in ph)
units = K.unit_list([sp_list[x] for x in sorted(sp_list)], P.get("keys", []))

XF = 0.25
def body_frame(t):
    i = max(n for n, s in enumerate(SEG) if s[0] <= t) if t >= SEG[0][0] else 0
    a0, a1, key = SEG[i]
    fr = shot(key, min(1, (t - a0) / (a1 - a0)), i)
    if i > 0 and t - a0 < XF:   # 前の画像から0.25秒で重ねて切り替える
        p0, p1, pk = SEG[i - 1]
        fr = Image.blend(shot(pk, 1.0, i - 1), fr, (t - a0) / XF)
    return fr

def frame(t, i):
    if t < HOOK:
        for a, b, key in CUTS:
            if a <= t < b: break
        p = (t - a) / (b - a)
        if key == "BLACK": return Image.new("RGB", (W, H), "black")
        if key == "PAINT": fr = painting(p)
        elif key == "PAINT2": fr = painting(p, 1.06, 1.08)
        else:
            if t - a < 1 / FPS: return Image.new("RGB", (W, H), "black")
            fr = grade(shot(key, p, 0), i)
        pop = 1.0 + 0.35 * max(0, 1 - (t - HIT) / 0.2) if key == "PAINT2" else 1.0
        fr = big_text(fr, pop)
        if key == "PAINT2" and t - HIT < 0.18:
            fr = Image.blend(fr, Image.new("RGB", (W, H), "white"), 1 - (t - HIT) / 0.18)
        return fr
    return K.draw_unit(body_frame(t), units, t)

raw = os.path.join(TMP, "v.mp4")
vw = cv2.VideoWriter(raw, cv2.VideoWriter_fourcc(*"mp4v"), FPS, (W, H))
for i in range(int(T * FPS)):
    vw.write(cv2.cvtColor(np.array(frame(i / FPS, i)), cv2.COLOR_RGB2BGR))
vw.release()

# ---- 音 ----
def put(a, x, at):
    s = int(at * SR)
    if s < len(a): a[s:s + len(x)] += x[:len(a) - s]
def norm(x, g): return x / (np.abs(x).max() + 1e-9) * g
n = int(T * SR); a = np.zeros(n, np.float32); hookv = np.zeros(n, np.float32); bodyv = np.zeros(n, np.float32)
for j, (s0, s1) in enumerate(sents):
    put(hookv if j == 0 else bodyv, v[int(max(0, s0 - 0.04) * SR):int((s1 + 0.12) * SR)], s0 - 0.04 + place[j])
cut_beats = [c[0] / (B * k) for c in CUTS if c[2] not in ("PAINT", "PAINT2")]
hm = bgm.hook_music("S1y3", cut_beats, HIT / (B * k), HIT, stretch=k)
put(a, bgm.duck(norm(hm[:int(HIT * SR)], 0.30), hookv[:int(HIT * SR)], 0.3), 0)
for s0, _, key in CUTS[1:6]: put(a, bgm.hit(0.7, 0.45), s0)
put(a, bgm.suckback(0.75), HIT - 0.75)
put(a, bgm.stinger2("F2") * 0.6, HIT)
BEAT = 0.75; anchors = new_start[1:]; after = anchors[0] - 2 * BEAT; grid = [after]
for a0, a1 in zip([after] + anchors[:-1], anchors):
    nb = max(1, round((a1 - a0) / BEAT)); grid += list(np.linspace(a0, a1, nb + 1)[1:])
while grid[-1] < T + BEAT: grid.append(grid[-1] + BEAT)
m = norm(bgm.piano(T - after, 0, style="R1", grid=[g - after for g in grid]), 0.28 * 0.7)
m *= np.minimum(1, np.arange(len(m)) / (2.0 * SR))
put(a, bgm.duck(m, bodyv[int(after * SR):], 0.55), after)
if not LIMIT:
    fade = int(5 * SR); a[n - fade:] *= np.linspace(1, 0.4, fade)
a += hookv + bodyv
import wave
wav = os.path.join(TMP, "a.wav")
with wave.open(wav, "wb") as w:
    w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR); w.writeframes((np.clip(a, -1, 1) * 32767).astype(np.int16).tobytes())
import subprocess
name = P["title"] + ("_確認用" if LIMIT else "")
subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", raw, "-i", wav, "-c:v", "libx264", "-preset", "veryfast", "-crf", "20",
                "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k", "-shortest", os.path.join(OUT, name + ".mp4")], check=True)
os.remove(raw); os.remove(wav); print("done", name)
