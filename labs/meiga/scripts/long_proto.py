"""L01 モナ・リザ：冒頭＋第1章＋中盤のCTA の試作（約3分半・2026-12-27）。見せ方は A2「夜の美術館・説明多め」（RULEBOOK L-12）。
手段は目的から選ぶ（L-13）：①説明の画面（図・文字）②無料の素材（コモンズ。fetch_free.py で取る）③生成した絵（ショート01の流用のみ。新しくは作らない）。
固有名詞（人・場所・作品・出来事）が出たら、まず②を使う。寄るのは語りが指す所だけ（L-8〜L-10）。
使い方：python3 -I scripts/long_proto.py <出力.mp4> [--still 秒 ...]
"""
import os, sys, math, json, argparse, subprocess, wave
sys.path.insert(0, os.path.dirname(__file__))
import numpy as np, cv2
from PIL import Image
import style_proto as S
from style_proto import W, H, FPS, SR, ease, blit, text_sprite, Pen, coat, person, door, lock, SANS, SERIF
import bgm

ROOT = S.ROOT
FREE = os.path.join(ROOT, "work", "free", "L01")
SCN = os.path.join(ROOT, "work", "style_proto", "scenes")
TH = S.THEMES["A"]
F = TH["font"]

# 文と、その文から始まる画面（None＝前の画面を続ける）
# 画面：("free", 素材名, 寄る先(x,y), 見出し) ／ ("detail", 素材名, 箱(x0,y0,x1,y1), 見出し) ／ ("scene", 名前) ／ ("card", 名前) ／ ("title", 章)
PLAN = [
    ("1911年の夏、パリのルーヴル美術館の壁から、一枚の絵が消えました。", ("free", "wall1911", (0.5, 0.45), "モナ・リザが消えた壁|1911年の写真。4本の留め具だけが残った")),
    ("それからというもの、ルーヴル美術館には、毎日のように人が押し寄せます。", ("free", "louvre_old", (0.5, 0.5), "ルーヴル美術館|1865年ごろの写真")),
    ("ところが、人々が見に来たのは、絵ではありません。", ("card", "not_painting")),
    ("人々のお目当ては、絵のなくなった空っぽの壁です。", None),
    ("消えた絵の名前は、モナ・リザです。", ("free", "mona", (0.5, 0.45), "レオナルド・ダ・ヴィンチ《モナ・リザ》")),
    ("モナ・リザは、今でこそ世界でいちばん有名な絵です。", ("card", "then_now")),
    ("しかし、この事件が起きる前、モナ・リザは「たくさんある名画のひとつ」にすぎませんでした。", None),
    ("実は、この絵を世界一有名な絵にしたのは、ひとりの泥棒なのです。", ("scene", "steal")),
    ("今日は、モナ・リザが消えていた2年あまりの物語に、一緒に立ち会っていきましょう。", ("card", "timeline2y")),
    ("@第1章|事件の前、モナ・リザは「名画のひとつ」だった", ("title", "1")),
    ("まずは、この絵の生い立ちから見ていきましょう。", ("detail", "mona", (0.30, 0.10, 0.72, 0.42), "")),
    ("モナ・リザを描いたのは、レオナルド・ダ・ヴィンチです。", ("free", "leonardo", (0.5, 0.35), "レオナルド・ダ・ヴィンチ|自画像とされる素描（1512年ごろ）")),
    ("ダ・ヴィンチがこの絵を描き始めたのは、1500年代のはじめごろでした。", ("card", "life")),
    ("モデルは、イタリアのフィレンツェに住む、商人の妻だったと言われています。", ("free", "florence", (0.5, 0.5), "フィレンツェの町（1470年ごろの絵）")),
    ("ところが不思議なことに、ダ・ヴィンチはこの絵を、注文した商人に渡しませんでした。", ("card", "not_given")),
    ("なぜ渡さなかったのか、はっきりした記録は残っていません。", None),
    ("研究者の間では、いくつかの説があります。", ("card", "theory")),
    ("ひとつは、ダ・ヴィンチが完璧を求めるあまり「まだ完成していない」と考え続けていた、という説です。", None),
    ("ダ・ヴィンチは、ほかの作品でも、仕上げるまでに長い年月をかけたことで知られています。", ("free", "lastsupper", (0.5, 0.45), "ダ・ヴィンチ《最後の晩餐》")),
    ("もうひとつは、ダ・ヴィンチがこの絵を手元に置いておきたかった、という説です。", ("card", "theory2")),
    ("この絵は、ダ・ヴィンチが自分の腕前を見せるための、大切な一枚だったからです。", None),
    ("どちらにしても、ダ・ヴィンチはこの絵を生涯手放さず、何年にもわたって筆を入れ続けたと考えられています。", ("detail", "mona", (0.18, 0.58, 0.86, 0.92), "")),
    ("晩年のダ・ヴィンチは、フランスの王フランソワ1世に招かれ、フランスへ移り住みました。", ("free", "francis1", (0.5, 0.35), "フランス王 フランソワ1世|ジャン・クルーエ 画（1530年ごろ）")),
    ("そのとき、ダ・ヴィンチはモナ・リザも一緒に持っていきます。", ("card", "map")),
    ("そして1519年、ダ・ヴィンチはフランスで亡くなりました。", ("free", "ingres", (0.45, 0.5), "アングル《ダ・ヴィンチの死》1818年")),
    ("その後、モナ・リザはフランス王のものになり、王の宮殿に飾られるようになります。", ("card", "king")),
    ("こうしてイタリアで生まれたモナ・リザは、フランスの宝になったのです。", None),
    ("面白いことに、モナ・リザはその後も、フランスの中で住まいを転々とします。", ("card", "moves")),
    ("フランス革命で王の時代が終わると、王の美術品は国民のものになり、モナ・リザはルーヴル美術館に入りました。", ("free", "bastille", (0.5, 0.45), "バスティーユ牢獄の襲撃（1789年・フランス革命）")),
    ("皇帝ナポレオンが、この絵を自分の寝室に飾っていた時期もあります。", ("free", "napoleon", (0.5, 0.3), "皇帝ナポレオン|ダヴィッド 画（1812年）")),
    ("では、今から110年ほど前、モナ・リザはどれくらい有名だったのでしょうか。", ("card", "fame")),
    ("答えは、「美術の好きな人なら知っている」という程度です。", None),
    ("専門家はこの絵を高く評価し、詩人や作家が文章に書くこともありました。", None),
    ("それでも、ルーヴル美術館にはほかにも名画がたくさんあります。", ("free", "morse", (0.5, 0.35), "サミュエル・モース《ルーヴルの展示室》1833年")),
    ("モナ・リザは、大きな部屋の壁に、ほかの絵と並んで掛けられていました。", ("free", "beroud1911", (0.5, 0.42), "ルイ・ベルー《ルーヴルのモナ・リザ》|1911年。事件の直前の展示室")),
    ("今のような特別な部屋も、防弾ガラスもありません。", ("card", "now_then")),
    ("絵の前に人の行列ができることも、ありませんでした。", None),
    ("ここで、ひとつ大事なことをお伝えしておきます。", ("card", "three")),
    ("当時のルーヴル美術館は、入場が無料でした。", None),
    ("警備員はいましたが、広い館内をすべて見張れるほどの人数ではありません。", None),
    ("しかも美術館の職員は、絵の写真を撮るために、ときどき絵を壁から外していました。", None),
    ("つまり、壁に絵がなくても、誰も気にしなかったのです。", ("card", "nobody")),
    ("この「壁に絵がなくても、誰も気にしない」という空気こそが、のちに世界を驚かせる大事件を生むことになります。", ("scene", "room")),
    ("それでは、事件の朝のルーヴル美術館に入ってみましょう。", ("scene", "enter")),
    ("この話で「なるほど」と思った方は、高評価を押していただけるとうれしいです。", ("card", "cta")),
    ("このチャンネルでは、名画の裏側の物語をお届けしています。", None),
    ("よろしければ、チャンネル登録もお願いいたします。", None),
]

# ---------------- 素材 ----------------
_img = {}
def img(key):
    if key in _img: return _img[key]
    if key == "mona":
        p = os.path.join(FREE, "mona_hi.jpg"); p = p if os.path.exists(p) else os.path.join(ROOT, "src", "mona_lisa.jpg")
    else:
        p = next((os.path.join(FREE, f) for f in os.listdir(FREE) if os.path.splitext(f)[0] == key), None) if os.path.isdir(FREE) else None
    _img[key] = np.asarray(Image.open(p).convert("RGB")) if p else None
    return _img[key]

def caption(fr, text, x=48, y=52):
    blit(fr, text_sprite(text, 30, SANS, (225, 214, 190)), x, y, 0.85, "lm")

def placeholder(fr, pn, label):
    pn.rect(W / 2 - 520, 220, 1040, 520, role="sub", a=0.8, w=3, dash=[14, 12])
    blit(fr, text_sprite("（無料の素材：" + label.split("|")[0] + "）", 44, F, TH["sub"]), W / 2, 480, 1)

def show_free(fr, pn, key, target, p, label):
    arr = img(key)
    if arr is None: placeholder(fr, pn, label); return
    h, w = arr.shape[:2]
    if w / h >= 1.15 and w >= 1400:  # 横長で大きい絵：画面いっぱいに、寄る先へゆっくり
        tx, ty = target[0] * w, target[1] * h; q = ease(p)
        pw = w * (1.0 - 0.18 * q); ph = pw * H / W
        if ph > h: ph = h; pw = ph * W / H
        cx = w / 2 + (tx - w / 2) * q; cy = h / 2 + (ty - h / 2) * q
        x0 = min(max(cx - pw / 2, 0), w - pw); y0 = min(max(cy - ph / 2, 0), h - ph); s = W / pw
        fr[:] = cv2.warpAffine(arr, np.float32([[s, 0, -x0 * s], [0, s, -y0 * s]]), (W, H), flags=cv2.INTER_AREA if s < 1 else cv2.INTER_LINEAR)
        g = np.linspace(0.55, 1, 160)[:, None, None]; fr[:160] = (fr[:160] * g).astype(np.uint8)  # 見出しの読みやすさ
        caption(fr, label.replace("|", "　"))
    else:  # 縦長・正方形：額に入れて左に置き、右に名前と説明
        name, _, sub = label.partition("|")
        ph_ = 760; pw_ = int(w * ph_ / h); z = 1.0 + 0.04 * ease(p)
        crop_w, crop_h = w / z, h / z; cx, cy = target[0] * w, target[1] * h
        x0 = min(max(cx - crop_w / 2, 0), w - crop_w); y0 = min(max(cy - crop_h / 2, 0), h - crop_h)
        piece = cv2.resize(arr[int(y0):int(y0 + crop_h), int(x0):int(x0 + crop_w)], (pw_, ph_), interpolation=cv2.INTER_AREA)
        X = int(W * 0.36 - pw_ / 2) if sub else int(W / 2 - pw_ / 2); Y = 70
        cv2.rectangle(fr, (X - 28, Y - 28), (X + pw_ + 28, Y + ph_ + 28), (120, 92, 46), -1)
        cv2.rectangle(fr, (X - 28, Y - 28), (X + pw_ + 28, Y + ph_ + 28), (196, 160, 90), 3)
        cv2.rectangle(fr, (X - 8, Y - 8), (X + pw_ + 8, Y + ph_ + 8), (70, 52, 26), 5)
        fr[Y:Y + ph_, X:X + pw_] = piece
        if sub:
            tx_ = X + pw_ + 110
            sz = 64
            while sz > 32 and text_sprite(name, sz, F, TH["acc"]).shape[1] > W - tx_ - 150: sz -= 4
            blit(fr, text_sprite(name, sz, F, TH["acc"]), tx_, 380, ease(min(1, p * 4)), "lm")
            pn.poly([(tx_, 440), (tx_ + 460, 440)], "line", 0.7, 2, min(1, p * 3))
            blit(fr, text_sprite(sub, 36, F, TH["fg"]), tx_, 495, ease(min(1, p * 3)), "lm")
        else:
            caption(fr, name)

def show_detail(fr, key, box, p):
    arr = img(key); h, w = arr.shape[:2]
    x0, y0, x1, y1 = box[0] * w, box[1] * h, box[2] * w, box[3] * h
    bw = x1 - x0; bh = bw * H / W; cy = (y0 + y1) / 2
    z = 1.0 + 0.06 * ease(p); bw2, bh2 = bw / z, bh / z; cx = (x0 + x1) / 2
    xa = min(max(cx - bw2 / 2, 0), w - bw2); ya = min(max(cy - bh2 / 2, 0), h - bh2); s = W / bw2
    fr[:] = cv2.warpAffine(arr, np.float32([[s, 0, -xa * s], [0, s, -ya * s]]), (W, H), flags=cv2.INTER_AREA if s < 1 else cv2.INTER_LINEAR)

# ---------------- 説明の画面 ----------------
def card(name, pn, fr, T):
    G = False
    def tx(s, x, y, size, role="fg", p=1.0, anchor="mm"):
        if p > 0: blit(fr, text_sprite(s, size, F, TH[role], G), x, y + 22 * (1 - ease(p)), ease(p), anchor)
    if name == "not_painting":
        tx("人々が見に来たのは…", W / 2, 140, 66, "fg", T(0, 0.1))
        fx, fy = W / 2 - 150, 230
        pn.rect(fx, fy, 300, 400, role="acc", a=1, w=4, dash=[16, 12], p=T(0, 0.4, 1.0))
        for i in range(7):
            x = W / 2 + (i - 3) * 150; s_ = T(0, 0.8 + 0.12 * i, 0.4)
            if s_ > 0: person(pn, x, 760 + (abs(i - 3) * 6), 1.1, "line", ease(s_), 4)
        tx("絵ではなく、空っぽの壁", W / 2, fy + 200, 46, "acc", T(1, 0.3))
    elif name == "then_now":
        tx("今", W * 0.27, 150, 72, "acc", T(0, 0.1)); tx("事件の前", W * 0.73, 150, 72, "fg", T(1, 0.1))
        pn.poly([(W / 2, 140), (W / 2, 760)], "line", 0.4, 2, T(0, 0.2, 0.6))
        pa = T(0, 0.4, 0.6)
        if pa > 0:
            pn.rect(W * 0.27 - 90, 250, 180, 240, role="acc", a=ease(pa), w=5, fill=("acc", 0.15 * ease(pa)))
            for i in range(9):
                person(pn, W * 0.27 + (i % 5 - 2) * 110 + (i // 5) * 55, 640 + (i // 5) * 70, 0.7, "line", ease(T(0, 0.6 + 0.07 * i, 0.3)), 3)
            tx("世界でいちばん有名", W * 0.27, 800, 44, "acc", T(0, 1.2))
        pb = T(1, 0.3, 0.6)
        if pb > 0:
            for i in range(12):
                gx, gy = W * 0.73 + (i % 4 - 1.5) * 150, 300 + (i // 4) * 170
                pn.rect(gx - 55, gy - 70, 110, 140, role="acc" if i == 6 else "sub", a=ease(T(1, 0.3 + 0.05 * i, 0.3)), w=4 if i == 6 else 2)
            tx("たくさんある名画のひとつ", W * 0.73, 800, 44, "fg", T(1, 1.3))
    elif name == "timeline2y":
        y = 470; x0, x1 = 420, 1500
        pn.poly([(x0 - 120, y), (x1 + 120, y)], "line", 0.6, 3, T(0, 0.1, 0.8))
        for x, lab, sub, d in [(x0, "1911年8月", "モナ・リザが消える", 0.5), (x1, "1913年12月", "モナ・リザが見つかる", 1.2)]:
            pn.circle(x, y, 14, "acc", ease(T(0, d, 0.4)), fill=True)
            tx(lab, x, y - 90, 52, "acc", T(0, d)); tx(sub, x, y + 80, 40, "fg", T(0, d + 0.2))
        pb = T(0, 1.8, 0.8)
        pn.poly([(x0, y - 170), (x0, y - 190), (x1, y - 190), (x1, y - 170)], "acc", ease(pb), 3, pb)
        tx("2年あまり", W / 2 - 20, y - 250, 60, "acc", T(0, 2.2))
    elif name == "life":
        tx("ダ・ヴィンチの一生", W / 2, 150, 62, "fg", T(0, 0.1))
        y = 470; x0, x1 = 380, 1540; yr = lambda v: x0 + (v - 1452) / (1519 - 1452) * (x1 - x0)
        pn.poly([(x0, y), (x1, y)], "line", 0.8, 5, T(0, 0.3, 1.0))
        for v, lab in [(1452, "1452年　生まれる"), (1519, "1519年　亡くなる")]:
            pn.circle(yr(v), y, 12, "line", ease(T(0, 0.6, 0.4)), fill=True); tx(lab, yr(v), y + 80, 38, "sub", T(0, 0.7))
        xm = yr(1503); pm = T(0, 1.2, 0.5)
        pn.poly([(xm, y - 20), (xm, y - 150)], "acc", ease(pm), 4, pm); pn.circle(xm, y, 16, "acc", ease(pm), fill=True)
        tx("1500年代のはじめ", xm, y - 250, 52, "acc", T(0, 1.4)); tx("モナ・リザを描き始める", xm, y - 190, 38, "fg", T(0, 1.6))
    elif name == "not_given":
        tx("注文した商人に、渡さなかった", W / 2, 140, 62, "fg", T(0, 0.1))
        person(pn, 560, 520, 1.8, "acc", ease(T(0, 0.3)), 5); tx("ダ・ヴィンチ", 560, 720, 44, "acc", T(0, 0.4))
        person(pn, 1360, 520, 1.8, "line", ease(T(0, 0.6)), 5); tx("商人", 1360, 720, 44, "fg", T(0, 0.7))
        pa = T(0, 1.0, 0.7)
        pn.poly([(700, 470), (1220, 470)], "line", 0.8, 4, pa, dash=[18, 14]); pn.poly([(1190, 445), (1220, 470), (1190, 495)], "line", ease(pa), 4)
        pn.rect(925, 390, 70, 95, role="acc", a=ease(T(0, 0.9)), w=4)
        px = T(0, 1.8, 0.4)
        pn.poly([(905, 420), (1015, 530)], "acc", 1, 9, px); pn.poly([(1015, 420), (905, 530)], "acc", 1, 9, px)
        tx("なぜ？　はっきりした記録は無い", W / 2, 840, 46, "sub", T(1, 0.6))
    elif name in ("theory", "theory2"):
        two = name == "theory2"
        tx("研究者の説", W / 2, 140, 62, "fg", 1 if two else T(0, 0.1))
        for k, (x, head, body, sub) in enumerate([(W * 0.29, "説１", "完璧を求めた", "「まだ完成していない」"), (W * 0.71, "説２", "手元に置きたかった", "腕前を見せる、大切な一枚")]):
            if k == 0: p0, p1 = (1, 1) if two else (T(1, 0.1), T(1, 1.0))
            else: p0, p1 = (T(0, 0.1), T(1, 0.2)) if two else (0, 0)
            pn.rect(x - 360, 260, 720, 460, role="acc" if p0 > 0 and (k == 1 or not two) else "sub", a=0.4 + 0.6 * ease(p0), w=3)
            tx(head, x, 340, 56, "acc", p0); tx(body, x, 450, 58, "fg", p0); tx(sub, x, 560, 40, "sub", p1)
    elif name == "map":
        tx("イタリアから、フランスへ", W / 2, 140, 62, "fg", T(0, 0.1))
        a, b = (1340, 640), (620, 360)
        pn.circle(*a, 16, "line", ease(T(0, 0.3)), fill=True); tx("イタリア", a[0] + 30, a[1] + 70, 46, "fg", T(0, 0.3))
        pn.circle(*b, 16, "acc", ease(T(0, 0.5)), fill=True); tx("フランス（アンボワーズ）", b[0] - 10, b[1] - 70, 46, "acc", T(0, 0.5))
        pts = [(a[0] + (b[0] - a[0]) * t + math.sin(math.pi * t) * -0 , a[1] + (b[1] - a[1]) * t - math.sin(math.pi * t) * 160) for t in np.linspace(0, 1, 40)]
        pp = T(0, 0.8, 2.2); pn.poly(pts, "acc", 0.9, 5, pp, dash=[2, 14])
        if pp > 0:
            i = min(int(pp * 39), 39); x, y = pts[i]
            pn.rect(x - 28, y - 38, 56, 76, role="acc", a=1, w=4, fill=("acc", 0.25)); tx("モナ・リザ", x, y + 70, 30, "acc", 1)
    elif name == "king":
        tx("モナ・リザは、フランス王のものに", W / 2, 140, 62, "fg", T(0, 0.1))
        cx, cy = W / 2, 420; pc = T(0, 0.4, 0.8)
        pn.poly([(cx - 150, cy + 60), (cx - 170, cy - 70), (cx - 80, cy), (cx, cy - 110), (cx + 80, cy), (cx + 170, cy - 70), (cx + 150, cy + 60)], "acc", 1, 6, pc, close=True)
        pn.poly([(cx - 150, cy + 95), (cx + 150, cy + 95)], "acc", ease(pc), 6)
        tx("王の宮殿に飾られる", W / 2, 640, 50, "fg", T(0, 1.2))
        tx("イタリアで生まれた絵が、フランスの宝に", W / 2, 760, 46, "acc", T(1, 0.3))
    elif name == "moves":
        tx("フランスの中で、住まいを転々と", W / 2, 140, 62, "fg", T(0, 0.1))
        items = ["王の宮殿", "ルーヴル美術館", "ナポレオンの寝室", "ルーヴル美術館"]
        for i, lab in enumerate(items):
            x = 330 + i * 420; p_ = T(0, 0.5 + 0.55 * i, 0.4)
            pn.rect(x - 170, 380, 340, 150, role="acc", a=ease(p_), w=3)
            tx(lab, x, 455, 42 if len(lab) > 6 else 46, "fg", p_)
            if i: pn.poly([(x - 245, 455), (x - 195, 455)], "acc", ease(p_), 5); pn.poly([(x - 215, 435), (x - 195, 455), (x - 215, 475)], "acc", ease(p_), 5)
    elif name == "fame":
        tx("110年ほど前、モナ・リザの有名さは？", W / 2, 150, 62, "fg", T(0, 0.1))
        x0, x1, y = 460, 1460, 470
        pn.rect(x0, y - 30, x1 - x0, 60, role="sub", a=ease(T(0, 0.6)), w=3)
        pf = T(1, 0.2, 1.0); w_ = (x1 - x0) * 0.3 * ease(pf)
        if pf > 0: pn.rect(x0 + 4, y - 26, max(w_ - 8, 1), 52, role="acc", a=1, w=1, fill=("acc", 0.85))
        tx("世界中が知っている", x1, y + 80, 36, "sub", T(0, 0.8)); tx("ほとんど知られていない", x0, y + 80, 36, "sub", T(0, 0.8))
        tx("美術の好きな人なら知っている", x0 + (x1 - x0) * 0.3, y - 110, 50, "acc", T(1, 0.8))
        tx("専門家・詩人・作家には知られていた", W / 2, 720, 44, "fg", T(2, 0.3))
    elif name == "now_then":
        tx("今と、1911年", W / 2, 140, 62, "fg", T(0, 0.1))
        tx("今", 1150, 260, 52, "acc", T(0, 0.3)); tx("1911年", 1500, 260, 52, "fg", T(0, 0.3))
        rows = [("特別な部屋", 0), ("防弾ガラス", 0), ("絵の前の行列", 1)]
        for r, (lab, i) in enumerate(rows):
            y = 380 + r * 130; p_ = T(i, 0.5 + 0.3 * r if i == 0 else 0.2)
            tx(lab, 560, y, 48, "fg", p_)
            pn.poly([(1120, y), (1145, y + 25), (1190, y - 30)], "acc", ease(p_), 7)
            pn.poly([(1475, y - 25), (1525, y + 25)], "sub", ease(p_), 6); pn.poly([(1525, y - 25), (1475, y + 25)], "sub", ease(p_), 6)
    elif name == "three":
        tx("ここで、大事なこと", W / 2, 140, 62, "fg", T(0, 0.1))
        for k, lab in enumerate(["入場は無料だった", "警備員は少なかった", "写真を撮るため、絵を外すことがあった"]):
            y = 320 + k * 150; p_ = T(k + 1, 0.1)
            pn.circle(420, y, 46, "acc", ease(p_), 4); tx(str(k + 1), 420, y, 48, "acc", p_)
            tx(lab, 510, y, 54, "fg", p_, "lm")
    elif name == "nobody":
        fx, fy = W / 2 - 160, 200
        pn.rect(fx, fy, 320, 420, role="sub", a=1, w=4, dash=[16, 12], p=T(0, 0.1, 0.8))
        tx("？", W / 2, fy + 210, 120, "sub", T(0, 0.6))
        tx("壁に絵がなくても、誰も気にしない", W / 2, 750, 58, "acc", T(0, 0.9))
    elif name == "cta":
        tx("ご覧いただき、ありがとうございます", W / 2, 150, 54, "sub", T(0, 0.0))
        # 高評価（親指）
        cx, cy = 640, 470; pa = T(0, 0.3, 0.8)
        pn.poly([(cx - 70, cy - 10), (cx - 70, cy + 110), (cx - 30, cy + 110), (cx - 30, cy - 10)], "acc", 1, 6, pa, close=True)
        pn.poly([(cx - 30, cy - 10), (cx + 10, cy - 60), (cx + 20, cy - 120), (cx + 50, cy - 110), (cx + 45, cy - 30), (cx + 110, cy - 30),
                 (cx + 120, cy - 10), (cx + 95, cy + 105), (cx - 30, cy + 110)], "acc", 1, 6, pa)
        tx("高評価", cx + 20, cy + 210, 60, "acc", T(0, 0.8))
        # チャンネル登録（ベル）
        bx, by = 1280, 460; pb = T(2, 0.1, 0.8)
        c = pn.c
        if pb > 0:
            pn.poly([(bx - 90, by + 70), (bx - 70, by + 40), (bx - 70, by - 30)] + [(bx + 70 * math.cos(t), by - 30 - 80 * math.sin(t)) for t in np.linspace(math.pi, 0, 20)]
                    + [(bx + 70, by + 40), (bx + 90, by + 70)], "acc", 1, 6, pb, close=True)
            pn.circle(bx, by + 95, 18, "acc", ease(pb), 6)
            tx("チャンネル登録", bx, by + 220, 60, "acc", T(2, 0.4))
        tx("名画の裏側の物語を、お届けしています", W / 2, 820, 44, "fg", T(1, 0.2))

def title_card(fr, pn, ch, text, p):
    blit(fr, text_sprite(f"第{ch}章", 60, F, TH["acc"]), W / 2, 330, ease(min(1, p * 3)))
    pn.poly([(W / 2 - 300, 400), (W / 2 + 300, 400)], "line", 0.8, 2, min(1, p * 2))
    a, _, b = text.partition("、")
    blit(fr, text_sprite(a + ("、" if b else ""), 76, F, TH["fg"]), W / 2, 500, ease(min(1, p * 2.5)))
    if b: blit(fr, text_sprite(b, 76, F, TH["fg"]), W / 2, 610, ease(min(1, p * 2.5)))


# ---------------- 字幕の帯（2026-12-28 Ichiro：帯を付ける。見比べて決める） ----------------
from PIL import ImageDraw, ImageFont
SUB_STYLE = os.environ.get("SUB_STYLE", "")  # 空＝今までどおり（下の影だけ）
SUB_STYLES = {
    "1": "黒の帯（全幅・半透明）",
    "2": "灰色の帯（全幅・半透明）＋金の細線",
    "3": "黒の箱（文字の幅だけ・角丸）",
    "4": "墨色の帯（全幅・不透明）＋上下に金の細線",
    "5": "生成りの帯（全幅）＋濃い茶の文字",
}
_sub = {}
def sub_band(lines, style):
    key = (style, "\n".join(lines))
    if key in _sub: return _sub[key]
    font = ImageFont.truetype(SANS, 56); lh = 76; n = len(lines)
    h = lh * n + 64
    im = Image.new("RGBA", (W, h), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    fg, stroke, sw = (255, 255, 255, 255), (0, 0, 0, 255), 0
    gold = (216, 184, 106, 255)
    if style == "1":
        d.rectangle([0, 0, W, h], fill=(0, 0, 0, 170))
    elif style == "2":
        d.rectangle([0, 0, W, h], fill=(48, 48, 48, 190)); d.rectangle([0, 0, W, 2], fill=gold)
    elif style == "3":
        tw = max(d.textlength(t, font=font) for t in lines)
        bx0, bx1 = W / 2 - tw / 2 - 44, W / 2 + tw / 2 + 44
        d.rounded_rectangle([bx0, 14, bx1, h - 22], radius=14, fill=(0, 0, 0, 185))
    elif style == "4":
        d.rectangle([0, 0, W, h], fill=(18, 15, 12, 255)); d.rectangle([0, 0, W, 2], fill=gold); d.rectangle([0, h - 3, W, h], fill=gold)
    elif style == "5":
        d.rectangle([0, 0, W, h], fill=(240, 232, 214, 235)); fg = (58, 40, 22, 255)
    y0 = 32 + lh / 2 - (6 if style == "3" else 0)
    for i, t in enumerate(lines):
        d.text((W / 2, y0 + i * lh), t, font=font, fill=fg, stroke_width=sw, stroke_fill=stroke, anchor="mm")
    a = np.asarray(im).astype(np.float32) / 255
    if len(_sub) > 50: _sub.clear()
    _sub[key] = (a[..., :3] * a[..., 3:4], a[..., 3:4]); return _sub[key]

def sub_img(lines):
    if not SUB_STYLE: return S.sub_img(lines)
    pm, al = sub_band(lines, SUB_STYLE)
    # 帯は画面の下に少し余白を残して置く
    pad = 0 if SUB_STYLE in ("1", "2", "4", "5") else 18
    if pad:
        pm = np.concatenate([pm, np.zeros((pad, W, 3), np.float32)]); al = np.concatenate([al, np.zeros((pad, W, 1), np.float32)])
    return pm, al

# ---------------- 組み立て ----------------
def build(out, stills=()):
    work = os.path.join(ROOT, "work", "long_proto"); os.makedirs(work, exist_ok=True)
    t = 0.6; st, en, voice, shots, texts = [], [], [], [], []
    for text, spec in PLAN:
        if text.startswith("@"):  # 章の扉（声なし・3秒）
            ch, _, ttl = text[1:].partition("|")
            shots.append({"spec": spec, "t0": t - 0.2, "first": len(st), "title": ttl}); t += 3.4; continue
        v = S.tts(text, work); d = len(v) / SR
        if spec: shots.append({"spec": spec, "t0": t - 0.2, "first": len(st)})
        st.append(t); en.append(t + d); voice.append((t, v)); texts.append(text); t += d + 0.45
    END = t + 1.2
    shots[0]["t0"] = 0
    for a, b in zip(shots, shots[1:]): a["t1"] = b["t0"]
    shots[-1]["t1"] = END
    bg = S.make_bg("dark")

    def draw(sh, now):
        fr = bg.copy(); pn = Pen(TH); kind = sh["spec"][0]; p = (now - sh["t0"]) / max(sh["t1"] - sh["t0"], 0.1)
        f0 = sh["first"]
        Tn = lambda k, dt=0.0, dur=0.6: min(max((now - st[min(f0 + k, len(st) - 1)] - dt) / dur, 0.0), 1.0)
        if kind == "card": card(sh["spec"][1], pn, fr, Tn)
        elif kind == "title": title_card(fr, pn, sh["spec"][1], sh["title"], (now - sh["t0"]) / 1.2)
        elif kind == "free": show_free(fr, pn, sh["spec"][1], sh["spec"][2], p, sh["spec"][3])
        elif kind == "detail": show_detail(fr, sh["spec"][1], sh["spec"][2], p)
        elif kind == "scene":
            sc = S.SCENES[sh["spec"][1]]; arr = S.load(os.path.join(SCN, sc["file"]))
            S.scene_full(fr, arr, sc["target"], p, TH, zoom=sc.get("zoom", 0.8)); caption(fr, sc["label"])
        pn.onto(fr, False)
        return fr

    subs = []
    for i, s in enumerate(texts):
        tt = st[i]
        for ls, frac in S.sub_chunks(s):
            d = (en[i] - st[i]) * frac; subs.append((tt, tt + d + 0.1, ls)); tt += d
    XF = 0.45
    def frame(now):
        i = next((j for j, s in enumerate(shots) if s["t0"] <= now < s["t1"]), len(shots) - 1)
        f = draw(shots[i], now)
        if i + 1 < len(shots) and now > shots[i]["t1"] - XF / 2:
            a = (now - (shots[i]["t1"] - XF / 2)) / XF; f = cv2.addWeighted(f, 1 - a, draw(shots[i + 1], now), a, 0)
        elif i > 0 and now < shots[i]["t0"] + XF / 2:
            a = 0.5 + (now - shots[i]["t0"]) / XF; f = cv2.addWeighted(draw(shots[i - 1], now), 1 - a, f, a, 0)
        s = next((x for x in subs if x[0] <= now < x[1]), None)
        if s:
            pm, al = sub_img(s[2]); h = pm.shape[0]; roi = f[H - h:].astype(np.float32); f[H - h:] = (roi * (1 - al) + pm * 255).astype(np.uint8)
        return f

    if stills:
        for x in stills: Image.fromarray(frame(x)).save(out.replace(".mp4", f"_{x:06.1f}.jpg"), quality=85)
        print("stills", len(stills), "END", round(END, 1)); return [(sh["spec"], round(sh["t0"], 1), round(sh["t1"], 1)) for sh in shots]

    n = int(END * SR); a = np.zeros(n, np.float32)
    for t0, v in voice:
        s0 = int(t0 * SR); a[s0:s0 + len(v)] += v[:max(0, min(len(v), n - s0))]
    music = bgm.piano(END + 2, style="P5", bpm=66)[:n]; music = np.pad(music, (0, max(0, n - len(music))))
    env = np.full(n, 0.11, np.float32)
    for sh in shots:
        if sh["spec"][0] == "title": env[int(sh["t0"] * SR):int(sh["t1"] * SR)] = 0.24
    env = np.convolve(env, np.ones(SR // 2) / (SR // 2), mode="same")
    mix = a + music / (np.abs(music).max() + 1e-9) * env; mix[-SR:] *= np.linspace(1, 0, SR)
    wav = out.replace(".mp4", ".wav")
    with wave.open(wav, "wb") as w: w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR); w.writeframes((np.clip(mix, -1, 1) * 32767).astype(np.int16).tobytes())
    ff = subprocess.Popen(["ffmpeg", "-loglevel", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
                           "-i", wav, "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "160k",
                           "-shortest", "-movflags", "+faststart", out], stdin=subprocess.PIPE)
    for k in range(int(END * FPS)): ff.stdin.write(frame(k / FPS).tobytes())
    ff.stdin.close(); ff.wait(); os.remove(wav); print("完成", out, round(END, 1), "秒")

if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("out"); ap.add_argument("--still", type=float, nargs="*", default=())
    a = ap.parse_args(); r = build(a.out, a.still)
    if r: [print(x) for x in r]
