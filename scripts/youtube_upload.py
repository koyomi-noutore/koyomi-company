"""YouTubeへ「非公開」でアップロードする（社則：公開ボタンはCEOが押す）。
タイトル・説明・タグは outputs/<回>/description.md の確定版（コードブロック）から読む。
認証情報は環境変数（scripts/credentials.py）からだけ読み、画面・ログに出さない。

使い方:
  python3 scripts/youtube_upload.py <outputs/回のフォルダ>
  → 動画ID・URLを <フォルダ>/upload.json に記録する
"""
import json
import os
import re
import sys
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from credentials import youtube_client, youtube_refresh_token

TOKEN_FILE = Path.home() / ".config" / "koyomi-noutore" / "youtube_token.json"
CHUNK = 16 * 1024 * 1024


def access_token():
    c = youtube_client()
    rt = youtube_refresh_token(str(TOKEN_FILE))
    if not rt:
        sys.exit("ログイン情報がありません（scripts/youtube_auth.py で初回ログイン）")
    data = urllib.parse.urlencode({"client_id": c["client_id"], "client_secret": c["client_secret"],
                                   "refresh_token": rt, "grant_type": "refresh_token"}).encode()
    with urllib.request.urlopen(urllib.request.Request(c["token_uri"], data=data), timeout=60) as r:
        return json.load(r)["access_token"]


def read_metadata(desc_md):
    text = Path(desc_md).read_text(encoding="utf-8")

    def block(heading):
        m = re.search(r"^## " + re.escape(heading) + r".*?\n```\n(.*?)\n```", text, re.S | re.M)
        if not m:
            sys.exit(f"description.md に「{heading}」のコードブロックがありません")
        return m.group(1).strip()

    title = block("タイトル")
    desc = block("説明欄")
    tags = [t.strip() for t in block("タグ").split(",") if t.strip()]
    if len(title) > 100:
        sys.exit("タイトルが100文字を超えています")
    if re.search(r"[○〇]時|記入）", desc):
        sys.exit("説明欄に仮置き（○時・記入）が残っています")
    return title, desc, tags


def set_thumbnail(video_id, path, tok, short=False, folder=None):
    """サムネを設定する（thumbnails.set）。2026-11-29：送る前に scripts/preflight.py を必ず通す。
    長尺（short=False）は②左右が同じ絵 ③右下の角に文字なし ④画像がある。folder を渡すと①声の「だい○もん」も見る。
    ショートには使わない（2026-12-22 事業部長：縦のサムネは変わらない。logs/short_thumbs.csv を通して Studio で差し替える）。"""
    import preflight
    up = Path(folder) / "upload.json" if folder is not None else None
    if short or (up and up.exists() and json.loads(up.read_text(encoding="utf-8")).get("short")):
        sys.exit("ショートには thumbnails.set を使わない。scripts/short_thumb0.py csv <フォルダ> を使う")
    if folder is not None:
        preflight.gate(folder, "thumbnail", thumb=path, short=False)
    else:
        preflight.gate_thumb_only(path)
    data = Path(path).read_bytes()
    req = urllib.request.Request(
        f"https://www.googleapis.com/upload/youtube/v3/thumbnails/set?videoId={video_id}&uploadType=media",
        data=data, method="POST", headers={"Authorization": "Bearer " + tok, "Content-Type": "image/jpeg"})
    try:
        with urllib.request.urlopen(req, timeout=120) as r:
            return json.load(r)
    except urllib.error.HTTPError as e:
        sys.exit(f"サムネの設定に失敗: HTTP {e.code} {e.read()[:400]!r}")


def thumb_checks(path):
    """長尺のサムネを、thumb_same_check（左右が同じ絵か）と thumb_badge_check（右下の角に文字がないか）で確かめる。不合格なら止める。"""
    import thumb_same_check as Tc
    import thumb_badge_check as Tb
    ok1, d = Tc.check(path)
    ok2, n, why = Tb.check(path)
    print(f"サムネの確認：左右{'合格' if ok1 else '不合格'}（差={d}）・右下の角{'合格' if ok2 else '不合格'}（文字の画素={n}） {path}")
    if not (ok1 and ok2):
        sys.exit("サムネが確認に通りません。作り直してからアップロードしてください（" + "／".join(why or ["左右がちがう"]) + "）")


def upload(folder, thumbnail=None, short=False):
    """short=True はショート（<回>/short/）。ショートのサムネは動画の0秒目の画面（2026-11-27 CEO厳守）。
    アップロードのあと、空いている枠に予約する（scripts/auto_schedule.py。2026-11-27 CEO決定）。"""
    folder = Path(folder)
    if not short and (thumbnail is None or not Path(thumbnail).exists()):
        sys.exit("サムネがありません（サムネなしでアップロードしない：.claude/agents/production.md）")
    import preflight   # 2026-11-29 CEO【厳守・全経路共通】：出口の確認を1か所に（声の「だい○もん」・サムネ左右・右下・サムネあり・自然な絵）
    preflight.gate(folder, "upload", thumb=None if short else thumbnail, short=short)
    video = folder / "video.mp4"
    import koyomi_note   # 2026-12-27 CEO：説明欄の先頭に「こよみ先生の一言」
    note = koyomi_note.apply(folder)
    title, desc, tags = read_metadata(folder / "description.md")
    body = {
        "snippet": {"title": title, "description": desc, "tags": tags, "categoryId": "27",   # カテゴリは「教育」で統一（2026-11-20 CEO決定）
                    "defaultLanguage": "ja", "defaultAudioLanguage": "ja"},
        "status": {"privacyStatus": "private", "selfDeclaredMadeForKids": False, "embeddable": True},
    }
    assert body["status"]["privacyStatus"] == "private"  # 社則：必ず非公開
    tok = access_token()
    size = video.stat().st_size
    init = urllib.request.Request(
        "https://www.googleapis.com/upload/youtube/v3/videos?uploadType=resumable&part=snippet,status",
        data=json.dumps(body).encode(), method="POST",
        headers={"Authorization": "Bearer " + tok, "Content-Type": "application/json; charset=UTF-8",
                 "X-Upload-Content-Type": "video/mp4", "X-Upload-Content-Length": str(size)})
    with urllib.request.urlopen(init, timeout=60) as r:
        session = r.headers["Location"]
    sent, result = 0, None
    with open(video, "rb") as f:
        while sent < size:
            chunk = f.read(CHUNK)
            end = sent + len(chunk) - 1
            req = urllib.request.Request(session, data=chunk, method="PUT", headers={
                "Authorization": "Bearer " + tok, "Content-Length": str(len(chunk)),
                "Content-Range": f"bytes {sent}-{end}/{size}"})
            try:
                with urllib.request.urlopen(req, timeout=600) as r:
                    result = json.load(r)
                    sent = size
            except urllib.error.HTTPError as e:
                if e.code != 308:
                    sys.exit(f"アップロード失敗: HTTP {e.code} {e.read()[:300]!r}")
                rng = e.headers.get("Range")
                sent = int(rng.split("-")[1]) + 1 if rng else 0
                f.seek(sent)
            print(f"  {sent * 100 // size}%", flush=True)
    vid = result["id"]
    if short:   # 2026-11-27 CEO厳守：ショートのサムネは動画の0秒目の画面（Studio の「フレームを選択」の一番左）
        thumbnail = folder / "thumb0.jpg"
        import subprocess
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-ss", "0", "-i", str(video), "-frames:v", "1", "-q:v", "2", str(thumbnail)], check=True)
    th = {} if short else set_thumbnail(vid, thumbnail, access_token(), folder=folder)   # ショートは API で設定しない（2026-12-22）
    rec = {"video_id": vid, "url": f"https://youtu.be/{vid}", "studio": f"https://studio.youtube.com/video/{vid}/edit",
           "privacy": result["status"]["privacyStatus"], "title": result["snippet"]["title"],
           "thumbnail": bool(th.get("items")), "short": short, "category": result["snippet"].get("categoryId")}
    try:   # 再生リスト（2026-11-20 CEO決定）：長尺→「間違い探し｜毎日の脳トレ」と季節のリスト、ショート→「1分間違い探し」。一番上に入れる
        import youtube_playlists as P
        rec["playlists"] = P.add_for_upload(folder, vid, short, access_token())
    except Exception as e:   # 再生リストの失敗でアップロードの記録を失わない。あとで youtube_playlists.py backfill で入れ直せる
        rec["playlists_error"] = str(e)[:200]
    if short:
        rec["thumbnail_note"] = "API では設定しない。予約のあと logs/short_thumbs.csv に足し、Studio で thumb0.jpg に差し替える"
    else:   # 終了画面の要素は API で設定できない（knowledge/endscreen.md、2026-11-30 CEO）。最後の20秒は終了画面の標準（preflight ⑥で確認済み）
        rec["endscreen"] = "終了画面：CEOがStudioで設定（動画からインポート）"
    (folder / "upload.json").write_text(json.dumps(rec, ensure_ascii=False, indent=1), encoding="utf-8")
    try:   # 2026-11-27 CEO決定：アップロードのときに予約まで済ませる（scripts/auto_schedule.py。空いている枠へ）
        import auto_schedule
        rec["publishAt"] = auto_schedule.book(vid, short, folder)
    except BaseException as e:   # 予約の失敗でアップロードの記録を失わない。あとで auto_schedule.py <フォルダ> で入れ直せる
        rec["schedule_error"] = str(e)[:200]
    (folder / "upload.json").write_text(json.dumps(rec, ensure_ascii=False, indent=1), encoding="utf-8")
    at = rec.get("publishAt")
    day = None
    if at:
        import datetime
        day = str((datetime.datetime.fromisoformat(str(at).replace("Z", "+00:00")) + datetime.timedelta(hours=9)).date())
        for w in koyomi_note.title_warnings(title, day, vid):
            print(w)
    koyomi_note.record(folder, vid, day, note, title)
    print(json.dumps(rec, ensure_ascii=False))
    if not short:
        print(rec["endscreen"])


def update_metadata(folder):
    """アップロード済みの動画（<folder>/upload.json）のタイトル・説明欄・タグを、<folder>/description.md の内容に書き換える。
    例：長尺を上げ直したあと、ショートの説明欄の長尺のURLを新しくする（2026-11-18 第10回）。公開状態は変えない。"""
    folder = Path(folder)
    vid = json.loads((folder / "upload.json").read_text(encoding="utf-8"))["video_id"]
    import preflight   # 2026-11-29：タイトルの変更も出口の確認を通す
    preflight.gate(folder, "metadata", short=bool(json.loads((folder / "upload.json").read_text(encoding="utf-8")).get("short")))
    import koyomi_note
    note = koyomi_note.apply(folder)
    title, desc, tags = read_metadata(folder / "description.md")
    tok = access_token()
    with urllib.request.urlopen(urllib.request.Request(f"https://www.googleapis.com/youtube/v3/videos?part=snippet&id={vid}",
                                                       headers={"Authorization": "Bearer " + tok}), timeout=60) as r:
        sn = json.load(r)["items"][0]["snippet"]
    body = {"id": vid, "snippet": {k: sn[k] for k in ("title", "description", "tags", "categoryId", "defaultLanguage", "defaultAudioLanguage") if k in sn}}
    body["snippet"].update(title=title, description=desc, tags=tags)
    req = urllib.request.Request("https://www.googleapis.com/youtube/v3/videos?part=snippet", data=json.dumps(body).encode(), method="PUT",
                                 headers={"Authorization": "Bearer " + tok, "Content-Type": "application/json; charset=UTF-8"})
    with urllib.request.urlopen(req, timeout=60) as r:
        res = json.load(r)["snippet"]
    koyomi_note.record(folder, vid, next((e.get("date") for e in koyomi_note.entries() if e.get("video_id") == vid), None), note, title)
    print(json.dumps({"video_id": vid, "title": res["title"], "updated": True}, ensure_ascii=False))


def retitle_and_thumbnail(folder, thumbnail):
    """公開済み・アップロード済みの動画の、タイトルだけとサムネを差し替える（2026-11-12 立て直し・CEO承認）。
    videos.update の snippet は全体を置き換えるので、いまの snippet を読んでタイトルだけ変えて送る（説明欄・タグは変えない）。"""
    folder = Path(folder)
    vid = json.loads((folder / "upload.json").read_text(encoding="utf-8"))["video_id"]
    import preflight   # 2026-11-29：タイトルとサムネの差し替えも出口の確認を通す
    preflight.gate(folder, "title", thumb=thumbnail)
    title = read_metadata(folder / "description.md")[0]
    tok = access_token()
    with urllib.request.urlopen(urllib.request.Request(f"https://www.googleapis.com/youtube/v3/videos?part=snippet&id={vid}",
                                                       headers={"Authorization": "Bearer " + tok}), timeout=60) as r:
        sn = json.load(r)["items"][0]["snippet"]
    old = sn["title"]
    body = {"id": vid, "snippet": {k: sn[k] for k in ("title", "description", "tags", "categoryId", "defaultLanguage", "defaultAudioLanguage") if k in sn}}
    body["snippet"]["title"] = title
    req = urllib.request.Request("https://www.googleapis.com/youtube/v3/videos?part=snippet", data=json.dumps(body).encode(), method="PUT",
                                 headers={"Authorization": "Bearer " + tok, "Content-Type": "application/json; charset=UTF-8"})
    with urllib.request.urlopen(req, timeout=60) as r:
        new = json.load(r)["snippet"]["title"]
    up = json.loads((folder / "upload.json").read_text(encoding="utf-8"))
    th = {} if up.get("short") else set_thumbnail(vid, thumbnail, tok, folder=folder)   # ショートは API で設定しない
    rec = {"video_id": vid, "old_title": old, "title": new, "thumbnail": str(Path(thumbnail).name), "thumbnail_set": bool(th.get("items"))}
    with open(folder / "retitle_log.jsonl", "a", encoding="utf-8") as f:
        f.write(json.dumps(rec, ensure_ascii=False) + "\n")
    print(json.dumps(rec, ensure_ascii=False))


if __name__ == "__main__":
    sys.exit("scripts/make_episode.py <回> upload を使ってください（監査の合格とサムネを確かめてから送る）")
