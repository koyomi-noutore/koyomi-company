"""エンディングを 2026-12-01 CEO の形に直す（間違い探しの長尺 plan.json 用。make_episode→ep_video の回）。
- 「おつかれさまでした」の画面をなくす：エンディングの頭から称号の画面（ep_video.render_ending）。
- 称号の発表（e1・e2）が終わったら、すぐ終了画面（最後の20秒）。登録のお願い（e3）と次の動画への案内（e4）は終了画面の上で流す。
- 台詞に公開の時刻を入れない（「毎朝、問題が届きます」）。
本編（問題・答え・うんちく）はそのまま。plan.json の timeline.ending・total と lines.ending・voice_override の e1〜e4 だけを書きかえる。
使い方：python3 scripts/fix_ending.py <回のフォルダ> [--count 10]   （その後 make_episode の voice→audio→video）
"""
import json
import sys
from pathlib import Path

ES_SEC = 20.0
E3 = ("チャンネル登録とベルで、毎朝、問題が届きます。毎日の頭の体操にどうぞ。",
      "ちゃんねるとうろくと、べるで、まいあさ、もんだいがとどきます。まいにちの、あたまのたいそうにどうぞ。")   # 「チャンネル」の後で切れて「ぶろぐ」と聞こえた（2026-12-01 監査 w10_006）
E4 = ("つぎの問題は、画面の左から。ぜんぶまとめて見るなら、右からどうぞ。",
      "つぎのもんだいは、がめんのひだりから。ぜんぶまとめてみるなら、みぎからどうぞ。")


def fix(folder):
    p = Path(folder) / "plan.json"
    P = json.loads(p.read_text(encoding="utf-8"))
    T = P["timeline"]; L = P["lines"]["ending"]
    e = {x["id"]: x for x in L}
    title_end = round(e["e2"]["until"] + 0.4, 1)           # 称号の発表の終わり（ここから終了画面）
    s = T["ending"][0]
    e3 = {"id": "e3", "at": title_end + 0.5, "text": E3[0], "face": "smile", "until": title_end + 10.0}
    e4 = {"id": "e4", "at": title_end + 10.4, "text": E4[0], "face": "wink", "until": title_end + ES_SEC - 0.3}
    P["lines"]["ending"] = [e["e1"], e["e2"], e3, e4]
    vo = P.setdefault("voice_override", {})
    vo["e3"], vo["e4"] = E3[1], E4[1]
    T["ending"] = [s, round(s + title_end + ES_SEC, 1)]
    T["total"] = T["ending"][1]
    P["screens"].pop("endscreen_at", None)
    P["screens"]["ending_style"] = "2026-12-01"
    p.write_text(json.dumps(P, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"{folder}：エンディング {T['ending']}（称号 {title_end} 秒 → 終了画面 20 秒）、全体 {T['total']} 秒")


if __name__ == "__main__":
    for f in sys.argv[1:]:
        fix(f)
