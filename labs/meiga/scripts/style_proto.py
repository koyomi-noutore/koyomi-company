"""長尺の見せ方の試作（2026-12-27）。同じ語り（L01 第2章の盗みの場面・約75秒）を、トンマナと画面の割合を変えて4本作る。
  A1：夜の美術館・絵が多め／A2：夜の美術館・説明の画面が多め／B：美術館の解説パネル（説明多め）／C：ネオンの線画（説明多め）
決まり（RULEBOOK L-8〜L-10）：寄るのは語りが指す人・物だけ（計画に寄る先の名前と座標を書く）／同じ絵の同じ寄りは1章1回／寄りを続けない。
0円：声は Open JTalk、絵はショート01の場面（完成版の動画から字幕の無い上の部分を使う）と本物のモナ・リザ、図はプログラムで描く。
使い方：python3 -I scripts/style_proto.py <A1|A2|B|C> <出力.mp4> [--still 秒 ...] [--scenes 場面の絵のフォルダ]
"""
import os, sys, math, hashlib, argparse, subprocess, wave
sys.path.insert(0, os.path.dirname(__file__))
import numpy as np, cv2, cairocffi as cairo, pyopenjtalk
from PIL import Image, ImageDraw, ImageFont, ImageFilter
import bgm, karaoke as K
from yomi import to_tts

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
W, H, FPS, SR = 1920, 1080, 30, 48000
SANS = "/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc"
SERIF = "/usr/share/fonts/opentype/noto/NotoSerifCJK-Bold.ttc"
XF = 0.45

SENTS = [
    "1911年8月21日、月曜日のことです。",
    "この日、ルーヴル美術館は休館日でした。",
    "館内にいたのは、掃除や修理のために入った職人たちだけです。",
    "職人たちは、展示室でも目立たないように、みんな同じ白い作業着を着ていました。",
    "その職人たちの中に、ひとりのイタリア人の男がいました。",
    "男の名前は、ヴィンチェンツォ・ペルージャです。",
    "ペルージャは、29歳の職人でした。",
    "ペルージャが後に語ったところによると、ペルージャは朝7時ごろに館内へ入りました。",
    "ペルージャは職人が使う入り口から、ほかの作業員にまぎれて入ったそうです。",
    "ペルージャは、モナ・リザが掛かっている部屋に向かいました。",
    "部屋には、誰もいません。",
    "壁には、絵を掛けるための金具が4本あります。",
    "ペルージャは絵を金具から外し、近くの階段まで運びました。",
    "そしてペルージャは階段で、重い額とガラスのケースを外します。",
    "額を外したモナ・リザは、縦がおよそ77センチの、ポプラの木の板に描かれた絵です。",
    "ペルージャは、その板を作業着の下に隠し、そのまま外へ歩いて出ていきました。",
    "一説によると、出口の扉には鍵がかかっていたそうです。",
    "すると水道の職人が通りかかり、親切にも扉を開けてくれた、と言われています。",
    "こうして、のちに世界を騒がせる盗みは、驚くほどあっけなく終わりました。",
]

# 場面の絵（縦1080×1920。字幕は下の26%にあるので、使うのは上の74%まで）。寄る先＝語りが指す人・物（割合の座標）
SCENES = {
    "room":   {"file": "room.jpg",   "label": "休館日の展示室（イメージ）", "target": (0.60, 0.42), "what": "誰もいない展示室（扉とモナ・リザ）"},
    "enter":  {"file": "enter.jpg",  "label": "職人の入り口（イメージ）",   "target": (0.66, 0.50), "what": "扉から入る白い作業着の男"},
    "walk":   {"file": "walk.jpg",   "label": "誰もいない部屋（イメージ）", "target": (0.67, 0.46), "what": "部屋に入った男"},
    "steal":  {"file": "steal.jpg",  "label": "絵を外す男（イメージ）",     "target": (0.52, 0.44), "what": "モナ・リザに手をかける男"},
    "steal2": {"file": "steal2.jpg", "label": "絵の前の男（イメージ）",     "target": (0.52, 0.42), "what": "絵の前に立つ男"},
    "hooks":  {"file": "hooks.jpg",  "label": "金具だけが残った壁（イメージ）", "target": (0.52, 0.13), "what": "壁に残った金具", "zoom": 0.55},
}

# ---------------- 計画：どの文をどの画面で見せるか ----------------
# ("scene", 名前, 文の範囲) ／ ("card", 名前, 文の範囲) ／ ("paint", "mona", 文の範囲)
PLAN_MORE = [  # 説明の画面が多め（A2・B・C）
    ("card", "date", (0, 0)), ("scene", "room", (1, 1)), ("card", "workers", (2, 4)), ("card", "name", (5, 6)),
    ("scene", "enter", (7, 7)), ("card", "route", (8, 9)), ("scene", "walk", (10, 10)), ("card", "hooks4", (11, 11)),
    ("scene", "steal", (12, 12)), ("card", "layers", (13, 13)), ("paint", "mona", (14, 14)), ("card", "coat", (15, 15)),
    ("card", "door", (16, 17)), ("scene", "hooks", (18, 18)),
]
PLAN_PICS = [  # 絵が多め（A1）
    ("card", "date", (0, 0)), ("scene", "room", (1, 1)), ("scene", "enter", (2, 4)), ("card", "name", (5, 6)),
    ("scene", "walk", (7, 9)), ("scene", "steal2", (10, 11)), ("scene", "steal", (12, 13)), ("paint", "mona", (14, 14)),
    ("card", "coat", (15, 15)), ("card", "door", (16, 17)), ("scene", "hooks", (18, 18)),
]

THEMES = {
    "A": {"bg": "dark", "fg": (240, 232, 214), "acc": (216, 184, 106), "sub": (168, 154, 124), "line": (216, 184, 106),
          "font": SERIF, "glow": False, "scene": "full"},
    "B": {"bg": "paper", "fg": (31, 42, 68), "acc": (178, 58, 46), "sub": (107, 100, 88), "line": (31, 42, 68),
          "font": SANS, "glow": False, "scene": "framed"},
    "C": {"bg": "black", "fg": (232, 246, 255), "acc": (255, 179, 71), "sub": (138, 160, 176), "line": (110, 210, 255),
          "font": SERIF, "glow": True, "scene": "neon"},
}

def ease(p): p = min(max(p, 0.0), 1.0); return p * p * (3 - 2 * p)

# ---------------- 背景 ----------------
def make_bg(kind):
    if kind == "dark":
        a = np.zeros((H, W, 3), np.float32); a[:] = (20, 17, 13)
        v = np.zeros((H, W), np.float32); cv2.ellipse(v, (W // 2, H // 2), (W // 2, H // 2), 0, 0, 360, 1, -1)
        v = cv2.GaussianBlur(v, (0, 0), 220); a *= (0.55 + 0.6 * v[..., None])
    elif kind == "paper":
        rng = np.random.default_rng(3); a = np.zeros((H, W, 3), np.float32); a[:] = (243, 236, 223)
        n = cv2.GaussianBlur(rng.normal(0, 1, (H // 2, W // 2)).astype(np.float32), (0, 0), 1.2)
        a += cv2.resize(n, (W, H))[..., None] * 5
        v = np.zeros((H, W), np.float32); cv2.ellipse(v, (W // 2, H // 2), (W // 2, H // 2), 0, 0, 360, 1, -1)
        v = cv2.GaussianBlur(v, (0, 0), 260); a *= (0.9 + 0.1 * v[..., None])
    else:
        a = np.zeros((H, W, 3), np.float32); a[:] = (5, 6, 8)
    return a.clip(0, 255).astype(np.uint8)

# ---------------- 文字（PILで一度だけ描いて使い回す） ----------------
_tcache = {}
def text_sprite(s, size, font, color, glow=False):
    key = (s, size, font, color, glow)
    if key not in _tcache:
        f = ImageFont.truetype(font, size); bb = f.getbbox(s); pad = 40 if glow else 8
        im = Image.new("RGBA", (bb[2] - bb[0] + pad * 2, bb[3] - bb[1] + pad * 2), (0, 0, 0, 0))
        ImageDraw.Draw(im).text((pad - bb[0], pad - bb[1]), s, font=f, fill=color + (255,))
        a = np.asarray(im).astype(np.float32) / 255
        if glow:
            g = cv2.GaussianBlur(a[..., 3], (0, 0), 10) * 0.9
            col = np.array(color, np.float32) / 255
            rgb = a[..., :3] * a[..., 3:4] + col * g[..., None] * (1 - a[..., 3:4])
            al = np.maximum(a[..., 3], g)
            a = np.dstack([rgb / np.maximum(al[..., None], 1e-4), al])
        _tcache[key] = a
    return _tcache[key]

def blit(frame, spr, cx, cy, alpha=1.0, anchor="mm"):
    h, w = spr.shape[:2]
    x0 = int(cx - w / 2) if anchor[0] == "m" else int(cx) if anchor[0] == "l" else int(cx - w)
    y0 = int(cy - h / 2)
    x1, y1 = max(x0, 0), max(y0, 0); x2, y2 = min(x0 + w, W), min(y0 + h, H)
    if x2 <= x1 or y2 <= y1: return
    s = spr[y1 - y0:y2 - y0, x1 - x0:x2 - x0]; a = s[..., 3:4] * alpha
    roi = frame[y1:y2, x1:x2].astype(np.float32)
    frame[y1:y2, x1:x2] = (roi * (1 - a) + s[..., :3] * 255 * a).astype(np.uint8)

# ---------------- 線の図（cairo で描く） ----------------
class Pen:
    def __init__(s, th):
        s.th = th; s.surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, W, H); s.c = cairo.Context(s.surf)
        s.c.set_line_cap(cairo.LINE_CAP_ROUND); s.c.set_line_join(cairo.LINE_JOIN_ROUND); s.used = False
    def col(s, role, a=1.0):
        r, g, b = s.th[role] if isinstance(role, str) else role; s.c.set_source_rgba(r / 255, g / 255, b / 255, a); s.used = True
    def poly(s, pts, role="line", a=1.0, w=4, p=1.0, close=False, dash=None, fill=None):
        if p <= 0 or a <= 0: return
        pts = list(pts) + ([pts[0]] if close else [])
        seg = [math.dist(pts[i], pts[i + 1]) for i in range(len(pts) - 1)]; tot = sum(seg) * min(p, 1); c = s.c
        if fill is not None and p >= 1:
            c.move_to(*pts[0]); [c.line_to(*q) for q in pts[1:]]; s.col(fill[0], a * fill[1]); c.fill()
        c.new_path(); c.move_to(*pts[0]); acc = 0
        for i, L in enumerate(seg):
            if acc + L >= tot:
                f = (tot - acc) / L if L else 0; c.line_to(pts[i][0] + (pts[i + 1][0] - pts[i][0]) * f, pts[i][1] + (pts[i + 1][1] - pts[i][1]) * f); break
            c.line_to(*pts[i + 1]); acc += L
        c.set_dash(dash or []); s.col(role, a); c.set_line_width(w); c.stroke(); c.set_dash([])
    def rect(s, x, y, rw, rh, **k): s.poly([(x, y), (x + rw, y), (x + rw, y + rh), (x, y + rh)], close=True, **k)
    def circle(s, x, y, r, role="line", a=1.0, w=4, fill=False, p=1.0):
        if a <= 0 or p <= 0: return
        s.c.new_path(); s.c.arc(x, y, r, -math.pi / 2, -math.pi / 2 + 2 * math.pi * min(p, 1)); s.col(role, a)
        if fill: s.c.fill()
        else: s.c.set_line_width(w); s.c.stroke()
    def onto(s, frame, glow):
        if not s.used: return
        s.surf.flush(); buf = np.ndarray((H, W, 4), np.uint8, s.surf.get_data()).astype(np.float32) / 255  # BGRA 前乗算
        rgb = buf[..., [2, 1, 0]]; a = buf[..., 3:4]
        f = frame.astype(np.float32) / 255
        if glow:
            small = cv2.resize(np.dstack([rgb, a]), (W // 4, H // 4), interpolation=cv2.INTER_AREA)
            gl = cv2.resize(cv2.GaussianBlur(small, (0, 0), 6), (W, H))
            f = f + gl[..., :3] * 1.6
        f = f * (1 - a) + rgb
        frame[:] = (f.clip(0, 1) * 255).astype(np.uint8)

# ---------------- 図のアイコン ----------------
def coat(pn, x, y, s, role="line", a=1.0, p=1.0, w=4, fill=None):
    P = [(-60, -110), (-20, -120), (0, -80), (20, -120), (60, -110), (95, -20), (75, -10), (62, -60), (62, 120), (-62, 120), (-62, -60), (-75, -10), (-95, -20)]
    pn.poly([(x + u * s, y + v * s) for u, v in P], role, a, w, p, close=True, fill=fill)
    pn.poly([(x, y - 80 * s), (x, y + 120 * s)], role, a * 0.7, max(2, w - 1), p)

def person(pn, x, y, s, role="line", a=1.0, w=4):
    pn.circle(x, y - 70 * s, 22 * s, role, a, w)
    pn.poly([(x - 34 * s, y + 60 * s), (x - 34 * s, y - 20 * s), (x, y - 40 * s), (x + 34 * s, y - 20 * s), (x + 34 * s, y + 60 * s)], role, a, w)

def door(pn, x, y, s, role="line", a=1.0, p=1.0):
    pn.rect(x - 90 * s, y - 160 * s, 180 * s, 320 * s, role=role, a=a, w=5, p=p)
    pn.rect(x - 60 * s, y - 130 * s, 120 * s, 110 * s, role=role, a=a * 0.6, w=3, p=p)
    pn.rect(x - 60 * s, y + 10 * s, 120 * s, 120 * s, role=role, a=a * 0.6, w=3, p=p)
    pn.circle(x + 62 * s, y, 7 * s, role, a, fill=True, p=p)

def lock(pn, x, y, s, role, a, opened):
    pn.rect(x - 45 * s, y - 20 * s, 90 * s, 75 * s, role=role, a=a, w=5)
    up = 34 * s * ease(opened); c = pn.c; c.new_path()
    c.arc(x, y - 20 * s - up, 30 * s, math.pi, 0); pn.col(role, a); c.set_line_width(6); c.stroke()
    pn.poly([(x - 30 * s, y - 20 * s - up), (x - 30 * s, y - 20 * s - up + 18 * s)], role, a, 6)
    pn.poly([(x + 30 * s, y - 20 * s - up), (x + 30 * s, y - 20 * s - up + (18 - 30 * ease(opened)) * s)], role, a, 6)
    pn.circle(x, y + 10 * s, 7 * s, role, a, fill=True)

# ---------------- 説明の画面（カード） ----------------
def card(name, pn, fr, th, T, at):
    """T(文の番号, 遅れ, 長さ) → 0〜1 の進み具合。at(文の番号) → その文の始まりの時刻"""
    F = th["font"]; G = th["glow"]
    def tx(s, x, y, size, role="fg", p=1.0, anchor="mm", font=None):
        if p <= 0: return
        blit(fr, text_sprite(s, size, font or F, th[role], G), x, y + 24 * (1 - ease(p)), ease(p), anchor)
    if name == "date":
        tx("1911年8月21日", W / 2, 400, 120, "acc", T(0, 0.1))
        pn.poly([(W / 2 - 330, 500), (W / 2 + 330, 500)], "line", 0.8, 2, T(0, 0.5, 0.8))
        tx("月曜日　パリ・ルーヴル美術館", W / 2, 585, 56, "fg", T(0, 0.9))
    elif name == "workers":
        tx("館内にいたのは、職人たちだけ", W / 2, 175, 72, "fg", T(2, 0.1))
        xs = [W / 2 + (i - 2) * 270 for i in range(5)]
        for i, x in enumerate(xs):
            p = T(2, 0.8 + 0.15 * i, 0.5)
            hi = i == 2 and T(4, 0.3) > 0
            coat(pn, x, 500, 1.0, "acc" if hi else "line", ease(p), 1.0 if p > 0 else 0, 5,
                 fill=(("acc" if hi else "line"), 0.25 if hi else 0.06))
        tx("全員が、同じ白い作業着", W / 2, 740, 54, "sub", T(3, 1.0))
        if T(4, 0.3) > 0:
            tx("イタリア人の男", xs[2], 330, 46, "acc", T(4, 0.3))
    elif name == "name":
        tx("ヴィンチェンツォ・ペルージャ", W / 2, 400, 104, "fg", T(5, 0.15))
        pn.poly([(W / 2 - 520, 490), (W / 2 + 520, 490)], "line", 0.7, 2, T(5, 0.6, 0.9))
        tx("イタリア人の職人", W / 2 - 170, 580, 60, "sub", T(5, 1.0))
        tx("29歳", W / 2 + 260, 580, 92, "acc", T(6, 0.1))
    elif name == "route":
        tx("職人の入り口から、モナ・リザの部屋へ", W / 2, 140, 62, "fg", T(8, 0.1))
        x0, y0, w, h = 420, 230, 1080, 520
        pn.rect(x0, y0, w, h, role="line", a=0.9 * ease(T(8, 0.0, 0.6)), w=4, p=T(8, 0, 1.0))
        for (a, b) in [((x0 + 420, y0), (x0 + 420, y0 + 380)), ((x0 + 420, y0 + 380), (x0 + 760, y0 + 380)), ((x0 + 760, y0 + 140), (x0 + w, y0 + 140))]:
            pn.poly([a, b], "line", 0.5, 3, T(8, 0.4, 0.8))
        room = (x0 + 800, y0 + 160, 330, 260)
        pr = T(9, 0.2, 0.6)
        pn.rect(*room, role="acc", a=ease(pr), w=5, fill=("acc", 0.18 * ease(pr)))
        tx("モナ・リザの部屋", room[0] + room[2] / 2, room[1] + room[3] / 2, 38, "acc", pr)
        ent = (x0 + 70, y0 + h)
        pn.poly([(ent[0] - 40, ent[1] + 50), (ent[0], ent[1] + 5), (ent[0] + 40, ent[1] + 50)], "acc", ease(T(8, 0.6, 0.4)), 5)
        tx("職人の入り口", ent[0] + 170, ent[1] - 40, 40, "acc", T(8, 0.6))
        path = [ent, (x0 + 70, y0 + 450), (x0 + 600, y0 + 450), (x0 + 600, y0 + 80), (room[0] + 165, y0 + 80), (room[0] + 165, room[1])]
        pp = T(8, 1.0, 2.2) * 0.45 + T(9, 0.0, 2.0) * 0.55
        pn.poly(path, "acc", 0.95, 6, pp, dash=[2, 16])
        if pp > 0:  # 歩く人の点
            seg = [math.dist(path[i], path[i + 1]) for i in range(len(path) - 1)]; d = sum(seg) * pp; acc = 0
            for i, L in enumerate(seg):
                if acc + L >= d:
                    f = (d - acc) / L; px = path[i][0] + (path[i + 1][0] - path[i][0]) * f; py = path[i][1] + (path[i + 1][1] - path[i][1]) * f; break
                acc += L
            else: px, py = path[-1]
            pn.circle(px, py, 13, "acc", 1, fill=True)
    elif name == "hooks4":
        tx("絵を掛ける金具は、4本", W / 2, 120, 66, "fg", T(11, 0.1))
        fx, fy, fw, fh = W / 2 - 170, 330, 340, 450
        pn.rect(fx, fy, fw, fh, role="sub", a=0.8, w=3, dash=[14, 12], p=T(11, 0.2, 0.8))
        tx("モナ・リザ", W / 2, fy + fh / 2, 44, "sub", T(11, 0.4))
        hooks = [(fx + 40, fy - 40), (fx + 110, fy - 40), (fx + fw - 110, fy - 40), (fx + fw - 40, fy - 40)]
        for i, (hx, hy) in enumerate(hooks):
            p = T(11, 0.6 + 0.3 * i, 0.4)
            pn.poly([(hx - 18, hy - 20), (hx, hy + 18), (hx + 18, hy - 20)], "acc", ease(p), 6)
            tx(str(i + 1), hx, hy - 50, 38, "acc", p)
    elif name == "layers":
        tx("階段で、額とガラスのケースを外す", W / 2, 140, 66, "fg", T(13, 0.1))
        sp = ease(T(13, 0.5, 1.6))
        items = [("額", "acc", 0), ("ガラスのケース", "sub", 1), ("板（モナ・リザ）", "fg", 2)]
        for lab, role, k in items:
            dx, dy = (k - 1) * 330 * sp, (k - 1) * -40 * sp
            x, y = W / 2 - 150 + dx, 280 + dy
            if k == 0: pn.rect(x, y, 300, 400, role=role, a=1, w=14)
            elif k == 1:
                pn.rect(x + 10, y + 10, 280, 380, role=role, a=0.9, w=3)
                pn.poly([(x + 60, y + 120), (x + 160, y + 40)], role, 0.7, 3); pn.poly([(x + 60, y + 190), (x + 230, y + 50)], role, 0.5, 3)
            else:
                pn.rect(x + 26, y + 26, 248, 348, role=role, a=0.9, w=3, fill=(role, 0.10))
            tx(lab, x + 150, y + 470, 40, role, T(13, 0.9 + 0.25 * k))
    elif name == "coat":
        tx("板を作業着の下に隠して、外へ", W / 2, 150, 66, "fg", T(15, 0.1))
        coat(pn, W / 2 - 120, 520, 2.2, "line", 1, T(15, 0.2, 1.0), 6)
        pb = T(15, 0.9, 0.8)
        pn.rect(W / 2 - 195, 390, 150, 220, role="acc", a=ease(pb), w=5, dash=[12, 10], fill=("acc", 0.12 * ease(pb)))
        tx("モナ・リザ", W / 2 - 120, 500, 32, "acc", pb)
        for i in range(3):  # 外へ歩く矢印
            p = T(15, 1.6 + 0.2 * i, 0.4)
            ax = W / 2 + 230 + i * 120
            pn.poly([(ax - 30, 460), (ax + 10, 500), (ax - 30, 540)], "acc", ease(p), 7)
        tx("外へ", W / 2 + 350, 610, 50, "acc", T(15, 2.0))
    elif name == "door":
        tx("出口の扉には、鍵が…", W / 2, 150, 68, "fg", T(16, 0.1))
        door(pn, W / 2 - 300, 520, 1.3, "line", 1, T(16, 0.3, 0.9))
        lock(pn, W / 2 + 40, 520, 1.6, "acc", ease(T(16, 0.8)), T(17, 1.4, 0.8))
        pa = T(17, 0.2)
        if pa > 0:
            person(pn, W / 2 + 400, 540, 1.6, "line", ease(pa), 5)
            tx("水道の職人", W / 2 + 400, 720, 46, "fg", pa)
            tx("（開けてくれた、と言われている）", W / 2, 240, 44, "sub", T(17, 2.0))

# ---------------- 場面の絵・本物の絵 ----------------
_img = {}
def load(path):
    if path not in _img: _img[path] = np.asarray(Image.open(path).convert("RGB"))
    return _img[path]

def scene_full(fr, arr, target, p, th, dim=1.0, gray=0.0, zoom=0.80):
    """16:9 の窓を、寄る先（target）へ向けてゆっくり進める。字幕のある下の26%は使わない"""
    h, w = arr.shape[:2]; usable = int(h * 0.74)
    tx, ty = target[0] * w, target[1] * h
    pw0 = w; ph0 = pw0 * H / W
    pw1 = w * zoom; ph1 = pw1 * H / W
    q = ease(p)
    cx = w / 2 + (tx - w / 2) * (0.6 + 0.4 * q); cy = ty
    pw = pw0 + (pw1 - pw0) * q; ph = pw * H / W
    x0 = min(max(cx - pw / 2, 0), w - pw); y0 = min(max(cy - ph / 2, 0), usable - ph)
    s = W / pw; M = np.float32([[s, 0, -x0 * s], [0, s, -y0 * s]])
    out = cv2.warpAffine(arr, M, (W, H), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)
    if gray: g = cv2.cvtColor(cv2.cvtColor(out, cv2.COLOR_RGB2GRAY), cv2.COLOR_GRAY2RGB); out = cv2.addWeighted(out, 1 - gray, g, gray, 0)
    if dim != 1.0: out = cv2.convertScaleAbs(out, alpha=dim)
    fr[:] = out
    # 寄る先の位置（画面の座標）を返す
    return ((tx - x0) * s, (ty - y0) * s)

def scene_framed(fr, arr, target, p, th, label, F):
    h, w = arr.shape[:2]; usable = int(h * 0.74)
    cw = w * 0.92; ch = cw * 3 / 4
    cx, cy = target[0] * w, target[1] * h
    z = 1.0 + 0.06 * ease(p); cw2, ch2 = cw / z, ch / z
    x0 = min(max(cx - cw2 / 2, 0), w - cw2); y0 = min(max(cy - ch2 / 2, 0), usable - ch2)
    crop = arr[int(y0):int(y0 + ch2), int(x0):int(x0 + cw2)]
    ow, oh = 933, 700; img = cv2.resize(crop, (ow, oh), interpolation=cv2.INTER_AREA)
    X, Y = (W - ow) // 2, 60
    sh = np.zeros((H, W), np.float32); cv2.rectangle(sh, (X + 14, Y + 22), (X + ow + 14, Y + oh + 22), 1, -1)
    sh = cv2.GaussianBlur(sh, (0, 0), 18); fr[:] = (fr.astype(np.float32) * (1 - 0.35 * sh[..., None])).astype(np.uint8)
    cv2.rectangle(fr, (X - 16, Y - 16), (X + ow + 16, Y + oh + 16), (252, 250, 245), -1)
    fr[Y:Y + oh, X:X + ow] = img
    blit(fr, text_sprite(label, 34, F, th["sub"]), W / 2, Y + oh + 50, 1.0)
    return ((cx - x0) / cw2 * ow + X, (cy - y0) / ch2 * oh + Y)

def painting(fr, pn, th, mode, T, F, G):
    arr = load(os.path.join(ROOT, "src", "mona_lisa.jpg")); h, w = arr.shape[:2]
    ph = 740; pw = int(w * ph / h); X, Y = W / 2 - pw / 2 - 120, 60
    img = cv2.resize(arr, (pw, ph), interpolation=cv2.INTER_AREA)
    if mode == "A":
        cv2.rectangle(fr, (int(X) - 30, Y - 30), (int(X) + pw + 30, Y + ph + 30), (120, 92, 46), -1)
        cv2.rectangle(fr, (int(X) - 30, Y - 30), (int(X) + pw + 30, Y + ph + 30), (196, 160, 90), 4)
        cv2.rectangle(fr, (int(X) - 8, Y - 8), (int(X) + pw + 8, Y + ph + 8), (70, 52, 26), 6)
    elif mode == "B":
        sh = np.zeros((H, W), np.float32); cv2.rectangle(sh, (int(X) + 12, Y + 18), (int(X) + pw + 12, Y + ph + 18), 1, -1)
        sh = cv2.GaussianBlur(sh, (0, 0), 16); fr[:] = (fr.astype(np.float32) * (1 - 0.35 * sh[..., None])).astype(np.uint8)
    fr[Y:Y + ph, int(X):int(X) + pw] = img
    if mode == "C": pn.rect(X - 14, Y - 14, pw + 28, ph + 28, role="line", a=1, w=3)
    # 縦の寸法線
    lx = X + pw + 110; p = T(14, 0.8, 1.2)
    pn.poly([(lx, Y + ph / 2), (lx, Y)], "acc", 1, 4, p); pn.poly([(lx, Y + ph / 2), (lx, Y + ph)], "acc", 1, 4, p)
    for yy in (Y, Y + ph): pn.poly([(lx - 22, yy), (lx + 22, yy)], "acc", ease(p), 4)
    if p > 0:
        blit(fr, text_sprite("約77cm", 78, F, th["acc"], G), lx + 170, Y + ph / 2 - 30, ease(T(14, 1.4)))
        blit(fr, text_sprite("ポプラの木の板", 46, F, th["fg"], G), lx + 175, Y + ph / 2 + 60, ease(T(14, 2.2)))

# ---------------- 字幕 ----------------
SUBF = ImageFont.truetype(SANS, 58)
def sub_chunks(text):
    ph = K.phrases(text); lines, cur, mor, curm = [], "", [], 0
    for s, m in ph:
        if cur and len(cur + s) > 24: lines.append(cur); mor.append(curm); cur, curm = "", 0
        cur += s; curm += m
    if cur: lines.append(cur); mor.append(curm)
    ch = [(lines[i:i + 2], sum(mor[i:i + 2])) for i in range(0, len(lines), 2)]; tot = sum(m for _, m in ch) or 1
    return [(ls, m / tot) for ls, m in ch]

_sc = {}
def sub_img(lines):
    k = "\n".join(lines)
    if k not in _sc:
        h = 78 * len(lines) + 70
        im = Image.new("RGBA", (W, h), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
        for y in range(h): d.line([(0, y), (W, y)], fill=(0, 0, 0, int(140 * min(1, y / (h * 0.45)))))
        for i, t in enumerate(lines):
            d.text((W / 2, 58 + i * 78), t, font=SUBF, fill=(255, 255, 255, 255), stroke_width=5, stroke_fill=(0, 0, 0, 255), anchor="mm")
        a = np.asarray(im).astype(np.float32) / 255; _sc.clear(); _sc[k] = (a[..., :3] * a[..., 3:4], a[..., 3:4])
    return _sc[k]

# ---------------- 声 ----------------
def tts(text, cache):
    t = to_tts(text).replace("「", "").replace("」", "")
    p = os.path.join(cache, hashlib.md5(t.encode()).hexdigest() + ".npy")
    if os.path.exists(p): return np.load(p)
    x, sr = pyopenjtalk.tts(t, speed=1.0); x = (x / 32768).astype(np.float32)
    nz = np.where(np.abs(x) > 0.01)[0]
    if len(nz): x = x[max(0, nz[0] - 480): nz[-1] + 2400]
    x = x / (np.abs(x).max() + 1e-9) * 0.8; np.save(p, x); return x

# ---------------- 組み立て ----------------
def build(var, out, stills=(), scenes_dir=None):
    th = THEMES[var[0]]; plan = PLAN_PICS if var == "A1" else PLAN_MORE
    work = os.path.join(ROOT, "work", "style_proto"); os.makedirs(work, exist_ok=True)
    scenes_dir = scenes_dir or os.path.join(work, "scenes")
    t = 0.7; st, en, voice = [], [], []
    for s in SENTS:
        v = tts(s, work); d = len(v) / SR; st.append(t); en.append(t + d); voice.append((t, v)); t += d + 0.45
    END = t + 1.0
    shots = []
    for kind, name, (a, b) in plan:
        shots.append({"kind": kind, "name": name, "t0": st[a] - 0.25, "t1": en[b] + 0.3, "a": a, "b": b})
    shots[0]["t0"] = 0
    for x, y in zip(shots, shots[1:]): x["t1"] = y["t0"]
    shots[-1]["t1"] = END
    bg = make_bg(th["bg"])

    def T(i, dt=0.0, dur=0.6):
        def f(now): return min(max((now - st[i] - dt) / dur, 0.0), 1.0)
        return f

    def draw(sh, now):
        fr = bg.copy(); pn = Pen(th)
        Tn = lambda i, dt=0.0, dur=0.6: T(i, dt, dur)(now)
        p = (now - sh["t0"]) / max(sh["t1"] - sh["t0"], 0.1)
        if sh["kind"] == "card":
            card(sh["name"], pn, fr, th, Tn, None)
        elif sh["kind"] == "paint":
            painting(fr, pn, th, var[0], Tn, th["font"], th["glow"])
        else:
            sc = SCENES[sh["name"]]; arr = load(os.path.join(scenes_dir, sc["file"]))
            if th["scene"] == "framed":
                scene_framed(fr, arr, sc["target"], p, th, sc["label"], th["font"])
            else:
                pos = scene_full(fr, arr, sc["target"], p, th, *((0.55, 0.65) if th["scene"] == "neon" else (1.0, 0.0)), zoom=sc.get("zoom", 0.80))
                if th["scene"] == "neon":  # 寄る先を光る輪で示す
                    pn.circle(pos[0], pos[1], 150, "acc", 1, 5, p=min(1, max(0, (p - 0.1) * 2)))
                else:
                    blit(fr, text_sprite(sc["label"], 30, SANS, (230, 222, 205)), 40, 40, 0.85, "lm")
        pn.onto(fr, th["glow"])
        return fr

    subs = []
    for i, s in enumerate(SENTS):
        tt = st[i]
        for ls, frac in sub_chunks(s):
            d = (en[i] - st[i]) * frac; subs.append((tt, tt + d + 0.1, ls)); tt += d

    def frame(now):
        i = next((j for j, s in enumerate(shots) if s["t0"] <= now < s["t1"]), len(shots) - 1)
        f = draw(shots[i], now)
        if i + 1 < len(shots) and now > shots[i]["t1"] - XF / 2:
            a = (now - (shots[i]["t1"] - XF / 2)) / XF; f = cv2.addWeighted(f, 1 - a, draw(shots[i + 1], now), a, 0)
        elif i > 0 and now < shots[i]["t0"] + XF / 2:
            a = 0.5 + (now - shots[i]["t0"]) / XF; f = cv2.addWeighted(draw(shots[i - 1], now), 1 - a, f, a, 0)
        s = next((x for x in subs if x[0] <= now < x[1]), None)
        if s:
            pm, al = sub_img(s[2]); h = pm.shape[0]; y0 = H - h
            roi = f[y0:].astype(np.float32); f[y0:] = (roi * (1 - al) + pm * 255).astype(np.uint8)
        return f

    if stills:
        for x in stills:
            p = out.replace(".mp4", f"_{x:05.1f}.jpg"); Image.fromarray(frame(x)).save(p, quality=85)
        print("stills", len(stills), "END", round(END, 1)); return

    n = int(END * SR); a = np.zeros(n, np.float32)
    for t0, v in voice:
        s0 = int(t0 * SR); a[s0:s0 + len(v)] += v[:max(0, min(len(v), n - s0))]
    music = bgm.piano(END + 2, style="P5", bpm=66)[:n]; music = np.pad(music, (0, max(0, n - len(music))))
    music = music / (np.abs(music).max() + 1e-9) * 0.11
    mix = a + music; mix[-SR:] *= np.linspace(1, 0, SR)
    wav = out.replace(".mp4", ".wav")
    with wave.open(wav, "wb") as w: w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR); w.writeframes((np.clip(mix, -1, 1) * 32767).astype(np.int16).tobytes())
    ff = subprocess.Popen(["ffmpeg", "-loglevel", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
                           "-i", wav, "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "160k",
                           "-shortest", "-movflags", "+faststart", out], stdin=subprocess.PIPE)
    for k in range(int(END * FPS)): ff.stdin.write(frame(k / FPS).tobytes())
    ff.stdin.close(); ff.wait(); os.remove(wav); print("完成", out, round(END, 1), "秒")

if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("var", choices=["A1", "A2", "B", "C"]); ap.add_argument("out")
    ap.add_argument("--still", type=float, nargs="*", default=()); ap.add_argument("--scenes")
    a = ap.parse_args(); build(a.var, a.out, a.still, a.scenes)
