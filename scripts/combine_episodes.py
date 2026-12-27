"""在庫の間違い探し2回分（5問×2）を、1本の長尺（全10問・約20分）にまとめる（2026-11-26 CEO決定）。画像APIは使わない。

使い方:
  python3 scripts/combine_episodes.py <新しいフォルダ> <元の回のフォルダA> <元の回のフォルダB>
      [--topic-a 題材A] [--topic-b 題材B] [--thumb A1|B1|...] [--unchiku 冬至|霜柱|大寒|南天]
  例: python3 scripts/combine_episodes.py outputs/2026-11-26_w10_001 outputs/2026-11-23_022 outputs/2026-11-23_023 \
        --topic-a きのこ狩り --topic-b 芋煮会 --thumb A1

やること（元の回のフォルダは読むだけ。書き換えない）:
  1. 2回分の絵（qN_a.png・qN_b.png）・answers.json・plan.json の問題を読む。
  2. やさしい順に並べ直す（やさしい2・初級4・中級2・上級2 → 1〜10問目）。A・B が交互になる（A1 B1 A2 B2 …）。
  3. 新しいフォルダに、10問の plan.json・answers.json・絵・description.md を作る。
     新しく作る：冒頭の予告・各問の声かけ・うんちく（季節ごと）・エンディング（第34回と同じ汎用の案内）。
     答えの文は元の回の文（番号の言い方は「N問目」）。季節は元の回の season。
  3b. つなぐ前に、check が止める項目（同じ物・同じ変化／上級の大きさ）を一覧にして出す（--preflight なら一覧だけ。何も作らない）。
      止める項目があるときは、scripts/swap_diff.py で違いを差し替えてから進める（2026-11-26 CEO：重なる2問のうち1問だけ、その場面の別の物の違いに）。
  4. そのあとは make_episode.py <新しいフォルダ> voice → audio → video → thumbnail → check（または all。絵は作り直さない）。
うんちく（TALKS）と称号（ENDING_TITLES_BY）は季節ごと（秋・冬）。--unchiku <key> で指定、なければ過去回と重ならない候補を自動で選ぶ。
"""
import json
import re
import shutil
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

LEVEL_ORDER = ["やさしい", "初級", "中級", "上級"]
CARD, SOLVE, ANSWER = 3.0, 90.0, 15.0
OPENING_END = 7.0          # 5秒以内に予告（op 0〜3.9秒・op2 3.9〜7.0秒）、10秒以内に1問目が始まる
UNCHIKU_LEN = 32.0
ENDING_LEN = 37.0
MID_AFTER = 5              # うんちくを入れる位置（5問目のあと）
SEASON_KANA = {"春": "はる", "夏": "なつ", "秋": "あき", "冬": "ふゆ"}

# transcribe_check で読み違いが続いた文の言い換え（声に渡す文だけ。字幕は元の文のまま）
VOICE_PATCH = {"ひしゃくの、むきが、はんたいに、なりました。": "ひしゃくの、むきが、ぎゃくに、なりました。"}

# 各問の案内（2問目以降。字幕の文, 声に渡す文）。{n} は fix_numbers が「N問目」を読みに直す
GO_VARIANTS = [
    ("では、{n}問目。どうぞ。", "では、{n}問目。どうぞ。"),
    ("つぎは、{n}問目です。どうぞ。", "つぎは、{n}問目です。どうぞ。"),
    ("{n}問目も、3つ探してください。どうぞ。", "{n}問目も、みっつ、さがしてください。どうぞ。"),
    ("さあ、{n}問目。どうぞ。", "さあ、{n}問目。どうぞ。"),
    ("ゆっくり、{n}問目。どうぞ。", "ゆっくり、{n}問目。どうぞ。"),
    ("もう少しです。{n}問目、どうぞ。", "もうすこしです。{n}問目、どうぞ。"),
]

# うんちく（季節ごとの候補）。過去の回と同じ話にしない（knowledge/episode-index.md）。lines＝(id, 開始, 終了, 表情, 字幕, 声)
# 使い方：--unchiku <key> で指定。指定がなければ、季節の候補のうち、episode-index.md と outputs の plan.json に key の語がまだ出ていないものを先頭から選ぶ。
ACCENT = {"秋": [180, 70, 40], "冬": [40, 90, 140]}
_T_FACES = ("smile", "think", "surprise", "wink")
_T_SPANS = ((0.0, 7.0), (7.0, 15.0), (15.0, 25.0), (25.0, 32.0))


def _talk(season, key, chapter, texts, slides, source=""):
    """texts＝[(字幕, 声)]×3（u2〜u4）。slides＝[(1行目, 2行目)]×3（u2〜u4）。u1（ひと休み）は共通。"""
    col = ACCENT[season]
    lines = [("u1", 0.0, 7.0, "smile", "ここでひと休み。こよみ先生の季節のお話です。", "ここでひとやすみ。こよみせんせいの、きせつのおはなしです。")]
    for (a, u), f, (t, v), n in zip(_T_SPANS[1:], _T_FACES[1:], texts, ("u2", "u3", "u4")):
        lines.append((n, a, u, f, t, v))
    sl = [{"until": 7, "texts": [["ひと休み", 960, 330, 130, col, 6], ["こよみ先生の 季節のお話", 960, 520, 80, [110, 84, 60], 0]]}]
    for until, (l1, l2) in zip((15, 25, 40), slides):
        sl.append({"until": until, "texts": [[l1, 960, 330, 100, col, 6], [l2, 960, 520, 100, [59, 47, 37], 0]]})
    return {"key": key, "chapter": chapter, "source": source, "header": f"こよみ先生の {season}の小話", "lines": lines, "slides": sl}


TALKS = {
    "秋": [
        _talk("秋", "つるべ落とし", "「秋の日はつるべ落とし」",
              [("「秋の日はつるべ落とし」って、聞いたことはありますか？", "あきのひは、つるべおとしって、きいたことはありますか？"),
               ("つるべとは、井戸の水をくむ桶のこと。すとんと落ちるように、日が暮れるという意味です。",
                "つるべとは、いどの、みずをくむ、おけのこと。すとんとおちるように、ひがくれるという、いみです。"),
               ("秋は暗くなるのが早いので、足もとに気をつけましょうね。", "あきは、くらくなるのが、はやいので、あしもとに、きをつけましょうね。")],
              [("「秋の日は つるべ落とし」", "って 聞いたことは ありますか？"), ("つるべは 井戸の 水くみの桶", "すとんと 落ちるように 日が暮れる"),
               ("秋は 暗くなるのが 早い", "足もとに 気をつけて")]),
    ],
    "冬": [
        _talk("冬", "冬至", "「冬至」",
              [("「冬至」は、一年でいちばん、昼が短い日です。知っていましたか？", "とうじは、いちねんでいちばん、ひるがみじかいひです。しっていましたか？"),
               ("冬至を過ぎると、日の出から日の入りまでが、少しずつ長くなっていきます。",
                "とうじをすぎると、ひのでからひのいりまでが、すこしずつ、ながくなっていきます。"),
               ("ゆず湯やかぼちゃで、冬至を楽しむ地域もありますね。", "ゆずゆやかぼちゃで、とうじをたのしむ、ちいきもありますね。")],
              [("「冬至」は 一年で", "いちばん 昼が短い日"), ("冬至を 過ぎると", "日が 少しずつ 長くなる"), ("ゆず湯や かぼちゃで", "冬至を 楽しむ地域も")], source="二十四節気の冬至（国立天文台 暦Wiki）。ゆず湯・かぼちゃは各地の習わし"),
        _talk("冬", "大寒", "「大寒」",
              [("「大寒」は、暦の上で、一年でいちばん寒い頃とされています。", "だいかんは、こよみのうえで、いちねんでいちばん、さむいころと、されています。"),
               ("一月二十日ごろで、この頃に仕込むお味噌やお酒は、おいしくなると言われてきました。",
                "いちがつはつかごろで、このころにしこむ、おみそやおさけは、おいしくなると、いわれてきました。"),
               ("大寒を過ぎれば、暦はもう春へ向かいます。あと少しですね。", "だいかんをすぎれば、こよみは、もうはるへ、むかいます。あとすこしですね。")],
              [("「大寒」は 暦の上で", "いちばん 寒い頃"), ("この頃に 仕込む お味噌は", "おいしいと 言われます"), ("大寒を 過ぎれば", "暦は 春へ 向かいます")], source="二十四節気の大寒（国立天文台 暦Wiki。1月20日ごろ）。寒仕込みは味噌・酒づくりの昔からの習わし"),
        _talk("冬", "南天", "「南天」",
              [("赤い実の「南天」を、お庭や玄関で見たことはありますか？", "あかいみの、なんてんを、おにわやげんかんで、みたことはありますか？"),
               ("南天は「難を転ずる」と読めることから、縁起のよい木とされてきました。",
                "なんてんは、なんを、てんずると、よめることから、えんぎのよいきと、されてきました。"),
               ("お正月の飾りにも使われます。雪の中の赤い実は、きれいですね。", "おしょうがつのかざりにも、つかわれます。ゆきのなかのあかいみは、きれいですね。")],
              [("赤い実の「南天」", "見たことは ありますか？"), ("「難を転ずる」と読めて", "縁起のよい木とされます"), ("お正月の 飾りにも", "雪の中の 赤い実")], source="南天は「難を転ずる」の語呂で縁起木とされる（一般的な言い伝え）"),
        _talk("冬", "霜柱", "「霜柱」",
              [("「霜柱」を、踏んだことはありますか？", "しもばしらを、ふんだことは、ありますか？"),
               ("霜柱は、地面の中の水が、冷たい空気で冷やされて、細い氷の柱になったものです。",
                "しもばしらは、じめんのなかのみずが、つめたいくうきでひやされて、ほそいこおりの、はしらになったものです。"),
               ("冬の朝のサクサクという音は、楽しいですね。足もとは、すべりやすいので気をつけて。",
                "ふゆのあさの、さくさくというおとは、たのしいですね。あしもとは、すべりやすいので、きをつけて。")],
              [("「霜柱」を 踏んだことは ありますか？", "冬の朝の 楽しみです"), ("地面の水が 冷やされて", "細い氷の柱に なります"), ("サクサクと 楽しい音", "足もとに 気をつけて")], source="気象庁「しもばしら」の解説（地中の水分が凍って柱状になる）"),
        _talk("冬", "オリオン座", "「オリオン座」",       # 2026-12-15 超長尺用に追加（冬の話の在庫が尽きたため）
              [("冬の夜空で、ひときわ目立つ「オリオン座」を知っていますか？", "ふゆのよぞらで、ひときわめだつ、オリオンざを、しっていますか？"),
               ("真ん中に3つの星が斜めに並んでいて、見つけやすい星座です。", "まんなかに、みっつのほしが、ななめにならんでいて、みつけやすい、せいざです。"),
               ("晴れた冬の夜は、あたたかくして、空を見上げてみましょう。", "はれたふゆのよるは、あたたかくして、そらをみあげてみましょう。")],
              [("冬の夜空で 目立つ", "「オリオン座」"), ("真ん中に 3つの星が", "斜めに 並びます"), ("あたたかくして", "空を 見上げてみましょう")],
              source="オリオン座は冬の代表的な星座で、中央に三つ星が並ぶ（国立天文台など一般的な説明）"),
        _talk("冬", "福寿草", "「福寿草」",
              [("お正月のころに咲く、黄色い「福寿草」という花があります。", "おしょうがつのころにさく、きいろい、ふくじゅそうという、はながあります。"),
               ("雪の中から顔を出すことから、春を告げる花ともいわれます。", "ゆきのなかからかおをだすことから、はるをつげるはなとも、いわれます。"),
               ("名前がおめでたいので、お正月の飾りにもよく使われます。", "なまえがおめでたいので、おしょうがつのかざりにも、よくつかわれます。")],
              [("お正月のころに咲く", "黄色い「福寿草」"), ("雪の中から 顔を出し", "春を告げる花と いわれます"), ("おめでたい名前で", "お正月の飾りにも")],
              source="福寿草は旧正月（年明け）のころに黄色い花を咲かせ、お正月の飾りにされる（一般的な説明）"),
        _talk("冬", "鏡餅", "「鏡餅」",       # 2026-12-17 お正月30問の作り直しで追加（福寿草は12/22の長尺と同文のため差し替え）
              [("お正月の飾りの「鏡餅」は、丸いお餅を二つ重ねています。", "おしょうがつの、かざりの、かがみもちは、まるいおもちを、ふたつ、かさねています。"),
               ("丸い形は、昔の鏡に似せたものといわれ、神様が宿ると考えられてきました。", "まるいかたちは、むかしのかがみに、にせたものと、いわれ、かみさまが、やどると、かんがえられてきました。"),
               ("お正月が過ぎると「鏡開き」で、お餅をいただきますね。", "おしょうがつが、すぎると、かがみびらきで、おもちを、いただきますね。")],
              [("お正月の飾り", "「鏡餅」"), ("丸い形は 昔の鏡に", "似せたものと いわれます"), ("お正月が 過ぎたら", "「鏡開き」で いただきます")],
              source="鏡餅は丸い餅を重ねた正月飾りで、鏡開きでいただく（一般的な説明。形の由来は諸説あり「といわれる」と表現）"),
        _talk("冬", "七草がゆ", "「七草がゆ」",       # 2026-12-21 総集編1/3用に追加（過去の全回に無い話）
              [("一月七日に食べる「七草のおかゆ」を、知っていますか？", "いちがつなのかにたべる、ななくさの、おかゆを、しっていますか？"),
               ("せり、なずな、ごぎょう、はこべら、ほとけのざ、すずな、すずしろ。",
                "せり、なずな、ごぎょう、はこべら、ほとけのざ、すずな、すずしろ。"),
               ("ごちそうのあとの、やさしい味のおかゆ。昔からの習わしです。",
                "ごちそうのあとの、やさしいあじの、おかゆ。むかしからの、ならわしです。")],
              [("一月七日の「七草のおかゆ」", "知っていますか？"), ("せり・なずな・ごぎょう・はこべら", "ほとけのざ・すずな・すずしろ"), ("ごちそうのあとの", "やさしい味のおかゆ")],
              source="春の七草（せり・なずな・ごぎょう・はこべら・ほとけのざ・すずな・すずしろ）を1月7日の朝にかゆへ入れる習わし（一般的な年中行事の説明）"),
        _talk("冬", "ポインセチア", "「ポインセチア」",       # 2026-12-17 クリスマス30問（12/25）で追加
              [("クリスマスの花「ポインセチア」。赤いところは、花びらだと思いますか？", "くりすますの はな、ぽいんせちあ。あかいところは、はなびらだと、おもいますか？"),
               ("じつは花びらではなく、葉っぱが赤く色づいたものなんです。", "じつは、はなびらではなく、はっぱが、あかく、いろづいたものなんです。"),
               ("本当の花は、まん中にある、小さな黄色い粒です。よく見てみてくださいね。", "ほんとうの はなは、まんなかにある、ちいさな、きいろいつぶです。よく、みてみてくださいね。")],
              [("「ポインセチア」の", "赤いところ"), ("花びらではなく", "葉が 色づいたもの"), ("本当の花は", "中心の 小さな黄色い粒")],
              source="ポインセチアの赤い部分は花ではなく葉（苞葉）が色づいたもので、花は中心の小さな黄色い粒（一般的な植物の説明）"),
    ],
}
TALK = None      # main が選ぶ


def pick_talk(season, key=None):
    """季節の候補から、うんちくを1つ選ぶ。key 指定があればそれ。なければ過去回（episode-index.md・outputs の plan.json）に出ていないものを先頭から。"""
    cands = TALKS.get(season)
    if not cands:
        raise SystemExit(f"季節「{season}」のうんちく候補（TALKS）がない。追加してから作る")
    if key:
        for c in cands:
            if c["key"] == key:
                return c
        raise SystemExit(f"--unchiku {key} はない。候補：{[c['key'] for c in cands]}")
    root = HERE.parent
    corpus = ""
    idx = root / "knowledge" / "episode-index.md"
    if idx.exists():
        corpus += idx.read_text(encoding="utf-8")
    for f in (root / "outputs").glob("*/plan.json"):
        try:
            corpus += " ".join(l.get("text", "") for l in json.loads(f.read_text(encoding="utf-8")).get("lines", {}).get("unchiku", []))
        except Exception:
            pass
    for c in cands:
        if c["key"] not in corpus:
            return c
    raise SystemExit(f"{season}のうんちく候補はすべて過去回で使用済み。TALKS に追加する：{[c['key'] for c in cands]}")


# エンディング：登録のお願いは最後だけ（理由つき）。e3・e4 は第34回と同じ文（汎用の案内）
ENDING = [
    ("e1", 0.0, 3.6, "yay", "これで10問、おしまいです。", None),
    ("e2", 3.6, 10.2, "smile", "30個の違い、いくつ見つかりましたか。今日の称号です。",
     "さんじゅっこの、ちがい、いくつみつかりましたか。きょうのしょーごーです。"),
    ("e3", 10.2, 21.0, "smile", "チャンネル登録とベルで、毎朝、問題が届きます。毎日の頭の体操にどうぞ。",
     "チャンネルとうろくとベルで、まいあさ、もんだいがとどきます。まいにちの、あたまのたいそうにどうぞ。"),   # e3・e4 の位置は fix_ending が直す
    ("e4", 21.0, 36.0, "wink", "ほかにも、いろいろな間違い探しがあります。もっと難しい問題に挑戦したい方は、画面の動画をクリックしてくださいね。",
     "ほかにも、いろいろな、まちがいさがしがあります。もっとむずかしいもんだいに、ちょうせんしたいかたは、がめんのどうがを、クリックしてくださいね。"),
]
ENDING_TITLES_BY = {
    "秋": ([["30個", "秋の達人"], ["22〜29個", "秋の名探偵"], ["11〜21個", "どんぐり拾い"], ["0〜10個", "落ち葉の旅人"]], "落ち葉の旅人も、毎日ためせば 名人です"),
    "冬": ([["30個", "冬の達人"], ["22〜29個", "冬の名探偵"], ["11〜21個", "こたつの名人"], ["0〜10個", "雪だるま見習い"]], "雪だるま見習いも、毎日ためせば 名人です"),
}


def load(d):
    d = Path(d)
    return {"dir": d, "plan": json.loads((d / "plan.json").read_text(encoding="utf-8")),
            "ans": json.loads((d / "answers.json").read_text(encoding="utf-8"))}


def order_questions(srcs):
    """やさしい順。同じ難易度の中は A・B を交互に（A1 B1 A2 B2 …）。"""
    out = []
    for lv in LEVEL_ORDER:
        per = [[(k, s, Q) for Q in s["plan"]["questions"] if Q["level"] == lv] for k, s in zip("AB", srcs)]
        n = max(len(p) for p in per)
        for i in range(n):
            for p in per:
                if i < len(p):
                    out.append(p[i])
    return out


def stop_list(seq):
    """つなぐ前の確認：check が「止める」項目（同じ物・同じ変化のくり返し／上級の大きさ）を、どの問のどの違いか分かる形で一覧にする。
    seq＝order_questions の結果。くり返しは後ろの問の違いを差し替える候補にする（ep_check の判定と同じ：_object_of・表記ゆれ表）。"""
    import ep_check as C
    out, seen_label, seen_obj = [], {}, {}
    for newq, (tag, s_, Q) in enumerate(seq, 1):
        A = next(x for x in s_["ans"]["questions"] if x["q"] == Q["q"])
        size = {a["id"]: a["object_screen_width_pct"] for a in A["answers"]}
        src = f"{tag}={s_['dir'].name}の{Q['q']}問目"
        for d in Q["diffs"]:
            lab = str(d.get("label", "")).strip()
            obj = C._object_of(lab)
            here = f"第{newq}問 違い{d['id']}「{lab}」（{src}・{Q['level']}・{size.get(d['id'])}%）"
            if lab in seen_label:
                out.append(f"差し替え候補 {here}：同じ変化が{seen_label[lab]}にもある")
            elif obj and obj in seen_obj:
                out.append(f"差し替え候補 {here}：同じ物「{obj}」が{seen_obj[obj]}にもある")
            seen_label.setdefault(lab, f"第{newq}問 違い{d['id']}")
            if obj:
                seen_obj.setdefault(obj, f"第{newq}問 違い{d['id']}「{lab}」")
            if Q["level"] == "上級" and size.get(d["id"], 0) > C.UPPER_MAX:
                out.append(f"差し替え候補 {here}：上級なのに{C.UPPER_MAX}%を超える（3.0〜{C.UPPER_MAX}%の小さい物に）")
    return out


def fmt(t):
    t = int(t)
    return f"{t // 60}:{t % 60:02d}"


def main(argv):
    opts = {}
    pos = []
    i = 0
    while i < len(argv):
        if argv[i].startswith("--"):
            if argv[i] == "--preflight":      # 何も作らず、止める項目の一覧だけ出す
                opts["preflight"] = "1"
                i += 1
                continue
            opts[argv[i][2:]] = argv[i + 1]
            i += 2
        else:
            pos.append(argv[i])
            i += 1
    new, da, db = (Path(x).resolve() for x in pos)
    srcs = [load(da), load(db)]
    pre_only = "preflight" in opts
    season = srcs[0]["plan"]["season"]
    if srcs[1]["plan"]["season"] != season:
        raise SystemExit("2回の季節（plan.json の season）がちがいます。同じ季節の組だけつなぐ")
    seq = order_questions(srcs)
    n = len(seq)
    if n != 10:
        raise SystemExit(f"問題が{n}問です（全10問の組だけ）")
    import os
    os.environ.setdefault("KOYOMI_EPISODE_DIR", str(srcs[0]["dir"]))     # ep_check を読み込むために要る（中身は使わない）
    stops = stop_list(seq)
    print(f"つなぐ前の確認：check が止める項目 {len(stops)}件" + ("" if not stops else "（差し替えが要る。scripts/swap_diff.py）"))
    for x in stops:
        print("  × " + x)
    if pre_only:
        return
    global TALK
    TALK = pick_talk(season, opts.get("unchiku"))
    ENDING_TITLES, ENDING_NOTE = ENDING_TITLES_BY[season]
    ta = opts.get("topic-a") or srcs[0]["plan"]["topics"][0]
    tb = opts.get("topic-b") or srcs[1]["plan"]["topics"][0]
    if (new / "swaps.json").exists() and "force" not in opts:
        raise SystemExit(f"{new} には差し替え（swaps.json）がある。つなぎ直すと差し替えが消える。やり直すときは --force 1")
    new.mkdir(parents=True, exist_ok=True)

    # ---- 絵・答え・問題 ----
    ans_meta = {k: srcs[0]["ans"][k] for k in ("screen", "note")}
    questions, answers, order_note, over = [], [], [], {}
    for newq, (tag, s, Q) in enumerate(seq, 1):
        oq = Q["q"]
        for side in "ab":
            shutil.copy2(s["dir"] / f"q{oq}_{side}.png", new / f"q{newq}_{side}.png")
        A = next(x for x in s["ans"]["questions"] if x["q"] == oq)
        A = dict(A, q=newq)
        answers.append(A)
        go, go_v = (("右の絵の違いを、3つ探してください。どうぞ。", "みぎのえのちがいを、みっつさがしてください。どうぞ。") if newq == 1
                    else GO_VARIANTS[(newq - 2) % len(GO_VARIANTS)])
        keep = {k: v for k, v in Q.items() if k in ("scene", "level", "answers_intro", "hint_diff", "content_box", "diffs")}
        questions.append({"q": newq, **keep, "go": go.format(n=newq), "_go_voice": go_v.format(n=newq),
                          "src": {"episode": s["dir"].name, "q": oq, "tag": tag}})
        order_note.append(f"{newq}問目＝{tag}（{s['dir'].name}）の元の{oq}問目 {Q['level']}「{Q['scene']}」")
    (new / "answers.json").write_text(json.dumps({**ans_meta, "questions": answers}, ensure_ascii=False, indent=1), encoding="utf-8")

    # ---- 声・読み ----
    vo, readings = {}, []
    seen = set()
    for s in srcs:
        for r in s["plan"]["readings"]:
            if tuple(r) not in seen:
                seen.add(tuple(r))
                readings.append(list(r))
    readings.sort(key=lambda r: -len(r[0]))     # 長い語を先に置き換える
    for newq, (tag, s, Q) in enumerate(seq, 1):
        oq = Q["q"]
        ov = s["plan"]["voice_override"]
        card = ov.get(f"q{oq}_card")
        if card is None:     # 元の回が題の読みを上書きしていないとき：「N問目、<級>。<場面の読み>です。」を readings から作る
            rd = {a_: b_ for a_, b_ in s["plan"]["readings"]}
            if Q["scene"] not in rd:
                raise SystemExit(f"{s['dir'].name} の場面「{Q['scene']}」の読みが readings にない")
            lvk = {"やさしい": "やさしい", "初級": "しょきゅう", "中級": "ちゅうきゅう", "上級": "じょうきゅう"}[Q["level"]]
            card = f"1問目、{lvk}。{rd[Q['scene']]}です。"
        if card is not None:       # 読みの上書きが無い元の回は、ep_timeline の標準の文（「N問目、〜。場面です。」＋readings）に任せる
            m_ = re.match(r"(?:\d+問目|[ぁ-ん]+もんめ|だい、[ぁ-ん]+もん)、", card)     # 元は「1問目、…」か「いちもんめ、…」。番号だけ新しい番号の「N問目」に
            if not m_:
                raise SystemExit(f"{s['dir'].name} の q{oq}_card の読みが想定外：{card!r}")
            vo[f"q{newq}_card"] = f"{newq}問目、" + card[m_.end():]
        vo[f"q{newq}_go"] = questions[newq - 1].pop("_go_voice")
        for k in range(1, 4):                                # 答えの文は元の回のまま（読みの上書きも引き継ぐ）
            if f"q{oq}_ans{k}" in ov:
                vo[f"q{newq}_ans{k}"] = VOICE_PATCH.get(ov[f"q{oq}_ans{k}"], ov[f"q{oq}_ans{k}"])

    season_kana = SEASON_KANA[season]
    lines = {
        "opening": [
            {"id": "op", "at": 0.0, "text": f"{season}の間違い探し、全10問。", "face": "smile", "until": 3.9},
            {"id": "op2", "at": 3.9, "text": "だんだん、難しくなります。", "face": "wink", "until": OPENING_END},
        ],
        "rule": [],
        "unchiku": [{"id": i_, "at": a, "text": t, "face": f, "until": u} for i_, a, u, f, t, _ in TALK["lines"]],
        "ending": [{"id": i_, "at": a, "text": t, "face": f, "until": u} for i_, a, u, f, t, _ in ENDING],
    }
    vo["op"] = f"{season_kana}の、まちがいさがし、10問。"
    vo["op2"] = "だんだん、むずかしくなります。"
    for i_, a, u, f, t, v in TALK["lines"]:
        vo[i_] = v
    for i_, a, u, f, t, v in ENDING:
        if v:
            vo[i_] = v

    # ---- 時刻 ----
    q_start = {}
    t = OPENING_END
    for q in range(1, n + 1):
        if q == MID_AFTER + 1:
            unchiku = [t, t + UNCHIKU_LEN]
            t += UNCHIKU_LEN
        q_start[str(q)] = t
        t += CARD + SOLVE + ANSWER
    ending = [t, t + ENDING_LEN]
    total = ending[1]
    mid_q = q_start[str(MID_AFTER)] + CARD + 12     # 5問目の出題の12秒後に、コメントのお願い（半分まで来た声かけ）
    lines["extra"] = [{"id": "c_comment", "at": mid_q, "face": "smile", "until": mid_q + 9.0,
                       "text": "半分まで来ました。見つかった数を、あとでコメントで教えてくださいね。"}]
    vo["c_comment"] = "はんぶんまで、きました。みつかったかずを、あとでコメントでおしえてくださいね。"
    timeline = {"total": total, "opening": [0.0, OPENING_END], "rule": [OPENING_END, OPENING_END], "q_start": q_start,
                "unchiku": unchiku, "ending": ending, "card": CARD, "solve": SOLVE, "answer": ANSWER, "hint_at": None,
                "ten_at": 80.0, "ans_first": 1.6, "ans_step": 4.3, "solve_calls": [[30, "あと60秒です。"], [60, "あと30秒です。"]],
                "go_delay": 2.8}

    # ---- 画面・題・サムネ ----
    base = srcs[0]["plan"]["screens"]
    screens = dict(base)
    screens.update({"opening_title": f"{ta}と{tb}の間違い探し　全10問", "opening_sub": "やさしい問題から 順番に",
                    "unchiku_header": TALK["header"], "unchiku_slides": TALK["slides"],
                    "ending_titles": ENDING_TITLES, "ending_note": ENDING_NOTE, "ending_next": "ほかの間違い探しも どうぞ"})
    title = f"【間違い探し】60代70代の認知症予防｜{ta}と{tb} 簡単〜難しい全10問"
    if len(title) > 42:
        raise SystemExit(f"タイトルが{len(title)}字（42字以内）：{title}。--topic-a / --topic-b で題材を短くする")
    tsrc = opts.get("thumb", "A1")
    tq = next(i for i, (tag, s, Q) in enumerate(seq, 1) if f"{tag}{Q['q']}" == tsrc)
    plan = {
        "episode": new.name, "season": season, "topics": [ta, tb],
        "note": f"2回分を1本にした長尺（全10問・約{round(total / 60)}分。2026-11-26 CEO決定）。元：{da.name}・{db.name}。公開日は未定。サムネ・タイトルは仮の型（3案テストはしない）。",
        "combined": {"sources": [da.name, db.name], "order": order_note},
        "youtube": {"title": title, "description_file": "description.md", "publish_plan": "未定（CEOが決める）"},
        "screens": screens, "timeline": timeline, "lines": lines, "readings": readings, "voice_override": vo,
        "voice": srcs[0]["plan"]["voice"], "questions": questions, "unchiku_source": TALK["source"],
        "thumbnail": {"style": "band", "question": tq, "band": "yellow", "type": 1, "top": ["60代70代", " 全部見つけられる？"],
                      "bottom": ["間違いさがし"], "big_text": "間違いさがし", "highlight": "間違いさがし",
                      "note": "scripts/thumb_band.py（黄帯・左右とも元の絵＝違いゼロ）"},
    }
    (new / "plan.json").write_text(json.dumps(plan, ensure_ascii=False, indent=1), encoding="utf-8")
    import fix_ending   # 2026-12-01 CEO：称号のあとすぐ終了画面・台詞に時刻なし
    fix_ending.fix(new)

    # ---- 説明欄（チャプター：0:00 から・全部10秒以上） ----
    ch = [(0.0, f"1問目 {questions[0]['scene']}（{questions[0]['level']}）")]
    for q in range(1, n + 1):
        Q = questions[q - 1]
        s0 = q_start[str(q)]
        if q == MID_AFTER + 1:
            ch.append((unchiku[0], f"こよみ先生の季節のお話{TALK['chapter']}"))
        if q > 1:
            ch.append((s0, f"{q}問目 {Q['scene']}（{Q['level']}）"))
        ch.append((s0 + CARD + SOLVE, f"{q}問目の答え"))
    ch.append((ending[0], "エンディング・今日の称号"))
    ch.sort()
    bad = [(a, b) for (a, _), (b, _) in zip(ch, ch[1:]) if b - a < 10] + ([(ch[-1][0], total)] if total - ch[-1][0] < 10 else [])
    if bad or ch[0][0] != 0:
        raise SystemExit(f"チャプターが10秒未満か 0:00 から始まっていない：{bad}")
    chapters = "\n".join(f"{fmt(a)} {b}" for a, b in ch)
    listing = "\n".join(f"{q}問目 {Q['scene']}（{Q['level']}）" for q, Q in enumerate(questions, 1))
    desc = f"""# {new.name} YouTube 投稿用メタデータ

- 2回分（{da.name}・{db.name}）を1本にした長尺（全10問・約{round(total / 60)}分）。公開日は未定。季節は{season}（再生リストは「{season}の間違い探し」と長尺）。
- タイトルは42字以内（2026-11-26 CEO決定の型）。サムネはサムネの標準の黄帯（thumbnail.jpg）。3案テストはしない。
- 終了画面はYouTubeのおすすめに任せる（エンディングの案内は汎用）。説明欄とタグに「レクリエーション」「デイサービス」を入れた。

## タイトル
```
{title}
```

## 説明欄
```
シニアの脳トレに、{ta}と{tb}のイラストの間違い探しです。やさしい問題から難しい問題まで、全10問。
{season}の水彩画で、ほっとする頭の体操を、こよみ先生といっしょにどうぞ。
高齢者のレクリエーションやデイサービスでも、みんなで楽しめます。

今日の10問
{listing}

【あそびかた】
・全部で10問です。やさしい問題から、だんだん難しくなります。
・1問90秒で、右の絵の、左の絵との違いを3つ探してください。
・最後に、見つけた数で「今日の称号」をおくります。
・いくつ見つかったか、コメントで教えてくださいね。

【目次】
{chapters}

【投稿】
毎日朝7時半に新しい問題をお届けします

【クレジット】
音声：Fish Audio

#脳トレ #間違い探し #レクリエーション
```

## タグ（12個）
```
脳トレ, 間違い探し, 頭の体操, 間違い探し 高齢者, シニア 脳トレ, 高齢者 レクリエーション, デイサービス レクリエーション, 介護 レクリエーション, {season}の間違い探し, {ta}, {tb}, こよみ先生
```
"""
    (new / "description.md").write_text(desc, encoding="utf-8")

    print(f"作った：{new}（全{n}問・{total:.1f}秒＝{fmt(total)}）\nタイトル（{len(title)}字）：{title}")
    print("\n".join(order_note))
    print("チャプター：\n" + chapters)
    print(f"check が止める項目：{len(stops)}件" + ("" if not stops else "（上の一覧。swap_diff.py で差し替える）"))


if __name__ == "__main__":
    main(sys.argv[1:])
