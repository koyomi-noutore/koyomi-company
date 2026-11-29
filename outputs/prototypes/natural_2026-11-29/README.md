# 自然な絵の試作（2026-11-29）
新しい仕組み（make_episode.py pictures base → edit → compose → answers）で1問分。アップロードなし。

## 場面
雪の道ばたのたい焼き屋台。おじいさんが鉄板でたい焼きを返している（何かをしている人物）。物は台・棚・七輪・腰かけ・軒に実際にある位置。背景は全面（雪の路地と古い家並み）。初級・違い3つ。

## 違い3つ（種類を混ぜた・場面に元からある物）
1. 色：七輪の上のやかんが真鍮色→緑
2. 数：カウンター左端の銀のやかんがなくなる
3. 形：軒から下がるちょうちんが縦長→丸い

## 数値
- 白い面／左右対称（picture_natural_check image）：q1_a 0.02／-0.11、q1_b 0.03／-0.08（上限 0.20／0.78）→ 通る
- 範囲内の変化（差>15の画素の割合）：違い1 42.9%、違い2 44.8%、違い3 40.8%（いずれも4%以上）
- 範囲外の差：2243画素（差>15）、範囲からの最大距離 12px（貼り戻しの縁のぼかし程度）
- 大きさ（画面幅に対する%、初級5〜6%）：違い1 5.12%、違い2 5.93%、違い3 4.85%（わずかに下。目安外と出る）
- 違い3のちょうちんは範囲の上端が安全帯（画面y54）に約5px入る（in_safe_y=false）。
- Vertex（画像API）の呼び出し：2回（元の絵1＋描き直し1）。記録 image_usage.jsonl

## 指示文
### images.style
A Japanese picture-book illustration in watercolor with clear dark ink outlines and CLEAR, warm, natural colors (not pale). Natural, hand-drawn, slightly rounded shapes; not geometric, not flat vector, not photorealistic. PORTRAIT-ISH composition, about 8:9. The painting fills the entire canvas edge to edge: no white border. The MAIN SUBJECT (a gentle elderly person busy with a task, drawn BIG) takes more than half of the picture, and the rest of the picture is the surrounding place, painted in full. 

### questions[0].prompt
Scene: a winter afternoon at a small taiyaki (fish-shaped waffle) street stall beside a snowy lane in Japan. An elderly Japanese man with a gentle smile (navy padded coat, white apron, gray knitted cap) stands behind the wooden stall counter and is turning taiyaki molds on a black iron griddle with a long metal tool; a little steam rises. On the counter near him are a tray of finished taiyaki, a ceramic batter bowl with a ladle, a metal teapot and a tea cup, and a paper bag holder. On a small shelf at the back of the stall stand a few tins and a kettle on a small charcoal stove. A plain blank blue cloth curtain hangs over the front of the stall, a paper lantern hangs from the stall's roof edge, and a wooden stool stands beside it. Behind the stall are snowy roofs of old houses and bare trees, and the lane is covered with snow with footprints. Winter only, soft bright daylight: no Christmas or New Year decorations, no summer items, no flowers. Everything rests on the counter, shelf, stool or ground, or hangs from a visible hook or roof edge. No letters, labels, numbers or writing anywhere (the curtain and lantern are plain). Do not use much red or orange; clothes are blue, navy, gray, green or brown. No animals.

### edit_prompt
Edit this illustration and make exactly these changes, each in its own place, and nothing else. Keep the same outlines, colors and style. Every change must be clearly visible. Do not move any object. Changes: (a) the brass kettle on the small charcoal stove at the right becomes bright green (same shape, same place); (b) the silver metal kettle standing at the left end of the wooden counter is removed completely, and the counter top and the snowy lane behind it continue naturally where it was; (c) the tall oval paper lantern hanging at the top becomes a perfectly round ball-shaped paper lantern (same color, same cord, same place).
（実行時は仕組みが style の後ろに BACKGROUND_RULE と NATURAL_RULE、edit には keep_alt／keep_remove を足す）

## ファイル
plan.json／q1_a.png／q1_b.png／answers.json／edits／sheet.jpg（上：左右の絵、下：答えの丸を付けた右の絵）／image_usage.jsonl
