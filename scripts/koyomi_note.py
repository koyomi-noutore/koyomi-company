"""こよみ先生の一言（説明欄の最初の行）と、題名のハッシュタグの確認（2026-12-27 定例・CEO承認「独自性の守り」）。

  python3 scripts/koyomi_note.py check <回のフォルダ>     # 一言と題名を確かめる
  python3 scripts/koyomi_note.py apply <回のフォルダ>     # description.md の説明欄の先頭に一言を入れる

一言の置き場所（上から順に探す）：
  <回>/koyomi_note.txt ／ <回>/plan.json・problem.json・clip.json の "koyomi_note"
  ep_short のショート（<回>/short・short2）は <回>/plan.json の plan["short"]["koyomi_note"]（長尺の一言は使い回さない）
送った一言と題名は logs/koyomi_notes.jsonl に1行ずつ残し、次の回が同じ文・同じ組み合わせでないかを比べる。
止めるもの：一言が無い／ほかの回と同じ文／効果をうたう言葉（社則5章）／3文以上・110字超／題名のハッシュタグが4つ以上。
警告だけ：題名のハッシュタグの組み合わせが前の日（日付が分からなければ直前に送った回）と同じ。
"""
import datetime
import difflib
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LEDGER = ROOT / "logs" / "koyomi_notes.jsonl"
FIELD = "koyomi_note"
PREFIX = "こよみ先生の一言："
MAX_LEN = 110
# 説明欄では「認知症予防」も使わない（題名とサムネだけが社則5章の例外）
CLAIMS = re.compile(r"認知症|予防|効果|効き|改善|若返|ボケ|ぼけ防止|物忘れ|もの忘れ|記憶力|集中力|脳が活性|活性化|鍛え")
DESC_BLOCK = re.compile(r"(^## 説明欄.*?\n```\n)(.*?)(\n```)", re.S | re.M)


def _key(folder):
    p = Path(folder).resolve()
    return str(p.relative_to(ROOT)) if p.is_relative_to(ROOT) else str(p)


def _json(p):
    try:
        j = json.loads(Path(p).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return j if isinstance(j, dict) else {}


def find_note(folder):
    folder = Path(folder)
    t = folder / "koyomi_note.txt"
    if t.exists() and t.read_text(encoding="utf-8").strip():
        return t.read_text(encoding="utf-8").strip()
    for name in ("plan.json", "problem.json", "clip.json"):
        v = _json(folder / name).get(FIELD)
        if v:
            return v.strip()
    if folder.name.startswith("short"):
        c = _json(folder.parent / "plan.json").get(folder.name)
        if isinstance(c, dict) and c.get(FIELD):
            return c[FIELD].strip()
    return None


def compose(desc, note):
    """説明欄の先頭に一言を置く（すでにあれば置きかえる）。"""
    lines = desc.split("\n")
    if lines and lines[0].startswith(PREFIX):
        lines = lines[1:]
        while lines and not lines[0].strip():
            lines = lines[1:]
    return PREFIX + note + "\n\n" + "\n".join(lines)


def apply(folder):
    """description.md の説明欄の先頭に一言を書く（YouTube に送る直前に youtube_upload が呼ぶ）。"""
    note = find_note(folder)
    md = Path(folder) / "description.md"
    if not note or not md.exists():
        return None
    text = md.read_text(encoding="utf-8")
    new = DESC_BLOCK.sub(lambda m: m.group(1) + compose(m.group(2), note) + m.group(3), text, count=1)
    if new != text:
        md.write_text(new, encoding="utf-8")
    return note


def entries():
    if not LEDGER.exists():
        return []
    return [json.loads(x) for x in LEDGER.read_text(encoding="utf-8").splitlines() if x.strip()]


def record(folder, video_id, date, note, title):
    """date は公開日（YYYY-MM-DD、JST）か None。同じ動画の古い行は置きかえる。"""
    E = [e for e in entries() if e.get("video_id") != video_id]
    E.append({"video_id": video_id, "date": date, "folder": _key(folder) if folder else None, "note": note, "title": title})
    LEDGER.write_text("".join(json.dumps(e, ensure_ascii=False) + "\n" for e in E), encoding="utf-8")


def sentences(note):
    return [s for s in re.split(r"(?<=[。！？])", note) if s.strip()]


def note_problems(note, folder=None, video_id=None):
    if not note:
        return [f"説明欄の一言が無い（{PREFIX[:-1]}。plan.json か problem.json の \"{FIELD}\"、または koyomi_note.txt。2026-12-27 CEO）"]
    out = []
    m = CLAIMS.search(note)
    if m:
        out.append(f"一言が効果をうたっている「{m.group(0)}」（社則5章）：{note}")
    if len(sentences(note)) > 2 or len(note) > MAX_LEN or "\n" in note:
        out.append(f"一言は1〜2文・{MAX_LEN}字まで・改行なし（今 {len(sentences(note))}文・{len(note)}字）：{note}")
    key = _key(folder) if folder else None
    for e in entries():
        if (key and e.get("folder") == key) or (video_id and e.get("video_id") == video_id):
            continue
        old = e.get("note") or ""
        same = [s for s in sentences(note) if len(s) >= 10 and s in sentences(old)]
        if note == old or same or difflib.SequenceMatcher(None, note, old).ratio() >= 0.8:
            out.append(f"一言が前の回と同じ（使い回し禁止）：{e.get('video_id')} {e.get('date')}「{old}」")
            break
    return out


def tags(title):
    return re.findall(r"[#＃][^\s#＃｜|]+", title or "")


def title_problems(title):
    n = len(tags(title))
    return [f"題名のハッシュタグが{n}個（3つまで。2026-12-27 CEO）：{title}"] if n > 3 else []


def title_warnings(title, date=None, video_id=None):
    mine = set(tags(title))
    E = [e for e in entries() if e.get("video_id") != video_id and tags(e.get("title"))]
    if len(mine) < 2 or not E:
        return []
    if date:
        d = datetime.date.fromisoformat(date)
        prev = [e for e in E if e.get("date") in (str(d - datetime.timedelta(1)), str(d + datetime.timedelta(1)))]
    else:
        prev = E[-1:]
    return [f"警告：題名のハッシュタグの組み合わせが前後の日と同じ（{' '.join(sorted(mine))}）：{e.get('date')} {e.get('video_id')}"
            for e in prev if set(tags(e.get("title"))) == mine][:1]


def _title_of(folder):
    md = Path(folder) / "description.md"
    m = re.search(r"^## タイトル.*?\n```\n(.*?)\n```", md.read_text(encoding="utf-8"), re.S | re.M) if md.exists() else None
    return m.group(1).strip() if m else ""


def folder_problems(folder, need_note=True):
    """preflight から呼ぶ。警告は表示だけ。"""
    vid = _json(Path(folder) / "upload.json").get("video_id")
    title = _title_of(folder)
    P = note_problems(find_note(folder), folder, vid) if need_note else []
    for w in title_warnings(title, video_id=vid):
        print(w)
    return P + title_problems(title)


if __name__ == "__main__":
    if len(sys.argv) != 3 or sys.argv[1] not in ("check", "apply"):
        sys.exit(__doc__)
    if sys.argv[1] == "apply":
        print(apply(sys.argv[2]) or "一言か description.md が無い")
    else:
        P = folder_problems(sys.argv[2])
        print("合格" if not P else "不合格\n  " + "\n  ".join(P))
        sys.exit(1 if P else 0)
