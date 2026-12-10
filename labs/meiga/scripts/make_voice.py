"""声の原稿 → Fish Audio API で本番の声（7e33）を作る。2026-12-08（サブスク終了のため API へ移行）。
使い方:
  python3 scripts/make_voice.py 09_sunflowers 10_kiss ...   （回のコード。plans/<回>_edit.json の voice に書き出す）
  python3 scripts/make_voice.py --all                       （声がまだ無い回を全部）
  python3 scripts/make_voice.py 09_sunflowers --dry          （費用の見積もりだけ。API は呼ばない）
  python3 scripts/make_voice.py 03_wave --hook               （フックの声だけ：plans/<回>_edit.json の hook_new.text → assets/voice/<番号>_hook.mp3）
決まり:
  - キーは環境変数 FISH_AUDIO_API_KEY からだけ読む。ログにも画面にも出さない。
  - 原稿は out/voice_scripts/<番号>_*.txt（Ichiroのレビューを通った「声の原稿」）。読み辞書 yomi.tsv を通してから渡す。
  - すでに assets/voice/<番号>.mp3 がある回は作らない（作り直しは Ichiro が指示したときだけ --force）。
  - 料金は $15 / 100万バイト（日本語1字＝3バイト）。1本約3円。使った分は out/voice_usage.jsonl に記録し、
    合計が VOICE_BUDGET_JPY を超えそうなら止める。
"""
import os, sys, json, glob, datetime, subprocess, urllib.request, urllib.error

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "scripts"))
from yomi import to_tts

VOICE_ID = "7e334489f5394184a32c667134be0221"   # 7e33（2026-12-01 決定）
MODEL = os.environ.get("FISH_MODEL", "s1")       # 声の質が既存の回と違えば、Ichiroと決めて変える
USD_PER_BYTE, JPY_PER_USD = 15 / 1_000_000, 160
VOICE_BUDGET_JPY = 500                             # 声だけの上限（Ichiro承認：2026-12-08「今後はAPIで」）
LEDGER = os.path.join(ROOT, "out", "voice_usage.jsonl")


def spent():
    if not os.path.exists(LEDGER):
        return 0.0
    return sum(json.loads(l)["jpy"] for l in open(LEDGER, encoding="utf-8") if l.strip())


def target(ep):
    P = json.load(open(os.path.join(ROOT, "plans", ep + "_edit.json"), encoding="utf-8"))
    no = P["voice"].split(".")[0]
    txt = sorted(glob.glob(os.path.join(ROOT, "out", "voice_scripts", no + "_*.txt")))
    return os.path.join(ROOT, "assets", "voice", P["voice"]), (txt[0] if txt else None)


def tts(text, out):
    key = os.environ.get("FISH_AUDIO_API_KEY")
    if not key:
        raise SystemExit("FISH_AUDIO_API_KEY が設定されていません（Ichiroが環境変数に設定する）")
    body = {"text": text, "reference_id": VOICE_ID, "format": "mp3", "mp3_bitrate": 192, "normalize": True}
    req = urllib.request.Request("https://api.fish.audio/v1/tts", data=json.dumps(body).encode(),
                                 headers={"Authorization": f"Bearer {key}", "model": MODEL, "Content-Type": "application/json"})
    try:
        data = urllib.request.urlopen(req, timeout=600).read()
    except urllib.error.HTTPError as e:
        msg = {401: "キーが正しくありません", 402: "APIの残高が足りません（Fish AudioのAPIクレジットを Ichiro が補充）"}.get(e.code, "")
        raise SystemExit(f"Fish Audio エラー {e.code} {msg}")
    tmp = out + ".part"
    open(tmp, "wb").write(data)
    os.replace(tmp, out)


def secs(path):
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", path],
                       capture_output=True, text=True)
    return float(r.stdout.strip() or 0)


def speech_secs(path):
    """前後の無音を除いた、声そのものの長さ（フックは3.05秒まで）。"""
    sys.path.insert(0, os.path.join(ROOT, "scripts")); import numpy as np, fishvoice as F
    x = F.load(path, 16000); on = np.where(np.abs(x) > 0.02 * np.abs(x).max())[0]
    return (on[-1] - on[0]) / 16000


def hook(ep, dry, force):
    P = json.load(open(os.path.join(ROOT, "plans", ep + "_edit.json"), encoding="utf-8"))
    hn = P.get("hook_new")
    if not hn:
        raise SystemExit(f"{ep}: plans/{ep}_edit.json に hook_new（新しいフックの文と声のファイル名）がありません")
    out = os.path.join(ROOT, "assets", "voice", hn["voice"])
    if os.path.exists(out) and not force:
        print(f"{ep}: フックの声はもうあります（{hn['voice']}）"); return
    text = to_tts(hn["text"]); jpy = len(text.encode()) * USD_PER_BYTE * JPY_PER_USD
    if dry:
        print(f"{ep}: フック「{hn['text']}」約{jpy:.2f}円（見積もり）"); return
    tts(text, out)
    with open(LEDGER, "a", encoding="utf-8") as f:
        f.write(json.dumps({"time": datetime.datetime.now().isoformat(timespec="seconds"), "ep": ep + ":hook",
                            "chars": len(text), "bytes": len(text.encode()), "jpy": round(jpy, 2), "model": MODEL}, ensure_ascii=False) + "\n")
    d = speech_secs(out)
    print(f"{ep}: {hn['voice']} 声 {d:.2f}秒 {'OK' if d <= 3.05 else 'NG（3.05秒まで。文をさらに短くする）'}")


def main(args):
    dry, force = "--dry" in args, "--force" in args
    if "--hook" in args:
        for ep in [a for a in args if not a.startswith("--")]: hook(ep, dry, force)
        return
    eps = [a for a in args if not a.startswith("--")]
    if "--all" in args:
        eps = sorted(os.path.basename(p)[:-10] for p in glob.glob(os.path.join(ROOT, "plans", "*_edit.json")))
    for ep in eps:
        out, txt = target(ep)
        if os.path.exists(out) and not force:
            if "--all" not in args:
                print(f"{ep}: 声はもうあります（{os.path.basename(out)}）。作り直さない")
            continue
        if not txt:
            raise SystemExit(f"{ep}: 声の原稿 out/voice_scripts/<番号>_*.txt がありません（レビュー済みの原稿だけ声にする）")
        text = to_tts(open(txt, encoding="utf-8").read().strip())
        jpy = len(text.encode("utf-8")) * USD_PER_BYTE * JPY_PER_USD
        if spent() + jpy > VOICE_BUDGET_JPY:
            raise SystemExit(f"声の上限 {VOICE_BUDGET_JPY}円 を超えるので止めます（使用済み {spent():.0f}円）")
        if dry:
            print(f"{ep}: {len(text)}字 → 約{jpy:.1f}円（見積もり）"); continue
        tts(text, out)
        with open(LEDGER, "a", encoding="utf-8") as f:
            f.write(json.dumps({"time": datetime.datetime.now().isoformat(timespec="seconds"), "ep": ep,
                                "chars": len(text), "bytes": len(text.encode()), "jpy": round(jpy, 2), "model": MODEL},
                               ensure_ascii=False) + "\n")
        print(f"{ep}: {os.path.basename(out)} {secs(out):.1f}秒  約{jpy:.1f}円（声の合計 {spent():.0f}/{VOICE_BUDGET_JPY}円）")


if __name__ == "__main__":
    main(sys.argv[1:])
