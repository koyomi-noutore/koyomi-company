"""間違い探し 1問のショート（今の型。2026-12-19 CEO承認の定例）を、10問版・5問版の長尺の1問から作る。追加の画像費用は0円。

今の型（変えない。変えるのはCEOの承認事項：社則4章）：
  1問だけ・45秒以内。
  冒頭 A：暗い幕＋「違いは3つ／見つけられますか？」。声「上と下の絵で、違いが3つあります。見つけられますか。」
  冒頭 B（テスト1。承認されるまで本番に使わない）：最初の1秒から2枚の絵と大きな一言「3つ見つけたら天才！」。声「3つ、見つけられますか？」。ほかはAと同じ。
  出題中に「わかったら、画面を2回タップしてね」（声だけ）→ 残り5秒のカウント → 答え合わせ（赤丸）
  最後：① コメントの呼びかけ → ② 「続きは長い動画で／左下をクリック」＋矢印 → ③ 登録のお願い（最後の約2〜3秒）
部品は scripts/clip_shorts.py（Clip）と scripts/ep_short.py をそのまま使う。

使い方（1本ずつ別のプロセスで実行する。回ごとに環境変数 KOYOMI_EPISODE_DIR を切り替えるため）：
  python3 scripts/one_short.py build <回のフォルダ> <出力フォルダ> <名前>=<問> --long-id ID --theme "冬の動物園 全10問" --title "題名" [--variant A|B] [--hook "クリスマスの1問" --tag クリスマス] [--work 作業の親フォルダ]
"""
import json
import os
import sys
import wave
from pathlib import Path

HERE = Path(__file__).parent
sys.path.insert(0, str(HERE))
import clip_shorts as C   # noqa: E402

THINK = {"やさしい": 14.0, "初級": 15.0, "中級": 16.0, "上級": 17.0}   # 考える時間。45秒に収めるため3問版（14/18/22/26）より短い
LIMIT = 45.0
INTRO_VEIL = 3.6
COMMENT_VOICE = "いくつみつかったか、コメントでおしえてね。"
LINK_VOICE = "つづきは、ながいどうがで。ひだりしたを、クリック。"
REG_VOICE = ("チャンネルとうろくも、おねがいします。", "チャンネル登録も、お願いします。")
INTRO_A = ("うえとしたのえで、ちがいがみっつあります。みつけられますか。", "上と下の絵で、違いが3つあります。見つけられますか。")
INTRO_B = ("みっつ、みつけられますか。", "3つ、見つけられますか？")
WHITE, YELLOW = C.WHITE, C.YELLOW


def A_LINES(hs):
    """冒頭A（「違いは3つ」170・「見つけられますか？」104・テーマの行 hs、行間40、画面の中心にそろえる）の各行の中心の高さ。
    ep_short.veil と同じ計算（幅に収まらない行は小さくなり、そのぶん下の行がずれる）で出す。B のテーマの行を同じ位置に置くのに使う。"""
    import ep_short as S
    from PIL import Image, ImageDraw
    ld = ImageDraw.Draw(Image.new("RGBA", (10, 10)))
    texts = ["違いは3つ", "見つけられますか？", ""]
    sizes = [170, 104, hs]
    total = sum(sizes) + 40 * 2
    y = S.H / 2 - total / 2
    out, red = [], []
    for tx, sz in zip(texts, sizes):
        if tx:
            f = S.bold(sz)
            while ld.textlength(tx, font=f) > S.TEXT_MAXW:
                sz -= 4
                f = S.bold(sz)
        out.append(y + sz / 2)
        red.append(sz)
        y += sz + 40
    return out, red


class One(C.Clip):
    def __init__(self, *a, variant="A", think=None, voicefix=None, **k):
        super().__init__(*a, **k)
        self.variant = variant
        self.voicefix = voicefix or {}   # {"q7_ans1": ["声に渡す文", "字幕"]}：声の聞き違いを直す（監査 2026-12-19）
        self.think_override = think      # 答えの声が長い問題だけ、45秒に収めるため考える時間を短くする（--think 秒）

    def build_timeline(self):
        T = self.T
        q = self.qs[0]
        Q = self.PQ[q]
        self.voices, self.tl = [], []
        vt, sub = INTRO_B if self.variant == "B" else INTRO_A
        d = self.tts("intro", vt)
        self.voices.append({"id": "intro", "lid": "intro", "start": 0.3, "dur": round(d, 2), "text": vt, "sub": sub})
        veil = INTRO_VEIL
        think = self.think_override or THINK[Q["level"]]
        solve = veil + think
        off = think - 10 if think >= 14 else think / 2     # 残り約12秒（shorts.md 2026-11-25）。声だけ
        tap = veil + max(0.5, min(off, think - 5.5 - C.TAP_DUR) - 2.0)
        self.say("tap", C.TAP_VOICE, tap, "わかったら、画面を2回タップしてね。")
        seg = {"k": 0, "q": q, "level": Q["level"], "start": 0.0, "veil": veil, "solve": solve, "ans": []}
        a0 = T.to_voice(f"q{q}_ans0", Q.get("answers_intro", "答えです。"))
        d0 = self.say(f"q{q}_ans0", a0, solve, "答えです。")
        cur = solve + max(1.6, d0 + 0.6)
        for i, dif in enumerate(Q["diffs"]):
            line = dif.get("short_line", dif["line"])
            lid = f"q{q}_ans{i + 1}"
            vtxt = T.to_voice(lid, line)
            if lid in self.voicefix:
                vtxt, line = self.voicefix[lid]
            self.say(lid, vtxt, cur, line)
            dd = self.voices[-1]["dur"]
            seg["ans"].append(round(cur, 2))
            cur += max(2.6, dd + 0.6)
        seg["end"] = round(cur - 0.6 + 1.0, 2)
        self.tl.append(seg)
        t = seg["end"]
        # 終わり：① コメント ② 左下の長尺 ③ 登録のお願い（最後）
        d1 = self.say("cm", COMMENT_VOICE, t + 0.2, "いくつ見つかったか、コメントで教えてね。")
        l1 = max(2.4, d1 + 0.45)
        d2 = self.say("lk", LINK_VOICE, t + l1 + 0.2, "続きは長い動画で。左下をクリック。")
        l2 = max(3.0, d2 + 0.45)
        d3 = self.say("rg", REG_VOICE[0], t + l1 + l2 + 0.2, REG_VOICE[1])
        l3 = max(2.2, d3 + 0.3)
        self.outro_kinds = ("cm", "lk", "rg")
        self.outro_a, self.outro_b = t, round(t + l1, 2)
        self.outro_c = round(t + l1 + l2, 2)
        self.total = round(self.outro_c + l3, 2)
        return self.total

    def render(self, t):
        S = self.S
        if t >= self.outro_a:
            seg = self.tl[-1]
            base = self.circles(self.pairs[seg["q"]].copy(), seg["q"], range(3))
            if t < self.outro_b:
                k = min(1.0, (t - self.outro_a) / 0.4)
                return S.veil(base, [("いくつ見つかった？", 120, WHITE), ("コメントで教えてね", 104, YELLOW)], k), None
            if t < self.outro_c:
                k = min(1.0, (t - self.outro_b) / 0.3)
                return S.veil(base, [("続きは長い動画で", 116, WHITE), ("左下をクリック", 128, YELLOW)], max(k, 0.95), arrow_t=t - self.outro_b), None
            k = min(1.0, (t - self.outro_c) / 0.4)
            return S.veil(base, [("チャンネル登録", 120, YELLOW), ("お願いします！", 104, WHITE)], k), None
        seg = self.tl[0]
        if t < seg["veil"]:
            if self.variant == "B":
                fout = max(0.0, (seg["veil"] - t) / 0.5) if t >= seg["veil"] - 0.5 else 1.0
                base = self.circles(self.pairs[seg["q"]].copy(), seg["q"], ())
                lines = [("3つ見つけたら", 130, WHITE), ("天才！", 170, YELLOW)]
                ys = None
                if self.info.get("hook"):    # 季節のテーマの一言（2026-12-21 事業部長）。A と同じ文言・位置・大きさ・表示時間
                    hk = self.info["hook"]
                    hs = min(110, 780 // len(hk))
                    lines.append((hk, hs, C.ORANGE))
                    ya, red = A_LINES(hs)      # A の3行の中心の高さと、幅に収めたあとの大きさ
                    b2 = ya[1] + red[1] / 2 - 85   # B の2行目（170）の中心：下端を A の2行目の下端にそろえる（テーマの行との間も A と同じ40px）
                    ys = [b2 - 85 - 40 - 65, b2, ya[2]]
                return S.veil(base, lines, fout, ys=ys), None
            fout = max(0.0, (seg["veil"] - t) / 0.5) if t >= seg["veil"] - 0.5 else 1.0
            base = self.circles(self.pairs[seg["q"]].copy(), seg["q"], ())
            return S.veil(base, [("違いは3つ", 170, YELLOW), ("見つけられますか？", 104, WHITE), (self.info.get("hook") or "1問で脳トレ", min(110, 780 // len(self.info.get("hook") or "1問で脳トレ")), C.ORANGE)], fout), None
        # 幕が消えたあとは、問題の絵（赤丸なし）→ 答え合わせ
        q = seg["q"]
        shown = tuple(i for i, a in enumerate(seg["ans"]) if t >= a)
        key = (q, shown)
        if key not in self._cache:
            self._cache[key] = self.circles(self.pairs[q].copy(), q, shown)
        return self._cache[key], key

    def check(self):
        r = super().check()
        if r["duration"] > LIMIT:
            r["problems"].append(f"長さ {r['duration']}秒 が{LIMIT:.0f}秒を超える")
        else:
            r["problems"] = [p for p in r["problems"] if "秒 が60秒を超える" not in p]
        r["variant"] = self.variant
        (self.out / "check.json").write_text(json.dumps(r, ensure_ascii=False, indent=1), encoding="utf-8")
        return r

    def write_meta(self):
        info = self.info
        q = self.qs[0]
        title = info["title"]
        lv = self.tl[0]["level"]
        desc = (f"上と下の絵で、違いを3つ探してください（{lv}）。\n\n"
                f"続きは長い動画で ↙（左下の関連動画、または下のリンク）\n{info['theme']}\nhttps://youtu.be/{info['long_id']}\n\n"
                "こよみ先生のまいにち脳トレ：毎日、新しい問題をお届けします。\n\n"
                "【クレジット】\n音声：Fish Audio\n\n#Shorts #間違い探し #脳トレ #頭の体操")
        tags = "脳トレ, 間違い探し, 頭の体操, 冬の間違い探し, シニア 脳トレ, ショート, こよみ先生"
        if info.get("tag"):
            tags = info["tag"] + ", " + tags
        md = (f"# {self.PQ[q]['scene']} 1問ショート 投稿用メタデータ（元の長尺の第{q}問・冒頭{self.variant}）\n\n"
              f"- 長尺：https://youtu.be/{info['long_id']}（関連動画はCEOがStudioで設定する。APIでは設定できない）\n\n"
              f"## タイトル\n```\n{title}\n```\n\n## 説明欄\n```\n{desc}\n```\n\n## タグ\n```\n{tags}\n```\n")
        (self.out / "description.md").write_text(md, encoding="utf-8")
        (self.out / "clip.json").write_text(json.dumps({
            "long_id": info["long_id"], "source": str(self.ep.name), "questions": self.qs, "level": lv,
            "intro_variant": self.variant, "total_sec": self.total, "title": title, "work": str(self.work),
            "voices": [{k: v[k] for k in ("id", "start", "dur", "text")} for v in self.voices],
            "segments": [{k: s[k] for k in ("q", "start", "veil", "solve", "end", "ans")} for s in self.tl],
            "outro": [self.outro_a, self.outro_b, self.outro_c]}, ensure_ascii=False, indent=1), encoding="utf-8")


def sheet(out, clip):
    """監査用：冒頭・出題・答え・終わりの代表フレームを1枚にまとめる（小さく）。"""
    import subprocess
    from PIL import Image
    ts = [0.0, clip.tl[0]["veil"] + 2.0, clip.tl[0]["solve"] + 2.5, clip.tl[0]["end"] - 0.3, clip.outro_a + 1.0, clip.outro_b + 1.2, clip.outro_c + 1.0]
    ims = []
    for i, t in enumerate(ts):
        p = Path(out) / f"_f{i}.png"
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-ss", f"{min(t, clip.total - 0.1):.2f}", "-i", str(Path(out) / "video.mp4"),
                        "-frames:v", "1", "-vf", "scale=270:480", str(p)], check=True)
        ims.append(Image.open(p).convert("RGB"))
        p.unlink()
    sh = Image.new("RGB", (270 * len(ims), 480), (30, 30, 30))
    for i, im in enumerate(ims):
        sh.paste(im, (270 * i, 0))
    sh.save(Path(out) / "sheet.jpg", quality=80)


def main():
    a = sys.argv[1:]
    if not a or a[0] != "build":
        raise SystemExit(__doc__)
    opts, pos, i = {}, [], 1
    while i < len(a):
        if a[i].startswith("--"):
            opts[a[i][2:]] = a[i + 1]
            i += 2
        else:
            pos.append(a[i])
            i += 1
    ep = Path(pos[0]).resolve()
    out_parent = Path(pos[1]).resolve()
    os.environ["KOYOMI_EPISODE_DIR"] = str(ep)
    if opts.get("work"):
        C.CACHE = Path(opts["work"])
    import ep_short as S
    import ep_voice as V
    import ep_audio as A
    import ep_timeline as T
    name, q = pos[2].split("=")
    c = One(S, V, A, T, ep, out_parent / name, name, [int(q)],
            {"long_id": opts["long-id"], "long_title": "", "theme": opts["theme"], "title": opts["title"],
             "hook": opts.get("hook"), "tag": opts.get("tag")},
            variant=opts.get("variant", "A"), think=float(opts["think"]) if opts.get("think") else None,
            voicefix=json.loads(opts["voicefix"]) if opts.get("voicefix") else None)
    c.plan_voices()      # 作り直す行の一覧と KOYOMI_ONLY_LINES の確認（2026-12-20）
    c.build_timeline()
    c.audio()
    c.video()
    c.write_meta()
    r = c.check()
    sheet(c.out, c)
    print(f"{name}: {r['duration']}秒 問{c.qs} {r['levels']} 冒頭{c.variant} 問題={r['problems'] or 'なし'}", flush=True)
    if r["problems"]:
        sys.exit(2)


if __name__ == "__main__":
    main()
