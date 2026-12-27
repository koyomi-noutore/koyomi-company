"""YouTube に出す出口の確認を1か所にまとめる（2026-11-29 CEO：くり返したミス2つを根本から止める。knowledge/episode-checklist.md【厳守・全経路共通】）。

YouTube に送る関数（youtube_upload.upload・set_thumbnail・update_metadata・retitle_and_thumbnail、auto_schedule.book）は、
送る前に必ず gate() を呼ぶ。不合格なら送らない（SystemExit）。出口を通らない方法で YouTube に送ってはいけない。

確かめること：
  ① 声に渡した文に「だい○もん」が無い（BAD_VOICE。ダイヤモンドと聞こえる。声は「○もんめ」）。
     回のフォルダの json/md と、作業フォルダ（.work/<回>/）の voice.json・voice_*.json を読む。
  ② 長尺のサムネは左右が同じ絵（thumb_same_check.py）。2026-11-30 の新しい標準では間違い探し（記録の kind=spot）だけ。
     文字クイズ（kind=quiz）は左右に並べないので対象外。ただし絵の回（q*_a.png がある回）で kind=quiz の記録なら不合格。
  ③ 長尺のサムネの右下の角に文字が無い（thumb_badge_check.py）。新しい標準（記録に std）では、下の段は8文字まで・中央ぞろえ・
     上の帯の字が帯に収まる（下の段が右下の時間表示に少しかかるのはよい）
  ④ 長尺はサムネ画像がある（サムネの無い長尺は、上げない・予約しない）
  ⑤ 絵を使う回（q*_a.png がある）は、アップロードのとき picture_natural_check.py の絵の確認も通す
     （⑤はアップロードのときだけ。在庫のサムネの差し替えやタイトルの変更では、もう出ている絵なので見ない）
  ⑥ 長尺のアップロードのときは、最後の20秒が終了画面の標準（endscreen_check.py：枠と丸の中が空・字幕は subtitle_zone の中・25秒以上。
     knowledge/endscreen.md、2026-11-30 CEO）。⑥もアップロードのときだけ（終了画面の標準より前に作った在庫の動画を、
     サムネの差し替え・タイトルの変更・予約（thumbnail・title・schedule）では止めない）
  ⑩ 長尺のアップロードのときは、5問目の答えのあとの登録の呼びかけ（2026-12-13 CEO決定・scripts/cta.py）が入っている記録がある。
     間違い探し＝plan.json の timeline.cta と screens.cta_style（scripts/add_cta.py）、文字クイズ・虫めがね＝timeline.json の cta_at と cta_style
     （text_long.py・mushi_long.py の build が書く）。⑩もアップロードのときだけ（在庫のサムネ・タイトル・予約では止めない）
ショートのサムネは動画の0秒目の画面で、2枚並べた絵ではないので②③は対象外（①は見る）。

  ⑪ ショートは予約のあと（gate_scheduled_thumb。2026-12-22 事業部長）：logs/short_thumbs.csv に行があり、その画像
     （thumb0.jpg。どれが違う系は thumb_same.jpg）が同じで、thumb0.jpg が動画の0秒の画面と一致するかを確かめる。
     配信中の縦のサムネ（i.ytimg.com の oar2.jpg）が取れれば比べる（一致で「合格」）。取れない（非公開の動画）ときは
     「登録済み（表示は未確認）」で、予約完了ではない（毎朝6:41の Studio の差し替え・照合で確定する）。
     API の値（16:9 のサムネ）では合格にしない。thumbnails.set はショートに使わない。予約は自動で外さない。

  ⑬BGM・⑭効果音・⑮考える時間10秒以上（2026-12-22 CEO。長尺・ショートの両方。アップロードのときだけ）：
     video.mp4 の音と記録を scripts/audio_check.py で数値で確かめる。基準はそのファイルの先頭。確かめられないものは不合格。

  ⑯⑰ 説明欄の先頭の「こよみ先生の一言」と題名のハッシュタグ（2026-12-27 CEO。scripts/koyomi_note.py）：アップロードと説明欄の書き換えで、
     一言が無い・前の回と同じ文・効果をうたうものは止める。題名のハッシュタグは3つまで（前の日と同じ組み合わせは警告）。

使い方：python3 scripts/preflight.py <回のフォルダ> [upload|thumbnail|title|metadata] [--short] [--thumb <画像>]
       python3 scripts/preflight.py --scheduled-shorts [--since 2026-12-23]   # 予約中のショートを全部⑪で確かめる
       python3 scripts/preflight.py --thumb-check <動画ID> <フォルダ>        # 1本だけ（API を使わない）
"""
import sys as _sys, pathlib as _pl; _sys.path.insert(0, str(_pl.Path(__file__).resolve().parent))
from koyomi_paths import WORK_ROOT, work_dir   # 作業ファイルの置き場所（2026-12-20）
import json
import re
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

# 「だい○もん」（だい、よんもん／だいよんもん／だい じゅうもん 等）。「○もんめ」は通す。ep_timeline.py もこれを使う（定義は1か所）
BAD_VOICE = re.compile(r"だい[、 ]?(いち|に|さん|よん|ご|ろく|なな|はち|きゅう|じゅう)[ぁ-ん]*?もん(?!め)")
# 2026-12-01 CEO：声の台詞に公開の時刻（○時）を入れない（「毎朝8時半に問題が届きます」→「毎朝、問題が届きます」）
BAD_TIME = re.compile(r"[0-9０-９一二三四五六七八九十]+\s*時\s*(半|ちょうど)?\s*に|[0-9０-９一二三四五六七八九十]+時半|(はち|しち|ろく|く|じゅう)じ\s*はん")
NOT_VOICE = ("description.md", "upload.json", "audit.md", "check.json", "image_usage.jsonl")
CACHE = WORK_ROOT


def voice_texts(folder):
    """声に渡した文の記録を集める（ファイル名, 文）。"""
    folder = Path(folder)
    files = [p for p in folder.rglob("*") if p.is_file() and p.suffix in (".json", ".md", ".jsonl") and "old" not in p.parts[-2]
             and p.stat().st_size < 5_000_000]
    w = work_dir(folder.name)
    if w.exists():
        files += [p for p in w.rglob("voice*.json") if p.is_file()]
    for p in files:
        try:
            t = p.read_text(encoding="utf-8")
        except Exception:
            continue
        if p.name == "plan.json":   # 読みの対照表（readings）は辞書なので見ない。声に渡すのは timeline・voice_override・voice.json の文
            try:
                j = json.loads(t); j.pop("readings", None); t = json.dumps(j, ensure_ascii=False)
            except Exception:
                pass
        yield p, t


def voice_problems(folder):
    out = []
    for p, t in voice_texts(folder):
        m = BAD_VOICE.search(t)
        if m:
            out.append(f"①声：{p}：「{m.group(0)}」（だい○もん。声は「○もんめ」にする）")
        if p.name not in NOT_VOICE:
            m = BAD_TIME.search(t)
            if m:
                out.append(f"①声：{p}：時刻「{m.group(0)}」（台詞に公開の時刻を入れない。2026-12-01 CEO）")
    return out


def check_text(text, where="声に渡す文"):
    """声を作る直前に呼ぶ（ep_voice.tts・showa_quiz.tts など全ての声の仕組み）。"""
    m = BAD_VOICE.search(text or "")
    if m:
        raise SystemExit(f"{where}に「{m.group(0)}」があります（だい○もん＝ダイヤモンドと聞こえる。「○もんめ」にする。2026-11-29 CEO）：{text}")
    m = BAD_TIME.search(text or "")
    if m:
        raise SystemExit(f"{where}に時刻「{m.group(0)}」があります（台詞に公開の時刻を入れない。「毎朝、問題が届きます」にする。2026-12-01 CEO）：{text}")


def thumb_problems(thumb, folder=None):
    import thumb_same_check as Tc
    import thumb_badge_check as Tb
    out = []
    if thumb is None or not Path(thumb).exists():
        return [f"④サムネ：画像がない（{thumb}）。サムネの無い長尺は上げない・予約しない"]
    if folder is not None and any(Path(folder).glob("q*_a.png")) and Tc.kind_of(thumb) == "quiz":
        out.append(f"②サムネ：間違い探しの回なのに、記録の種類が quiz（左右の確認を飛ばせない）{thumb}")
    ok, d = Tc.check(thumb)
    if not ok:
        out.append(f"②サムネ：左右が同じ絵でない（差={d}）{thumb}")
    ok2, n, why = Tb.check(thumb)
    if not ok2:
        out.append(f"③サムネ：右下の角に文字（{'／'.join(why)}）{thumb}")
    return out


def picture_problems(folder):
    """⑤ 数値の一次チェック。品質監査が目で見て「自然な一つの場面」と判定した絵は、<回>/natural_ok.json（監査が書く。
    {"files": ["q4_a.png", ...], "by": "品質監査", "date": ..., "record": "監査の記録のパス"}）にあれば通す（数値の誤検出のため）。"""
    import picture_natural_check as NC
    ok_rec = Path(folder) / "natural_ok.json"
    ok = set(json.loads(ok_rec.read_text(encoding="utf-8")).get("files", [])) if ok_rec.exists() else set()
    out = []
    for qa in sorted(Path(folder).glob("q*_a.png")):
        if qa.name in ok:
            continue
        out += ["⑤絵：" + x for x in NC.image_problems(qa)]
    return out


def desc_time_problems(folder):
    """説明欄に古い公開時刻（8時半）があれば止める（2026-12-17 事業部長：長尺は朝7:30）。"""
    d = Path(folder) / "description.md"
    if d.exists() and re.search(r"[8８]時半", d.read_text(encoding="utf-8")):
        return ["description.md：説明欄に古い時刻「8時半」がある（今は長尺 朝7時半。knowledge/description-template.md）"]
    return []


def voice_fit_problems(folder):
    """声が枠に収まらない（fits: false）・次の行との間が0.4秒未満は、必ず止める（2026-12-20 CEO。blocking）。
    読むもの：作業フォルダの voice.json（長尺は voice/、ショートは short*/。fits と間）と、
    回のフォルダの timeline.json の voices（clip_shorts・one_short のクリップ。間）。"""
    folder = Path(folder)
    out = []
    w = work_dir(folder.name)
    cand = [w / "voice" / "voice.json"] + sorted(w.glob("short*/voice.json"))
    if folder.name.startswith("short"):                       # ショートのフォルダ（outputs/<回>/short）を直接渡されたとき
        cand += [work_dir(folder.parent.name) / folder.name / "voice.json"]
    for vj in cand:
        if not vj.exists():
            continue
        try:
            res = json.loads(vj.read_text(encoding="utf-8"))
        except Exception:
            continue
        bad = [r["id"] for r in res if r.get("fits") is False]
        if bad:
            out.append(f"⑫声が枠に収まらない（fits: false）：{vj}：{bad}（文を短くするか枠を広げて、その行だけ作り直す）")
        if "voice" in vj.parts[-2]:        # 長尺は行どうしの間も見る（ショートの fits は次の行との間を含む）
            R = sorted(res, key=lambda r: r["start"])
            gaps = [f"{a['id']}→{b['id']}：{b['start'] - a['start'] - a['dur']:.2f}秒" for a, b in zip(R, R[1:])
                    if b["start"] - a["start"] - a["dur"] < 0.4]
            if gaps:
                out.append(f"⑫声と声の間が0.4秒未満：{vj}：{gaps}")
    tl = folder / "timeline.json"
    if tl.exists():
        try:
            T = json.loads(tl.read_text(encoding="utf-8"))
        except Exception:
            T = {}
        vs = T.get("voices") if isinstance(T, dict) else None
        if vs and all(isinstance(v, dict) and {"start", "dur"} <= set(v) for v in vs):
            R = sorted(vs, key=lambda r: r["start"])
            gaps = [f"{a['id']}→{b['id']}：{b['start'] - a['start'] - a['dur']:.2f}秒" for a, b in zip(R, R[1:])
                    if b["start"] - a["start"] - a["dur"] < 0.4]
            if gaps:
                out.append(f"⑫声と声の間が0.4秒未満：{tl}：{gaps}")
    return out


def check(folder, action="upload", thumb=None, short=False):
    folder = Path(folder)
    P = voice_problems(folder)
    P += voice_fit_problems(folder)
    P += desc_time_problems(folder)
    if not short:
        if thumb is None and (folder / "thumbnail.jpg").exists():
            thumb = folder / "thumbnail.jpg"
        P += thumb_problems(thumb, folder)
    if action in ("upload", "title", "metadata"):   # ⑯一言（説明欄を送る upload・metadata）⑰題名のハッシュタグ（2026-12-27 CEO）
        import koyomi_note
        P += ["⑯⑰" + x for x in koyomi_note.folder_problems(folder, need_note=action != "title")]
    if action == "upload":
        P += audio_problems(folder)
        P += picture_problems(folder)
        if not short:
            P += endscreen_problems(folder)
            P += diff_type_problems(folder)
            P += ending_problems(folder)
            P += cross_problems(folder)
            P += cta_problems(folder)
    return P


def audio_problems(folder):
    """⑬⑭⑮（scripts/audio_check.py）。ep_audio の読み込みが呼び出し元の回の設定に影響しないよう、別のプロセスで調べる。"""
    r = subprocess.run([sys.executable, str(Path(__file__).parent / "audio_check.py"), "--json", str(folder)],
                       capture_output=True, text=True)
    try:
        res = json.loads(r.stdout.strip().splitlines()[-1])[0]
    except (ValueError, IndexError):
        return [f"⑬⑭⑮音の確認ができない（scripts/audio_check.py）：{r.stderr.strip()[-300:]}"]
    label = {"bgm": "⑬BGMなし", "sfx": "⑭効果音なし", "think": "⑮考える時間"}
    return [f"{label[k]}：{note}" for k, (ok, note) in res.items() if not ok]


def cta_problems(folder):
    """⑩ 登録の呼びかけ（2026-12-13 CEO決定）：長尺は5問目の答えのあとに約9秒、こよみ先生の声と字幕で入れる。作った仕組みが書く記録で確かめる。"""
    import cta as C
    folder = Path(folder)
    tl = folder / "timeline.json"
    if (folder / "plan.json").exists() and not (folder / "problem.json").exists():      # 間違い探し（make_episode）
        P = json.loads((folder / "plan.json").read_text(encoding="utf-8"))
        cta = P.get("timeline", {}).get("cta")
        if not cta or P.get("screens", {}).get("cta_style") != C.STYLE:
            return ["⑩登録の呼びかけ：plan.json に timeline.cta（2026-12-13 の形）が無い（scripts/add_cta.py で入れて voice→audio→video を作り直す）"]
        if not any(x.get("id", "").startswith("cta") for x in P.get("lines", {}).get("cta", [])):
            return ["⑩登録の呼びかけ：plan.json の lines.cta に台詞が無い"]
        more = P.get("timeline", {}).get("cta_more", [])      # 超長尺（scripts/long_spot.py）：2回目以降の呼びかけにも台詞（lines.extra の cta2...）が要る
        have = {x.get("id") for x in P.get("lines", {}).get("extra", [])}
        miss = [f"cta{k}" for k in range(2, 2 + len(more)) if f"cta{k}" not in have]
        if miss:
            return [f"⑩登録の呼びかけ：2回目以降の呼びかけの台詞が無い {miss}（lines.extra）"]
        if tl.exists():          # 動画を書き出した時の記録（ep_timeline.export）にも入っているか
            T = json.loads(tl.read_text(encoding="utf-8"))
            if not T.get("cta"):
                return ["⑩登録の呼びかけ：timeline.json（書き出した動画の記録）に cta が無い（plan.json を直したあと video を作り直していない）"]
        return []
    if not tl.exists():
        return ["⑩登録の呼びかけ：timeline.json が無い（呼びかけを確かめられない）"]
    T = json.loads(tl.read_text(encoding="utf-8"))
    if T.get("cta_at") is None or T.get("cta_style") != C.STYLE:
        return ["⑩登録の呼びかけ：timeline.json に cta_at（2026-12-13 の形）が無い（text_long.py／mushi_long.py の build で作り直す）"]
    if T.get("cta_sec", 0) < C.LONG_MIN - 0.05:
        return [f"⑩登録の呼びかけ：{T.get('cta_sec')} 秒（{C.LONG_MIN} 秒以上）"]
    return []


def ending_problems(folder):
    """⑧ 終わり方（2026-12-01 改定・2026-12-04 CEO 厳守）：「おつかれさまでした」の画面が無く、最後の答え（間違い探しは称号の発表）のあと
    すぐ終了画面。作った仕組みが書く記録で確かめる（文字クイズ・虫めがね＝timeline.json の ending_style と ending_start、
    間違い探し＝plan.json の screens.ending_style）。最後の20秒の中身は ⑥ endscreen_check が画素で確かめる。"""
    folder = Path(folder)
    out = []
    tl = folder / "timeline.json"
    if (folder / "plan.json").exists() and not (folder / "problem.json").exists():
        P = json.loads((folder / "plan.json").read_text(encoding="utf-8"))
        if P.get("screens", {}).get("ending_style") != "2026-12-01":
            out.append("⑧終わり方：plan.json の screens.ending_style が 2026-12-01 でない（scripts/fix_ending.py で直す。おつかれさまの画面が残る）")
        return out
    if not tl.exists():
        return ["⑧終わり方：timeline.json が無い（終わり方を確かめられない）"]
    T = json.loads(tl.read_text(encoding="utf-8"))
    if T.get("ending_style") != "2026-12-01":
        out.append("⑧終わり方：timeline.json の ending_style が 2026-12-01 でない（古い終わり方＝おつかれさまの画面のおそれ。作り直すか replace_ending.py tail）")
    es, tot = T.get("ending_start"), T.get("total_sec")
    if es is not None and tot is not None and abs((tot - es) - 20.0) > 0.6:
        out.append(f"⑧終わり方：最後の答えから終わりまで {tot - es:.1f} 秒（20秒の終了画面だけにする。おつかれさまの画面を入れない）")
    return out


def cross_problems(folder):
    """⑨ ひらがな十字（2026-12-04 CEO 厳守）：出題中の十字のパネル全体の中心が画面の中心（960, 540）。
    text_long.py が描いたパネルの中心を timeline.json の cross_panel に書く。全問そろっていて、ずれが 3 画素以内。"""
    folder = Path(folder)
    pj = folder / "problem.json"
    if not pj.exists():
        return []
    P = json.loads(pj.read_text(encoding="utf-8"))
    if P.get("kind") != "cross_long":
        return []
    tl = folder / "timeline.json"
    T = json.loads(tl.read_text(encoding="utf-8")) if tl.exists() else {}
    cp = T.get("cross_panel")
    if not cp:
        return ["⑨ひらがな十字：timeline.json に出題中のパネルの中心の記録（cross_panel）が無い（2026-12-04 の形で作り直す）"]
    out = []
    qs = {q for q, _ in cp}
    if len(qs) != len(P.get("questions", [])):
        out.append(f"⑨ひらがな十字：パネルの記録が {len(qs)} 問分（{len(P.get('questions', []))} 問のはず）")
    for q, (x, y) in cp:
        if abs(x - 960) > 3 or abs(y - 540) > 3:
            out.append(f"⑨ひらがな十字：第{q}問の出題中のパネルの中心が ({x}, {y})（画面の中心 960, 540 に置く）")
    return out


def diff_type_problems(folder):
    """⑦ 間違い探しの長尺：違いの種類のかたより（scripts/diff_types.py。2026-12-01 CEO【厳守】）。type の無い違いも止める。"""
    pj = Path(folder) / "plan.json"
    if not pj.exists() or "short" in Path(folder).name:
        return []
    import diff_types as DT
    probs, _ = DT.problems(DT.load(pj), strict=True)
    return ["⑦違いの種類：" + x for x in probs]


def endscreen_problems(folder):
    """⑥ 長尺の最後の20秒が終了画面の標準か（scripts/endscreen_check.py）。"""
    import endscreen_check as EC
    import endscreen_template as ES
    ok, probs, _ = EC.check(folder)
    probs = ([] if ok else probs) + ES.spec_problems()   # 2026-12-13 CEO：Studio の要素の配置（重ならない・範囲内・絵との差10px以内）
    return ["⑥" + x for x in probs]


# ---------- ⑪ ショートの予約のあと：YouTube 上のサムネが0秒目と一致しているか（2026-12-20 事業部長） ----------
REGISTERED = "登録済み（表示は未確認）"
YT_THUMB_LIMIT = 6.0   # 108x192 に縮めた平均の色の差。一致なら 0.5〜3.3、一致していないものは 19 以上（実測 2026-12-20）


def expected_short_thumb(folder):
    """そのショートのサムネとして設定するはずの画像：どれが違う系は thumb_same.jpg、ほかは thumb0.jpg。"""
    import short_thumb0 as ST
    folder = Path(folder)
    return folder / ("thumb_same.jpg" if ST.is_same_kind(folder) else "thumb0.jpg")


def _small(im, centre=False):
    from PIL import Image  # noqa: F401
    im = im.convert("RGB")
    if centre:   # YouTube はショートのサムネを 16:9 の中央に縦長で置く。中央の 9:16 だけを見る
        w, h = im.size
        cw = round(h * 9 / 16)
        x = (w - cw) // 2
        im = im.crop((x, 0, x + cw, h))
    return im.resize((108, 192))


def _imgdiff(a, b):
    from PIL import ImageChops, ImageStat
    return round(sum(ImageStat.Stat(ImageChops.difference(a, b)).mean) / 3, 2)


# 2026-12-22 改：API の値（snippet.thumbnails＝16:9 のサムネ）は、ショートの縦の表示とは別の画像。
# thumbnails.set は 16:9（default〜maxresdefault）だけを変え、縦（i.ytimg.com/vi/<id>/oar2.jpg）は YouTube が選んだコマのまま
# （11/30 に設定し直して公開した TNVZHvnkyZQ などで確認）。合否は縦の画像だけで決め、取れなければ「未確認」。
VERTICAL_URL = "https://i.ytimg.com/vi/{}/oar2.jpg"   # 非公開の動画では 404（取れない）


def youtube_thumb_diff(video_id, folder):
    """(差, 説明)。実際に配信されている縦のサムネを取り、設定するはずの画像と比べる。取れなければ差は None（未確認）。"""
    import io
    import urllib.error
    import urllib.request
    from PIL import Image
    folder = Path(folder)
    exp = expected_short_thumb(folder)
    if not exp.exists():
        return None, f"{exp.name} が無い（short_thumb0.py render／setsame で作る）"
    try:
        with urllib.request.urlopen(VERTICAL_URL.format(video_id), timeout=60) as r:
            data = r.read()
    except (urllib.error.URLError, TimeoutError) as e:
        return None, f"配信されている縦のサムネが取れない（{getattr(e, 'code', e)}。非公開の動画は公開 URL が無い）。YouTube Studio の表示で確かめる"
    yt = _small(Image.open(io.BytesIO(data)))
    d = _imgdiff(yt, _small(Image.open(exp)))
    note = f"{exp.name} との差 {d}"
    t0 = folder / "thumb0.jpg"
    if exp.name == "thumb_same.jpg" and t0.exists():   # どれが違う系：違う方を含む0秒目より、含まない絵に近いこと
        d0 = _imgdiff(yt, _small(Image.open(t0)))
        note += f"（違う方を含む thumb0.jpg との差 {d0}）"
        if d0 < d - 0.3:
            return YT_THUMB_LIMIT + 1, note + "：違う方が写っているほうに近い"
    return d, note


def thumb_local_problem(video_id, folder):
    """CSV の行と、動画の0秒の画面の確認。(状態, 説明)。問題が無ければ (None, 説明)。"""
    import subprocess
    import tempfile
    from PIL import Image
    import short_thumb0 as ST
    folder = Path(folder)
    exp = expected_short_thumb(folder)
    if not exp.exists():
        return "不合格", f"{exp.name} が無い"
    row = next((r for r in ST.csv_rows() if r[1] == video_id), None)
    if row is None:
        return "不合格", "logs/short_thumbs.csv に行が無い（short_thumb0.py csv <フォルダ>）"
    if row[3] != exp.name or not row[4] or bin(int(row[4], 16) ^ int(ST.ahash(exp), 16)).count("1") > 2:
        return "不合格", f"CSV の行の画像が {exp.name} と違う（short_thumb0.py csv で入れ直す）"
    video, t0 = folder / "video.mp4", folder / "thumb0.jpg"
    if not video.exists() or not t0.exists():
        return "未確認", "動画か thumb0.jpg が手元に無く、0秒の画面と比べられない"
    with tempfile.TemporaryDirectory() as t:
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-ss", "0", "-i", str(video), "-frames:v", "1", "-q:v", "2", f"{t}/0.jpg"], check=True)
        d = _imgdiff(_small(Image.open(f"{t}/0.jpg")), _small(Image.open(t0)))
    if d > YT_THUMB_LIMIT:
        return "不合格", f"thumb0.jpg が動画の0秒の画面と違う（差 {d}）"
    return None, f"CSV あり・0秒の画面との差 {d}"


def thumb_online_status(video_id, folder):
    """("合格"|"登録済み（表示は未確認）"|"不合格"|"未確認", 説明)"""
    st, local = thumb_local_problem(video_id, folder)
    if st:
        return st, local
    d, note = youtube_thumb_diff(video_id, folder)
    if d is None:
        return REGISTERED, f"{local}／{note}"
    if d > YT_THUMB_LIMIT:
        return "不合格", f"配信されている縦のサムネが0秒目（または thumb_same）と一致しない：{note}（上限 {YT_THUMB_LIMIT}）"
    return "合格", f"{local}／{note}"


def gate_scheduled_thumb(video_id, folder, when=None):
    """予約のあとの確認（auto_schedule.book・theme_short_publish・one_short_publish から）。when（予約の時刻）があれば先に
    logs/short_thumbs.csv に足す。結果は upload.json の thumb_check に書く。予約は外さない。長尺は見ない。"""
    f = Path(folder) / "upload.json"
    try:
        up = json.loads(f.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        up = None
    if up is not None and up.get("short") is False:
        print(f"⑪サムネ：長尺なので0秒目との照合はしない {video_id}")
        return "対象外"
    if when and up is not None and up.get("video_id") == video_id:
        import short_thumb0 as ST
        try:
            ST.record(folder, when=when)
        except SystemExit as e:   # CSV に足せなくても予約の記録は続ける（下の確認で不合格になる）
            print(e)
    st, note = thumb_online_status(video_id, folder)
    if up is not None and up.get("video_id") == video_id:
        up["thumb_check"] = st
        f.write_text(json.dumps(up, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"⑪サムネ：{st} {video_id} {note}")
    if st == REGISTERED:
        print("  CSV の行と画像を今日中に main に入れる。予約完了は Studio の表示を確かめてから")
    elif st != "合格":
        print("  予約は入っているが、予約完了ではない")
    return st


def unbook(video_id):
    """予約（publishAt）を外す。非公開のまま。"""
    import schedule_sync as SS
    from youtube_upload import access_token
    v = SS.call(f"https://www.googleapis.com/youtube/v3/videos?part=status&id={video_id}", access_token())["items"][0]["status"]   # videos.list で直接読む（search の割り当てを使わない。2026-12-21）
    body = {"id": video_id, "status": {k: v[k] for k in ("embeddable", "license", "publicStatsViewable", "selfDeclaredMadeForKids", "containsSyntheticMedia") if k in v}}
    body["status"]["privacyStatus"] = "private"
    SS.call("https://www.googleapis.com/youtube/v3/videos?part=status", access_token(), body, "PUT")


def scan_scheduled_shorts(since=None):
    """予約中のショート（長尺でないもの）を全部、⑪で確かめる。since は日付（JST）。(合格数, 不合格の一覧, 未確認の一覧) を返す。登録済み（表示は未確認）は未確認に入れる。"""
    import schedule_sync as SS
    folders = {}
    for f in (Path(__file__).resolve().parent.parent).glob("outputs/**/upload.json"):
        try:
            folders[json.loads(f.read_text(encoding="utf-8")).get("video_id")] = f.parent
        except Exception:
            pass
    vs = SS.youtube_videos()
    ok, bad, unknown = 0, [], []
    for vid, v in sorted(vs.items(), key=lambda kv: str(kv[1]["status"].get("publishAt"))):
        st, t = SS.state(v)
        if st != "予約" or SS.kind(v) == "長尺" or (since and t.date() < since):
            continue
        f = folders.get(vid)
        if f is None:
            unknown.append((vid, t, "動画のフォルダが見つからない"))
            continue
        r, note = thumb_online_status(vid, f)
        if r == "合格":
            ok += 1
        else:
            (bad if r == "不合格" else unknown).append((vid, t, note))
    return ok, bad, unknown


def gate(folder, action="upload", thumb=None, short=False):
    P = check(folder, action, thumb, short)
    print(f"出口の確認（{action}）：{'合格' if not P else '不合格'} {folder}" + ("" if short else f"  サムネ={thumb or Path(folder) / 'thumbnail.jpg'}"))
    if P:
        raise SystemExit("YouTube に送りません（scripts/preflight.py。2026-11-29 CEO【厳守・全経路共通】）：\n  " + "\n  ".join(P))


def gate_thumb_only(thumb):
    """回のフォルダが分からないサムネの設定（長尺）のとき：②③④だけ。"""
    P = thumb_problems(thumb)
    if P:
        raise SystemExit("サムネを設定しません（scripts/preflight.py）：\n  " + "\n  ".join(P))


if __name__ == "__main__":
    a = sys.argv[1:]
    if "--thumb-check" in a:   # 1本だけ：--thumb-check <動画ID> <フォルダ>（API を使わない）
        vid, fol = a[a.index("--thumb-check") + 1], a[a.index("--thumb-check") + 2]
        st, note = thumb_online_status(vid, fol)
        print(f"⑪{st} {vid} {note}")
        sys.exit(0 if st in ("合格", REGISTERED) else 1)
    if "--scheduled-shorts" in a:
        import datetime as _dt
        since = _dt.date.fromisoformat(a[a.index("--since") + 1]) if "--since" in a else None
        okn, bad, unknown = scan_scheduled_shorts(since)
        print(f"⑪予約中のショート：合格 {okn} 本／不合格 {len(bad)} 本／未確認 {len(unknown)} 本")
        for label, rows in (("不合格", bad), ("未確認", unknown)):
            for vid, t, why in rows:
                print(f"  {label} {vid} {t:%m/%d %H:%M} {why}")
        sys.exit(1 if bad or unknown else 0)
    short = "--short" in a
    th = a[a.index("--thumb") + 1] if "--thumb" in a else None
    pos = [x for i, x in enumerate(a) if not x.startswith("--") and (i == 0 or a[i - 1] != "--thumb")]
    P = check(pos[0], pos[1] if len(pos) > 1 else "upload", th, short)
    print("合格" if not P else "不合格\n  " + "\n  ".join(P))
    sys.exit(1 if P else 0)
