"""完成物の数値チェックと、目で見る確認用の一覧画像（社則7章：画像を見るのは1枚にまとめて1回）。
結果は <回>/check.json に書き、問題があれば一覧にして返す。"""
import json
import re
import subprocess
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

import ep_timeline as T
from episode_plan import plan

LEVEL_RANGE = {"やさしい": (6.0, 8.0), "初級": (5.0, 6.0), "中級": (4.0, 5.0), "上級": (3.0, 4.0)}   # concept.md「難易度の引き下げ（2026-11-18）」：画面幅に対する%（2026-11-18 CEO確認）
TOL_UP = 1.5   # 大きすぎる側（易しくなる向き）は広めに許す：監査は2回とも軽微扱い（第8回 2026-11-18）。難易度を下げる方針（2026-11-18）にも沿う
TOL = 0.3   # 難易度表の「約」の幅（ポイント）。第5問の宝珠 2.07%・第3問の石 1.83% を「約」として扱った（事業部長判断 2026-11-06、監査で確認）


def probe(path):
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration:stream=codec_type,width,height,r_frame_rate",
                        "-of", "json", str(path)], capture_output=True, text=True, check=True)
    return json.loads(r.stdout)


MIN_CENTER_DIST_PCT = 30  # 絵の幅に対する、違いの中心どうしの最小距離（%）
MIN_GAP_PCT = 10          # 違いの範囲どうしの最小のすき間（%）


_EASY = ("増える", "なくなる", "形", "色", "大きさ", "一部欠け")   # 色ははっきり違う色だけ（監査で確かめる）
LEVEL_TYPES = {"やさしい": _EASY, "初級": _EASY + ("向き", "入れ替え"), "中級": _EASY + ("向き", "入れ替え", "模様", "数"),
               "上級": _EASY + ("向き", "入れ替え", "模様", "数")}
DIFF_TYPES = ("増える", "なくなる", "色", "形", "向き", "模様", "大きさ", "数", "一部欠け", "入れ替え")


UPPER_MAX = 4.0   # 上級（第5問）の大きさの上限（2026-11-25 CEO決定。目安 3.0〜4.0% の上を超えたら止める）
MIN_BOX_CHANGE_PCT = 4.0   # 答えの範囲の中で変わった画素の割合の下限（合格した回の最小は約6%、見えなかった薪2.7%・つらら1.9%）


_ATTR = ("向き", "色", "形", "数", "模様", "大きさ", "柄", "中", "上", "下", "横", "前", "後ろ", "うしろ", "奥", "手前", "左", "右", "端", "先", "底", "内側", "外側", "まわり", "そば", "場所", "位置", "しま", "しま模様", "水玉", "長さ", "高さ", "太さ", "量", "本数", "枚数", "個数", "絵", "線", "すじ", "口", "ふち", "縁", "先っぽ", "束", "腕", "山", "端っこ", "かけら", "管", "パイプ", "ふた", "取っ手")   # 2026-11-26 監査 W10-4-1「毛布のしまの場所」                 # 「〜の向き」のように、物ではなく性質を指す語
_ALIAS = {"ざる": "かご", "籠": "かご", "バスケット": "かご", "竹かご": "かご", "ガラスびん": "びん", "ガラス瓶": "びん", "瓶": "びん", "小びん": "びん", "空きびん": "びん", "長ぐつ": "長靴", "ながぐつ": "長靴", "カップ": "コップ", "おわん": "わん", "お椀": "わん", "椀": "わん", "お茶わん": "茶わん",
          "どんぐり": "どんぐり", "かご": "かご", "籠": "かご", "ひしゃく": "ひしゃく", "柄杓": "ひしゃく",
          "手袋": "手ぶくろ", "てぶくろ": "手ぶくろ", "ミトン": "手ぶくろ", "湯呑み": "湯のみ", "湯飲み": "湯のみ", "桶": "おけ", "提灯": "ちょうちん",
          "徳利": "とっくり", "お猪口": "おちょこ", "草履": "ぞうり", "下駄": "げた", "鉢植え": "植木鉢", "盆栽": "植木鉢", "鉢": "植木鉢", "長靴": "長靴", "葉っぱ": "葉", "帽": "帽子", "ぼうし": "帽子", "毛糸の帽": "帽子", "ニット帽": "帽子", "ポット": "やかん", "鉄びん": "やかん", "ランタン": "ランプ", "しいたけ": "きのこ", "ひざ掛け": "ひざかけ", "椅子": "いす", "イス": "いす", "座椅子": "いす", "折りたたみ椅子": "いす", "木のいす": "いす", "膝掛け": "ひざかけ", "扉": "ドア", "とびら": "ドア", "荷物": "小包", "包み": "小包", "つつみ": "小包", "小づつみ": "小包", "郵便小包": "小包", "しめじ": "きのこ", "まつたけ": "きのこ", "はこ": "箱", "木箱": "箱", "かざり箱": "箱", "ケトル": "やかん", "はち": "植木鉢", "木のはち": "植木鉢", "留めひも": "ひも", "ティーポット": "やかん", "急須": "やかん", "ブーツ": "長靴", "割烹着": "エプロン", "前掛け": "エプロン", "お皿": "皿", "おさら": "皿", "小皿": "皿", "あかり": "光", "明かり": "光", "腰かけ": "いす", "腰掛け": "いす", "丸椅子": "いす", "丸いす": "いす", "すずめ": "小鳥", "スズメ": "小鳥", "キルト": "布団", "ふとん": "布団", "掛け布団": "布団", "壺": "つぼ", "壷": "つぼ", "ツボ": "つぼ"}   # 2026-12-18 再審査1：言いかえで照合を通っていた（ブーツ＝長靴、割烹着＝エプロン、皿＝お皿）。2026-12-19 xm_02 監査：光＝あかり、丸椅子＝腰かけ、すずめ＝小鳥、キルト＝布団   # 表記ゆれを同じ物として数える（2026-11-26）


def _object_of(label):
    """違いの label（例「小さい雪だるまのマフラーが緑」）から物の名前（「マフラー」）を取り出す。
    「クーラーボックスの向き」のように取り出した語が性質（向き・色…）なら、その前の物の名前を使う。表記ゆれは _ALIAS で同じ物にする。"""
    label = re.sub(r"^(右|左|上|下|奥|手前|真ん中|まんなか)(の|に)", "", str(label))   # 2026-12-21 1/3総集編 S-2：「右にきのこ」を物の名前と読み違えた
    head = str(label).split("が")[0]   # 「は」では区切らない（はさみ・はこ・はち が空になり照らし合わせから漏れた。2026-12-18 監査）
    parts = [x.strip() for x in head.split("の") if x.strip()]
    obj = parts[-1] if parts else ""
    while obj in _ATTR and len(parts) >= 2:     # 「かごの中」「机の上」のように位置・性質の語なら、その前の物の名前に
        parts = parts[:-1]
        obj = parts[-1]
    if len(obj) == 1 and len(parts) >= 2 and "\u3041" <= obj <= "\u30ff":   # 「湯のみ」→「み」にしない（かな1字なら前とつなぐ。「カップの花」の花はそのまま）
        obj = parts[-2] + "の" + obj
    return _ALIAS.get(obj, obj)


def _objects_of(label):
    """違いに出てくる物の名前の集まり。「器がみかんに」のような入れ替えは、変わった先（みかん）も数える（2026-11-26 監査 W10-3-2）。"""
    lab = str(label)
    objs = {_object_of(lab)}
    m = re.search(r"が(.+?)(?:に|へ)(?:なる|なった|変わる|かわる)?$", lab)
    if m:
        objs.add(_object_of(m.group(1)))
    PAT = re.compile(r"(模様|もよう|柄|水玉|しま|チェック|格子)$")
    if "が" not in lab and "に" in lab:            # 「手すりに雪だるま」「窓辺に湯のみ」（増えた物）
        head, tail = lab.rsplit("に", 1)
        if PAT.search(tail):                       # 「座布団に波模様」：物は座布団（模様は物ではない。2026-12-01 監査の誤検知）
            objs = {_object_of(head)}
        else:
            objs.add(_object_of(tail))
    head_ = re.sub(r"^(右|左|上|下|奥|手前|真ん中|まんなか)(の|に)", "", lab).split("が")[0]      # 2026-12-21 S-2：「小鳥のしっぽ」「植木の赤い実」は持ち主の物（小鳥・植木）も数える
    objs |= {_object_of(x) for x in head_.split("の")[:-1] if len(x.strip()) >= 2}
    objs |= {k for k, v in _ALIAS.items() for o in list(objs) if v == o}   # 表記ゆれの別の書き方も持つ（ティーカップ／カップ＝コップ。2026-11-26 監査 W10-2-3）
    return {o for o in objs if o}


def _line_label(line):
    """字幕の文（例「女の人の、服が、緑になりました。」）を label の形（「女の人の服が緑」）にする。"""
    t = re.sub(r"[、。！？\s]", "", str(line or ""))
    t = re.sub(r"(に|く)?(なりました|ました|ています|ます|た)$", "", t)
    for a in ("右の", "左の", "上の", "下の", "奥の", "手前の", "真ん中の", "まんなかの"):
        t = t.replace(a, "")
    return t


def _same_obj(a, b):
    """同じ物か。表記の一方がもう一方を含む（植木／植木鉢、みかん／みかん箱）なら同じ物と数える（2026-11-26 監査 W10-3-1）。"""
    if a == b:
        return True
    short, long_ = sorted((a, b), key=len)
    if len(short) < 2 or short not in long_:
        return False
    if re.fullmatch(r"[ぁ-ん]{1,3}", short):   # 「まり」と「かたまり」、「うさぎ」と「雪うさぎ」のような、ひらがなの短い語の含み合いは別の物（2026-11-29）
        return False
    if (short, long_) in _NOT_SAME:   # 含んでいても別の物（2026-12-20 12/24 クリスマス30問：パン／フライパン）
        return False
    return long_.startswith(short) or long_.endswith(short)


_NOT_SAME = {("パン", "フライパン"), ("パン", "ジーパン"), ("かさ", "かさぶた")}


def repeat_problems():
    """同じ物・同じ変化は1回の動画の中で1度まで（2026-11-25 CEO決定）。plan.json の diffs の label で調べる。"""
    from episode_plan import plan as _plan
    seen_label, seen_obj, out = {}, {}, []
    for Q in _plan()["questions"]:
        for d in Q.get("diffs", []):
            lab = str(d.get("label", "")).strip()
            if not lab:
                continue
            objs = _objects_of(lab) | _objects_of(_line_label(d.get("line", "")))   # 字幕の物の名でも比べる（label の言い換えで通り抜けない。2026-11-30 第45回監査）
            key = (Q["q"], d["id"])
            hit = next(((o, seen_obj[s_]) for o in objs for s_ in seen_obj if _same_obj(o, s_)), None)
            if lab in seen_label:
                q0, i0 = seen_label[lab]
                out.append(f"第{Q['q']}問 違い{d['id']}：同じ変化「{lab}」が第{q0}問 違い{i0}にもある（1回の動画で1度まで。2026-11-25 CEO決定）")
            elif hit:
                obj, (q0, i0, lab0) = hit
                out.append(f"第{Q['q']}問 違い{d['id']}：同じ物「{obj}」が第{q0}問 違い{i0}（{lab0}）にもある（1回の動画で1度まで。2026-11-25 CEO決定）")
            seen_label.setdefault(lab, key)
            for obj in objs:
                seen_obj.setdefault(obj, (Q["q"], d["id"], lab))
    return out


_COLORS = ("水色", "ピンク", "オレンジ", "赤", "青", "黄", "緑", "白", "黒", "紫", "茶", "金", "銀", "灰")


def _change_of(label):
    """違いの変化の種類（言い方が違っても同じ変化なら同じ値。組Fの「ゆずが2つ浮かぶ」と第5回「ゆずが3つ」、組Hの「小さな雪だるまが増える」と「手すりに雪だるま」）。"""
    lab = str(label)
    tail = lab.split("が", 1)[1] if "が" in lab else lab
    m = re.search(r"([^にがの]*?)(模様|もよう|柄|水玉|しま|チェック|格子)(に|が)?$", tail)
    if m:   # 「座布団に波模様」「上着がしま模様」＝模様の変化。色と同じく、模様の種類がちがえば別の変化（2026-12-01）
        k = (m.group(1) + m.group(2)).replace("模様", "").replace("もよう", "").replace("柄", "")
        k = {"縞": "しま", "しましま": "しま", "水玉": "水玉", "": "?"}.get(k, k)
        return "模様:" + k
    if re.search(r"ない|いない|なくな|減|へる|へっ|消え|片方", tail):
        return "なくなる"
    if re.search(r"増え|ふえ|浮か|[0-9０-９一二三四五]+(つ|個|本|枚|匹|羽|輪)", tail) or ("が" not in lab and "に" in lab):
        return "増える"
    if re.search(r"向き|反対|逆", tail):
        return "向き"
    for c in _COLORS:
        if c in tail:
            return "色:" + c
    t2 = re.sub(r"(の形|形|かたち)$", "", tail)            # 「丸い」と「丸い形」は同じ変化（2026-11-30 第42回監査）
    t2 = re.sub(r"(になる|になった|になって|に|い|く|な)$", "", t2)
    return t2 or tail


def index_problems(out):
    """差し替えた違い（swaps.json）が、過去の回（knowledge/episode-index.md）と同じ物・同じ変化になっていないか（2026-11-26 CEO指示）。
    物が同じでも変化がちがえば重ならないと数える（組A〜Eの見方）。今の回と、元にした2回の行は比べない。"""
    sw = out / "swaps.json"
    idx = Path(__file__).resolve().parent.parent / "knowledge/episode-index.md"
    if not idx.exists():
        return []
    from episode_plan import plan as _plan
    if sw.exists():
        try:
            swaps = json.loads(sw.read_text(encoding="utf-8"))
        except Exception:
            return []
        swaps = swaps if isinstance(swaps, list) else swaps.get("swaps", [])
    elif not _plan().get("combined"):
        # 新しく描く回（2026-11-29 監査 第43回）：全部の違いを過去の回と比べる
        swaps = [{"q": Q["q"], "id": d["id"], "label": d.get("label", "")} for Q in _plan()["questions"] for d in Q.get("diffs", [])]
    else:
        return []
    src = [Path(x).name for x in (_plan().get("combined") or {}).get("sources", [])]
    past = []
    for line in idx.read_text(encoding="utf-8").splitlines():
        if not line.startswith("| ") or out.name in line or any(n and n in line for n in src):
            continue
        cells = line.split("|")
        if len(cells) < 5:
            continue
        for lab in re.findall(r"（([^（）]+)）", cells[4]):
            past += [(x.strip(), cells[1].strip()) for x in lab.split("・") if x.strip()]
    # まだ公開していない回（特別回など）も outputs/*/plan.json から照らす（2026-12-18 監査：
    # 年忘れ・お正月・12/24 との重なりが ep_check で見えず、12/25 で6問不合格）。
    # 束ねた回（combined）は元の回で数えるので飛ばす。自分・元にした回・自分を元にする回も飛ばす。
    for pj in sorted((idx.parent.parent / "outputs").glob("*/plan.json")):
        d = pj.parent.name
        if d == out.name or d in src:
            continue
        try:
            p = json.loads(pj.read_text(encoding="utf-8"))
        except Exception:
            continue
        if p.get("combined"):
            continue
        for Q in p.get("questions", []):
            for dd in Q.get("diffs", []):
                if dd.get("label"):
                    past.append((str(dd["label"]).strip(), f"{d} 第{Q.get('q')}問"))
    out_ = []
    for w in swaps:
        lab = str(w.get("label", ""))
        objs, ch = _objects_of(lab), _change_of(lab)
        for plab, where in past:
            if (_objects_of(plab) & objs or any(_same_obj(a, b) for a in objs for b in _objects_of(plab))) and _change_of(plab) == ch:
                out_.append(f"第{w.get('q')}問 違い{w.get('id')}：差し替えた「{lab}」が過去の回（{where}「{plab}」）と同じ物・同じ変化（2026-11-26 CEO指示）")
                break
    return out_


def subtitle_problems(out):
    """字幕の区切りで「？。」「！。」などが出ないか（2026-11-26 CEO指示：これから作る分に出さない）。
    timeline.json の各セリフの字幕を、動画と同じ ep_video.chunks で切って調べる。"""
    tj = out / "timeline.json"
    if not tj.exists():
        return []
    import ep_video as _V
    bad = []
    for l in json.loads(tj.read_text(encoding="utf-8")).get("lines", []):
        sub = str(l.get("subtitle", ""))
        if not sub or str(l.get("id", "")).endswith("_card"):
            continue
        for c in _V.chunks(sub):
            if re.search(r"[？！?!][。、]|。。|、。|。、", c):
                bad.append(f"字幕 {l.get('id')}：「{c}」に句読点の重なり（「？。」など。2026-11-26 CEO指示）")
    return bad


def numeric(out_dir, work):
    out, work = Path(out_dir), Path(work)
    problems, info = [], {}
    blocking = []   # 2026-11-25 CEO決定：これが1つでもあれば check で止める（make_episode が終了コード1）
    ans = json.loads((out / "answers.json").read_text(encoding="utf-8"))
    for Q in ans["questions"]:
        lo, hi = LEVEL_RANGE[Q["level"]]
        if len(Q["answers"]) != 3:
            problems.append(f"第{Q['q']}問：違いが3つではない")
        if Q["outside_box_max_distance_px"] > 24:
            problems.append(f"第{Q['q']}問：範囲の外に差（範囲から{Q['outside_box_max_distance_px']}px）")
        # 違いどうしの散らばり（2026-11-06 CEO指示）：中心どうしの距離が絵の幅の30%以上、かつ範囲どうしが重ならず離れていること
        cx0, cy0, cx1, cy1 = Q["content_px"]
        cw = cx1 - cx0
        boxes = [(a["id"], a["box_px"]) for a in Q["answers"]]
        for i in range(len(boxes)):
            for j in range(i + 1, len(boxes)):
                (ia, A), (ib, B) = boxes[i], boxes[j]
                ca = ((A[0] + A[2]) / 2, (A[1] + A[3]) / 2)
                cb = ((B[0] + B[2]) / 2, (B[1] + B[3]) / 2)
                dist = ((ca[0] - cb[0]) ** 2 + (ca[1] - cb[1]) ** 2) ** 0.5 / cw * 100
                gap_x = max(B[0] - A[2], A[0] - B[2], 0)
                gap_y = max(B[1] - A[3], A[1] - B[3], 0)
                gap = max(gap_x, gap_y) / cw * 100
                if dist < MIN_CENTER_DIST_PCT or gap < MIN_GAP_PCT:
                    problems.append(f"第{Q['q']}問 違い{ia}と{ib}：近すぎる（中心の距離 {dist:.0f}%・すき間 {gap:.0f}%。目安は中心{MIN_CENTER_DIST_PCT}%以上・すき間{MIN_GAP_PCT}%以上）")
        # 違いが絵で見えるか（2026-11-26 監査 W10-2-1 つらら・W10-5-1 薪）：答えの範囲の中で左右が変わった画素が少なすぎたら止める
        try:
            import numpy as _np
            _a = _np.asarray(Image.open(out / f"q{Q['q']}_a.png").convert("RGB")).astype(int)
            _b = _np.asarray(Image.open(out / f"q{Q['q']}_b.png").convert("RGB")).astype(int)
            _m = _np.abs(_a - _b).max(axis=2) > 25
            for a in Q["answers"]:
                x0, y0, x1, y1 = a["box_px"]
                share = _m[y0:y1, x0:x1].mean() * 100 if (x1 > x0 and y1 > y0) else 0
                if share < MIN_BOX_CHANGE_PCT:
                    blocking.append(f"第{Q['q']}問 違い{a['id']}：答えの範囲の中で変わった所が {share:.1f}%しかない（{MIN_BOX_CHANGE_PCT}%未満。絵で違いが見えない／答えと絵が合わない恐れ）")
        except FileNotFoundError:
            pass
        for a in Q["answers"]:
            p = a["object_screen_width_pct"]
            if Q["level"] == "上級" and p > UPPER_MAX:   # 2026-11-25 CEO決定：上級は4.0%以下。超えたら止める
                blocking.append(f"第{Q['q']}問 違い{a['id']}：上級なのに大きさ {p}%（上級は{UPPER_MAX}%以下。2026-11-25 CEO決定）")
            if not (lo - TOL <= p <= hi + TOL_UP):
                problems.append(f"第{Q['q']}問 違い{a['id']}：大きさ {p}% が{Q['level']}の目安 {lo}〜{hi}% の外")
            if not a["in_safe_y"]:
                problems.append(f"第{Q['q']}問 違い{a['id']}：上の帯か字幕の場所にかかる")
            if a["type"] not in LEVEL_TYPES[Q["level"]]:   # 難易度ごとに使える違いの種類（concept.md 2026-11-18 の表）
                problems.append(f"第{Q['q']}問 違い{a['id']}：{Q['level']}では使わない種類「{a['type']}」")
        # 足す・入れ替える違いには context（この場所に、この置かれ方で普通あるか）を書く（concept.md「第10回からの改善」）
        from episode_plan import plan as _plan
        _pq = {x["q"]: x for x in _plan()["questions"]}[Q["q"]]
        for dd in _pq.get("diffs", []):
            if dd["type"] in ("増える", "入れ替え") and not str(dd.get("context", "")).strip():
                problems.append(f"第{Q['q']}問 違い{dd['id']}：{dd['type']}なのに context（置かれ方）が空")
        # 違いの種類を混ぜる（2026-11-15 最低品質4）：「増える・なくなる」は1問に1つまで。type は決まった種類から
        types = [a["type"] for a in Q["answers"]]
        bad = [t for t in types if t not in DIFF_TYPES]
        if bad:
            problems.append(f"第{Q['q']}問：違いの type が決まりの種類にない {bad}（{'・'.join(DIFF_TYPES)}）")
        if sum(t in ("増える", "なくなる") for t in types) > 1:
            problems.append(f"第{Q['q']}問：「増える・なくなる」が{sum(t in ('増える', 'なくなる') for t in types)}つ（1つまで）")
    blocking += repeat_problems()
    blocking += index_problems(out)
    blocking += subtitle_problems(out)
    try:   # 2026-12-01 CEO【厳守・違いの種類のかたより】（scripts/diff_types.py）
        import diff_types as _DT
        _pj = Path(out) / "plan.json"
        if _pj.exists():
            blocking += ["違いの種類：" + x for x in _DT.problems(_DT.load(_pj), strict=True)[0]]
    except ImportError:
        pass
    import picture_natural_check as _NC   # 2026-11-29 CEO緊急：白い面に物が並ぶ・左右対称の絵は止める（数値の一次チェック。最後は目で見る）
    _ok = set()
    if (out / "natural_ok.json").exists():   # 品質監査が目で見て自然と判定した絵（preflight と同じ扱い。2026-12-01）
        _ok = set(json.loads((out / "natural_ok.json").read_text(encoding="utf-8")).get("files", []))
    for qa in sorted(out.glob("q*_a.png")):
        pr = _NC.image_problems(qa)
        (problems if qa.name in _ok else blocking).extend((["（監査が目で自然と判定済み）"] if qa.name in _ok and pr else []) + pr)
    vj = work / "voice" / "voice.json"
    import ep_timeline as T
    problems += [f"読み・間：{p}" for p in T.readings_check(out / "readings_check.md")]
    import add_cta as _AC   # 2026-12-13 CEO決定：5問目の答えのあとに登録の呼びかけ（timeline.cta・scripts/add_cta.py）
    _pl = json.loads((Path(out) / "plan.json").read_text(encoding="utf-8"))
    if not _AC.done(_pl):
        problems.append("登録の呼びかけ（timeline.cta）が無い（2026-12-13 CEO決定。make_episode の voice が scripts/add_cta.py で入れる。preflight の upload が止める）")
    elif abs(T.CTA[0] - _AC.cta_start(_pl["timeline"])) > 0.05:   # 5問目（または最後の問）の出題はずらしていないので、そのまま計算できる
        problems.append(f"登録の呼びかけ {T.CTA} が5問目の答えの直後でない（2026-12-13 CEO決定）")
    if vj.exists():
        import ep_voice as V
        res = json.loads(vj.read_text(encoding="utf-8"))
        over = [v["id"] for v in res if not v["fits"]]
        if over:
            blocking.append(f"声が枠に収まらない：{over}")      # 2026-12-20 CEO：blocking（check で止める）
        blocking += [f"間が0.4秒未満：{g}" for g in V.gap_problems(res)]
    else:
        problems.append("声がまだない")
    vid = out / "video.mp4"
    if vid.exists():
        pr = probe(vid)
        v = next(s for s in pr["streams"] if s["codec_type"] == "video")
        info["video"] = {"duration": float(pr["format"]["duration"]), "size": [v["width"], v["height"]], "fps": v["r_frame_rate"]}
        if [v["width"], v["height"]] != [1920, 1080] or abs(float(pr["format"]["duration"]) - T.TOTAL) > 0.5:
            problems.append(f"動画の大きさか長さが違う：{info['video']}")
    else:
        problems.append("動画がまだない")
    th = out / "thumbnail.jpg"
    if th.exists():
        im = Image.open(th)
        info["thumbnail"] = {"size": list(im.size), "bytes": th.stat().st_size}
        if im.size != (1280, 720) or th.stat().st_size >= 2_000_000:
            problems.append(f"サムネの大きさか容量が違う：{info['thumbnail']}")
    else:
        problems.append("サムネがまだない")
    problems = blocking + problems
    res = {"problems": problems, "blocking": blocking, "info": info}
    (out / "check.json").write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    return res


def contact_sheet(out_dir, work, path, fontp=None):
    """主な場面を1枚にまとめる：オープニング・各問の答え合わせの最後・うんちく・エンディング・サムネ。"""
    out, work = Path(out_dir), Path(work)
    times = [("オープニング", 8)] + [(f"第{q}問 答え", s + T.CARD + T.SOLVE + T.ANSWER - 0.5) for q, s in T.Q_START.items()]
    times += [("うんちく", T.UNCHIKU[0] + 20), ("エンディング", T.ENDING[0] + 10)]
    if T.CTA:
        times.append(("登録の呼びかけ", T.CTA[0] + 4))
    times += [(f"登録の呼びかけ{k}", a + 4) for k, (a, b) in enumerate(T.CTAS, 2)]
    tiles = []
    for label, t in times:
        f = work / f"sheet_{t:.1f}.png"
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", str(t), "-i", str(out / "video.mp4"), "-frames:v", "1",
                        "-vf", "scale=640:360", str(f)], check=True)
        tiles.append((label, Image.open(f).convert("RGB")))
    if (out / "thumbnail.jpg").exists():
        tiles.append(("サムネ", Image.open(out / "thumbnail.jpg").convert("RGB").resize((640, 360))))
    cols = 3
    rows = (len(tiles) + cols - 1) // cols
    sheet = Image.new("RGB", (cols * 650, rows * 390), (255, 255, 255))
    d = ImageDraw.Draw(sheet)
    for k, (label, im) in enumerate(tiles):
        x, y = (k % cols) * 650, (k // cols) * 390
        sheet.paste(im, (x, y + 25))
        d.text((x + 4, y + 2), label, fill=(0, 0, 0), font=ImageFont.truetype(str(fontp), 20) if fontp else None)
    sheet.save(path)
    return path


def zoom_sheet(out_dir, path, cols=3):
    """消し残りの拡大チェック（2026-11-14 CEO指摘・audit チェックリスト）：違いごとに、範囲のまわりを画面の大きさに縮めてから3倍にし、
    左（元の絵）・右（違いのある絵）を並べた一覧を作る。ひも・尾・輪郭の切れ端・影が残っていないかを見る。"""
    import json
    from PIL import Image, ImageDraw
    out = Path(out_dir)
    ans = json.loads((out / "answers.json").read_text(encoding="utf-8"))
    tiles = []
    for Q in ans["questions"]:
        cx0, cy0, cx1, cy1 = Q["content_px"]; s = 960 / (cx1 - cx0)
        ims = {k: Image.open(out / f"q{Q['q']}_{k}.png").convert("RGB").crop((cx0, cy0, cx1, cy1)).resize((960, 1080), Image.LANCZOS) for k in "ab"}
        for a in Q["answers"]:
            x0, y0, x1, y1 = a["box_screen"]; m = 14
            r = (max(0, x0 - m), max(0, y0 - m), min(960, x1 + m), min(1080, y1 + m))
            k = 3 if max(r[2] - r[0], r[3] - r[1]) * 3 <= 330 else 330 / max(r[2] - r[0], r[3] - r[1])
            pair = [ims[x].crop(r).resize((int((r[2] - r[0]) * k), int((r[3] - r[1]) * k)), Image.LANCZOS) for x in "ab"]
            t = Image.new("RGB", (pair[0].width * 2 + 8, pair[0].height + 26), "white")
            t.paste(pair[0], (0, 26)); t.paste(pair[1], (pair[0].width + 8, 26))
            ImageDraw.Draw(t).text((4, 4), f"Q{Q['q']}-{a['id']} {a['type']} {a['label']}", fill=(200, 0, 0))
            tiles.append(t)
    W = max(t.width for t in tiles) + 10; H = max(t.height for t in tiles) + 10
    sheet = Image.new("RGB", (W * cols, H * ((len(tiles) + cols - 1) // cols)), (230, 230, 230))
    for i, t in enumerate(tiles):
        sheet.paste(t, ((i % cols) * W, (i // cols) * H))
    sheet.save(path)
    return path


def short_safe(ep, work, n=1):
    """ショートの画面の作りの判定（shorts.md「ショートの画面の作り（2026-11-18 夜 改訂）」）。
    文字・こよみ先生が左右36px・上120pxにかからないこと、絵が左右中央にあることを確かめ、
    実機の画面を重ねた確認画像 <回>/short*/phone_question.png・phone_end.png と、お手本と並べた compare_competitor1.png を作る。"""
    import ep_short as S
    S.use(n)
    S.setup(ep, work, S.CTX.get("font") or str(next(Path(work).glob("fontpkg/package/*/*.ttf"))))
    return S.safe_check(ep, work)
