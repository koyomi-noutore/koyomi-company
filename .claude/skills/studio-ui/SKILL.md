---
name: studio-ui
description: YouTube Studio を画面（CEOのPCの内蔵ブラウザ）で操作・読み取りするときの手順書。ショートの縦のサムネの差し替え、ショートの関連動画の設定、予約日の変更・予約を外す、長尺の表示回数・クリック率の読み取り、ショートの見られ方の読み取り、一覧の取得。API でできない Studio 作業や、毎朝の定期のタスクで Studio を触るときは、必ずこれを使う。
---

# Studio画面作業の手順書（こよみ先生）

元にしたひな型：anthropics/knowledge-work-plugins の operations/runbook を、こよみの Studio 作業用に作り変えたもの（2026-12-27）。道具は同じフォルダの `studio_helpers.js`。

## やってよいこと・いけないこと（最初に確かめる）
- ブラウザは **CEOのPCの内蔵ブラウザ**（`mcp__remote-devices__Claude_Browser__*`）。Chrome の拡張は使わない。**パスワードは入力しない**。ログインが切れていたら止めて報告する。
- 許可なしでよい：見るだけ（一覧・アナリティクス）／**予約中・公開済みの動画のサムネ・関連動画・説明欄などの編集**（社則4章。変えたら `logs/video_changes.md` に必ず記録）。
- 指示（CEOの承認）があるときだけ：予約日の変更、予約を外す（非公開にする）。**公開済みの動画を非公開・限定公開にする、削除する**は必ずCEOの許可（社則4章）。
- コメントの返信、チャンネルの設定、収益化の設定には触らない。

## 準備（毎回）
**内蔵ブラウザには2つのGoogleアカウント（こよみ先生・名画見聞録）が同時にログインしている（2026-12-30〜）。** アカウントを指定せずに開くと、最後に使った方（名画のことがある）が開き、こよみのページは「このページを表示する権限がありません」（403）になる。必ずアカウントを指定して開く。
1. 内蔵ブラウザで `https://studio.youtube.com/channel/UCF9COsXCDK8Wb-RKVb38S2A/videos/upload?authuser=<こよみのGoogleアカウントのメールアドレス>` を開く（navigate）。メールアドレスは定期のタスクの指示に書いてある（公開リポジトリには書かない）。番号（authuser=0 など）はログインの順で変わるので使わない。
   - 開いたページの左上のチャンネル名が「こよみ先生のまいにち脳トレ」であることを確かめる。違えば止めて報告する。
2. javascript_tool で `window.KY_AUTH = '<同じメールアドレス>'` を入れてから、`studio_helpers.js` の中身を **そのまま** 貼って実行する（`KY ready: …` と返れば準備完了）。KY の関数は、開くページすべてにこのアカウントを付ける。
   - リポジトリのファイルは Read で読んでから貼る。`eval` や外部の `<script>` は Studio の決まりで使えない。
   - ページを移動すると KY は消える。移動したら貼り直す（KY の関数は同じページの中の iframe で動くので、ふつうは移動しない）。
3. **1回の javascript_tool は45秒で切れる。** 長い作業は、結果を `window` に入れる形で走らせ（`window.R = await …` を `(async()=>{…})()` で起動）、`Claude_Browser__computer` の `wait`、または Bash の `sleep` で待ってから `window.R` を読む。

## 道具（KY）
| 関数 | すること | 返り値 |
|---|---|---|
| `KY.listRows(tab, pages)` | 一覧（`'short'` か `'upload'`＝長尺）を新しい順に pages ページ分読む。予約は先の日付ほど上に来るので、今日のショートは5〜6ページ必要 | `[{id,date,vis,title,views,restrict,thumb}]`。`date` は `2026/12/27`。`thumb` が `mq1/mq2/mq3.jpg` なら自動の途中の画面、`mqdefault.jpg` なら差し替え済み |
| `KY.setThumbnail(id, path)` | ショートの縦のサムネを差し替えて保存（path はリポジトリ内、例 `outputs/…/thumb0.jpg`。`logs/short_thumbs.csv` から引く） | `saved`／`noload`／`nosave-enable`／`savetimeout` |
| `KY.getRelated(id)` | ショートの関連動画（左下のリンク）を読む | タイトル（空文字なら未設定） |
| `KY.setRelated(id, title)` | 関連動画を設定して保存。**呼ぶ前に getRelated で未設定を確かめる（CEOの設定を優先）** | `saved`／`not-in-list`／`not-set`／… |
| `KY.readReach(id)` | 長尺の公開からの累計：表示回数・クリック率・再生・平均視聴時間・見つけた方法（ブラウジング／関連動画の割合） | `{impressions,ctr,views,avgView,browse,suggested}` |
| `KY.readShort(id)` | ショートの概要：再生・見続けた割合・ショートフィードの割合・登録 | `{views,stayed,feed,subs}`（公開直後は stayed が null） |
| `KY.frame(path)`／`KY.edit(id)` | 任意の Studio のページを iframe で開く（上の関数の土台） | ページの document |

## よくある作業
### A. ショートのサムネを0秒の画面にする（社則6章【絶対】）
1. `rows = await KY.listRows('short', 6)` → `vis==='公開予約'` かつ `thumb` が `mq1/2/3.jpg` のものが対象。
2. `logs/short_thumbs.csv` で動画IDから画像のパスを引く（無ければ「画像なし」と報告して触らない）。
3. 1本ずつ `await KY.setThumbnail(id, path)`。同時に2本まで。
4. 終わったら `KY.listRows` を読み直し、`thumb` が `mqdefault.jpg` になったかを確かめる。
5. `logs/video_changes.md` に1日1行で記録。

### B. その日のショートの関連動画を、その日の長尺にする
1. `KY.listRows('upload', 2)` で、日付が今日で `vis==='公開'` の長尺のタイトルを得る（まだ「公開予約」なら5分おきに最大30分待つ）。
2. `KY.listRows('short', 6)` で今日のショートを集める。
3. 1本ずつ `getRelated` → 空なら `setRelated(id, 長尺のタイトル)`。設定済みなら触らない。
4. 記録。

### C. 長尺の48・96時間のクリック率を記録する
1. 2日前・4日前に公開された長尺を `KY.listRows('upload', 2)` で探す。
2. `await KY.readReach(id)` で読み、`departments/analytics/studio/longs_ctr.csv` に追記（列は既存の行に合わせる）。7:30 より前に main に入れる。

### D. 予約日の変更／予約を外す（CEOの承認があるときだけ）
- 編集ページの「公開設定」（`ytcp-video-metadata-visibility`）を開く。
  - **予約を外す**：「保存または公開」を開いて `tp-yt-paper-radio-button[name=PRIVATE]` を押す →「完了」→ 保存。
  - **日付を変える**：「スケジュールを設定」の日付（`#datepicker-trigger`）を開き、カレンダーの該当の月の日付を押す（入力欄に文字を入れても反映されない）→「完了」→ 保存。時刻は `17:00` などの欄。
- 保存後にページを開き直し、`ytcp-video-metadata-visibility` の文字で結果を確かめる。必ず記録。

## うまくいかないとき
| 症状 | 原因 | 対処 |
|---|---|---|
| 何をしても遅い・`nosave-enable` が続く | 内蔵ブラウザの画面が裏に隠れていて、Studio 自身の処理が1分に1回まで遅くなる | 待ちは KY の `sleep`（MessageChannel）を使う。1本あたり最大4分待つ。それでも進まなければ、CEOに「Claude デスクトップアプリで Cmd+Shift+B（Windows は Ctrl+Shift+B）でブラウザを表示して」と頼む |
| javascript_tool が45秒で切れる | 1回の実行時間の上限 | 結果を window に入れて起動し、wait で待ってから読む |
| 「ページの読み込みに失敗」 | PCのスリープ・通信の切れ | navigate で開き直し、KY を貼り直す。済んだ分は `listRows` の thumb や記録で判断して、やり直さない |
| ログイン画面が出る | ログイン切れ | 何も入力せず止めて、CEOに再ログインを頼む |
| 「このページを表示する権限がありません」（403） | 別のアカウント（名画）で開いている | `?authuser=<こよみのメール>` を付けて開き直し、KY_AUTH を入れ直す。それでも出るなら、こよみのアカウントのログインが切れている（止めて報告） |
| 「Daily custom thumbnail limit reached」 | サムネのアップロードの1日の上限 | その日は止め、翌日に続きをする |
| 内蔵ブラウザに届かない | PCが寝ている／アプリが閉じている | 止めて報告。朝はアプリを開いたままにしてもらう |

## 記録（必ず）
- 変えたら `logs/video_changes.md` に「日時・動画ID・何を・前→後・理由・判定する日」。まとめて行った日は1日1行で、動画IDを並べる。
- 読み取りだけの作業は記録不要（結果はその作業の決まった CSV に書く）。
