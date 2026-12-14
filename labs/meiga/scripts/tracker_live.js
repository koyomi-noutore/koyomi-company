// 進行表の「書き込める」部分（2026-12-15）：企画カードのレビュー（◎○✕・メモ・スワイプ）と、あなたのタスクの「済」。
// データは artifact の db：cards/<id>（Claudeが書く）、reviews/<id> と tasks/<id>（Ichiroがこのページで書く）。
(() => {
  const $ = (s, r = document) => r.querySelector(s);
  const el = (tag, cls, text) => { const e = document.createElement(tag); if (cls) e.className = cls; if (text != null) e.textContent = text; return e; };
  const RATES = [["x", "✕", "見ない"], ["o", "○", "見てもいい"], ["w", "◎", "見たい"]];
  const SYM = { x: "✕", o: "○", w: "◎" };
  let db = null, cards = [], reviews = {}, idx = 0, filter = "todo";
  const status = $("#lc-status"), deck = $("#lc-deck");

  function say(t, bad) { status.textContent = t; status.classList.toggle("bad", !!bad); }

  function list() {
    return cards.filter(c => filter === "all" ? true : filter === "todo" ? !reviews[c.id]?.rating : reviews[c.id]?.rating === filter);
  }

  function counts() {
    const n = cards.length, done = cards.filter(c => reviews[c.id]?.rating).length;
    $("#lc-count").textContent = n ? `レビュー済み ${done} / ${n}` : "まだカードがありません";
    $("#lc-meter").style.width = n ? (100 * done / n) + "%" : "0";
    for (const b of document.querySelectorAll(".lc-tab")) {
      const f = b.dataset.f;
      const k = f === "all" ? n : f === "todo" ? n - done : cards.filter(c => reviews[c.id]?.rating === f).length;
      b.querySelector("i").textContent = k;
      b.setAttribute("aria-pressed", String(f === filter));
    }
  }

  function render() {
    counts();
    const L = list();
    deck.replaceChildren();
    if (!cards.length) { deck.append(el("p", "mut", "企画カードはClaudeが用意中です。できたらここに並びます。")); return; }
    if (!L.length) { deck.append(el("p", "lc-empty", filter === "todo" ? "全部レビューしました。ありがとうございます。Claudeが次のカードを用意します。" : "このしるしのカードはありません。")); return; }
    if (idx >= L.length) idx = L.length - 1;
    if (idx < 0) idx = 0;
    const c = L[idx], r = reviews[c.id] || {};
    const card = el("article", "lc-card"); card.dataset.id = c.id;
    const top = el("div", "lc-top");
    top.append(el("span", "lc-no", `${c.batch ? "第" + c.batch + "弾 " : ""}No.${c.order}`), el("span", "lc-kind", c.kind || ""), el("span", "lc-pos", `${idx + 1} / ${L.length}`));
    card.append(top, el("p", "lc-work", c.work || ""));
    const t = el("h3", "lc-title", (c.titles || [])[0] || ""); card.append(t);
    if ((c.titles || [])[1]) card.append(el("p", "lc-title2", "別案：" + c.titles[1]));
    const th = el("div", "lc-box"); th.append(el("b", null, "サムネ"), el("p", null, c.thumb || "")); card.append(th);
    const hk = el("div", "lc-hook"); hk.append(el("b", null, "冒頭（実際の語り）"), el("p", null, c.hook || "")); card.append(hk);
    const ch = el("ol", "lc-ch");
    for (const x of c.chapters || []) {
      const li = el("li"); const h = el("div", "lc-chh");
      h.append(el("span", "lc-time", x.time || ""), el("b", null, x.head || ""));
      li.append(h, el("p", null, x.body || "")); ch.append(li);
    }
    card.append(el("h4", null, "あらすじ"), ch);
    if (c.why) { const w = el("div", "lc-box"); w.append(el("b", null, "当たると思う理由"), el("p", null, c.why)); card.append(w); }
    if (c.risk) { const w = el("div", "lc-box lc-risk"); w.append(el("b", null, "気をつけること"), el("p", null, c.risk)); card.append(w); }
    deck.append(card);

    // 下の操作バー
    const bar = $("#lc-bar"); bar.hidden = false;
    for (const b of bar.querySelectorAll(".lc-rate")) b.setAttribute("aria-pressed", String(r.rating === b.dataset.r));
    const note = $("#lc-note"); if (document.activeElement !== note) note.value = r.note || "";
    $("#lc-prev").disabled = idx === 0; $("#lc-next").disabled = idx >= L.length - 1;
    swipe(card, c.id);
  }

  async function save(id, patch) {
    if (!db) { say("保存できません（ページを開き直してください）", true); return; }
    const before = reviews[id] || {};
    reviews[id] = { ...before, ...patch, at: new Date().toISOString() };
    counts();
    try { await db.doc("reviews/" + id).set(reviews[id]); say("保存しました"); }
    catch (e) { reviews[id] = before; counts(); say("保存できませんでした。もう一度押してください", true); }
  }

  async function rate(v) {
    const L = list(), c = L[idx]; if (!c) return;
    const wasTodo = filter === "todo";
    await save(c.id, { rating: v });
    if (!wasTodo) idx = Math.min(idx + 1, list().length - 1);
    render(); window.scrollTo({ top: $("#cards").offsetTop - 8, behavior: "smooth" });
  }

  function swipe(card, id) {
    let x0 = null, y0 = 0, dx = 0, lock = null;
    card.addEventListener("pointerdown", e => { if (e.pointerType === "mouse") return; x0 = e.clientX; y0 = e.clientY; dx = 0; lock = null; });
    card.addEventListener("pointermove", e => {
      if (x0 == null) return; dx = e.clientX - x0; const dy = e.clientY - y0;
      if (!lock) lock = Math.abs(dx) > 12 && Math.abs(dx) > Math.abs(dy) * 1.5 ? "x" : (Math.abs(dy) > 12 ? "y" : null);
      if (lock === "x") { card.style.transform = `translateX(${dx}px) rotate(${dx / 40}deg)`; card.dataset.hint = dx > 60 ? "o" : dx < -60 ? "x" : ""; }
    });
    const end = () => {
      if (x0 == null) return; x0 = null; card.style.transform = ""; card.dataset.hint = "";
      if (lock === "x" && Math.abs(dx) > 90) rate(dx > 0 ? "o" : "x");
    };
    card.addEventListener("pointerup", end); card.addEventListener("pointercancel", end);
  }

  // 操作バーとタブ
  for (const [v, s, l] of RATES) {
    const b = el("button", "lc-rate r-" + v); b.dataset.r = v; b.type = "button";
    b.append(el("span", "lc-sym", s), el("span", "lc-lab", l)); b.addEventListener("click", () => rate(v));
    $("#lc-rates").append(b);
  }
  $("#lc-prev").addEventListener("click", () => { idx--; render(); });
  $("#lc-next").addEventListener("click", () => { idx++; render(); });
  let t = null;
  $("#lc-note").addEventListener("input", e => {
    clearTimeout(t); const c = list()[idx]; if (!c) return; const v = e.target.value;
    say("入力中…"); t = setTimeout(() => save(c.id, { note: v }), 900);
  });
  for (const b of document.querySelectorAll(".lc-tab")) b.addEventListener("click", () => { filter = b.dataset.f; idx = 0; render(); });

  // あなたのタスクの「済」
  const done = {};
  function paintTasks() {
    let left = 0;
    for (const li of document.querySelectorAll(".task[data-task]")) {
      const d = !!done[li.dataset.task]?.done; li.classList.toggle("is-done", d);
      const b = li.querySelector(".tk"); b.setAttribute("aria-pressed", String(d)); b.textContent = d ? "済" : "済にする";
      if (!d) left++;
    }
    const k = $("#task-left"); if (k) k.textContent = left;
  }
  for (const li of document.querySelectorAll(".task[data-task]")) {
    const b = el("button", "tk", "済にする"); b.type = "button";
    b.addEventListener("click", async () => {
      if (!db) { say("保存できません（ページを開き直してください）", true); return; }
      const id = li.dataset.task, v = !done[id]?.done, before = done[id];
      done[id] = { done: v, at: new Date().toISOString() }; paintTasks();
      try { await db.doc("tasks/" + id).set(done[id]); } catch (e) { done[id] = before; paintTasks(); alertless(); }
    });
    li.append(b);
  }
  function alertless() { const s = $("#task-status"); if (s) s.textContent = "保存できませんでした。もう一度押してください"; }

  // 読み込み
  render();
  const timer = setTimeout(() => say("読み込みに時間がかかっています。電波の良い所で開き直してください", true), 10000);
  (async () => {
    try { db = await window.claude?.use?.("db"); } catch (e) { db = null; }
    if (!db) { clearTimeout(timer); say("このページでは保存できません（claude.ai で開いてください）", true); return; }
    db.collection("cards").onSnapshot(s => {
      clearTimeout(timer);
      cards = s.docs.map(d => ({ id: d.id, ...d.data() })).sort((a, b) => (a.batch || 0) - (b.batch || 0) || (a.order || 0) - (b.order || 0));
      if (status.textContent.startsWith("読み込み")) say("");
      render();
    }, () => say("カードを読み込めませんでした", true));
    db.collection("reviews").onSnapshot(s => {
      for (const d of s.docs) reviews[d.id] = { ...d.data() };
      if (document.activeElement !== $("#lc-note")) render(); else counts();
    });
    db.collection("tasks").onSnapshot(s => { for (const d of s.docs) done[d.id] = { ...d.data() }; paintTasks(); });
  })();
})();
