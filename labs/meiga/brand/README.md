# 名画見聞録：ブランドの素材（2026-12-28 Ichiro 決定）

ここが正本。YouTube に上げるときも、動画や説明欄で使うときも、ここのファイルを使う。

| ファイル | 中身 | 作り方 |
|---|---|---|
| `名画見聞録_アイコン_800.png` | アイコン（800×800、YouTube が丸く切る）。平面の星月夜の上に、縦書きの「名画」（縁取りなし） | `scripts/channel_art6.py` のアイコンB |
| `名画見聞録_バナー_2560x1440.png` | バナー。藍墨の地、北斎の波が「名」にかぶさるロゴA、左右に平面の名画（真珠の耳飾りの少女・星月夜・肖像・叫び） | `scripts/channel_art8.py` の案2 |

## 決まりごと
- チャンネル名：**名画見聞録**（めいがけんぶんろく）。添え書き：**教科書に載らない、名画の話。**
- 字体：題字・添え書きとも **Zen Old Mincho Black**（SIL OFL。google/fonts の `ofl/zenoldmincho/`）。
- 色：地 藍墨 `#1E2430`／文字 生成り `#F4ECDA`／波 `#284C8C`／額 黄土 `#D6A24C`／星 `#F0CE54`。
- 絵の作り：名画を色と形だけにした平面の2D（光・影・金のきらきらは使わない。AI感が出るため）。
- 経緯（案の変遷）は `scripts/channel_art*.py` の頭の説明と、claude.ai プロジェクトの会話に残る。

## 作り直すとき
1. 字体を取る：`raw.githubusercontent.com/google/fonts/main/ofl/zenoldmincho/ZenOldMincho-Black.ttf` などを `/home/claude/fonts/` に置く（スクリプトの頭に一覧）。
2. `python3 -I scripts/channel_art6.py <出力>`（アイコン）、`python3 -I scripts/channel_art8.py <出力>`（バナー）。
