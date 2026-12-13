"""画像づくりの月の予算（2026-12-13 CEO決定：画像の予算は月1万円）。

- 上限は環境変数 IMAGE_BUDGET_JPY（無いときは 10000）。
- 月の使用額が 8 割を超えたら報告（logs/image_budget.md に1行・画面に表示）。上限に来たら画像づくりを止める（SystemExit）。
- 費用は、画像を作るたびの記録（トークン数）から計算する（scripts/gemini_image.py の _log_usage）：
    記録の場所：logs/image_usage.jsonl（全部の呼び出し・2026-12-13〜）と、各回の outputs/<回>/image_usage.jsonl（それ以前）。
    料金（Vertex AI の gemini-3-pro-image、2026-12 時点の公開料金・概算）：入力 $2.00／100万トークン、出力（画像）$120／100万トークン
      → 1K・2K の画像1枚（出力 1120 トークン）で約 $0.134、4K（2000 トークン）で約 $0.24。バッチは半額。
    為替は環境変数 IMAGE_JPY_PER_USD（無いときは 155）。料金が変わったら IMAGE_USD_PER_M_IN・IMAGE_USD_PER_M_OUT で上書きする。
  文字起こしなど画像を作らない呼び出し（size が "-"）は数えない。

使い方：python3 scripts/image_budget.py            → 今月の使用額・残り・1本あたりの目安
        python3 scripts/image_budget.py 2026-11    → その月
"""
import datetime as dt
import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CENTRAL = ROOT / "logs" / "image_usage.jsonl"
ALERTS = ROOT / "logs" / "image_budget.md"
JST = dt.timezone(dt.timedelta(hours=9))


def budget():
    return float(os.environ.get("IMAGE_BUDGET_JPY") or 10000)


def yen_per_usd():
    return float(os.environ.get("IMAGE_JPY_PER_USD") or 155)


def cost_jpy(rec):
    """1回の呼び出しの費用（円）。"""
    if rec.get("size") in ("-", None):
        return 0.0
    pin = float(os.environ.get("IMAGE_USD_PER_M_IN") or 2.0)
    pout = float(os.environ.get("IMAGE_USD_PER_M_OUT") or 120.0)
    usd = (rec.get("prompt_tokens") or 0) * pin / 1e6 + (rec.get("output_tokens") or 1120) * pout / 1e6
    if rec.get("batch"):
        usd /= 2
    return usd * yen_per_usd()


def records():
    """全部の記録（重なりは時刻・トークン数で1つに）。"""
    seen, out = set(), []
    files = [CENTRAL] + sorted(ROOT.glob("outputs/**/image_usage.jsonl"))
    for p in files:
        if not p.exists():
            continue
        for ln in p.read_text(encoding="utf-8").splitlines():
            try:
                r = json.loads(ln)
            except Exception:
                continue
            k = (r.get("time"), r.get("prompt_tokens"), r.get("output_tokens"), r.get("key"))
            if k in seen:
                continue
            seen.add(k)
            r["_file"] = str(p.relative_to(ROOT))
            out.append(r)
    return out


def month_of(r):
    t = dt.datetime.fromisoformat(r["time"]).astimezone(JST)
    return t.strftime("%Y-%m")


def spend(month=None):
    month = month or dt.datetime.now(JST).strftime("%Y-%m")
    rs = [r for r in records() if r.get("time") and month_of(r) == month]
    return sum(cost_jpy(r) for r in rs), rs


def _alerted(month, kind):
    return ALERTS.exists() and f"| {month} | {kind} |" in ALERTS.read_text(encoding="utf-8")


def _alert(month, kind, used, msg):
    if not ALERTS.exists():
        ALERTS.write_text("# 画像の予算の知らせ（scripts/image_budget.py。CEOへの報告に含める）\n\n| 月 | 種類 | 日時 | 使用額 | 内容 |\n|---|---|---|---|---|\n", encoding="utf-8")
    now = dt.datetime.now(JST).strftime("%Y-%m-%d %H:%M")
    with open(ALERTS, "a", encoding="utf-8") as f:
        f.write(f"| {month} | {kind} | {now} | {used:,.0f}円／{budget():,.0f}円 | {msg} |\n")


def check():
    """画像を作る直前に呼ぶ（gemini_image.py）。上限なら止める。8割を超えたら一度だけ報告。"""
    month = dt.datetime.now(JST).strftime("%Y-%m")
    used, _ = spend(month)
    b = budget()
    if used >= b:
        if not _alerted(month, "上限"):
            _alert(month, "上限", used, "上限に来たので画像づくりを止めた。CEOに報告する")
        raise SystemExit(f"画像の予算の上限です（今月 {used:,.0f}円／{b:,.0f}円）。画像づくりを止めます。CEOに報告してください（2026-12-13 CEO決定）")
    if used >= b * 0.8 and not _alerted(month, "8割"):
        _alert(month, "8割", used, "8割を超えた。CEOに報告する")
        print(f"【報告】画像の予算の8割を超えました（今月 {used:,.0f}円／{b:,.0f}円）。CEOに報告してください。", file=sys.stderr)


def log_central(rec):
    """gemini_image.py の _log_usage から呼ぶ：全部の呼び出しを logs/image_usage.jsonl にも書く（予算の計算用）。"""
    CENTRAL.parent.mkdir(parents=True, exist_ok=True)
    with open(CENTRAL, "a", encoding="utf-8") as f:
        f.write(json.dumps(rec) + "\n")


if __name__ == "__main__":
    month = sys.argv[1] if len(sys.argv) > 1 else dt.datetime.now(JST).strftime("%Y-%m")
    used, rs = spend(month)
    imgs = [r for r in rs if r.get("size") not in ("-", None)]
    per = (used / len(imgs)) if imgs else cost_jpy({"size": "2K", "prompt_tokens": 520, "output_tokens": 1120})
    by = {}
    for r in imgs:
        f = r["_file"].split("/")[1] if r["_file"].startswith("outputs/") else "（全体の記録）"
        by[f] = by.get(f, 0) + cost_jpy(r)
    print(f"{month}：画像 {len(imgs)} 枚、{used:,.0f}円／上限 {budget():,.0f}円（残り {budget() - used:,.0f}円）。1枚 約{per:,.1f}円")
    for f, y in sorted(by.items(), key=lambda x: -x[1])[:15]:
        print(f"  {f}: {y:,.0f}円")
