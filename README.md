# koyomi-company
こよみ先生のまいにち脳トレ（@koyomi-noutore）運営本部。

- 社則：`CLAUDE.md`
- 方針・キャラ・NG・ネタ帳：`knowledge/`
- 役割の定義：`.claude/agents/`
- 部署ごとのルール：`departments/`
- 議事録：`logs/meetings/`
- 完成物：`outputs/`

## コメント返信（2026-12-17〜）
- シート「こよみ_コメント返信」（IDは `scripts/comment_sheet.json`）。毎朝 `scripts/analytics_daily.py` の最後に `scripts/comment_replies.py daily` が動き、①前日までに「送る」に✓が付いた行を送り（comments.insert）、②新しいコメントをシートに足す（下書きは Claude が書く）。失敗しても毎朝の数字は止めない。
- 書き方の決まりとお手本：`knowledge/comment-replies.md`。下書きは Claude が書く（社則7-2：Gemini は使わない）：`python3 scripts/comment_replies.py pending` で下書き待ちと決まりを出し、書いた JSON を `comment_replies.py apply <json>` でシートに入れる。
- **ハート（高評価）は YouTube Data API では付けられない。** CEOが Studio の「コメント」画面で付ける（シートの「動画」のリンクから、そのコメントを開ける）。
- 送信には OAuth の `youtube.force-ssl` が要る（`python3 scripts/comment_replies.py scope` で確認）。足りないときは、CEOに一度だけ認証をやり直してもらう：`python3 scripts/youtube_auth.py url` → 許可 → `python3 scripts/youtube_auth.py exchange '<飛んだURL>' --show` → 表示された値を環境変数 `YOUTUBE_REFRESH_TOKEN` に貼る。
