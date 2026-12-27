"""BGMを重ねた動画の音から声を切り出し、等倍で複数回文字起こしして、読み間違いがないか確かめる（2026-12-15 事業部長指示）。

背景：声だけ（BGMなし）で確かめても、動画に重ねると別の語に聞こえることがある（「こやみ」「みぞ」「ふね」「かるい」「じゅうきゅう」。いずれも監査で差し戻し）。
使い方：python3 scripts/transcribe_answers.py <回のフォルダ> [--times 3] [--only 3,7,12] [--no-extra]
  <回のフォルダ>/video.mp4 と timeline.json（answer_at・answer_end・intro_win・break_at・open_sec・cta_ats・ending_start）と problem.json（kind が yomi_long・sil_long・cross_long）を使う。
  cross_long（ひらがな十字）は、答えの区間に「横の言葉」「縦の言葉」の両方（例：たこあげ・みやげ）が毎回聞こえるかを見る。
  ① 各問の答え→豆知識の区間を、動画の音のまま（速さを変えずに）--times 回、別々に文字起こしする。聞こえた文に答えの読み（yomi）が1回でも入っていなければ「要確認」。
  ② （--no-extra で省略）各問の出題（「○もんめ」の数の読み）、オープニング、ひと言のカード、登録のお願い、エンディングも同じように確かめる。
     ②は声に渡した文との近さ（difflib）と、「○もんめ」の読みが入っているかを見る。1回でも外れたら「要確認」。
  結果は <回のフォルダ>/transcribe_answers.md に書く（作業ファイルなので、確認が済んだら消してよい）。
  要確認の問は、言い方（problem.json の ans_voice_full など）を変えて声を作り直し、build し直してからもう一度この確認をする。
"""
import difflib, json, subprocess, sys, tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from transcribe_check import transcribe, norm
import text_long as TL


def cut(video, a, b, out):
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-ss", f"{max(a, 0):.2f}", "-to", f"{b:.2f}", "-i", str(video), "-vn", "-ac", "1", "-ar", "24000", str(out)], check=True)


def main(folder, times=3, only=None, extra=True):
    folder = Path(folder)
    LM = TL                          # load・lines_of を持つモジュール（虫めがねは mushi_long。2026-12-15）
    if json.loads((folder / "problem.json").read_text(encoding="utf-8")).get("kind") == "mushi_long":
        import mushi_long as LM
    P = LM.load(folder)
    tl = json.loads((folder / "timeline.json").read_text(encoding="utf-8"))
    if "answer_end" not in tl:
        sys.exit("timeline.json に answer_end が無い。build し直す")
    Qs, L = P["questions"], LM.lines_of(P)
    tmp = Path(tempfile.mkdtemp(prefix="tans_"))
    wins = []        # (名前, 開始, 終了, 必ず聞こえる語（ひらがな）, 声に渡した文)
    for i in (only or range(1, len(Qs) + 1)):
        Q = Qs[i - 1]
        if "across" in Q:      # ひらがな十字：横・縦の言葉（答えの字を入れたもの）が両方聞こえること
            key = [Q["across"].replace("□", Q["answer"]), Q["down"].replace("□", Q["answer"])]
        elif "answer_voice" in Q:    # 虫めがね：答えの読み（ひらがな。「さかなの、ぶり」のような言い方は最後の語だけ）
            key = Q["answer_voice"].split("、")[-1]
        else:
            key = Q.get("yomi") or TL.PREF_YOMI.get(Q.get("a"), "") or Q.get("kanji")
        vt = L[f"q{i:02d}_ans"][1] + (L[f"q{i:02d}_tri"][1] if f"q{i:02d}_tri" in L else "")
        wins.append((f"答え{i}（{Q.get('a') or Q.get('kanji') or Q.get('answer')}）", tl["answer_at"][i - 1] - 0.2, tl["answer_end"][i - 1], key, vt))
        if extra and "intro_win" in tl:
            a, b = tl["intro_win"][i - 1]
            wins.append((f"出題{i}", a, b + 0.2, TL.NUM[i] + "もんめ", L[f"q{i:02d}_intro"][1]))
    if extra and "intro_win" in tl:
        wins.append(("オープニング", 0, tl["open_sec"], "", L["open"][1]))
        for (a, b), k in zip(tl.get("break_at", []), sorted(int(x) for x in P.get("breaks", {}))):
            wins.append((f"ひと言（第{k}問の前）", a, a + b, "", L[f"break{k:02d}"][1]))
        for j, (a, b) in enumerate(tl.get("cta_ats", [[tl["cta_at"], tl["cta_sec"]]]), 1):
            wins.append((f"登録のお願い{j}", a, a + b, "", L["cta"][1]))
        el = [v for k, v in L.items() if k.startswith("end")]
        wins.append(("エンディング", tl["ending_start"], tl["total_sec"], "", "".join(x[1] for x in el)))
    jobs = []
    for n, (name, a, b, key, vt) in enumerate(wins):
        w = tmp / f"w{n:03d}.wav"
        cut(folder / "video.mp4", a, b, w)
        jobs += [(n, w) for _ in range(times)]
    with ThreadPoolExecutor(4) as ex:
        res = list(ex.map(lambda j: (j[0], transcribe(j[1])), jobs))
    rows, flags = [], []
    for n, (name, a, b, key, vt) in enumerate(wins):
        heard = [h for m, h in res if m == n]
        bad = []
        for h in heard:
            keys = key if isinstance(key, list) else ([key] if key else [])
            if any(norm(k) not in norm(h) for k in keys):
                bad.append(h)
            elif not key and difflib.SequenceMatcher(None, norm(vt), norm(h)).ratio() < 0.85:
                bad.append(h)
        if bad:
            flags.append(name)
        rows.append(f"| {name} | {'・'.join(key) if isinstance(key, list) else (key or '（文全体）')} | " + " ／ ".join(heard) + f" | {'要確認（' + str(len(bad)) + '/' + str(len(heard)) + '回）' if bad else 'OK'} |")
    txt = [f"# 動画の音（BGMあり・等倍）の文字起こし：{len(wins)}か所を{times}回ずつ", "",
           f"結果：{'要確認 ' + str(len(flags)) + ' か所：' + '・'.join(flags) if flags else '全部OK（毎回聞き取れた）'}", "",
           "| 場所 | 必ず聞こえる語 | 聞こえた文（回ごと） | 判定 |", "|---|---|---|---|"] + rows
    (folder / "transcribe_answers.md").write_text("\n".join(txt) + "\n", encoding="utf-8")
    print(f"要確認 {len(flags)}：{'・'.join(flags)}" if flags else "全部OK", "→", folder / "transcribe_answers.md")
    return len(flags)


if __name__ == "__main__":
    a = sys.argv[1:]
    t = int(a[a.index("--times") + 1]) if "--times" in a else 3
    o = [int(x) for x in a[a.index("--only") + 1].split(",")] if "--only" in a else None
    sys.exit(1 if main(a[0], t, o, "--no-extra" not in a) else 0)
