"""登録の呼びかけを入れる（2026-12-13 CEO決定。間違い探しの長尺 plan.json 用。make_episode→ep_video の回、combine_episodes の回も）。
- 5問目の答えの終わり（問が5問未満なら最後の問の答えの終わり）に、timeline.cta ＝ [始め, 終わり]（約9.6秒）を入れる。
- そのあとの部分（うんちく・6問目以降・エンディング・lines.extra の時刻）を同じ秒数だけ後ろへずらす。total も延ばす。
- lines.cta に こよみ先生の台詞（字幕と声は scripts/cta.py の LONG）、voice_override に読みを入れる。
- description.md の目次（M:SS の行）も、呼びかけより後の時刻を同じ秒数ずらす。
- screens.cta_style ＝ "2026-12-13"（入れた印。2回目は何もしない）。古い timeline.cta（1問目のあと。2026-11-14）があれば止める。
使い方：python3 scripts/add_cta.py <回のフォルダ> ...   （make_episode の voice の前に自動で呼ばれる。その後 voice→audio→video）
"""
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import cta as C


def done(P):
    return P.get("screens", {}).get("cta_style") == C.STYLE and bool(P.get("timeline", {}).get("cta"))


def cta_start(T):
    qs = {int(k): v for k, v in T["q_start"].items()}
    q = C.AFTER_Q if C.AFTER_Q in qs else max(qs)
    return round(qs[q] + T["card"] + T["solve"] + T["answer"], 2)


def shift_description(folder, at, sec):
    """description.md の目次の時刻（行頭の M:SS か H:MM:SS）のうち、at 秒以降のものを sec 秒ずらす。"""
    p = Path(folder) / "description.md"
    if not p.exists():
        return 0
    n = [0]

    def rep(m):
        parts = [int(x) for x in m.group(1).split(":")]
        s = sum(v * 60 ** (len(parts) - 1 - i) for i, v in enumerate(parts))
        if s < int(at):
            return m.group(0)
        s = int(s + sec)
        n[0] += 1
        h, r = divmod(s, 3600)
        return (f"{h}:{r // 60:02d}:{r % 60:02d}" if h else f"{r // 60}:{r % 60:02d}") + m.group(2)
    t = re.sub(r"(?m)^(\d{1,2}(?::\d{2}){1,2})(\s)", rep, p.read_text(encoding="utf-8"))
    p.write_text(t, encoding="utf-8")
    return n[0]


def fix(folder):
    p = Path(folder) / "plan.json"
    P = json.loads(p.read_text(encoding="utf-8"))
    if done(P):
        return False
    T = P["timeline"]
    if T.get("cta"):
        raise SystemExit(f"{folder}：古い timeline.cta {T['cta']} がある（2026-11-14 の形）。手で消してから add_cta を実行する")
    at, sec = cta_start(T), C.LONG_SEC

    def sh(x):
        return round(x + sec, 2) if x >= at - 0.01 else x
    T["q_start"] = {k: sh(v) for k, v in T["q_start"].items()}
    for key in ("unchiku", "ending"):
        if T.get(key):
            T[key] = [sh(T[key][0]), sh(T[key][1]) if T[key][0] >= at - 0.01 else T[key][1]]
    T["total"] = round(T["total"] + sec, 2)
    T["cta"] = [at, round(at + sec, 2)]
    for x in P["lines"].get("extra", []):          # 動画の頭からの秒で書いたセリフ
        if x["at"] >= at - 0.01:
            x["at"], x["until"] = sh(x["at"]), round(x["until"] + sec, 2)
    P["lines"]["cta"] = [{"id": "cta1", "at": 0.2, "text": C.LONG[0], "face": "smile", "until": round(sec - 0.2, 2)}]
    P.setdefault("voice_override", {})["cta1"] = C.LONG[1]
    P["screens"]["cta_style"] = C.STYLE
    P["screens"].pop("cta_texts", None)            # 古い大きな文字（毎朝8時半…）は使わない
    p.write_text(json.dumps(P, ensure_ascii=False, indent=1), encoding="utf-8")
    n = shift_description(folder, at, sec)
    print(f"{folder}：登録の呼びかけ {T['cta']}（{sec}秒）を入れた。後ろを {sec} 秒ずらした（全体 {T['total']} 秒、目次 {n} 行）")
    return True


if __name__ == "__main__":
    for f in sys.argv[1:]:
        fix(f)
