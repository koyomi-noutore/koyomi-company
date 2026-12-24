"""長尺のテスト版（0円）を作る。2026-12-25。本番用ではなく「見え方」を確かめるためのもの。
- 声：Open JTalk（pyopenjtalk・無料）。読みは yomi.tsv を通す。
- 映像：手元の著作権切れの絵（src/）と、ショート01の場面の絵（/home/claude/meiga/telop、新しくは作らない）に、
  ゆっくりしたカメラの動きを付ける。手元に無い古い写真は「写真：〇〇（本番で差し込み）」の文字カードで場所だけ示す。
- 字幕：自前（台本の文字そのまま。1行24字・2行まで）。Gemini は使わない。
- 曲：bgm.py（fluidsynth で合成・無料）。声の間は小さく、章の扉で少し上げる。
使い方：python3 -I scripts/long_test.py <台本.md> <出力.mp4> [--limit 秒] [--still 秒 ...]
"""
import os, re, sys, json, subprocess, hashlib, argparse
sys.path.insert(0, os.path.dirname(__file__))
import numpy as np, cv2, pyopenjtalk
from PIL import Image, ImageDraw, ImageFont, ImageFilter
import bgm, karaoke as K
from yomi import to_tts

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SHORT = "/home/claude/meiga/telop"
W, H, FPS, SR = 1920, 1080, 24, 48000
SANS = "/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc"
SERIF = "/usr/share/fonts/opentype/noto/NotoSerifCJK-Bold.ttc"
GOLD, INK = (216, 184, 106), (20, 17, 13)
XF = 0.5          # 絵の切り替えの重ね（秒）
MAX_SHOT = 9.0    # 同じ構図が続く上限（秒）。超えたら同じ絵の別の構図へ

# ---------------- 台本を読む ----------------
def parse(md):
    secs, cur, mode = [], None, None
    for ln in open(md, encoding="utf-8"):
        ln = ln.rstrip("\n")
        if ln.startswith("## "):
            if ln.startswith("## 映像の材料"): break
            cur = {"title": re.sub(r"（[0-9:〜]+）$", "", ln[3:]).strip(), "sents": []}; secs.append(cur); mode = None
        elif ln.startswith("【語り】"): mode = "v"
        elif ln.startswith("【映像】"): mode = None
        elif cur is not None and mode == "v":
            if not ln.strip():
                if cur["sents"]: cur["sents"][-1]["para"] = True
                continue
            for s in re.findall(r"[^。？！]+[。？！]?", ln.strip()):
                if s.strip(): cur["sents"].append({"text": s.strip(), "para": False})
    return secs

# ---------------- 絵と構図 ----------------
def _rgb(p): return np.asarray(Image.open(p).convert("RGB"))

def framed(arr, bg_blur=True):
    """縦長・正方形の絵を、16:9 の画面に収める（背景は同じ絵をぼかして暗く）。"""
    im = Image.fromarray(arr); h = 1000; w = int(im.width * h / im.height)
    bg = im.resize((W, int(im.height * W / im.width))).crop((0, 0, W, H)).filter(ImageFilter.GaussianBlur(40))
    bg = Image.blend(bg, Image.new("RGB", (W, H), (0, 0, 0)), 0.6)
    bg.paste(im.resize((w, h), Image.LANCZOS), ((W - w) // 2, (H - h) // 2))
    return np.asarray(bg)

IMG = {}
def img(key):
    if key not in IMG:
        src = {"mona": os.path.join(ROOT, "src", "mona_lisa.jpg"), "room": f"{SHORT}/cl_5.png", "enter": f"{SHORT}/cl_14.5.png",
               "steal": f"{SHORT}/cl_21.5.png", "paper": f"{SHORT}/cl_29.5.png", "crowd": f"{SHORT}/cl_36.png",
               "trunk": f"{SHORT}/cl_40.5.png", "wall": f"{SHORT}/clean37.png"}[key.split(":")[0]]
        IMG[key] = framed(_rgb(src)) if key.endswith(":full") else _rgb(src)
    return IMG[key]

# 構図：(中心x, 中心y, 幅) を絵の幅に対する割合で。始め→終わりへゆっくり動かす
SHOTS = {
    "mona:full":  [((.5, .5, 1.0), (.5, .48, .9))],
    "mona":       [((.5, .30, .60), (.5, .27, .45)), ((.5, .82, .75), (.5, .80, .6)), ((.22, .42, .5), (.2, .40, .42)), ((.5, .5, 1.0), (.5, .35, .7))],
    "room":       [((.5, .55, 1.0), (.5, .52, .88)), ((.62, .62, .7), (.6, .6, .55)), ((.45, .5, .8), (.5, .52, .65))],
    "room:full":  [((.5, .5, 1.0), (.5, .5, .92))],
    "enter":      [((.5, .52, 1.0), (.6, .57, .7)), ((.62, .6, .5), (.62, .58, .4))],
    "steal":      [((.5, .5, 1.0), (.55, .56, .7)), ((.55, .58, .5), (.55, .55, .4))],
    "paper":      [((.5, .38, 1.0), (.6, .78, .85)), ((.62, .8, .7), (.6, .78, .55))],
    "crowd":      [((.5, .6, 1.0), (.5, .66, .85)), ((.5, .3, .95), (.5, .45, .95))],
    "trunk":      [((.5, .45, 1.0), (.4, .72, .8)), ((.4, .75, .6), (.42, .72, .5))],
    "wall":       [((.5, .42, .8), (.5, .46, .55)), ((.5, .76, 1.0), (.5, .7, .9))],
    "wall:full":  [((.5, .5, 1.0), (.5, .5, .92))],
}

def ease(p): return p * p * (3 - 2 * p)

def cam(arr, r0, r1, p):
    h, w = arr.shape[:2]
    cx, cy, rw = [a + (b - a) * ease(p) for a, b in zip(r0, r1)]
    pw = rw * w; ph = pw * H / W
    if ph > h: ph = h; pw = ph * W / H
    x0 = min(max(cx * w - pw / 2, 0), w - pw); y0 = min(max(cy * h - ph / 2, 0), h - ph)
    s = W / pw
    M = np.float32([[s, 0, -x0 * s], [0, s, -y0 * s]])
    return cv2.warpAffine(arr, M, (W, H), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)

# ---------------- 文字カード ----------------
def _font(p, n): return ImageFont.truetype(p, n)

def card(kind, a, b=""):
    im = Image.new("RGB", (W, H), INK); d = ImageDraw.Draw(im)
    vig = np.zeros((H, W), np.float32); cv2.ellipse(vig, (W // 2, H // 2), (W // 2, H // 2), 0, 0, 360, 1, -1)
    vig = cv2.GaussianBlur(vig, (0, 0), 200)
    if kind == "title":
        f1, f2 = _font(SERIF, 54), _font(SERIF, 84)
        d.text((W / 2, H / 2 - 90), a, font=f1, fill=GOLD, anchor="mm")
        d.line([(W / 2 - 260, H / 2 - 30), (W / 2 + 260, H / 2 - 30)], fill=GOLD, width=2)
        parts = b.split("、", 1) if len(b) > 16 and "、" in b else [b]
        parts = [p_ + ("、" if j == 0 and len(parts) > 1 else "") for j, p_ in enumerate(parts)]
        for i, t in enumerate([x for p_ in parts for x in _wrap(p_, 18)]): d.text((W / 2, H / 2 + 60 + i * 110), t, font=f2, fill=(240, 232, 214), anchor="mm")
    elif kind == "ph":   # 手元に無い写真の場所
        d.rectangle([W / 2 - 560, H / 2 - 330, W / 2 + 560, H / 2 + 250], outline=(110, 96, 70), width=3)
        d.text((W / 2, H / 2 - 60), a, font=_font(SERIF, 64), fill=(225, 214, 190), anchor="mm")
        d.text((W / 2, H / 2 + 40), "（写真・本番で差し込み）", font=_font(SANS, 34), fill=(140, 124, 96), anchor="mm")
    else:                # text：大きな文字＋小さな説明
        lines = _wrap(a, 14)
        for i, t in enumerate(lines): d.text((W / 2, H / 2 - 120 + i * 130 - (len(lines) - 1) * 50), t, font=_font(SERIF, 104), fill=GOLD, anchor="mm")
        if b: d.text((W / 2, H / 2 + 120 + (len(lines) - 1) * 70), b, font=_font(SANS, 44), fill=(225, 214, 190), anchor="mm")
    arr = np.asarray(im).astype(np.float32) * (0.55 + 0.45 * vig[..., None])
    return arr.clip(0, 255).astype(np.uint8)

def _wrap(t, n): return [t[i:i + n] for i in range(0, len(t), n)] if t else []

# ---------------- 文ごとの映像の割り当て（台本の言葉で決める） ----------------
RULES = [  # (文に含まれる言葉, 映像)。上から順に最初に当たったもの。当たらなければ前の映像を続ける
    ("壁から、一枚の絵が消えました", "wall:0"), ("毎日のように人が押し寄せます", "wall:1"), ("空っぽの壁です", "wall:0"),
    ("消えた絵の名前は", "mona:full"), ("今でこそ世界で", "mona:0"), ("ひとりの泥棒なのです", "steal:0"), ("一緒に立ち会って", "room:full"),
    ("生い立ちから", "mona:full"), ("レオナルド・ダ・ヴィンチです", "ph:ダ・ヴィンチの自画像（素描）"), ("1500年代", "text:1500年代のはじめ|描き始め"),
    ("商人の妻", "mona:0"), ("注文した商人に渡しませんでした", "mona:1"), ("完璧を求める", "mona:2"), ("腕前を見せる", "mona:3"),
    ("フランソワ1世に招かれ", "ph:フランス王 フランソワ1世の肖像"), ("1519年", "text:1519年|ダ・ヴィンチ、フランスで亡くなる"),
    ("フランス王のものになり", "mona:full"), ("フランス革命", "text:フランス革命|王の美術品 → ルーヴル美術館へ"), ("ナポレオン", "text:皇帝ナポレオン|寝室に飾った時期も"),
    ("110年ほど前", "room:0"), ("防弾ガラス", "room:2"), ("入場が無料", "text:入場は無料|警備員は少なかった"),
    ("写真を撮るために", "room:1"), ("誰も気にしなかった", "room:full"), ("事件の朝の", "room:0"),
    ("1911年8月21日", "text:1911年8月21日（月）|休館日"), ("掃除や修理", "room:1"), ("白い作業着を着て", "enter:0"),
    ("ヴィンチェンツォ・ペルージャ", "text:ヴィンチェンツォ・ペルージャ|イタリア人の職人・29歳"), ("朝7時ごろ", "enter:1"),
    ("掛かっている部屋に向かいました", "room:2"), ("金具が4本あります", "wall:0"), ("金具から外し", "steal:0"),
    ("階段で、重い額", "ph:捨てられた額とガラスケース（階段）"), ("77センチ", "text:縦 約77センチ|ポプラの木の板"), ("作業着の下に隠し", "steal:1"),
    ("鍵がかかっていた", "enter:0"), ("あっけなく終わりました", "room:full"), ("まだ何も知りません", "room:0"),
    ("火曜日の朝", "text:8月22日（火）|翌朝"), ("ルイ・ベルー", "ph:ルイ・ベルーの室内画（ルーヴルの展示室）"), ("金具が4本残っている", "wall:0"),
    ("写真を撮る部屋へ", "room:1"), ("丸一日以上", "text:丸一日以上|誰も気づかなかった"), ("大勢の警察官", "ph:捜査する警察（1911年）"),
    ("捨てられた額とガラスのケースが見つかります", "ph:捨てられた額とガラスケース（階段）"), ("犯人はいったい誰", "steal:1"),
    ("世界中の新聞に", "paper:0"), ("新聞に写真が大きく", "paper:1"), ("何百万人", "mona:0"),
    ("捜査は、なかなか", "ph:港で船の荷物を調べる警察"), ("ギヨーム・アポリネール", "ph:詩人ギヨーム・アポリネール（写真）"),
    ("パブロ・ピカソ", "ph:若いころのピカソ（写真）"), ("結びつける証拠", "text:証拠は出なかった|数日で釈放"),
    ("不思議なことが起きていました", "wall:full"), ("空っぽの壁でした", "wall:0"), ("行列ができ", "wall:1"), ("フランツ・カフカ", "text:フランツ・カフカ|作家も壁を見に来た"),
    ("とても不思議なこと", "wall:0"), ("歌や絵はがき", "paper:1"), ("誰もが知っている絵", "mona:full"), ("年が変わっても", "room:full"),
    ("どこで何をしていた", "trunk:0"),
    ("ルーヴル美術館で働いたこと", "ph:ペルージャ（警察の記録写真）"), ("ガラスのケースを取り付ける", "text:ペルージャの仕事|大切な絵にガラスのケースを付ける"),
    ("館内の道も", "steal:0"), ("警察は、ルーヴル美術館で働いた", "ph:ペルージャ（警察の記録写真）"), ("パリの小さな部屋", "trunk:0"),
    ("トランクの底", "trunk:1"), ("1913年の秋", "text:1913年 秋|イタリア・フィレンツェ"), ("一通の手紙", "text:差出人は「レオナルド」|美術商ジェーリへの手紙"),
    ("館長ポッジ", "ph:ウフィツィ美術館"), ("ホテルの一室", "trunk:0"), ("赤い布に包まれた", "trunk:1"), ("あの微笑み", "mona:0"),
    ("美術館へ運びます", "ph:絵を確かめる館長ポッジ（1913年の写真）"), ("その日のうちに逮捕", "ph:ペルージャ（警察の記録写真）"),
    ("なぜモナ・リザを盗んだ", "text:なぜ盗んだのか？"), ("イタリアに返したかった", "mona:full"), ("先ほどお話ししたとおり", "text:1519年|ダ・ヴィンチ、フランスで亡くなる"),
    ("大金を求めていました", "text:絵と引き換えに|大金を求めていた"), ("意見が分かれています", "text:研究者の意見は|分かれている"),
    ("すぐにはパリへ戻りませんでした", "text:フィレンツェ → ローマ → ミラノ|イタリアで公開"), ("1月4日", "text:1914年1月4日|ルーヴルへ帰る"),
    ("10万人", "crowd:0"), ("誰も行列を作らなかった", "room:full"), ("その後どうなった", "ph:ペルージャ（警察の記録写真）"),
    ("1年15日", "text:刑は1年15日|実際は約7か月"), ("第一次世界大戦", "text:その後|戦争へ、そしてフランスで暮らす"),
    ("今のモナ・リザを見てください", "mona:full"), ("分厚いガラス", "crowd:1"), ("行列のはじまりは", "wall:0"),
    ("筆を入れ続けました", "mona:0"), ("400年後", "text:400年後|世界中が知る微笑みに"), ("あの月曜日の朝", "steal:1"), ("ダ・ヴィンチの筆と", "mona:full"),
]

def visual_of(sec_i, text, prev):
    for k, v in RULES:
        if k in text: return v
    return prev

# ---------------- 字幕 ----------------
SUBF = _font(SANS, 60)
def sub_chunks(text):
    ph = K.phrases(text)
    lines, cur, mor, curm = [], "", [], 0
    for s, m in ph:
        if cur and len(cur + s) > 24:
            lines.append(cur); mor.append(curm); cur, curm = "", 0
        cur += s; curm += m
    if cur: lines.append(cur); mor.append(curm)
    ch = [(lines[i:i + 2], sum(mor[i:i + 2])) for i in range(0, len(lines), 2)]
    tot = sum(m for _, m in ch) or 1
    return [(ls, m / tot) for ls, m in ch]

def sub_img(lines):
    h = 80 * len(lines) + 60
    im = Image.new("RGBA", (W, h), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    for y in range(h):   # 下ほど濃い帯（字幕を読みやすく）
        d.line([(0, y), (W, y)], fill=(0, 0, 0, int(120 * min(1, y / (h * 0.5)))))
    for i, t in enumerate(lines):
        d.text((W / 2, 50 + i * 80), t, font=SUBF, fill=(255, 255, 255, 255), stroke_width=5, stroke_fill=(0, 0, 0, 255), anchor="mm")
    a = np.asarray(im).astype(np.float32) / 255
    return a[..., :3] * a[..., 3:4], a[..., 3:4]

# ---------------- 声 ----------------
def tts(text, cache):
    t = to_tts(text).replace("「", "").replace("」", "")
    p = os.path.join(cache, hashlib.md5(t.encode()).hexdigest() + ".npy")
    if os.path.exists(p): return np.load(p)
    x, sr = pyopenjtalk.tts(t, speed=1.05)
    x = (x / 32768).astype(np.float32)
    nz = np.where(np.abs(x) > 0.01)[0]
    if len(nz): x = x[max(0, nz[0] - 480): nz[-1] + 2400]
    x = x / (np.abs(x).max() + 1e-9) * 0.8
    np.save(p, x); return x

# ---------------- 組み立て ----------------
def build(md, out, limit=None, stills=()):
    work = os.path.join(ROOT, "work", "long_test"); os.makedirs(work, exist_ok=True)
    secs = parse(md)
    t = 0.8; items = []; voice = []; prev = "wall:0"; titles = []
    for si, s in enumerate(secs):
        if si > 0:   # 章の扉
            m = re.match(r"(第\S+章)\s*(.*)", s["title"])
            titles.append((t, t + 3.2)); items.append({"t0": t, "t1": t + 3.2, "vis": f"title:{m[1]}|{m[2]}" if m else f"title:{s['title']}|", "subs": []})
            t += 3.6
        for x in s["sents"]:
            v = tts(x["text"], work); d = len(v) / SR
            vis = visual_of(si, x["text"], prev); prev = vis
            items.append({"t0": t, "t1": t + d, "vis": vis, "text": x["text"]})
            voice.append((t, v)); t += d + (0.9 if x["para"] else 0.35)
        t += 0.6
    END = t + 1.5
    if limit: END = min(END, limit)
    print(f"長さ {END / 60:.1f}分・文 {len(voice)}・章 {len(secs)}", flush=True)

    # 映像の区間（同じ映像が続く文はまとめる。MAX_SHOT を超えたら同じ絵の次の構図へ）
    shots = []
    for it in items:
        if shots and shots[-1]["vis"] == it["vis"] and not it["vis"].startswith("title"):
            shots[-1]["t1"] = it["t1"]
        else:
            if shots: shots[-1]["t1"] = it["t0"]
            shots.append({"vis": it["vis"], "t0": it["t0"], "t1": it["t1"]})
    shots[-1]["t1"] = END
    for a, b in zip(shots, shots[1:]): a["t1"] = b["t0"]
    shots[0]["t0"] = 0
    # 文字カード・写真の場所は6秒まで。残りは直前の絵（別の構図）に戻す
    fixed, last_pic = [], "room:full"
    for sh in shots:
        kind = sh["vis"].split(":")[0]
        if kind in ("text", "ph") and sh["t1"] - sh["t0"] > 7:
            fixed.append(dict(sh, t1=sh["t0"] + 6)); fixed.append({"vis": last_pic, "t0": sh["t0"] + 6, "t1": sh["t1"], "bump": 1})
        else:
            fixed.append(sh)
            if kind not in ("text", "ph", "title"): last_pic = sh["vis"]
    split = []
    for sh in fixed:
        k = sh["vis"]; dur = sh["t1"] - sh["t0"]
        n = 1 if k.split(":")[0] in ("text", "ph", "title") else max(1, int(np.ceil(dur / MAX_SHOT)))
        step = dur / n
        for i in range(n): split.append({"vis": k, "var": i + sh.get("bump", 0), "t0": sh["t0"] + i * step, "t1": sh["t0"] + (i + 1) * step})
    json.dump([{k: (round(v, 2) if isinstance(v, float) else v) for k, v in s.items()} for s in split], open(os.path.join(work, "shots.json"), "w"), ensure_ascii=False, indent=0)

    def render_shot(sh, tt):
        k = sh["vis"]; p = (tt - sh["t0"] + XF) / (sh["t1"] - sh["t0"] + 2 * XF)
        kind, _, arg = k.partition(":")
        if kind in ("text", "ph", "title"):
            if "_c" not in sh:
                a, _, b = arg.partition("|"); sh["_c"] = card(kind, a, b)
            c = sh["_c"]; z = 1.0 + 0.03 * ease(min(max(p, 0), 1))
            return cv2.warpAffine(c, np.float32([[z, 0, (1 - z) * W / 2], [0, z, (1 - z) * H / 2]]), (W, H), borderMode=cv2.BORDER_REFLECT)
        key = k if k.endswith(":full") else kind
        plans = SHOTS[key] if key in SHOTS else SHOTS[kind]
        base = int(arg) if arg.isdigit() else 0
        r0, r1 = plans[(base + sh["var"]) % len(plans)]
        return cam(img(k if k.endswith(":full") else kind), r0, r1, min(max(p, 0), 1))

    subs = []
    for it in items:
        if "text" not in it: continue
        tt = it["t0"]
        for ls, frac in sub_chunks(it["text"]):
            d = (it["t1"] - it["t0"]) * frac; subs.append((tt, tt + d, ls)); tt += d
    sub_cache = {}

    def frame(tt):
        i = next((j for j, s in enumerate(split) if s["t0"] <= tt < s["t1"]), len(split) - 1)
        f = render_shot(split[i], tt)
        if i + 1 < len(split) and tt > split[i]["t1"] - XF / 2:      # 次の絵へ重ねて切り替え
            a = (tt - (split[i]["t1"] - XF / 2)) / XF
            f = cv2.addWeighted(f, 1 - a, render_shot(split[i + 1], tt), a, 0)
        elif i > 0 and tt < split[i]["t0"] + XF / 2:
            a = 0.5 + (tt - split[i]["t0"]) / XF
            f = cv2.addWeighted(render_shot(split[i - 1], tt), 1 - a, f, a, 0)
        s = next((x for x in subs if x[0] <= tt < x[1] + 0.12), None)
        if s:
            key = "\n".join(s[2])
            if key not in sub_cache: sub_cache.clear(); sub_cache[key] = sub_img(s[2])
            pm, al = sub_cache[key]; h = pm.shape[0]; y0 = H - h
            roi = f[y0:y0 + h].astype(np.float32)
            f = f.copy(); f[y0:y0 + h] = (roi * (1 - al) + pm * 255).astype(np.uint8)
        return f

    if stills:
        for st in stills:
            p = out.replace(".mp4", f"_{st:.0f}s.jpg"); Image.fromarray(frame(st)).save(p, quality=85); print(p)
        return

    # 音：声＋曲（声の間は小さく、章の扉で上げる）
    n = int(END * SR); a = np.zeros(n, np.float32)
    for t0, v in voice:
        s = int(t0 * SR); e = min(n, s + len(v))
        if s < n: a[s:e] += v[:e - s]
    loop = bgm.piano(96, style="P5", bpm=66)
    fade = int(2 * SR); body = loop[:-fade].copy(); body[:fade] = body[:fade] * np.linspace(0, 1, fade) + loop[-fade:] * np.linspace(1, 0, fade)
    music = np.tile(body, n // len(body) + 1)[:n]
    env = np.full(n, 0.10, np.float32)
    for t0, t1 in titles: env[int(t0 * SR):int(t1 * SR)] = 0.26
    env[:int(0.8 * SR)] = 0.2
    env = np.convolve(env, np.ones(SR // 2) / (SR // 2), mode="same")
    music = music / (np.abs(music).max() + 1e-9) * env
    mix = a + music; mix[-SR:] *= np.linspace(1, 0, SR)
    mix = (np.clip(mix, -1, 1) * 32767).astype(np.int16)
    wav = os.path.join(work, "mix.wav")
    import wave
    with wave.open(wav, "wb") as w: w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR); w.writeframes(mix.tobytes())

    os.makedirs(os.path.dirname(out), exist_ok=True)
    N = int(END * FPS); SEG = FPS * 120
    def seg_path(i): return os.path.join(work, f"seg_{i:02d}.mp4")
    todo = SEGS if SEGS is not None else range((N + SEG - 1) // SEG)
    for i in todo:   # 2分ごとに映像だけを書き出す（直したときは、その区間だけ作り直す）
        ff = subprocess.Popen(["ffmpeg", "-loglevel", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
                               "-c:v", "libx264", "-preset", "veryfast", "-crf", "22", "-pix_fmt", "yuv420p", seg_path(i)], stdin=subprocess.PIPE)
        for k in range(i * SEG, min(N, (i + 1) * SEG)):
            ff.stdin.write(frame(k / FPS).tobytes())
        ff.stdin.close(); ff.wait(); print("区間", i, flush=True)
    if SEGS is not None and not JOIN: return
    lst = os.path.join(work, "segs.txt")
    open(lst, "w").write("".join(f"file '{seg_path(i)}'\n" for i in range((N + SEG - 1) // SEG)))
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-f", "concat", "-safe", "0", "-i", lst, "-i", wav, "-c:v", "copy",
                    "-c:a", "aac", "-b:a", "160k", "-shortest", "-movflags", "+faststart", out], check=True)
    print("完成", out)

SEGS = None; JOIN = False
if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("md"); ap.add_argument("out")
    ap.add_argument("--limit", type=float); ap.add_argument("--still", type=float, nargs="*", default=())
    ap.add_argument("--segs", type=int, nargs="*", help="この区間（2分ごと）だけ映像を書き出す。指定しないと全部＋つなぎ＋音")
    ap.add_argument("--join", action="store_true", help="書き出し済みの区間をつないで音を付けるだけ")
    a = ap.parse_args(); SEGS = a.segs if a.segs is not None else ([] if a.join else None); JOIN = a.join; build(a.md, a.out, a.limit, a.still)
