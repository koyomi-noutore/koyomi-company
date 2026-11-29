"""試作M1《モナ・リザ》v3：静止画だけ（Veoは使わない）。展示室はマスター1枚から作ったカット a〜e で、構図を固定して重ねて切り替える。
決まり：knowledge/production_rules.md（2026-11-30）。
  前提：python3 scripts/monalisa.py gallery（展示室のカット a〜e と一覧画像）
  python3 scripts/monalisa_v3.py   → out/world/M1_モナ・リザ_静止画v3.mp4
動き：寄り（歩く揺れ）、2.5Dの視差（床と天井＝手前を、奥の壁より大きく動かす）、光の揺れ、ほこりの粒、フィルムの粒子、ぼかし処理。
転換：白（翌朝の新聞）、ワイプ（美術館へ戻る）、黒（2年後のイタリア）。時と場所の字幕を左上に出す。
"""
import os, sys, subprocess, wave
import numpy as np, cv2
from PIL import Image, ImageDraw, ImageFont
sys.path.insert(0, os.path.dirname(__file__))
import monalisa as M
P = M.P
OW, OH, FPS, SR = M.OW, M.OH, M.FPS, M.SR
GAL = {k: os.path.join(M.G, k + ".png") for k in "bcde"}; GAL["a"] = M.MASTER
OTHER = {"news": os.path.join(M.W, "s4a.png"), "italy": os.path.join(M.W, "s5.png")}
F_PLACE = ImageFont.truetype(M.FONT, 44)

_im = {}
def img(k):
    if k not in _im:
        _im[k] = cv2.imread(GAL.get(k) or OTHER[k]).astype(np.float32) / 255
    return _im[k]

# ---------- カメラ：2.5Dの視差つきの寄り ----------
_grid = None
def dolly(im, cx, cy, z, k=0.10, horizon=0.58, bob=0.0):
    """絵の点(cx,cy)（割合）を画面中央へ、倍率zで写す。kで手前（床・天井）を余分に拡大して奥行きを出す。"""
    global _grid
    H, Wd = im.shape[:2]
    base = max(OW / Wd, OH / H) * z
    if _grid is None:
        _grid = np.mgrid[0:OH, 0:OW].astype(np.float32)
    v, u = _grid
    # 画面→絵の座標（まず全体の倍率で）
    sx = cx * Wd + (u - OW / 2) / base
    sy = cy * H + (v - OH / 2 + bob) / base
    yn = sy / H
    dep = np.clip((yn - horizon) / (1 - horizon), 0, 1) ** 1.3 + np.clip((0.22 - yn) / 0.22, 0, 1) ** 1.3 * 0.6
    extra = 1 + k * (z - 1) * dep                    # 寄るほど手前が速く大きくなる
    sx = cx * Wd + (sx - cx * Wd) / extra
    sy = cy * H + (sy - cy * H) / extra
    return cv2.remap(im, sx, sy, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)

# ---------- 空気：光の揺れ・ほこり・粒子 ----------
RNG = np.random.default_rng(7)
DUST = dict(x=RNG.uniform(0, OW, 90), y=RNG.uniform(0, OH * 0.8, 90), r=RNG.uniform(1.2, 3.2, 90),
            a=RNG.uniform(0.10, 0.35, 90), vx=RNG.uniform(-6, 6, 90), vy=RNG.uniform(-4, 10, 90), ph=RNG.uniform(0, 6.3, 90))
def air(fr, t, dust=True):
    fr = np.asarray(fr, np.float32)
    fl = 1 + 0.018 * np.sin(2 * np.pi * 0.37 * t) + 0.010 * np.sin(2 * np.pi * 1.13 * t + 1.0)
    fr = fr * fl
    if dust:
        lay = np.zeros((OH, OW), np.float32)
        x = (DUST["x"] + DUST["vx"] * t + 8 * np.sin(t * 0.7 + DUST["ph"])) % OW
        y = (DUST["y"] + DUST["vy"] * t) % (OH * 0.85)
        for xi, yi, ri, ai in zip(x, y, DUST["r"], DUST["a"]):
            cv2.circle(lay, (int(xi), int(yi)), int(ri + 0.5), float(ai), -1, cv2.LINE_AA)
        lay = cv2.GaussianBlur(lay, (0, 0), 1.6)
        fr = fr + lay[..., None] * np.array([0.75, 0.88, 1.0], np.float32)
    grain = np.random.default_rng(int(t * FPS)).normal(0, 0.012, (OH // 2, OW // 2)).astype(np.float32)
    return np.clip(fr + cv2.resize(grain, (OW, OH))[..., None], 0, 1)

# ---------- 時と場所の字幕 ----------
def place_text(out, text, a):
    if not text or a <= 0:
        return out
    im = Image.fromarray(out[..., ::-1].copy()); d = ImageDraw.Draw(im, "RGBA")
    d.text((60, 250), text, font=F_PLACE, fill=(255, 240, 210, int(255 * a)), anchor="lm", stroke_width=5,
           stroke_fill=(0, 0, 0, int(255 * a)))
    return np.asarray(im)[..., ::-1]

def lerp(a, b, x):
    return a + (b - a) * x

def main():
    tl, T = M.timeline()
    st = [s for _, _, _, s in tl]; du = [len(v) / SR for _, _, v, _ in tl]
    # 時刻の区切り（台本の文に合わせる）
    t_a = st[1]; t_b = st[4]; t_c = st[6]; t_d0 = st[8] + du[8] * 0.62; t_d1 = t_d0 + 1.0
    t_news = st[9]
    c10 = M.chunks(tl[10][1]); t_e = st[10] + du[10] * c10[0][1]          # 「人々は美術館へ押し寄せます」から展示室へ
    t_wall = st[12] - 0.05                                                 # （間）のあと、空っぽの壁へ急に寄る
    t_it = st[13]; t_real = st[15]; t_loop = st[17]
    ML = M.ML; mlc = ((ML[0] + ML[2]) / 2, (ML[1] + ML[3]) / 2)

    def gallery_cam(t):
        """a〜d の連続したカメラ（立ち位置は固定、目だけが前へ）。"""
        if t < t_c:   # 部屋の奥へゆっくり歩み寄る
            p = (t - t_a) / (t_c - t_a)
            z = lerp(1.0, 1.18, p); cx = lerp(0.5, 0.56, p); cy = lerp(0.50, 0.52, p)
            bob = 5 * np.sin(2 * np.pi * 0.9 * (t - t_a)) * (1 - P.ease((t - (t_c - 1)) / 1))
        else:         # モナ・リザの位置へ寄る
            p = P.ease((t - t_c) / 2.2)
            z = lerp(1.18, 2.05, p) + 0.05 * (t - t_c) / (t_news - t_c)
            cx = lerp(0.56, mlc[0], p); cy = lerp(0.52, mlc[1] + 0.035, p); bob = 0
        return cx, cy, z, bob

    def gallery_src(t):
        """同じ構図の a→b→c→d を重ねて切り替える。"""
        w = [("a", 1.0)]
        def x(k0, k1, s, d=0.8):
            m = P.ease((t - s) / d); return [(k0, 1 - m), (k1, m)] if 0 < m < 1 else [(k1 if m >= 1 else k0, 1.0)]
        if t >= t_b - 0.4: w = x("a", "b", t_b - 0.4)
        if t >= t_c - 0.2: w = x("b", "c", t_c - 0.2, 1.2)
        if t >= t_d0: w = x("c", "d", t_d0, 1.0)
        return w

    def world(t):
        """絵の中の世界の1コマ（ぼかし処理と空気まで）。戻り値：コマ、時と場所の字幕、その不透明度"""
        if t < t_news:
            cx, cy, z, bob = gallery_cam(t)
            fr = sum(dolly(img(k), cx, cy, z, bob=bob) * w for k, w in gallery_src(t))
            return air(M.sfumato(fr), t), None, 0
        if t < t_e:
            p = (t - t_news) / (t_e - t_news)
            fr = dolly(img("news"), 0.5, lerp(0.58, 0.64, p), lerp(1.18, 1.40, p), k=0.15, horizon=0.5)
            return air(M.sfumato(fr), t, dust=False), "翌朝　パリ", P.ease((t - t_news) / 0.4) * (1 - P.ease((t - (t_e - 0.4)) / 0.4))
        if t < t_it:
            # 押し寄せた人々（e）→（間）のあと、空っぽの壁へ急に寄る
            p = (t - t_e) / (t_wall - t_e)
            z = lerp(1.0, 1.10, min(1, p)); cx = 0.5; cy = 0.5
            if t >= t_wall:
                q = P.ease((t - t_wall) / 0.45)
                z = lerp(1.10, 2.6, q) + 0.06 * (t - t_wall); cx = lerp(0.5, mlc[0], q); cy = lerp(0.5, mlc[1] + 0.005, q)
            fr = dolly(img("e"), cx, cy, z, k=0.14)
            return air(M.sfumato(fr), t), "ルーヴル美術館", P.ease((t - t_e) / 0.4) * (1 - P.ease((t - (t_e + 2.2)) / 0.4))
        p = (t - t_it) / (t_real - t_it)
        fr = dolly(img("italy"), lerp(0.5, 0.47, p), lerp(0.55, 0.60, p), lerp(1.0, 1.14, p), k=0.12, horizon=0.6)
        return air(M.sfumato(fr), t), "2年後　イタリア", P.ease((t - t_it - 0.3) / 0.4) * (1 - P.ease((t - (t_it + 3.0)) / 0.4))

    final = os.path.join(M.OUT, "M1_モナ・リザ_静止画v3.mp4")
    wav = os.path.join(M.W, "v3.wav")
    audio = np.zeros(int((T + 0.2) * SR), np.float32)
    for k, text, v, s in tl:
        i = int(s * SR); audio[i:i + len(v)] += v
    wh = P.whoosh(1.2); i = int(max(0, t_a - 1.1) * SR); audio[i:i + len(wh)] += wh
    with wave.open(wav, "wb") as f:
        f.setnchannels(1); f.setsampwidth(2); f.setframerate(SR)
        f.writeframes((np.clip(audio, -1, 1) * 32767).astype(np.int16).tobytes())
    ff = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{OW}x{OH}",
                           "-r", str(FPS), "-i", "-", "-i", wav, "-c:v", "libx264", "-preset", "medium", "-crf", "24",
                           "-maxrate", "6M", "-bufsize", "12M", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k",
                           "-shortest", final], stdin=subprocess.PIPE)
    nfr = int(T * FPS)
    for i in range(nfr):
        t = i / FPS; ptxt, pa = None, 0
        if t < t_a:      # フック：本物の絵に1コマ目から落ちる → 白
            p = t / t_a
            fr = P.radial_blur(M.real_frame(np.exp(np.log(14) * p ** 1.7), min(1, p * 1.6)), 0.25 * p ** 2)
            w = P.ease((t - (t_a - 0.45)) / 0.45); fr = fr * (1 - w) + w
        elif t < t_real:
            fr, ptxt, pa = world(t)
            if t - t_a < 1.4:   # 白の中で目を開く
                tt = t - t_a
                msk = P.eyelid(np.ones((OH, OW, 1), np.float32), P.ease((tt - 0.05) / 0.9) * 0.6 + 0.4 * P.ease((tt - 0.6) / 0.6))
                w = 1 - P.ease(tt / 1.3)
                fr = fr * msk + (1 - msk) * w + msk * w * 0.6 * (1 - P.ease(tt / 0.9))
            if abs(t - t_news) < 0.35:   # 白：翌朝へ
                fr = np.clip(fr + 1.0 * (1 - abs(t - t_news) / 0.35), 0, 1)
            if t_e - 0.25 <= t < t_e + 0.35:   # ワイプ：新聞 → 美術館（左から右へ）
                m = P.ease((t - (t_e - 0.25)) / 0.6)
                prev = world(t_e - 0.01)[0]
                xs = np.arange(OW, dtype=np.float32)[None, :, None]
                edge = np.clip((m * (OW + 160) - 80 - xs) / 80 + 0.5, 0, 1)
                fr = prev * (1 - edge) + fr * edge
            if abs(t - t_it) < 0.5:     # 黒：2年後のイタリアへ
                fr = fr * (abs(t - t_it) / 0.5) ** 1.5
            if t > t_real - 0.5:        # 本物の絵へ（白く光って戻る）
                m = P.ease((t - (t_real - 0.5)) / 0.5)
                fr = fr * (1 - m) + M.real_frame(1.0, 0.0) * m + 0.5 * np.sin(np.pi * m)
        elif t < t_loop:  # 本物の絵：ゆっくり寄る
            q = P.ease((t - t_real) / (t_loop - t_real))
            fr = M.real_frame(1.0 + 0.28 * q, q)
        else:             # 冒頭の1コマ目の構図へ戻って止まる
            e = P.ease((t - t_loop) / 1.8)
            fr = M.real_frame(1.28 + (1 - 1.28) * e, 1 - e)
        if i == 0 or i == nfr - 1:
            fr = M.real_frame(1.0, 0.0)   # 最後のコマ＝冒頭の1コマ目（ループ）
        sub = M.subtitle_at(tl, t) if i else M.chunks(M.SENT[0][1])[0][0]
        out = M.draw_text(np.clip(fr, 0, 1), sub)
        out = place_text(out, ptxt, pa)
        ff.stdin.write(np.ascontiguousarray(out).tobytes())
    ff.stdin.close(); ff.wait()
    print("done", final, round(T, 1), "sec")

if __name__ == "__main__":
    main()
