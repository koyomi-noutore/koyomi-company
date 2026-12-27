"""終了画面（エンドスクリーン）の背景と、最後の20秒の画面（knowledge/endscreen.md。2026-11-30 CEO：長尺を作るすべての仕組みに組み込む）。

長尺の仕組み（ep_video.py・text_long.py（sil_long も）・mushi_long.py。combine_episodes.py は make_episode→ep_video を通る）は、
動画の最後の DURATION 秒（20秒）を frame() の画面にする。種類によって変えない。
  - 背景：季節の背景色（season_theme.json の bg）に、見出し・2つの枠（紺色）・ラベルを描いたもの（登録の丸は 2026-12-01 になくした）（位置は SPEC＝assets/endscreen/endscreen_spec.json）。
  - こよみ先生の声の字幕は、subtitle_zone の中にだけ出す（白い字・縁取り）。枠の中には何も置かない（こよみ先生の絵も出さない）。

    import endscreen_template as ES
    im = ES.frame(theme="winter_A", subtitle="チャンネル登録とベルで…")   # 1920×1080 の RGB
    ES.background(season="冬")                                          # 背景だけ（コピーを返す）

このファイルを直接実行すると、今までどおり今いるフォルダに endscreen_template.png・endscreen_guide.png・endscreen_spec.json を書く
（assets/endscreen/ で実行する。季節は --season 冬 など。既定は冬）。
"""
import json
import random
import sys
from functools import lru_cache
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, str(Path(__file__).parent))
from koyomi_paths import WORK_ROOT

FONTS = ['/usr/share/fonts/opentype/noto/NotoSansCJK-Black.ttc',
         str(WORK_ROOT / 'fonts/package/900Black/NotoSansJP_900Black.ttf')]
W, H = 1920, 1080
DURATION = 20.0                 # 動画の最後の何秒を終了画面にするか
MIN_VIDEO_SEC = 25.0            # 終了画面を付けられる動画の長さ（YouTube の条件）
NAVY = (40, 52, 75)             # 枠の中（要素で隠れる）
YELLOW = (255, 214, 0)
RED = (220, 20, 30)
WHITE = (255, 255, 255)
# 2026-12-13 CEO承認：登録の丸つきの終了画面（全種類の長尺で共通）。事業部長が Studio で実測した要素の位置（studio_elements）も持つ。
SPEC = {
 "frame": [1920, 1080],
 "version": "2026-12-13",
 "heading": {"box": [160, 24, 1760, 120], "text": "つづけて 頭の体操しませんか？", "size": 78},
 "video_left": {"box": [200, 160, 840, 520], "studio": "動画（視聴者に最適）"},
 "video_right": {"box": [1080, 160, 1720, 520], "studio": "再生リスト「間違い探し｜毎日の脳トレ」"},
 "label_left": {"box": [200, 540, 840, 600], "text": "次のおすすめ"},
 "label_right": {"box": [1080, 540, 1720, 600], "text": "ぜんぶまとめて"},
 "subscribe": {"center": [960, 752], "diameter": 300, "ring": 14, "studio": "チャンネル登録"},
 "subscribe_label": {"box": [1140, 720, 1760, 790], "text": "← チャンネル登録はここ"},
 "subtitle_zone": {"box": [120, 940, 1800, 1066], "note": "こよみ先生の声の字幕だけを置く。ほかの文字は置かない"},
 "duration_sec": 20,
 "studio_area": {"box": [45, 141, 1875, 916], "note": "Studio で要素を置ける範囲（1080p で実測）"},
 "studio_min": {"video": [619, 349], "playlist": [619, 349], "subscribe": 296},
 "studio_elements": {
  "video_left": {"kind": "video", "x": 210, "y": 166, "w": 619, "h": 349, "studio": "動画（視聴者に最適）"},
  "video_right": {"kind": "playlist", "x": 1090, "y": 166, "w": 619, "h": 349, "studio": "再生リスト「間違い探し｜毎日の脳トレ」"},
  "subscribe": {"kind": "subscribe", "x": 812, "y": 614, "w": 296, "h": 296, "studio": "チャンネル登録"}
 }
}
SPEC_SUBSCRIBE = SPEC     # 12/13 の案（確定）と同じ
SPEC_OLD_20261201 = {      # 12/1 改定の形（登録の丸なし。公開済みの動画の確認用に残す）
 "frame": [1920, 1080],
 "heading": {"box": [160, 50, 1760, 190], "text": "つづけて 頭の体操しませんか？"},
 "video_left": {"box": [150, 230, 870, 635], "studio": "動画（視聴者に最適）"},
 "video_right": {"box": [1050, 230, 1770, 635], "studio": "再生リスト「間違い探し｜毎日の脳トレ」"},
 "label_left": {"box": [150, 645, 870, 715], "text": "次のおすすめ"},
 "label_right": {"box": [1050, 645, 1770, 715], "text": "ぜんぶまとめて"},
 "subtitle_zone": {"box": [120, 910, 1800, 1060], "note": "こよみ先生の声の字幕だけを置く。ほかの文字は置かない"},
 "duration_sec": 20
}


def spec_problems(spec=None):
    """Studio の要素の配置の確認（2026-12-13 CEO）：①要素どうしが重ならない ②置ける範囲（縦141〜916）からはみ出さない
    ③最小の大きさ以上 ④絵（枠・赤い輪）と要素の位置（中心）の差が10px以内。問題のリストを返す。"""
    S = spec or SPEC
    out = []
    el = S.get("studio_elements")
    if not el:
        return ["終了画面：studio_elements（Studio の要素の位置）が無い"]
    ax0, ay0, ax1, ay1 = S["studio_area"]["box"]
    boxes = {k: (e["x"], e["y"], e["x"] + e["w"], e["y"] + e["h"]) for k, e in el.items()}
    for k, (x0, y0, x1, y1) in boxes.items():
        if x0 < ax0 or y0 < ay0 or x1 > ax1 or y1 > ay1:
            out.append(f"終了画面：{k} の要素 {boxes[k]} が置ける範囲 {S['studio_area']['box']} からはみ出す")
        mn = S["studio_min"][el[k]["kind"]]
        mw, mh = (mn, mn) if isinstance(mn, (int, float)) else mn
        if el[k]["w"] < mw or el[k]["h"] < mh:
            out.append(f"終了画面：{k} の要素が最小の大きさ（{mw}×{mh}）より小さい")
    ks = list(boxes)
    for i in range(len(ks)):
        for j in range(i + 1, len(ks)):
            a, b = boxes[ks[i]], boxes[ks[j]]
            if a[0] < b[2] and b[0] < a[2] and a[1] < b[3] and b[1] < a[3]:
                out.append(f"終了画面：{ks[i]} と {ks[j]} の要素が重なる")
    for k in ("video_left", "video_right"):
        x0, y0, x1, y1 = S[k]["box"]; b = boxes[k]
        dx, dy = abs((x0 + x1) / 2 - (b[0] + b[2]) / 2), abs((y0 + y1) / 2 - (b[1] + b[3]) / 2)
        if dx > 10 or dy > 10:
            out.append(f"終了画面：{k} の枠の絵と要素の中心が {dx:.0f}, {dy:.0f}px ずれる（10px以内）")
    (cx, cy), b = S["subscribe"]["center"], boxes["subscribe"]
    dx, dy = abs(cx - (b[0] + b[2]) / 2), abs(cy - (b[1] + b[3]) / 2)
    if dx > 10 or dy > 10:
        out.append(f"終了画面：赤い輪と登録の要素の中心が {dx:.0f}, {dy:.0f}px ずれる（10px以内）")
    r_out = S["subscribe"]["diameter"] / 2 + S["subscribe"].get("ring", 14)
    if cy + r_out > 1080 or cy - r_out < 0:
        out.append("終了画面：赤い輪が画面からはみ出す")
    return out


def font_path():
    for p in FONTS:
        if Path(p).exists():
            return p
    raise SystemExit(f"終了画面の書体がありません：{FONTS}")


@lru_cache(maxsize=32)
def f(s):
    p = font_path()
    return ImageFont.truetype(p, s, index=0) if p.endswith('.ttc') else ImageFont.truetype(p, s)


def theme_colors(season=None, theme=None):
    """(テーマ名, 色の辞書)。theme は名前か色の辞書。季節の決め方は season_pick.pick と同じ（KOYOMI_THEME > theme > season）。"""
    if isinstance(theme, dict):
        return theme.get("name", "?"), theme
    from season_pick import pick
    return pick(season=season, theme=theme)


def draw(guide=False, bg=(236, 242, 248), ink=(30, 40, 60), dot=WHITE, spec=None):
    """背景の絵（季節の色 bg・文字の色 ink・つぶの色 dot）。冬（winter_A）の既定値は assets/endscreen/endscreen_template.png と同じ。"""
    im = Image.new('RGB', (W, H), tuple(bg)); d = ImageDraw.Draw(im)
    random.seed(7)
    for _ in range(220):
        x, y = random.randint(0, W), random.randint(0, H); r = random.randint(2, 6)
        d.ellipse((x - r, y - r, x + r, y + r), fill=tuple(dot))

    SP = spec or SPEC

    def tw(t, ft): b = d.textbbox((0, 0), t, font=ft); return b[2] - b[0], b
    # heading
    t = SP['heading']['text']; ft = f(SP['heading'].get('size', 96)); w, b = tw(t, ft)
    x = (W - w) // 2 - b[0]; y = SP['heading']['box'][1] + 10 - b[1]
    d.text((x, y), t, font=ft, fill=tuple(ink), stroke_width=8, stroke_fill=WHITE)
    # frames: slightly larger than element so element covers interior
    for k in ['video_left', 'video_right']:
        x0, y0, x1, y1 = SP[k]['box']
        d.rounded_rectangle((x0 - 14, y0 - 14, x1 + 14, y1 + 14), radius=26, fill=YELLOW)
        d.rounded_rectangle((x0, y0, x1, y1), radius=10, fill=NAVY)
        if guide:
            g = SP[k]['studio']; ft2 = f(34); w2, b2 = tw(g, ft2)
            d.text(((x0 + x1) // 2 - w2 // 2 - b2[0], (y0 + y1) // 2 - 20), g, font=ft2, fill=WHITE)
    for k in ['label_left', 'label_right']:
        x0, y0, x1, y1 = SP[k]['box']; t = SP[k]['text']; ft = f(54); w, b = tw(t, ft)
        d.text(((x0 + x1) // 2 - w // 2 - b[0], y0 + 8 - b[1]), t, font=ft, fill=tuple(ink))
    if "subscribe" in SP:      # 2026-12-13 案：登録の丸（Studio の登録の要素がここを覆う）
        (cx, cy), r = SP['subscribe']['center'], SP['subscribe']['diameter'] // 2
        rw = SP['subscribe'].get('ring', 14)
        d.ellipse((cx - r - rw, cy - r - rw, cx + r + rw, cy + r + rw), fill=(220, 20, 30))
        d.ellipse((cx - r, cy - r, cx + r, cy + r), fill=WHITE)
        if "subscribe_label" in SP:
            x0, y0, x1, y1 = SP['subscribe_label']['box']; t = SP['subscribe_label']['text']; ft = f(48); w, b = tw(t, ft)
            d.text((x0 - b[0], (y0 + y1) // 2 - (b[3] - b[1]) // 2 - b[1]), t, font=ft, fill=tuple(ink))
        if guide:
            ft2 = f(36); t = '登録（直径300）'; w2, b2 = tw(t, ft2); d.text((cx - w2 // 2 - b2[0], cy - 22), t, font=ft2, fill=(220, 20, 30))
    if guide:   # 2026-12-01 CEO：登録の丸はなくした（Studio の登録ボタンが枠に重なるため）。2026-12-13 の案では下の中央に戻す
        x0, y0, x1, y1 = SP['subtitle_zone']['box']
        for xx in range(x0, x1, 30): d.line((xx, y0, xx + 15, y0), fill=(120, 120, 120), width=3); d.line((xx, y1, xx + 15, y1), fill=(120, 120, 120), width=3)
        ft2 = f(40); t = '字幕のスペース（こよみ先生の声）'; w2, b2 = tw(t, ft2); d.text(((x0 + x1) // 2 - w2 // 2, y0 + 45), t, font=ft2, fill=(120, 120, 120))
    return im


@lru_cache(maxsize=8)
def _background(name, bg, ink, dot):
    return draw(bg=bg, ink=ink, dot=dot)


def background(season=None, theme=None):
    """その回の季節の終了画面の背景（1920×1080・RGB のコピー）。"""
    name, th = theme_colors(season, theme)
    return _background(name, tuple(th["bg"]), tuple(th["ink"]), tuple(th.get("panel", WHITE))).copy()


# ---------- 字幕（subtitle_zone の中だけ。白い字・縁取り） ----------
SUB_MAX, SUB_MIN, STROKE, MARGIN = 64, 36, 6, 8
BREAK_AFTER = "、。」）！？がはをにのとで"


def _split(s, n):
    """n 行に分ける位置の候補（読点・助詞の後ろ優先、なるべく同じ長さ）。"""
    if n == 1:
        return [[s]]
    out = []
    for k in range(1, len(s)):
        if s[k - 1] in BREAK_AFTER and s[k] not in "、。」）！？":
            for rest in _split(s[k:], n - 1):
                out.append([s[:k]] + rest)
    if not out:          # 区切りが無いときは字数で
        step = -(-len(s) // n)
        out.append([s[i:i + step] for i in range(0, len(s), step)])
    return out


@lru_cache(maxsize=256)
def subtitle_layout(text):
    """(大きさ, 行のリスト)。subtitle_zone（内側に MARGIN）に縁取りごと収まる、いちばん大きい字。"""
    x0, y0, x1, y1 = SPEC["subtitle_zone"]["box"]
    maxw, maxh = x1 - x0 - 2 * (MARGIN + STROKE), y1 - y0 - 2 * MARGIN
    best = None                                  # いちばん大きい字になる行数（同じ大きさなら行が少ないほう）
    for n in (1, 2, 3):
        cands = sorted(_split(text, n), key=lambda ls: (max(len(x) for x in ls), not ls[0].endswith(("。", "、"))))[:6]
        for sz in range(SUB_MAX, SUB_MIN - 1, -2):
            if best and sz <= best[0]:
                break
            if int(sz * 1.18) * n + 2 * STROKE > maxh:
                continue
            ls = next((ls for ls in cands if max(f(sz).getlength(x) for x in ls) <= maxw), None)
            if ls:
                best = (sz, ls)
                break
    if best:
        return best
    sz = SUB_MIN                                 # 最後の手段：字数で3行に（はみ出さない大きさまで小さくする）
    ls = _split(text, 3)[-1]
    while sz > 20 and (max(f(sz).getlength(x) for x in ls) > maxw or int(sz * 1.18) * len(ls) + 2 * STROKE > maxh):
        sz -= 2
    return sz, ls


def draw_subtitle(im, text, edge=(34, 46, 62)):
    """字幕を subtitle_zone の中央に（白い字・edge 色の縁取り）。"""
    if not text:
        return im
    sz, ls = subtitle_layout(text)
    x0, y0, x1, y1 = SPEC["subtitle_zone"]["box"]
    lh = int(sz * 1.18)
    d = ImageDraw.Draw(im)
    y = (y0 + y1) / 2 - lh * (len(ls) - 1) / 2
    for l in ls:
        d.text(((x0 + x1) / 2, y), l, font=f(sz), fill=WHITE, anchor="mm", stroke_width=STROKE, stroke_fill=tuple(edge))
        y += lh
    return im


def frame(season=None, theme=None, subtitle=None):
    """終了画面の1コマ：季節の背景＋（あれば）字幕。枠と丸の中には何も置かない。"""
    name, th = theme_colors(season, theme)
    im = _background(name, tuple(th["bg"]), tuple(th["ink"]), tuple(th.get("panel", WHITE))).copy()
    return draw_subtitle(im, subtitle, th.get("dark", (34, 46, 62)))


def starts_at(total):
    """終了画面の始まり（動画の頭からの秒）。"""
    return total - DURATION


if __name__ == "__main__":
    a = sys.argv[1:]
    season = a[a.index("--season") + 1] if "--season" in a else "冬"
    _, th = theme_colors(season)
    kw = dict(bg=th["bg"], ink=th["ink"], dot=th.get("panel", WHITE))
    draw(**kw).save('endscreen_template.png')
    draw(True, **kw).save('endscreen_guide.png')
    json.dump(SPEC, open('endscreen_spec.json', 'w'), ensure_ascii=False, indent=1)
    pr = spec_problems()
    print("配置の確認：" + ("合格" if not pr else "不合格\n  " + "\n  ".join(pr)))
