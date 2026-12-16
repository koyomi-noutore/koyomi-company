"""声に合わせて言葉が色づく字幕（カラオケ字幕）。2026-11-30。
- 区切り：pyopenjtalk の解析で「アクセント句」（だいたい文節）ごとに分ける。
- 時刻：文ごとの声の長さを、句のモーラ数で割り振る。読点（、）の無音は声の中から見つけて合わせる。
- 見た目：
    karaoke  … 文を最大2行で出し、今読んでいる句を黄色に。読み終えた句は白、まだの句は白の半透明。
    pop      … 今読んでいる句とその前後だけを大きく出す（英語圏のショートでよくある1〜3語ずつの形）。今の句は黄色で少し大きく。
"""
import numpy as np, pyopenjtalk
from PIL import Image, ImageDraw, ImageFont

SANS = "/usr/share/fonts/opentype/noto/NotoSansCJK-Black.ttc"
YEL = (255, 212, 0)

def phrases(text):
    """文をアクセント句に分ける。[(表記, モーラ数)]
    表記は必ず台本の文字そのもの（12-16 #17）。pyopenjtalk は数字を漢数字に、英数字を全角に変えるので、
    区切りの位置だけを使い、文字は台本から切り出す（「100億」が「100」、「2人」が「二人」になっていた）。"""
    import difflib, unicodedata
    nj = pyopenjtalk.run_frontend(text)
    out = []; prev = None
    for n in nj:
        s, m = n["string"], max(0, n["mora_size"])
        g1 = n["pos_group1"]
        attach = (n["pos"] in ("助詞", "助動詞", "記号") or g1 in ("接尾", "非自立") or m == 0
                  or (prev is not None and prev["pos_group1"] == "数" and g1 == "数"))
        if out and attach:
            out[-1][0] += s; out[-1][1] += m
        else:
            out.append([s, m])
        prev = n
    src = text.strip()
    A = unicodedata.normalize("NFKC", "".join(s for s, _ in out)); B = unicodedata.normalize("NFKC", src)
    ops = difflib.SequenceMatcher(None, A, B, autojunk=False).get_opcodes()
    def to_src(i):   # 区切りの位置を台本の位置に移す（数字の途中では切らない）
        for tag, a0, a1, b0, b1 in ops:
            if a0 <= i < a1 or (i == a1 == len(A)):
                return b0 + (i - a0) if tag == "equal" else (b0 if i == a0 else b1)
        return len(B)
    res, pos, cut = [], 0, 0
    for s, m in out:
        pos += len(unicodedata.normalize("NFKC", s)); e = to_src(pos)
        res.append([src[cut:e], m]); cut = e
    if res: res[-1][0] += src[cut:]
    res = [(s, m) for s, m in res if s.strip()]
    if "".join(s for s, _ in res) != src.replace(" ", "") and "".join(s for s, _ in res) != src:   # V-14：字幕は台本と1字も違えない
        raise ValueError(f"字幕が台本と合いません：{''.join(s for s, _ in res)} ／ 台本：{src}")
    return res

def speech_runs(v, sr, thr=0.02, min_gap=0.12):
    """声の中の、無音で区切られた区間 [(始, 終)]（秒）。"""
    w = int(0.01 * sr); e = np.sqrt(np.convolve(v ** 2, np.ones(w) / w, "same"))
    on = e > thr; runs = []; i = 0; n = len(on)
    while i < n:
        if on[i]:
            j = i
            while j < n and on[j]: j += 1
            runs.append([i / sr, j / sr]); i = j
        else: i += 1
    merged = []
    for a, b in runs:
        if merged and a - merged[-1][1] < min_gap: merged[-1][1] = b
        else: merged.append([a, b])
    return merged

def timed_phrases(text, v, sr, t0):
    """文の各句に、話し始めと終わりの時刻を付ける。"""
    ph = phrases(text)
    runs = speech_runs(v, sr)
    clauses, cur = [], []
    for p in ph:
        cur.append(p)
        if p[0].endswith(("、", "。")): clauses.append(cur); cur = []
    if cur: clauses.append(cur)
    if len(runs) != len(clauses):  # 合わなければ、文全体をモーラ数で割り振る
        runs = [[runs[0][0], runs[-1][1]]] if runs else [[0, len(v) / sr]]; clauses = [ph]
    out = []
    for (a, b), cl in zip(runs, clauses):
        tot = sum(m for _, m in cl) or 1; t = a
        for s, m in cl:
            d = (b - a) * m / tot; out.append((s, t0 + t, t0 + t + d)); t += d
    return out

def wrap_phrases(ph, maxc=15):
    lines, cur, n = [], [], 0
    for i, (s, a, b) in enumerate(ph):
        if cur and n + len(s) > maxc: lines.append(cur); cur, n = [], 0
        cur.append(i); n += len(s)
    if cur: lines.append(cur)
    return lines

def draw_karaoke(im, sent_ph, t, y=1480, size=62):
    """今の文を最大2行で。今の句＝黄色、読み終えた句＝白、まだの句＝白の半透明。"""
    if not sent_ph: return im
    f = ImageFont.truetype(SANS, size)
    im = im.convert("RGBA"); lay = Image.new("RGBA", im.size, (0, 0, 0, 0)); d = ImageDraw.Draw(lay)
    lines = wrap_phrases(sent_ph)
    if len(lines) > 2:  # 3行以上になる長い文は、今の句を含む2行だけ
        cur = max(k for k, ln in enumerate(lines) if sent_ph[ln[0]][1] <= t) if t >= sent_ph[0][1] else 0
        s0 = min(cur - (cur % 2), len(lines) - 2); lines = lines[s0:s0 + 2]
    for li, ln in enumerate(lines):
        texts = [sent_ph[i][0] for i in ln]
        wtot = sum(d.textlength(s, font=f) for s in texts); x = (im.width - wtot) / 2
        yy = y + li * int(size * 1.35)
        for i in ln:
            s, a, b = sent_ph[i]
            if a <= t < b: col = YEL + (255,)
            elif t >= b: col = (255, 255, 255, 255)
            else: col = (255, 255, 255, 150)
            d.text((x, yy), s, font=f, fill=col, stroke_width=8, stroke_fill=(0, 0, 0, 255 if col[3] == 255 else 150))
            x += d.textlength(s, font=f)
    im.alpha_composite(lay); return im.convert("RGB")

def draw_pop(im, all_ph, t, y=1520, size=92):
    """今の句と、その直前の句だけを大きく。今の句は黄色で、出た瞬間に少し大きく。"""
    k = next((i for i, (s, a, b) in enumerate(all_ph) if a <= t < b + 0.15), None)
    if k is None: return im
    s, a, b = all_ph[k]
    pop = 1.0 + 0.18 * max(0, 1 - (t - a) / 0.12)
    f = ImageFont.truetype(SANS, int(size * pop)); fp = ImageFont.truetype(SANS, int(size * 0.62))
    im = im.convert("RGBA"); lay = Image.new("RGBA", im.size, (0, 0, 0, 0)); d = ImageDraw.Draw(lay)
    prev = all_ph[k - 1] if k > 0 and all_ph[k - 1][2] > a - 0.05 and not all_ph[k - 1][0].endswith("。") else None
    if prev:
        d.text((im.width / 2, y - size * 0.85), prev[0], font=fp, fill=(255, 255, 255, 255), anchor="mm",
               stroke_width=7, stroke_fill=(0, 0, 0, 255))
    d.text((im.width / 2, y + size * 0.15), s.rstrip("、。"), font=f, fill=YEL + (255,), anchor="mm",
           stroke_width=11, stroke_fill=(0, 0, 0, 255))
    im.alpha_composite(lay); return im.convert("RGB")

RED = (255, 55, 45)

def mark_sentence(ph, keys):
    """文全体で強調語の位置を探し、句ごとの「赤くする文字」の印に分ける（句をまたぐ強調語にも対応）。"""
    text = "".join(p[0] for p in ph); m = [False] * len(text)
    for kw in keys:
        st = text.find(kw)
        while st >= 0:
            for j in range(st, st + len(kw)): m[j] = True
            st = text.find(kw, st + 1)
    out, i = [], 0
    for p in ph:
        out.append(tuple(p[:3]) + (m[i:i + len(p[0])],)); i += len(p[0])
    return out

def draw_one(im, all_ph, t, y=1540, size=84, base=(255, 255, 255), emph=RED):
    """決定版（2026-11-30 Ichiro：B）：今読んでいる文節だけを出す。大きさはすべて同じ。強調は色だけ（基本は白、強調は赤）。
    all_ph：[(句, 始, 終, 赤くする文字の印)]（mark_sentence で作る）"""
    k = next((i for i, p in enumerate(all_ph) if p[1] <= t < p[2] + 0.15), None)
    if k is None: return im
    s, _, _, marks = all_ph[k]
    while s and s[-1] in "、。": s = s[:-1]; marks = marks[:-1]
    f = ImageFont.truetype(SANS, size)
    im = im.convert("RGBA"); lay = Image.new("RGBA", im.size, (0, 0, 0, 0)); d = ImageDraw.Draw(lay)
    x = (im.width - d.textlength(s, font=f)) / 2
    for ch, mk in zip(s, marks):
        d.text((x, y), ch, font=f, fill=(emph if mk else base) + (255,), anchor="lm", stroke_width=11, stroke_fill=(0, 0, 0, 255))
        x += d.textlength(ch, font=f)
    im.alpha_composite(lay); return im.convert("RGB")

def group_units(ph, maxc=12, short=5):
    """字幕の1回分の塊を作る（2026-11-30 案4）。
    1) 文（。）で区切る。読点（、）でも区切るが、short字以下の短い塊は次とつなぐ。
    2) maxc字を超える塊は、助詞で終わる文節の後ろで、なるべく均等になる所で割る（「ルーヴル｜美術館」のような名詞の途中では割らない）。"""
    n = lambda u: sum(len(p[0].rstrip("、。")) for p in u)
    clauses, cur = [], []
    for p in ph:
        cur.append(p)
        if p[0].endswith("。") or (p[0].endswith("、") and n(cur) > short):
            clauses.append(cur); cur = []
    if cur: clauses.append(cur)
    out = []
    def split(u):
        if n(u) <= maxc or len(u) == 1: out.append(u); return
        best = None
        for i in range(1, len(u)):
            prev = u[i - 1][0].rstrip("、。")
            ok = (prev[-1:] in "のはがにをでへともてく" and prev not in ("この", "その", "あの", "どの")) or u[i - 1][0].endswith("、")
            score = max(n(u[:i]), n(u[i:])) + (0 if ok else 100)
            if best is None or score < best[0]: best = (score, i)
        split(u[:best[1]]); split(u[best[1]:])
    for c in clauses: split(c)
    return out

def unit_list(sents, keys, maxc=12):
    """文ごとの句（時刻付き）から、字幕1回分の塊 [(文字の並び[(字, 赤か)], 始, 終)] を作る（案4）。"""
    out = []
    for sp in sents:
        for u in group_units(mark_sentence(sp, keys), maxc):
            chars = [(" " if c == "、" else c, m) for s, _, _, mk in u for c, m in zip(s, mk) if c != "。"]
            while chars and chars[-1][0] == " ": chars.pop()   # 文中の読点は空白にして残し、末尾の読点は消す
            out.append((chars, u[0][1], u[-1][2]))
    return out

def draw_unit(im, units, t, y=1540, size=84, base=(255, 255, 255), emph=RED, hold=0.15):
    """今の塊を1行で出す。大きさはすべて同じ。強調は色だけ。"""
    ks = [i for i, (c, a, b) in enumerate(units) if a <= t < b + hold]
    if not ks: return im
    k = ks[-1]   # 声が重なる所では、新しく始まった方を出す
    chars = units[k][0]; f = ImageFont.truetype(SANS, size)
    im = im.convert("RGBA"); lay = Image.new("RGBA", im.size, (0, 0, 0, 0)); d = ImageDraw.Draw(lay)
    x = (im.width - sum(d.textlength(c, font=f) for c, _ in chars)) / 2
    for c, m in chars:
        d.text((x, y), c, font=f, fill=(emph if m else base) + (255,), anchor="lm", stroke_width=11, stroke_fill=(0, 0, 0, 255))
        x += d.textlength(c, font=f)
    im.alpha_composite(lay); return im.convert("RGB")
