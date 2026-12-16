"""台本1本分の場面の静止画を作る（Gemini 3 Pro Image・Vertex AI）。2026-12-02。
計画は plans/<回>.json に書く（このファイルは計画を読むだけで、毎回書き直さない）。
- 画風：本物の絵（style_ref）を手本にして、その画家が描いたように。
- 同じ場所は「マスター画像」を1枚作り、ほかのカットはそれを編集して作る（production_rules の決まり）。
- できた画像は作り直さない（お金を二重に使わない）。作り直したいカットは、その画像を消してから実行。
- 1本の上限 piece_cap 円（vertex.py が超える前に止める）。
- 出力：assets/<回>/<カット>.jpg（ほかの環境でも使えるようリポジトリに入れる）と、一覧 out/images/<回>_一覧.jpg
使い方: python3 scripts/make_images.py plans/02_starry.json
"""
import os, sys, json, urllib.request
import numpy as np, cv2
from PIL import Image, ImageDraw, ImageFont
sys.path.insert(0, os.path.dirname(__file__))
import vertex as V

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
plan = json.load(open(sys.argv[1], encoding="utf-8"))
EP = plan["ep"]; TAG = plan["tag"]
WORK = os.path.join(ROOT, "work", EP); os.makedirs(WORK, exist_ok=True)
ASSET = os.path.join(ROOT, "assets", EP); os.makedirs(ASSET, exist_ok=True)
os.makedirs(os.path.join(ROOT, "out", "images"), exist_ok=True)
V.PIECE = (TAG, plan.get("piece_cap", 300))

# 関所：計画が決まり（production_rules / RULEBOOK の V 系）に合わなければ、お金を使う前に止める
_edit = os.path.join(ROOT, "plans", EP + "_edit.json")
if os.path.exists(_edit):
    sys.path.insert(0, os.path.dirname(__file__)); import check_visuals as _CV
    if not _CV.check(EP, plan_only=True):
        raise SystemExit("計画が決まりに合わないので、画像は作りません（費用0円）。上の指摘を直してください。")
else:
    raise SystemExit(f"plans/{EP}_edit.json（どの文にどの絵を使うか）がありません。先に書いて、check_visuals.py --plan を通してください。")


# 画風の手本（本物の絵）。なければウィキメディアから取る
ref = os.path.join(ROOT, plan["style_ref"])
if not os.path.exists(ref):
    try:
        import io, urllib.parse   # 名前に é などがあるURLも通るようにする。取れたときだけ保存する（空のファイルを残さない）
        url = urllib.parse.quote(plan["style_url"], safe=":/?=&,()%")
        req = urllib.request.Request(url, headers={"User-Agent": "meiga-lab/1.0"})
        data = urllib.request.urlopen(req, timeout=60).read()
        Image.open(io.BytesIO(data)).verify()
        open(ref, "wb").write(data)
    except Exception as e:
        raise SystemExit(f"画風の手本 {plan['style_ref']} を取れませんでした（{e}）。Ichiroに本物の絵の画像を添付してもらい、"
                         f"そのパスに置いてから、もう一度実行してください。")

STYLE = plan["style"]
KEEP = ("Edit this exact image. Keep everything unchanged: same camera position, same eye level, same framing, same place, "
        "same objects, same light and colors, same painting style and brushwork. Change only what is described. ")
CONT = ("The other reference image(s) after the first one show the same story a moment earlier: keep the same place, the same "
        "people (same faces, hair and clothes) and the same lighting so this looks like the next moment. ")

def path(k): return os.path.join(WORK, k + ".png")

DIFF = ("Composition (important): this shot must look clearly different from the other shots of the story: "
        "use the camera distance and angle described in this prompt (wide, medium, close-up, from above, from below...), "
        "do not copy the framing of the reference images. ")
sys.path.insert(0, os.path.dirname(__file__))
import check_visuals as CV

CAM_EN = {"引き": "Camera: wide shot, the whole place visible.", "中": "Camera: medium shot.",
          "寄り": "Camera: close-up, the subject fills the frame.", "見上げ": "Camera: low angle looking up.",
          "見下ろし": "Camera: high angle looking down."}

SHOTS = {x["key"]: x for x in plan["shots"]}
# 12-16 V-15（#18）：画風の手本は人物画が多い。人を名指ししない「手」の絵で、手本の人物がもう1人描かれた（05 少女が2人）
ONCE = ("People: draw only the people this prompt names, and each person exactly once. The person in the style sample "
        "is not in this scene unless this prompt names them; never add a second copy of anyone.")

def gen(s, p, extra="", fresh=False):
    k = s["key"]; extra = CAM_EN.get(s.get("camera"), "") + " " + ONCE + " " + extra
    if fresh:                   # 作り直し（12-08 V-13）：元の絵・参考の絵を渡さず、画風の手本だけで新しく描く。
        # 渡した絵の構図がそのまま写るのが「似すぎ」の原因。同じ絵を渡したままでは何度やっても似る。
        scene = SHOTS[s["base"]]["prompt"] + " Now: " if s.get("base") else ""
        V.image("STYLE (most important): the reference image is only the style sample; do not copy its composition. " + STYLE
                + " " + DIFF + extra + scene + s["prompt"], p, refs=[ref], size="2K", what=f"{TAG} {k} 作り直し")
    elif s.get("base"):           # 編集：時間・天気・状態を大きく変えるときだけ（構図は同じになるので、元の絵と隣に並べない）
        V.image(KEEP + s["prompt"] + " " + extra + STYLE, p, refs=[path(s["base"])], size="2K", ref_side=2048,
                what=f"{TAG} {k} 編集")
    else:                       # 新しく描く（refs は人物・場所をそろえるための参考）
        refs = [ref] + [path(r) for r in s.get("refs", [])]
        V.image("STYLE (most important): the first reference image is the style sample. " + STYLE + " " + DIFF + extra
                + s["prompt"] + (" " + CONT if s.get("refs") else ""), p, refs=refs, size="2K", what=f"{TAG} {k} 静止画")

def too_similar(k, p):
    """できた絵が、ほかの絵とほぼ同じ（0.85以上）なら、その相手の名前を返す"""
    f = CV.feat(p)
    for o in plan["shots"]:
        q = path(o["key"])
        if o["key"] != k and os.path.exists(q) and float((CV.feat(q) * f).mean()) >= CV.SAME: return o["key"]
    return None

for s in plan["shots"]:
    k = s["key"]; p = path(k)
    if os.path.exists(p):
        continue
    if s.get("crop"):           # 切り出しだけ（費用なし）：別のカットの一部を拡大
        b = Image.open(path(s["base"])).convert("RGB"); W_, H_ = b.size
        x0, y0, x1, y1 = s["crop"]
        c = b.crop((int(x0 * W_), int(y0 * H_), int(x1 * W_), int(y1 * H_)))
        cw, ch = c.size; tw = int(ch * 9 / 16)
        if tw <= cw: c = c.crop(((cw - tw) // 2, 0, (cw - tw) // 2 + tw, ch))
        c.resize((1152, 2048), Image.LANCZOS).save(p); continue
    gen(s, p)
    twin = too_similar(k, p)
    if twin:                    # ほぼ同じ絵ができた → 1回だけ作り直す（2026-12-04 の決まり）
        print(f"{k} が {twin} とほぼ同じなので作り直します")
        os.replace(p, p + ".same.png")
        gen(s, p, "Draw a completely new composition with a different viewpoint, distance and arrangement. ", fresh=True)
        if too_similar(k, p): print(f"注意：{k} はまだ {twin} に似ています。一覧で確認してください")

# リポジトリに入れる版（JPEG）と一覧
font = ImageFont.truetype("/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc", 40)
tiles = []
for s in plan["shots"]:
    k = s["key"]; im = Image.open(path(k)).convert("RGB")
    im.save(os.path.join(ASSET, k + ".jpg"), quality=92)
    t = im.resize((360, 640)); d = ImageDraw.Draw(t)
    d.rectangle((0, 0, 360, 56), fill=(0, 0, 0)); d.text((10, 6), f"{k} {s.get('label', '')}"[:16], font=font, fill="white")
    tiles.append(t)
cols = min(6, len(tiles)); rows = (len(tiles) + cols - 1) // cols
sheet = Image.new("RGB", (360 * cols, 640 * rows), (30, 30, 30))
for i, t in enumerate(tiles): sheet.paste(t, ((i % cols) * 360, (i // cols) * 640))
out = os.path.join(ROOT, "out", "images", f"{EP}_一覧.jpg"); sheet.save(out, quality=88)
print("一覧:", out, " この1本の費用:", V.spent_piece(TAG), "円")
