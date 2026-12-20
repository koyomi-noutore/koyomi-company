"""書き出した声を Whisper で文字にし、台本の文と並べて、違う行に印を付ける（2026-11-22 CEO指示の再発防止。2026-12-21 社則7-2で Whisper に変更）。

**外部AI（Vertex・Gemini）は使わない。** faster-whisper（medium、language='ja'、CPU int8）で、この環境の中で動く（無料）。
このプログラムが出すのは「聞こえた文」と「印」まで。**最後の判断は Claude（作業するエージェント）が、台本と見比べて行う**
（Whisper は漢字まじりで返すので、ひらがなにそろえて比べる。印は目安：数字・固有名詞・小さな言い換えで出ることがある）。

使い方：python3 scripts/transcribe_check.py <出力のmd> <声のwav> [<声のwav> ...]
  各wavの隣に <名前>.json（{"voice_text": 声に渡した文}）があれば、渡した文と聞こえた文を並べて書く。
  印：聞こえた文に「いる」があって「はいる」「あてはまる」がない／渡した文との近さ（difflib）が 0.85 未満。
  環境変数：KOYOMI_WHISPER_MODEL（既定 medium）、KOYOMI_WHISPER_DIR（モデルの置き場所。既定は huggingface のキャッシュ）。
他のプログラム（transcribe_answers.py）からは transcribe(wav)（ひらがな）と norm(s) を使う。
"""
import difflib, json, os, re, sys, threading
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

MODEL = os.environ.get("KOYOMI_WHISPER_MODEL", "medium")
SIMILAR = 0.85
_model = None
_lock = threading.Lock()


def _load():
    global _model
    if _model is None:
        from faster_whisper import WhisperModel
        kw = {"download_root": os.environ["KOYOMI_WHISPER_DIR"]} if os.environ.get("KOYOMI_WHISPER_DIR") else {}
        _model = WhisperModel(MODEL, device="cpu", compute_type="int8", **kw)
    return _model


def _pcm(wav):
    """ffmpeg で 16kHz モノの波形にする（faster-whisper が中で使う av が、この環境で開けないことがあるため、自分で読む）。"""
    import subprocess
    import numpy as np
    raw = subprocess.run(["ffmpeg", "-loglevel", "error", "-i", str(wav), "-f", "f32le", "-ac", "1", "-ar", "16000", "-"],
                         check=True, capture_output=True).stdout
    return np.frombuffer(raw, dtype=np.float32)


def transcribe_raw(wav):
    """Whisper の文字（漢字まじり）。同時に呼ばれても1本ずつ処理する。"""
    audio = _pcm(wav)
    with _lock:
        segs, _ = _load().transcribe(audio, language="ja", beam_size=5, temperature=0.0, condition_on_previous_text=False)
        return "".join(s.text for s in segs).strip()


_kks = None


def to_hira(s):
    """漢字・カタカナをひらがなにそろえる（pykakasi）。"""
    global _kks
    if _kks is None:
        import pykakasi
        _kks = pykakasi.kakasi()
    return "".join(x["hira"] for x in _kks.convert(s))


def transcribe(wav):
    """聞こえた文を、ひらがなで返す（transcribe_answers.py などが使う）。"""
    return to_hira(transcribe_raw(wav))


def norm(s):
    """カタカナはひらがなに、のばす棒（ー）は「う」にそろえてから比べる（書き方の違いを読み間違いと数えない）。"""
    s = "".join(chr(ord(c) - 0x60) if "ァ" <= c <= "ヶ" else c for c in s).replace("ー", "う")
    return re.sub(r"[\s、。！？!?「」・…]", "", s)


def closeness(a, b):
    return difflib.SequenceMatcher(None, norm(to_hira(a)), norm(to_hira(b))).ratio()


def main(out, wavs):
    rows, flags = [], 0
    for w in wavs:
        w = Path(w)
        meta = w.with_suffix(".json")
        vt = json.loads(meta.read_text(encoding="utf-8"))["voice_text"] if meta.exists() else ""
        raw = transcribe_raw(w)
        heard = to_hira(raw)
        note = []
        if "いる" in heard and not re.search(r"はいる|あてはまる", heard):
            note.append("「いる」と聞こえる")
        r = closeness(raw, vt) if vt else 1.0
        if vt and r < SIMILAR:
            note.append(f"渡した文と違う（近さ {r:.2f}）")
        flags += bool(note)
        cell = lambda s: s.replace("|", "／")
        rows.append(f"| {w.stem} | {cell(vt)} | {cell(raw)}（{cell(heard)}） | {'要確認：' + '・'.join(note) if note else 'OK'} |")
    txt = [f"# 文字起こしによる読みの確認（Whisper {MODEL}）", "",
           "書き出した声を Whisper で文字にしたもの。「にはいる」が「には いる」と読まれた件（2026-11-22）の再発防止。"
           "印は目安で、**最後は Claude が台本と見比べて判断する**（社則7-2）。", "",
           f"結果：{'要確認 ' + str(flags) + ' 件' if flags else '印なし（「いる」と読まれた所なし）'}", "",
           "| 声のファイル | 声に渡した文 | 聞こえた文（Whisper：漢字まじり（ひらがな）） | 印 |", "|---|---|---|---|"] + rows
    Path(out).write_text("\n".join(txt) + "\n", encoding="utf-8")
    print(f"{out}：{'要確認 ' + str(flags) if flags else 'OK（印なし）'}")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2:])
