"""コメント返信の仕組み（2026-12-17 CEO決定。社則4章「コメントへの対応」）。

Googleスプレッドシート「こよみ_コメント返信」（ID は scripts/comment_sheet.json）に、YouTube の新しいコメントを足し、
こよみ先生としての返信の下書きは **Claude（作業するエージェント）が書く**（2026-12-21 社則7-2：Gemini など外部AIは使わない）。CEO が「送る」に✓を付けた行だけを、
翌朝に comments.insert で送る。「CEOの返信」に書いてあれば、そちらを送る。

  タブ「返信」 A 受付日時 / B 動画 / C コメントID / D 書いた人 / E コメント / F 返信の下書き（AI）
              G CEOの返信（直す時だけ） / H 送る（✓） / I 送った日時 / J 種類

決まり：
  - 同じコメントIDは二度足さない（シートのC列で照合）。チャンネル自身のコメントと、チャンネルが返信済みのスレッドは足さない。
  - 下書きは丁寧語・敬語で1〜2文。効果を約束しない・リンクを貼らない・個人のことに踏み込まない。
    苦情・健康の相談・個人の事情・判断に迷うもの・スパムは、下書きの頭に【CEO判断】。
  - 送るのは H が✓（チェック）で I が空（または「失敗」）の行だけ。送ったら I に日時。リンクを含む返信は送らない。
  - CEO が直した返信（G）は、送ったときに knowledge/comment-replies.md の「お手本」に足す（次の下書きで読む）。
  - ハート（高評価）は YouTube Data API では付けられない。CEO が Studio で付ける（README）。
  - 認証：YouTube は youtube_upload.access_token()（送信には youtube.force-ssl が要る）、
    Sheets は schedule_sync.sheets_token()（VERTEX_SA_KEY_B64 のサービスアカウント）。値は表示・保存しない。

使い方:
  python3 scripts/comment_replies.py setup             # 見出し・書式（初回だけ。何度実行しても同じ）
  python3 scripts/comment_replies.py fetch             # 直近3日の新しいコメントをシートに足す（下書きは空。--days N / --all）
  python3 scripts/comment_replies.py pending           # 下書きが空の行を、書き方の決まり（社則4章・お手本）つきで出す（Claude が読む）
  python3 scripts/comment_replies.py apply <json>      # Claude が書いた下書き [{"id":コメントID,"kind":種類,"draft":下書き}] をシートに入れる
  python3 scripts/comment_replies.py send [--dry-run]  # ✓の行を送る
  python3 scripts/comment_replies.py daily             # 毎朝：send → fetch（どちらかが失敗しても、もう一方は動かす）。下書きは Claude が pending→apply で入れる
  python3 scripts/comment_replies.py scope             # 今の認証で送れるか（youtube.force-ssl の有無）
"""
import argparse
import datetime as dt
import json
import re
import sys
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from schedule_sync import sheets_token, call, JST  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
CONF = Path(__file__).parent / "comment_sheet.json"
GUIDE = ROOT / "knowledge" / "comment-replies.md"
TAB = "返信"
HEAD = ["受付日時", "動画", "コメントID", "書いた人", "コメント", "返信の下書き（AI）",
        "CEOの返信（直す時だけ）", "送る（✓）", "送った日時", "種類"]
KINDS = ["お礼", "答え合わせ", "意見", "質問", "その他"]
WIDTHS = [120, 220, 110, 130, 320, 340, 300, 70, 120, 90]
CEO_TAG = "【CEO判断】"
YT = "https://www.googleapis.com/youtube/v3/"
SHEETS = "https://sheets.googleapis.com/v4/spreadsheets/"
FORCE_SSL = "https://www.googleapis.com/auth/youtube.force-ssl"
NG_WORDS = ["認知症", "予防", "効果", "効く", "治", "改善", "病気", "薬", "http", "www.", ".com", ".jp"]


# ---------- 共通 ----------
def sheet_id():
    if not CONF.exists():
        sys.exit("scripts/comment_sheet.json がありません（シートのIDを保存してから）")
    return json.loads(CONF.read_text())["spreadsheet_id"]


def yt(path, tok, body=None, method=None):
    req = urllib.request.Request(YT + path, headers={"Authorization": "Bearer " + tok, "Content-Type": "application/json"},
                                 data=json.dumps(body).encode() if body is not None else None, method=method)
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.load(r)


def has_force_ssl(tok):
    with urllib.request.urlopen("https://oauth2.googleapis.com/tokeninfo?access_token=" + tok, timeout=30) as r:
        return FORCE_SSL in json.load(r).get("scope", "").split()


def lit(s):
    """USER_ENTERED で書くときに、コメントの文が式・数字・日付に化けないようにする（先頭の ' は表示されない）。"""
    return "'" + str(s) if s != "" else ""


def rows(sid, tok):
    return call(SHEETS + sid + "/values/" + urllib.parse.quote(f"'{TAB}'!A2:J") + "?dateTimeRenderOption=FORMATTED_STRING",
                tok).get("values", [])


def tab_id(sid, tok):
    meta = call(SHEETS + sid + "?fields=sheets.properties", tok)
    for s in meta["sheets"]:
        if s["properties"]["title"] == TAB:
            return s["properties"]["sheetId"], False
    return meta["sheets"][0]["properties"]["sheetId"], True   # 初回：最初のタブ（シート1）を「返信」にする


# ---------- setup ----------
def setup():
    sid, tok = sheet_id(), sheets_token()
    gid, rename = tab_id(sid, tok)
    reqs = []
    if rename:
        reqs.append({"updateSheetProperties": {"properties": {"sheetId": gid, "title": TAB}, "fields": "title"}})
    reqs += [
        {"updateSheetProperties": {"properties": {"sheetId": gid, "gridProperties": {"frozenRowCount": 1}},
                                   "fields": "gridProperties.frozenRowCount"}},
        {"repeatCell": {"range": {"sheetId": gid, "startRowIndex": 0, "endRowIndex": 1},
                        "cell": {"userEnteredFormat": {"textFormat": {"bold": True}, "backgroundColor": {"red": .93, "green": .89, "blue": .8},
                                                       "wrapStrategy": "WRAP", "verticalAlignment": "MIDDLE"}},
                        "fields": "userEnteredFormat(textFormat,backgroundColor,wrapStrategy,verticalAlignment)"}},
        {"repeatCell": {"range": {"sheetId": gid, "startRowIndex": 1, "startColumnIndex": 4, "endColumnIndex": 7},
                        "cell": {"userEnteredFormat": {"wrapStrategy": "WRAP", "verticalAlignment": "TOP"}},
                        "fields": "userEnteredFormat(wrapStrategy,verticalAlignment)"}},
        {"repeatCell": {"range": {"sheetId": gid, "startRowIndex": 1, "startColumnIndex": 6, "endColumnIndex": 7},
                        "cell": {"userEnteredFormat": {"backgroundColor": {"red": 1, "green": .98, "blue": .85}}},
                        "fields": "userEnteredFormat.backgroundColor"}},
        {"repeatCell": {"range": {"sheetId": gid, "startRowIndex": 1, "startColumnIndex": 0, "endColumnIndex": 1},
                        "cell": {"userEnteredFormat": {"numberFormat": {"type": "DATE_TIME", "pattern": "yyyy-mm-dd hh:mm"}}},
                        "fields": "userEnteredFormat.numberFormat"}},
        {"setDataValidation": {"range": {"sheetId": gid, "startRowIndex": 1, "startColumnIndex": 9, "endColumnIndex": 10},
                               "rule": {"condition": {"type": "ONE_OF_LIST", "values": [{"userEnteredValue": k} for k in KINDS]},
                                        "showCustomUi": True, "strict": False}}},
    ]
    for i, w in enumerate(WIDTHS):
        reqs.append({"updateDimensionProperties": {"range": {"sheetId": gid, "dimension": "COLUMNS", "startIndex": i, "endIndex": i + 1},
                                                   "properties": {"pixelSize": w}, "fields": "pixelSize"}})
    # 条件付き書式：送った行は灰色、【CEO判断】は薄い赤（何度実行しても増えないよう、いったん消してから足す）
    meta = call(SHEETS + sid + "?fields=sheets(properties.sheetId,conditionalFormats)", tok)
    n = next((len(s.get("conditionalFormats", [])) for s in meta["sheets"] if s["properties"]["sheetId"] == gid), 0)
    reqs += [{"deleteConditionalFormatRule": {"sheetId": gid, "index": 0}} for _ in range(n)]
    rng = [{"sheetId": gid, "startRowIndex": 1, "startColumnIndex": 0, "endColumnIndex": 10}]
    reqs += [
        {"addConditionalFormatRule": {"index": 0, "rule": {"ranges": rng, "booleanRule": {
            "condition": {"type": "CUSTOM_FORMULA", "values": [{"userEnteredValue": '=AND($I2<>"",LEFT($I2,2)<>"失敗")'}]},
            "format": {"backgroundColor": {"red": .9, "green": .9, "blue": .9}, "textFormat": {"foregroundColor": {"red": .45, "green": .45, "blue": .45}}}}}}},
        {"addConditionalFormatRule": {"index": 1, "rule": {"ranges": [{"sheetId": gid, "startRowIndex": 1, "startColumnIndex": 5, "endColumnIndex": 6}],
            "booleanRule": {"condition": {"type": "TEXT_STARTS_WITH", "values": [{"userEnteredValue": CEO_TAG}]},
                            "format": {"backgroundColor": {"red": .99, "green": .86, "blue": .86}}}}}},
    ]
    call(SHEETS + sid + ":batchUpdate", tok, {"requests": reqs})
    call(SHEETS + sid + "/values/" + urllib.parse.quote(f"'{TAB}'!A1:J1") + "?valueInputOption=RAW", tok,
         {"values": [HEAD]}, method="PUT")
    print(f"見出しと書式を設定しました: https://docs.google.com/spreadsheets/d/{sid}/edit")


# ---------- fetch ----------
def threads(tok, since):
    ch = yt("channels?part=id&mine=true", tok)["items"][0]["id"]
    out, page = [], ""
    while True:
        r = yt(f"commentThreads?part=snippet,replies&allThreadsRelatedToChannelId={ch}&maxResults=100&order=time&textFormat=plainText"
               + (f"&pageToken={page}" if page else ""), tok)
        stop = False
        for it in r["items"]:
            s = it["snippet"]["topLevelComment"]["snippet"]
            t = dt.datetime.fromisoformat(s["publishedAt"].replace("Z", "+00:00")).astimezone(JST)
            if since and t < since:
                stop = True
                break
            if s.get("authorChannelId", {}).get("value") == ch:
                continue   # チャンネル自身のコメント
            reps = it.get("replies", {}).get("comments", [])
            if any(c["snippet"].get("authorChannelId", {}).get("value") == ch for c in reps):
                continue   # もう返信済み（CEOが手で返したものなど）
            out.append({"id": it["id"], "video": s["videoId"], "time": t, "author": s["authorDisplayName"],
                        "text": s.get("textOriginal") or s.get("textDisplay", "")})
        page = r.get("nextPageToken")
        if stop or not page:
            return out


def video_titles(tok, ids):
    got = {}
    ids = list(dict.fromkeys(ids))
    for i in range(0, len(ids), 50):
        for v in yt("videos?part=snippet&id=" + ",".join(ids[i:i + 50]), tok)["items"]:
            got[v["id"]] = v["snippet"]["title"]
    return got


RULES = """決まり（必ず守る）：
- 丁寧語・敬語で、1〜2文。短く、あたたかく。視聴者をほめる。間違いを責めない。絵文字は使わないか、1つまで。
- 効果を約束しない（「認知症予防」「脳が若返る」「効果」「改善」など健康・医学の言葉を使わない。「頭の体操」はよい）。
- リンク・URL・他の動画の名前を書かない。
- 個人のこと（年齢・住まい・家族・体調・寂しさなど）に踏み込まない。書いてあっても深く聞き返さない。
- 子どもらしいコメントにも、明るくやさしく返す。ただし言葉づかいは必ず「です・ます」（「ありがとう」「来てね」のようなくだけた言い方にしない）。
- 答え（違いの場所など）を書いてくれた人には、合っているかを断定せず「見つけてくださってありがとうございます」のように返す。
- 意味のわからない短いコメント（「か」「つ」など）には、見てくれたお礼を短く返す。
- 日本語以外のコメントにも日本語で返す（短く、やさしく）。
- 約束（「次は○○を作ります」など）をしない。
- 次のものは draft の頭に「【CEO判断】」を付ける：苦情・批判、健康や病気の相談、個人の事情（寂しさ・家族・介護の悩みなど）、要望への約束が要るもの、スパム・攻撃・宣伝、判断に迷うもの。

種類（kind）は「お礼」「答え合わせ」「意見」「質問」「その他」のどれか一つ。
- お礼：ほめ言葉・感謝・楽しかった
- 答え合わせ：答え・正解数・見つけた報告
- 意見：簡単すぎ・難しい・要望など
- 質問：問いかけ
- その他：上のどれでもない（意味のわからないもの、スパムなど）
"""

PENDING_NOTE = "答えは JSON の配列だけ。各要素は {\"id\": コメントID, \"kind\": 種類, \"draft\": 返信の下書き}。"


def ng_check(draft):
    """決まりの言葉・リンクが混じったら、送る前に必ずCEOに見てもらう（頭に【CEO判断】）。"""
    draft = (draft or "").strip()
    if not draft:
        return CEO_TAG + "（下書きを作れませんでした）"
    if not draft.startswith(CEO_TAG) and any(w in draft for w in NG_WORDS):
        return CEO_TAG + draft
    return draft


def pending():
    """下書きが空の行を出す。Claude が RULES とお手本を読み、下書きを書いて apply で入れる。"""
    sid, stok = sheet_id(), sheets_token()
    todo = []
    for i, r in enumerate(rows(sid, stok)):
        r = r + [""] * (10 - len(r))
        if r[2] and not r[5].strip():
            todo.append({"id": r[2], "video": re.sub(r'^=HYPERLINK\(".*?","(.*)"\)$', r"\1", r[1]), "comment": r[4]})
    guide = GUIDE.read_text(encoding="utf-8")[-6000:] if GUIDE.exists() else ""
    print("あなたは「こよみ先生」（暦にくわしい、やさしいふくろうの先生。一人称は「わたし」）として、チャンネルの返信の下書きを書く。\n")
    print(RULES + "\n\nお手本と追加の決まり（knowledge/comment-replies.md）：\n" + guide + "\n")
    print(f"下書きが要るコメント {len(todo)} 件：\n" + json.dumps(todo, ensure_ascii=False, indent=1) + "\n\n" + PENDING_NOTE)
    return todo


def apply(path):
    """Claude が書いた下書きをシートの F（返信の下書き）と J（種類）に入れる。空の行にだけ入れる。"""
    sid, stok = sheet_id(), sheets_token()
    got = {d["id"]: d for d in json.loads(Path(path).read_text(encoding="utf-8"))}
    data, n = [], 0
    for i, r in enumerate(rows(sid, stok)):
        r = r + [""] * (10 - len(r))
        d = got.get(r[2])
        if not d or r[5].strip():
            continue
        kind = d.get("kind") if d.get("kind") in KINDS else "その他"
        data.append({"range": f"'{TAB}'!F{i + 2}", "values": [[lit(ng_check(d.get("draft")))]]})
        data.append({"range": f"'{TAB}'!J{i + 2}", "values": [[kind]]})
        n += 1
    if data:
        call(SHEETS + sid + "/values:batchUpdate", stok, {"valueInputOption": "USER_ENTERED", "data": data})
    print(f"下書きを {n} 件、シートに入れました")
    return n


def fetch(days=3, all_=False):
    from youtube_upload import access_token
    sid, stok, ytok = sheet_id(), sheets_token(), access_token()
    have = {r[2] for r in rows(sid, stok) if len(r) > 2}
    since = None if all_ else dt.datetime.now(JST) - dt.timedelta(days=days)
    new = [c for c in threads(ytok, since) if c["id"] not in have]
    if not new:
        print("新しいコメントはありません")
        return 0
    new.sort(key=lambda c: c["time"])
    titles = video_titles(ytok, [c["video"] for c in new])
    for c in new:
        c["title"] = titles.get(c["video"], c["video"])
    vals = []
    for c in new:
        kind, draft = "", ""   # 下書きは Claude が pending → apply で入れる（外部AIは使わない）
        link = f"https://www.youtube.com/watch?v={c['video']}&lc={c['id']}"
        title = c["title"].replace('"', '""')
        vals.append([c["time"].strftime("%Y-%m-%d %H:%M"), f'=HYPERLINK("{link}","{title}")', lit(c["id"]), lit(c["author"]),
                     lit(c["text"]), lit(draft), "", False, "", kind])
    res = call(SHEETS + sid + "/values/" + urllib.parse.quote(f"'{TAB}'!A:J") + ":append?valueInputOption=USER_ENTERED&insertDataOption=INSERT_ROWS",
               stok, {"values": vals}, method="POST")
    # 「送る」のチェックボックスは足した行にだけ付ける（列全体に付けると空の行が FALSE になり、次の追加が1000行目より下に行く）
    first = int(re.search(r"![A-Z]+(\d+)", res["updates"]["updatedRange"]).group(1)) - 1
    gid, _ = tab_id(sid, stok)
    call(SHEETS + sid + ":batchUpdate", stok, {"requests": [{"setDataValidation": {
        "range": {"sheetId": gid, "startRowIndex": first, "endRowIndex": first + len(vals), "startColumnIndex": 7, "endColumnIndex": 8},
        "rule": {"condition": {"type": "BOOLEAN"}}}}]})
    print(f"コメントを {len(vals)} 件足しました（下書き待ち。Claude が pending → apply で入れる）")
    return len(vals)


# ---------- send ----------
def checked(v):
    return str(v).strip().upper() in ("TRUE", "✓", "✔", "☑", "1", "済", "送る")


def add_example(comment, draft, final):
    if not GUIDE.exists():
        return
    one = lambda s: re.sub(r"\s+", " ", s).strip()
    with GUIDE.open("a", encoding="utf-8") as f:
        f.write(f"\n- コメント：{one(comment)}\n  - AIの下書き：{one(draft)}\n  - CEOの返信：{one(final)}\n")


def send(dry=False):
    from youtube_upload import access_token
    sid, stok, ytok = sheet_id(), sheets_token(), access_token()
    todo = []
    for i, r in enumerate(rows(sid, stok)):
        r = r + [""] * (10 - len(r))
        if not checked(r[7]) or (r[8] and not r[8].startswith("失敗")) or not r[2]:
            continue
        ceo = r[6].strip()
        text = ceo or r[5].strip()
        if text.startswith(CEO_TAG):
            text = text[len(CEO_TAG):].strip()   # ✓は承認なので、印だけ外して送る
        todo.append((i + 2, r, ceo, text))
    if not todo:
        print("送る行はありません")
        return 0
    if not dry and not has_force_ssl(ytok):
        print("送れません：今の認証に youtube.force-ssl がありません。README「コメント返信」の手順で、CEOに一度だけ認証をやり直してもらってください。")
        return 0
    data, sent = [], 0
    for row, r, ceo, text in todo:
        if not text or re.search(r"https?://|www\.|\.com|\.jp", text):
            data.append({"range": f"'{TAB}'!I{row}", "values": [["失敗：返信が空かリンクを含む（送らない決まり）"]]})
            continue
        if dry:
            print(f"（送る予定）{row}行 {r[2]}：{text}")
            continue
        try:
            yt("comments?part=snippet", ytok, {"snippet": {"parentId": r[2], "textOriginal": text}}, method="POST")
            data.append({"range": f"'{TAB}'!I{row}", "values": [[dt.datetime.now(JST).strftime("%Y-%m-%d %H:%M")]]})
            sent += 1
            if ceo and ceo != r[5].strip():
                add_example(r[4], r[5], ceo)
        except urllib.error.HTTPError as e:
            msg = json.loads(e.read() or b"{}").get("error", {}).get("message", "")[:120]
            data.append({"range": f"'{TAB}'!I{row}", "values": [[f"失敗：{e.code} {msg}"]]})
    if data:
        call(SHEETS + sid + "/values:batchUpdate", stok, {"valueInputOption": "RAW", "data": data})
    print(f"返信を {sent} 件送りました" + ("（試しのみ）" if dry else ""))
    return sent


def daily():
    ok = True
    for name, fn in (("send", send), ("fetch", fetch)):
        try:
            fn()
        except SystemExit as e:
            ok = False
            print(f"コメント返信（{name}）が止まりました：{e}")
        except Exception as e:   # 毎朝の数字を止めない
            ok = False
            print(f"コメント返信（{name}）が失敗しました：{type(e).__name__} {str(e)[:200]}")
    return ok


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["setup", "fetch", "send", "daily", "scope", "pending", "apply"])
    ap.add_argument("--days", type=int, default=3)
    ap.add_argument("--all", action="store_true", help="fetch：期間を区切らず、未返信のコメントを全部")
    ap.add_argument("file", nargs="?", help="apply：下書きの JSON")
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()
    if a.cmd == "setup":
        setup()
    elif a.cmd == "fetch":
        fetch(a.days, a.all)
    elif a.cmd == "send":
        send(a.dry_run)
    elif a.cmd == "pending":
        pending()
    elif a.cmd == "apply":
        apply(a.file)
    elif a.cmd == "daily":
        sys.exit(0 if daily() else 1)
    else:
        from youtube_upload import access_token
        print("送信できます（youtube.force-ssl あり）" if has_force_ssl(access_token()) else "送信できません（youtube.force-ssl なし）")


if __name__ == "__main__":
    main()
