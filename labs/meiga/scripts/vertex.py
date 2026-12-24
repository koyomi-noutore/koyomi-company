"""名画の絵づくり（Vertex の画像モデル）の共通部品。2026-12-25 から HTTP は scripts/vertex_meter.py（社則7-2）を通す。
上限は2つ：通算 BUDGET_JPY（Ichiro承認）と、月の上限（社則7-2：名画 5,000円）。記録は cost_log.md と logs/vertex_usage.jsonl。
認証は vertex_meter が環境変数 VERTEX_SA_KEY_B64 からメモリ上でだけ読む。Veo（動画）は止めた。
"""
import os, json, base64, time, datetime, re
import sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))), "scripts"))
import vertex_meter  # koyomi-company の計測器・関所（Vertex への唯一の出口）

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
COST_LOG = os.path.join(ROOT, "cost_log.md")
BUDGET_JPY = 8500          # Ichiro承認：2026-11-27 に3,000円、12-04 に5,000円、12-07 に8,500円へ引き上げ
USD_JPY = 150
PRICE = {                  # 2026-11 時点の調べ（USD）
    "gemini-3-pro-image": 0.134,        # 1K/2K 1枚
    "veo-3.1-fast-generate-001": 0.10,  # 720p・音あり 1秒
    "veo-3.1-generate-001": 0.40,       # 標準版 720p・音あり 1秒
}
def spent_jpy():
    if not os.path.exists(COST_LOG):
        return 0
    return sum(int(m) for m in re.findall(r"\|\s*(\d+)円\s*\|\s*$", open(COST_LOG).read(), re.M))

PIECE = None  # 1本ごとの上限：("記録の内容に含まれる語", 円)。例 ("モナ・リザ", 1500)

def spent_piece(tag):
    if not os.path.exists(COST_LOG):
        return 0
    return sum(int(m) for ln in open(COST_LOG) if tag in ln for m in re.findall(r"\|\s*(\d+)円\s*\|\s*$", ln))

def _check(usd):
    jpy = round(usd * USD_JPY)
    if spent_jpy() + jpy > BUDGET_JPY:
        raise SystemExit(f"予算の上限 {BUDGET_JPY}円 を超えるので止めます（使用済み {spent_jpy()}円、今回 {jpy}円）")
    if PIECE and spent_piece(PIECE[0]) + jpy > PIECE[1]:
        raise SystemExit(f"この1本の上限 {PIECE[1]}円 を超えるので止めます（{PIECE[0]} 使用済み {spent_piece(PIECE[0])}円、今回 {jpy}円）")
    return jpy

def _log(what, model, qty, jpy, note=""):
    new = not os.path.exists(COST_LOG)
    with open(COST_LOG, "a") as f:
        if new:
            f.write("# 名画試作の費用記録\n\n上限 3,000円（2026-11-27 Ichiro承認）。1ドル=150円で換算。単価は調べた値の見込みで、正式な金額はGoogle Cloudの請求で確認する。\n\n")
            f.write("| 日時 | 内容 | モデル | 量 | 金額 |\n|---|---|---|---|---|\n")
        now = datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=9))).strftime("%Y-%m-%d %H:%M")
        f.write(f"| {now} | {what}{('（' + note + '）') if note else ''} | {model} | {qty} | {jpy}円 |\n")

def _small_jpeg(path, side=1024):
    """参考画像は長い辺1024pxのJPEGにして送る（大きいPNGのままだと 429 が続いた）。"""
    import io
    from PIL import Image
    im = Image.open(path).convert("RGB"); im.thumbnail((side, side))
    b = io.BytesIO(); im.save(b, "JPEG", quality=90)
    return base64.b64encode(b.getvalue()).decode()

def month_jpy(month=None):
    """今月（日本時間）の名画の使用額（cost_log.md の記録の合計）。"""
    month = month or datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=9))).strftime("%Y-%m")
    if not os.path.exists(COST_LOG):
        return 0
    return sum(int(m) for ln in open(COST_LOG, encoding="utf-8") if ln.startswith(f"| {month}-")
               for m in re.findall(r"\|\s*(\d+)円\s*\|\s*$", ln))


def _check_month(jpy):
    """社則7-2（2026-12-21 CEO決定）：名画の絵は月 5,000円まで（MEIGA_IMAGE_BUDGET_JPY で上書き。上げるのはCEOの承認後だけ）。"""
    cap = vertex_meter.budget("meiga")
    used = month_jpy()
    if used + jpy > cap:
        raise SystemExit(f"名画の今月の絵の上限 {cap:,.0f}円 を超えるので止めます（今月の使用済み {used:,}円、今回 {jpy}円）。CEOの承認が必要です")


def image(prompt, out_path, refs=(), aspect="9:16", what="画像", size=None, ref_side=1024):
    """Gemini 3 Pro Image で1枚作る。refs は参考画像（画風の手本）のパス。
    2026-12-25：HTTP は koyomi-company の scripts/vertex_meter.py だけから出す（社則7-2）。
    記録は logs/vertex_usage.jsonl（channel=meiga）と、これまでどおり cost_log.md の両方に書く。"""
    import urllib.error
    m = "gemini-3-pro-image"; jpy = _check(PRICE[m]); _check_month(jpy)
    parts = [{"inlineData": {"mimeType": "image/jpeg", "data": _small_jpeg(p, ref_side)}} for p in refs]
    parts.append({"text": prompt})
    body = {"contents": [{"role": "user", "parts": parts}],
            "generationConfig": {"responseModalities": ["IMAGE"], "imageConfig": dict({"aspectRatio": aspect}, **({"imageSize": size} if size else {}))}}
    for wait in (20, 40, 60, 90, 120, 0):  # 429（共有の枠が混んでいる）は待って再試行
        try:
            res = vertex_meter.generate_content(m, body, channel="meiga", run=what, size=size or "1K")
            break
        except urllib.error.HTTPError as e:
            if e.code != 429 or not wait:
                raise RuntimeError(f"image {e.code}: {e.read()[:300]!r}")
            print("429: 待って再試行", wait, "秒"); time.sleep(wait)
    for c in res.get("candidates", []):
        for p in c.get("content", {}).get("parts", []):
            if "inlineData" in p:
                open(out_path, "wb").write(base64.b64decode(p["inlineData"]["data"]))
                _log(what, m, "1枚", jpy)
                return out_path
    _log(what, m, "1枚", jpy, "画像が返らず")
    raise RuntimeError("画像が返らなかった: " + json.dumps(res)[:300])


def video(*a, **k):
    """Veo（動画生成）は止めた（2026-12-25）。社則7-2で Vertex に送ってよいのは「絵を作る」呼び出しだけで、
    vertex_meter の許可リストに Veo は無い。使うときは、先にCEOの承認を取り、vertex_meter に Veo の単価と許可を足す。"""
    raise SystemExit("Veo は止めています（社則7-2）。使う場合はCEOの承認を取ってから vertex_meter に足してください")
