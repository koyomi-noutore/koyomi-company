// こよみ：Studio画面作業の道具（2026-12-27 事業部長）。
// 使い方：このファイルの中身を、そのまま Claude_Browser の javascript_tool に貼って1回実行する（KY が window に入る）。
// 貼る前に window.KY_AUTH = '<こよみのGoogleアカウントのメール>' を入れておく（2アカウント運用。2026-12-30）。
// その後は await KY.listRows('short') のように呼ぶ。studio.youtube.com のページで使うこと。
// eval・外部の<script>は Studio の決まり（Trusted Types）で使えないので、必ず中身を貼る。
(() => {
  const CH = 'UCF9COsXCDK8Wb-RKVb38S2A';
  const RAW = 'https://raw.githubusercontent.com/koyomi-noutore/koyomi-company/main/';
  // 待ち：画面が裏に隠れていると setTimeout が1分に1回まで遅くなるので、MessageChannel で回す。
  const mc = new MessageChannel(); const q = [];
  mc.port1.onmessage = () => { const f = q.shift(); f && f(); };
  const tick = () => new Promise(r => { q.push(r); mc.port2.postMessage(0); });
  const sleep = async ms => { const e = Date.now() + ms; while (Date.now() < e) await tick(); };
  const waitFor = async (fn, ms = 60000, step = 500) => {
    const e = Date.now() + ms;
    while (Date.now() < e) { try { const v = fn(); if (v) return v; } catch (_) {} await sleep(step); }
    return null;
  };
  const listUrl = tab => `https://studio.youtube.com/channel/${CH}/videos/${tab}?filter=%5B%5D&sort=%7B%22columnType%22%3A%22date%22%2C%22sortOrder%22%3A%22DESCENDING%22%7D` + (window.KY_AUTH ? '&authuser=' + encodeURIComponent(window.KY_AUTH) : '');

  // 同じページの中に iframe で Studio のページを開く（ページ移動でスクリプトが切れないように）。
  async function frame(path, fid = 'ky1') {
    let f = document.getElementById(fid); if (f) f.remove();
    f = document.createElement('iframe'); f.id = fid;
    f.style.cssText = 'position:fixed;left:0;top:0;width:1280px;height:900px;opacity:0.01;z-index:-1';
    document.body.appendChild(f);
    const au = window.KY_AUTH ? (path.includes('?') ? '&' : '?') + 'authuser=' + encodeURIComponent(window.KY_AUTH) : '';
    f.src = 'https://studio.youtube.com' + path + au;   // 2アカウントを同じブラウザで使うため、毎回アカウントを指定する
    await waitFor(() => f.contentDocument && f.contentDocument.readyState === 'complete' && f.contentDocument.body.innerText.length > 50, 90000);
    return f.contentDocument;
  }

  // 一覧（tab: 'short' か 'upload'＝長尺）。pages ページ分、新しい順に。
  async function listRows(tab = 'short', pages = 5) {
    const doc = await frame(`/channel/${CH}/videos/${tab}?filter=%5B%5D&sort=%7B%22columnType%22%3A%22date%22%2C%22sortOrder%22%3A%22DESCENDING%22%7D`, 'kylist');
    const out = [];
    for (let p = 0; p < pages; p++) {
      await waitFor(() => doc.querySelectorAll('ytcp-video-row').length, 30000);
      await sleep(1500);
      doc.querySelectorAll('ytcp-video-row').forEach(r => {
        const src = r.querySelector('img')?.src || '';
        out.push({
          id: (r.querySelector('a[href*="/video/"]')?.href || '').match(/video\/([\w-]{11})/)?.[1],
          date: r.querySelector('.tablecell-date')?.innerText.slice(0, 10),   // 例 2026/12/27
          vis: r.querySelector('.tablecell-visibility')?.innerText.trim(),   // 公開／公開予約／非公開
          title: r.querySelector('#video-title')?.textContent.trim(),
          views: r.querySelector('.tablecell-views')?.innerText.trim(),
          restrict: r.querySelector('.tablecell-restrictions')?.innerText.trim(),
          thumb: src.split('?')[0].split('/').pop(),   // mq1/mq2/mq3.jpg＝自動の途中の画面、mqdefault.jpg（?v=）＝差し替え済み
        });
      });
      const n = doc.querySelector('#navigate-after');
      if (!n || n.getAttribute('aria-disabled') === 'true') break;
      n.click(); await sleep(3000);
    }
    return out.filter(x => x.id);
  }

  // 編集ページを開く
  const edit = (id, fid = 'kyedit') => frame(`/video/${id}/edit`, fid);
  const save = async doc => {
    const b = await waitFor(() => doc.querySelector('ytcp-button#save')?.getAttribute('aria-disabled') === 'false' && doc.querySelector('ytcp-button#save'), 240000, 1000);
    if (!b) return 'nosave-enable';
    b.click();
    return (await waitFor(() => doc.querySelector('ytcp-button#save')?.getAttribute('aria-disabled') === 'true', 240000, 1000)) ? 'saved' : 'savetimeout';
  };

  // サムネの差し替え（ショートは縦の画像。API では縦が変わらないので必ずこれで）。path はリポジトリ内のパス。
  async function setThumbnail(id, path) {
    const doc = await edit(id);
    const inp = await waitFor(() => doc.querySelector('input#file-loader'), 90000);
    if (!inp) return 'noload';
    await sleep(3000);
    const b = await (await fetch(RAW + path)).blob();
    const dt = new DataTransfer(); dt.items.add(new File([b], 'thumb0.jpg', { type: 'image/jpeg' }));
    inp.files = dt.files; inp.dispatchEvent(new Event('change', { bubbles: true }));
    return save(doc);
  }

  // 関連動画（ショートの左下のリンク）。読むだけ。
  async function getRelated(id) {
    const doc = await edit(id);
    const p = await waitFor(() => doc.querySelector('ytcp-shorts-content-links-picker'), 90000);
    if (!p) return null;
    return p.innerText.replace(/\s+/g, ' ').replace(/^関連動画\s*/, '').trim();   // 空なら未設定
  }

  // 関連動画を設定する。title は一覧に出る長尺のタイトル（完全一致）。CEOが設定済みなら触らない（呼ぶ前に getRelated で確かめる）。
  async function setRelated(id, title) {
    const doc = await edit(id);
    const p = await waitFor(() => doc.querySelector('ytcp-shorts-content-links-picker'), 90000);
    if (!p) return 'noload';
    (p.querySelector('ytcp-dropdown-trigger') || p).click();
    const card = await waitFor(() => [...doc.querySelectorAll('ytcp-entity-card[role=option]')].find(c => (c.getAttribute('aria-label') || '').startsWith(title)), 30000);
    if (!card) { [...doc.querySelectorAll('ytcp-dialog #close-button')].forEach(b => b.click()); return 'not-in-list'; }
    card.click(); await sleep(2000);
    const dlg = [...doc.querySelectorAll('ytcp-dialog')].find(x => /特定の動画の選択/.test(x.innerText) && x.querySelector('tp-yt-paper-dialog')?.style.display !== 'none');
    if (dlg) [...dlg.querySelectorAll('ytcp-button')].find(b => /完了|保存|選択/.test(b.innerText))?.click();
    await sleep(1500);
    if (!p.innerText.includes(title.slice(0, 10))) return 'not-set';
    return save(doc);
  }

  // 長尺の表示回数・クリック率など（公開からの累計。アナリティクス → リーチ）。読むだけ。
  async function readReach(id) {
    const doc = await frame(`/video/${id}/analytics/tab-reach_viewers/period-default`, 'kyreach');
    const t = await waitFor(() => { const s = doc.body.innerText.replace(/\n+/g, ' | '); return /サムネイルのクリック率 \| [\d.]+%/.test(s) && s; }, 90000);
    if (!t) return null;
    const g = re => (t.match(re) || [])[1] || null;
    return {
      id,
      impressions: g(/サムネイルのインプレッション \| ([\d,]+)/),   // 公開からの累計
      ctr: g(/サムネイルのクリック率 \| ([\d.]+)%/),
      views: g(/視聴回数 \| ([\d,]+)/),
      avgView: g(/平均視聴時間 \| ([\d:]+)/),
      browse: g(/ブラウジング機能 \| ([\d.]+)%/), suggested: g(/関連動画 \| ([\d.]+)%/),   // 見つけた方法の割合
      raw: t.slice(0, 600),   // 読めなかったときに見る
    };
  }

  // ショートの見られ方（概要）。読むだけ。
  async function readShort(id) {
    const doc = await frame(`/video/${id}/analytics/tab-overview/period-default`, 'kyshort');
    const t = await waitFor(() => { const s = doc.body.innerText.replace(/\n+/g, ' | '); return /ショート フィード|視聴を継続|データ不足/.test(s) && /視聴回数 \| [\d,]+/.test(s) && s; }, 90000);   // 公開直後は「視聴を継続」が出ないことがある（stayed は null）
    if (!t) return null;
    const g = re => (t.match(re) || [])[1] || null;
    return { id, views: g(/視聴回数 \| ([\d,]+) \|/), stayed: g(/([\d.]+)% \| 視聴を継続/), feed: g(/ショート フィード \| ([\d.]+)%/), subs: g(/チャンネル登録者数 \| ([+\-\d,]+)/) };
  }

  window.KY = { sleep, waitFor, frame, listRows, edit, setThumbnail, getRelated, setRelated, readReach, readShort, listUrl };
  return 'KY ready: ' + Object.keys(window.KY).join(', ');
})();
