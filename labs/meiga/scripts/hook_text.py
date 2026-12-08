"""フックの大きな文字の配置（2026-12-08、07で赤い文字が画面からはみ出した反省：ミス台帳 #14）。
- 白い行：96px。赤い語：170px。どちらも画面の幅（左右40pxずつ空ける）に収まらなければ、その行だけ小さくする。
- 赤い語は「/」で2行に分けられる。分けずに120px未満まで小さくなるときは、計画の検査で止める（V-12）。
build_episode.py（描く）と run_episode.py（お金を使う前の検査）が同じ計算を使う。
"""
from PIL import ImageFont

SANS = "/usr/share/fonts/opentype/noto/NotoSansCJK-Black.ttc"
W, MAXW, STROKE = 1080, 1000, 14
WHITE, RED, RED_MIN = 96, 170, 120


def fit(text, size):
    """幅に収まる文字の大きさ（size から小さくするだけ）"""
    w = ImageFont.truetype(SANS, size).getlength(text) + 2 * STROKE
    return size if w <= MAXW else int(size * MAXW / w)


def layout(hook):
    """[(文字, 大きさ, 赤か)] を返す"""
    rows = [(t, fit(t, WHITE), False) for t in hook["text"]]
    reds = hook["red"].split("/")
    rs = min(fit(t, RED) for t in reds)            # 2行のときは同じ大きさにそろえる
    return rows + [(t, rs, True) for t in reds]


def problems(hook):
    return [f"フックの赤い文字「{t}」が長く、{s}pxまで小さくなる → 計画の red を「/」で2行に分ける"
            for t, s, red in layout(hook) if red and s < RED_MIN]
