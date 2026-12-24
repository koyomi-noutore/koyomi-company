"""長尺の台本（docs/long_scripts/L*.md）の【語り】を機械で調べる。2026-12-25。
調べること（STYLE.md の A・B）：1文60字まで／読点2つまで／「んです」「よね」「ほら」・文頭の「でも」なし／です・ます調の文末／
語りの字数（5,000〜6,500字）。主語の候補チェック：「は・が・も・こそ」が1つもない文を「要確認」として並べる（呼びかけ・日付の文は人が判断）。
使い方：python3 scripts/check_long.py docs/long_scripts/L01_monalisa.md [...]   NG があれば終了コード1
"""
import re, sys

END_OK = re.compile(r"(です|ます|でした|ました|ません|ましょう|でしょう|ください|ませんでした|のです|のでしょうか|ですか|ますか|でしょうか)[。？！」]*$")

def sentences(path):
    mode = None
    for i, ln in enumerate(open(path, encoding="utf-8"), 1):
        if ln.startswith("【語り】"): mode = 1; continue
        if ln.startswith("## ") or ln.startswith("【映像】"): mode = None
        if mode and ln.strip():
            t = re.sub(r"「[^」]*」", lambda m: m[0].replace("。", "\0"), ln.strip())   # かぎかっこの中の「。」では切らない
            for s in re.findall(r"[^。？！]+[。？！]?」?", t):
                if s.strip(): yield i, s.strip().replace("\0", "。")

def check(path):
    ng, warn, total = [], [], 0
    for i, s in sentences(path):
        total += len(s)
        if len(s) > 60: ng.append((i, f"60字超え（{len(s)}字）", s))
        if s.count("、") > 2: ng.append((i, f"読点{s.count('、')}個", s))
        if re.search(r"(?<![さ])んです|よね|ほら", s) or s.startswith("でも"): ng.append((i, "禁止の言い方", s))
        if not END_OK.search(s.rstrip("」")) and not s.endswith("」"): ng.append((i, "です・ます調でない文末", s))
        if not re.search(r"[はがも]|こそ", re.sub(r"「[^」]*」", "", s)): warn.append((i, "主語の候補なし（要確認）", s))
    print(f"== {path}：語り {total:,}字", "（範囲外）" if not 5000 <= total <= 6500 else "")
    if not 5000 <= total <= 6500: ng.append((0, f"字数 {total}", ""))
    for i, k, s in ng: print(f"  NG  {i:>4}行 {k}：{s}")
    for i, k, s in warn: print(f"  注意 {i:>4}行 {k}：{s}")
    return len(ng)

if __name__ == "__main__":
    bad = sum(check(p) for p in sys.argv[1:])
    print("NG 合計", bad); sys.exit(1 if bad else 0)
