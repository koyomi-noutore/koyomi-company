"""台本の決まり（RULEBOOK の S 系）を自動で調べる。2026-12-04。Ichiroに出す前・声にする前に必ず通す。
使い方: python3 scripts/check_script.py docs/scripts_v15_new5.md          （全回）
        python3 scripts/check_script.py docs/scripts_v15_new5.md 17 18    （回を指定）
各回の「### 声の原稿」の ``` の中（なければその回の本文）を調べる。NG が1つでもあれば終了コード1。
目で見る決まり（発見を1つに絞る・起伏・直訳しない など）は、このあと RULEBOOK の目視の欄で確かめる。
"""
HOOK_MORA = 20   # 12-11：モナ・リザのフック「モナ・リザを有名にしたのは、泥棒です。」と同じ20拍まで

def hook_mora(t):
    import pyopenjtalk
    k = pyopenjtalk.g2p(t, kana=True)
    for ch in "、。？！ャュョァィゥェォ": k = k.replace(ch, "")
    return len(k)

import re, sys

CURRENCY = r"フラン(?!ス)|ポンド|ドル|ギルダー|クローネ|リラ|ユーロ|マルク|両(?!手|方|親|足|側|国)"
NUM = r"[0-9０-９〇一二三四五六七八九十百千万]"

def sections(doc):
    for m in re.finditer(r"^## (\d+)[ 　]+(.*?)\n(.*?)(?=^## |\Z)", doc, re.S | re.M):
        no, head, body = m.groups()
        v = re.search(r"### 声の原稿.*?```\n(.*?)```", body, re.S)
        text = v.group(1) if v else body
        title = re.search(r"《(.*?)》", head)
        yield no, (title.group(1) if title else ""), [l.strip() for l in text.split("\n") if l.strip()], body

def check(no, title, lines, body):
    ng, warn = [], []
    if not lines: return [f"{no}: 本文がない"], []
    s_all = "".join(lines); hook = lines[0]
    for i, l in enumerate(lines):
        tag = f"{no}-{i}「{l[:16]}」"
        for w, why in [("んです", "「〜のです」にする"), ("なんです", "「〜なのです」にする"), ("よね", "使わない"),
                       ("ほら", "使わない"), ("見れる", "ら抜き"), ("来れる", "ら抜き"), ("みたいな", "「〜のような」")]:
            if w in l and not (w == "んです" and re.search(r"[ぁ-ゖ・]んです", l) and "ん" in l[:l.find(w)] and False):
                if w == "んです" and re.search(r"(じん|りん|いん|けん|せん|てん|ぶん|しん|ほん|こうりん|ちん|もん)です", l): continue
                ng.append(f"{tag} に「{w}」（{why}）")
        if re.match(r"でも[、，]?", l) or "、でも、" in l: ng.append(f"{tag} 逆接の「でも」→「しかし」")
        if l.count("、") > 2: ng.append(f"{tag} 読点が{l.count('、')}個（1文に2個まで）")
        if re.search(CURRENCY, l) and re.search(NUM, l):
            nxt = lines[i + 1] if i + 1 < len(lines) else ""
            if "今のお金" not in l + nxt: ng.append(f"{tag} 昔のお金の額に「今のお金にして、およそ〇円」がない（同じ文か次の文）")
        for w in set(re.findall(r"[一-龥]{2,}", l)):
            if l.count(w) >= 2 and not re.fullmatch(NUM + "+", w): warn.append(f"{tag} 「{w}」が1文に2回")
    years = re.findall(r"(?:[0-9]{4}|千[〇一二三四五六七八九百十]+)年(?!間|後|前|代|ほど|以上)", s_all)
    if len(years) > 1: ng.append(f"{no}: 西暦が{len(years)}回（{'・'.join(years)}）。2回目からは「〇年後」")
    if title:
        plain = re.sub(r"[・　 ]", "", title)
        if plain not in re.sub(r"[・、　 ]", "", s_all) and not re.search(r"それが.*?です。?$", lines[-1]):
            ng.append(f"{no}: 作品名《{title}》を声で言っていない")
    if len(s_all) > 480: ng.append(f"{no}: 声の原稿が{len(s_all)}字（約450字・80秒まで）")
    hm = hook_mora(hook)
    if hm > HOOK_MORA: ng.append(f"{no}: フックが{hm}拍（{HOOK_MORA}拍まで。フックの曲はモナ・リザと同じ3.25秒で、声は3.05秒までしか入らない）")
    if "### 声の原稿" in body and "発見" not in body: warn.append(f"{no}: 「視聴者が持ち帰る発見」が書かれていない")
    return ng, warn

if __name__ == "__main__":
    doc = open(sys.argv[1], encoding="utf-8").read(); want = set(sys.argv[2:]); bad = 0
    for no, title, lines, body in sections(doc):
        if want and no not in want: continue
        if not want and "### 声の原稿" not in body and not lines: continue
        ng, warn = check(no, title, lines, body)
        print(f"{no} {title}: {'OK' if not ng else 'NG ' + str(len(ng)) + '件'}" + (f"（注意{len(warn)}）" if warn else ""))
        for x in ng: print("  NG", x)
        for x in warn: print("  注意", x)
        bad += bool(ng)
    sys.exit(1 if bad else 0)
