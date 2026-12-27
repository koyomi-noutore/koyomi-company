"""終わり方を直した動画への入れ替え（2026-12-01 CEO緊急：終了画面とエンディングの直し）。

  python3 scripts/replace_ending.py tail <回のフォルダ>
      古い video.mp4 の本編はそのまま残し、終わりの部分だけを新しい形で作り直す（キャッシュの声が無い在庫用）。
      ・間違い探し（plan.json）：称号の画面（「おつかれさまでした」の画面なし）→ すぐ終了画面。声は e1〜e4 だけ作り直す。
      ・文字クイズ・虫めがね（problem.json）：最後の答えのあと、すぐ終了画面。エンディングの声は終了画面の上（20秒以内）。
      台詞に時刻を入れない（「毎朝、問題が届きます」）。古い動画は video_old.mp4 に残す（入れ替えが済んだら消す）。
  python3 scripts/replace_ending.py swap <回のフォルダ> [--at 2026-12-01T08:00:00+09:00]
      新しい video.mp4 を preflight を通して非公開でアップロードし、タイトル・説明欄・タグ・カテゴリ・再生リスト・サムネを
      古い動画と同じにして、予約（publishAt＝--at か古い動画の予約日時）を入れる。古い動画は YouTube から削除し
      （CEO許可 2026-12-01・この作業に限る）、予定表は「削除」、logs/video_changes.md に新旧IDを書く。
"""
import sys as _sys, pathlib as _pl; _sys.path.insert(0, str(_pl.Path(__file__).resolve().parent))
from koyomi_paths import WORK_ROOT   # 作業ファイルの置き場所（2026-12-20）
import datetime as dt
import json
import os
import subprocess
import sys
import urllib.request
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
JST = dt.timezone(dt.timedelta(hours=9))
os.environ.setdefault("KOYOMI_EPISODE_DIR", str(ROOT / "outputs/2026-11-23_012"))   # ep_audio・ep_voice の読み込みに要る（声と BGM の部品だけ使う）


# ---------------- YouTube ----------------
def api(tok, method, path, body=None):
    req = urllib.request.Request("https://www.googleapis.com/youtube/v3/" + path,
                                 data=json.dumps(body).encode() if body is not None else None, method=method,
                                 headers={"Authorization": "Bearer " + tok, "Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=120) as r:
        t = r.read()
        return json.loads(t) if t else {}


def playlists_of(tok, vid):
    """古い動画が入っている自分の再生リスト（id, 名前）。"""
    out, page = [], ""
    pls = []
    while True:
        r = api(tok, "GET", "playlists?part=snippet&mine=true&maxResults=50" + (f"&pageToken={page}" if page else ""))
        pls += [(p["id"], p["snippet"]["title"]) for p in r.get("items", [])]
        page = r.get("nextPageToken")
        if not page:
            break
    for pid, name in pls:
        r = api(tok, "GET", f"playlistItems?part=id&playlistId={pid}&videoId={vid}")
        if r.get("items"):
            out.append((pid, name))
    return out


def channel_videos(tok):
    up = api(tok, "GET", "channels?part=contentDetails&mine=true")["items"][0]["contentDetails"]["relatedPlaylists"]["uploads"]
    ids, page = [], ""
    while True:
        r = api(tok, "GET", f"playlistItems?part=contentDetails&maxResults=50&playlistId={up}" + (f"&pageToken={page}" if page else ""))
        ids += [x["contentDetails"]["videoId"] for x in r["items"]]
        page = r.get("nextPageToken")
        if not page:
            break
    out = []
    for k in range(0, len(ids), 50):
        out += api(tok, "GET", "videos?part=snippet,status,contentDetails&id=" + ",".join(ids[k:k + 50]))["items"]
    return out


def next_free_long_slot(tok):
    """今すでに予約されている長尺の後ろで、7:30（JST）の枠が空いているいちばん早い日（今日には入れない）。2026-12-01 CEO。"""
    vids = channel_videos(tok)
    taken = set()
    last = dt.datetime.now(JST).date()
    for v in vids:
        pa = v["status"].get("publishAt")
        if not pa:
            continue
        t = dt.datetime.fromisoformat(pa.replace("Z", "+00:00")).astimezone(JST)
        taken.add(t.strftime("%Y-%m-%d %H:%M"))
        dur = v["contentDetails"].get("duration", "")
        if ("H" in dur or re_min(dur) >= 3) and t.date() > last:
            last = t.date()
    d = last + dt.timedelta(days=1)
    while f"{d} 07:30" in taken:
        d += dt.timedelta(days=1)
    return dt.datetime(d.year, d.month, d.day, 7, 30, tzinfo=JST).isoformat()


def re_min(iso):
    import re
    m = re.search(r"(\d+)M", iso or "")
    return int(m.group(1)) if m else 0


RESCHED = ROOT / "departments/production/2026-12-01_reschedule.md"


def note(section, line):
    """CEO が Studio で直すものの記録（予約できなかった動画・ショートの関連動画の付け替え）。"""
    if not RESCHED.exists():
        RESCHED.write_text("# 入れ替えた長尺の予約と、ショートの関連動画（2026-12-01 CEO）\n\n"
                           "## 予約できなかった動画（CEO が Studio で予約する）\n\n## ショートの関連動画（左下のリンク）の付け替え（CEO が Studio で）\n"
                           "説明欄のリンクはプログラムで新しいIDに直した。関連動画（左下のリンク）は API で読めない・直せないので、削除した古いIDを指していたら Studio で付け替える。\n\n", encoding="utf-8")
    s = RESCHED.read_text(encoding="utf-8")
    head = "## 予約できなかった動画" if section == "sched" else "## ショートの関連動画"
    i = s.index(head)
    j = s.find("\n## ", i + 3)
    j = len(s) if j < 0 else j
    s = s[:j].rstrip("\n") + "\n" + line + "\n\n" + s[j:].lstrip("\n")
    RESCHED.write_text(s, encoding="utf-8")


def relink_shorts(tok, old_id, new_id, title):
    """説明欄に古い長尺のIDがある動画（主にショート）を、新しいIDに直す（公開済みの編集は許可なしでよい・記録は義務）。"""
    done = []
    for v in channel_videos(tok):
        sn = v["snippet"]
        if old_id in sn.get("description", "") and v["id"] not in (old_id, new_id):
            body = {k: sn[k] for k in ("title", "description", "categoryId") if k in sn}
            body["tags"] = sn.get("tags", [])
            for k in ("defaultLanguage", "defaultAudioLanguage"):
                if k in sn:
                    body[k] = sn[k]
            body["description"] = sn["description"].replace(old_id, new_id)
            api(tok, "PUT", "videos?part=snippet", {"id": v["id"], "snippet": body})
            done.append((v["id"], sn["title"]))
    now = dt.datetime.now(JST).strftime("%Y-%m-%d %H:%M")
    with open(ROOT / "logs/video_changes.md", "a", encoding="utf-8") as f:
        for vid, t in done:
            f.write(f"| {now} | {vid} | ショート | 説明欄 | 長尺のリンク {old_id} → {new_id}（{title}） | 長尺の入れ替え（2026-12-01） | - |\n")
    for vid, t in done:
        note("shorts", f"- ショート {vid}（{t}）：関連動画が {old_id}（削除）なら → {new_id}（{title}）に付け替える")
    return done


def swap(folder, at=None):
    import youtube_upload as U
    folder = Path(folder)
    up = folder / "upload.json"
    old = json.loads(up.read_text(encoding="utf-8"))
    old_id = old["video_id"]
    tok = U.access_token()
    ov = api(tok, "GET", f"videos?part=snippet,status&id={old_id}")["items"]
    if not ov:
        sys.exit(f"古い動画 {old_id} が見つからない")
    osn, ost = ov[0]["snippet"], ov[0]["status"]
    if ost.get("privacyStatus") == "public":
        sys.exit(f"古い動画 {old_id} は公開済み。入れ替えない（CEOに相談）")
    publish = at or ost.get("publishAt") or old.get("publishAt")
    old_pls = playlists_of(tok, old_id)
    thumb = folder / "thumbnail.jpg"
    os.environ["KOYOMI_NO_SCHEDULE"] = "1"
    U.upload(folder, thumbnail=thumb)                       # preflight（声・時刻・サムネ・終了画面）を通る。非公開
    new = json.loads(up.read_text(encoding="utf-8"))
    new_id = new["video_id"]
    tok = U.access_token()
    sn = {k: osn[k] for k in ("title", "description", "categoryId") if k in osn}
    # 作り直した回はチャプターの時刻が少しずれる：説明欄の文は元のまま、時刻の行（0:00 …）だけ手元の description.md の時刻に置きかえる（2026-12-04）
    import re as _re
    try:
        _t, _d, _ = U.read_metadata(folder / "description.md")
        ts = _re.compile(r"^\d{1,2}:\d{2}(?::\d{2})?\s")
        old_l = sn.get("description", "").split("\n"); new_ts = [l for l in _d.split("\n") if ts.match(l)]
        idx = [k for k, l in enumerate(old_l) if ts.match(l)]
        if idx and len(idx) == len(new_ts):
            for k, l in zip(idx, new_ts):
                old_l[k] = l
            sn["description"] = "\n".join(old_l)
    except Exception as e:
        print("説明欄の時刻の置きかえをしなかった：", str(e)[:80])
    sn["tags"] = osn.get("tags", [])
    for k in ("defaultLanguage", "defaultAudioLanguage"):
        if k in osn:
            sn[k] = osn[k]
    st = {"privacyStatus": "private", "selfDeclaredMadeForKids": False, "embeddable": True}
    if publish:
        st["publishAt"] = dt.datetime.fromisoformat(publish.replace("Z", "+00:00")).astimezone(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    try:
        api(tok, "PUT", "videos?part=snippet,status", {"id": new_id, "snippet": sn, "status": st})
    except Exception as e:
        api(tok, "PUT", "videos?part=snippet", {"id": new_id, "snippet": sn})
        if publish:
            note("sched", f"- {new_id}（{sn['title']}）：{publish} に予約したい（API で設定できなかった：{str(e)[:80]}）")
    have = {p for p in new.get("playlists", []) if isinstance(p, str)}
    for pid, name in old_pls:
        r = api(tok, "GET", f"playlistItems?part=id&playlistId={pid}&videoId={new_id}")
        if not r.get("items"):
            api(tok, "POST", "playlistItems?part=snippet", {"snippet": {"playlistId": pid, "position": 0,
                                                                        "resourceId": {"kind": "youtube#video", "videoId": new_id}}})
    chk = api(tok, "GET", f"videos?part=snippet,status&id={new_id}")["items"][0]
    assert chk["status"]["privacyStatus"] == "private"
    api(tok, "DELETE", f"videos?id={old_id}")              # CEO許可（2026-12-01・この作業に限る）
    relinked = relink_shorts(tok, old_id, new_id, sn["title"])
    new.update({"publishAt": chk["status"].get("publishAt"), "title": chk["snippet"]["title"], "replaced": old_id,
                "playlists": [n for _, n in old_pls], "ending_style": "2026-12-01"})
    up.write_text(json.dumps(new, ensure_ascii=False, indent=1), encoding="utf-8")
    try:
        subprocess.run([sys.executable, str(ROOT / "scripts/schedule_sync.py"), "--mark-deleted", old_id], check=True,
                       capture_output=True, text=True, timeout=600)
        sheet = "予定表：旧ID「削除」"
    except Exception as e:
        sheet = f"予定表の更新に失敗（{str(e)[:80]}）"
    now = dt.datetime.now(JST).strftime("%Y-%m-%d %H:%M")
    pa = chk["status"].get("publishAt")
    pa_j = dt.datetime.fromisoformat(pa.replace("Z", "+00:00")).astimezone(JST).strftime("%Y-%m-%d %H:%M") if pa else "予約なし"
    line = (f"| {now} | {old_id} → {new_id} | 予約（未公開） | 動画の入れ替え | 古い終わり方（おつかれさまの画面・登録の丸の終了画面・8時半の台詞） → "
            f"2026-12-01 の終わり方（称号のあとすぐ終了画面・台詞に時刻なし）。本編・タイトル・説明欄・タグ・サムネ・再生リストは同じ。予約 {pa_j}。旧IDは YouTube から削除・{sheet} "
            f"| 2026-12-01 CEO緊急（削除はCEO許可） | 公開後7日 |")
    with open(ROOT / "logs/video_changes.md", "a", encoding="utf-8") as f:
        f.write(line + "\n")
    if pa is None and publish:
        note("sched", f"- {new_id}（{sn['title']}）：{publish} に予約したい（予約が入っていない）")
    print(json.dumps({"old": old_id, "new": new_id, "publishAt": pa, "publish_jst": pa_j, "playlists": [n for _, n in old_pls], "sheet": sheet,
                      "shorts_relinked": relinked},
                     ensure_ascii=False))
    old_video = folder / "video_old.mp4"
    if old_video.exists():
        old_video.unlink()
    return new_id


# ---------------- 終わりの作り直し ----------------
def ffprobe_dur(p):
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(p)],
                       capture_output=True, text=True, check=True)
    return float(r.stdout.strip())


def grab(video, t, w=480, h=270):
    r = subprocess.run(["ffmpeg", "-loglevel", "error", "-ss", f"{t:.3f}", "-i", str(video), "-frames:v", "1", "-s", f"{w}x{h}",
                        "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], capture_output=True, check=True)
    return np.frombuffer(r.stdout, np.uint8).reshape(h, w, 3).astype(np.int16)


def find_ending_start(video, total, max_back=45.0):
    """文字クイズ・虫めがねの古いエンディング（「おつかれさまでした」のカード）の始まり。
    終了画面（最後の20秒）の直前のカードの画面の上半分と同じ画面が、どこまでさかのぼって続くか（0.1秒きざみ）。"""
    ref = grab(video, total - 20.3)[:150]
    t = total - 20.3
    step = 0.5
    while t > total - max_back:
        f = grab(video, t - step)[:150]
        if np.abs(f - ref).max(2).mean() > 12:
            lo, hi = t - step, t
            while hi - lo > 0.05:
                mid = (lo + hi) / 2
                if np.abs(grab(video, mid)[:150] - ref).max(2).mean() > 12:
                    lo = mid
                else:
                    hi = mid
            return round(hi, 2)
        t -= step
    sys.exit("古いエンディングの始まりが見つからない")


def voice_wav(text_voice, path):
    os.environ.setdefault("KOYOMI_EPISODE_DIR", str(ROOT / "outputs/2026-11-23_012"))
    import preflight
    preflight.check_text(text_voice)
    import ep_voice as V
    if not Path(path).exists():
        V.tts_line(text_voice, path)
    Path(path).with_suffix(".json").write_text(json.dumps({"voice_text": text_voice}, ensure_ascii=False), encoding="utf-8")
    import ep_audio as A
    return A.read_wav(path)


def tail_audio(old_wav, e0, total_new, voices, chime=False):
    """エンディングの音：BGM（ep_audio.bgm、本編と同じ位相でつづける）＋声。音量は古いエンディングに合わせる。"""
    import ep_audio as A
    from scipy.ndimage import uniform_filter1d
    SR = A.SR
    n = int(round((total_new - e0) * SR))
    vo = np.zeros(n)
    for x, at in voices:
        s0 = int(at * SR); e = min(n, s0 + len(x))
        if s0 < n:
            vo[s0:e] += x[:e - s0]
    music = A.bgm()
    i0 = int(e0 * SR) % len(music)
    music = np.tile(music, int(np.ceil((n + i0) / len(music))) + 1)[i0:i0 + n]
    act = uniform_filter1d((np.abs(vo) > 0.01).astype(float), int(0.3 * SR), mode="constant") > 0.02
    duck = uniform_filter1d(np.where(act, 0.45, 1.0), int(0.15 * SR), mode="nearest")
    tt = np.arange(n) / SR
    fade = np.clip(((total_new - e0) - tt) / 2.0, 0, 1)
    sfx = np.zeros(n)
    if chime:
        c = A.chime((84, 88), 0.25, 0.16); sfx[:len(c)] += c[:n]
    # 古いエンディングの声と BGM の大きさ（声の出ている所・出ていない所）に合わせる
    old = old_wav
    o_act = uniform_filter1d((np.abs(old) > 0.02).astype(float), int(0.3 * SR), mode="constant") > 0.05
    rms = lambda x: float(np.sqrt(np.mean(x ** 2))) if len(x) else 0.0
    v_target, m_target = rms(old[o_act]), rms(old[~o_act])
    v_scale = v_target / max(rms(vo[act]), 1e-9) if act.any() else 1.0
    m_scale = m_target / max(rms((music * duck)[~act]), 1e-9) if (~act).any() and m_target > 0 else 0.3
    mix = vo * v_scale + sfx * m_scale + music * duck * fade * m_scale
    return np.clip(mix, -0.98, 0.98)


def read_audio(video, t0, t1, out):
    import ep_audio as A
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-ss", f"{t0:.3f}", "-to", f"{t1:.3f}", "-i", str(video),
                    "-vn", "-ac", "1", "-ar", str(A.SR), "-f", "wav", str(out)], check=True)
    import wave
    with wave.open(str(out)) as w:
        x = np.frombuffer(w.readframes(w.getnframes()), np.int16).astype(np.float64) / 32768
        return x, w.getframerate()


def encode(folder, old, e0, tail_frames, tail_mix, total_new, sr):
    """本編（古い動画の 0〜e0、映像も音もそのまま）＋新しい終わり（tail_frames は (画像, 秒) の列）を1本にする。"""
    work = WORK_ROOT / "replace_ending" / folder.name
    work.mkdir(parents=True, exist_ok=True)
    lst = []
    for i, (im, d) in enumerate(tail_frames):
        p = work / f"t{i:04d}.png"
        if not p.exists() or True:
            im.save(p)
        lst.append(f"file '{p}'\nduration {d:.4f}\n")
    (work / "tail.txt").write_text("".join(lst) + f"file '{work / f't{len(tail_frames) - 1:04d}.png'}'\n", encoding="utf-8")
    # 音：本編の音（古い動画の 0〜e0）＋新しい終わりの音
    body = work / "body.wav"
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(old), "-t", f"{e0:.3f}", "-vn", "-ac", "2", "-ar", str(sr), str(body)], check=True)
    import wave
    st = np.repeat((tail_mix * 32767).astype(np.int16)[:, None], 2, axis=1)
    with wave.open(str(work / "tail.wav"), "wb") as w:
        w.setnchannels(2); w.setsampwidth(2); w.setframerate(sr); w.writeframes(st.tobytes())
    out = folder / "video.mp4"
    fc = (f"[0:v]trim=0:{e0:.3f},setpts=PTS-STARTPTS,fps=30,format=yuv420p[a];"
          f"[1:v]fps=30,scale=1920:1080,format=yuv420p,setpts=PTS-STARTPTS[b];[a][b]concat=n=2:v=1:a=0[v];"
          f"[2:a][3:a]concat=n=2:v=0:a=1[au]")
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(old), "-f", "concat", "-safe", "0", "-i", str(work / "tail.txt"),
                    "-i", str(body), "-i", str(work / "tail.wav"), "-filter_complex", fc, "-map", "[v]", "-map", "[au]",
                    "-c:v", "libx264", "-preset", "fast", "-crf", "20", "-tune", "animation", "-g", "60",
                    "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-t", f"{total_new:.3f}", "-movflags", "+faststart", str(out)], check=True)
    for p in work.iterdir():
        p.unlink()
    work.rmdir()
    return out


def tail_text(folder, P, kind):
    """文字クイズ（text_long・sil など）と虫めがね：最後の答えのあと、すぐ終了画面（20秒）。声は ending.lines。"""
    import endscreen_template as ES
    old = folder / "video_old.mp4"
    total_old = ffprobe_dur(old)
    e0 = find_ending_start(old, total_old)
    lines = [list(x) for x in P["ending"]["lines"]]
    for ln in lines:   # 台詞から時刻を消す・おつかれさまでしたは言わない（終了画面の上で20秒に収める）
        if "8時半" in ln[0] or "はちじはん" in ln[1]:
            ln[0] = "チャンネル登録とベルで、毎朝、問題が届きます。毎日の頭の体操にどうぞ。"
            ln[1] = "チャンネルとうろくと、ベルで、まいあさ、もんだいがとどきます。まいにちの、あたまのたいそうにどうぞ。"
        if "画面の動画" in ln[0]:   # 終了画面の言葉（左「次のおすすめ」・右「ぜんぶまとめて」）に合わせる
            ln[0] = "つぎの問題は、画面の左から。ぜんぶまとめて見るなら、右からどうぞ。"
            ln[1] = "つぎのもんだいは、がめんのひだりから。ぜんぶまとめてみるなら、みぎからどうぞ。"
        if "おつかれさまでした" in ln[0]:
            ln[0] = ln[0].replace("、おつかれさまでした。", "。").replace("おつかれさまでした。", "")
            ln[1] = ln[1].replace("おつかれさまでした。", "").replace("、。", "。")
    vdir = WORK_ROOT / "replace_ending_voice" / folder.name
    vdir.mkdir(parents=True, exist_ok=True)
    import ep_audio as A
    xs = [(sub, voice_wav(vt, vdir / f"end{j + 1}_{__import__('hashlib').sha1(vt.encode()).hexdigest()[:10]}.wav")) for j, (sub, vt) in enumerate(lines)]
    ds = [len(x) / A.SR for _, x in xs]
    gap = min(0.45, (ES.DURATION - 0.6 - sum(ds)) / max(1, len(ds)))   # 声と声のあいだ（聞こえる無音 0.4 秒以上を守る）
    if gap < 0.45 and lines and lines[0][0].startswith("全部で"):   # 収まらないときは、最初の台詞を短く（「いくつ、わかりましたか？」）
        lines[0] = ["いくつ、わかりましたか？", "いくつ、わかりましたか？"]
        xs[0] = (lines[0][0], voice_wav(lines[0][1], vdir / f"end1_{__import__('hashlib').sha1(lines[0][1].encode()).hexdigest()[:10]}.wav"))
        ds[0] = len(xs[0][1]) / A.SR
        gap = min(0.45, (ES.DURATION - 0.6 - sum(ds)) / max(1, len(ds)))
    if gap < 0.4:
        sys.exit(f"エンディングの声が {sum(ds):.1f} 秒（20秒の終了画面に収まらない）：{[l[0] for l in lines]}")
    voices, texts, at = [], [], 0.3
    for (sub, x), d in zip(xs, ds):
        voices.append((x, at)); texts.append((at - 0.1, at + d + min(0.3, gap), sub))
        at += d + gap
    total_new = e0 + ES.DURATION
    th = P.get("theme") or None
    season = P.get("season")
    import endscreen_check as EC
    theme = EC.themes_for(folder)[0]
    frames, cur_prev = [], object()
    k = 0
    while k < int(ES.DURATION * 10):
        tt = k / 10
        cur = next((s for a, b, s in texts if a <= tt < b), None)
        im = ES.frame(theme=theme, subtitle=cur)
        if frames and cur == cur_prev:
            frames[-1] = (frames[-1][0], frames[-1][1] + 0.1)
        else:
            frames.append((im, 0.1))
        cur_prev = cur
        k += 1
    oa, sr = read_audio(old, e0, total_old, folder / "_old_end.wav")
    (folder / "_old_end.wav").unlink()
    mix = tail_audio(oa, e0, total_new, voices, chime=True)
    import ep_audio as A
    if sr != A.SR:
        sys.exit(f"音の速さが違う（{sr}）")
    P["ending"]["lines"] = lines
    P["ending"]["style"] = "2026-12-01"
    return e0, total_new, frames, mix, sr


def tail_spot(folder):
    """間違い探し（make_episode の回）：plan.json を fix_ending で直し、称号の画面（ep_video.render_ending）と終了画面を描く。"""
    import fix_ending
    import endscreen_template as ES
    p = folder / "plan.json"
    P0 = json.loads(p.read_text(encoding="utf-8"))
    if P0["screens"].get("ending_style") != "2026-12-01":
        fix_ending.fix(folder)
    P = json.loads(p.read_text(encoding="utf-8"))
    e0 = P["timeline"]["ending"][0]
    total_new = P["timeline"]["ending"][1]
    vo = P.get("voice_override", {})
    vdir = WORK_ROOT / "replace_ending_voice" / folder.name
    vdir.mkdir(parents=True, exist_ok=True)
    import ep_audio as A
    voices, subs = [], []
    for ln in P["lines"]["ending"]:
        vt = vo.get(ln["id"], ln["text"])
        x = voice_wav(vt, vdir / f"{ln['id']}_{__import__("hashlib").sha1(vt.encode()).hexdigest()[:10]}.wav")
        d = len(x) / A.SR
        if ln["at"] + d > ln["until"] + 0.05:
            sys.exit(f"{ln['id']} の声が枠に収まらない（{d:.1f} 秒）")
        voices.append((x, ln["at"])); subs.append((ln["at"], min(ln["until"], ln["at"] + d + 0.6), ln["text"]))
    # 称号の画面：ep_video の render_ending を、この回の plan で描く（別プロセス。作業フォルダの owl・書体を使う）
    title_end = total_new - e0 - ES.DURATION
    js = folder / "_subs.json"
    js.write_text(json.dumps({"subs": subs, "e0": e0, "title_end": title_end}, ensure_ascii=False), encoding="utf-8")
    out = WORK_ROOT / "replace_ending" / (folder.name + "_title")
    out.mkdir(parents=True, exist_ok=True)
    r = subprocess.run([sys.executable, __file__, "_title", str(folder), str(js), str(out)], capture_output=True, text=True)
    js.unlink()
    if r.returncode:
        sys.exit("称号の画面が描けない：" + r.stderr[-800:])
    from PIL import Image
    frames = []
    for i in range(int(round(title_end * 10))):
        frames.append((Image.open(out / f"{i:04d}.png").convert("RGB"), 0.1))
    import endscreen_check as EC
    theme = EC.themes_for(folder)[0]
    prev = object()
    for k in range(int(ES.DURATION * 10)):
        tt = title_end + k / 10
        cur = next((s for a, b, s in subs if a <= tt < b), None)
        if frames and cur == prev and k > 0:
            frames[-1] = (frames[-1][0], frames[-1][1] + 0.1)
        else:
            frames.append((ES.frame(theme=theme, subtitle=cur), 0.1))
        prev = cur
    old = folder / "video_old.mp4"
    total_old = ffprobe_dur(old)
    oa, sr = read_audio(old, e0, total_old, folder / "_old_end.wav")
    (folder / "_old_end.wav").unlink()
    mix = tail_audio(oa, e0, total_new, voices)
    for f in out.iterdir():
        f.unlink()
    out.rmdir()
    return e0, total_new, frames, mix, sr


def _title(folder, js, out):
    """別プロセス：ep_video の画面の部品で、称号の画面（字幕つき）を 0.1 秒ごとに PNG に描く。"""
    folder = Path(folder)
    os.environ["KOYOMI_EPISODE_DIR"] = str(folder)
    J = json.loads(Path(js).read_text(encoding="utf-8"))
    work = WORK_ROOT / folder.name
    work.mkdir(parents=True, exist_ok=True)
    import make_episode as M
    fontp = M.setup(work)
    vj = work / "voice" / "voice.json"
    if not vj.exists():   # 声のキャッシュが無い回：エンディングの声だけの表（口の動きと字幕に使う）
        vj.parent.mkdir(parents=True, exist_ok=True)
        vj.write_text(json.dumps([{"id": f"x{i}", "start": J["e0"] + a, "dur": max(0.5, b - a - 0.6), "subtitle": s}
                                  for i, (a, b, s) in enumerate(J["subs"])], ensure_ascii=False), encoding="utf-8")
    import ep_video as V
    V.setup(str(folder), str(work), str(fontp))
    subs = J["subs"]
    V.subtitle_schedule = lambda: [(J["e0"] + a, J["e0"] + b, s) for a, b, s in subs]
    for i in range(int(round(J["title_end"] * 10))):
        t = J["e0"] + i / 10
        V.render_ending(t).save(Path(out) / f"{i:04d}.png")


def records(folder):
    """終わりの声の記録：新しい声を文字起こしで確かめ（transcript_ending.md）、古い transcript_check.md・readings_check.md の
    エンディングの行（もう使っていない台詞）は「差し替え済み」に書きかえる（時刻の文が記録に残って preflight が止まらないように）。"""
    import re
    folder = Path(folder)
    vdir = WORK_ROOT / "replace_ending_voice" / folder.name
    wavs = sorted(vdir.glob("*.wav"))
    for w in wavs:
        j = w.with_suffix(".json")
        if not j.exists():
            sys.exit(f"{j} が無い")
    r = subprocess.run([sys.executable, str(ROOT / "scripts/transcribe_check.py"), str(folder / "transcript_ending.md")] + [str(w) for w in wavs],
                       capture_output=True, text=True)
    print(r.stdout[-600:], r.stderr[-300:])
    for name in ("transcript_check.md", "readings_check.md"):
        p = folder / name
        if not p.exists():
            continue
        out = []
        for ln in p.read_text(encoding="utf-8").split("\n"):
            if re.search(r"(_end\d|^\| end\d|^\| e[1-4][ （|])", ln) and ln.startswith("|"):
                cells = ln.split("|")
                ln = "|" + cells[1] + "| （2026-12-01 終わり方の直しで差し替え。新しい声は transcript_ending.md） |" + " - |" * max(0, len(cells) - 4)
            out.append(ln)
        p.write_text("\n".join(out), encoding="utf-8")


def tail(folder):
    folder = Path(folder).resolve()
    v, old = folder / "video.mp4", folder / "video_old.mp4"
    if not old.exists():
        if not v.exists():
            sys.exit(f"古い動画（{v}）が手元にない")
        v.rename(old)
    if (folder / "plan.json").exists():
        e0, total_new, frames, mix, sr = tail_spot(folder)
        kind = "spot"
    else:
        pj = folder / "problem.json"
        P = json.loads(pj.read_text(encoding="utf-8"))
        e0, total_new, frames, mix, sr = tail_text(folder, P, P.get("kind"))
        pj.write_text(json.dumps(P, ensure_ascii=False, indent=1), encoding="utf-8")
        kind = P.get("kind")
    encode(folder, old, e0, frames, mix, total_new, sr)
    tl = folder / "timeline.json"
    if tl.exists():
        T = json.loads(tl.read_text(encoding="utf-8"))
        T["total_sec"] = round(total_new, 1)
        T["ending_start"] = round(e0, 2)
        T["ending_style"] = "2026-12-01"
        tl.write_text(json.dumps(T, ensure_ascii=False, indent=1), encoding="utf-8")
    records(folder)
    print(json.dumps({"folder": folder.name, "kind": kind, "ending_start": e0, "total": round(total_new, 2)}, ensure_ascii=False))


if __name__ == "__main__":
    a = sys.argv[1:]
    if a[0] == "tail":
        tail(a[1])
    elif a[0] == "swap":
        at = a[a.index("--at") + 1] if "--at" in a else None
        if "--next-free" in a:   # 今すでに予約されている長尺の後ろの、7:30 が空いているいちばん早い日（2026-12-01 CEO）
            import youtube_upload as U
            at = next_free_long_slot(U.access_token())
            print("予約：", at)
        swap(a[1], at)
    elif a[0] == "nextfree":
        import youtube_upload as U
        print(next_free_long_slot(U.access_token()))
    elif a[0] == "records":
        records(a[1])
    elif a[0] == "_title":
        _title(a[1], a[2], a[3])
    else:
        sys.exit(__doc__)
