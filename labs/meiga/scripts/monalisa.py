"""試作M1：《モナ・リザ》「泥棒が作った名画」（台本 docs/scripts_v7_monalisa.md・承認済み）。縦1080×1920。
段階ごとに実行する（できたものは作り直さない＝お金を二重に使わない）：
  python3 scripts/monalisa.py img    # 場面の静止画（Gemini 3 Pro Image、ダ・ヴィンチの画風、一人称）
  python3 scripts/monalisa.py still  # 静止画＋声＋字幕の版（無料）→ Ichiroの確認
  python3 scripts/monalisa.py vid    # Ichiro OK のあと：Veo 3.1 Fast（720p）で各場面を動かす
  python3 scripts/monalisa.py build  # 動く版を1本にする（無料）
費用の上限：この1本 1,500円（試作全体 3,000円の残りの範囲）。vertex.py が超える前に止める。
"""
import os, sys, subprocess, wave
import numpy as np, cv2
from PIL import Image, ImageDraw, ImageFont
sys.path.insert(0, os.path.dirname(__file__))
import proto as P
from yomi import to_tts

OW, OH, FPS, SR = 1080, 1920, 24, P.SR
P.OW, P.OH = OW, OH                     # proto の部品（view, eyelid, radial_blur）を縦1080×1920で使う
P.PAINTINGS["mona"] = dict(file="mona_lisa.jpg", title="ダ・ヴィンチ《モナ・リザ》", year="1503年ごろ")
W = os.path.join(P.ROOT, "work", "M1_monalisa"); os.makedirs(W, exist_ok=True)
OUT = os.path.join(P.ROOT, "out", "world"); os.makedirs(OUT, exist_ok=True)
REF = os.path.join(P.ROOT, "src", "mona_lisa.jpg")
TAG = "M1モナ・リザ"; CAP = 1500
TOP = "モナ・リザを有名にした泥棒"       # 画面上部の固定テキスト
FONT = "/usr/share/fonts/opentype/noto/NotoSerifCJK-Bold.ttc"
F_SUB = ImageFont.truetype(FONT, 60); F_TOP = ImageFont.truetype(FONT, 54)
GAP, MA = 0.2, 0.5                     # 文と文のすき間、（間）＝0.5秒の無音

# ---------- 台本（文は変えない）：(場面, 文, 後ろに（間）) ----------
SENT = [
    ("hook", "世界一有名なこの絵を有名にしたのは泥棒です。", False),
    ("s2a", "1911年、パリ。", False),
    ("s2a", "あなたは今、休館日のルーヴル美術館にいます。", False),
    ("s2a", "誰もいない展示室は、しんと静まり返っています。", True),
    ("s2b", "そこへ、白い作業着の男が入ってきました。", False),
    ("s2b", "この美術館で働くガラス職人です。", False),
    ("s3a", "男は迷わず、一枚の絵の前へ向かいます。", False),
    ("s3a", "そう、あの絵です。", False),
    ("s3b", "壁から外して額を捨て、作業着の下に隠すと、何食わぬ顔で出ていきました。", False),
    ("s4a", "でも、本当の騒ぎはここからでした。", False),
    ("s4b", "新聞はこの事件で持ちきりになり、人々は美術館へ押し寄せます。", False),
    ("s4c", "お目当ては絵ではありません。", True),
    ("s4c", "絵が消えて、空っぽになった壁です。", False),
    ("s5", "絵が見つかったのは、それから2年後。", False),
    ("s5", "男はイタリアでこの絵を売ろうとして、あっけなく捕まりました。", False),
    ("real", "信じられないかもしれませんが、盗まれる前のモナ・リザは、今ほど有名な絵ではなかったんです。", False),
    ("real", "世界中の人がこの顔を覚えたのは、事件のあとのことでした。", False),
    ("loop", "つまり、この絵を世界一有名にしたのは、描いたダ・ヴィンチではなく、盗んだ男だったんです。", False),
]

# v2（11/30 Ichiro：スフマートを強く。本物の絵を画風の見本として渡す）
# 見本は3枚：絵の全体・顔の拡大・背景の風景の拡大（スフマートがいちばん分かる所）
STYLE_REFS = [REF, os.path.join(W, "style_face.jpg"), os.path.join(W, "style_land.jpg")]
STYLE = ("STYLE (most important): the first three reference images are the style sample - Leonardo da Vinci's Mona Lisa, "
         "its face and its background landscape. Paint this new scene with exactly that technique, as if Leonardo himself "
         "painted it: sfumato everywhere - no outlines and no hard edges at all, every form dissolves softly into the next "
         "like smoke; light and shadow melt gradually through many thin translucent glazes; a soft hazy veil over the whole "
         "picture, distant parts fading into blue-green mist (aerial perspective); muted earthy palette only - umber, ochre, "
         "brownish yellow, olive and dull green, smoky grey-blue, no bright or saturated colors, no pure white; warm dim "
         "light; the surface of an old oil painting on a poplar panel with fine craquelure and aged yellowed varnish. "
         "Faces and hands are rendered softly as in the Mona Lisa, with gentle smoky shading. "
         "AVOID: crisp details, sharp lines, photographic lighting, photorealism, a 19th-century academic realist look, "
         "a film still, a 3D render, digital illustration. "
         "The scene is seen in first person from the eye level of a person standing there, with real depth. "
         "Vertical 9:16 composition. No captions, no watermark. ")
CONT = ("The reference image(s) after the first three show the previous moment of the same story: keep the same place, architecture, "
        "lighting and the same man (white work smock, dark moustache) so this looks like the next moment. ")

# 場面の静止画：プロンプト、つながりの参考（前の場面）、寄っていく点（0〜1）
SHOTS = {
    "s2a": dict(refs=[], focus=(0.5, 0.52), img=(
        "First-person view at standing eye level inside the Salon Carre of the Louvre museum in Paris, early morning of a "
        "Monday in August 1911 when the museum is closed to the public. A large, empty, silent gallery; the walls are densely "
        "hung with old master paintings in heavy gilded frames; a skylight ceiling lets in pale morning light; a polished "
        "parquet floor and a long wooden bench. Nobody is in the room. In the center of the far wall, at eye level, hangs a "
        "small portrait of a woman (the Mona Lisa) between two much larger paintings. On the right side of the far wall "
        "there is a tall closed double door. ")),
    "s2b": dict(refs=["s2a"], focus=(0.65, 0.58), img=(
        "Exactly the same gallery and the same viewpoint as the previous scene. The tall double door on the right side of "
        "the far wall is now open, and a man in a long white work smock (a museum glazier's overall) with a dark moustache "
        "has just walked in, still small in the distance. He does not look at the viewer. Everything else is unchanged. ")),
    "s3a": dict(refs=["s2a", "s2b"], focus=(0.55, 0.55), img=(
        "The same gallery; the viewer has quietly stepped closer and watches from a few meters behind. The man in the white "
        "work smock stands right in front of the small portrait of the woman (the Mona Lisa) on the far wall and lifts it "
        "off its iron hooks with both hands. He is seen from behind, three-quarter view. The large paintings on both sides "
        "remain. ")),
    "s3b": dict(refs=["s3a"], focus=(0.5, 0.55), img=(
        "First-person view from the top of a narrow stone service staircase inside the Louvre, dim light from a small "
        "window. On the steps just in front of the viewer lies an abandoned empty ornate gilded picture frame. Further down "
        "the stairs the same man in the white work smock walks away calmly, something flat hidden under his smock. ")),
    "s4a": dict(refs=[], focus=(0.5, 0.72), img=(
        "First-person view standing in a Paris newspaper printing hall at dawn in 1911, a big iron rotary press running, "
        "workers in aprons. On the stack right in front of the viewer lies a freshly printed front page with a large "
        "headline in French reading 'LA JOCONDE A DISPARU' and a printed reproduction of the portrait of the woman "
        "(the Mona Lisa). ")),
    "s4b": dict(refs=["s4a"], focus=(0.5, 0.5), img=(
        "First-person view standing in the street in front of the Louvre palace in Paris, 1911: a very long queue of "
        "Parisians in 1911 clothing (bowler hats, straw boaters, long dresses, wide-brimmed hats) stretching along the "
        "facade toward the entrance, a policeman, a horse carriage. Everyone is heading into the museum. ")),
    "s4c": dict(refs=["s2a"], focus=(0.5, 0.5), img=(
        "The same Salon Carre gallery as the reference gallery image, but now crowded with 1911 Parisians in hats and long "
        "dresses. The viewer stands behind them. Everyone gazes at one spot on the far wall: between the two large "
        "paintings, where the small portrait used to hang, there is now only an empty patch of wall with four bare iron "
        "hooks and a slightly lighter rectangle. Some people point at it. ")),
    "s5": dict(refs=["s3b"], focus=(0.45, 0.62), img=(
        "First-person view inside a modest small hotel room in Florence, Italy, in December 1913, light through wooden "
        "shutters. On the bed in front of the viewer lies an old wooden trunk with its lid open and its false bottom lifted, "
        "revealing the portrait of the woman (the Mona Lisa) wrapped in red cloth. On the right, the room door; light under "
        "the door and the shadows of people standing outside, about to knock. ")),
}

def stage_img():
    import vertex as V
    V.PIECE = (TAG, CAP)
    for k, s in SHOTS.items():
        p = os.path.join(W, k + ".png")
        if os.path.exists(p):
            continue
        refs = STYLE_REFS + [os.path.join(W, r + ".png") for r in s["refs"]]
        V.image(STYLE + s["img"] + (CONT if s["refs"] else ""), p, refs=refs, size="2K", what=f"{TAG} {k} 静止画v2（スフマート）")
        print("image", k)

# ---------- 声と時間割 ----------
SPEED = 1.2   # 台本の約55秒に近づける（0.95だと86秒）。前後の無音を切った上で、落ち着いた語りを保てる速さ
def tts(text):
    import pyopenjtalk
    x, sr = pyopenjtalk.tts(to_tts(text).replace("\n", ""), speed=SPEED)
    x = x.astype(np.float32) / 32768
    x = np.interp(np.linspace(0, len(x), int(len(x) * SR / sr), endpoint=False), np.arange(len(x)), x)
    x = x / (np.abs(x).max() + 1e-6) * 0.8
    on = np.where(np.abs(x) > 0.02)[0]            # 前後の無音を切る（すき間はGAPと（間）だけにする）
    pad = int(0.03 * SR)
    return x[max(0, on[0] - pad):on[-1] + pad]
def timeline():
    """各文の声と開始時刻。戻り値：[(場面, 文, 声, 開始秒)], 全体の秒数"""
    out, t = [], 0.1
    for k, text, pause in SENT:
        v = tts(text)
        out.append((k, text, v, t))
        t += len(v) / SR + GAP + (MA if pause else 0)
    return out, t + 0.9

# ---------- 字幕 ----------
BREAK_AFTER = set("、はがをにでへともてく")
NO_START = set("はがをにのともへで、。ーっゃゅょんぁぃぅぇぉ")
def wrap(s, maxc=16):
    if len(s) <= maxc:
        return [s]
    n = -(-len(s) // maxc); lines, rest = [], s
    while n > 1:
        ideal = len(rest) / n
        ok = lambda i: 4 <= i <= maxc and len(rest) - i <= maxc * (n - 1) and rest[i] not in NO_START
        comma = [i + 1 for i, c in enumerate(rest[:-1]) if c == "、" and ok(i + 1)]
        cands = [i + 1 for i, c in enumerate(rest[:-1]) if c in BREAK_AFTER and ok(i + 1)]
        if comma and min(abs(i - ideal) for i in comma) <= 5:
            cands = comma
        cut = min(cands, key=lambda i: abs(i - ideal)) if cands else min(maxc, len(rest) - 1)
        lines.append(rest[:cut]); rest = rest[cut:]; n -= 1
    return lines + [rest]

def chunks(text):
    """長い文は読点で区切って、2行までの字幕に分ける。(字幕, 長さの割合)"""
    s = text.rstrip("。")
    if len(s) <= 26:
        return [(s, 1.0)]
    parts, cur = [], ""
    for seg in s.replace("、", "、\n").split("\n"):
        if cur and len(cur) + len(seg) > 26:
            parts.append(cur); cur = seg
        else:
            cur += seg
    parts.append(cur)
    tot = sum(len(p) for p in parts)
    return [(p, len(p) / tot) for p in parts]

def subtitle_at(tl, t):
    for k, text, v, st in tl:
        d = len(v) / SR
        if st - 0.05 <= t < st + d + GAP:
            acc = st
            for c, r in chunks(text):
                if t < acc + d * r + 0.01:
                    return c
                acc += d * r
            return chunks(text)[-1][0]
    return None

def draw_text(fr, sub, top=True):
    im = Image.fromarray(cv2.cvtColor((np.clip(fr, 0, 1) * 255).astype(np.uint8), cv2.COLOR_BGR2RGB))
    dr = ImageDraw.Draw(im)
    if top:
        dr.text((OW // 2, 150), TOP, font=F_TOP, fill=(255, 240, 200), anchor="mm", stroke_width=5, stroke_fill=(0, 0, 0))
    if sub:
        ls = wrap(sub); y0 = 1640 - 40 * (len(ls) - 1)
        for i, ln in enumerate(ls):
            dr.text((OW // 2, y0 + i * 80), ln, font=F_SUB, fill=(255, 255, 255), anchor="mm", stroke_width=6,
                    stroke_fill=(0, 0, 0))
    return np.asarray(im)[..., ::-1]

# ---------- 絵（本物） ----------
def real_frame(z=1.0, k=0.0):
    """本物のモナ・リザ。z=1・k=0 が冒頭の1コマ目と同じ構図。k で顔へ寄せる。"""
    d = P.load("mona"); Wd, Hd = d["W"], d["H"]
    fit = OW * 0.80 / Wd
    c0 = np.array([Wd / 2, Hd / 2 - 40 / fit]); c1 = np.array([0.46 * Wd, 0.25 * Hd])
    c = c0 * (1 - k) + c1 * k
    return P.view(d["img"], c[0], c[1], fit * z)

def shot_img(k):
    if k not in _img:
        im = cv2.imread(os.path.join(W, k + ".png")).astype(np.float32) / 255
        _img[k] = im
    return _img[k]
_img = {}

def still_frame(k, p):
    """静止画の場面。p=0→1 でゆっくり前へ進む（一人称で歩み寄る感じ）。"""
    im = shot_img(k); H, Wd = im.shape[:2]
    base = max(OW / Wd, OH / H); fx, fy = SHOTS[k]["focus"]
    z = 1.0 + 0.10 * p
    cx = Wd / 2 + (fx * Wd - Wd / 2) * 0.5 * p; cy = H / 2 + (fy * H - H / 2) * 0.5 * p
    return P.view(im, cx, cy, base * z)

def stage_still():
    tl, T = timeline()
    # 場面ごとの区間
    starts = []
    for k, _, _, st in tl:
        if not starts or starts[-1][0] != k:
            starts.append([k, st])
    spans = [(k, st if i else 0.0, starts[i + 1][1] if i + 1 < len(starts) else T) for i, (k, st) in enumerate(starts)]
    span = {k: (a, b) for k, a, b in spans}
    t_hook_end = span["hook"][1]; XF = 0.5
    nfr = int(T * FPS)
    final = os.path.join(OUT, "M1_モナ・リザ_静止画版v2.mp4")
    wav = os.path.join(W, "still.wav")
    # 音
    audio = np.zeros(int((T + 0.2) * SR), np.float32)
    for k, text, v, st in tl:
        s = int(st * SR); audio[s:s + len(v)] += v
    wh = P.whoosh(1.2); s = int(max(0, t_hook_end - 1.1) * SR); audio[s:s + len(wh)] += wh
    with wave.open(wav, "wb") as f:
        f.setnchannels(1); f.setsampwidth(2); f.setframerate(SR)
        f.writeframes((np.clip(audio, -1, 1) * 32767).astype(np.int16).tobytes())
    ff = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{OW}x{OH}",
                           "-r", str(FPS), "-i", "-", "-i", wav, "-c:v", "libx264", "-preset", "medium", "-crf", "24", "-maxrate", "6M", "-bufsize", "12M",
                           "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k", "-shortest", final], stdin=subprocess.PIPE)
    order = [k for k, _, _ in spans]
    for i in range(nfr):
        t = i / FPS
        if t < t_hook_end:  # フック：1コマ目からいきなり落ちる → 白
            p = t / t_hook_end
            z = np.exp(np.log(14) * p ** 1.7)
            fr = real_frame(z, min(1, p * 1.6))
            fr = P.radial_blur(fr, 0.25 * p ** 2)
            w = P.ease((t - (t_hook_end - 0.45)) / 0.45); fr = fr * (1 - w) + w
        else:
            cur = [k for k, a, b in spans if a <= t < b][0] if t < T else order[-1]
            a, b = span[cur]

            def render(k, tt):
                a2, b2 = span[k]
                if k == "real":
                    return real_frame(1.0 + 0.28 * P.ease((tt - a2) / (b2 - a2)), P.ease((tt - a2) / (b2 - a2)))
                if k == "loop":  # 冒頭の1コマ目の構図へ戻って止まる
                    ra, rb = span["real"]; zr = 1.28
                    e = P.ease((tt - a2) / 1.8)
                    return real_frame(zr + (1 - zr) * e, 1 - e)
                return still_frame(k, (tt - a2) / (b2 - a2 + XF))
            fr = render(cur, t)
            j = order.index(cur)
            if j + 1 < len(order) and t > b - XF / 2 and order[j + 1] != "loop":  # 次の場面へ溶かす
                nk = order[j + 1]; m = P.ease((t - (b - XF / 2)) / XF)
                fr = fr * (1 - m) + render(nk, t) * m
                if nk == "real":
                    fr = fr + 0.5 * np.sin(np.pi * m)
            if j > 0 and t < a + XF / 2 and order[j - 1] not in ("hook", "real"):
                pk = order[j - 1]; m = P.ease((t - (a - XF / 2)) / XF)
                fr = render(pk, t) * (1 - m) + fr * m
                if cur == "real":
                    fr = fr + 0.5 * np.sin(np.pi * m)
            if cur == "s2a" and t - a < 1.4:  # 白の中で目を開く
                tt = t - a
                msk = P.eyelid(np.ones((OH, OW, 1), np.float32), P.ease((tt - 0.05) / 0.9) * 0.6 + 0.4 * P.ease((tt - 0.6) / 0.6))
                w = 1 - P.ease(tt / 1.3)
                fr = fr * msk + (1 - msk) * w + msk * w * 0.6 * (1 - P.ease(tt / 0.9))
        if i == nfr - 1 or i == 0:
            fr = real_frame(1.0, 0.0)  # 最後のコマ＝冒頭の1コマ目（ループ）
        out = draw_text(np.clip(fr, 0, 1), subtitle_at(tl, t) if i else SENT[0][1].rstrip("。") and chunks(SENT[0][1])[0][0])
        ff.stdin.write(np.ascontiguousarray(out).tobytes())
    ff.stdin.close(); ff.wait()
    print("done", final, round(T, 1), "sec")
    return final

if __name__ == "__main__":
    {"img": stage_img, "still": stage_still}[sys.argv[1]]()
