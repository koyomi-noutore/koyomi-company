"""N問の間違い探し・超長尺（全30問・約1時間など）を、在庫の絵から作る汎用の手順（2026-12-15 CEO決定：超長尺のテスト）。
画像APIは使わない（公開予定の10問の回の、自然な場面の絵を使い回す）。回ごとにコードを書かない：「選ぶ→作る→声→音→動画→サムネ→check」だけ。

使い方（作る回のフォルダ例 outputs/2026-12-17_xlong_001）:
  python3 scripts/long_spot.py make <フォルダ> --n 30 [--season 冬] [--band black|yellow] [--thumb-q 12] [--seed 1]
      在庫から選んで（pick）、plan.json・answers.json・絵・description.md を作る（build）。使った絵を knowledge/xlong-used.md に記録。
  python3 scripts/long_spot.py pick <フォルダ> --n 30 ... --out spec.json   選ぶだけ（確かめてから build したいとき。spec は作業ファイル：残さない）
  python3 scripts/long_spot.py build <フォルダ> <spec.json>                  spec から作る
  python3 scripts/long_spot.py pool [--season 冬]                            在庫の数（使っていない問）を数える
  python3 scripts/long_spot.py sheets <フォルダ> <出力フォルダ>               元の絵の一覧画像（10問ごと1枚・全部の物が地面や台に乗っているかを目で確かめる用）
  そのあと：python3 scripts/make_episode.py <フォルダ> voice → audio → video → thumbnail → check（または all）→ 監査 → upload

選び方（pick）:
  - 在庫＝アップロード済み・監査合格の「全10問」の回の自然な場面（2026-11-28〜29 の第35〜43回は除く）。冬を優先（--season）。
  - 10問ごとに1周（やさしい→上級）。1周の中の難易度の数は --quota（既定 2,3,3,2＝やさしい・初級・中級・上級）。
  - 同じ回の絵は1周に1問まで・全体で3問まで（--per-ep。2問までを優先して選ぶ）。同じ絵は1本の中で1回だけ。knowledge/xlong-used.md にある絵（ほかの超長尺で使用済み）は使わない。
  - 違い：1問に色は1つまで・種類は別々、色は10問あたり7つまで（diff_types）。同じ物・同じ変化は1本の中で1度まで（ep_check.repeat_problems）。
  - 数値の一次チェック：違いの大きさが難易度の目安に近い・字幕の場所にかからない・絵の自然さ（picture_natural_check）・答えの範囲の変化。
作り方（build）:
  - 登録の呼びかけ：5問ごと（約9〜10分ごと）に約9.6秒（scripts/cta.py）と、最後（エンディング）。うんちくは真ん中の問のあと。
  - 画面に「第◯問／全N問」（screens.show_total）。声は「○もんめ」（「だい○もん」は作らない）。
  - 各区間（10問ごと）のチャプターを description.md に（時刻は実際のタイムラインから）。
  - サムネ：11/30 の標準（thumb_band.make_std。左右同じ絵・帯の色は --band・下は「間違いさがし」）。
"""
import sys as _sys, pathlib as _pl; _sys.path.insert(0, str(_pl.Path(__file__).resolve().parent))
from koyomi_paths import WORK_ROOT   # 作業ファイルの置き場所（2026-12-20）
import json
import math
import os
import random
import re
import shutil
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(HERE))

REG = ROOT / "knowledge" / "xlong-used.md"
SKIP = re.compile(r"short|clip|text|mushi|tlong|mlong|xlong|prototypes|sample|endscreen")
# 2026-11-29 CEO：第35〜41回は「物を並べただけ」の絵で不可。同日の第42〜43回の初版も使わない
EXCLUDE_EPS = {"2026-11-28_035", "2026-11-28_036", "2026-11-28_037", "2026-11-28_038", "2026-11-29_039", "2026-11-29_040",
               "2026-11-29_041", "2026-11-29_042", "2026-11-29_043"}
LEVELS = ("やさしい", "初級", "中級", "上級")
CARD, SOLVE, ANSWER = 3.0, 90.0, 17.0
OPENING_END = 10.0          # チャプターは各10秒以上が要る（YouTube）ため、オープニングを10.0秒にする
UNCHIKU_LEN = 32.0
CTA_EVERY = 5               # 5問ごと＝約9〜10分ごと
ES_SEC = 20.0
TIMELINE_KEEP = {"card": CARD, "solve": SOLVE, "answer": ANSWER, "hint_at": None, "ten_at": 80.0, "ans_first": 1.6, "ans_step": 4.8,
                 "solve_calls": [[30, "あと60秒です。"], [60, "あと30秒です。"]], "go_delay": 2.8}
OLD_NAME = {"消える": "なくなる"}   # ep_check の種類の名前（DIFF_TYPES）に合わせる。diff_types は別名として読める


def log(*a):
    print("[long_spot]", *a, flush=True)


def fmt(t):
    t = int(t)
    h, r = divmod(t, 3600)
    return (f"{h}:{r // 60:02d}:{r % 60:02d}" if h else f"{r // 60}:{r % 60:02d}")


_D = {0: "", 1: "いち", 2: "に", 3: "さん", 4: "よん", 5: "ご", 6: "ろく", 7: "なな", 8: "はち", 9: "きゅう"}


def num_kana(n):
    """0〜999 の数をひらがなに（ep_timeline.num_kana と同じ読み）。"""
    h, r = divmod(n, 100)
    t, o = divmod(r, 10)
    hs = {0: "", 1: "ひゃく", 3: "さんびゃく", 6: "ろっぴゃく", 8: "はっぴゃく"}.get(h, _D[h] + "ひゃく")
    return hs + ("" if t == 0 else ("じゅう" if t == 1 else _D[t] + "じゅう")) + _D[o]


def ko_kana(n):
    """「N個」の読み（10の倍数は「じゅっこ」）。"""
    s = num_kana(n)
    return s[:-3] + "じゅっこ" if n % 10 == 0 and s.endswith("じゅう") else s + "こ"


# ---------------------------------------------------------------- 使った絵の記録（knowledge/xlong-used.md）
def used_rows():
    """[(超長尺の回, 元の回, 元の問, 場面, 新しい問)]。"""
    out = []
    if REG.exists():
        for line in REG.read_text(encoding="utf-8").splitlines():
            m = re.match(r"\|\s*(\S+)\s*\|\s*(\S+)\s*\|\s*(\d+)\s*\|\s*([^|]*?)\s*\|\s*(\d+)\s*\|", line)
            if m and m.group(1) != "超長尺の回":
                out.append((m.group(1), m.group(2), int(m.group(3)), m.group(4), int(m.group(5))))
    return out


def write_used(folder_name, picks_meta):
    """この回の行を入れ替えて書く（ほかの回の行はそのまま）。picks_meta＝[(元の回, 元の問, 場面, 新しい問)]。"""
    rows = [r for r in used_rows() if r[0] != folder_name]
    rows += [(folder_name, e, q, sc, n) for (e, q, sc, n) in picks_meta]
    rows.sort(key=lambda r: (r[0], r[4]))
    head = ("# 超長尺で使った絵の記録（どの回の何問目を使ったか）\n\n"
            "scripts/long_spot.py が build のたびに自動で書く（手で直さない）。pick はここに載っている絵を使わない（1つの絵を複数の超長尺で使い回さない）。\n"
            "元の回＝outputs/ のフォルダ名。問＝その回の何問目か（絵は qN_a.png・qN_b.png）。\n\n"
            "| 超長尺の回 | 元の回 | 元の問 | 場面 | 新しい問 |\n|---|---|---|---|---|\n")
    REG.write_text(head + "".join(f"| {a} | {b} | {c} | {d} | {e} |\n" for a, b, c, d, e in rows), encoding="utf-8")


# ---------------------------------------------------------------- 在庫
ALLOW_EPS = set(os.environ["KOYOMI_ALLOW_EPS"].split(",")) if os.environ.get("KOYOMI_ALLOW_EPS") else None
POP = json.loads(os.environ.get("KOYOMI_POP", "{}"))      # 回名→視聴回数（人気の回を優先する重み）


PER_BLOCK = int(os.environ.get("KOYOMI_PER_BLOCK", "1"))      # 同じ回の絵を1周（10問）に何問まで使うか（既定1。総集編は人気の回が少ないので2）
EXCL_Q = set(filter(None, os.environ.get("KOYOMI_EXCLUDE_Q", "").split(",")))      # 使わない問（回名:問,…）
FAILS = {}
REUSE = bool(os.environ.get("KOYOMI_REUSE"))
REUSE_PEN = float(os.environ.get("KOYOMI_REUSE") or 0)


def _helpers():
    """ep_check の判定関数を使う（読み込みに回のフォルダの plan.json が要るので、在庫の1つを仮に指す）。"""
    if "KOYOMI_EPISODE_DIR" not in os.environ:
        os.environ["KOYOMI_EPISODE_DIR"] = str(ROOT / "outputs" / "2026-12-14_051")
    import ep_check as C
    import diff_types as DT
    return C, DT


def pool(season=None, with_images=True):
    """在庫の問の一覧（辞書のリスト）。season＝"冬" なら冬の回だけ。違いの種類・大きさ・字幕の場所・絵の自然さを調べて pen（目安外れの重み）を付ける。"""
    C, DT = _helpers()
    import numpy as np
    from PIL import Image
    import picture_natural_check as NC
    used = {(r[1], r[2]) for r in used_rows()}
    out = []
    for d in sorted((ROOT / "outputs").iterdir()):
        if not d.is_dir() or SKIP.search(d.name) or d.name in EXCLUDE_EPS:
            continue
        if ALLOW_EPS is not None and d.name not in ALLOW_EPS:      # 総集編：公開済みの回だけ（環境変数 KOYOMI_ALLOW_EPS＝回名,回名,…）
            continue
        if not all((d / f).exists() for f in ("plan.json", "answers.json", "upload.json", "audit_passed")):
            continue
        P = json.loads((d / "plan.json").read_text(encoding="utf-8"))
        if len(P["questions"]) not in ((5, 10) if ALLOW_EPS is not None else (10,)) or (season and P.get("season") != season):
            continue
        A_ = json.loads((d / "answers.json").read_text(encoding="utf-8"))
        for Q in P["questions"]:
            A = next(x for x in A_["questions"] if x["q"] == Q["q"])
            sz = {x["id"]: x for x in A["answers"]}
            lo, hi = C.LEVEL_RANGE[Q["level"]]
            pen, ok, why = 0.0, True, []
            diffs = []
            for dd in Q["diffs"]:
                t = DT.norm(dd.get("type"))
                s = sz[dd["id"]]
                p = s["object_screen_width_pct"]
                if t is None:
                    ok = False; why.append(f"種類 {dd.get('type')}")
                pen += max(0.0, lo - C.TOL - p, p - (hi + C.TOL_UP), (p - C.UPPER_MAX) if Q["level"] == "上級" else 0.0)
                if not s["in_safe_y"]:
                    pen += 1.5
                if s["type"] not in C.LEVEL_TYPES[Q["level"]]:
                    pen += 1.0
                diffs.append({"id": dd["id"], "label": dd.get("label", ""), "line": dd.get("line", ""), "type": t, "pct": p})
            ts = [x["type"] for x in diffs]
            if len(set(ts)) < 3 or ts.count("色") > 1:
                ok = False; why.append("種類が重なる／色が2つ")
            qa, qb = d / f"q{Q['q']}_a.png", d / f"q{Q['q']}_b.png"
            if not (qa.exists() and qb.exists()):
                ok = False; why.append("絵なし")
            if f"{d.name}:{Q['q']}" in EXCL_Q:
                continue
            rec = {"ep": d.name, "q": Q["q"], "level": Q["level"], "scene": Q["scene"], "season": P["season"], "diffs": diffs,
                   "pen": round(pen, 1), "ok": ok, "why": why, "used": (d.name, Q["q"]) in used}
            if ok and with_images and not rec["used"] and rec["pen"] <= 8:
                pr = NC.image_problems(qa)           # 絵が不自然（白く空く・左右対称）なら使わない
                if pr:
                    rec["ok"] = False; rec["why"].append("絵の自然さ " + "／".join(pr))
                else:                                  # 答えの範囲で左右が変わっているか（check の blocking と同じ）
                    a = np.asarray(Image.open(qa).convert("RGB")).astype(int)
                    b = np.asarray(Image.open(qb).convert("RGB")).astype(int)
                    m = np.abs(a - b).max(axis=2) > 25
                    for s in A["answers"]:
                        x0, y0, x1, y1 = s["box_px"]
                        if (m[y0:y1, x0:x1].mean() * 100 if x1 > x0 and y1 > y0 else 0) < C.MIN_BOX_CHANGE_PCT:
                            rec["ok"] = False; rec["why"].append("違いが見えない"); break
            out.append(rec)
    return out


def _objs(C, d):
    return C._objects_of(d["label"]) | C._objects_of(C._line_label(d["line"]))


def pick(n=30, season="冬", quota=(2, 3, 3, 2), per_ep=3, max_pen=8.0, seed=1, tries=4000, blocks_of=10, color_per_block=7):
    """在庫から n 問を選ぶ。戻り：[(元の回, 元の問)] を出題の順（10問ごとに やさしい→上級）で。"""
    C, DT = _helpers()
    if quota and isinstance(quota[0], (tuple, list)):      # 2026-12-21 総集編16問用：周ごとの quota のリスト（例：[(2,3,3,2),(1,2,2,1)]＝10問＋6問）
        quotas = [tuple(q) for q in quota]
        if sum(sum(q) for q in quotas) != n:
            raise SystemExit(f"quota の合計が n={n} と合わない：{quotas}")
    else:
        if n % blocks_of or sum(quota) != blocks_of:
            raise SystemExit(f"n={n} は {blocks_of} の倍数、quota の合計は {blocks_of} にする：{quota}")
        quotas = [tuple(quota)] * (n // blocks_of)
    nb = len(quotas)
    cand = [x for x in pool(season) if x["ok"] and (REUSE or not x["used"]) and x["pen"] <= max_pen]
    for x in cand:
        if x["used"]:
            x["pen"] = round(x["pen"] + REUSE_PEN, 1)      # 総集編で足りない時だけ：使用済みの問は重く見て、最小限だけ重ねる
    log(f"候補 {len(cand)}問（冬優先={season}・目安外れの重み {max_pen} 以下・未使用）：" +
        " ".join(f"{lv}{sum(1 for x in cand if x['level'] == lv)}" for lv in LEVELS))
    for x in cand:
        x["objs"] = set().union(*[_objs(C, d) for d in x["diffs"]])
        x["labels"] = {d["label"].strip() for d in x["diffs"]}
        x["ncolor"] = sum(1 for d in x["diffs"] if d["type"] == "色")
    rng = random.Random(seed)
    best = None
    for _ in range(tries):
        slots = [(b, lv) for b in range(nb) for lv, k in zip(LEVELS, quotas[b]) for _k in range(k)]
        rng.shuffle(slots)
        slots.sort(key=lambda s: {"やさしい": 0, "上級": 1, "初級": 2, "中級": 3}[s[1]])      # 少ない難易度から埋める
        chosen, seen_lab, seen_obj, ep_n, ep_b, scenes, colors = [], set(), [], {}, {}, set(), {}
        ok = True
        for b, lv in slots:
            opts = [x for x in cand if x["level"] == lv and (x["ep"], x["q"]) not in {(c["ep"], c["q"]) for c in chosen}
                    and ep_n.get(x["ep"], 0) < per_ep and ep_b.get((b, x["ep"]), 0) < PER_BLOCK and x["scene"] not in scenes
                    and not (x["labels"] & seen_lab)
                    and colors.get(b, 0) + x["ncolor"] <= round(color_per_block * sum(quotas[b]) / 10)
                    and not any(C._same_obj(o, s) for o in x["objs"] for s in seen_obj)]
            if not opts:
                ok = False
                FAILS[lv] = FAILS.get(lv, 0) + 1
                break
            opts.sort(key=lambda x: x["pen"] - 4.0 * POP.get(x["ep"], 0) / (max(POP.values()) if POP else 1) + rng.uniform(0, 3.0))
            x = opts[0]
            chosen.append(dict(x, block=b))
            seen_lab |= x["labels"]; seen_obj += list(x["objs"]); ep_n[x["ep"]] = ep_n.get(x["ep"], 0) + 1
            ep_b[(b, x["ep"])] = ep_b.get((b, x["ep"]), 0) + 1; scenes.add(x["scene"]); colors[b] = colors.get(b, 0) + x["ncolor"]
        if not ok:
            continue
        allt = [d["type"] for x in chosen for d in x["diffs"]]
        if len(set(allt)) < 6 or max(allt.count(t) for t in set(allt)) > len(allt) / 2:
            continue
        score = sum(x["pen"] for x in chosen) + 4.0 * sum(max(0, c - 2) for c in ep_n.values())      # 同じ回は2問までを優先（3問目は重く見る）
        if best is None or score < best[0]:
            best = (score, chosen)
    if best is None:
        log("行き詰まった難易度の回数", FAILS)
        raise SystemExit("条件を満たす選び方が見つからない（在庫が足りない）。--per-ep・--max-pen を変えるか、新しい絵を作る。")
    chosen = best[1]
    order = []
    for b in range(nb):
        blk = [x for x in chosen if x["block"] == b]
        blk.sort(key=lambda x: (LEVELS.index(x["level"]), -sum(d["pct"] for d in x["diffs"])))     # やさしい→上級。同じ難易度の中は大きい違い（やさしい）から
        order += blk
    log(f"選んだ {len(order)}問（目安外れの重みの合計 {best[0]:.1f}）")
    return order


# ---------------------------------------------------------------- 作る
def _source(ep):
    d = ROOT / "outputs" / ep
    return {"dir": d, "plan": json.loads((d / "plan.json").read_text(encoding="utf-8")),
            "ans": json.loads((d / "answers.json").read_text(encoding="utf-8"))}


def go_text(newq, n, ok_chars=26):
    """各問の案内（字幕, 声）。声に渡す文が長すぎない（5.2秒の枠に26字まで）言い方を選ぶ。1問目だけ決まった文。"""
    import combine_episodes as CE
    if newq == 1:
        return ("右の絵の違いを、3つ探してください。どうぞ。", "みぎのえのちがいを、みっつさがしてください。どうぞ。")
    for k in range(len(CE.GO_VARIANTS)):
        t, v = CE.GO_VARIANTS[(newq - 2 + k) % len(CE.GO_VARIANTS)]
        vv = v.format(n=newq)
        if len(re.sub(r"[、。！？]", "", vv).replace(f"{newq}問目", num_kana(newq) + "もんめ")) <= ok_chars:
            return t.format(n=newq), vv
    raise SystemExit(f"{newq}問目の案内の文が長すぎる")


def build(folder, spec):
    import combine_episodes as CE
    import cta as CTA
    folder = Path(folder).resolve()
    picks = spec["picks"]
    n = len(picks)
    season = spec.get("season", "冬")
    srcs = {}
    for p in picks:
        srcs.setdefault(p["ep"], _source(p["ep"]))
    folder.mkdir(parents=True, exist_ok=True)

    # ---- 絵・答え・問題 ----
    first = srcs[picks[0]["ep"]]
    ans_meta = {k: first["ans"][k] for k in ("screen", "note")}
    questions, answers, order_note, meta = [], [], [], []
    for newq, p in enumerate(picks, 1):
        s = srcs[p["ep"]]
        oq = p["q"]
        Q = next(x for x in s["plan"]["questions"] if x["q"] == oq)
        for side in "ab":
            shutil.copy2(s["dir"] / f"q{oq}_{side}.png", folder / f"q{newq}_{side}.png")
        A = json.loads(json.dumps(next(x for x in s["ans"]["questions"] if x["q"] == oq)))
        A["q"] = newq
        for a in A["answers"]:
            a["type"] = OLD_NAME.get(a["type"], a["type"])
        for k_, ln_ in spec.get("line_override", {}).items():      # 答えの文の言い換え（例："24.2"＝24問目の違い2）。声が聞き間違えられる語を避ける
            q_, i_ = (int(v) for v in k_.split("."))
            if q_ == newq:
                A["answers"][i_ - 1]["line"] = ln_
        answers.append(A)
        go, go_v = go_text(newq, n)
        keep = {k: json.loads(json.dumps(v)) for k, v in Q.items() if k in ("scene", "level", "answers_intro", "hint_diff", "content_box", "diffs")}
        for d in keep["diffs"]:
            d["type"] = OLD_NAME.get(d.get("type"), d.get("type"))
        for k_, ln_ in spec.get("line_override", {}).items():
            q_, i_ = (int(v) for v in k_.split("."))
            if q_ == newq:
                keep["diffs"][i_ - 1]["line"] = ln_
        so = spec.get("scene_override", {}).get(str(newq))      # 字幕・声で崩れやすい場面名の言い換え（例：碁→囲碁）
        if so:
            keep["scene"] = so
        questions.append({"q": newq, **keep, "go": go, "_go_voice": go_v, "src": {"episode": s["dir"].name, "q": oq}})
        order_note.append(f"{newq}問目＝{s['dir'].name} の元の{oq}問目 {Q['level']}「{Q['scene']}」")
        meta.append((s["dir"].name, oq, Q["scene"], newq))
    (folder / "answers.json").write_text(json.dumps({**ans_meta, "questions": answers}, ensure_ascii=False, indent=1), encoding="utf-8")

    # ---- 声・読み ----
    vo, readings, seen = {}, [], set()
    for s in srcs.values():
        for r in s["plan"]["readings"]:
            if r[0] not in {x[0] for x in readings}:
                readings.append(list(r))
    readings.sort(key=lambda r: -len(r[0]))
    for newq, p in enumerate(picks, 1):
        s = srcs[p["ep"]]
        oq = p["q"]
        ov = s["plan"].get("voice_override", {})
        card = ov.get(f"q{oq}_card")
        Qs = questions[newq - 1]
        if card is not None:       # 読みの上書きがある元の回は、番号だけ新しい番号に（ない回は ep_timeline の標準の文＋readings に任せる）
            m_ = re.search(r"(?:\d+問目|[ぁ-ん]+もんめ|だい、[ぁ-ん]+もん)(?:は)?、", card)      # 「つぎは、きゅうもんめ、…」のような前置きも番号ごと取る
            if not m_:
                raise SystemExit(f"{s['dir'].name} の q{oq}_card の読みが想定外：{card!r}")
            vo[f"q{newq}_card"] = f"{newq}問目、" + card[m_.end():]
        vo[f"q{newq}_go"] = Qs.pop("_go_voice")
        vo[f"q{newq}_ans0"] = ov.get(f"q{oq}_ans0", "こたえです。")
        for k in range(1, 4):
            if f"q{oq}_ans{k}" in ov:
                vo[f"q{newq}_ans{k}"] = CE.VOICE_PATCH.get(ov[f"q{oq}_ans{k}"], ov[f"q{oq}_ans{k}"])

    # ---- 時刻（オープニング → 問題×n（5問ごとに登録の呼びかけ・真ん中の問のあとにうんちく）→ エンディング） ----
    key = spec.get("unchiku")
    if not key and (folder / "plan.json").exists():      # 作り直し：前に選んだうんちくを引き継ぐ（pick_talk は outputs の plan.json を「使用済み」と数えるため、自分自身を避けて別の話になってしまう）
        prev = json.loads((folder / "plan.json").read_text(encoding="utf-8")).get("lines", {}).get("unchiku", [])
        key = next((c["key"] for c in CE.TALKS.get(season, []) if prev and any(l["text"] == c["lines"][1][4] for l in prev)), None)
    talk = CE.pick_talk(season, key)
    mid = n // 2
    q_start, cta_windows, unchiku = {}, [], None
    t = OPENING_END
    for q in range(1, n + 1):
        q_start[str(q)] = round(t, 2)
        t += CARD + SOLVE + ANSWER
        if q == mid:
            unchiku = [round(t, 2), round(t + UNCHIKU_LEN, 2)]
            t += UNCHIKU_LEN
        if q % CTA_EVERY == 0 and q < n:
            cta_windows.append([round(t, 2), round(t + CTA.LONG_SEC, 2)])
            t += CTA.LONG_SEC
    # 登録の呼びかけの窓を問の順に（真ん中の問がちょうど5の倍数のときは、うんちくのあとに呼びかけ）
    t = round(t, 2)
    title_end = 11.2          # 称号の発表（e1・e2）が終わって、終了画面が始まる秒（「90個」など長い数でも声が枠に収まる）
    ending = [t, round(t + title_end + ES_SEC, 1)]
    total = ending[1]
    c_at = round(q_start[str(mid)] + CARD + 12, 2)
    timeline = {"total": total, "opening": [0.0, OPENING_END], "rule": [OPENING_END, OPENING_END], "q_start": q_start, "unchiku": unchiku,
                "ending": ending, **TIMELINE_KEEP, "cta": cta_windows[0], "cta_more": cta_windows[1:]}

    season_kana = CE.SEASON_KANA[season]
    lines = {
        "opening": [{"id": "op", "at": 0.0, "text": f"{spec.get('label', season)}の間違い探し、全{n}問。", "face": "smile", "until": 3.9},
                    {"id": "op2", "at": 3.9, "text": f"やさしい問題から始まって、だんだん難しくなります。", "face": "wink", "until": 9.0}],
        "rule": [],
        "unchiku": [{"id": i_, "at": a, "text": tx, "face": f, "until": u} for i_, a, u, f, tx, _ in talk["lines"]],
    }
    vo["op"] = f"{season_kana}の、まちがいさがし、{n}問。"
    vo["op2"] = "やさしいもんだいから、はじまって、だんだん、むずかしくなります。"
    for i_, a, u, f, tx, v in talk["lines"]:
        vo[i_] = v
    # エンディング：称号の発表のあとすぐ終了画面。最後の登録の呼びかけ（スマホのYouTubeで『こよみ先生』と探して、登録してくださいね）
    e3t = "スマホのYouTubeで『こよみ先生』と探して、登録してくださいね。"
    e4t = "つぎの問題は、画面の左から。ぜんぶまとめて見るなら、右からどうぞ。"
    lines["ending"] = [
        {"id": "e1", "at": 0.0, "text": f"これで{n}問、おしまいです。", "face": "yay", "until": 3.6},
        {"id": "e2", "at": 3.6, "text": f"{3 * n}個の違い、いくつ見つかりましたか。今日の称号です。", "face": "smile", "until": title_end - 0.4},
        {"id": "e3", "at": title_end + 0.5, "text": e3t, "face": "smile", "until": title_end + 10.0},
        {"id": "e4", "at": title_end + 10.4, "text": e4t, "face": "wink", "until": title_end + ES_SEC - 0.3}]
    vo["e1"] = f"これで、{num_kana(n)}もん、おしまいです。"
    vo["e2"] = f"{ko_kana(3 * n)}の、ちがい、いくつみつかりましたか。きょうの、しょうごうです。"
    vo["e3"] = "スマホのユーチューブで、こよみせんせいとさがして、とうろくしてくださいね。"
    vo["e4"] = "つぎのもんだいは、がめんのひだりから。ぜんぶまとめてみるなら、みぎからどうぞ。"
    # 登録の呼びかけ（cta1 は最初の窓・ほかは動画の頭からの秒の extra）、中ほどのコメントのお願い
    lines["cta"] = [{"id": "cta1", "at": 0.2, "text": CTA.LONG[0], "face": "smile", "until": round(CTA.LONG_SEC - 0.2, 2)}]
    vo["cta1"] = CTA.LONG[1]
    lines["extra"] = [{"id": "c_comment", "at": c_at, "face": "smile", "until": c_at + 9.0,
                       "text": "半分まで来ました。見つかった数を、あとでコメントで教えてくださいね。"}]
    vo["c_comment"] = "はんぶんまで、きました。みつかったかずを、あとでコメントでおしえてくださいね。"
    for k, (a, b) in enumerate(cta_windows[1:], 2):
        lines["extra"].append({"id": f"cta{k}", "at": round(a + 0.2, 2), "face": "smile", "until": round(b - 0.2, 2), "text": CTA.LONG[0]})
        vo[f"cta{k}"] = CTA.LONG[1]

    vo.update(spec.get("voice_override", {}))      # 声が枠に収まらないセリフだけ、spec で言い換える（例：長い場面名の札）
    # ---- 画面・称号・サムネ・題 ----
    base = first["plan"]["screens"]
    top, mid2, low = n * 3, round(n * 3 * 0.75), round(n * 3 * 0.375)
    names = CE.ENDING_TITLES_BY[season][0]
    titles = [[f"{top}個", names[0][1]], [f"{mid2}〜{top - 1}個", names[1][1]], [f"{low}〜{mid2 - 1}個", names[2][1]], [f"0〜{low - 1}個", names[3][1]]]
    screens = {k: base[k] for k in ("owl_layout", "rule_overlay") if k in base}
    screens.update({"opening_title": f"{spec.get('label', season)}の間違い探し　全{n}問", "opening_sub": "やさしい問題から、だんだん難しくなります",
                    "unchiku_header": talk["header"], "unchiku_slides": talk["slides"], "ending_titles": titles,
                    "ending_note": CE.ENDING_TITLES_BY[season][1], "ending_next": "ほかの間違い探しも どうぞ",
                    "ending_style": "2026-12-01", "cta_style": CTA.STYLE, "show_total": n})
    tq = spec.get("thumb_q") or 1
    mins = round(total / 60)
    span = "約1時間" if 55 <= mins <= 65 else f"約{mins}分"
    titleA = f"【間違い探し】全{n}問 {span}｜高齢者の認知症予防"
    titleB = f"【間違い探し】{span}で認知症予防｜{season}の絵 全{n}問"
    if spec.get("title"):                    # 総集編など：タイトルを spec で指定
        titleA, titleB = spec["title"], spec.get("title_alt", titleB)
    plan = {
        "episode": folder.name, "season": season, "topics": [f"{season}の間違い探し"],
        "note": f"超長尺（全{n}問・約{mins}分）。公開済みの10問の回の絵を使い回し（画像APIなし）。元：{sorted(srcs)}。scripts/long_spot.py で作成。サムネは{'黄帯' if spec.get('band') == 'yellow' else '黒帯'}・左右同じ絵。",
        "combined": {"sources": sorted(srcs), "order": order_note},
        "youtube": {"title": titleA, "description_file": "description.md", "publish_plan": "未定（CEOが決める）", "title_alt": titleB},
        "screens": screens, "timeline": timeline, "lines": lines, "readings": readings, "voice_override": vo,
        "voice": first["plan"]["voice"], "questions": questions, "unchiku_source": talk["source"],
        "thumbnail": {"style": "band", "question": tq, "band": spec.get("band", "black"), "hook": spec.get("hook", [f"全{n}問", span]),
                      "std": "2026-11-30", "bottom_std": "間違いさがし"},
    }
    (folder / "plan.json").write_text(json.dumps(plan, ensure_ascii=False, indent=1), encoding="utf-8")

    # ---- 説明欄（チャプター：10問ごと。時刻は上のタイムラインから） ----
    blocks = [(b * 10 + 1, min(n, b * 10 + 10)) for b in range((n + 9) // 10)]
    ch = [(0.0, "オープニング")]
    for a, b in blocks:
        # 2026-12-17 お正月30問の監査G-6：中身に合わせる（上級の問が無ければ「上級」と書かない）
        lv = [Q["level"] for Q in questions[a - 1:b]]
        top_lv = max(lv, key=lambda x: ("やさしい", "初級", "中級", "上級").index(x))
        ch.append((q_start[str(a)], f"第{a}問〜第{b}問（やさしい→{top_lv}）"))
    ch.append((ending[0], "エンディング・今日の称号"))
    bad = [(x, y) for (x, _), (y, _) in zip(ch, ch[1:]) if y - x < 10]
    if bad:
        raise SystemExit(f"チャプターが10秒未満：{bad}")
    chapters = "\n".join(f"{fmt(a)} {b}" for a, b in ch)
    listing = "\n".join(f"{q}問目 {Q['scene']}（{Q['level']}）" for q, Q in enumerate(questions, 1))
    desc = f"""# {folder.name} YouTube 投稿用メタデータ

- 超長尺（全{n}問・約{mins}分＝{fmt(total)}）。公開済みの10問の回の絵を使い回し（画像APIは使わない）。公開日は予定表のとおり（アップロードは監査のあと）。季節は{season}。
- タイトルは問題数と長さを入れた。「認知症予防」はタイトルとサムネだけ（声・字幕・説明欄では効果を約束しない）。
- サムネは11/30の標準（{"黄帯" if spec.get("band")=="yellow" else "黒帯"}・左右同じ絵・下は「間違いさがし」）。終了画面は12/13確定のデザイン（登録の丸つき）。

## タイトル
```
{titleA}
```

## タイトル案B
```
{titleB}
```

## 説明欄
```
シニアの脳トレに、{season}の間違い探しを全{n}問。やさしい問題から難しい問題まで、10問ごとに1周します。
水彩のイラストを、こよみ先生といっしょにゆっくりどうぞ。1問ずつ90秒で、右の絵の違いを3つ探します。
高齢者のレクリエーションやデイサービスでも、みんなで楽しめます。ひと息つきたいときは、途中でやめても大丈夫です。

【あそびかた】
・全部で{n}問です。10問ごとに、やさしい問題から始まって、だんだん難しくなります。
・1問90秒で、右の絵の、左の絵との違いを3つ探してください。答えは、そのあとすぐに出ます。
・最後に、見つけた数で「今日の称号」をおくります。
・いくつ見つかったか、コメントで教えてくださいね。

【目次】
{chapters}

【投稿】
毎朝、新しい問題をお届けします

【クレジット】
音声：Fish Audio

#脳トレ #間違い探し #レクリエーション
```

## タグ（12個）
```
脳トレ, 間違い探し, 頭の体操, 間違い探し 高齢者, シニア 脳トレ, 高齢者 レクリエーション, デイサービス レクリエーション, 介護 レクリエーション, {season}の間違い探し, 長時間, 全{n}問, こよみ先生
```

## 今日の{n}問
{listing}
"""
    (folder / "description.md").write_text(desc, encoding="utf-8")
    write_used(folder.name, meta)
    print(f"作った：{folder}（全{n}問・{total:.1f}秒＝{fmt(total)}）\nタイトル（{len(titleA)}字）：{titleA}\n案B（{len(titleB)}字）：{titleB}")
    print("チャプター：\n" + chapters)
    print("登録の呼びかけ：" + " ".join(f"{fmt(a)}" for a, _ in cta_windows) + f"／うんちく {fmt(unchiku[0])}／終了画面 {fmt(total - ES_SEC)}")
    print("\n".join(order_note))


def sheets(folder, outdir, per=10):
    """元の絵（左）の一覧画像：10問ごとに1枚。全部の物が地面・床・棚に乗っているか、宙に浮いた物・絵の中の文字が無いかを目で確かめる。"""
    from PIL import Image, ImageDraw, ImageFont
    folder, outdir = Path(folder), Path(outdir)
    outdir.mkdir(parents=True, exist_ok=True)
    P = json.loads((folder / "plan.json").read_text(encoding="utf-8"))
    fp = WORK_ROOT / "fonts/package/900Black/NotoSansJP_900Black.ttf"
    qs = P["questions"]
    out = []
    for k in range(0, len(qs), per):
        blk = qs[k:k + per]
        tw, th = 480, 540
        sh = Image.new("RGB", (5 * tw, 2 * (th + 34)), "white")
        d = ImageDraw.Draw(sh)
        for i, Q in enumerate(blk):
            im = Image.open(folder / f"q{Q['q']}_a.png").convert("RGB").resize((tw, th), Image.LANCZOS)
            x, y = (i % 5) * tw, (i // 5) * (th + 34)
            sh.paste(im, (x, y + 34))
            d.text((x + 4, y + 2), f"第{Q['q']}問 {Q['level']} {Q['scene']}", fill=(0, 0, 0), font=ImageFont.truetype(str(fp), 24) if fp.exists() else None)
        p = outdir / f"sheet_{k // per + 1}.jpg"
        sh.save(p, quality=90)
        out.append(p)
    return out


def main(argv):
    if not argv or argv[0] in ("-h", "--help"):
        print(__doc__)
        return
    cmd, a = argv[0], argv[1:]
    opts, pos, i = {}, [], 0
    while i < len(a):
        if a[i].startswith("--"):
            opts[a[i][2:]] = a[i + 1]
            i += 2
        else:
            pos.append(a[i]); i += 1
    quota = tuple(int(x) for x in opts.get("quota", "2,3,3,2").split(","))
    n = int(opts.get("n", 30))
    season = opts.get("season", "冬")
    if cmd == "pool":
        P = [x for x in pool(season) if x["ok"] and not x["used"]]
        print(f"未使用で使える問 {len(P)}（目安外れの重み6以下 {sum(1 for x in P if x['pen'] <= 6)}）：" +
              " ".join(f"{lv}{sum(1 for x in P if x['level'] == lv and x['pen'] <= 6)}" for lv in LEVELS))
        return
    if cmd in ("pick", "make"):
        order = pick(n, season, quota, int(opts.get("per-ep", 3)), float(opts.get("max-pen", 8)), int(opts.get("seed", 1)))
        spec = {"n": n, "season": season, "picks": [{"ep": x["ep"], "q": x["q"]} for x in order],
                "band": opts.get("band", "black"), "thumb_q": int(opts.get("thumb-q", 1))}
        if "hook" in opts:
            spec["hook"] = opts["hook"].split(",")
        if "unchiku" in opts:
            spec["unchiku"] = opts["unchiku"]
        for k, x in enumerate(order, 1):
            log(f"{k:2d} {x['level']} {x['ep']} q{x['q']} {x['scene']}（重み{x['pen']}）" + " / ".join(d["label"] + f"[{d['type']}]" for d in x["diffs"]))
        if cmd == "pick":
            Path(opts.get("out", "spec.json")).write_text(json.dumps(spec, ensure_ascii=False, indent=1), encoding="utf-8")
            return
        build(pos[0], spec)
    elif cmd == "build":
        build(pos[0], json.loads(Path(pos[1]).read_text(encoding="utf-8")))
    elif cmd == "sheets":
        for p in sheets(pos[0], pos[1]):
            print(p)
    else:
        raise SystemExit(__doc__)


if __name__ == "__main__":
    main(sys.argv[1:])
