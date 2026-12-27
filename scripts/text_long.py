"""「文字の脳トレ」長尺（20問）を作る（2026-11-25 CEO指示：文字クイズの長尺の実験）。画像APIは使わず、文字だけをプログラムで描く。
scripts/text_shorts.py の声の手順（voice）・こよみ先生（owl）・季節の色・読みの対照表を import して使い回す。text_shorts.py・chigau_shorts.py は変えていない。

使い方：
  python3 scripts/text_long.py check <回のフォルダ>    … 問題の定義（problem.json）の数値チェック。答えの確かめを answer_check.md に書く（声・画像は使わない）
  python3 scripts/text_long.py build <回のフォルダ>    … 声・動画（video.mp4）・サムネ（thumbnail.jpg・ab/thumb_A.jpg）・description.md・読みの対照表・一覧画像を作る
  python3 scripts/text_long.py voices <回のフォルダ>   … 声の wav だけ作る（transcribe_check の前）
  python3 scripts/text_long.py register <回のフォルダ> … 超長尺（xlong。問題数が多い回）で使った問題を knowledge/xlong-used.json に記録する（次の回が同じ問題を使わないため。2026-12-14）
超長尺の漢字の読み方クイズ（kind=yomi_long。題材ごとに5本。2026-12-15 CEO）：outputs/YYYY-MM-DD_xlong_yomi_NNN/problem.json に
  題材・questions（kanji・yomi〔ひらがな〕・level〔初級→中級→上級〕・source〔辞書の出典〕・trivia〔字幕, 声〕）・breaks・thumbnail（type A／B）を書き、check → build → register の順に実行する（見本 outputs/2026-12-18_xlong_yomi_001/problem.json）。
  問題数・cta_after_qs（登録のお願いを入れる問）・chapter_every（チャプターの区切り）・header_style=of_total（第○問／全○問）は problem.json の項目で切り替える。
超長尺の都道府県シルエットクイズ（kind=sil_long。全47問・47都道府県を1回ずつ。2026-12-15 CEO。5本）：outputs/YYYY-MM-DD_xlong_pref_NNN/problem.json に
  questions（a＝都道府県名〔漢字〕・level〔初級→中級→上級〕・trivia〔字幕, 声。県庁所在地を言うときは「県庁所在地は○○市です。」の形〕）・breaks・opening・ending・thumbnail を書き、check → build → register の順に実行する。
  読み（yomi）と地方（region）は PREF_YOMI・REGION から自動で入る（問に書けば上書き）。絵は画像APIを使わず、scripts/japan.geojson（地球地図日本〔国土地理院〕の都道府県境）からプログラムで描く。
  2本目以降は、問題の並び（questions の順）と ask（問い方。既定 "shape"＝形から県名）を problem.json で変える。cta_after_qs・chapter_every・header_style・think は yomi_long と同じ。
超長尺のひらがな十字（kind=cross_long。全40問・約25分・5本。2026-12-15 CEO）：outputs/YYYY-MM-DD_xlong_cross_NNN/problem.json に（見本 outputs/2026-12-20_xlong_cross_001/problem.json）
  questions（level〔初級→中級→上級〕・across・down〔□を1つ含む形。横3〜6字・縦2〜3字〕・answer・ans_voice〔「○○の、□」の形〕・think）・breaks・opening・ending（cta_last）・thumbnail（hook・band・std_q）を書き、
  `python3 scripts/cross_dict.py fill <フォルダ>`（辞書 JMdict で across_words・down_words を書き込み、答えが1つか数える）→ check → build → register の順に実行する。
  check は辞書（xlong のとき）で「答えの言葉が載っている・横縦とも言葉になる字が答えの1つだけ」を独立に確かめ、ショート・これまでの十字の長尺・超長尺の記録（knowledge/xlong-used.json の cross）と同じ言葉を止める。
  問題数・cta_after_qs・chapter_every・header_style=of_total・intro_voice・ans_voice_full・問ごとの think は yomi_long・sil_long と同じ項目で切り替える。
  声の確かめ：python3 scripts/transcribe_answers.py <フォルダ> --times 3（十字は答えの区間に横・縦の言葉が両方聞こえるかを見る）。
回のフォルダは outputs/YYYY-MM-DD_tlong_NNN（超長尺は outputs/YYYY-MM-DD_xlong_<種類>_NNN）。定義は <フォルダ>/problem.json（例：outputs/2026-11-25_tlong_001/problem.json）。

画面（横1920×1080・30fps・季節の背景 scripts/season_theme.json）：
  オープニング（5秒以内に1問目を予告・10秒以内に1問目）→ 各問「問題（声で出題）→ 考える時間（15秒前後。カウントダウンと効果音）→ 答え」→（5問目の答えのあとに登録の呼びかけ。2026-12-13 CEO・scripts/cta.py）→ エンディング（汎用の案内）
  こよみ先生は左下の隅。声の字幕は先生の横の吹き出し（画面の高さの6%以上）。
音：間違い探しと同じ BGM・効果音（ep_audio の部品。text_shorts.mix_audio と同じ鳴らし方）。
"""
import sys as _sys, pathlib as _pl; _sys.path.insert(0, str(_pl.Path(__file__).resolve().parent))
from koyomi_paths import WORK_ROOT   # 作業ファイルの置き場所（2026-12-20）
import json, math, random, re, subprocess, sys, wave
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

sys.path.insert(0, str(Path(__file__).parent))
import endscreen_template as ES
import cta as C                                 # 登録の呼びかけ（2026-12-13 CEO決定。5問目の答えのあと）
import text_shorts as T
from season_pick import pick

W, H, FPS = 1920, 1080, 30
WORK = WORK_ROOT / "text_long"
T.WORK = WORK                                   # 声・こよみ先生の画像の置き場（text_shorts の voice・owl がここを使う）
LEVEL_COLOR = {"やさしい": (70, 140, 190), "ふつう": (214, 128, 48), "むずかしい": (176, 62, 52),
               "初級": (70, 140, 190), "中級": (214, 128, 48), "上級": (176, 62, 52)}
ROW = {1: "いち", 2: "に", 3: "さん", 4: "よん", 5: "ご", 6: "ろく", 7: "なな"}
NUM = {1: "いち", 2: "に", 3: "さん", 4: "よん", 5: "ご", 6: "ろく", 7: "なな", 8: "はち", 9: "きゅう", 10: "じゅう",
       11: "じゅういち", 12: "じゅうに", 13: "じゅうさん", 14: "じゅうよん", 15: "じゅうご", 16: "じゅうろく", 17: "じゅうなな",
       18: "じゅうはち", 19: "じゅうきゅう", 20: "にじゅう"}     # 「○問目」の読み（2026-11-23：「第2問」が崩れた。「にもんめ」と言う）
_TENS = {2: "にじゅう", 3: "さんじゅう", 4: "よんじゅう", 5: "ごじゅう", 6: "ろくじゅう", 7: "ななじゅう", 8: "はちじゅう", 9: "きゅうじゅう"}
for _n in range(21, 100):                        # 超長尺（全50問など）：21〜99も「○○もんめ」と読む（2026-12-14。1〜20は上のまま）
    NUM[_n] = _TENS[_n // 10] + ("" if _n % 10 == 0 else NUM[_n % 10])
TH = {}                                          # 季節の色（setup が入れる）
STYLE = {}                                       # 画面の形の切り替え（load が problem.json から入れる。header_style＝of_total なら「第◯問／全○問」）

PREFS = ["北海道", "青森県", "岩手県", "宮城県", "秋田県", "山形県", "福島県", "茨城県", "栃木県", "群馬県", "埼玉県", "千葉県", "東京都", "神奈川県",
         "新潟県", "富山県", "石川県", "福井県", "山梨県", "長野県", "岐阜県", "静岡県", "愛知県", "三重県", "滋賀県", "京都府", "大阪府", "兵庫県",
         "奈良県", "和歌山県", "鳥取県", "島根県", "岡山県", "広島県", "山口県", "徳島県", "香川県", "愛媛県", "高知県", "福岡県", "佐賀県", "長崎県",
         "熊本県", "大分県", "宮崎県", "鹿児島県", "沖縄県"]
CAPITALS = ["札幌市", "青森市", "盛岡市", "仙台市", "秋田市", "山形市", "福島市", "水戸市", "宇都宮市", "前橋市", "さいたま市", "千葉市", "新宿区", "横浜市",
            "新潟市", "富山市", "金沢市", "福井市", "甲府市", "長野市", "岐阜市", "静岡市", "名古屋市", "津市", "大津市", "京都市", "大阪市", "神戸市",
            "奈良市", "和歌山市", "鳥取市", "松江市", "岡山市", "広島市", "山口市", "徳島市", "高松市", "松山市", "高知市", "福岡市", "佐賀市", "長崎市",
            "熊本市", "大分市", "宮崎市", "鹿児島市", "那覇市"]


PREF_YOMI = {"北海道": "ほっかいどう", "青森県": "あおもりけん", "岩手県": "いわてけん", "宮城県": "みやぎけん", "秋田県": "あきたけん", "山形県": "やまがたけん", "福島県": "ふくしまけん",
             "茨城県": "いばらきけん", "栃木県": "とちぎけん", "群馬県": "ぐんまけん", "埼玉県": "さいたまけん", "千葉県": "ちばけん", "東京都": "とうきょうと", "神奈川県": "かながわけん",
             "新潟県": "にいがたけん", "富山県": "とやまけん", "石川県": "いしかわけん", "福井県": "ふくいけん", "山梨県": "やまなしけん", "長野県": "ながのけん", "岐阜県": "ぎふけん",
             "静岡県": "しずおかけん", "愛知県": "あいちけん", "三重県": "みえけん", "滋賀県": "しがけん", "京都府": "きょうとふ", "大阪府": "おおさかふ", "兵庫県": "ひょうごけん",
             "奈良県": "ならけん", "和歌山県": "わかやまけん", "鳥取県": "とっとりけん", "島根県": "しまねけん", "岡山県": "おかやまけん", "広島県": "ひろしまけん", "山口県": "やまぐちけん",
             "徳島県": "とくしまけん", "香川県": "かがわけん", "愛媛県": "えひめけん", "高知県": "こうちけん", "福岡県": "ふくおかけん", "佐賀県": "さがけん", "長崎県": "ながさきけん",
             "熊本県": "くまもとけん", "大分県": "おおいたけん", "宮崎県": "みやざきけん", "鹿児島県": "かごしまけん", "沖縄県": "おきなわけん"}
REGION = {}                                      # 地方（慣習的な区分。答えの画面の「○○地方にあるよ」）
for _r, _ps in {"北海道": ["北海道"], "東北": ["青森県", "岩手県", "宮城県", "秋田県", "山形県", "福島県"],
                "関東": ["茨城県", "栃木県", "群馬県", "埼玉県", "千葉県", "東京都", "神奈川県"],
                "中部": ["新潟県", "富山県", "石川県", "福井県", "山梨県", "長野県", "岐阜県", "静岡県", "愛知県"],
                "近畿": ["三重県", "滋賀県", "京都府", "大阪府", "兵庫県", "奈良県", "和歌山県"], "中国": ["鳥取県", "島根県", "岡山県", "広島県", "山口県"],
                "四国": ["徳島県", "香川県", "愛媛県", "高知県"], "九州・沖縄": ["福岡県", "佐賀県", "長崎県", "熊本県", "大分県", "宮崎県", "鹿児島県", "沖縄県"]}.items():
    for _p in _ps:
        REGION[_p] = _r


def setup(P):
    name, th = pick(P.get("season", "冬"))
    TH.clear(); TH.update(th); TH["name"] = name
    STYLE.clear(); STYLE["of_total"] = P.get("header_style") == "of_total"
    return name


def f(size):
    return T.f(size)


def tc(d, xy, s, size, fill, stroke=0, sf=None, anchor="mm"):
    d.text(xy, s, font=f(size), fill=fill, anchor=anchor, stroke_width=stroke, stroke_fill=sf)


def fit(d, s, size, maxw):
    while d.textlength(s, font=f(size)) > maxw and size > 30:
        size -= 4
    return size


# ---------- 舞う雪（オープニング・エンディング。ep_video.leaves と同じ形を横1920×1080で） ----------
def snow(d, t, n=46, seed=3):
    r = random.Random(seed)
    P = TH["particles"]
    fill, outline = tuple(P["fill"]), tuple(P["outline"])
    for i in range(n):
        x0, sp, ph, sz = r.uniform(0, W), r.uniform(30, 60), r.uniform(0, 100), r.uniform(8, 16)
        y = ((t + ph) * sp) % (H + 100) - 50
        x = x0 + 30 * math.sin((t + ph) * 0.7)
        d.ellipse((x - sz, y - sz, x + sz, y + sz), fill=fill, outline=outline, width=2)


# ---------- こよみ先生と吹き出し（左下の隅） ----------
OWL_S, OWL_XY = 230, (40, 815)
BUB = (300, 830, 1860, 1040)


def owl(face, size=OWL_S):
    return T.owl(face).resize((size, size), Image.LANCZOS)


def speaker(im, face, sub=None, one_line=False):
    o = owl(face)
    im.paste(o, OWL_XY, o)
    if sub:
        d = ImageDraw.Draw(im)
        x0, y0, x1, y1 = BUB
        d.rounded_rectangle(BUB, 34, fill=(255, 255, 255), outline=TH["accent"], width=6)
        d.polygon([(x0 + 3, y0 + 80), (x0 - 40, y0 + 112), (x0 + 3, y0 + 130)], fill=(255, 255, 255))
        sz = 68
        if one_line:      # 1行に収まる大きさがあれば、そちらにする（2行目に「に。」だけ残るのを避ける。漢字の回で使う）
            for z in range(68, 55, -4):
                if "\n" not in sub and d.textlength(sub, font=f(z)) <= x1 - x0 - 70:
                    sz = z; break
        wr = lambda z: [x for part in sub.split("\n") for x in T.wrap(d, part, z, x1 - x0 - 70)]   # 「\n」は改行の位置の指定（登録の呼びかけ。2026-12-13）
        ls = wr(sz)
        while len(ls) > 2 and sz > 54:
            sz -= 4; ls = wr(sz)
        y = (y0 + y1) / 2 - (len(ls) - 1) * sz * 0.62
        for l in ls:
            d.text((x0 + 35, y), l, font=f(sz), fill=TH["ink"], anchor="lm"); y += sz * 1.24
    return im


# ---------- 各問の画面 ----------
def header(d, i, n, Q, remain, think):
    """上の帯：番号札・難しさ・（のこり秒数の丸 または 全○問）。
    problem.json の header_style が of_total なら、番号札を「第○問／全○問」にする（超長尺。2026-12-14。全問ずっと見える）。"""
    lc = LEVEL_COLOR.get(Q["level"], TH["accent"])
    if STYLE.get("of_total"):
        d.rounded_rectangle((60, 40, 430, 190), 40, fill=TH["accent"])
        tc(d, (245, 92), f"第{i}問", 84, (255, 255, 255))
        tc(d, (245, 158), f"／全{n}問", 40, (255, 255, 255))
        px = 460
    else:
        d.rounded_rectangle((60, 40, 400, 190), 40, fill=TH["accent"])
        tc(d, (230, 117), f"{i}問目", 100, (255, 255, 255))
        px = 430
    d.rounded_rectangle((px, 68, px + 270, 162), 36, fill=lc)
    tc(d, (px + 135, 115), Q["level"], fit(d, Q["level"], 56, 240), (255, 255, 255))
    if remain is None:
        if not STYLE.get("of_total"):
            tc(d, (1860, 115), f"全{n}問", 52, TH["muted"], anchor="rm")
    else:
        cx, cy, r = 1760, 118, 90
        d.ellipse((cx - r, cy - r, cx + r, cy + r), fill=TH["panel"])
        d.arc((cx - r, cy - r, cx + r, cy + r), -90, -90 + 360 * remain / think, fill=TH["alert"] if remain <= 3 else TH["accent"], width=16)
        tc(d, (cx, cy), str(remain), 104, TH["alert"] if remain <= 3 else TH["ink"])


def question_frame(i, n, Q, state, remain=None, sub=None, face="normal", rule=False, think=15):
    """state 0＝問題、1＝答え。remain＝のこり秒数（考える時間）。sub＝先生の吹き出しの字幕。"""
    im = Image.new("RGB", (W, H), TH["bg"])
    d = ImageDraw.Draw(im)
    header(d, i, n, Q, remain, think)
    clue = Q["clue"]
    tc(d, (W // 2, 310), clue, fit(d, clue, 104, 1760), TH["ink"])
    rule_txt = "□の中の漢字を、考えてみてね" if rule else "□にあてはまる漢字は？"
    tc(d, (W // 2, 412), rule_txt, 54, TH["accent2"])
    d.rounded_rectangle((160, 455, 1760, 790), 44, fill=TH["panel"], outline=TH["edge"], width=6)
    shown = Q["a"] if state else Q["q"]
    step = min(280, 1500 // len(shown))
    size = min(230, step - 40)
    x = W // 2 - (len(shown) * step) // 2 + step // 2
    for k, ch in enumerate(shown):
        cx, cy = x + k * step, 622
        if Q["q"][k] == "□":
            hb = size // 2 + 4
            if state:
                d.rounded_rectangle((cx - hb, cy - hb, cx + hb, cy + hb), 24, fill=TH["hit"])
                tc(d, (cx, cy), ch, size, TH["alert"])
            else:
                d.rounded_rectangle((cx - hb, cy - hb, cx + hb, cy + hb), 24, outline=TH["alert"], width=14)
        else:
            tc(d, (cx, cy), ch, size, TH["ink"])
    return speaker(im, face, sub)


def ga_frame(i, n, Q, state, remain=None, sub=None, face="normal", rule=False, think=15):
    """「○がつく県、2つ言える？」（kind=ga_long。2026-12-21 CEO承認）。state 0＝出題、1＝答え（その字がつく県を全部。字を赤で）。"""
    im = Image.new("RGB", (W, H), TH["bg"])
    d = ImageDraw.Draw(im)
    header(d, i, n, Q, remain, think)
    tc(d, (W // 2, 330), Q["title"], fit(d, Q["title"], 150, 1700), TH["ink"])
    tc(d, (W // 2, 460), "2つ言えるかな？" if not state else "答えは、この県です", 66, TH["accent2"])
    d.rounded_rectangle((160, 520, 1760, 800), 44, fill=TH["panel"], outline=TH["edge"], width=6)
    if not state:
        tc(d, (W // 2, 660), "？　　？", 150, TH["alert"])
    else:
        names, hl = Q["answers"], set(Q.get("hl", ""))
        m = len(names)
        gap = 20
        bw = min(380, (1500 - gap * (m - 1)) // m)
        x0 = W // 2 - (bw * m + gap * (m - 1)) // 2
        for k, nm in enumerate(names):
            x = x0 + k * (bw + gap)
            d.rounded_rectangle((x, 585, x + bw, 745), 28, fill=TH["hit"])
            sz = min(96, int((bw - 20) / max(len(nm), 1)))
            cw = sz * len(nm)
            xx = x + bw // 2 - cw // 2 + sz // 2
            for c in nm:
                tc(d, (xx, 665), c, sz, TH["alert"] if c in hl else TH["ink"])
                xx += sz
    return speaker(im, face, sub, one_line=True)


def kanji_frame(i, n, Q, state, remain=None, sub=None, face="normal", rule=False, think=15):
    """漢字の間違い探し：左右に同じ言葉を並べ、右に違う字が2つ。state＝答えを見せた数（0〜2）。左右の違う所に赤丸を付ける。"""
    im = Image.new("RGB", (W, H), TH["bg"])
    d = ImageDraw.Draw(im)
    header(d, i, n, Q, remain, think)
    tc(d, (1230 if rule else 1130, 118), "左と右で、ちがう字が2つあるよ" if rule else "左と右で、ちがう字は？", 56 if rule else 62, TH["ink"])
    word, rows = Q["word"], Q["rows"]
    size, ch = (120, 142) if rows <= 4 else (98, 116)
    cw = int(size * 1.3)
    pw, ph = cw * 3 + 30, ch * rows + 28
    gap = 140
    x0 = (W - (2 * pw + gap)) // 2
    y0 = 214
    diffs = {(r, c): sub_ for r, c, sub_, *_ in Q["diffs"]}
    for side, px in ((0, x0), (1, x0 + pw + gap)):
        d.rounded_rectangle((px, y0, px + pw, y0 + ph), 28, fill=TH["panel"], outline=TH["edge"], width=6)
        for r in range(rows):
            for c in range(3):
                x, y = px + 15 + cw * c + cw // 2, y0 + 14 + ch * r + ch // 2
                tc(d, (x, y), diffs.get((r, c), word[c]) if side else word[c], size, TH["ink"])
                if (r, c) in diffs and state > [(a_, b_) for a_, b_, *_ in Q["diffs"]].index((r, c)):
                    rr = int(size * 0.66)
                    d.ellipse((x - rr, y - rr, x + rr, y + rr), outline=TH["alert"], width=10)
    return speaker(im, face, sub, one_line=True)


# ---------- 漢字の読み方クイズ（超長尺 yomi_long。2026-12-15 CEO）：漢字を大きく→考える→読み（ひらがな）→一言の豆知識 ----------
def yomi_frame(i, n, Q, state, remain=None, sub=None, face="normal", rule=False, think=15):
    """state 0＝出題（読みの欄は？）、1以上＝読みを出す（2＝豆知識の字幕。画面は同じ）。"""
    im = Image.new("RGB", (W, H), TH["bg"])
    d = ImageDraw.Draw(im)
    header(d, i, n, Q, remain, think)
    tc(d, (1230 if rule else 1130, 118), "読みを ひらがなで 考えてね" if rule else "なんと読む？", 56 if rule else 66, TH["ink"])
    d.rounded_rectangle((160, 215, 1760, 800), 44, fill=TH["panel"], outline=TH["edge"], width=6)
    k = Q["kanji"]
    tc(d, (W // 2, 410), k, min(230, 1400 // len(k)), TH["ink"])
    y = Q["yomi"]
    if state:
        w = int(min(150, 1300 // len(y)) * len(y)) + 120
        d.rounded_rectangle((W // 2 - w // 2, 590, W // 2 + w // 2, 770), 30, fill=TH["hit"])
        tc(d, (W // 2, 680), y, min(150, 1300 // len(y)), TH["alert"])
    else:
        d.rounded_rectangle((W // 2 - 150, 600, W // 2 + 150, 760), 30, outline=TH["alert"], width=10)
        tc(d, (W // 2, 680), "？", 110, TH["alert"])
    return speaker(im, face, sub, one_line=True)


# ---------- 都道府県シルエットクイズ（超長尺 sil_long。2026-12-15 CEO）：形を大きく→考える→県名と日本地図の中の位置→一言の豆知識 ----------
# 絵は画像APIを使わず、scripts/japan.geojson（地球地図日本〔国土地理院〕の都道府県境を dataofjapan/land 経由で取り、外周だけ・小数4桁に縮めたもの）から描く。
GEO, SIL_CACHE = {}, {}
SIL_BOX = (190, 236, 930, 780)                   # 形を置く枠（左）
MAP_BOX = (1370, 452, 1735, 780)                 # 日本地図（答えの画面の右下）


def geo_rings(name):
    if not GEO:
        gj = json.loads((Path(__file__).parent / "japan.geojson").read_text(encoding="utf-8"))
        for ft in gj["features"]:
            GEO[ft["properties"]["nam_ja"]] = [p[0] for p in ft["geometry"]["coordinates"]]
    return GEO[name]


def _area(r):
    return abs(sum(r[i][0] * r[i - 1][1] - r[i - 1][0] * r[i][1] for i in range(len(r)))) / 2


FOCUS = {"沖縄県": (126.6, 26.0, 128.7, 27.2), "鹿児島県": (129.4, 30.2, 131.4, 32.3),      # 形を見せる範囲（経度の西・緯度の南・経度の東・緯度の北）。離れた島（先島・大東島・奄美・小笠原など）まで入れると本土・本島が小さくなりすぎる県だけ
         "東京都": (138.5, 35.4, 140.2, 36.0)}      # 東京都は本土（区部・多摩）だけを形として見せる（伊豆・小笠原の島々は入れない）


def _big_rings(name, focus=True):
    rs = geo_rings(name)
    if focus and name in FOCUS:
        x0, y0, x1, y1 = FOCUS[name]
        rs = [r for r in rs if x0 <= sum(q[0] for q in r) / len(r) <= x1 and y0 <= sum(q[1] for q in r) / len(r) <= y1]
    mx = max(_area(r) for r in rs)
    return [r for r in rs if _area(r) > mx * 0.002]


def sil_layer(name, w, h, color, outline=None):
    """都道府県の形（RGBA。w×h の枠にぴったり収める）。同じ引数は作り直さない。"""
    key = (name, w, h, color, outline)
    if key in SIL_CACHE:
        return SIL_CACHE[key]
    rs = _big_rings(name)
    k = math.cos(math.radians(sum(p[1] for r in rs for p in r) / sum(len(r) for r in rs)))
    pts = [(p[0] * k, -p[1]) for r in rs for p in r]
    minx, maxx, miny, maxy = min(p[0] for p in pts), max(p[0] for p in pts), min(p[1] for p in pts), max(p[1] for p in pts)
    ss = 3
    sc = min(w * 0.94 / (maxx - minx), h * 0.94 / (maxy - miny)) * ss
    ox, oy = (w * ss - (maxx - minx) * sc) / 2, (h * ss - (maxy - miny) * sc) / 2
    im = Image.new("RGBA", (w * ss, h * ss), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    for r in rs:
        d.polygon([(ox + (p[0] * k - minx) * sc, oy + (-p[1] - miny) * sc) for p in r], fill=color, outline=outline, width=ss * 2 if outline else 0)
    SIL_CACHE[key] = im.resize((w, h), Image.LANCZOS)
    return SIL_CACHE[key]


def map_layer(name, w, h):
    """日本全図（うすい色）に name だけを色つきで。小さい県（東京・香川など）は赤い輪でも示す。"""
    key = ("map", name, w, h)
    if key in SIL_CACHE:
        return SIL_CACHE[key]
    k = math.cos(math.radians(37))
    allr = {p: _big_rings(p, False) for p in PREFS}
    hl = _big_rings(name)                          # 赤く塗る範囲（東京都は本土だけ）
    pts = [(q[0] * k, -q[1]) for rs in allr.values() for r in rs for q in r]
    minx, maxx, miny, maxy = min(q[0] for q in pts), max(q[0] for q in pts), min(q[1] for q in pts), max(q[1] for q in pts)
    ss = 3
    sc = min(w * 0.97 / (maxx - minx), h * 0.97 / (maxy - miny)) * ss
    ox, oy = (w * ss - (maxx - minx) * sc) / 2, (h * ss - (maxy - miny) * sc) / 2
    pj = lambda q: (ox + (q[0] * k - minx) * sc, oy + (-q[1] - miny) * sc)
    im = Image.new("RGBA", (w * ss, h * ss), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    for p, rs in allr.items():
        if p != name:
            for r in rs:
                d.polygon([pj(q) for q in r], fill=TH["edge"], outline=TH["panel"], width=ss)
    xs, ys = [], []
    for r in allr[name]:
        d.polygon([pj(q) for q in r], fill=TH["alert"], outline=TH["alert"], width=ss * 2)
    for r in hl:
        pp = [pj(q) for q in r]
        xs += [a for a, _ in pp]; ys += [b for _, b in pp]
    if max(xs) - min(xs) < 60 * ss and max(ys) - min(ys) < 60 * ss:        # 小さい県：赤い輪
        cx, cy, rr = (min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2, 34 * ss
        d.ellipse((cx - rr, cy - rr, cx + rr, cy + rr), outline=TH["alert"], width=5 * ss)
    SIL_CACHE[key] = im.resize((w, h), Image.LANCZOS)
    return SIL_CACHE[key]


def sil_frame(i, n, Q, state, remain=None, sub=None, face="normal", rule=False, think=15):
    """state 0＝出題（右は「どこの県？」）、1＝答え（県名・地方・日本地図の位置）、2＝豆知識の字幕（画面は答えと同じ）。"""
    im = Image.new("RGB", (W, H), TH["bg"])
    d = ImageDraw.Draw(im)
    header(d, i, n, Q, remain, think)
    tc(d, (1230 if rule else 1130, 118), "形だけで考えてね" if rule else "どこの県？", 56 if rule else 66, TH["ink"])
    d.rounded_rectangle((160, 215, 1760, 800), 44, fill=TH["panel"], outline=TH["edge"], width=6)
    x0, y0, x1, y1 = SIL_BOX
    a = Q["a"]
    sil = sil_layer(a, x1 - x0, y1 - y0, tuple(TH["accent"]) + (255,) if state else tuple(TH["ink"]) + (255,), None)
    im.paste(sil, (x0, y0), sil)
    if state:
        d.rounded_rectangle((965, 250, 1735, 430), 30, fill=TH["hit"])
        tc(d, (1350, 340), a, fit(d, a, 150, 700), TH["alert"])
        reg = Q.get("region") or REGION[a]
        tc(d, (1165, 520), "日本地図の", 46, TH["muted"])
        tc(d, (1165, 610), reg, fit(d, reg, 90, 360), TH["accent"])
        tc(d, (1165, 705), "地方にあるよ" if a != "北海道" else "にあるよ", 46, TH["muted"])
        m = map_layer(a, MAP_BOX[2] - MAP_BOX[0], MAP_BOX[3] - MAP_BOX[1])
        im.paste(m, (MAP_BOX[0], MAP_BOX[1]), m)
    else:
        d.rounded_rectangle((1000, 330, 1700, 690), 40, outline=TH["alert"], width=10)
        tc(d, (1350, 510), "？", 260, TH["alert"])
    return speaker(im, face, sub, one_line=True)


# ---------- ちがうのどーれだ（漢字版）：散らし配置（scripts/chigau_shorts.py の考え方を、横画面で） ----------
def font_w(size, weight="700Bold"):
    from PIL import ImageFont
    return ImageFont.truetype(str(WORK_ROOT / f"fonts/package/{weight}/NotoSansJP_{weight}.ttf"), size)


def glyph(ch, size, angle=0, weight="700Bold"):
    """1文字を透明な正方形に描き、angle 度まわす。"""
    s = int(size * 1.5)
    g = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    ImageDraw.Draw(g).text((s / 2, s / 2), ch, font=font_w(size, weight), fill=tuple(TH["ink"]) + (255,), anchor="mm")
    return g.rotate(angle, resample=Image.BICUBIC) if angle else g


AREA = (190, 245, 1730, 770)          # 字を置く範囲（台紙 160〜1760 × 215〜800 の内側）


def scatter(Q, area=AREA, canvas=(W, H)):
    """大きい字から順に、重ならない場所をさがして置く（インクの形で検査）。戻り値＝[(字, 中心x, 中心y, 大きさ, 角度)]。"""
    from PIL import ImageFilter
    rnd = random.Random(Q["seed"])
    x0, y0, x1, y1 = area
    sizes = sorted([rnd.randint(*Q["size"]) for _ in range(Q["n"])], reverse=True)
    occ = np.zeros((canvas[1], canvas[0]), bool)
    placed = []
    for i, sz in enumerate(sizes):
        ch = Q["odd"] if i == Q["odd_i"] else Q["main"]
        for _ in range(500):
            ang = rnd.randint(-Q["tilt"], Q["tilt"])
            g = glyph(ch, sz, ang, Q["weight"]).split()[3].point(lambda v: 255 if v > 30 else 0).filter(ImageFilter.MaxFilter(9))
            bb = g.getbbox(); full = g.size[0]
            g = g.crop(bb); gw, gh = g.size
            if gw > x1 - x0 or gh > y1 - y0:
                continue
            px = rnd.randint(x0, x1 - gw); py = rnd.randint(y0, y1 - gh)
            cx = px + gw / 2 - (bb[0] + gw / 2 - full / 2); cy = py + gh / 2 - (bb[1] + gh / 2 - full / 2)
            m = np.array(g) > 0
            if not (occ[py:py + gh, px:px + gw] & m).any():
                occ[py:py + gh, px:px + gw] |= m
                placed.append((ch, cx, cy, sz, ang)); break
        else:
            raise SystemExit(f"置ききれない（{Q['main']}/{Q['odd']} {i}個目）。個数か大きさを減らす")
    return placed


_LAY = {}


def layout(Q):
    key = (Q["main"], Q["odd"], Q["seed"], Q["n"], tuple(Q["size"]), Q["tilt"], Q["odd_i"])
    if key not in _LAY:
        for k in range(200):        # 置ききれないときは、乱数の種を変えて置き直す（同じ問題は毎回同じ置き方になる）
            try:
                _LAY[key] = scatter(dict(Q, seed=Q["seed"] + 100 * k)); break
            except SystemExit:
                continue
        else:
            raise SystemExit(f"置ききれない（{Q['main']}/{Q['odd']}）。個数か大きさを減らす")
    return _LAY[key]


# ---------- 絵の問題（2026-11-30 行46：ちがうのどーれだ その2「漢字と絵をまぜる」） ----------
# 問題の定義に "pic" があれば絵の問題。同じ絵を cols×rows に並べ、1つだけ一部の色をプログラムで変える（chigau_pic_shorts.make_pics と同じ方法）。
# pic＝{"id", "what", "what_voice", "prompt", "recolor", "cols", "rows", "odd_at":[行,列], "pic_h", "ans_text", "ans_voice", "change"（同じ変化を2問で使わない確かめ用）}
PIC = {}


def pic_pair(Q):
    """（ふつうの絵, 違う絵, 色を変えた画素の割合〔絵の中の物の画素に対して〕）。元の絵が無いときだけ画像APIを1回使う。"""
    P_ = Q["pic"]
    if P_["id"] not in PIC:
        keep = T.WORK
        import chigau_pic_shorts as CP
        T.WORK = keep                      # chigau_shorts の import が声の置き場を変えるので戻す（声は text_long の置き場で作る）
        CP.WORK.mkdir(parents=True, exist_ok=True)
        (a, o), m, bb = CP.make_pics(P_)
        src = np.array(Image.open(CP.WORK / f"{P_['id']}_src.png").convert("RGB"))
        ink = (src.min(axis=2) < 215)[bb[1]:bb[3], bb[0]:bb[2]].sum()
        PIC[P_["id"]] = (a, o, float(m[bb[1]:bb[3], bb[0]:bb[2]].sum() / max(ink, 1)))
    return PIC[P_["id"]]


def pic_cells(Q):
    P_ = Q["pic"]
    x0, y0, x1, y1 = AREA
    cw, ch = (x1 - x0) / P_["cols"], (y1 - y0) / P_["rows"]
    return [(r, c, x0 + cw * (c + .5), y0 + ch * (r + .5)) for r in range(P_["rows"]) for c in range(P_["cols"])]


def chigau_frame(i, n, Q, state, remain=None, sub=None, face="normal", rule=False, think=15):
    """ちがうのどーれだ：同じ字がたくさん散らばる中に、違う字が1つ。state＝1で赤丸。"""
    im = Image.new("RGB", (W, H), TH["bg"])
    d = ImageDraw.Draw(im)
    header(d, i, n, Q, remain, think)
    if "pic" in Q:                    # 絵の問題：台紙は白（絵の背景が白のため）
        tc(d, (1130, 118), "ちがうのどーれだ？", 66, TH["ink"])
        d.rounded_rectangle((160, 215, 1760, 800), 44, fill=(255, 255, 255), outline=TH["edge"], width=6)
        a, o, _ = pic_pair(Q)
        for r, c, cx, cy in pic_cells(Q):
            p = o if [r, c] == list(Q["pic"]["odd_at"]) else a
            im.paste(p, (int(cx - p.width / 2), int(cy - p.height / 2)))
            if p is o and state:
                r_ = int(max(p.width, p.height) * 0.6)
                d.ellipse((cx - r_, cy - r_, cx + r_, cy + r_), outline=TH["alert"], width=12)
        return speaker(im, face, sub, one_line=True)
    tc(d, (1230 if rule else 1130, 118), "一つだけ違う字があるよ" if rule else "ちがうのどーれだ？", 56 if rule else 66, TH["ink"])
    d.rounded_rectangle((160, 215, 1760, 800), 44, fill=TH["panel"], outline=TH["edge"], width=6)
    for ch, cx, cy, sz, ang in layout(Q):
        g = glyph(ch, sz, ang, Q["weight"])
        im.paste(g, (int(cx - g.width / 2), int(cy - g.height / 2)), g)
        if ch == Q["odd"] and state:
            r_ = int(sz * 0.64)
            d.ellipse((cx - r_, cy - r_, cx + r_, cy + r_), outline=TH["alert"], width=12)
    return speaker(im, face, sub, one_line=True)


# ---------- ひらがな十字（2026-12-04 CEO決定の新しい形）----------
# 横の言葉（3〜6字）と縦の言葉（2〜3字）が、□のマス1つで交わる。出題中はパネル全体の中心＝画面の中心（960, 540）。
# 答えの発表でパネルを左へスライドし、右に「横：〇〇〇」「縦：〇〇〇」（答えの1字は赤）。パネルの答えの字も赤・そのマスは黄色。
# ラベルは漢字で「横 →」「縦 ↓」。knowledge/shorts.md・episode-checklist.md【厳守・ひらがな十字 2026-12-04】
CROSS_CENTER = (W // 2, H // 2)          # 出題中のパネルの中心（preflight が確かめる）
CROSS_ANS_RIGHT = 1010                   # 答えのときのパネルの右端（ここより右に「横：」「縦：」）
CROSS_LOG = []                           # 描いたパネルの中心の記録（timeline.json の cross_panel に書く）


def cross_shape(Q):
    """(横の字の列, 縦の字の列, 横の□の位置, 縦の□の位置)。□は両方に1つずつ（交わるマス）。"""
    ac, dn = list(Q["across"]), list(Q["down"])
    return ac, dn, ac.index("□"), dn.index("□")


def cross_geom(Q, cs):
    """マスの中心の相対位置（交わるマス＝(0,0)）と、パネル全体の箱（相対）。"""
    ac, dn, ia, id_ = cross_shape(Q)
    cells = [((k - ia) * cs, 0, ch) for k, ch in enumerate(ac)]
    cells += [(0, (k - id_) * cs, ch) for k, ch in enumerate(dn) if k != id_]
    xs = [x for x, _, _ in cells]; ys = [y for _, y, _ in cells]
    box = (min(xs) - cs / 2, min(ys) - cs / 2, max(xs) + cs / 2, max(ys) + cs / 2)
    return cells, box


def cross_cs(Q):
    ac, dn, _, _ = cross_shape(Q)
    return int(min(180, 930 / len(ac), 540 / len(dn)))


def cross_panel(d, Q, center, show_answer, cs):
    """パネルを、全体の中心が center になるように描く。描いた箱（絶対座標）を返す。"""
    cells, (bx0, by0, bx1, by1) = cross_geom(Q, cs)
    ox, oy = center[0] - (bx0 + bx1) / 2, center[1] - (by0 + by1) / 2
    a = Q["answer"]
    fs = int(cs * 0.72)
    for x, y, ch in cells:
        x, y = x + ox, y + oy
        mid = ch == "□"
        d.rounded_rectangle((x - cs / 2 + 6, y - cs / 2 + 6, x + cs / 2 - 6, y + cs / 2 - 6), 24,
                            fill=TH["hit"] if (mid and show_answer) else TH["panel"], outline=TH["edge"], width=5)
        if mid:
            if show_answer:
                tc(d, (x, y), a, fs, TH["alert"])
            else:
                r = cs * 0.33
                d.rounded_rectangle((x - r, y - r, x + r, y + r), 12, outline=TH["alert"], width=9)
        else:
            tc(d, (x, y), ch, fs, TH["ink"])
    ac, dn, ia, id_ = cross_shape(Q)
    x_left = bx0 + ox
    tc(d, (x_left - 24, oy), "横 →", 48, TH["muted"], anchor="rm")
    top_down = oy - id_ * cs - cs / 2
    tc(d, (ox, top_down - 10), "縦 ↓", 48, TH["muted"], anchor="mb")
    return (bx0 + ox, by0 + oy, bx1 + ox, by1 + oy)


def cross_word(d, x, y, label, word, a, size):
    """「横：ゆきだるま」の形で、答えの1字だけ赤く書く（左そろえ）。"""
    s = label + "："
    d.text((x, y), s, font=f(size), fill=TH["ink"], anchor="lm")
    x += d.textlength(s, font=f(size))
    for ch in word:
        d.text((x, y), ch, font=f(size), fill=TH["alert"] if ch == a else TH["ink"], anchor="lm")
        x += d.textlength(ch, font=f(size))


def cross_frame(i, n, Q, state, remain=None, sub=None, face="normal", rule=False, think=15, slide=None):
    """state 0＝出題中（パネルは画面の真ん中）。state 1＝答え（パネルを左へ寄せ、右に横・縦の言葉）。
    slide＝0〜1（答えのスライドの途中。1で寄せ切り、右の言葉を出す）。"""
    im = Image.new("RGB", (W, H), TH["bg"])
    d = ImageDraw.Draw(im)
    header(d, i, n, Q, remain, think)
    tc(d, (1230 if rule else 1130, 118), "縦・横 どちらも言葉になるよ" if rule else "□にあてはまる ひらがなは？", 56 if rule else 62, TH["ink"])
    cs = cross_cs(Q)
    _, (bx0, by0, bx1, by1) = cross_geom(Q, cs)
    pw = bx1 - bx0
    left_cx = max(60 + pw / 2 + 110, CROSS_ANS_RIGHT - pw / 2)   # 左へ寄せたときの中心（「横 →」の分の余白を残す）
    k = 0.0 if state == 0 else (1.0 if slide is None else slide)
    k = k * k * (3 - 2 * k)                                     # なめらかに動かす
    cx = CROSS_CENTER[0] + (left_cx - CROSS_CENTER[0]) * k
    box = cross_panel(d, Q, (cx, CROSS_CENTER[1]), state != 0, cs)
    if state == 0:
        CROSS_LOG.append({"q": i, "center": [round((box[0] + box[2]) / 2, 1), round((box[1] + box[3]) / 2, 1)]})
    if state != 0 and k >= 1.0:
        a = Q["answer"]
        wa, wd = Q["across"].replace("□", a), Q["down"].replace("□", a)
        x = box[2] + 60
        size = 96
        while max(d.textlength("横：" + wa, font=f(size)), d.textlength("縦：" + wd, font=f(size))) > W - x - 110 and size > 48:
            size -= 4
        cross_word(d, x, CROSS_CENTER[1] - 85, "横", wa, a, size)
        cross_word(d, x, CROSS_CENTER[1] + 85, "縦", wd, a, size)
    return speaker(im, face, sub, one_line=True)


def used_cross(folder, own_id=None):
    """これまでに出したひらがな十字の言葉：ショート（outputs/*_text_*/problem.json の cross）・十字の長尺（cross_long）・超長尺の記録（knowledge/xlong-used.json の cross）。
    戻り値は {言葉: 出どころ}。own_id の回は数えない。"""
    out = {}
    for p in sorted(Path(folder).resolve().parent.glob("*/problem.json")):
        try:
            J = json.loads(p.read_text(encoding="utf-8"))
        except Exception:
            continue
        if J.get("id") == own_id and own_id:
            continue
        if J.get("kind") == "cross":
            for w in (J["across"], J["down"]):
                out[w.replace("□", J["answer"])] = p.parent.name[-8:]
        elif J.get("kind") == "cross_long" and "xlong" in (own_id or ""):     # 超長尺だけ：これまでの十字の長尺とも重ならない（既存の tlong の確かめは今までどおり）
            for Q in J["questions"]:
                for w in (Q["across"], Q["down"]):
                    out.setdefault(w.replace("□", Q["answer"]), p.parent.name[-12:])
    if REGISTRY.exists() and "xlong" in (own_id or ""):
        for rid, ws in json.loads(REGISTRY.read_text(encoding="utf-8")).get("cross", {}).items():
            if rid != own_id:
                for w in ws:
                    out.setdefault(w, rid)
    return out


def check_cross(folder, P):
    """答えが1つに決まるか：各問の problem.json に、よこ・たての形（○□○）に当てはまる言葉を、answer 以外も含めて全部書く
    （across_words・down_words。企画が辞書を引いて書き出し、監査が見直す）。真ん中の字が両方にある＝答えになる字が、answer の1つだけかを数える。"""
    Qs, n = P["questions"], len(P["questions"])
    used = used_cross(folder, P["id"])
    L = lines_of(P)
    bad, rows = [], []
    levels = [Q["level"] for Q in Qs]
    if n != P["count"]:
        bad.append(f"問題数 {n} ≠ {P['count']}")
    order_lv = ["やさしい", "ふつう", "むずかしい"] if levels and levels[0] in ("やさしい", "ふつう", "むずかしい") else ["初級", "中級", "上級"]    # 超長尺は 初級→中級→上級（2026-12-15）
    if any(x not in order_lv for x in levels) or levels != sorted(levels, key=order_lv.index):
        bad.append(f"難しさの順（{'→'.join(order_lv)}）になっていない")
    hira = re.compile(r"^[ぁ-ゖー]+$")
    words, strict, dic = [], [], None
    if "xlong" in P["id"]:           # 超長尺は辞書でも確かめる（scripts/cross_dict.py。初回は辞書を取得して .work に置く。取得できなければ一覧だけで確かめ、answer_check.md に書く）
        try:
            import cross_dict as dic
            dic.load()
        except Exception as e:
            dic = None
            print("辞書（JMdict）を読めない：", e)
    def fits(w, pat):
        return len(w) == len(pat) and all(pc == "□" or pc == wc for pc, wc in zip(pat, w))

    for i, Q in enumerate(Qs, 1):
        a = Q["answer"]
        ok_shape = True
        # 2026-12-04 CEO：横は3〜6字・縦は3字まで、□は交わるマスに1つ（横にも縦にも1つずつ）
        for key, lo, hi in (("across", 3, 6), ("down", 2, 3)):
            w = Q[key]
            if not (lo <= len(w) <= hi) or w.count("□") != 1 or not hira.match(w.replace("□", "")):
                bad.append(f"{i}問目：{key} の形が決まりに合わない（横は3〜6字・縦は2〜3字、□は1つ）：{w}"); ok_shape = False
        if not ok_shape:
            continue
        if len(a) != 1 or not hira.match(a):
            bad.append(f"{i}問目：答えがひらがな1字でない：{a}")
        wa, wd = Q["across"].replace("□", a), Q["down"].replace("□", a)
        mids = {}
        for key, w0 in (("across_words", Q["across"]), ("down_words", Q["down"])):
            ws = Q.get(key, [])
            full = w0.replace("□", a)
            if full not in ws:
                bad.append(f"{i}問目：{key} に答えの言葉 {full} がない")
            for w in ws:
                if not fits(w, w0):
                    bad.append(f"{i}問目：{key} の {w} が形 {w0} に合わない")
            mids[key] = {w[w0.index("□")] for w in ws if fits(w, w0)}
        both = mids.get("across_words", set()) & mids.get("down_words", set())
        if both != {a}:
            bad.append(f"{i}問目：たて・よこ両方で言葉になる字が {sorted(both)}（{a} の1つだけにする）")
        for w in (wa, wd):
            if w in used:
                bad.append(f"{i}問目：{w} はショート {used[w]} で使った言葉")
            words.append(w)
        for key in (f"q{i:02d}_intro", f"q{i:02d}_ans"):
            vt = L[key][1]
            if re.search(r"[一-鿿]", vt):
                bad.append(f"{key}：声の文に漢字が残っている：{vt}")
            if "はいる" in vt or "にいる" in vt:
                bad.append(f"{key}：「入る」系の読みがある：{vt}")
        if dic:      # 辞書（JMdict）で独立に確かめる：答えの言葉が載っている・横と縦の両方で言葉になる字が答えの1つだけ（common＝よく使う語、all＝全語）
            pr, got = dic.verify(Q)
            bad += [f"{i}問目（辞書）：{x}" for x in pr]
            strict.append(got["all"] == [a])
        oa = [w for w in Q.get("across_words", []) if w != wa]
        od = [w for w in Q.get("down_words", []) if w != wd]
        rows.append(f"| {i} | {Q['level']} | {Q['across']}／{Q['down']} | {a}（{wa}・{wd}） | {'・'.join(oa) or 'なし'} | {'・'.join(od) or 'なし'} | {'・'.join(sorted(both))} |")
    if len(set(words)) != len(words):
        bad.append("同じ言葉が2回出ている")
    shapes = [Q[k] for Q in Qs for k in ("across", "down")]
    if len(set(shapes)) != len(shapes):     # 2026-11-29 監査 X6-2：□の入った形（ひ□き など）も1回の動画で1度まで
        bad.append("同じ形（○□○）が2回出ている：" + "・".join(sorted({x for x in shapes if shapes.count(x) > 1})))
    if len({Q["answer"] for Q in Qs}) != n:
        bad.append("同じ答えの字が2問ある")
    order = order_lv   # やさしい＝短く、むずかしい＝長く（横の字数の平均が下がらない）
    avg = [sum(len(Q["across"]) for Q in Qs if Q["level"] == lv) / max(1, sum(Q["level"] == lv for Q in Qs)) for lv in order if any(Q["level"] == lv for Q in Qs)]
    if any(b < a_ for a_, b in zip(avg, avg[1:])):
        bad.append(f"横の字数がやさしい→むずかしいで長くなっていない（平均 {[round(x, 1) for x in avg]}）")
    md = [f"# 答えの確かめ（{P['id']}：{P['series']} 全{n}問）", "",
          "各問の、横・縦の形（□を含む）に当てはまる言葉を、答え以外も書き出し（problem.json の across_words・down_words）、",
          "両方で言葉になる真ん中の字が答えの1つだけかを、プログラム（scripts/text_long.py check）が数えた結果。ショートで使った言葉は使っていない。", "",
          "| 問 | 難しさ | 問題（横／縦） | 答え | 横の他の言葉 | 縦の他の言葉 | 両方で言葉になる字 |", "|---|---|---|---|---|---|---|"] + rows
    if dic:
        md += ["", f"辞書（JMdict）での確かめ：全{n}問で、答えの言葉が辞書に載っている・横と縦の両方で言葉になる字が答えの1つだけ（よく使う語の印がある語の全部で数えた）。"
               f"印のない語まで広げた全語で数えても1つだけの問：{sum(strict)} 問。"]
    elif "xlong" in P["id"]:
        md += ["", "辞書（JMdict）が使えなかったため、problem.json の一覧だけで確かめた。"]
    md += ["", "結果：" + ("不合格 " + str(len(bad)) + " 件" if bad else "合格（答えは全問で1つに決まる）")]
    (Path(folder) / "answer_check.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    print("\n".join(bad) if bad else f"OK：{n}問")
    return not bad


def card_frame(lines, face, sub, t=0.0, with_snow=True, owl_big=True):
    """オープニング・ひと言のカード・エンディング。lines＝[(文字, 大きさ, 色)]（中央に縦に並べる）。"""
    im = Image.new("RGB", (W, H), TH["bg"])
    d = ImageDraw.Draw(im)
    if with_snow:
        snow(d, t)
    total = sum(int(sz * 1.3) for _, sz, _ in lines)
    y = 400 - total // 2
    for s, sz, col in lines:
        sz = fit(d, s, sz, 1700)
        y += int(sz * 1.3) // 2
        tc(d, (W // 2, y), s, sz, col, stroke=0)
        y += int(sz * 1.3) // 2
    return speaker(im, face, sub)


# ---------- 音（text_shorts.mix_audio と同じ部品・同じ鳴らし方。問ごとに繰り返す） ----------
def mix_audio(voices, ev, total, path):
    import ep_audio as A
    from ep_short import VOICE_RMS_DB
    from scipy.ndimage import uniform_filter1d
    SR = A.SR
    n = int(total * SR)

    def put(track, x, at):
        s0 = int(at * SR)
        if s0 >= n:
            return
        e = min(n, s0 + len(x)); track[s0:e] += x[:e - s0]
    vo = np.zeros(n)
    for w, at, _, _ in voices:
        x = A.read_wav(w)
        x = x * (10 ** (VOICE_RMS_DB / 20) / (np.sqrt(np.mean(x[np.abs(x) > 0.01] ** 2)) + 1e-9))
        put(vo, np.clip(x, -0.9, 0.9), at)
    vo *= 0.6 / max(np.abs(vo).max(), 1e-9)
    sfx = np.zeros(n)
    for at in ev["start"]:
        put(sfx, A.chime((79, 84, 88), 0.18), at)           # 問の頭のピンポン（間違い探しのショートの0秒と同じ）
    for se in ev["solve_end"]:
        for k in range(5):
            put(sfx, A.tick(), se - 5 + k)                   # 残り5〜1秒のカウント音
        put(sfx, A.chime((84, 79), 0.25), se)                # 時間切れ（答えの前のチャイム）
    for at in ev["pon"]:
        put(sfx, A.pon(), at)                                # 答えのポン
    put(sfx, A.chime((84, 88), 0.25, 0.16), ev["end_at"])    # 最後のチャイム
    music = A.bgm()
    music = np.tile(music, int(np.ceil(n / len(music))))[:n]
    act = uniform_filter1d((np.abs(vo) > 0.01).astype(float), int(0.3 * SR), mode="constant") > 0.02
    duck = uniform_filter1d(np.where(act, 0.45, 1.0), int(0.15 * SR), mode="nearest")
    gain = np.ones(n)
    for a, b in ev["think"]:
        gain[int(a * SR):int(b * SR)] = 0.7                  # 考える時間のBGMは0.7倍
    tt = np.arange(n) / SR
    fade = np.clip(np.minimum(tt / 0.3, (total - tt) / 1.5), 0, 1)
    mix = vo + sfx + music * gain * duck * fade
    mix *= min(1.0, 0.95 / np.abs(mix).max())
    st = np.repeat((mix * 32767).astype(np.int16)[:, None], 2, axis=1)
    with wave.open(str(path), "wb") as wv:
        wv.setnchannels(2); wv.setsampwidth(2); wv.setframerate(SR); wv.writeframes(st.tobytes())


# ---------- 定義の読み込み・数値チェック ----------
def word_text(ch, word, yomi, part):
    """「動く」の「動」／声は「うごくの、うご」。単語が1字だけなら「空」／「そら」。"""
    if word == ch:
        return f"「{ch}」", yomi
    return f"「{word}」の「{ch}」", f"{yomi}の、{part}"


def expand_words(P):
    """超長尺の漢字クイズ：問に main_word・main_yomi・main_part（odd も同じ）があれば、main_text・main_voice（odd_ も）を作る。
    読みは check の辞書の確かめ（pykakasi）が見る。手で main_text・main_voice を書いた問は、そのまま使う。"""
    for Q in P["questions"]:
        for pre in ("main", "odd"):
            if f"{pre}_word" in Q and f"{pre}_text" not in Q:
                Q[f"{pre}_text"], Q[f"{pre}_voice"] = word_text(Q[pre], Q[f"{pre}_word"], Q[f"{pre}_yomi"], Q[f"{pre}_part"])
    return P


def load(folder):
    P = json.loads((Path(folder) / "problem.json").read_text(encoding="utf-8"))
    expand_words(P)
    if P["kind"] == "sil_long":
        for Q in P["questions"]:
            Q.setdefault("yomi", PREF_YOMI.get(Q["a"], ""))
    setup(P)
    T.PROBLEM_ID = P["id"]
    return P


def lines_of(P):
    """声に渡す文（字幕, 声）。出題・答え・オープニング・ひと言・エンディング。"""
    n = len(P["questions"])
    L = {"open": tuple(P["opening"]["line"])}
    kanji = P["kind"] == "kanji_long"
    for i, Q in enumerate(P["questions"], 1):
        Q["_i"] = i
        if P["kind"] == "sil_long":
            L[f"q{i:02d}_intro"] = (f"{i}問目です。この形は、どこの県でしょう？", Q.get("intro_voice") or f"{NUM[i]}もんめ、です。このかたちは、どこの、けんでしょう？")
            L[f"q{i:02d}_ans"] = (f"答えは「{Q['a']}」です。", Q.get("ans_voice_full") or f"こたえは、{Q['yomi']}、です。")   # 声には読みをひらがなで渡す
            if Q.get("trivia"):
                L[f"q{i:02d}_tri"] = tuple(Q["trivia"])
            continue
        if P["kind"] == "ga_long":
            L[f"q{i:02d}_intro"] = (f"{i}問目です。{Q['title']}、2つ言える？", f"{Q.get('num_voice', NUM[i] + 'もんめです。')}{Q['title_voice']}、ふたつ、いえる？")
            L[f"q{i:02d}_ans"] = (f"答えは、{'、'.join(Q['answers'])}です。", "こたえは、" + "、".join(Q["ans_voices"]) + "、です。")
            continue
        if P["kind"] == "yomi_long":
            L[f"q{i:02d}_intro"] = (f"{i}問目です。この漢字、なんと読むでしょう？", f"{Q.get('num_voice', NUM[i] + 'もんめ、です。')}このかんじ、なんと、よむでしょう？")
            _al = Q.get("also") or []      # 別の一般的な読み（辞書にある）：答えの字幕と声に「○○とも読みます」を添える（2026-12-15 監査 ②M-2）
            _alsub = "".join(f"「{a}」とも読みます。" for a in _al)
            _alvo = "".join(f"{a}、とも、よみます。" for a in _al)
            L[f"q{i:02d}_ans"] = (f"答えは「{Q['yomi']}」です。{_alsub}", (Q.get("ans_voice_full") or f"こたえは、{Q['yomi']}、です。") + _alvo)   # 声には読みをひらがなで渡す（漢字のまま渡さない）。ans_voice_full：声が別の語に聞こえる問だけ言い換える（2026-12-14 監査 R-1・R-2）
            if Q.get("trivia"):
                L[f"q{i:02d}_tri"] = tuple(Q["trivia"])
            continue
        if P["kind"] == "chigau_long" and "pic" in Q:
            pq = Q["pic"]
            L[f"q{i:02d}_intro"] = (f"{i}問目です。違う{pq['what']}が、1つだけあります。どれでしょう？", f"{NUM[i]}もんめです。ちがう{pq['what_voice']}が、ひとつだけあります。どれでしょう？")
            L[f"q{i:02d}_ans"] = (pq["ans_text"], pq["ans_voice"])
            continue
        if P["kind"] == "chigau_long":
            L[f"q{i:02d}_intro"] = (f"{i}問目です。違う漢字が、1つだけあります。どれでしょう？", f"{Q.get('num_voice', NUM[i] + 'もんめです。')}ちがうかんじが、ひとつだけあります。どれでしょう？")
            L[f"q{i:02d}_ans"] = (f"{Q['main_text']}の中に、{Q['odd_text']}が、混ざっていました。", f"{Q['main_voice']}、のなかに、{Q['odd_voice']}、が、まざっていました。")
            continue
        if P["kind"] == "cross_long":
            wa, wd = Q["across"].replace("□", Q["answer"]), Q["down"].replace("□", Q["answer"])
            if i == 1:
                L[f"q{i:02d}_intro"] = (f"{i}問目です。縦と横、どちらも言葉になる、ひらがなは？", f"{NUM[i]}もんめです。たてと、よこ、どちらも、ことばになる、ひらがなは？")
            else:
                L[f"q{i:02d}_intro"] = (f"{i}問目です。{Q.get('intro_sub', 'しかくに、あてはまるひらがなは？')}", Q.get("intro_voice") or f"{NUM[i]}もんめです。しかくに、あてはまる、ひらがなは？")   # intro_voice：声が崩れた問だけ言い換える（2026-12-03）
            L[f"q{i:02d}_ans"] = (f"答えは「{Q['answer']}」です。{wa}と、{wd}です。", Q.get("ans_voice_full") or f"こたえは、{Q['ans_voice']}です。{wa}と、{wd}です。")
            continue
        if kanji:
            L[f"q{i:02d}_intro"] = (f"{Q.get('num_sub', str(i) + '問目です。')}違う漢字が、2つあります。", f"{Q.get('num_voice', NUM[i] + 'もんめ、です。')}ちがうかんじが、ふたつあります。")
            for k, (r, c, sub_, ot, ov, st, sv) in enumerate(Q["diffs"], 1):
                L[f"q{i:02d}_ans{k}"] = (f"上から{r + 1}行目、{ot}が、{st}に。", f"うえから、{ROW[r + 1]}ぎょうめ、{ov}、{sv}。")
            continue
        L[f"q{i:02d}_intro"] = (f"{i}問目です。{Q['clue_sub']}□にあてはまる漢字は？", f"{Q.get('num_voice', NUM[i] + 'もんめ、です。')}{Q['clue_voice']}しかくにあてはまる、かんじは？")
        L[f"q{i:02d}_ans"] = (f"答えは、{Q['a']}です。", f"こたえは、{Q['ans_voice']}")
    for k, br in P.get("breaks", {}).items():
        L[f"break{int(k):02d}"] = tuple(br["line"])
    for j, ln in enumerate(ending_lines(P)):
        L[f"end{j + 1}"] = tuple(ln)
    L["cta"] = C.LONG       # 登録の呼びかけ（2026-12-13 CEO決定）
    return L


def ending_lines(P):
    """エンディングの声の文（字幕, 声）。ending.cta_last が真なら、最後に scripts/cta.py の登録の呼びかけを2文に分けて足す
    （スマホのYouTubeで『こよみ先生』と探して、登録してくださいね。2026-12-14 事業部長指示。効果はうたわない）。"""
    ls = [tuple(x) for x in P["ending"]["lines"]]
    if P["ending"].get("cta_last"):
        (a, b), (va, vb) = C.LONG[0].split("。", 1), C.LONG[1].split("。", 1)
        ls += [(a + "。", va + "。"), (b, vb)]
    return ls


def used_answers(folder):
    """ショートですでに出した都道府県の問題の答え（outputs/*_text_*/problem.json の pref）。"""
    out = {}
    for p in sorted(Path(folder).resolve().parent.glob("*_text_*/problem.json")):
        try:
            J = json.loads(p.read_text(encoding="utf-8"))
        except Exception:
            continue
        if J.get("kind") == "pref":
            for it in J["items"]:
                out.setdefault(it[1], []).append(p.parent.name[-8:])
    return out


def used_words(folder):
    """ショートで出した漢字の間違い探しの言葉（outputs/*_text_*/problem.json の kanji）と、違う字の組。"""
    out = {}
    for p in sorted(Path(folder).resolve().parent.glob("*_text_*/problem.json")):
        try:
            J = json.loads(p.read_text(encoding="utf-8"))
        except Exception:
            continue
        if J.get("kind") == "kanji":
            out[J["word"]] = (p.parent.name[-8:], [d[2] for d in J["diffs"]])
    return out


_NOTDEF = {}


def has_glyph(ch):
    """フォントに字があるか（存在しない字の「豆腐」と同じ形でないか）。PIL で描いて比べる。"""
    if not _NOTDEF:
        _NOTDEF["m"] = bytes(f(120).getmask("\uffff"))
    m = f(120).getmask(ch)
    return m.getbbox() is not None and bytes(m) != _NOTDEF["m"]


def check_kanji(folder, P):
    Qs, n = P["questions"], len(P["questions"])
    used = used_words(folder)
    L = lines_of(P)
    bad, rows, reuse, new = [], [], 0, 0
    levels = [Q["level"] for Q in Qs]
    if n != P["count"]:
        bad.append(f"問題数 {n} ≠ {P['count']}")
    if levels != sorted(levels, key=lambda x: ["やさしい", "ふつう", "むずかしい"].index(x)):
        bad.append("難しさの順（やさしい→ふつう）になっていない")
    if len({Q["word"] for Q in Qs}) != n:
        bad.append("同じ言葉が2問ある")
    allsubs = []
    for i, Q in enumerate(Qs, 1):
        w, dfs = Q["word"], Q["diffs"]
        if len(w) != 3 or len(dfs) != 2:
            bad.append(f"{i}問目：言葉は3字・違う字は2つ（{w}・{len(dfs)}つ）")
            continue
        cells = [(d[0], d[1]) for d in dfs]
        if len(set(cells)) != 2 or cells[0][0] == cells[1][0]:
            bad.append(f"{i}問目：違う字が同じ行・同じ場所にある")
        for r, c, sub_, ot, ov, st, sv in dfs:
            if not (0 <= r < Q["rows"] and 0 <= c < 3):
                bad.append(f"{i}問目：場所が範囲外 ({r},{c})")
            if sub_ == w[c]:
                bad.append(f"{i}問目：違う字が元と同じ（{sub_}）")
            for ch in (w[c], sub_):
                if not has_glyph(ch):
                    bad.append(f"{i}問目：「{ch}」がフォントにない（豆腐になる）")
            if w[c] not in ot or sub_ not in st:
                bad.append(f"{i}問目：答えの文に元の字・違う字が入っていない（{ot}／{st}）")
            allsubs.append(sub_)
        reused = w in used
        if reused != Q["origin"].startswith("reuse"):
            bad.append(f"{i}問目：origin が実際と違う（言葉 {w}：{'ショートで出した' if reused else '出していない'}）")
        reuse += reused; new += not reused
        for key in [f"q{i:02d}_intro"] + [f"q{i:02d}_ans{k}" for k in (1, 2)]:
            vt = L[key][1]
            if re.search(r"[\u4e00-\u9fff]", vt):
                bad.append(f"{key}：声の文に漢字が残っている：{vt}")
            if "はいる" in vt or "にいる" in vt:
                bad.append(f"{key}：「入る」系の読みがある：{vt}")
        cs = "　".join(f"{d[0] + 1}行目の「{w[d[1]]}」→「{d[2]}」" for d in dfs)
        rows.append(f"| {i} | {Q['level']} | {w}（{Q['rows']}行） | {cs} | {'・'.join(d[3] + '→' + d[5] for d in dfs)} | {'フォントにある' if all(has_glyph(d[2]) for d in dfs) else 'NG'} | {'ショート ' + used[w][0] if reused else '新しい問題'} |")
    if new < 11:
        bad.append(f"新しい問題 {new} 問（11問以上にする）")
    if reuse > n // 2:
        bad.append(f"ショートで使った問題 {reuse} 問（半分まで）")
    origs = [d[3].split("「")[-1].rstrip("」") for Q in Qs for d in Q["diffs"]]    # 変える元の字（「野球場の「野」」の「野」）
    odup = {x for x in origs if origs.count(x) > 1}
    if odup:
        bad.append(f"同じ字を2問で変えている（同じ物・同じ変化は1度まで）：{sorted(odup)}")
    dup = {x for x in allsubs if allsubs.count(x) > 1}
    if dup:
        bad.append(f"同じ「違う字」が複数の問にある（同じ物・同じ変化は1度まで）：{sorted(dup)}")
    md = [f"# 答えの確かめ（{P['id']}：{P['series']} 全{n}問）", "",
          "scripts/text_long.py check の結果。各問「3字の言葉・違う字は2つ（別の行）・違う字が元と違う・どちらの字もフォントにある（本当にある字）・声の文に漢字なし・同じ違う字を重ねない」を確かめた。",
          "違う字は、元の字と形が似ていて、部品の足し引き・入れ替えがスマホの大きさでも見分けられる組にした。点1つの違いなど小さすぎる差は使っていない。", "",
          f"新しい問題 {n - reuse} 問・ショートで使った言葉 {reuse} 問（半分まで）。", "",
          "| 問 | 難しさ | 言葉 | 違う字（行目：元→違う） | 答えの言い方 | 字の確認 | 出どころ |", "|---|---|---|---|---|---|---|"] + rows
    md += ["", "結果：" + ("不合格 " + str(len(bad)) + " 件" if bad else "合格")]
    (Path(folder) / "answer_check.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    print("\n".join(bad) if bad else f"OK：{n}問（新しい {n - reuse}・ショート {reuse}）")
    return not bad


def used_pairs(folder):
    """ショートで出した「ちがうのどーれだ」の漢字の組（outputs/*_text_*/problem.json の scatter と、problem.json のない初期の3組）。"""
    out = {"季李": "text_010", "末未": "text_011", "大犬": "text_013"}
    for p in sorted(Path(folder).resolve().parent.glob("*_text_*/problem.json")):
        try:
            J = json.loads(p.read_text(encoding="utf-8"))
        except Exception:
            continue
        if J.get("kind") == "scatter":
            out[J["main"] + J["odd"]] = p.parent.name[-8:]
    return out


def small_ratio(a, b, size=40):
    """幅300pxに縮めたときの、2つの字の形の違い（重ねたときの食い違い面積÷字のインク面積）。末/未は0.09（小さすぎて不合格だった）、牛/午は0.38（合格）。"""
    def g(ch):
        im = Image.new("L", (size * 2, size * 2), 0)
        ImageDraw.Draw(im).text((size, size), ch, font=font_w(size), fill=255, anchor="mm")
        return np.array(im) > 110
    A, B = g(a), g(b)
    return float((A ^ B).sum() / max(A.sum(), 1))


# ---------- 超長尺（xlong）：使った問題の記録と、辞書の確かめ（2026-12-14 CEO：同じ種類を5本作る。問題を重ねない） ----------
REGISTRY = Path(__file__).resolve().parent.parent / "knowledge" / "xlong-used.json"    # {"kanji": {"<回のid>": [[main, odd], ...]}}
LEVELS = ["やさしい", "ふつう", "むずかしい"]


def used_chigau_all(folder, own_id):
    """漢字の「ちがうのどーれだ」で今までに出した字の組（どちらの向きも）。ショート・今までの長尺（tlong）・超長尺（knowledge/xlong-used.json と outputs/*_xlong_*）。own_id の回は除く。"""
    out = {}
    for pr, src in used_pairs(folder).items():
        out[pr] = src; out[pr[::-1]] = src
    root = Path(folder).resolve().parent
    for p in sorted(root.glob("*_tlong_*/problem.json")) + sorted(root.glob("*_xlong_*/problem.json")):
        try:
            J = json.loads(p.read_text(encoding="utf-8"))
        except Exception:
            continue
        if J.get("kind") != "chigau_long" or J.get("id") == own_id:
            continue
        for Q in J["questions"]:
            if "pic" not in Q:
                out[Q["main"] + Q["odd"]] = out[Q["odd"] + Q["main"]] = p.parent.name
    if REGISTRY.exists():
        for rid, prs in json.loads(REGISTRY.read_text(encoding="utf-8")).get("kanji", {}).items():
            if rid != own_id:
                for m, o in prs:
                    out[m + o] = out[o + m] = f"記録 {rid}"
    return out


def register(folder):
    """この回で使った漢字の組を knowledge/xlong-used.json に書く（check が合格したあとに1回）。"""
    P = load(folder)
    reg = json.loads(REGISTRY.read_text(encoding="utf-8")) if REGISTRY.exists() else {"note": "超長尺で使った問題の記録（scripts/text_long.py register が書く。check が次の回での重なりを止める）", "kanji": {}}
    if P["kind"] == "yomi_long":
        reg.setdefault("yomi", {})[P["id"]] = [Q["kanji"] for Q in P["questions"]]
        got = reg["yomi"][P["id"]]
    elif P["kind"] == "sil_long":
        reg.setdefault("sil", {})[P["id"]] = [Q["a"] for Q in P["questions"]]
        got = reg["sil"][P["id"]]
    elif P["kind"] == "cross_long":      # 十字：出した言葉（横・縦の答え入りの言葉）を記録。次の回が同じ言葉を使わない（2026-12-15）
        reg.setdefault("cross", {})[P["id"]] = [w for Q in P["questions"] for w in (Q["across"].replace("□", Q["answer"]), Q["down"].replace("□", Q["answer"]))]
        got = reg["cross"][P["id"]]
    else:
        reg["kanji"][P["id"]] = [[Q["main"], Q["odd"]] for Q in P["questions"] if "pic" not in Q]
        got = reg["kanji"][P["id"]]
    REGISTRY.write_text(json.dumps(reg, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print("記録", REGISTRY, P["id"], len(got), "件")


def dict_problems(Q, i):
    """辞書的な確かめ（pykakasi の辞書）：main_word・odd_word の読みが main_yomi・odd_yomi と合う／字が単語の中にある／読みの部分が読みの中にある。"""
    try:
        import pykakasi
    except ImportError:
        return [f"{i}問目：pykakasi が無い（pip install pykakasi）。読みの辞書の確かめができない"]
    kk = pykakasi.kakasi()
    out = []
    for pre in ("main", "odd"):
        w, y, part, ch = Q.get(f"{pre}_word"), Q.get(f"{pre}_yomi"), Q.get(f"{pre}_part"), Q[pre]
        if not (w and y and part):
            out.append(f"{i}問目：{pre}_word・{pre}_yomi・{pre}_part が無い"); continue
        got = "".join(x["hira"] for x in kk.convert(w))
        if got != y:
            out.append(f"{i}問目：{w} の読みが辞書と違う（書いた {y}／辞書 {got}）")
        if ch not in w:
            out.append(f"{i}問目：{w} に「{ch}」が無い")
        if part not in y:
            out.append(f"{i}問目：{pre}_part「{part}」が読み {y} の中にない")
        if not re.fullmatch(r"[ぁ-ゖー]+", y + part):
            out.append(f"{i}問目：{pre} の読みがひらがなでない")
    return out


def check_chigau(folder, P):
    Qs, n = P["questions"], len(P["questions"])
    used = used_pairs(folder)
    L = lines_of(P)
    bad, rows, reuse = [], [], 0
    levels = [Q["level"] for Q in Qs]
    if n != P["count"]:
        bad.append(f"問題数 {n} ≠ {P['count']}")
    cyc = P.get("cycle")      # 超長尺：cycle 問ごとに「やさしい→むずかしい」を1周する（例：10問ごとに5周）
    blocks = [levels[k:k + cyc] for k in range(0, n, cyc)] if cyc else [levels]
    if any(b != sorted(b, key=lambda x: LEVELS.index(x)) for b in blocks):
        bad.append(f"難しさの順（やさしい→ふつう→むずかしい{'を' + str(cyc) + '問ごとに1周' if cyc else ''}）になっていない")
    KQ = [Q for Q in Qs if "pic" not in Q]
    PQ = [Q for Q in Qs if "pic" in Q]
    chars = [Q["main"] for Q in KQ] + [Q["odd"] for Q in KQ]
    if len(set(chars)) != len(chars):
        bad.append("同じ字が複数の問にある（同じ物・同じ変化は1度まで）")
    if len({Q["pic"]["what"] for Q in PQ}) != len(PQ) or len({Q["pic"]["change"] for Q in PQ}) != len(PQ):
        bad.append("同じ絵・同じ変化が複数の問にある（同じ物・同じ変化は1度まで）")
    used_pic = {}
    for p_ in sorted(Path(folder).resolve().parent.glob("*_text_*/problem.json")):
        try:
            J = json.loads(p_.read_text(encoding="utf-8"))
        except Exception:
            continue
        if J.get("kind") == "pic":
            used_pic[J["what"]] = p_.parent.name[-8:]
    for w_ in ("みかん", "手袋"):
        used_pic.setdefault(w_, "text_012/014")
    xused = used_chigau_all(folder, P["id"]) if P.get("no_reuse") else {}      # 超長尺：今までの回と同じ組を使わない
    if P.get("dict_check"):
        for i, Q in enumerate(Qs, 1):
            bad += dict_problems(Q, i)
    for i, Q in enumerate(Qs, 1):
        if xused and "pic" not in Q and Q["main"] + Q["odd"] in xused:
            bad.append(f"{i}問目：{Q['main']}/{Q['odd']} は {xused[Q['main'] + Q['odd']]} で使った組")
        if "pic" in Q:                 # 絵の問題：違う絵は1枚・色を変えた所の大きさ・ショートで使った絵と重ならない
            pq = Q["pic"]
            a, o, frac = pic_pair(Q)
            lo, hi = pq.get("frac", [0.015, 0.45])
            cells = pic_cells(Q)
            cw = (AREA[2] - AREA[0]) / pq["cols"]; chh = (AREA[3] - AREA[1]) / pq["rows"]
            if not (lo <= frac <= hi):
                bad.append(f"{i}問目：{pq['what']} の色を変えた所 {frac:.3f}（{lo}〜{hi} にする）")
            if a.width > cw - 10 or a.height > chh - 6:
                bad.append(f"{i}問目：{pq['what']} の絵がマスより大きい（{a.width}×{a.height} > {cw:.0f}×{chh:.0f}）")
            if sum(1 for r, c, *_ in cells if [r, c] == list(pq["odd_at"])) != 1:
                bad.append(f"{i}問目：違う絵の場所 odd_at がマスにない")
            if pq["what"] in used_pic:
                bad.append(f"{i}問目：{pq['what']} はショート {used_pic[pq['what']]} で使った絵")
            if np.abs(np.asarray(a, int) - np.asarray(o, int)).max() < 60:
                bad.append(f"{i}問目：違う絵の色の変わり方が小さい")
            for key in (f"q{i:02d}_intro", f"q{i:02d}_ans"):
                vt = L[key][1]
                if re.search(r"[\u4e00-\u9fff]", vt):
                    bad.append(f"{key}：声の文に漢字が残っている：{vt}")
                if "はいる" in vt or "にいる" in vt:
                    bad.append(f"{key}：「入る」系の読みがある：{vt}")
            rows.append(f"| {i} | {Q['level']} | 絵：{pq['what']}（{pq['change']}） | {len(cells)}枚（{pq['cols']}×{pq['rows']}）の中に1枚 | 色を変えた所 {frac:.1%} | 違う絵は1枚・マスの中 | — | 新しい絵 |")
            continue
        m, o = Q["main"], Q["odd"]
        for ch in (m, o):
            if not has_glyph(ch):
                bad.append(f"{i}問目：「{ch}」がフォントにない")
        ratio = small_ratio(m, o)
        if ratio < P.get("min_ratio", 0.30) and not (m + o in used and Q["origin"].startswith("reuse") and ratio >= 0.30):
            bad.append(f"{i}問目：{m}/{o} は差が小さい（{ratio:.2f}。0.30以上にする）")
        lay = layout(Q)
        n_odd = sum(1 for c, *_ in lay if c == o)
        if n_odd != 1 or len(lay) != Q["n"]:
            bad.append(f"{i}問目：違う字が{n_odd}個（1個にする）")
        masks = []
        for ch, cx, cy, sz, ang in lay:
            g = glyph(ch, sz, ang, Q["weight"]).split()[3].point(lambda v: 255 if v > 30 else 0)
            mk = Image.new("L", (W, H), 0); mk.paste(g, (int(cx - g.width / 2), int(cy - g.height / 2))); masks.append(np.array(mk) > 0)
        ov = sum(int((masks[a] & masks[b]).any()) for a in range(len(masks)) for b in range(a + 1, len(masks)))
        if ov:
            bad.append(f"{i}問目：インクが重なる字の組が {ov}")
        inside = True
        for m_ in masks:
            ys, xs = np.where(m_)
            inside &= bool(xs.min() >= AREA[0] - 5 and xs.max() <= AREA[2] + 5 and ys.min() >= AREA[1] - 5 and ys.max() <= AREA[3] + 5)
        if not inside:
            bad.append(f"{i}問目：台紙からはみ出す字がある")
        reused = (m + o) in used
        if reused != Q["origin"].startswith("reuse"):
            bad.append(f"{i}問目：origin が実際と違う（組 {m}/{o}：{'ショートで出した' if reused else '出していない'}）")
        reuse += reused
        for key in (f"q{i:02d}_intro", f"q{i:02d}_ans"):
            vt = L[key][1]
            if re.search(r"[\u4e00-\u9fff]", vt):
                bad.append(f"{key}：声の文に漢字が残っている：{vt}")
            if "はいる" in vt or "にいる" in vt:
                bad.append(f"{key}：「入る」系の読みがある：{vt}")
        okmsg = "重なり0・台紙の中・フォントにある" + (f"・読みは辞書と一致：{Q['main_word']}（{Q['main_yomi']}）／{Q['odd_word']}（{Q['odd_yomi']}）" if P.get("dict_check") else "")
        rows.append(f"| {i} | {Q['level']} | {m} の中に {o} | {Q['n']}個（{m}×{Q['n'] - 1}・{o}×1） | {ratio:.2f} | {okmsg} | 回転±{Q['tilt']}° | {'ショート ' + used[m + o] if reused else '新しい組'} |")
    if n - reuse < 11:
        bad.append(f"新しい組 {n - reuse} 組（11組以上にする）")
    if reuse > n // 2:
        bad.append(f"ショートで使った組 {reuse} 組（半分まで）")
    md = [f"# 答えの確かめ（{P['id']}：{P['series']} 全{n}問）", "",
          "scripts/text_long.py check の結果。各問「違う字は1個・字が重ならない・台紙の中に収まる・どちらの字もフォントにある・声の文に漢字なし・同じ字を2問で使わない」と、**幅300pxに縮めたときの字の形の違い**を数値で確かめた。",
          *(["絵の問題（pic）は、同じ絵を並べて1枚だけ一部の色をプログラムで変えた。色を変えた所＝変えた画素÷絵の中の物の画素（1.5%〜45%）。"] if PQ else []),
          "形の違い＝同じ大きさで重ねたときの食い違い面積÷字のインク面積（40px で測定）。基準：0.30以上（参考：末/未 0.09＝小さすぎて差し戻し、牛/午 0.38＝合格、大/犬 0.14）。字は大きめ（190〜290px）で、回転は小さくした。", "",
          f"新しい組 {n - reuse} 組・ショートで使った組 {reuse} 組（半分まで）。", ""]
    if P.get("no_reuse"):
        md += ["超長尺：ショート・今までの長尺（tlong）・ほかの超長尺（knowledge/xlong-used.json）で使った字の組と重ならないことを確かめた（どちらの向きも）。",
               "読み（main_word・odd_word の hiragana）は pykakasi の辞書で引き直し、problem.json に書いた読みと一致することを確かめた。", ""]
    md += ["| 問 | 難しさ | 組 | 数 | 形の違い | 確認 | 向き | 出どころ |", "|---|---|---|---|---|---|---|---|"] + rows
    md += ["", "結果：" + ("不合格 " + str(len(bad)) + " 件" if bad else "合格（違う字は全問で1個）")]
    (Path(folder) / "answer_check.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    print("\n".join(bad) if bad else f"OK：{n}問（新しい {n - reuse}・ショート {reuse}）")
    return not bad


def used_yomi_all(folder, own_id):
    """超長尺の読み方クイズで今までに出した漢字（knowledge/xlong-used.json の yomi と outputs/*_xlong_yomi_*）。own_id の回は除く。"""
    out = {}
    for p in sorted(Path(folder).resolve().parent.glob("*_xlong_yomi_*/problem.json")):
        try:
            J = json.loads(p.read_text(encoding="utf-8"))
        except Exception:
            continue
        if J.get("id") != own_id:
            for Q in J["questions"]:
                out[Q["kanji"]] = p.parent.name
    if REGISTRY.exists():
        for rid, ks in json.loads(REGISTRY.read_text(encoding="utf-8")).get("yomi", {}).items():
            if rid != own_id:
                for k in ks:
                    out[k] = f"記録 {rid}"
    return out


def check_yomi(folder, P):
    """漢字の読み方クイズ：各問に kanji・yomi（ひらがな）・source（辞書の出典。kotobank.jp などで確かめた）が要る。初級→中級→上級の順。
    声の文に漢字なし。ほかの回（記録）と同じ漢字を使わない。全問の漢字・読み・出典を answer_check.md に並べる。"""
    Qs, n = P["questions"], len(P["questions"])
    L = lines_of(P)
    used = used_yomi_all(folder, P["id"])
    bad, rows = [], []
    order = ["初級", "中級", "上級"]
    lv = [Q["level"] for Q in Qs]
    if n != P["count"]:
        bad.append(f"問題数 {n} ≠ {P['count']}")
    if any(l not in order for l in lv) or lv != sorted(lv, key=order.index):
        bad.append("難しさの順（初級→中級→上級）になっていない")
    hard = lv.count("上級")      # 2026-12-22 CEO：漢字の読みは簡単すぎない。難しい問題（上級）を3割以上・考える時間は1問10秒以上
    if hard * 10 < n * 3:
        bad.append(f"難しい問題（上級）が {hard}/{n}問。3割以上にする")
    short = [(i, Q.get("think", P.get("think", 15))) for i, Q in enumerate(Qs, 1) if Q.get("think", P.get("think", 15)) < 10]
    if short:
        bad.append(f"考える時間が10秒未満の問題が {len(short)}問：" + "・".join(f"{i}問目{t}秒" for i, t in short[:10]))
    if len({Q["kanji"] for Q in Qs}) != n:
        bad.append("同じ漢字が2問ある")
    if len({Q["yomi"] for Q in Qs}) != n:
        bad.append("同じ読みが2問ある（別の漢字でも読みが同じ＝答えが決まらない）：" + "・".join(sorted({Q["yomi"] for Q in Qs if [x["yomi"] for x in Qs].count(Q["yomi"]) > 1})))
    for i, Q in enumerate(Qs, 1):
        if not re.fullmatch(r"[ぁ-ゖー]+", Q["yomi"]):
            bad.append(f"{i}問目：読みがひらがなでない：{Q['yomi']}")
        if not Q.get("source", "").strip():
            bad.append(f"{i}問目：出典（source）がない")
        if not re.fullmatch(r"[一-鿿々]+", Q["kanji"]):
            bad.append(f"{i}問目：漢字でない字が入っている：{Q['kanji']}")
        miss = [c for c in Q["kanji"] if not has_glyph(c)]
        if miss:
            bad.append(f"{i}問目：{miss} がフォントにない（豆腐になる）")
        if Q["kanji"] in used:
            bad.append(f"{i}問目：{Q['kanji']} は {used[Q['kanji']]} で使った漢字")
        if len(Q["kanji"]) * 1 > 5:
            bad.append(f"{i}問目：漢字が5字を超える")
        for key in [k for k in (f"q{i:02d}_intro", f"q{i:02d}_ans", f"q{i:02d}_tri") if k in L]:
            vt = L[key][1]
            if re.search(r"[一-鿿]", vt):
                bad.append(f"{key}：声の文に漢字が残っている：{vt}")
            if "はいる" in vt or "にいる" in vt:
                bad.append(f"{key}：「入る」系の読みがある：{vt}")
        if Q.get("trivia") and len(Q["trivia"][0]) > 40:
            bad.append(f"{i}問目：豆知識が長い（40字以内）")
        rows.append(f"| {i} | {Q['level']} | {Q['kanji']} | {Q['yomi']} | {Q['source']} | {Q['trivia'][0] if Q.get('trivia') else '—'} |")
    md = [f"# 答えの確かめ（{P['id']}：{P['series']} 全{n}問）", "",
          "scripts/text_long.py check の結果。各問「漢字・読み（ひらがな）・出典（辞書）」を problem.json に書き、プログラムが「初級→中級→上級の順・同じ漢字／同じ読みなし・全部フォントにある・声の文に漢字なし・ほかの回で使った漢字と重ならない」を確かめた。",
          "読みの出典は、各問の出典欄に書いた、実際に引いた辞書・百科事典（取得できた名前だけを書く。引けていないものは書かない）。声には読みをひらがなで渡している。", "",
          "| 問 | 級 | 漢字 | 読み | 出典（実際に引いたもの） | 豆知識 |", "|---|---|---|---|---|---|"] + rows
    md += ["", "結果：" + ("不合格 " + str(len(bad)) + " 件" if bad else "合格")]
    (Path(folder) / "answer_check.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    print("\n".join(bad) if bad else f"OK：{n}問")
    return not bad


def check_sil(folder, P):
    """都道府県シルエットクイズ：全47都道府県が1回ずつ（答えの重複・漏れなし）。初級→中級→上級の順。形が geojson にある。
    豆知識に「県庁所在地は○○です」があれば、PREFS と対の CAPITALS（県庁所在地の一覧）と同じか確かめる。声の文に漢字なし・「入る」系なし。
    答えの確かめは answer_check.md（問・級・県名・読み・地方・豆知識）に書く。"""
    Qs, n = P["questions"], len(P["questions"])
    L = lines_of(P)
    bad, rows = [], []
    order = ["初級", "中級", "上級"]
    lv = [Q["level"] for Q in Qs]
    if n != P["count"]:
        bad.append(f"問題数 {n} ≠ {P['count']}")
    got = [Q["a"] for Q in Qs]
    if sorted(got) != sorted(PREFS):
        bad.append(f"47都道府県が1回ずつになっていない：足りない {sorted(set(PREFS) - set(got))}・重複/不明 {sorted(x for x in set(got) if got.count(x) > 1 or x not in PREFS)}")
    if any(l not in order for l in lv) or lv != sorted(lv, key=order.index):
        bad.append("難しさの順（初級→中級→上級）になっていない")
    cap = dict(zip(PREFS, CAPITALS))
    for i, Q in enumerate(Qs, 1):
        a = Q["a"]
        if a not in PREF_YOMI:
            continue
        if Q["yomi"] != PREF_YOMI[a]:
            bad.append(f"{i}問目：読み {Q['yomi']} が一覧（{PREF_YOMI[a]}）と違う")
        try:
            geo_rings(a)
        except KeyError:
            bad.append(f"{i}問目：{a} の形が japan.geojson にない")
        for key in [k for k in (f"q{i:02d}_intro", f"q{i:02d}_ans", f"q{i:02d}_tri") if k in L]:
            vt = L[key][1]
            if re.search(r"[一-鿿]", vt):
                bad.append(f"{key}：声の文に漢字が残っている：{vt}")
            if "はいる" in vt or "にいる" in vt:
                bad.append(f"{key}：「入る」系の読みがある：{vt}")
        tri = Q.get("trivia")
        if not tri:
            bad.append(f"{i}問目：豆知識がない")
        else:
            if len(tri[0]) > 44:
                bad.append(f"{i}問目：豆知識が長い（44字以内）")
            m = re.search(r"県庁所在地は(.+?)です", tri[0])
            if m and m.group(1) != cap[a]:
                bad.append(f"{i}問目：豆知識の県庁所在地 {m.group(1)} が一覧（{cap[a]}）と違う")
        rows.append(f"| {i} | {Q['level']} | {a} | {Q['yomi']} | {Q.get('region') or REGION.get(a, '')} | {cap.get(a, '')} | {tri[0] if tri else '—'} |")
    md = [f"# 答えの確かめ（{P['id']}：{P['series']} 全{n}問）", "",
          "scripts/text_long.py check の結果。プログラムが「全47都道府県が1回ずつ・初級→中級→上級の順・形のデータがある・声の文に漢字なし・豆知識の県庁所在地が一覧と同じ」を数えた。",
          "形の出典：地球地図日本（国土地理院）の都道府県境（dataofjapan/land の japan.geojson 経由）。県庁所在地・地方は、公的な一覧（総務省の全国地方公共団体コード・慣習的な地方区分）と同じ。", "",
          "| 問 | 級 | 県名 | 読み | 地方 | 県庁所在地（一覧） | 豆知識 |", "|---|---|---|---|---|---|---|"] + rows
    md += ["", "結果：" + ("不合格 " + str(len(bad)) + " 件" if bad else "合格")]
    (Path(folder) / "answer_check.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    print("\n".join(bad) if bad else f"OK：{n}問")
    return not bad


def long_terms(P):
    """長尺の問題の「題材の語」の集まり（長尺どうしの重なりを見る。2026-12-21 事業部長：check はショートとの重なりしか見ていなかった）。"""
    out = set()
    for Q in P.get("questions", []):
        if P["kind"] == "pref_long":
            out |= set(re.findall(r"「(.+?)」", Q.get("clue", "")))
            out.add(("答", Q["a"]))
        elif P["kind"] == "ga_long":
            out.add((Q["rule"], Q.get("ji") or "".join(Q.get("chars", []))))
        elif P["kind"] == "yomi_long":
            out.add(Q["kanji"])
        elif P["kind"] == "kanji_long":
            out.add(Q.get("word"))
        elif P["kind"] == "cross_long":
            out.add(Q.get("answer"))
    return {x for x in out if x}


def check_long_overlap(folder, P):
    """ほかの長尺・超長尺（outputs/*/problem.json。日付に関係なく全部。公開日は日付では決まらない）と題材が重なっていないか。
    pref_long は旧国名など「」の語、yomi_long は漢字、kanji_long は言葉、cross_long は答えの字を見る。3語以上、または問題の1割以上が重なれば止める。"""
    if P["kind"] not in ("pref_long", "yomi_long", "kanji_long", "cross_long", "ga_long"):
        return []
    mine = long_terms(P)
    mine_t = {x for x in mine if not isinstance(x, tuple)} if P["kind"] == "pref_long" else mine
    bad = []
    for p in sorted(Path(folder).resolve().parent.glob("*/problem.json")):
        if p.parent.name == Path(folder).resolve().name:
            continue
        try:
            J = json.loads(p.read_text(encoding="utf-8"))
        except Exception:
            continue
        if J.get("kind") != P["kind"]:
            continue
        both = mine_t & (long_terms(J) if P["kind"] == "ga_long" else {x for x in long_terms(J) if not isinstance(x, tuple)})
        if len(both) >= 3 or (both and len(both) * 10 >= len(P["questions"])):
            bad.append(f"長尺 {p.parent.name} と題材が重なる（{len(both)}語：{'・'.join(sorted(both))[:60]}）")
    return bad


GA_ANIMAL = list("鹿馬鳥熊")
GA_NUM = list("一二三四五六七八九十百千万")
GA_DIR = list("東西南北")


def ga_match(Q):
    """問の規則から、当てはまる都道府県を47から数える。rule：contains／starts／ends／chars（chars の字のどれか）／suffix（県・府・都・道の別）。"""
    out = []
    for p in PREFS:
        nm = p[:-1] if p != "北海道" else "北海"
        r = Q["rule"]
        if r == "contains": ok = Q["ji"] in nm
        elif r == "starts": ok = nm.startswith(Q["ji"])
        elif r == "ends": ok = nm.endswith(Q["ji"])
        elif r == "chars": ok = any(c in nm for c in Q["chars"])
        elif r == "suffix": ok = p.endswith(Q["ji"])
        else: ok = False
        if ok: out.append(p)
    return out


def check_ga(folder, P):
    """「○がつく県、2つ言える？」：答えが47都道府県と照らして「全部」であること。2つ以上。同じ出題を2度しない。"""
    Qs, n = P["questions"], len(P["questions"])
    bad, rows = [], []
    order = ["やさしい", "ふつう", "むずかしい"]
    lv = [Q["level"] for Q in Qs]
    if n != P["count"]: bad.append(f"問題数 {n} ≠ {P['count']}")
    if lv != sorted(lv, key=order.index): bad.append("難しさの順になっていない")
    seen = set()
    L = lines_of(P)
    for i, Q in enumerate(Qs, 1):
        got = ga_match(Q)
        if set(got) != set(Q["answers"]) or len(got) != len(Q["answers"]):
            bad.append(f"{i}問目：答え {Q['answers']} が47都道府県での全部（{got}）と合わない")
        if len(got) < 2: bad.append(f"{i}問目：当てはまる県が{len(got)}つ（2つ以上）")
        key = (Q["rule"], Q.get("ji") or "".join(Q.get("chars", [])))
        if key in seen: bad.append(f"{i}問目：同じ出題が2回ある {key}")
        seen.add(key)
        if len(Q["ans_voices"]) != len(Q["answers"]): bad.append(f"{i}問目：答えの読みの数が合わない")
        for k in (f"q{i:02d}_intro", f"q{i:02d}_ans"):
            if re.search(r"[一-鿿]", L[k][1]): bad.append(f"{k}：声の文に漢字が残っている")
            if "はいる" in L[k][1]: bad.append(f"{k}：「入る」系の読みがある")
        rows.append(f"| {i} | {Q['level']} | {Q['title']} | {len(got)} | {'・'.join(got)} |")
    md = [f"# 答えの確かめ（{P['id']}：{P['series']}）", "",
          "scripts/text_long.py check の結果。各問の規則（その字がつく／始まる／終わる 等）で、47都道府県（県名の末尾の 県・府・都・道 は数えない。北海道は「北海」）を数えた全部が、答えと一致していることを確かめた。", "",
          "出典：都道府県名は総務省の都道府県コード一覧に載る47の名前（scripts/text_long.py の PREFS）。", "",
          "| 問 | 難しさ | 出題 | 数 | 47都道府県で当てはまる県（全部） |", "|---|---|---|---|---|"] + rows
    md += ["", "結果：" + ("不合格 " + str(len(bad)) + " 件" if bad else "合格")]
    (Path(folder) / "answer_check.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    print("\n".join(bad) if bad else f"OK：{n}問（ga_long）")
    return not bad


def check(folder):
    P = load(folder)
    _ov = check_long_overlap(folder, P)
    if _ov:
        print("\n".join(_ov))
        print("→ 長尺どうしの重なり。題材か問題を替える")
        return False
    if P["kind"] == "ga_long":
        return check_ga(folder, P)
    if P["kind"] == "sil_long":
        return check_sil(folder, P)
    if P["kind"] == "kanji_long":
        return check_kanji(folder, P)
    if P["kind"] == "chigau_long":
        return check_chigau(folder, P)
    if P["kind"] == "cross_long":
        return check_cross(folder, P)
    if P["kind"] == "yomi_long":
        return check_yomi(folder, P)
    Qs, n = P["questions"], len(P["questions"])
    used = used_answers(folder)
    bad, rows, reuse, new = [], [], 0, 0
    levels = [Q["level"] for Q in Qs]
    if n != P["count"]:
        bad.append(f"問題数 {n} ≠ {P['count']}")
    if levels != sorted(levels, key=lambda x: ["やさしい", "ふつう", "むずかしい"].index(x)):
        bad.append("難しさの順（やさしい→ふつう）になっていない")
    for i, Q in enumerate(Qs, 1):
        q, a = Q["q"], Q["a"]
        if q.count("□") != 1:
            bad.append(f"{i}問目：□が1つでない")
        if len(q) != len(a) or not all(qc == "□" or qc == ac for qc, ac in zip(q, a)):
            bad.append(f"{i}問目：問題と答えの字が合わない（{q}／{a}）")
        k = q.index("□")
        pool = CAPITALS if a.endswith("市") or a.endswith("区") else PREFS
        cand = [x for x in pool if len(x) == len(q) and all(qc == "□" or qc == xc for qc, xc in zip(q, x))]
        if a not in cand:
            bad.append(f"{i}問目：答え {a} が正解の一覧にない")
        if len(cand) > 1 and not Q.get("clue_resolves"):
            bad.append(f"{i}問目：当てはまる候補が{cand}。clue_resolves に、ヒントで1つに決まる理由を書く")
        reused = a in used
        if reused != (Q["origin"].startswith("reuse")):
            bad.append(f"{i}問目：origin が実際と違う（ショートで{'出した' if reused else '出していない'}答え {a}：{used.get(a, '')}）")
        reuse += reused; new += not reused
        rows.append(f"| {i} | {Q['level']} | {Q['clue']} | {q} | {a}（□＝{a[k]}） | {len(cand)}：{'・'.join(cand)} | {Q.get('clue_resolves', '候補が1つ')} | {'ショート '+ '・'.join(used[a]) if reused else '新しい問題'} |")
    if new < 11:
        bad.append(f"新しい問題 {new} 問（11問以上にする）")
    if reuse > n // 2:
        bad.append(f"ショートで使った問題 {reuse} 問（半分まで）")
    if len({Q["a"] for Q in Qs}) != n:
        bad.append("同じ答えが2問ある")
    for i, Q in enumerate(Qs, 1):   # 声に渡す文：漢字が残っていない・「入る」を使わない
        for key in (f"q{i:02d}_intro", f"q{i:02d}_ans"):
            vt = lines_of(P)[key][1]
            if re.search(r"[一-鿿]", vt):
                bad.append(f"{key}：声の文に漢字が残っている：{vt}")
            if "はいる" in vt or "にいる" in vt:
                bad.append(f"{key}：「入る」系の読みがある：{vt}")
    md = [f"# 答えの確かめ（{P['id']}：{P['series']} 全{n}問）", "",
          "プログラム（scripts/text_long.py check）が、各問の「□を1つ含む文字列」に当てはまる都道府県（または県庁所在地）を全47から数えた結果。",
          "候補が複数のときは、ヒント（clue）で1つに決まる理由を書いてある。", "",
          f"新しい問題 {new} 問・ショートで使った問題 {reuse} 問（半分まで）。", "",
          "| 問 | 難しさ | ヒント | 問題 | 答え | 当てはまる候補（全47から） | 1つに決まる理由 | 出どころ |", "|---|---|---|---|---|---|---|---|"] + rows
    md += ["", "結果：" + ("不合格 " + str(len(bad)) + " 件" if bad else "合格（答えは全問で1つに決まる）")]
    (Path(folder) / "answer_check.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    print("\n".join(bad) if bad else f"OK：{n}問（新しい {new}・ショート {reuse}）")
    return not bad


# ---------- 声 ----------
def make_voices(P):
    L = lines_of(P)
    V = {}
    for key, line in L.items():
        w, dur = T.voice("tlong", key, line[1])
        V[key] = (w, dur, line)
    return V


# ---------- 動画 ----------
class Seq:
    """画面の列。1コマずつすぐ JPEG にして置く（超長尺は25分＝千数百コマで、メモリに溜めると足りないため。2026-12-14）。
    添字で読むと (画像, 秒) を返す。同じ画像を続けて足したときは同じファイルを使う。"""

    def __init__(self, tmp):
        self.tmp, self.items, self._last = Path(tmp), [], None

    def append(self, item):
        im, dt = item
        if self._last is None or self._last[0] is not im:
            p = self.tmp / f"{len(self.items):04d}.jpg"
            im.save(p, quality=92)
            self._last = (im, p)
        self.items.append((self._last[1], dt))

    def __len__(self):
        return len(self.items)

    def __getitem__(self, k):
        p, dt = self.items[k]
        return Image.open(p).convert("RGB"), dt


def build(folder):
    folder = Path(folder).resolve()
    if not check(folder):
        sys.exit("check が不合格。直してから作る")
    P = load(folder)
    Qs, n, think = P["questions"], len(P["questions"]), P.get("think", 15)
    V = make_voices(P)
    tmp = WORK / f"_{P['id']}"
    tmp.mkdir(parents=True, exist_ok=True)
    for p in tmp.iterdir():
        p.unlink()
    seq, voices, chapters = Seq(tmp), [], []
    ev = {"start": [0.0], "solve_end": [], "pon": [], "think": []}
    t = 0.0

    def say(key, at):
        w, dur, line = V[key]
        voices.append((w, at + 0.3, key, line))
        return dur

    cta_qs = [min(q, n) for q in P.get("cta_after_qs", [C.AFTER_Q])]    # 登録の呼びかけを入れる問（その問の答えのあと）。超長尺は約10分ごと（例：20・40）
    cta_after, cta_at = cta_qs[0], []

    def add_cta():
        """登録の呼びかけ（2026-12-13 CEO決定）：5問目の答えのあと。その回の背景＋こよみ先生＋字幕（吹き出し）だけ。ほかに大きな文字は出さない。"""
        nonlocal t
        d = say("cta", t)
        ln = max(C.LONG_MIN, 0.3 + d + 0.7)
        cta_at.append((round(t, 2), round(ln, 2)))
        (s1, s2), sw = C.long_subs(), 0.3 + d * C.long_split()      # 字幕は1文ずつ（言葉の途中で改行しない）
        for k in range(int(round(ln * 10))):
            seq.append((card_frame([], "smile", s1 if k / 10 < sw else s2, k / 10), 0.1))
        t += int(round(ln * 10)) / 10

    # オープニング（5秒以内に1問目を予告）
    d = say("open", 0.0)
    o_len = d + 0.3 + 0.6
    op = P["opening"]
    for k in range(int(o_len * 10)):
        tt = k / 10
        seq.append((card_frame([(op["title"], 200, TH["accent"]), (op["count"], 140, TH["ink"]), (op["sub"], 72, TH["accent2"])], "smile", V["open"][2][0], tt), 0.1))
    t += int(o_len * 10) / 10
    chapters.append((0.0, "オープニング"))
    for i, Q in enumerate(Qs, 1):
        if (i - 1) in cta_qs and i >= 2:   # 5問目（超長尺は20・40問目）の答えのあと（ひと言のカードより前）に登録の呼びかけ
            add_cta()
        key = f"break{i:02d}"
        if key in V:                       # ひと言のカード（例：ここからは ふつう）
            d = say(key, t)
            ln = d + 0.3 + 0.7
            br = P["breaks"][str(i)]
            ev.setdefault("break_at", []).append((t, ln))
            seq.append((card_frame([(br["title"], 150, TH["accent"]), (br["sub"], 72, TH["accent2"])], "wink", V[key][2][0], 0, with_snow=False), ln)); t += ln
        t0 = t
        frame = {"kanji_long": kanji_frame, "chigau_long": chigau_frame, "cross_long": cross_frame, "yomi_long": yomi_frame, "sil_long": sil_frame, "ga_long": ga_frame}.get(P["kind"], question_frame)
        think = Q.get("think", P.get("think", 15))
        chapters.append((t0, f"{i}問目" if P["kind"] == "sil_long" else f"{i}問目（{Q.get('kanji') or Q.get('title') or Q.get('clue') or Q.get('word') or (Q['across'] + '・' + Q['down'] if 'across' in Q else (Q['pic']['what'] if 'pic' in Q else Q['main'] + 'の中の1字'))}）"))
        ev["start"].append(t0)
        d = say(f"q{i:02d}_intro", t)
        ln = d + 0.3 + 0.5
        ev.setdefault("intro_win", []).append((t, t + ln))
        seq.append((frame(i, n, Q, 0, None, V[f"q{i:02d}_intro"][2][0], "normal", rule=(i == 1), think=think), ln)); t += ln
        ev["think"].append((t, t + think))
        for r in range(think, 0, -1):
            seq.append((frame(i, n, Q, 0, r, None, "think" if r < think - 3 else "smile", think=think), 1.0)); t += 1.0
        ev["solve_end"].append(t)
        if P["kind"] == "kanji_long":          # 答え：違う字を1つずつ（赤丸・ポン・声）
            for k in range(1, 3):
                ev["pon"].append(t + 0.2)
                d = say(f"q{i:02d}_ans{k}", t + 0.3)
                ln = 0.3 + d + 0.25 + (0.9 if k == 2 else 0.1)
                seq.append((kanji_frame(i, n, Q, k, None, V[f"q{i:02d}_ans{k}"][2][0], "yay" if k == 2 else "smile", think=think), ln)); t += ln
            continue
        if P["kind"] in ("yomi_long", "sil_long"):        # 答え：読み（県名）を出して声で読む→一言の豆知識（あれば）
            ev["pon"].append(t + 0.3)
            d = say(f"q{i:02d}_ans", t + 0.4)
            ln = 0.4 + d + (0.4 if f"q{i:02d}_tri" in V else 1.0)
            seq.append((frame(i, n, Q, 1, None, V[f"q{i:02d}_ans"][2][0], "yay", think=think), ln)); t += ln
            if f"q{i:02d}_tri" in V:
                d = say(f"q{i:02d}_tri", t)
                ln = 0.3 + d + 0.8
                seq.append((frame(i, n, Q, 2, None, V[f"q{i:02d}_tri"][2][0], "smile", think=think), ln)); t += ln
            ev.setdefault("answer_end", []).append(t)       # 答え→豆知識が終わる時刻（scripts/transcribe_answers.py が動画の音を切り出す）
            continue
        ev["pon"].append(t + 0.35)
        d = say(f"q{i:02d}_ans", t + 0.4)
        ln = 0.4 + d + 0.3 + 1.3
        if P["kind"] == "cross_long":       # 2026-12-04：答えでパネルを左へスライド（0.4秒）してから、右に横・縦の言葉
            for k in range(1, 5):
                seq.append((cross_frame(i, n, Q, 1, None, None, "smile", think=think, slide=k / 5), 0.1)); t += 0.1; ln -= 0.1
        seq.append((frame(i, n, Q, 1, None, V[f"q{i:02d}_ans"][2][0], "yay", think=think), ln)); t += ln
        if P["kind"] == "cross_long":
            ev.setdefault("answer_end", []).append(t)       # 声の確かめ（scripts/transcribe_answers.py）が答えの区間を切り出す
    if n in cta_qs:                        # 問が5問以下の回は、最後の答えのあと
        add_cta()
    # エンディング（汎用の案内）
    ev["end_at"] = t
    ENDING_AT[0] = t
    e0, at = t, t
    texts = []
    for j in range(len(ending_lines(P))):
        d = say(f"end{j + 1}", at)
        texts.append((at, at + 0.3 + d + 0.3, V[f"end{j + 1}"][2][0]))
        at += 0.3 + d + 0.7
    # 最後の20秒は終了画面の標準（scripts/endscreen_template.py・knowledge/endscreen.md。2026-11-30 CEO）。
    # 2026-12-01 CEO：「おつかれさまでした」の画面はなくし、最後の答えのあと、すぐ終了画面。エンディングの声は終了画面の上で流す（20秒以内）
    if at - e0 + 0.5 > ES.DURATION:
        raise SystemExit(f"エンディングの声が {at - e0:.1f} 秒（終了画面の20秒に収まらない）。problem.json の ending.lines を短くする")
    e_len = ES.DURATION
    en = P["ending"]
    e_n, es_k, es_im = int(e_len * 10), 0, {}
    for k in range(e_n):
        tt = k / 10
        cur = next((s for a, b, s in texts if a + 0.0 <= e0 + tt < b), None)
        if k >= es_k:          # 終了画面：季節の背景＋字幕は subtitle_zone の中だけ（枠と丸の中・こよみ先生の絵は出さない）
            if cur not in es_im:
                es_im[cur] = ES.frame(theme=TH, subtitle=cur)
            seq.append((es_im[cur], 0.1))
            continue
        seq.append((card_frame([(en["title"], 150, TH["accent"]), (en["sub"], 80, TH["ink"]), (en["note"], 64, TH["accent2"])], "smile", cur, tt), 0.1))
    t += int(e_len * 10) / 10
    total = t
    ce = P.get("chapter_every")      # 超長尺：チャプターを ce 問ごとにまとめる（第1問〜第10問、…）。最初は0:00から（オープニングは10秒未満なので同じ行に入れる）
    if ce:
        starts = [c for c in chapters if c[1] != "オープニング"]
        chapters = [(0.0, f"オープニング・第1問〜第{min(ce, n)}問")] + [(starts[k][0], f"第{k + 1}問〜第{min(k + ce, n)}問") for k in range(ce, n, ce)]
    lst = [f"file '{p}'\nduration {dt:.4f}\n" for p, dt in seq.items]
    (tmp / "list.txt").write_text("".join(lst) + f"file '{seq.items[-1][0]}'\n", encoding="utf-8")
    mix_audio(voices, ev, total, tmp / "mix.wav")
    T.readings_check("tlong", voices, folder)
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-f", "concat", "-safe", "0", "-i", str(tmp / "list.txt"), "-i", str(tmp / "mix.wav"),
                    "-map", "0:v", "-map", "1:a", "-vf", f"fps={FPS},format=yuv420p", "-c:v", "libx264", "-preset", "fast", "-crf", "20",
                    "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-t", f"{total:.2f}", "-movflags", "+faststart", str(folder / "video.mp4")], check=True)
    # 一覧画像：0:00・オープニング・1問目（問題・答え）・エンディング
    k0 = int(o_len * 10)      # 1問目の問題の絵の位置
    t1 = Qs[0].get("think", P.get("think", 15))
    a1 = k0 + 1 + t1 + (1 if P["kind"] == "kanji_long" else 0)      # 1問目の答え（漢字は2つ目まで見せた絵）
    shots = [seq[0][0], seq[k0 // 2][0], seq[k0][0], seq[k0 + 1 + t1 // 2][0], seq[a1][0], seq[-30][0]]
    S = Image.new("RGB", (3 * 640, 2 * 360))
    for k, im in enumerate(shots):
        S.paste(im.resize((640, 360)), ((k % 3) * 640, (k // 3) * 360))
    S.save(folder / "frames.jpg", quality=85)
    for p in tmp.iterdir():
        p.unlink()
    tmp.rmdir()
    write_description(P, folder, chapters, total)
    make_thumbnail(P, folder)
    tl = {"total_sec": round(total, 1), "chapters": [[round(a, 1), b] for a, b in chapters],
          "ending_style": "2026-12-01", "ending_start": round(ENDING_AT[0], 2),   # おつかれさまの画面なし・最後の答えのあとすぐ終了画面（preflight が確かめる）
          "cta_at": cta_at[0][0], "cta_sec": cta_at[0][1], "cta_after_q": cta_after, "cta_style": C.STYLE}   # 登録の呼びかけ（preflight が確かめる。2026-12-13）
    if len(cta_at) > 1 or P.get("cta_after_qs"):     # 超長尺：約10分ごとの呼びかけ（時刻の一覧）
        tl["cta_ats"] = [[a, b] for a, b in cta_at]; tl["cta_after_qs"] = cta_qs
    if P.get("header_style"):
        tl["header_style"] = P["header_style"]
    tl["answer_at"] = [round(x, 2) for x in ev["solve_end"]]      # 各問の答えが始まる時刻（声の確かめで動画の音を切り出すため）
    if ev.get("intro_win"):         # 声の確かめ用の区間（scripts/transcribe_answers.py）
        tl["intro_win"] = [[round(a, 2), round(b, 2)] for a, b in ev["intro_win"]]
        tl["break_at"] = [[round(a, 2), round(b, 2)] for a, b in ev.get("break_at", [])]
        tl["open_sec"] = round(o_len, 2)
    if ev.get("answer_end"):
        tl["answer_end"] = [round(x, 2) for x in ev["answer_end"]]
    if P["kind"] == "cross_long":       # 出題中のパネルの中心（preflight が画面の中心か確かめる。2026-12-04）
        tl["cross_panel"] = sorted({(x["q"], tuple(x["center"])) for x in CROSS_LOG})
    (folder / "timeline.json").write_text(json.dumps(tl, ensure_ascii=False, indent=1), encoding="utf-8")
    return round(total, 1)


def mmss(s):
    s = int(s)
    return f"{s // 60}:{s % 60:02d}"


def write_description(P, folder, chapters, total):
    D = P["description"]
    # チャプター：「オープニング」は10秒未満なので出さない（YouTube は10秒未満のチャプターがあると目次を出さない）。最初の行は 0:00 の「1問目」にする。
    chs = [(a, b) for a, b in chapters if b != "オープニング"] + [(ENDING_AT[0], "エンディング")]
    chs[0] = (0.0, chs[0][1])
    short = [(b, round(nxt - a, 1)) for (a, b), (nxt, _) in zip(chs, chs[1:] + [(total, "")]) if nxt - a < 10]
    if short:
        sys.exit(f"10秒未満のチャプターがある（YouTube で目次が出ない）：{short}")
    body = D["body"].rstrip() + "\n\n【目次】\n" + "\n".join(f"{mmss(a)} {b}" for a, b in chs)
    desc = f"""# {P['id']} YouTube 投稿用メタデータ（文字の脳トレ 長尺）

- 作り方：python3 scripts/text_long.py build {Path(folder).name}（定義は problem.json）。長さ {mmss(total)}（{total:.0f}秒）。
- タイトル {len(D['title'])}文字。説明欄とタグに「レクリエーション」「デイサービス」。効果の約束はしていない（「認知症予防」はタイトルとサムネだけ）。カテゴリは教育。再生リストは「文字の脳トレ｜毎日1分」（フォルダ名の _tlong_NNN／_xlong_<種類>_NNN で自動。scripts/youtube_playlists.py）。
- サムネ：thumbnail.jpg。{'新しい標準（上の帯＋カード＋下の段。型 ' + str(P['thumbnail'].get('type', '-')) + '。帯の色・フックは problem.json の thumbnail）。答え（読み・違う字）は載せていない。' if 'hook' in P['thumbnail'] else '左右とも同じ絵（問題の画面を2枚並べた）。thumb_same_check 合格。'}
- 終了画面（2026-12-13 の形）：最後の20秒。左＝動画（視聴者に最適）・右＝再生リスト「間違い探し｜毎日の脳トレ」・中央に登録の丸（輪の中心 960,752）。「おつかれさまでした」の画面なし（エンディングの声は終了画面の上で流す。公開の時刻は言わない）。

## タイトル
```
{D['title']}
```
{('' if not D.get('title_alt') else chr(10) + '## タイトル（別案）' + chr(10) + '```' + chr(10) + D['title_alt'] + chr(10) + '```' + chr(10))}
## 説明欄
```
{body}
```

## タグ
```
{', '.join(D['tags'])}
```
"""
    (Path(folder) / "description.md").write_text(desc, encoding="utf-8")


ENDING_AT = [0.0]


# ===== サムネの新しい標準（2026-11-30 CEO。knowledge/episode-checklist.md【最新・サムネの標準】・見本 outputs/prototypes/thumb_big_2026-11-30/v6_pref・v6_sil）=====
# 左右に並べない。白いカードに少し難しい1問を大きく。上の帯・下の段は thumb_band の std_finish（間違い探しと同じ）。
# problem.json の thumbnail に "hook": [赤の語, 残り]・"band": "yellow"／"black" を書くと新しい標準で作る（"std_q" で問を選べる。無ければ「ふつう」の最初の問）。
STD_BOTTOM = {"pref_long": "都道府県クイズ", "sil_long": "シルエットクイズ", "kanji_long": "漢字間違いさがし", "chigau_long": "ちがうのどーれだ",
              "cross_long": "ひらがな十字", "mushi_long": "虫めがねクイズ", "yomi_long": "漢字の読み方"}
CARD = (150, 194, 1130, 558)          # 白いカード（1280×720 の画素）
INK, MUTED, BOXRED = (30, 40, 60), (60, 70, 90), (200, 30, 40)


def fB(size):
    import thumb_band as TB
    from PIL import ImageFont
    return ImageFont.truetype(TB.F, size)


def std_base(card=True):
    """背景（うすい水色に雪）と白いカード。見本 v6_pref と同じ。card=False でカードなし。"""
    im = Image.new("RGB", (1280, 720), (236, 242, 248)); d = ImageDraw.Draw(im)
    rnd = random.Random(3)
    for _ in range(120):
        x, y = rnd.randint(0, 1280), rnd.randint(172, 720); r = rnd.randint(2, 5)
        d.ellipse((x - r, y - r, x + r, y + r), fill=(255, 255, 255))
    if card:
        x0, y0, x1, y1 = CARD
        d.rounded_rectangle((x0 + 8, y0 + 10, x1 + 8, y1 + 10), radius=36, fill=(190, 200, 215))
        d.rounded_rectangle(CARD, radius=36, fill=(255, 255, 255), outline=(120, 140, 170), width=5)
    return im, d


def std_pick(P):
    Th = P["thumbnail"]
    if Th.get("std_q"):
        return Th["std_q"], P["questions"][Th["std_q"] - 1]
    for i, Q in enumerate(P["questions"], 1):
        if Q.get("level") == "ふつう" and "pic" not in Q:
            return i, Q
    raise SystemExit("サムネの問が選べません（problem.json の thumbnail.std_q で選ぶ）")


def boxes_row(d, n, box, kanji, cx, cy, size, gap):
    """□を n 個と字 kanji（県など）を、中心 (cx, cy) に横に並べる。"""
    ft = fB(size); kb = d.textbbox((0, 0), kanji, font=ft); kw = kb[2] - kb[0]
    total = box * n + gap * n + kw; x = cx - total / 2
    for _ in range(n):
        d.rounded_rectangle((x, cy - box / 2, x + box, cy + box / 2), radius=16, outline=BOXRED, width=11); x += box + gap
    d.text((x - kb[0], cy - (kb[3] - kb[1]) / 2 - kb[1]), kanji, font=ft, fill=INK)


def card_pref(d, im, P, Q):
    """ヒント＋□□県（県の名前は全部かくす。見本 v6_pref）。"""
    x0, y0, x1, y1 = CARD
    a = Q["a"]; suf = a[-1]
    if suf not in "県府都道" or a[-1] == "市" or a[-1] == "区":
        raise SystemExit(f"都道府県の答えでない問（{a}）。thumbnail.std_q で県の問を選ぶ")
    name = a[:-1] if a != "北海道" else "北海"
    suf = a[len(name):]
    hint = "ヒント：" + Q["clue"]
    s = 48
    while d.textlength(hint, font=fB(s)) > (x1 - x0) - 80: s -= 2
    d.text(((x0 + x1) / 2, y0 + 58), hint, font=fB(s), fill=MUTED, anchor="mm")
    boxes_row(d, len(name), 170 if len(name) <= 2 else 140, suf, (x0 + x1) / 2, (y0 + 85 + y1 - 18) / 2 + 4, 170 if len(name) <= 2 else 140, 26)
    return {"answer_hidden": True}


def card_kanji(d, im, P, Q):
    """漢字の間違い探しのサムネ：正しい言葉を4つ並べた、間違いの一切ない絵（サムネ専用）。
    2026-11-30 CEO：どれが違う系のサムネは、すべて一致したものを作る。？の枠でかくしたり、動画の問題をそのまま載せたりしない。"""
    x0, y0, x1, y1 = CARD
    w = Q["word"]
    size = 118
    cols = [(x0 + x1) / 2 - 235, (x0 + x1) / 2 + 235]; rows = [y0 + 105, y0 + 250]
    for k in range(4):
        d.text((cols[k % 2], rows[k // 2]), w, font=fB(size), fill=INK, anchor="mm")
    return {"word": w, "all_same": True, "answer_hidden": True}


def card_chigau(d, im, P, Q):
    """ちがうのどーれだのサムネ：同じ字だけを散らした、間違いの一切ない絵（サムネ専用。置き方も動画の問題と変える。2026-11-30 CEO）。"""
    x0, y0, x1, y1 = CARD
    sc = 1.6                       # 動画の画面（2倍）より字を大きく見せる
    cw, chh = int((x1 - x0) * sc), int((y1 - y0) * sc)
    sub = Image.new("RGB", (cw, chh), (255, 255, 255))
    Qt = dict(Q, n=min(Q["n"], 6), size=[int(v * 1.0) for v in Q["size"]], tilt=Q.get("tilt", 12))
    for k in range(200):
        try:
            lay = scatter(dict(Qt, seed=Qt["seed"] + 7919 + 100 * k), area=(50, 30, cw - 50, chh - 30), canvas=(cw, chh)); break   # 動画の問題と別の置き方
        except SystemExit:
            continue
    else:
        raise SystemExit("サムネの字が置ききれない")
    for ch, cx, cy, sz, ang in lay:
        g = glyph(Q["main"], sz, ang, Q["weight"])   # 違う字も同じ字で描く（間違いの一切ない絵）
        sub.paste(g, (int(cx - g.width / 2), int(cy - g.height / 2)), g)
    sub = sub.resize(((x1 - x0) - 20, (y1 - y0) - 20), Image.LANCZOS)
    im.paste(sub, (x0 + 10, y0 + 10))
    return {"main": Q["main"], "all_same": True, "answer_hidden": True}


def card_cross(d, im, P, Q):
    """ひらがな十字の1問（真ん中は□。答えは入れない）。2026-11-30 CEO：「よこ」「たて」の文字はなくし、十字を画面の中央に大きく。
    thumbnail.cross_style："card"＝白いカードの中でいっぱいに／"big"＝カードなしで帯と下の段のあいだいっぱいに（既定 "big"＝2026-11-30 CEO 決定）。"""
    style = P["thumbnail"].get("cross_style", "big")   # 2026-11-30 CEO：案2（カードなし・最大）を標準に
    x0, y0, x1, y1 = CARD
    if style == "big":
        bg, _ = std_base(card=False)
        im.paste(bg.crop((0, 172, 1280, 720)), (0, 172))
        top, bot = 182, 566            # 上の帯（172）と下の段（574〜）のあいだ
    else:
        top, bot = y0 + 10, y1 - 10
    ac, dn, ia, id_ = cross_shape(Q)       # 2026-12-04：横3〜6字・縦2〜3字の形（交わるマスが□）
    cs = int(min((bot - top) / len(dn), 1180 / len(ac)))
    cells, (bx0, by0, bx1, by1) = cross_geom(Q, cs)
    cx, cy = 640 - (bx0 + bx1) / 2, (top + bot) / 2 - (by0 + by1) / 2
    fs = int(cs * 0.8)
    for dx, dy, ch in cells:
        x, y = cx + dx, cy + dy
        d.rounded_rectangle((x - cs / 2 + 4, y - cs / 2 + 4, x + cs / 2 - 4, y + cs / 2 - 4), 18, fill=(255, 255, 255), outline=(120, 140, 170), width=5)
        if ch == "□":
            r = cs * 0.36
            d.rounded_rectangle((x - r, y - r, x + r, y + r), 12, outline=BOXRED, width=10)
        else:
            d.text((x, y), ch, font=fB(fs), fill=INK, anchor="mm")
    return {"answer_hidden": True, "cross_style": style}


def card_sil(d, im, P, Q):
    """シルエット：左に県の形・右に□□県（見本 v6_sil）。県の形は japan.geojson から。無ければ作らない。"""
    g = [p for p in (Path(__file__).parent / "japan.geojson", Path(__file__).parent.parent / "outputs/prototypes/thumb_big_2026-11-30/japan.geojson") if p.exists()]
    if not g:
        raise SystemExit("japan.geojson が無いので、シルエットのサムネは作りません（報告する）")
    import math
    gj = json.loads(g[0].read_text(encoding="utf-8"))
    a = Q["a"]; feat = [x for x in gj["features"] if x["properties"].get("nam_ja") == a][0]
    polys = feat["geometry"]["coordinates"] if feat["geometry"]["type"] == "MultiPolygon" else [feat["geometry"]["coordinates"]]
    def area(r): return abs(sum(r[i][0] * r[i - 1][1] - r[i - 1][0] * r[i][1] for i in range(len(r)))) / 2
    rings = [p[0] for p in polys]; mx = max(area(r) for r in rings); rings = [r for r in rings if area(r) > mx * 0.002]
    lat0 = sum(p[1] for r in rings for p in r) / sum(len(r) for r in rings); k = math.cos(math.radians(lat0))
    pts = [(p[0] * k, -p[1]) for r in rings for p in r]
    minx = min(p[0] for p in pts); maxx = max(p[0] for p in pts); miny = min(p[1] for p in pts); maxy = max(p[1] for p in pts)
    x0, y0, x1, y1 = CARD
    bw, bh = 420, (y1 - y0) - 40; sc = min(bw / (maxx - minx), bh / (maxy - miny))
    ox = x0 + 50 + (bw - (maxx - minx) * sc) / 2; oy = y0 + (y1 - y0 - (maxy - miny) * sc) / 2
    for r in rings:
        d.polygon([(ox + (p[0] * k - minx) * sc, oy + (-p[1] - miny) * sc) for p in r], fill=(40, 55, 85))
    name = a[:-1]
    boxes_row(d, len(name), 130, a[-1], x1 - 55 - (130 * len(name) + 16 * len(name) + 140) / 2, (y0 + y1) / 2, 140, 16)
    return {"answer_hidden": True}


def card_yomi(d, im, P, Q):
    """漢字の読み方クイズ（型A）：白いカードに漢字を大きく1つ。読みは載せない（2026-12-15 CEO）。"""
    x0, y0, x1, y1 = CARD
    k = Q["kanji"]
    sz = min(300, int(900 / len(k)))
    d.text(((x0 + x1) / 2, (y0 + y1) / 2 + 8), k, font=fB(sz), fill=INK, anchor="mm")
    return {"answer_hidden": True, "thumb_type": "A", "kanji": k}


def thumbnail_B(P, folder, out=None):
    """型B（2026-12-15 CEO）：上「全部読めたら凄い！全50問」・真ん中に題材名を大きく・下「初級〜上級 あなたは何問読める？」。読みは載せない。"""
    import thumb_band as TB
    from PIL import ImageFont
    Th = P["thumbnail"]
    im, d = std_base(card=False)
    topic = Th["topic"]
    sz = min(250, int(1160 / len(topic)))
    d.text((640, 172 + (574 - 172) // 2 - 8), topic, font=fB(sz), fill=INK, anchor="mm", stroke_width=0)
    bt = Th.get("bottom_B", "初級〜上級 あなたは何問読める？")
    rec = {"size": [1280, 720], "std": "2026-11-30", "kind": "quiz", "band": Th.get("band", "black"), "hook": list(Th["hook_B"]), "bottom_text": bt,
           "bottom_max": len(bt), "answer_hidden": True, "puzzle_kind": P["kind"], "thumb_type": "B"}
    rec.update(TB.std_band(d, rec["band"], tuple(Th["hook_B"])))
    s_ = 84
    while d.textlength(bt, font=fB(s_)) > 1180:
        s_ -= 2
    ft = fB(s_)
    gb = d.textbbox((0, 0), bt, font=ft)
    x = (1280 - (gb[2] - gb[0])) / 2 - gb[0]; y = TB.STD_BOTTOM_BASE - gb[3]
    d.text((x, y), bt, font=ft, fill=(255, 255, 255), stroke_width=9, stroke_fill=(0, 0, 0))
    rec["bottom_box"] = [int(v) for v in d.textbbox((x, y), bt, font=ft, stroke_width=9)]
    rec["boxes"] = rec["top_boxes"] + [rec["bottom_box"]]
    out = Path(out or Path(folder) / "thumbnail.jpg")
    im.save(out, quality=95, subsampling=0)
    Path(str(out) + ".text.json").write_text(json.dumps(rec, ensure_ascii=False))
    import thumb_badge_check as Tb
    ok, n_, why = Tb.check(out)
    print(f"サムネ（型B・{rec['band']}）：{'合格' if ok else '不合格'} {out}")
    if not ok:
        sys.exit("サムネが確認に通りません：" + "／".join(why))
    return rec


STD_CARDS = {"yomi_long": card_yomi, "pref_long": card_pref, "kanji_long": card_kanji, "chigau_long": card_chigau, "cross_long": card_cross, "sil_long": card_sil}


def std_thumbnail(P, folder, card=None, out=None):
    """新しい標準の文字クイズのサムネを <回>/thumbnail.jpg に作り、確かめる。card＝カードを描く関数（省くと kind ごと）。"""
    import thumb_band as TB
    Th = P["thumbnail"]
    kind = P["kind"]
    if kind == "yomi_long" and Th.get("type", "A") == "B":     # 型A／Bの切り替え（problem.json の thumbnail.type）
        return thumbnail_B(P, folder, out)
    card = card or STD_CARDS.get(kind)
    if card is None:
        raise SystemExit(f"新しい標準のサムネが無い種類（{kind}）")
    bottom = Th.get("bottom_std") or STD_BOTTOM[kind]
    im, d = std_base()
    if kind == "mushi_long":
        qi, Q = Th["q"], P["questions"][Th["q"] - 1]
    else:
        qi, Q = std_pick(P)
    extra = card(d, im, P, Q) or {}
    extra.update({"q": qi, "puzzle_kind": kind})
    out = Path(out or Path(folder) / "thumbnail.jpg")
    rec = TB.std_finish(im, out, "quiz", Th.get("band", "yellow"), tuple(Th["hook"]), bottom, extra)
    import thumb_badge_check as Tb
    ok, n, why = Tb.check(out)
    print(f"サムネ（新しい標準・{rec['band']}・{''.join(rec['hook'])}・{bottom}・第{qi}問）：{'合格' if ok else '不合格'} {out}")
    if not ok:
        sys.exit("サムネが確認に通りません：" + "／".join(why))
    return rec


def make_thumbnail(P, folder):
    if P["kind"] == "ga_long":      # 新しい型（12/21 の文字クイズ長尺のサムネ）：scripts/thumb_text_long.py（A案を thumbnail.jpg に）
        import thumb_text_long as TTL
        TTL.make(dict(P["thumbnail"], kind="ga"), str(Path(folder) / "thumbnail.jpg"))
        print("サムネ（ga・A案）：", Path(folder) / "thumbnail.jpg")
        return
    """サムネ（thumbnail-title.md の標準：黒帯。左右とも同じ絵）。thumb_band.make を使い、絵だけ問題の画面に差し替える。1枚でよい。
    2026-11-30：problem.json の thumbnail に "hook" があれば新しい標準（std_thumbnail）。"""
    import thumb_band as TB
    Th = P["thumbnail"]
    if "hook" in Th:
        std_thumbnail(P, folder)
        return
    Q = P["questions"][Th["q"] - 1]
    pw, ph, top = 636, 720 - 170, 170
    sc = 2
    im = Image.new("RGB", (pw * sc, ph * sc), TH["bg"])
    d = ImageDraw.Draw(im)
    if P["kind"] == "kanji_long":       # 漢字の間違い探し：言葉を3列×3行に並べた台紙（違いゼロ）
        w = Q["word"]
        d.rounded_rectangle((120, 30, pw * sc - 120, 650), 60, fill=TH["panel"], outline=TH["edge"], width=8)
        for r in range(3):
            for c in range(3):
                tc(d, (pw * sc // 2 + (c - 1) * 310, 30 + 100 + r * 200 + 10), w[c], 170, TH["ink"])
        pic = im.resize((pw, ph), Image.LANCZOS)
        TB_make(pic, P, folder)
        return
    if P["kind"] == "chigau_long":     # 字がたくさん散らばる台紙（左右とも同じ絵）
        d.rounded_rectangle((40, 30, pw * sc - 40, 660), 60, fill=TH["panel"], outline=TH["edge"], width=8)
        Qt = dict(Q, odd=Q["main"], n=Th.get("n", 6), size=Th.get("size", [210, 260]), seed=Th.get("seed", 5), odd_i=Th.get("odd_i", 2), tilt=Th.get("tilt", 12))
        for k in range(200):
            try:
                lay = scatter(dict(Qt, seed=Qt["seed"] + 100 * k), area=(90, 60, pw * sc - 90, 640), canvas=(pw * sc, ph * sc)); break
            except SystemExit:
                continue
        for ch, cx, cy, sz, ang in lay:
            g = glyph(ch, sz, ang, Q["weight"])
            im.paste(g, (int(cx - g.width / 2), int(cy - g.height / 2)), g)
        pic = im.resize((pw, ph), Image.LANCZOS)
        TB_make(pic, P, folder)
        return
    if P["kind"] == "cross_long":      # 十字の5マス（答えは入れない・左右とも同じ絵）
        d.rounded_rectangle((40, 30, pw * sc - 40, 660), 60, fill=TH["panel"], outline=TH["edge"], width=8)
        cs, cx, cy = 200, pw * sc // 2, 345
        for dx, dy, ch in [(-1, 0, Q["across"][0]), (1, 0, Q["across"][2]), (0, -1, Q["down"][0]), (0, 1, Q["down"][2]), (0, 0, "□")]:
            x, y = cx + dx * cs, cy + dy * cs
            d.rounded_rectangle((x - cs // 2 + 8, y - cs // 2 + 8, x + cs // 2 - 8, y + cs // 2 - 8), 26, fill=(255, 255, 255), outline=TH["edge"], width=6)
            if ch == "□":
                d.rounded_rectangle((x - 62, y - 62, x + 62, y + 62), 14, outline=TH["alert"], width=12)
            else:
                tc(d, (x, y), ch, 150, TH["ink"])
        pic = im.resize((pw, ph), Image.LANCZOS)
        TB_make(pic, P, folder)
        return
    clue = Q["clue"]
    tc(d, (pw * sc // 2, 120), clue, fit(d, clue, 120, pw * sc - 80), TH["ink"])
    d.rounded_rectangle((50, 215, pw * sc - 50, 655), 60, fill=TH["panel"], outline=TH["edge"], width=8)
    q = Q["q"]
    step = min(330, (pw * sc - 200) // len(q))
    size = min(300, step - 40)
    x = pw * sc // 2 - (len(q) * step) // 2 + step // 2
    cy = (215 + 655) // 2
    for k, ch in enumerate(q):
        cx = x + k * step
        if ch == "□":
            hb = size // 2 + 4
            d.rounded_rectangle((cx - hb, cy - hb, cx + hb, cy + hb), 30, outline=TH["alert"], width=18)
        else:
            tc(d, (cx, cy), ch, size, TH["ink"])
    pic = im.resize((pw, ph), Image.LANCZOS)
    TB_make(pic, P, folder)


def TB_make(pic, P, folder):
    import thumb_band as TB
    Th = P["thumbnail"]
    top = 170
    TB.pics = lambda ep, qn, sat=1.15: (pic, pic, top)        # 左右とも同じ絵（違いゼロ）
    out = Path(folder) / "ab"
    out.mkdir(exist_ok=True)
    # 2026-11-29：下の段は中央ぞろえ・幅は画面の半分以下（型1と同じ置き方。右下の角＝動画の長さの表示に文字を置かない）
    TB.make(out / "thumb_A.jpg", Path(folder), 1, TB.K, (Th["emph"], Th["rest"]), tuple(Th["bottom"]),
            bottom_center=TB.bottom_size("".join(Th["bottom"]))[0])
    import shutil
    shutil.copy(out / "thumb_A.jpg", Path(folder) / "thumbnail.jpg")
    import thumb_same_check as Tc, thumb_badge_check as Tb   # 2026-11-24 左右が同じ絵・2026-11-28 右下の角に文字なし（CEO決定）
    for f_ in (out / "thumb_A.jpg", Path(folder) / "thumbnail.jpg"):
        ok1, d = Tc.check(f_); ok2, n, why = Tb.check(f_)
        print(f"サムネの確認：左右{'合格' if ok1 else '不合格'}（差={d}）・右下の角{'合格' if ok2 else '不合格'}（文字の画素={n}） {f_}")
        if not (ok1 and ok2):
            sys.exit("サムネが確認に通りません：" + "／".join(why or ["左右がちがう"]))


if __name__ == "__main__":
    cmd, folder = sys.argv[1], sys.argv[2]
    if cmd == "check":
        sys.exit(0 if check(folder) else 1)
    elif cmd == "voices":
        P = load(folder); V = make_voices(P)
        print(len(V), "行の声（", ", ".join(str(Path(v[0]).parent) for v in list(V.values())[:1]), "）")
    elif cmd == "register":
        if not check(folder):
            sys.exit("check が不合格。記録しない")
        register(folder)
    elif cmd == "thumb":
        make_thumbnail(load(folder), folder)
    elif cmd == "build":
        print("長さ", build(folder), "秒")
