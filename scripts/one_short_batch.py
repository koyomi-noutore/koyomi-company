"""one_short.py をまとめて回す（2026-12-21）。共通の声（tap・cm・lk・rg・冒頭・答えです）は .work/shared_voice/ から入れ、
問ごとの答えの声だけ作る。声が割れた・重なった行は、その行だけ取り直す（最大3回）。
  python3 scripts/one_short_batch.py <計画json> [名前,名前...]
計画json：[{name, ep, q, long_id, theme, title, hook, tag, variant}]  出力先は計画json と同じ名前のフォルダ out（"out" キー）。
"""
import json, os, re, shutil, subprocess, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
WORK = Path(os.environ.get("KOYOMI_WORK_ROOT") or ROOT / ".work")
SH = WORK / "shared_voice"


def seed(work, q, variant):
    work.mkdir(parents=True, exist_ok=True)
    for l in ("tap", "cm", "lk", "rg"):
        for e in ("wav", "json"):
            if not (work / f"voice_{l}.{e}").exists():
                shutil.copy(SH / f"voice_{l}.{e}", work / f"voice_{l}.{e}")
    for e in ("wav", "json"):
        if (SH / f"voice_intro_{variant}.{e}").exists() and not (work / f"voice_intro.{e}").exists():
            shutil.copy(SH / f"voice_intro_{variant}.{e}", work / f"voice_intro.{e}")
        if not (work / f"voice_q{q}_ans0.{e}").exists():
            shutil.copy(SH / f"voice_ans0.{e}", work / f"voice_q{q}_ans0.{e}")


def verify(work, only):
    """作った答えの声（only の行、無ければ答えの全部）を Whisper で書き起こし、渡した文と合うか見る。合わない行のidを返す（2026-12-21）。"""
    sys.path.insert(0, str(ROOT / "scripts"))
    import transcribe_check as T
    bad = []
    ids = [x for x in only.split(",") if x] or [w.stem[6:] for w in sorted(work.glob("voice_q*_ans[123].wav"))]
    for lid in ids:
        w = work / f"voice_{lid}.wav"
        m = w.with_suffix(".json")
        if not w.exists() or not m.exists() or "_ans" not in lid:
            continue
        t = json.loads(m.read_text(encoding="utf-8"))["voice_text"]
        if T.norm(T.transcribe(w)) != T.norm(t):
            bad.append(lid)
    return bad


def run(j, only=""):
    cmd = ["python3", str(ROOT / "scripts/one_short.py"), "build", str(ROOT / j["ep"]), str(ROOT / j["out"]), f"{j['name']}={j['q']}",
           "--long-id", j["long_id"], "--theme", j["theme"], "--title", j["title"], "--variant", j["variant"]]
    if j.get("hook"):
        cmd += ["--hook", j["hook"]]
    if j.get("tag"):
        cmd += ["--tag", j["tag"]]
    if j.get("voicefix"):
        cmd += ["--voicefix", json.dumps(j["voicefix"], ensure_ascii=False)]
    if j.get("think"):
        cmd += ["--think", str(j["think"])]
    env = dict(os.environ, KOYOMI_WORK_ROOT=str(WORK))
    if only:
        env["KOYOMI_ONLY_LINES"] = only
    r = subprocess.run(cmd, env=env, capture_output=True, text=True)
    return r.stdout + r.stderr


def main():
    plan = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
    names = sys.argv[2].split(",") if len(sys.argv) > 2 else None
    for j in plan:
        if names and j["name"] not in names:
            continue
        work = WORK / f"clip_{j['long_id']}_{j['name']}"
        seed(work, j["q"], j["variant"])
        only = j.get("only", "")
        first_only = only
        for t in range(5):
            out = run(j, only)
            last = [l for l in out.splitlines() if l.startswith(j["name"] + ":") or "止める" in l or "Error" in l or "Traceback" in l]
            print("\n".join(last[-3:]) or out[-400:], flush=True)
            cj = ROOT / j["out"] / j["name"] / "check.json"
            if not cj.exists():
                break
            c = json.loads(cj.read_text(encoding="utf-8"))
            if not c["problems"]:
                bad = verify(work, first_only)
                if not bad or t >= 3:
                    if bad:
                        print("  Whisper不一致のまま：", bad, flush=True)
                    break
                for b in bad:
                    for e in ("wav", "json"):
                        (work / f"voice_{b}.{e}").unlink(missing_ok=True)
                only = ",".join(sorted(bad))
                print("  Whisperで不一致→取り直し：", only, flush=True)
                continue
            bad = set()
            for p in c["problems"]:
                m = re.search(r"声が重なる・詰まる：(\S+)→(\S+)（", p)
                if m:
                    bad.update(m.groups())
            bad.update(k for k, v in c["voice"].items() if v["clipped"] > 0)
            if not bad:
                print("  声以外の問題：", c["problems"])
                break
            for b in bad:
                for e in ("wav", "json"):
                    (work / f"voice_{b}.{e}").unlink(missing_ok=True)
            only = ",".join(sorted(bad))
            print("  取り直し：", only, flush=True)
        if cj.exists() and (j["name"].endswith("_B") or True):
            pass
        for v, e in ((j["variant"], "intro"),):   # 冒頭の声を共有に残す
            for ext in ("wav", "json"):
                s = work / f"voice_intro.{ext}"
                if s.exists() and not (SH / f"voice_intro_{v}.{ext}").exists():
                    shutil.copy(s, SH / f"voice_intro_{v}.{ext}")


if __name__ == "__main__":
    main()
