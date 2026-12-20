"""セリフを Fish Audio で音声にする（make_episode.py から呼ぶ）。キーは環境変数 FISH_AUDIO_API_KEY からだけ読む（ログに出さない）。
モデル・話す速さは plan.json の voice（knowledge/concept.md の決定どおり）。利用条件は departments/production/voice.md。

使い方:
  python3 scripts/make_episode.py <回> voice [id ...]
    作業フォルダに voice_<id>.wav（48kHz・モノラルに変換したもの）と voice.json（長さ・枠・声に渡した文）を書く。
    id を指定すると、そのセリフだけ作り直す。作業フォルダにあるセリフは作り直さない（無駄打ちしない）。
    生成の回数と文字数は usage.jsonl に追記する。
  python3 scripts/make_episode.py <回> balance   残高とプランの枠を表示する
  python3 scripts/ep_voice.py plan <回のフォルダ> [作業フォルダ]   声を作らずに「作り直す行の一覧」だけを出す（試しの実行。Fish Audio は呼ばない）

「変える行だけを作る」の確認（2026-12-20 CEO指示。12/25 長尺で作業フォルダが消え、2行の取り直しが167行の作り直しになった反省）：
  声を作る前に、作り直す行の一覧を必ず出す（guard）。
  - KOYOMI_ONLY_LINES=q3_ans1,op（カンマ区切り）または make_episode の voice <id> で行を指定したとき、それ以外の行が
    作り直しになりそうなら、1行も作らずにエラーで止める。
  - 指定がなくても、完成した動画（video.mp4）がある回で、行の半分以上が作り直しになるときは止める（作業フォルダが消えた疑い）。
    本当に全部作り直すときだけ KOYOMI_ALLOW_FULL_REGEN=1。
  - KOYOMI_VOICE_DRYRUN=1 なら、一覧を出して止める（声は作らない・voice.json も書き換えない）。
"""
import datetime, json, os, subprocess, sys, urllib.request, wave
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
if __name__ == "__main__" and len(sys.argv) > 2 and sys.argv[1] == "plan":   # plan は episode_plan を読む前に回を決める
    os.environ["KOYOMI_EPISODE_DIR"] = str(Path(sys.argv[2]).resolve())
from ep_timeline import lines, VOICE_TEXT, sentences
GAP = 0.45     # 1つのセリフの中の文と文の間（秒）。最低品質2：0.4秒以上
from episode_plan import plan
from koyomi_paths import WORK_ROOT, work_dir

API = "https://api.fish.audio"
_V = plan()["voice"]
MODEL_ID = _V["reference_id"]
SPEED = _V["speed"]
TTS_MODEL = _V.get("model", "s1")


def _key():
    k = os.environ.get("FISH_AUDIO_API_KEY")
    if not k:
        raise SystemExit("FISH_AUDIO_API_KEY が設定されていません")
    return k


def balance():
    out = {}
    for name, ep in (("api_credit_usd", "wallet/self/api-credit"), ("package", "wallet/self/package")):
        req = urllib.request.Request(f"{API}/{ep}", headers={"Authorization": f"Bearer {_key()}"})
        d = json.load(urllib.request.urlopen(req, timeout=60))
        out[name] = d.get("credit") if name == "api_credit_usd" else {"balance": d.get("balance"), "total": d.get("total"), "type": d.get("type")}
    return out


def tts(text, out_wav):
    import preflight; preflight.check_text(text)   # 2026-11-29 CEO：全ての声はここを通る。「だい○もん」は作らない
    body = {"text": text, "reference_id": MODEL_ID, "format": "wav", "prosody": {"speed": SPEED}}
    req = urllib.request.Request(f"{API}/v1/tts", data=json.dumps(body).encode(),
                                 headers={"Authorization": f"Bearer {_key()}", "model": TTS_MODEL, "Content-Type": "application/json"})
    raw = Path(str(out_wav) + ".raw.wav")
    raw.write_bytes(urllib.request.urlopen(req, timeout=300).read())
    # 48kHz・モノラルに変換し、前後の無音を少し整える
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(raw), "-ac", "1", "-ar", "48000",
                    "-af", "silenceremove=start_periods=1:start_threshold=-50dB,areverse,silenceremove=start_periods=1:start_threshold=-50dB,areverse,adelay=50,apad=pad_dur=0.15",
                    str(out_wav)], check=True)
    raw.unlink()
    with wave.open(str(out_wav)) as w:
        return w.getnframes() / w.getframerate()


def tts_line(text, out_wav):
    """2文のセリフは1文ずつ声にして、間に GAP 秒の無音をはさんでつなぐ（文の間を詰めない）。"""
    S = sentences(text)
    if len(S) <= 1:
        return tts(text, out_wav)
    parts = []
    for i, s in enumerate(S):
        p = Path(f"{out_wav}.part{i}.wav"); tts(s, p); parts.append(p)
    inputs, filt = [], ""
    for i, p in enumerate(parts):
        inputs += ["-i", str(p)]
    n = len(parts)
    chain = "".join(f"[{i}]apad=pad_dur={GAP}[p{i}];" for i in range(n - 1))
    filt = chain + "".join(f"[p{i}]" for i in range(n - 1)) + f"[{n - 1}]concat=n={n}:v=0:a=1"
    subprocess.run(["ffmpeg", "-v", "error", "-y", *inputs, "-filter_complex", filt, "-ac", "1", "-ar", "48000", str(out_wav)], check=True)
    for p in parts:
        p.unlink()
    with wave.open(str(out_wav)) as w:
        return w.getnframes() / w.getframerate()


def gap_problems(res, min_gap=0.4):
    """前のセリフの声の終わりから次のセリフまで min_gap 秒以上あいているか（最低品質2）。"""
    R = sorted(res, key=lambda r: r["start"])
    return [f"{a['id']}→{b['id']}：間 {b['start'] - a['start'] - a['dur']:.2f}秒" for a, b in zip(R, R[1:])
            if b["start"] - a["start"] - a["dur"] < min_gap]


# ---------- 「変える行だけを作る」の確認（2026-12-20 CEO指示） ----------
def allowed_lines(explicit=()):
    """作り直してよい行。環境変数 KOYOMI_ONLY_LINES と、指定された行（voice <id>）の合わせ。指定が無ければ None（制限なし）。"""
    env = {x.strip() for x in os.environ.get("KOYOMI_ONLY_LINES", "").split(",") if x.strip()}
    s = env | set(explicit)
    return s or None


def guard(label, regen, all_ids, explicit=(), finished=False, allow_full=False):
    """声を作る直前に呼ぶ。作り直す行の一覧を出し、指定以外が入っていたら SystemExit で止める（1行も作らない）。
    regen：作り直しになる行のid。all_ids：その作業の全部の行。explicit：コマンドで指定された行。finished：完成した動画がある回か。"""
    regen = list(regen)
    print(f"[声の作り直し] {label}：作り直す行 {len(regen)}/{len(all_ids)}  {','.join(regen) if regen else '（なし）'}", flush=True)
    al = allowed_lines(explicit)
    if al is not None:
        extra = [i for i in regen if i not in al]
        if extra:
            raise SystemExit(f"[止める] {label}：指定された行 {sorted(al)} 以外の {len(extra)} 行が作り直しになる：{','.join(extra[:30])}"
                             f"{' ...' if len(extra) > 30 else ''}\n  作業フォルダの声が消えている・文が変わっている疑い。1行も作っていない。"
                             f"本当に作り直すなら KOYOMI_ONLY_LINES にその行を足す。")
    elif finished and not allow_full and len(regen) > 3 and len(regen) * 2 >= len(all_ids) and os.environ.get("KOYOMI_ALLOW_FULL_REGEN") != "1":
        raise SystemExit(f"[止める] {label}：完成した動画がある回で {len(regen)}/{len(all_ids)} 行が作り直しになる（作業フォルダの声が消えた疑い）。"
                         f"1行も作っていない。直す行だけなら KOYOMI_ONLY_LINES=<id,id>、本当に全部作り直すなら KOYOMI_ALLOW_FULL_REGEN=1。")
    if os.environ.get("KOYOMI_VOICE_DRYRUN") == "1":
        raise SystemExit(f"[試しの実行] {label}：声は作らずに止めた（KOYOMI_VOICE_DRYRUN=1）。")


def episode_finished():
    """今の回（KOYOMI_EPISODE_DIR）に完成した動画があるか。"""
    d = os.environ.get("KOYOMI_EPISODE_DIR")
    return bool(d) and (Path(d) / "video.mp4").exists()


def plan_regen(work, only=()):
    """作業フォルダの声と照らして、作り直しになる行を返す（声は作らない）。(作り直す行, 全部の行)"""
    work = Path(work)
    only = set(only)
    vj = work / "voice.json"
    old = {v["id"]: v for v in json.loads(vj.read_text(encoding="utf-8"))} if vj.exists() else {}
    regen, allv = [], []
    for lid, t0, text, face, t_end in lines():
        vt = VOICE_TEXT.get(lid, text).replace("「", "").replace("」", "")
        allv.append(lid)
        if (lid in only) or not (work / f"voice_{lid}.wav").exists() or old.get(lid, {}).get("voice_text") != vt:
            regen.append(lid)
    return regen, allv


def make_all(work, only=()):
    """作業フォルダにあるセリフ（声に渡す文が同じもの）は作り直さない。"""
    work = Path(work); work.mkdir(parents=True, exist_ok=True)
    only = set(only)
    regen_ids, all_ids = plan_regen(work, only)
    guard(f"長尺の声 {work}", regen_ids, all_ids, explicit=only, finished=episode_finished())
    vj = work / "voice.json"
    old = {v["id"]: v for v in json.loads(vj.read_text(encoding="utf-8"))} if vj.exists() else {}
    res = []
    for lid, t0, text, face, t_end in lines():
        vt = VOICE_TEXT.get(lid, text).replace("「", "").replace("」", "")
        wav = work / f"voice_{lid}.wav"
        regen = (lid in only) or not wav.exists() or old.get(lid, {}).get("voice_text") != vt
        if regen:
            dur = tts_line(vt, wav)
            with open(work / "usage.jsonl", "a", encoding="utf-8") as f:
                f.write(json.dumps({"time": datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds"),
                                    "id": lid, "chars": len(vt), "model": TTS_MODEL, "reference_id": MODEL_ID}, ensure_ascii=False) + "\n")
        else:
            dur = old[lid]["dur"]
        r = {"id": lid, "start": t0, "dur": round(dur, 2), "slot": round(t_end - t0, 2), "fits": t0 + dur <= t_end,
             "subtitle": text, "voice_text": vt}
        res.append(r)
        if regen or not r["fits"]:
            print(f"{lid:9s} {t0:7.1f}s  {dur:5.2f}s / slot {t_end - t0:5.2f}s  {'OK' if r['fits'] else 'OVER'}  {'NEW' if regen else '   '}  {vt}")
    vj.write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    return res


if __name__ == "__main__":
    a = sys.argv[1:]
    if len(a) >= 2 and a[0] == "plan":
        ep = Path(a[1]).resolve()
        os.environ["KOYOMI_EPISODE_DIR"] = str(ep)
        w = Path(a[2]) if len(a) > 2 else work_dir(ep.name) / "voice"
        r, allv = plan_regen(w, ())
        print(f"{w}\n作り直す行 {len(r)}/{len(allv)}：{','.join(r) if r else '（なし）'}")
    else:
        raise SystemExit(__doc__)
