"""Vertex AI（Google）の呼び出しの計測器・関所（2026-12-21 CEO決定。社則7-2）。

**Vertex への HTTP は、このファイルの `generate_content()` からしか出さない。**
- 呼んでよいのは「絵を作るモデル」だけ（ALLOWED_MODELS）。文字・音声のモデル（gemini-*-flash など）は、HTTP を出す前にエラーで止める。
- 呼ぶ前に、今月の使用額と上限を比べる。残りが足りなければ呼ばない（SystemExit）。
- 呼んだあと、公式の単価で金額（円）を出し、logs/vertex_usage.jsonl に1回ずつ記録する。

■ 単価と為替（金額の前提。変えたら下の定数と、ここの出典を直す）
  出典：Google Cloud「Vertex AI の料金（生成 AI）」https://cloud.google.com/vertex-ai/generative-ai/pricing
        gemini-3-pro-image（2026-12 時点の公開料金）：入力 $2.00／100万トークン、画像の出力 $120／100万トークン、
        文章・思考の出力 $12／100万トークン。1K・2K の画像1枚＝出力 1120 トークン（約 $0.134）、4K＝2000 トークン（約 $0.24）。
        （旧 scripts/image_budget.py の前提を引き継いだ。2026-12 の請求 72,856円との突き合わせは土曜の定例で行う）
  為替：1ドル = 155円（環境変数 IMAGE_JPY_PER_USD で上書き。記録の fx に毎回書く）。
  上書き：IMAGE_USD_PER_M_IN・IMAGE_USD_PER_M_OUT・IMAGE_USD_PER_M_TEXT_OUT。

■ 月の上限（円）：こよみ 20,000（環境変数 IMAGE_BUDGET_JPY）、名画 5,000（MEIGA_IMAGE_BUDGET_JPY）。
  上限の外で実行するのは CEO の承認があるときだけ。承認後、実行時だけ環境変数で上げる（プログラムの既定は変えない）。
  月の使用額＝ logs/vertex_usage.jsonl（2026-12-21〜）＋ それ以前の記録（logs/image_usage.jsonl と outputs/**/image_usage.jsonl。
  画像を作った呼び出しだけ数える）。新しい呼び出しは vertex_usage.jsonl にだけ書く（二重に数えない）。

■ 記録の形（1行1回）：time（JST）・model・channel（koyomi／meiga）・run（回のフォルダ名）・count（枚数）・yen・usd・fx・prompt_tokens・output_tokens・size
  先頭の行 {"_meta": ...} は単価・為替の控え（読むときは飛ばす）。

使い方：python3 scripts/vertex_meter.py [YYYY-MM]   … 月の使用額・残り・上限（呼び出しはしない）
        python3 scripts/vertex_meter.py audit        … scripts/・labs/ に、ここを通らない Vertex・Gemini の呼び出しが残っていないか調べる（残っていれば終了コード1）
"""
import base64
import datetime as dt
import json
import os
import re
import sys
import threading
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

ROOT = Path(__file__).resolve().parent.parent
USAGE = ROOT / "logs" / "vertex_usage.jsonl"
LEGACY_CENTRAL = ROOT / "logs" / "image_usage.jsonl"
ALERTS = ROOT / "logs" / "image_budget.md"
JST = dt.timezone(dt.timedelta(hours=9))

# 絵を作るモデルだけ（許可リスト）。文字のモデル（gemini-3.5-flash など）は通らない。
ALLOWED_MODELS = re.compile(r"^gemini-[0-9.]+-(pro|flash)-image(-preview)?$")
DEFAULT_BUDGET = {"koyomi": 20000.0, "meiga": 5000.0}
BUDGET_ENV = {"koyomi": "IMAGE_BUDGET_JPY", "meiga": "MEIGA_IMAGE_BUDGET_JPY"}

API = "https://aiplatform.googleapis.com/v1/projects/{project}/locations/{loc}/publishers/google/models/{model}:generateContent"
LOCATION = os.environ.get("VERTEX_LOCATION", "global")

_lock = threading.Lock()
_vtoken = {}


# ---------- 金額 ----------
def fx():
    return float(os.environ.get("IMAGE_JPY_PER_USD") or 155)


def prices():
    return (float(os.environ.get("IMAGE_USD_PER_M_IN") or 2.0),
            float(os.environ.get("IMAGE_USD_PER_M_OUT") or 120.0),
            float(os.environ.get("IMAGE_USD_PER_M_TEXT_OUT") or 12.0))


def cost_usd(prompt_tokens, output_tokens, thought_tokens=0):
    pin, pout, ptxt = prices()
    return (prompt_tokens or 0) * pin / 1e6 + (output_tokens if output_tokens is not None else 1120) * pout / 1e6 + (thought_tokens or 0) * ptxt / 1e6


def estimate_yen(size="2K"):
    """呼ぶ前の見積り（画像1枚）。入力は約 600 トークンと置く。"""
    out = 2000 if str(size).upper() == "4K" else 1120
    return cost_usd(600, out) * fx()


def budget(channel="koyomi"):
    return float(os.environ.get(BUDGET_ENV[channel]) or DEFAULT_BUDGET[channel])


# ---------- 記録の読み書き ----------
def _legacy_cost_yen(rec):
    """以前の記録（image_usage.jsonl）の1回分。画像を作った呼び出しだけ数える（size が "-"・無いものは文字の呼び出し）。"""
    if rec.get("size") in ("-", None):
        return 0.0
    pin, pout, _ = prices()
    usd = (rec.get("prompt_tokens") or 0) * pin / 1e6 + (rec.get("output_tokens") or 1120) * pout / 1e6
    if rec.get("batch"):
        usd /= 2
    return usd * fx()


def _month_of(t):
    return dt.datetime.fromisoformat(t).astimezone(JST).strftime("%Y-%m")


def _read_jsonl(p):
    if not p.exists():
        return
    for ln in p.read_text(encoding="utf-8").splitlines():
        try:
            r = json.loads(ln)
        except Exception:
            continue
        if isinstance(r, dict) and "_meta" not in r:
            yield r


def legacy_records():
    """2026-12-21 より前の記録（重なりは時刻・トークン数・key で1つに）。"""
    seen, out = set(), []
    for p in [LEGACY_CENTRAL] + sorted(ROOT.glob("outputs/**/image_usage.jsonl")):
        for r in _read_jsonl(p):
            k = (r.get("time"), r.get("prompt_tokens"), r.get("output_tokens"), r.get("key"))
            if not r.get("time") or k in seen:
                continue
            seen.add(k)
            r["_yen"] = _legacy_cost_yen(r)
            r["_file"] = str(p.relative_to(ROOT))
            out.append(r)
    return out


def spend(month=None, channel="koyomi"):
    """今月（JST）の使用額（円）と、その記録。こよみの以前の記録は channel=koyomi として数える。"""
    month = month or dt.datetime.now(JST).strftime("%Y-%m")
    rs = []
    if channel == "koyomi":
        rs += [r for r in legacy_records() if _month_of(r["time"]) == month and r["_yen"] > 0]
    for r in _read_jsonl(USAGE):
        if r.get("channel", "koyomi") == channel and r.get("time") and _month_of(r["time"]) == month:
            r["_yen"] = float(r.get("yen") or 0)
            r["_file"] = "logs/vertex_usage.jsonl"
            rs.append(r)
    return sum(r["_yen"] for r in rs), rs


def _alerted(month, kind, channel):
    key = f"| {month} | {kind} |"
    return ALERTS.exists() and any(ln.startswith(key) and f"［{channel}］" in ln for ln in ALERTS.read_text(encoding="utf-8").splitlines())


def _alert(month, kind, channel, used, msg):
    if not ALERTS.exists():
        ALERTS.write_text("# 画像の予算の知らせ（scripts/vertex_meter.py。CEOへの報告に含める）\n\n| 月 | 種類 | 日時 | 使用額 | 内容 |\n|---|---|---|---|---|\n", encoding="utf-8")
    now = dt.datetime.now(JST).strftime("%Y-%m-%d %H:%M")
    with open(ALERTS, "a", encoding="utf-8") as f:
        f.write(f"| {month} | {kind} | {now} | {used:,.0f}円／{budget(channel):,.0f}円 | ［{channel}］{msg} |\n")


def check(channel="koyomi", size="2K", n=1):
    """呼ぶ直前：今月の使用額＋これからの見積りが上限を超えるなら止める。8割を超えたら一度だけ報告。"""
    month = dt.datetime.now(JST).strftime("%Y-%m")
    used, _ = spend(month, channel)
    b, est = budget(channel), estimate_yen(size) * n
    if used + est > b:
        if not _alerted(month, "上限", channel):
            _alert(month, "上限", channel, used, "上限に来たので絵づくりを止めた。CEOに報告する")
        raise SystemExit(f"絵の予算が足りません（{channel}・{month}：使用済み {used:,.0f}円＋次の呼び出し約{est:,.0f}円 > 上限 {b:,.0f}円）。"
                         "呼びません。上限の外で行うのは CEO の承認があるときだけです（社則7-2）。")
    if used >= b * 0.8 and not _alerted(month, "8割", channel):
        _alert(month, "8割", channel, used, "8割を超えた。CEOに報告する")
        print(f"【報告】絵の予算の8割を超えました（{channel}・{month}：{used:,.0f}円／{b:,.0f}円）。CEOに報告してください。", file=sys.stderr)


def record(model, channel, run, size, usage, count=1):
    """1回の呼び出しを logs/vertex_usage.jsonl に書く。戻り値は記録の dict。"""
    pt, ot, th = usage.get("promptTokenCount"), usage.get("candidatesTokenCount"), usage.get("thoughtsTokenCount")
    usd = cost_usd(pt, ot, th)
    rec = {"time": dt.datetime.now(JST).isoformat(timespec="seconds"), "model": model, "channel": channel, "run": run,
           "count": count, "yen": round(usd * fx(), 2), "usd": round(usd, 5), "fx": fx(), "size": size,
           "prompt_tokens": pt, "output_tokens": ot}
    with _lock:
        USAGE.parent.mkdir(parents=True, exist_ok=True)
        new = not USAGE.exists()
        with open(USAGE, "a", encoding="utf-8") as f:
            if new:
                pin, pout, ptxt = prices()
                f.write(json.dumps({"_meta": {"note": "scripts/vertex_meter.py の先頭に出典。yen は呼び出しごとの概算",
                                              "usd_per_M_in": pin, "usd_per_M_image_out": pout, "usd_per_M_text_out": ptxt,
                                              "jpy_per_usd": fx()}}, ensure_ascii=False) + "\n")
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")
    return rec


# ---------- 認証と HTTP（Vertex への唯一の出口） ----------
def _token(info):
    """サービスアカウントで署名した JWT をアクセストークンに交換する（1時間有効）。"""
    import time
    from credentials import rs256_sign
    if _vtoken.get("exp", 0) > time.time() + 60:
        return _vtoken["tok"]
    b64 = lambda b: base64.urlsafe_b64encode(b).rstrip(b"=")
    now = int(time.time())
    head = b64(json.dumps({"alg": "RS256", "typ": "JWT"}).encode())
    claim = b64(json.dumps({"iss": info["client_email"], "scope": "https://www.googleapis.com/auth/cloud-platform",
                            "aud": "https://oauth2.googleapis.com/token", "iat": now, "exp": now + 3600}).encode())
    sig = b64(rs256_sign(info["private_key"], head + b"." + claim))
    data = ("grant_type=urn%3Aietf%3Aparams%3Aoauth%3Agrant-type%3Ajwt-bearer&assertion=" + (head + b"." + claim + b"." + sig).decode()).encode()
    req = urllib.request.Request("https://oauth2.googleapis.com/token", data=data, headers={"Content-Type": "application/x-www-form-urlencoded"})
    with urllib.request.urlopen(req, timeout=60) as r:
        res = json.load(r)
    _vtoken.update(tok=res["access_token"], exp=now + int(res.get("expires_in", 3600)))
    return _vtoken["tok"]


def _http(url, body, headers, timeout):
    """HTTP を出す唯一の場所（テストではここを差し替える）。"""
    req = urllib.request.Request(url, data=json.dumps(body).encode(), headers=headers)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.load(r)


def _run_name():
    p = os.environ.get("KOYOMI_IMAGE_USAGE_LOG")
    return Path(p).resolve().parent.name if p else os.environ.get("KOYOMI_RUN", "-")


def generate_content(model, body, *, channel=None, run=None, size="2K", timeout=300):
    """Vertex の generateContent を呼ぶ唯一の関数。許可リスト→予算→HTTP→記録の順。戻り値は API の JSON。"""
    channel = channel or os.environ.get("KOYOMI_CHANNEL", "koyomi")
    if channel not in BUDGET_ENV:
        raise SystemExit(f"channel は koyomi か meiga です（{channel}）")
    m = str(model).replace("vertex:", "")
    if not ALLOWED_MODELS.match(m):
        raise SystemExit(f"Vertex に送ってよいのは絵を作るモデルだけです（社則7-2）。「{m}」は呼びません。"
                         "文字起こしは Whisper、チェックはプログラム＋Claude、コメントの下書きは Claude が行います。")
    check(channel, size)
    from credentials import vertex_service_account
    info = vertex_service_account()
    b = json.loads(json.dumps(body))
    for c in b.get("contents", []):
        c.setdefault("role", "user")
        for p in c.get("parts", []):
            if "inline_data" in p:
                d = p.pop("inline_data")
                p["inlineData"] = {"mimeType": d["mime_type"], "data": d["data"]}
    url = API.format(project=info["project_id"], loc=LOCATION, model=m)
    res = _http(url, b, {"Content-Type": "application/json", "Authorization": "Bearer " + _token(info)}, timeout)
    record(m, channel, run or _run_name(), size, res.get("usageMetadata", {}))
    return res


def audit():
    """ここ以外に、Vertex・Gemini へ HTTP を出す書き方が無いか調べる。"""
    pat = re.compile(r"generativelanguage\.googleapis|aiplatform\.googleapis|google\.generativeai|google\.genai|vertexai|(?<!vertex_meter\.)generate_content\(|gemini_key\(|"
                     r"GEMINI_API_KEY|gemini-[0-9.]+-(?:flash|pro)(?!-image)")
    bad = []
    for base in (ROOT / "scripts", ROOT / "labs"):
        for p in base.rglob("*.py") if base.exists() else []:
            if p.name == "vertex_meter.py" or "tests" in p.parts:   # テストは偽の呼び出しをわざと書いている
                continue
            for n, ln in enumerate(p.read_text(encoding="utf-8", errors="ignore").splitlines(), 1):
                code = ln.split("#")[0]
                if pat.search(code) and not code.lstrip().startswith(('"', "'")) and "def gemini_key" not in code:
                    bad.append(f"{p.relative_to(ROOT)}:{n}: {ln.strip()[:100]}")
    print("\n".join(bad) if bad else "OK：vertex_meter.py 以外に、Vertex・Gemini を呼ぶ書き方はありません")
    return not bad


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "audit":
        sys.exit(0 if audit() else 1)
    month = sys.argv[1] if len(sys.argv) > 1 else dt.datetime.now(JST).strftime("%Y-%m")
    for ch in ("koyomi", "meiga"):
        used, rs = spend(month, ch)
        print(f"{month} {ch}：{len(rs)} 枚、{used:,.0f}円／上限 {budget(ch):,.0f}円（残り {budget(ch) - used:,.0f}円）。次の1枚の見積り 約{estimate_yen():,.0f}円")
