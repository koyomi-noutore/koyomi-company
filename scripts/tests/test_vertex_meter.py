import os, sys, json, tempfile, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
import vertex_meter as M
tmp = pathlib.Path(tempfile.mkdtemp())
M.USAGE = tmp / "vertex_usage.jsonl"; M.ALERTS = tmp / "image_budget.md"
calls = []
def fake_http(url, body, headers, timeout):
    calls.append(url)
    return {"candidates": [{"content": {"parts": [{"text": "x"}]}}], "usageMetadata": {"promptTokenCount": 600, "candidatesTokenCount": 1120}}
M._http = fake_http
M._token = lambda info: "tok"
import credentials
credentials.vertex_service_account = lambda *a, **k: {"project_id": "p", "client_email": "e", "private_key": "k"}
body = {"contents": [{"parts": [{"text": "hi"}]}]}
def expect_stop(label, f):
    n = len(calls)
    try:
        f(); print("NG（止まらなかった）", label); sys.exit(1)
    except SystemExit as e:
        print("OK 止まった:", label, "| HTTP回数の増え", len(calls) - n, "|", str(e)[:70])
        assert len(calls) == n
# 1 text model
for m in ("gemini-3.5-flash", "vertex:gemini-2.5-flash", "gemini-3.5-flash-lite"):
    expect_stop("文字のモデル " + m, lambda: M.generate_content(m, body))
# 2 12月の今の状態（上限は既定の20000円）
print("12月の使用額:", round(M.spend("2026-12")[0]), "円 / 上限", M.budget())
expect_stop("絵のモデル・12月・既定の上限", lambda: M.generate_content("gemini-3-pro-image", body))
# 3 上限の内なら通る（CEO承認で上げた想定）
os.environ["IMAGE_BUDGET_JPY"] = "100000"
r = M.generate_content("gemini-3-pro-image", body, run="test_run")
rows = [json.loads(l) for l in M.USAGE.read_text().splitlines()]
print("OK 通った: HTTP", len(calls), "回、記録", len(rows) - 1, "行（先頭は_meta）:", rows[-1])
assert len(rows) == 2 and "_meta" in rows[0]
# 4 上限を超えるなら止まる
os.environ["IMAGE_BUDGET_JPY"] = "10"
expect_stop("上限を超える（10円）", lambda: M.generate_content("gemini-3-pro-image", body))
# 5 meiga
os.environ.pop("IMAGE_BUDGET_JPY")
r = M.generate_content("gemini-3-pro-image", body, channel="meiga")
print("OK 名画の枠（5,000円）で通った。名画の使用額", round(M.spend(channel="meiga")[0]))
# 6 1月は再開できる
import datetime as dt
real = M.dt.datetime
class Fake(real):
    @classmethod
    def now(cls, tz=None): return real(2027, 1, 1, 9, 0, tzinfo=tz)
M.dt.datetime = Fake
used, _ = M.spend(); print("2027-01 の使用額", used)
n = len(calls); M.generate_content("gemini-3-pro-image", body, run="jan"); assert len(calls) == n + 1; print("OK 1月1日は通る")
M.dt.datetime = real
# 7 gemini_image 経由
import gemini_image as G
expect_stop("gemini_image.generate_batch 12月", lambda: (M.__setattr__("USAGE", tmp / "v2.jsonl"), G.generate_batch({"a": {"prompt": "x"}})))
print("all ok")
