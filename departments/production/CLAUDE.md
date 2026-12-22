# 制作部のルール
- 画像は16:9（1920×1080以上）。文字は動画側で入れ、絵には文字を描かせない。
- 間違い探しの違いの大きさと種類は、`knowledge/concept.md` の難易度表に従う（2026-11-06に1段階引き上げ）。初級・中級は色の違いだけに頼らない。
- 画質：完成動画は1920×1080で書き出す。絵は画面に表示する大きさ以上の解像度で用意し、引き伸ばしでぼやけないようにする。足りない場合は高解像度での生成か、無料の高画質化（拡大）処理を使い、どちらを使ったか cost.md に書く。
- 字幕は大きく（画面の高さの6%以上）、背景との差をはっきりさせる。
- アップロードは必ず非公開。タイトル・説明・タグは plan.md の確定版を使う。
- 動画は `scripts/make_episode.py` で作る（社則7章）。回ごとに変えるのは `outputs/<回>/plan.json`（場面・違い・セリフ・読み・画面の文字・サムネ）と `description.md` だけ。書き方の見本は `outputs/2026-11-03_001/plan.json`。手順の一覧は `python3 scripts/make_episode.py` の説明を見る。
- **超長尺（間違い探し全30問・約1時間など）は `python3 scripts/long_spot.py make <フォルダ> --n 30` で作る**（在庫の絵の使い回し。使った絵は knowledge/xlong-used.md に記録される）。決まりは knowledge/episode-checklist.md の【超長尺 2026-12-15】。
- 毎回コードを書き直さない。その回だけの特別な加工（例：プログラムで向きを変える）は `scripts/custom/` に置き、plan.json の `program_edits` から呼ぶ。

## 外部AIの費用（2026-12-21 社則7-2）
- **Vertex に送ってよいのは「絵を作る」呼び出しだけ。** すべて `scripts/vertex_meter.py` を通り、絵以外のモデルは止まり、金額は `logs/vertex_usage.jsonl` に記録される。月の上限：こよみ 20,000円・名画 5,000円。12月は上限を超えているので新しい絵は作らない（1月1日から再開）。
- 声の文字起こしは Whisper（`scripts/transcribe_check.py`）。印の付いた行を、Claude が台本と見比べて判断する。違いの位置の確認（kakushie_ai.py）は、プログラムの数値チェック＋一覧画像を Claude が1回見る。コメント返信の下書きは Claude が書く（`comment_replies.py pending` → `apply`）。
- 「Vertex の無料クレジット」は誤り。課金されうる呼び出しを新しく使うときは、事業部長とCEOに確認する。

## ショートのサムネ（2026-12-22 事業部長・CEO）
- ショートに API の thumbnails.set は使わない（縦のサムネは変わらない）。予約したら、その日のうちに `logs/short_thumbs.csv` の行（`python3 scripts/short_thumb0.py csv <フォルダ>`）と thumb0.jpg（thumb_same.jpg）を main に入れる。Studio での差し替えは毎朝6:41の定期のタスク。CSV に無いショートはサムネを設定できない。
