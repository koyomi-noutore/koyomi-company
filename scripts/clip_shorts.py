"""長尺（10問版）の問題から、3問を続けて出すショートを作る（2026-12-13 CEO決定。1本の長尺から3本）。
ep_short.py（1問のショート）の部品（画面の作り・幕・矢印・赤丸）をそのまま使い、3問を順に出す。
  各問：出題（暗い幕で「○問目」→ 考える時間 → 残り5秒のカウント）→ 答え（赤丸と声）
  最後：約3秒の登録の呼びかけ（「こよみ先生」で探して、チャンネル登録してね）→ 「全10問はこちら」＋左下を指す矢印（関連動画のリンクの位置）
  0秒目の画面（サムネ）は ep_short と同じ暗い幕と大きな文字（knowledge/shorts.md）。

1問だけ（--clip名=3 のように問を1つ）なら、60秒以内の形（最後の2〜3秒が登録のお願い。2026-12-14）。
使い方：
  python3 scripts/clip_shorts.py build <ソース> <出力の親フォルダ> <クリップ名>=<問,問,問> ... --long-id ID --long-title 題 --theme 題材 [--only クリップ名]
     ソース：回のフォルダ、または git:<コミット>:<回のフォルダ>（その版の plan.json・answers.json・q*_a/b.png を .work/clip_src/ に取り出す。今のフォルダは書き換えない）
作業フォルダ：.work/clip_<回>_<クリップ名>/（声のwavと隣のjson・mix.wav）。transcribe_check.py に渡す。
"""
import sys as _sys, pathlib as _pl; _sys.path.insert(0, str(_pl.Path(__file__).resolve().parent))
from koyomi_paths import WORK_ROOT, work_dir   # 作業ファイルの置き場所（2026-12-20）
import json, os, re, subprocess, sys, tarfile, io, wave, datetime
from pathlib import Path

HERE = Path(__file__).parent
sys.path.insert(0, str(HERE))
CACHE = WORK_ROOT

THINK = {"やさしい": 14.0, "初級": 18.0, "中級": 22.0, "上級": 26.0}   # 考える時間（幕が消えてから時間切れまで）
CLIP_INTRO_MIN = 3.6          # 最初の幕を出す最小秒（ep_short の INTRO_VEIL）
Q_VEIL = 2.4                  # 2問目・3問目の頭の幕（「2問目」）
ANS_HOLD = 1.4                # 最後の赤丸のあと、次へ行くまでの余韻
TAP_VOICE = "わかったら、がめんを、にかいタップしてね。"
TAP_DUR = 2.7
REG_VOICE = "こよみせんせいで、さがして、チャンネルとうろくしてね。"
ALL_VOICE = "ぜんぶで、じゅうもんは、ひだりしたから。"
HOOK = "3問で脳トレ"
WHITE, YELLOW, ORANGE = (255, 255, 255), (255, 214, 0), (255, 160, 120)


def source_dir(spec):
    """ソースの指定から、plan.json のある回のフォルダを返す。git:<rev>:<path> はその版を取り出す。"""
    if not spec.startswith("git:"):
        return Path(spec).resolve()
    _, rev, path = spec.split(":", 2)
    root = Path(__file__).resolve().parent.parent
    dest = CACHE / "clip_src" / f"{Path(path).name}_{rev}"
    if not (dest / "plan.json").exists():
        dest.mkdir(parents=True, exist_ok=True)
        raw = subprocess.check_output(["git", "-C", str(root), "archive", rev, path])
        with tarfile.open(fileobj=io.BytesIO(raw)) as tf:
            for m in tf.getmembers():
                if m.isfile():
                    m.name = Path(m.name).relative_to(path).as_posix()
                    tf.extract(m, dest)
    return dest


class Clip:
    def __init__(self, S, V, A, T, ep, out, name, qs, info):
        self.S, self.V, self.A, self.T = S, V, A, T
        self.ep, self.out, self.name, self.qs, self.info = Path(ep), Path(out), name, qs, info
        self.work = work_dir(f"clip_{info['long_id']}_{name}") if CACHE == WORK_ROOT else CACHE / f"clip_{info['long_id']}_{name}"
        self.work.mkdir(parents=True, exist_ok=True)
        self.out.mkdir(parents=True, exist_ok=True)
        P = json.loads((self.ep / "plan.json").read_text(encoding="utf-8"))
        self.PQ = {q["q"]: q for q in P["questions"]}
        self.AQ = {q["q"]: q for q in json.loads((self.ep / "answers.json").read_text(encoding="utf-8"))["questions"]}
        self._cache = {}
        self.dry, self.would_regen, self.all_ids = False, [], []

    def plan_voices(self):
        """声を作る前に「作り直す行の一覧」を出し、KOYOMI_ONLY_LINES 以外の行が入っていたら止める（2026-12-20 CEO）。
        build_timeline を声なしで1回走らせて洗い出す。声は1行も作らない。"""
        self.dry, self.would_regen = True, []
        try:
            self.build_timeline()
        finally:
            self.dry = False
        finished = (self.out / "video.mp4").exists()
        self.V.guard(f"クリップ {self.name} の声 {self.work}", list(dict.fromkeys(self.would_regen)), self.all_ids, finished=finished)

    @staticmethod
    def intro_b():
        return os.environ.get("KOYOMI_INTRO", "A") == "B"

    # ---------- 声 ----------
    def tts(self, lid, text):
        """声を作る（同じ文なら作り直さない）。voice_<lid>.wav と、隣に {"voice_text"} の json（文字起こしの確認用）。"""
        left = self.T.KANJI.findall(text) + re.findall(r"[0-9０-９]", text)
        if left:
            raise SystemExit(f"声に渡す文に漢字・数字が残っている：{lid}：{text}")
        wav = self.work / f"voice_{lid}.wav"
        meta = wav.with_suffix(".json")
        if lid not in self.all_ids:
            self.all_ids.append(lid)
        if wav.exists() and meta.exists() and json.loads(meta.read_text(encoding="utf-8")).get("voice_text") == text:
            with wave.open(str(wav)) as w:
                return w.getnframes() / w.getframerate()
        if self.dry:                  # 作り直す行の洗い出し（声は作らない）
            self.would_regen.append(lid)
            return 2.0
        dur = self.V.tts_line(text, wav)
        meta.write_text(json.dumps({"voice_text": text}, ensure_ascii=False), encoding="utf-8")
        with open(self.work / "usage.jsonl", "a", encoding="utf-8") as f:
            f.write(json.dumps({"time": datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds"),
                                "id": lid, "chars": len(text)}, ensure_ascii=False) + "\n")
        return dur

    def say(self, lid, text, start, sub):
        d = self.tts(lid, text)
        self.voices.append({"id": lid, "lid": lid, "start": round(start, 2), "dur": round(d, 2), "text": text, "sub": sub})
        return d

    # ---------- 台本（時刻） ----------
    def build_timeline(self):
        T = self.T
        self.voices, self.tl = [], []
        t = 0.0
        for k, q in enumerate(self.qs):
            Q = self.PQ[q]
            n = k + 1
            MON = {1: "いち", 2: "に", 3: "さん"}[n]
            intro = f"{n}問目。違いは3つです。見つけられますか。" if k == 0 else f"{n}問目。違いは3つです。"
            vt = (f"{MON}もんめ。ちがいは、みっつです。みつけられますか。" if k == 0
                  else f"{MON}もんめ。ちがいは、みっつです。")
            if k == 0 and self.intro_b():   # 冒頭テスト①のB（2026-12-20 CEO承認。1問だけのショート）：one_short.py --variant B と同じ声・字幕
                vt, intro = "みっつ、みつけられますか。", "3つ、見つけられますか？"
            d_intro = self.tts(f"c{n}_intro", vt)
            veil = max(CLIP_INTRO_MIN if k == 0 else Q_VEIL, 0.3 + d_intro + 0.5)
            think = THINK[Q["level"]]
            solve = t + veil + think
            self.voices.append({"id": f"c{n}_intro", "lid": f"c{n}_intro", "start": round(t + 0.3, 2), "dur": round(d_intro, 2), "text": vt, "sub": intro})
            off = think - 10 if think >= 14 else think / 2     # 残り約12秒（shorts.md 2026-11-25）。声だけ
            tap = t + veil + max(0.5, min(off, think - 5.5 - TAP_DUR) - 2.0)
            self.say("tap", TAP_VOICE, tap, "わかったら、画面を2回タップしてね。")
            seg = {"k": k, "q": q, "level": Q["level"], "start": t, "veil": veil, "solve": solve, "ans": []}
            a0 = T.to_voice(f"q{q}_ans0", Q.get("answers_intro", "答えです。"))
            d0 = self.say(f"q{q}_ans0", a0, solve, "答えです。")
            cur = solve + max(1.6, d0 + 0.6)
            for i, dif in enumerate(Q["diffs"]):
                line = dif.get("short_line", dif["line"])
                self.say(f"q{q}_ans{i + 1}", T.to_voice(f"q{q}_ans{i + 1}", line), cur, line)
                d = self.voices[-1]["dur"]
                seg["ans"].append(round(cur, 2))
                cur += max(2.8, d + 0.8)
            seg["end"] = round(cur - 0.8 + ANS_HOLD, 2)
            self.tl.append(seg)
            t = seg["end"]
        # 1問だけのショート（60秒以内。2026-12-14）は、最後の2〜3秒が登録のお願い（先に「全10問は左下」）。3問の形は今までどおり（登録→全10問）
        self.outro_kinds = ("all", "reg") if len(self.qs) == 1 else ("reg", "all")
        LINE = {"reg": ("reg", REG_VOICE, "「こよみ先生」で探して、チャンネル登録してね。", 3.0, 0.4),
                "all": ("all", os.environ.get("KOYOMI_ALL_VOICE", ALL_VOICE), "全10問は、左下からどうぞ。", 3.6, 1.0)}
        ids = []
        tt = t
        for kind in self.outro_kinds:
            lid, vt, sub, mn, pad = LINE[kind]
            d_ = self.say(lid, vt, tt + 0.2, sub)
            ln = max(mn, d_ + pad)
            ids.append(ln)
            tt += ln
        a_len, b_len = ids
        self.outro_a, self.outro_b, self.total = t, round(t + a_len, 2), round(t + a_len + b_len, 2)
        return self.total

    # ---------- 音 ----------
    def audio(self):
        import numpy as np
        from scipy.ndimage import uniform_filter1d
        A, S = self.A, self.S
        SR = 48000
        n = int(self.total * SR)
        tt = np.arange(n) / SR

        def put(track, x, at):
            s = int(at * SR); e = min(n, s + len(x))
            if e > s:
                track[s:e] += x[:e - s]
        vo = np.zeros(n)
        stats = {}
        for v in self.voices:
            x = A.read_wav(self.work / f"voice_{v['lid']}.wav")
            sp = x[np.abs(x) > 0.01]
            rms = np.sqrt(np.mean(sp ** 2)) + 1e-9
            stats[v["id"]] = {"clipped": int((np.abs(x) >= 0.976).sum()), "rms_db": round(float(20 * np.log10(rms)), 1)}
            x = x * (10 ** (S.VOICE_RMS_DB / 20) / rms)
            put(vo, np.clip(x, -0.9, 0.9), v["start"])
        self.voice_stats = stats
        vo *= 0.6 / max(np.abs(vo).max(), 1e-9)
        sfx = np.zeros(n)
        for seg in self.tl:
            put(sfx, A.chime((79, 84, 88), 0.18), seg["start"])
            for kk in range(5):
                put(sfx, A.tick(), seg["solve"] - 5 + kk)
            put(sfx, A.chime((84, 79), 0.25), seg["solve"])
            for a in seg["ans"]:
                put(sfx, A.pon(), a)
        put(sfx, A.chime((84, 88), 0.25, 0.16), self.outro_a)
        music = self.bgm(n)
        act = uniform_filter1d((np.abs(vo) > 0.01).astype(float), int(0.3 * SR), mode="constant") > 0.02
        duck = uniform_filter1d(np.where(act, 0.45, 1.0), int(0.15 * SR), mode="nearest")
        gain = np.ones(n)
        for seg in self.tl:   # 考えている間はBGMを少し小さく（ep_short と同じ 0.7）
            gain[(tt >= seg["start"]) & (tt < seg["solve"])] = 0.7
        fade = np.clip(np.minimum(tt / 0.3, (self.total - tt) / 1.5), 0, 1)
        mix = vo + sfx + music * gain * duck * fade
        mix *= min(1.0, 0.95 / np.abs(mix).max())
        st = np.repeat((mix * 32767).astype(np.int16)[:, None], 2, axis=1)
        with wave.open(str(self.work / "mix.wav"), "wb") as w:
            w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR); w.writeframes(st.tobytes())

    _BGM = {}

    def bgm(self, n):
        import numpy as np
        if "m" not in self._BGM:
            self._BGM["m"] = self.A.bgm()
        m = self._BGM["m"]
        if len(m) < n:
            m = np.tile(m, int(np.ceil(n / len(m))))
        return m[:n]

    # ---------- 画面 ----------
    def load_pictures(self):
        from PIL import Image, ImageDraw
        S = self.S
        S.apply_season()
        self.pairs = {}
        for q in self.qs:
            crop = tuple(self.AQ[q]["content_px"])
            base = Image.new("RGB", (S.W, S.H), S.BG)
            for side, y in S.YS.items():
                im = Image.open(self.ep / f"q{q}_{side}.png").convert("RGB").crop(crop).resize((S.PW, S.PH), Image.LANCZOS)
                base.paste(im, (S.PX, y))
                ImageDraw.Draw(base).rectangle((S.PX - 4, y - 4, S.PX + S.PW + 3, y + S.PH + 3), outline=S.FRAME, width=4)
            self.pairs[q] = base
        nb = WORK_ROOT / "fonts/package/900Black/NotoSansJP_900Black.ttf"
        if not nb.exists():
            raise SystemExit(f"フォントがありません：{nb}")
        S.CTX.update(bold=str(nb), font=str(nb), drawn=[])

    def circles(self, im, q, shown):
        from PIL import ImageDraw
        S = self.S
        S.CTX["Q"] = self.AQ[q]
        S.CROP = tuple(self.AQ[q]["content_px"])
        d = ImageDraw.Draw(im)
        for i in shown:
            a = self.AQ[q]["answers"][i]
            for side in "ab":
                x0, y0, x1, y1 = S.circle_box(a, side)
                d.ellipse((x0 - 10, y0 - 10, x1 + 10, y1 + 10), outline=(255, 255, 255), width=12)
                d.ellipse((x0 - 7, y0 - 7, x1 + 7, y1 + 7), outline=S.RED, width=8)
        for i in shown:
            a = self.AQ[q]["answers"][i]
            for side in "ab":
                x0, y0, x1, y1 = S.circle_box(a, side)
                bx, by = min(max(x1 + 4, S.PX + 26), S.PX + S.PW - 26), min(max(y0 - 4, S.YS[side] + 26), S.YS[side] + S.PH - 26)
                d.ellipse((bx - 26, by - 26, bx + 26, by + 26), fill=S.RED, outline=(255, 255, 255), width=3)
                d.text((bx, by + 1), str(i + 1), font=S.font(34), fill=(255, 255, 255), anchor="mm")
        return im

    def render(self, t):
        """戻り値：(絵, キー)。キーが None なら動いている場面（幕・矢印）。"""
        S = self.S
        if t >= self.outro_a:
            seg = self.tl[-1]
            base = self.circles(self.pairs[seg["q"]].copy(), seg["q"], range(3))
            kind = self.outro_kinds[0] if t < self.outro_b else self.outro_kinds[1]
            t0 = self.outro_a if t < self.outro_b else self.outro_b
            if kind == "reg":
                k = min(1.0, (t - t0) / 0.5)
                return S.veil(base, [("こよみ先生で探して", 88, WHITE), ("チャンネル登録", 120, YELLOW), ("してね！", 130, WHITE)], k), None
            k = min(1.0, (t - t0) / 0.3)
            return S.veil(base, [("全10問はこちら", 100, WHITE), ("左下をクリック", 120, YELLOW)], max(k, 0.95), arrow_t=t - t0), None
        seg = next(s for s in self.tl if s["start"] <= t < s["end"])
        q = seg["q"]
        shown = tuple(i for i, a in enumerate(seg["ans"]) if t >= a)
        lt = t - seg["start"]
        if lt < seg["veil"]:
            fin = 1.0 if seg["k"] == 0 else min(1.0, lt / 0.2)
            fout = max(0.0, (seg["veil"] - lt) / 0.5) if lt >= seg["veil"] - 0.5 else 1.0
            base = self.circles(self.pairs[q].copy(), q, ())
            if seg["k"] == 0 and self.intro_b():
                lines = [("3つ見つけたら", 130, WHITE), ("天才！", 170, YELLOW)]
            elif seg["k"] == 0:
                lines = [("違いは3つ", 170, YELLOW), ("見つけられますか？", 104, WHITE), (HOOK if len(self.qs) > 1 else "1問で脳トレ", 110, ORANGE)]
            else:
                lines = [(f"{seg['k'] + 1}問目", 170, YELLOW), ("違いは3つ", 130, WHITE)]
            return S.veil(base, lines, min(fin, fout)), None
        key = (q, shown)
        if key not in self._cache:
            self._cache[key] = self.circles(self.pairs[q].copy(), q, shown)
        return self._cache[key], key

    def video(self):
        S = self.S
        self.load_pictures()
        tmp = self.work / "video_noaudio.mp4"
        cmd = ["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{S.W}x{S.H}", "-r", str(S.FPS),
               "-i", "-", "-c:v", "libx264", "-preset", "medium", "-crf", "20", "-tune", "animation", "-pix_fmt", "yuv420p", str(tmp)]
        p = subprocess.Popen(cmd, stdin=subprocess.PIPE)
        last_key, last_bytes = None, None
        for i in range(int(self.total * S.FPS)):
            im, key = self.render(i / S.FPS)
            if key is not None and key == last_key:
                b = last_bytes
            else:
                b = im.convert("RGB").tobytes()
                last_key, last_bytes = key, b
            p.stdin.write(b)
        p.stdin.close(); assert p.wait() == 0
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(tmp), "-i", str(self.work / "mix.wav"), "-map", "0:v", "-map", "1:a",
                        "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-movflags", "+faststart", "-shortest",
                        str(self.out / "video.mp4")], check=True)
        tmp.unlink()

    # ---------- 確認 ----------
    def check(self):
        S = self.S
        problems = []
        r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration:stream=codec_type,width,height", "-of", "json",
                            str(self.out / "video.mp4")], capture_output=True, text=True, check=True)
        pr = json.loads(r.stdout)
        v = next(s for s in pr["streams"] if s["codec_type"] == "video")
        dur = float(pr["format"]["duration"])
        if (v["width"], v["height"]) != (S.W, S.H):
            problems.append(f"大きさ {v['width']}x{v['height']}")
        limit = 60 if len(self.qs) == 1 else 180      # 1問のショートは60秒以内（2026-12-14）
        if dur > limit:
            problems.append(f"長さ {dur:.1f}秒 が{limit}秒を超える")
        vs = sorted(self.voices, key=lambda x: x["start"])
        for a, b in zip(vs, vs[1:]):
            if a["start"] + a["dur"] > b["start"] - 0.4:      # 2026-12-20 CEO：声と声の間 0.4秒未満は blocking（fits: false）
                problems.append(f"声が重なる・詰まる：{a['id']}→{b['id']}（{b['start'] - a['start'] - a['dur']:.2f}秒）")
        for seg in self.tl:
            for v_ in vs:
                if v_["lid"] == "tap" and seg["start"] <= v_["start"] < seg["end"] and v_["start"] + v_["dur"] > seg["solve"] - 5.5:
                    problems.append(f"2回タップの声がカウント音にかかる（{seg['q']}問）")
        st = self.voice_stats
        if any(x["clipped"] > 0 for x in st.values()):
            problems.append("声が割れている")
        lv = [x["rms_db"] for x in st.values()]
        if max(lv) - min(lv) > 6:
            problems.append("セリフごとの声の大きさの差が6dBを超える")
        S.CTX["drawn"] = []
        for t in [0.5] + [s_["start"] + 0.5 for s_ in self.tl[1:3]] + [self.outro_a + 1.0, self.outro_b + 1.0]:
            self.render(t)
        for name, (x0, y0, x1, y1) in S.CTX["drawn"]:
            if x0 < S.EDGE_X or x1 > S.W - S.EDGE_X or y0 < S.TOP_UI:
                problems.append(f"{name} が端にかかる")
        res = {"duration": round(dur, 2), "size": [v["width"], v["height"]], "questions": self.qs,
               "levels": [s["level"] for s in self.tl], "voice": st, "problems": problems}
        (self.out / "check.json").write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
        return res

    def write_meta(self):
        info = dict(self.info)
        info["theme"] = re.sub(r"\s*全\d+問$", "", info["theme"])   # 「全10問」が説明欄・見出しで重なる（監査 G-2、2026-12-20）。--theme に「全10問」を付けても1回だけ
        n = int(self.name[-1])
        circ = "①②③"[n - 1]
        one = len(self.qs) == 1
        title = (f"シニアの間違い探し｜{self.PQ[self.qs[0]]['scene']}の1問 #間違い探し #脳トレ #シニア" if one
                 else f"シニアの間違い探し｜{info['theme']}の3問{circ} #間違い探し #脳トレ #シニア")
        lv = "・".join(dict.fromkeys(s["level"] for s in self.tl))
        desc = ((f"上と下の絵で、違いを3つ探してください（{lv}）。\n\n" if one else
                 f"上と下の絵で、違いを3つずつ探してください。3問つづけてどうぞ（{lv}）。\n\n") +
                f"全10問はこちら ↙（左下の関連動画、または下のリンク）\n{info['theme']} 全10問\nhttps://youtu.be/{info['long_id']}\n\n"   # 説明欄では効果をうたわない：長尺のタイトル（認知症予防）をそのまま書かない（2026-12-14 監査）
                
                "こよみ先生のまいにち脳トレ：毎日、新しい問題をお届けします。\n\n"
                "【クレジット】\n音声：Fish Audio\n\n#Shorts #間違い探し #脳トレ #頭の体操")
        tags = "脳トレ, 間違い探し, 頭の体操, 冬の間違い探し, シニア 脳トレ, ショート, こよみ先生"
        md = (f"# {info['theme']} 3問ショート{n} 投稿用メタデータ（元の長尺の第{'・'.join(map(str, self.qs))}問）\n\n"
              f"- 長尺：https://youtu.be/{info['long_id']}（関連動画はCEOがStudioで設定する。APIでは設定できない）\n\n"
              f"## タイトル\n```\n{title}\n```\n\n## 説明欄\n```\n{desc}\n```\n\n## タグ\n```\n{tags}\n```\n")
        (self.out / "description.md").write_text(md, encoding="utf-8")
        (self.out / "clip.json").write_text(json.dumps({
            "long_id": info["long_id"], "questions": self.qs, "levels": [s["level"] for s in self.tl], "total_sec": self.total,
            "title": title, "work": str(self.work),
            "voices": [{k: v[k] for k in ("id", "start", "dur", "text")} for v in self.voices],
            "segments": [{k: s[k] for k in ("q", "start", "veil", "solve", "end", "ans")} for s in self.tl],
            "outro": [self.outro_a, self.outro_b]}, ensure_ascii=False, indent=1), encoding="utf-8")


def main():
    a = sys.argv[1:]
    if not a or a[0] != "build":
        raise SystemExit(__doc__)
    opts, pos, i = {}, [], 1
    while i < len(a):
        if a[i].startswith("--"):
            opts[a[i][2:]] = a[i + 1]; i += 2
        else:
            pos.append(a[i]); i += 1
    ep = source_dir(pos[0])
    out_parent = Path(pos[1]).resolve()
    os.environ["KOYOMI_EPISODE_DIR"] = str(ep)
    import ep_short as S
    import ep_voice as V
    import ep_audio as A
    import ep_timeline as T
    for spec in pos[2:]:
        name, qs = spec.split("=")
        if opts.get("only") and name != opts["only"]:
            continue
        qs = [int(x) for x in qs.split(",")]
        c = Clip(S, V, A, T, ep, out_parent / name, name, qs,
                 {"long_id": opts["long-id"], "long_title": opts["long-title"], "theme": opts["theme"]})
        c.plan_voices()      # 作り直す行の一覧（KOYOMI_ONLY_LINES 以外が入っていたら、1行も作らずに止まる。KOYOMI_VOICE_DRYRUN=1 ならここで終わり）
        c.build_timeline()
        c.audio()
        c.video()
        c.write_meta()
        r = c.check()
        print(f"{name}: {r['duration']}秒 問{qs} {r['levels']} 問題={r['problems'] or 'なし'} 作業={c.work}", flush=True)
        if r["problems"]:      # 声が枠に収まらない・間が0.4秒未満など：止める（blocking）
            sys.exit(2)


if __name__ == "__main__":
    main()
