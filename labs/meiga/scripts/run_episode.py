"""1回分を1コマンドで：絵を作る → 動画を作る。2026-12-04。
使い方:  python3 scripts/run_episode.py 03_wave
         python3 scripts/run_episode.py 03_wave --check   （絵と台本の対応だけ確かめる。費用なし）
- 声：assets/voice/<番号>.mp3 が無ければ make_voice.py で作る（Fish Audio API・約3円）
- 本物の絵：src/〜.jpg が無ければ Wikimedia から取る（edit の painting_url、無ければ style_url）
- 絵：plans/<回>.json（make_images.py。できている絵は作り直さない）
- 確認：check_visuals.py（同じ絵の繰り返し・似すぎ・長すぎを数字で調べ、合わなければ止める）
- 動画：plans/<回>_edit.json（build_episode.py）→ out/episodes/<題>.mp4
"""
import os, sys, json, re, subprocess
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import hook_text

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ep = sys.argv[1].replace("plans/", "").replace(".json", "").replace("_edit", "")
img_plan = os.path.join(ROOT, "plans", ep + ".json")
edit_plan = os.path.join(ROOT, "plans", ep + "_edit.json")

def check():
    shots = {s["key"] for s in json.load(open(img_plan, encoding="utf-8"))["shots"]}
    P = json.load(open(edit_plan, encoding="utf-8"))
    used = set(P["hook"]["cuts"])
    for item in P["body"]: used |= set(item if isinstance(item, list) else [item])
    miss = sorted(used - shots - {"PAINT"})
    doc = open(os.path.join(ROOT, "docs", P["script_doc"]), encoding="utf-8").read()
    body = re.search(r"## " + P["script_no"] + r" .*?\n(.*?)(?=\n## |\Z)", doc, re.S).group(1)
    n = len([l for l in body.split("\n") if l.strip()]) - 1
    unused = sorted(shots - used)
    ok = not miss and n == len(P["body"])
    for m in hook_text.problems(P["hook"]): print(f"{ep}: {m}"); ok = False   # V-12
    hn = P.get("hook_new")
    if hn and not os.path.exists(os.path.join(ROOT, "assets", "voice", hn["voice"])):
        if "--check" in sys.argv: print(f"{ep}: フックの声がまだ無い（本番で make_voice.py --hook が作る）")
        else: subprocess.run([sys.executable, os.path.join(ROOT, "scripts", "make_voice.py"), ep, "--hook"], check=True, cwd=ROOT)
    if not os.path.exists(os.path.join(ROOT, "assets", "voice", P["voice"])):
        sys.path.insert(0, os.path.join(ROOT, "scripts")); from check_script import hook_mora, HOOK_MORA
        hm = hook_mora((hn or {}).get("text") or [l for l in body.split("\n") if l.strip()][0])
        if hm > HOOK_MORA:
            sys.exit(f"{ep}: フックが{hm}拍で長すぎます（{HOOK_MORA}拍まで）。声を作る前に台本のフックを直してください。")
        if "--check" in sys.argv: print(f"{ep}: 声がまだ無い（本番で make_voice.py が作る）")
        else: subprocess.run([sys.executable, os.path.join(ROOT, "scripts", "make_voice.py"), ep], check=True, cwd=ROOT)
    print(f"{ep}: 絵{len(shots)}枚 本編{n}文/割り当て{len(P['body'])} 足りない絵{miss or 'なし'} 使わない絵{unused or 'なし'} → {'OK' if ok else 'NG'}")
    return ok

def fetch_painting():
    """本物の絵（src/〜.jpg）が無ければ、Wikimedia（著作権切れ）から取ってくる。"""
    import urllib.request, urllib.parse
    P = json.load(open(edit_plan, encoding="utf-8"))
    dst = os.path.join(ROOT, P["painting"])
    if os.path.exists(dst): return
    url = P.get("painting_url") or json.load(open(img_plan, encoding="utf-8"))["style_url"].split("?")[0]
    url = urllib.parse.quote(url, safe=":/?=&,()%") + "?width=1280"   # 大きい幅は失敗しやすい（12-08 本番側の修正に合わせる）
    try:
        data = urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "meiga-lab/1.0"}), timeout=120).read()
    except Exception as e:
        sys.exit(f"本物の絵を取れませんでした（{e}）。{P['painting']} に絵を置いてから、もう一度実行してください。")
    import io
    from PIL import Image
    try: Image.open(io.BytesIO(data)).verify()
    except Exception: sys.exit(f"取った絵が壊れていました。{P['painting']} に絵を置いてから、もう一度実行してください。")
    os.makedirs(os.path.dirname(dst), exist_ok=True); open(dst, "wb").write(data)   # 取れたときだけ保存
    w, h = Image.open(dst).size
    print(f"本物の絵を取得：{P['painting']}（{w}×{h}）" + ("　※小さい絵です。もっと大きい絵があれば置き換えてください" if max(w, h) < 1000 else ""))

if not check(): sys.exit(1)
if "--check" in sys.argv: sys.exit(0)
fetch_painting()
py = [sys.executable]
subprocess.run(py + [os.path.join(ROOT, "scripts", "make_images.py"), img_plan], check=True, cwd=ROOT)
# 同じ絵・似た絵の繰り返しがあれば、動画を作る前に止める（production_rules 4-6）
_ok = json.load(open(edit_plan, encoding="utf-8")).get("similar_ok")   # Ichiroが例外で許した回（その回の絵だけ。新しい回には書かない）
if subprocess.run(py + [os.path.join(ROOT, "scripts", "check_visuals.py"), ep], cwd=ROOT).returncode:
    if _ok: print(f"{ep}: 似すぎの不合格は例外で許可済み（{_ok}）→ 動画を作ります")
    else: sys.exit("繰り返しの決まりに合わないので、動画は作りません。上の指摘を直してから、もう一度実行してください。")
subprocess.run(py + ["-I", os.path.join(ROOT, "scripts", "build_episode.py"), edit_plan], check=True, cwd=ROOT)
