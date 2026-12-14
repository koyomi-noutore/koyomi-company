"""進行表（Ichiroが見るだけのページ）を progress.json と レビュー待ち台本から作る。2026-12-04。
更新はClaudeだけが行う：progress.json を直す → このスクリプト → out/tracker/index.html を同じアーティファクトへ再公開。
使い方: python3 scripts/build_tracker.py
"""
import os, re, json, html

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
P = json.load(open(os.path.join(ROOT, "progress.json"), encoding="utf-8"))
E = html.escape

def scripts():
    doc = open(os.path.join(ROOT, P["review_doc"]), encoding="utf-8").read()
    out = []
    for m in re.finditer(r"^## (\d+)[ 　]+(.*?)\n(.*?)(?=^---|^## |\Z)", doc, re.S | re.M):
        no, title, body = m.groups()
        disc = re.search(r"発見[：:]\s*\*\*(.*?)\*\*", body)
        voice = re.search(r"### 声の原稿.*?```\n(.*?)```", body, re.S)
        if not voice: continue
        lines = [l for l in voice.group(1).split("\n")]
        out.append((no, title, disc.group(1) if disc else "", lines))
    return out

CLS = {"済": "done", "作業中": "doing", "待ち": "you", "未": "todo"}
LABEL = {"済": "済", "作業中": "作業中", "待ち": "あなたの番", "未": ""}

def links(t):
    """タスクに使う資料・動画・トークへのボタンと、コピーできるコマンド。"""
    a = "".join(f'<a class="go" href="{E(u)}"' + ('' if u.startswith('#') else ' target="_blank" rel="noopener"') + f'>{E(l)} →</a>' for l, u in t.get("links", []))
    c = "".join(f'<button class="cp" data-c="{E(x)}"><code>{E(x)}</code><span>コピー</span></button>' for x in t.get("copy", []))
    return (f'<div class="gos">{a}</div>' if a else "") + (f'<div class="cps">{c}</div>' if c else "")

tasks = "".join(f"""<li class="task" data-task="{E(t['id'])}"><span class="pri p{E(t['pri'])}">{E(t['pri'])}</span><div><b>{E(t['id'])}　{E(t['what'])}</b>
<p>{E(t['detail'])}</p><p class="due">期限：{E(t['due'])}</p>{links(t)}</div></li>""" for t in P["ichiro_tasks"])
head_row = "".join(f"<th>{E(s)}</th>" for s in P["stages"])
rows = "".join("<tr><td class='ep'><b>{}</b> {}</td>{}<td class='note'>{}</td></tr>".format(
    E(e["no"]), E(e["title"]),
    "".join(f"<td class='c {CLS[s]}' data-s='{E(st)}'><span>{LABEL[s]}</span></td>" for s, st in zip(e["s"], P["stages"])),
    E(e["note"])) for e in P["episodes"])
cnt = {CLS[k]: sum(e["s"].count(k) for e in P["episodes"]) for k in CLS}
done_eps = sum(1 for e in P["episodes"] if e["s"][3] == "済")
sc = scripts()
reviews = "".join(f"""<details><summary><b>{E(no)}</b>　{E(t)}</summary>
<p class="disc">発見：{E(d)}</p><div class="voice">{''.join('<p>' + E(l) + '</p>' if l.strip() else '<p class="gap"></p>' for l in ls)}</div></details>""" for no, t, d, ls in sc)
longs = "".join(f"<li><b>{E(l['title'])}</b>　<span class='tag'>{E(l['state'])}</span><p>{E(l['note'])}</p></li>" for l in P["long"])
ctasks = "".join(f"<li>{E(x)}</li>" for x in P["claude_tasks"])
logs = "".join(f"<li>{E(x)}</li>" for x in P["log"])
b = P["budget"]; pct = round(100 * b["spent"] / b["cap"])

CARDS_CSS = "<style>" + open(os.path.join(ROOT, "scripts", "tracker_live.css"), encoding="utf-8").read() + "</style>"
LIVE_JS = "<script>" + open(os.path.join(ROOT, "scripts", "tracker_live.js"), encoding="utf-8").read().replace("</", "<\\/") + "</script>"
page = f"""<!DOCTYPE html><html lang="ja"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>名画ショート 進行表</title>
<link rel="preconnect" href="https://fonts.googleapis.com"><link href="https://fonts.googleapis.com/css2?family=Zen+Kaku+Gothic+New:wght@500;700;900&display=swap" rel="stylesheet">
<style>
/* VOICE 仕事の掲示板：静かで、ひと目で「自分の番」が分かる
   IDEA 美術館の展示準備の進行ボード（作品ごとの札と工程）
   PICTURE 作品×工程の色の格子そのもの。あなたの番だけが朱色
   COLOUR 白地／墨／深い緑（済）／朱（あなたの番） TYPE Zen Kaku Gothic New
   LAYOUT 1画面目＝あなたのタスク。その下に格子、台本、長尺、費用 */
:root{{color-scheme:light dark;--bg:light-dark(#fbfbf9,#121513);--ink:light-dark(#151816,#e9ece9);--mut:light-dark(#5d6661,#a3aca7);--line:light-dark(#dfe3df,#2a302c);--card:light-dark(#fff,#1a1e1b);--g:light-dark(#1f5a4c,#5fb39c);--gs:light-dark(#d9ebe5,#1f3a32);--r:#d2452b;--rs:light-dark(#fde6e1,#3d1f19)}}
:root[data-theme=light]{{color-scheme:light}}:root[data-theme=dark]{{color-scheme:dark}}
*{{box-sizing:border-box;min-width:0}}body{{margin:0;background:var(--bg);color:var(--ink);font:16px/1.65 "Zen Kaku Gothic New","Hiragino Sans",sans-serif;overflow-x:clip}}
.band{{padding:clamp(24px,4vw,56px) max(5vw,16px);max-width:1240px;margin:0 auto}}h1{{font-size:clamp(30px,5vw,46px);line-height:1.1;margin:0 0 6px;font-weight:900}}h2{{font-size:26px;margin:0 0 14px}}
.scroll{{overflow-x:auto}}p{{margin:.2em 0}}.mut{{color:var(--mut);font-size:14px}}
@media (prefers-reduced-motion:reduce){{*,*::before,*::after{{animation:none!important;transition:none!important}}}}
</style></head><body>
<style>.top{{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1.6fr);gap:clamp(20px,4vw,48px);align-items:start}}
.big{{font-size:clamp(64px,10vw,120px);font-weight:900;line-height:1;color:var(--r)}}.tasks{{list-style:none;margin:0;padding:0;display:grid;gap:10px}}
.task{{display:flex;gap:12px;background:var(--card);border:1px solid var(--line);border-radius:10px;padding:12px 14px}}.task p{{font-size:15px;color:var(--mut)}}.task .due{{color:var(--ink);font-size:14px}}
.pri{{flex:none;width:30px;height:30px;border-radius:50%;display:grid;place-items:center;font-size:13px;font-weight:700;background:var(--gs);color:var(--g)}}.p高{{background:var(--r);color:#fff}}
@media(max-width:760px){{.top{{grid-template-columns:1fr}}}}</style>
<style>.gos{{display:flex;flex-wrap:wrap;gap:6px;margin-top:8px}}.go{{display:inline-flex;align-items:center;min-height:36px;padding:4px 12px;border-radius:18px;border:1px solid var(--g);color:var(--g);text-decoration:none;font-size:14px;font-weight:700}}.go:hover{{background:var(--gs)}}
.cps{{display:grid;gap:4px;margin-top:8px}}.cp{{display:flex;justify-content:space-between;gap:8px;align-items:center;width:100%;text-align:left;font:inherit;background:var(--bg);color:var(--ink);border:1px solid var(--line);border-radius:6px;padding:6px 10px;cursor:pointer;min-height:36px}}.cp code{{font-size:13px;overflow-wrap:anywhere}}.cp span{{flex:none;font-size:12px;color:var(--g)}}</style>
<script>document.addEventListener("click",async e=>{{const b=e.target.closest(".cp");if(!b)return;try{{await navigator.clipboard.writeText(b.dataset.c);b.querySelector("span").textContent="コピーしました"}}catch(_){{const r=document.createRange();r.selectNodeContents(b.querySelector("code"));const s=getSelection();s.removeAllRanges();s.addRange(r);b.querySelector("span").textContent="選択しました"}}}});</script>
<section class="band top"><div><h1>名画ショート 進行表</h1><p class="mut">更新：{E(P['updated'])}　Claudeが更新します。企画カードのレビューと、タスクの「済」はここで入力できます（スマホ可）</p>
<p style="margin-top:22px">あなたのタスク</p><div class="big">{len(P['ichiro_tasks'])}<span style="font-size:24px;color:var(--ink)"> 件</span></div>
<p class="mut">あなたのタスク 残り <b id="task-left">{len(P['ichiro_tasks'])}</b> 件 <span id="task-status"></span></p><p class="mut">工程で「あなたの番」：{cnt['you']}か所／完成 {done_eps} 本</p></div><ol class="tasks">{tasks}</ol></section>
{CARDS_CSS}<section class="band" id="cards"><h2>長尺の企画カード</h2>
<p class="mut">1枚ずつ読んで、◎見たい／○見てもいい／✕見ない を押すだけ。スマホは右にスワイプで○、左で✕。一言メモは自由に（自動で保存）。</p>
<div class="lc-head"><b id="lc-count">読み込み中…</b><div class="meter"><b id="lc-meter" style="width:0"></b></div>
<div class="lc-tabs" role="group" aria-label="表示"><button class="lc-tab" data-f="todo" type="button">未レビュー <i>0</i></button><button class="lc-tab" data-f="w" type="button">◎ <i>0</i></button><button class="lc-tab" data-f="o" type="button">○ <i>0</i></button><button class="lc-tab" data-f="x" type="button">✕ <i>0</i></button><button class="lc-tab" data-f="all" type="button">すべて <i>0</i></button></div></div>
<div id="lc-deck" aria-live="polite"></div>
<div id="lc-bar" class="lc-bar" hidden><div class="lc-rates" id="lc-rates"></div>
<textarea id="lc-note" rows="2" placeholder="一言メモ（例：題材は好き、タイトルが弱い）"></textarea>
<div class="lc-nav"><button id="lc-prev" type="button">← 前</button><span id="lc-status" class="mut" role="status"></span><button id="lc-next" type="button">次 →</button></div></div></section>

<style>table.g{{border-collapse:separate;border-spacing:3px;width:100%;font-size:14px}}.g th{{font-weight:500;color:var(--mut);text-align:left;padding:4px 6px;white-space:nowrap}}
.g td.ep{{white-space:nowrap;padding-right:10px}}.g td.c{{height:34px;border-radius:5px;text-align:center;font-size:12px;white-space:nowrap;padding:0 4px}}
.done{{background:var(--g);color:#fff}}.doing{{background:repeating-linear-gradient(135deg,var(--gs) 0 6px,transparent 6px 12px);color:var(--g);border:1px solid var(--g)}}
.you{{background:var(--rs);color:var(--r);border:2px solid var(--r);font-weight:700}}.todo{{background:var(--line)}}.g td.note{{color:var(--mut);font-size:13px;min-width:220px}}
.key{{display:flex;flex-wrap:wrap;gap:14px;font-size:14px;margin:0 0 12px}}.key i{{display:inline-block;width:16px;height:16px;border-radius:4px;vertical-align:-3px;margin-right:6px}}</style>
<section class="band"><h2>ショートの進み具合</h2>
<div class="key"><span><i class="done"></i>済</span><span><i class="doing"></i>Claude・本番側が作業中</span><span><i class="you"></i>あなたの番</span><span><i class="todo"></i>まだ</span></div>
<div class="scroll"><table class="g"><thead><tr><th>回</th>{head_row}<th>メモ</th></tr></thead><tbody>{rows}</tbody></table></div></section>
<style>details{{background:var(--card);border:1px solid var(--line);border-radius:10px;margin:0 0 8px}}summary{{cursor:pointer;padding:12px 14px;min-height:44px}}
.disc{{margin:0 14px 8px;color:var(--g);font-weight:700}}.voice{{margin:0 14px 14px;padding:12px 14px;border-left:3px solid var(--g);font-size:16px;line-height:1.9}}.voice .gap{{height:.6em}}</style>
<section class="band" id="reviews"><h2>レビュー待ちの台本（{len(sc)}本）</h2><p class="mut">声にする原稿そのものです（数字は読みやすいよう漢数字）。開いて読み、OK・直しをチャットで伝えてください。元の資料：{E(P['review_doc'])}</p>
<div style="margin-top:12px">{reviews}</div></section>
<style>.two{{display:grid;grid-template-columns:repeat(auto-fit,minmax(280px,1fr));gap:clamp(16px,3vw,40px)}}ul.l{{padding-left:1.2em;margin:0}}ul.l li{{margin:0 0 8px}}.tag{{font-size:13px;color:var(--g);border:1px solid var(--g);border-radius:20px;padding:1px 10px}}
.meter{{height:14px;border-radius:7px;background:var(--line);overflow:hidden;margin:8px 0}}.meter b{{display:block;height:100%;background:var(--g)}}</style>
<section class="band two"><div><h2>長尺</h2><ul class="l">{longs}</ul><h2 style="margin-top:28px">Claudeが進めていること</h2><ul class="l">{ctasks}</ul></div>
<div><h2>費用</h2><p><b style="font-size:28px">{b['spent']:,}円</b> ／ 上限 {b['cap']:,}円</p><div class="meter"><b style="width:{pct}%"></b></div><p class="mut">{E(b['note'])}</p>
<h2 style="margin-top:28px">更新の記録</h2><ul class="l mut">{logs}</ul></div></section>
{LIVE_JS}</body></html>"""
os.makedirs(os.path.join(ROOT, "out", "tracker"), exist_ok=True)
open(os.path.join(ROOT, "out", "tracker", "index.html"), "w", encoding="utf-8").write(page)
print("進行表:", os.path.join(ROOT, "out", "tracker", "index.html"), "台本", len(sc), "本")
