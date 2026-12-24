"""間違い探しの絵が「人が見て自然な一つの場面」かを、作る前（指示文）と作った後（絵）にプログラムで確かめる（2026-11-29 CEO緊急）。

原因（第35〜41回）：plan.json の絵の指示文に「Around the main subject, only six small objects, each clearly separated with space」
「IMPORTANT LAYOUT: put the six listed objects in two vertical columns ... far apart」のような、物を並べる・離して置く指示が入り、
白い面に物がぽつぽつ左右対称に並ぶ絵になった。

使い方：
  python3 scripts/picture_natural_check.py prompt <plan.json>      … 絵の指示文に禁止語がないか（あれば終了コード1）
  python3 scripts/picture_natural_check.py image <絵> [...]         … 白く空いた面積・左右対称を数値で確かめる（怪しければ終了コード1）
ep_pictures.py（元の絵を作る前と後）・swap_diff.py（描き直しの前）・ep_check.py（check の blocking）から呼ぶ。
"""
import json
import re
import sys
from pathlib import Path

# 絵の指示文に入れてはいけない言い回し（英語・日本語）。物を並べる・離して置く・白い背景・場面と関係なく置く
FORBIDDEN = [
    r"\bcolumns?\b", r"\brows? of\b", r"\bin a row\b", r"\bgrid\b", r"\bevenly spaced\b", r"\bspaced (?:out|apart)\b",
    r"\bfar apart\b", r"\bclearly separated\b", r"\bseparated with space\b", r"\bspace around (?:it|each)\b",
    r"\bsymmetric(?:al|ally)?\b", r"\bmirror(?:ed)? layout\b", r"\blayout\b", r"\bsix (?:small )?objects\b",
    r"\b(?:three|four|five|six|seven|eight) (?:listed |small )?objects\b", r"\blisted objects\b", r"\bisolated\b",
    r"\bwhite background\b", r"\bplain background\b", r"\bblank background\b", r"\bempty background\b",
    r"\bon display\b", r"\bdisplayed\b", r"\bscattered\b", r"\barranged\b", r"\bplaced around the main subject\b",
    r"\baround the main subject\b",
    "並べる", "並んで", "列に", "格子", "左右対称", "等間隔", "白い背景", "白背景", "無地の背景", "離して置", "散らば",
]
_RX = [re.compile(p, re.I) for p in FORBIDDEN]


def prompt_problems(text, where=""):
    out = []
    for rx in _RX:
        m = rx.search(text or "")
        if m:
            out.append(f"{where}：禁止の言い回し「{m.group(0)}」（物を並べる・離して置く・白い背景の指示は使わない。一つの自然な場面として描かせる）")
    return out


def plan_prompt_problems(plan):
    I = plan.get("images", {})
    out = prompt_problems(I.get("style", ""), "images.style")
    for Q in plan.get("questions", []):
        q = Q.get("q")
        out += prompt_problems(Q.get("prompt", ""), f"第{q}問 prompt")
        out += prompt_problems(Q.get("edit_prompt", ""), f"第{q}問 edit_prompt")
        for v, t in (Q.get("edit_prompts") or {}).items():
            out += prompt_problems(t, f"第{q}問 edit_prompts[{v}]")
    return out


# --- 絵の数値チェック（第35〜41回の絵と、自然と判定された第16〜29回の絵で決めた。departments/audit/2026-11-29_unnatural.md）
WHITE_MAX = 0.20      # 白く平らな面（30px の升目で、明るく模様のない所）の割合の上限。自然な絵は 0.19 以下、不自然な絵は最大 0.44
SYM_MAX = 0.78        # 左右の線の多さの対称さ（相関）の上限。自然な絵は 0.72 以下、不自然な絵は最大 0.92
COMBO = (0.12, 0.60)  # 白い面が 12% を超え、かつ対称さが 0.60 を超える組み合わせも止める


def image_features(path):
    import numpy as np
    from PIL import Image, ImageFilter
    im = Image.open(path).convert("L").resize((480, 540))
    a = np.asarray(im).astype(float)
    e = np.asarray(im.filter(ImageFilter.FIND_EDGES)).astype(float)
    T = 30
    H, W = a.shape
    gy, gx = H // T, W // T
    tiles = a[:gy * T, :gx * T].reshape(gy, T, gx, T).transpose(0, 2, 1, 3).reshape(gy, gx, -1)
    et = e[:gy * T, :gx * T].reshape(gy, T, gx, T).transpose(0, 2, 1, 3).reshape(gy, gx, -1).mean(-1)
    white = float(((tiles.std(-1) < 7) & (tiles.mean(-1) > 215)).mean())
    m = et - et.mean()
    mir = m[:, ::-1]
    sym = float((m * mir).sum() / ((m * m).sum() * (mir * mir).sum() + 1e-9) ** 0.5)
    return round(white, 3), round(sym, 3)


def image_problems(path):
    white, sym = image_features(path)
    why = []
    if white > WHITE_MAX:
        why.append(f"白く空いた面が {white:.0%}（上限 {WHITE_MAX:.0%}）")
    if sym > SYM_MAX:
        why.append(f"物の配置が左右対称（{sym:.2f}、上限 {SYM_MAX}）")
    if white > COMBO[0] and sym > COMBO[1]:
        why.append(f"白い面 {white:.0%} と左右対称 {sym:.2f} の組み合わせ（物がまばらに並ぶ形）")
    return [f"{Path(path).name}：" + "・".join(why) + "。白い面に物が並ぶ・左右対称の配置は禁止（2026-11-29）。人が見て自然な一つの場面か、目で確かめること"] if why else []


if __name__ == "__main__":
    cmd, args = sys.argv[1], sys.argv[2:]
    probs = []
    if cmd == "prompt":
        for f in args:
            probs += plan_prompt_problems(json.loads(Path(f).read_text(encoding="utf-8")))
    elif cmd == "image":
        for f in args:
            w, s = image_features(f)
            p = image_problems(f)
            print(("止める " if p else "通る ") + f"{f}  白い面={w:.2f} 左右対称={s:.2f}")
            probs += p
    for p in probs:
        print("×", p)
    sys.exit(1 if probs else 0)
