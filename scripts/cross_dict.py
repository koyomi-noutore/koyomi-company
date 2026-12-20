"""ひらがな十字の答えの確かめに使う辞書（JMdict。2026-12-15）。

「□に入る1字が、縦・横の言葉とも成り立つ」「答えがもう1つ成り立たない」を、辞書の全語から数える。
  common ＝ JMdict で「よく使う語」の印（ichi1・news1・nf01〜48・spec・gai）が付いた語（新聞・日常でよく使われる語）。答えが1つかは、この全語で数える。
  all    ＝ JMdict の全語（印なしの古い語・専門語・方言を含む）。common で1つに決まり、all でも1つなら「最も厳しい」確かめ。
  familiar ＝ 問題に使ってよい語の目安（ichi1・news1・nf24以内の名詞。古語・俗語・卑語・略語などを除く）。最終判断は人（企画・監査）が辞書サイト（kotobank など）で見る。
使い方：
  python3 scripts/cross_dict.py words 'た□あ'            … 形に当てはまる語を一覧（common 印・familiar 印つき）
  python3 scripts/cross_dict.py fill <回のフォルダ>        … problem.json の各問に across_words・down_words（common の全語）を書き込み、答えが1つか数える
辞書の元データは pip の jamdict-data（約54MB・初回だけ取得して .work/cross_dict.json にまとめる）。
"""
import sys as _sys, pathlib as _pl; _sys.path.insert(0, str(_pl.Path(__file__).resolve().parent))
from koyomi_paths import WORK_ROOT   # 作業ファイルの置き場所（2026-12-20）
import json, lzma, re, sqlite3, subprocess, sys, tarfile, tempfile
from pathlib import Path

CACHE = WORK_ROOT / "cross_dict.json"
HIRA = re.compile(r"^[ぁ-ゖー]+$")
BAD_MISC = {"obsolete term", "archaism", "obscure term", "vulgar", "derogatory", "sensitive", "slang", "dated term", "poetical term", "rare term",
            "historical term", "honorific language (sonkeigo)", "humble language (kenjougo)", "male term or language", "female term or language",
            "children's language", "abbreviation", "proverb", "idiomatic expression", "yojijukugo", "familiar language", "colloquialism"}
_D = {}


def build():
    """jamdict-data を取得して、ひらがなの語（読み）だけの小さな辞書（JSON）にまとめる。"""
    tmp = Path(tempfile.mkdtemp(prefix="jmdict_"))
    subprocess.run([sys.executable, "-m", "pip", "download", "jamdict-data", "--no-deps", "--no-build-isolation", "-q", "-d", str(tmp)], check=True)
    tgz = next(tmp.glob("jamdict_data-*.tar.gz"))
    with tarfile.open(tgz) as tf:
        m = next(x for x in tf.getmembers() if x.name.endswith("jamdict.db.xz"))
        raw = lzma.decompress(tf.extractfile(m).read())
    db = tmp / "jamdict.db"
    db.write_bytes(raw)
    c = sqlite3.connect(db)
    kp, kjp = {}, {}
    for kid, t in c.execute("select kid,text from KNP"):
        kp.setdefault(kid, set()).add(t)
    seq_of_kanji = {i: s for i, s in c.execute("select ID,idseq from Kanji")}
    for kid, t in c.execute("select kid,text from KJP"):
        kjp.setdefault(seq_of_kanji[kid], set()).add(t)
    seq_of_sense = {i: s for i, s in c.execute("select ID,idseq from Sense")}
    pos, misc = {}, {}
    for sid, t in c.execute("select sid,text from pos"):
        pos.setdefault(seq_of_sense[sid], set()).add(t)
    for sid, t in c.execute("select sid,text from misc"):
        misc.setdefault(seq_of_sense[sid], set()).add(t)
    out = {}
    for kid, seq, t in c.execute("select ID,idseq,text from Kana"):
        if not HIRA.match(t):
            continue
        pri = kp.get(kid, set()) | kjp.get(seq, set())
        d = out.setdefault(t, {"common": 0, "familiar": 0, "nf": 99})
        if pri:
            d["common"] = 1
            nf = [int(p[2:]) for p in pri if p.startswith("nf")]
            d["nf"] = min([d["nf"]] + nf)
            fam = bool(pri & {"ichi1", "news1", "spec1"}) or d["nf"] <= 24
            noun = any("noun (common)" in p for p in pos.get(seq, set()))
            if fam and noun and not (misc.get(seq, set()) & BAD_MISC) and not re.search("[ぁぃぅぇぉっゃゅょゎー]", t):
                d["familiar"] = 1
    CACHE.parent.mkdir(parents=True, exist_ok=True)
    CACHE.write_text(json.dumps(out, ensure_ascii=False), encoding="utf-8")
    return out


def load():
    if not _D:
        _D.update(json.loads(CACHE.read_text(encoding="utf-8")) if CACHE.exists() else build())
        _D["__bylen__"] = {}
        for w in [k for k in _D if k != "__bylen__"]:
            _D["__bylen__"].setdefault(len(w), []).append(w)
    return _D


def fits(w, pat):
    return len(w) == len(pat) and all(p == "□" or p == c for p, c in zip(pat, w))


def words(pat, level="common"):
    """形（□を1つ含む）に当てはまる語。level＝common／all"""
    D = load()
    return sorted(w for w in D["__bylen__"].get(len(pat), []) if fits(w, pat) and (level == "all" or D[w]["common"]))


def mids(pat, level="common"):
    i = pat.index("□")
    return {w[i] for w in words(pat, level)}


def verify(Q):
    """1問の確かめ：答えの言葉が辞書にある・答えの字が common の語で両方に成り立つ唯一の字・all でも唯一か。
    答えの言葉は辞書に載っていること（よく使う語の印は問わない。かもめ・さんま のように印のない語もある）。戻り値 (問題の一覧, {"common": [...], "all": [...]})。"""
    D = load()
    a = Q["answer"]
    bad = []
    for key in ("across", "down"):
        w = Q[key].replace("□", a)
        if w not in D:
            bad.append(f"{w} は辞書（JMdict）に載っていない")
    got = {lv: sorted(mids(Q["across"], lv) & mids(Q["down"], lv)) for lv in ("common", "all")}
    if got["common"] != [a]:
        bad.append(f"辞書の全語で、横・縦とも言葉になる字が {got['common']}（{a} の1つだけにする）")
    return bad, got


def available():
    return CACHE.exists()


def fill(folder):
    """problem.json の各問に across_words・down_words（辞書の common の全語）を書き込む。答えが1つでなければ表示する。"""
    p = Path(folder) / "problem.json"
    P = json.loads(p.read_text(encoding="utf-8"))
    bad = 0
    for i, Q in enumerate(P["questions"], 1):
        Q["across_words"] = words(Q["across"])
        Q["down_words"] = words(Q["down"])
        pr, got = verify(Q)
        if pr:
            bad += 1
            print(i, "問目：", "；".join(pr))
    p.write_text(json.dumps(P, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"書き込み完了（{len(P['questions'])}問）。問題あり {bad} 問")
    return bad


if __name__ == "__main__":
    a = sys.argv[1:]
    if a[:1] == ["words"]:
        D = load()
        for w in words(a[1], "all"):
            print(w, "common" if D[w]["common"] else "-", "familiar" if D[w]["familiar"] else "-")
    elif a[:1] == ["fill"]:
        sys.exit(1 if fill(a[1]) else 0)
    elif a[:1] == ["build"]:
        build(); print("OK", CACHE)
    else:
        print(__doc__)
