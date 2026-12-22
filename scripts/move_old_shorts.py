"""予約を外していた旧ショートを、割り当て表の枠へ移す（2026-12-21）。
  python3 scripts/move_old_shorts.py <old.json> <moves.json> [--dry-run]
old.json の動画IDごとに、moves.json の日時へ publishAt を入れ（非公開のまま）、読み戻しで確かめ、logs/video_changes.md に1行ずつ書く。"""
import datetime, json, os, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
os.environ["KOYOMI_NO_SCHEDULE"] = "1"
from theme_short_publish import book, jst, LOG


def main():
    old = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
    mv = json.loads(Path(sys.argv[2]).read_text(encoding="utf-8"))
    dry = "--dry-run" in sys.argv
    import youtube_upload as U
    for n, vid in old.items():
        utc = mv.get(vid)
        if not utc:
            print(n, vid, "移し先なし。飛ばす"); continue
        if dry:
            print(n, vid, "→", jst(utc)); continue
        book(U, vid, utc)
        import short_thumb0
        short_thumb0.redate(vid, utc)   # CSV の公開日も直す。行が無い動画は、手で short_thumb0.py csv を実行する
        now = (datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(hours=9)).strftime("%Y-%m-%d %H:%M")
        with open(LOG, "a", encoding="utf-8") as f:
            f.write(f"| {now} | {vid} | 予約なし（12/22〜12/24 のクリスマスの枠から外していた・{n} の元の動画） | 公開の予約を入れた（非公開のまま） | 予約なし → {jst(utc)} | 12/21 事業部長指示 ■B：割り当て表（departments/production/shorts_1222/schedule_0104_0131.md）の枠へ移した | — | 制作部 |\n")
        print(n, vid, jst(utc), flush=True)


if __name__ == "__main__":
    main()
