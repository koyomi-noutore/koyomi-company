"""作業ファイル（声のwav・動画の部品・フォント・辞書など）の置き場所を決める唯一の場所（2026-12-20 CEO指示）。

置き場所：<リポジトリ>/.work/（git に入れない。コンテナを再起動しても、リポジトリのフォルダの中身と一緒に残る）。
  環境変数 KOYOMI_WORK_ROOT で変えられる。
  以前は ~/.cache/koyomi/ にあった。再起動で消え、声が全部作り直されたことがある（2026-12-20 12/25 長尺）。
  scripts/ の中で作業ファイルの場所を自分で書かないこと。必ずここの WORK_ROOT か work_dir() を使う。
"""
import os, sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
WORK_ROOT = Path(os.environ.get("KOYOMI_WORK_ROOT") or (REPO / ".work"))
LEGACY_ROOT = Path.home() / ".cache" / "koyomi"   # 移す前の場所。まだ移していないフォルダ（審査中の回）だけ、ここを見る


def work_dir(name):
    """回・クリップごとの作業フォルダ。新しい場所に無く、古い場所（まだ移していない審査中のもの）にあるときだけ古い方を返す。"""
    new = WORK_ROOT / name
    old = LEGACY_ROOT / name
    if not new.exists() and old.exists() and WORK_ROOT != LEGACY_ROOT:
        print(f"[koyomi_paths] {name} はまだ古い場所 {old} にある（審査が終わったら .work/ へ移す）", file=sys.stderr)
        return old
    return new
