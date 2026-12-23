'use strict';
// Khởi động: tìm kiếm, đổi giao diện sáng tối, điều hướng.
const VIEWS = {
  'tong-quan': viewHome, 'bo-loc': viewScreener, 'ban-do': viewMap, nganh: viewSectors, 'dong-tien': viewFlow,
  'tin-tuc': () => viewNews(''), 'noi-bo': () => viewNews('noi-bo'), lich: viewEvents, 'theo-doi': viewWatch, 'danh-muc': viewPortfolio,
};
function bindSearch() {
  const q = $('#q'), ul = $('#sugg'); let items = [], sel = 0;
  const mark = () => { $$('li', ul).forEach((li, i) => li.setAttribute('aria-selected', i === sel)); q.setAttribute('aria-activedescendant', items.length ? 'sg' + sel : ''); };
  const hide = () => { ul.hidden = true; q.setAttribute('aria-expanded', 'false'); };
  const show = () => {
    const t = fold(q.value.trim()); if (!t || !M) return hide();
    const T = t.toUpperCase(), key = s => s._f ??= fold(s.n + ' ' + s.nm);
    items = M.stocks.filter(s => s.c.startsWith(T)).sort((a, b) => a.c.length - b.c.length || (b.mc || 0) - (a.mc || 0))
      .concat(M.stocks.filter(s => !s.c.startsWith(T) && key(s).includes(t)).sort((a, b) => (b.mc || 0) - (a.mc || 0))).slice(0, 8);
    sel = 0; ul.hidden = false; q.setAttribute('aria-expanded', 'true');
    ul.innerHTML = items.length ? items.map((s, i) => `<li role="option" id="sg${i}" data-i="${i}"><b>${esc(s.c)}</b><span>${esc(s.n)} · ${esc(s.ex === 'UPCOM' ? 'UPCoM' : s.ex)}</span><em class="num ${pc(s.pct)}">${F.pct(s.pct)}</em></li>`).join('') : '<li class="none">Không có mã hoặc công ty nào khớp</li>';
    mark();
  };
  const go = s => { if (!s) return; location.hash = 'ma-' + s.c; q.value = ''; hide(); q.blur(); };
  q.oninput = show; q.onfocus = show;
  q.onkeydown = e => {
    if ((e.key === 'ArrowDown' || e.key === 'ArrowUp') && items.length) { e.preventDefault(); sel = (sel + (e.key === 'ArrowDown' ? 1 : -1) + items.length) % items.length; mark(); }
    if (e.key === 'Escape') hide();
  };
  $('#search').onsubmit = e => { e.preventDefault(); if (!M) return; show(); go(BY[q.value.trim().toUpperCase()] && sel === 0 ? BY[q.value.trim().toUpperCase()] : items[sel]); };
  ul.onpointerdown = e => { const li = e.target.closest('li[data-i]'); e.preventDefault(); if (li) go(items[+li.dataset.i]); };
  q.onblur = () => setTimeout(hide, 150);
  addEventListener('keydown', e => { if (e.key === '/' && !/^(INPUT|TEXTAREA|SELECT)$/.test(document.activeElement.tagName)) { e.preventDefault(); q.focus(); } });
}

// ---------- giao diện sáng, tối ----------
function bindTheme() {
  const b = $('#theme'), root = document.documentElement, isDark = () => root.dataset.theme ? root.dataset.theme === 'dark' : matchMedia('(prefers-color-scheme: dark)').matches;
  const label = () => { b.setAttribute('aria-label', isDark() ? 'Chuyển sang nền sáng' : 'Chuyển sang nền tối'); b.title = b.getAttribute('aria-label'); };
  b.onclick = () => { const t = isDark() ? 'light' : 'dark'; root.dataset.theme = t; try { localStorage.setItem('vnviz-theme', t); } catch {} };
  label(); return label;
}

// ---------- điều hướng ----------
// Mỗi mục trong lịch sử trình duyệt có một khoá, để bấm Quay lại thì về đúng chỗ đang đọc.
const seen = {}; let hkey = 0, hseq = 0;
try { history.scrollRestoration = 'manual'; } catch {}
// Nội dung tải dần làm trang dài ra, nên đặt lại vị trí vài lần, dừng ngay khi người dùng chạm vào trang.
function settle(y) {
  const k = hkey; let on = true; const off = () => { on = false; }, ev = ['wheel', 'touchstart', 'keydown', 'pointerdown'];
  ev.forEach(e => addEventListener(e, off, {passive: true, once: true}));
  for (const t of [0, 120, 350, 800]) setTimeout(() => { if (on && hkey === k) scrollTo(0, y); }, t);
}
function route(keep) {
  cleanup.forEach(f => f()); cleanup = []; $('#tip').hidden = true;
  const raw = location.hash.slice(1), cut = raw.indexOf('?'), qs = cut < 0 ? '' : raw.slice(cut + 1);
  let h = cut < 0 ? raw : raw.slice(0, cut); try { h = decodeURIComponent(h); } catch {} h = h || 'tong-quan';
  const y = scrollY, code = /^(ma|chi-so)-(.+)$/.exec(h), v = code ? code[1] : own(VIEWS, h) ? h : 'tong-quan', tab = v === 'noi-bo' ? 'tin-tuc' : v === 'chi-so' ? 'tong-quan' : v;
  let cur = null; $$('.tabs a').forEach(a => { if (a.dataset.v === tab) { a.setAttribute('aria-current', 'page'); cur = a; } else a.removeAttribute('aria-current'); });
  if (cur) { const n = cur.parentElement; n.scrollLeft = cur.offsetLeft - n.offsetLeft - (n.clientWidth - cur.offsetWidth) / 2; }
  try { v === 'ma' ? viewQuote(code[2].toUpperCase()) : v === 'chi-so' ? viewIndex(code[2].toUpperCase()) : VIEWS[v](qs); }
  catch (e) { console.error(e); app.innerHTML = '<div class="empty"><h1>Trang này gặp lỗi</h1><p>Tải lại trang. Nếu vẫn lỗi, dữ liệu lưu trên trình duyệt có thể đã hỏng.</p><button class="btn" id="fixs">Xoá thiết lập hiển thị và tải lại</button></div>';
    $('#fixs').onclick = () => { try { for (const k of ['vnviz-chart2', 'vnviz-scr2', 'vnviz-map', 'vnviz-flow', 'vnviz-news', 'vnviz-grp', 'vnviz-ev', 'vnviz-wst']) localStorage.removeItem(k); } catch {} location.reload(); }; }
  if (keep === true) return scrollTo(0, y);
  let st = null; try { st = history.state; } catch {}
  if (st && st.k in seen) { hkey = st.k; const to = seen[hkey]; settle(to); }
  else { hkey = 'k' + Date.now() + ++hseq; try { history.replaceState({k: hkey}, ''); } catch {} scrollTo(0, 0); }
}
addEventListener('scroll', () => { seen[hkey] = scrollY; }, {passive: true});

// Trang mở lâu: khi quay lại sau hơn 30 phút, hỏi máy chủ xem đã có dữ liệu mới chưa.
function watchFresh() {
  let tag = null, t0 = Date.now(); const ask = () => fetch('data/market.json', {method: 'HEAD', cache: 'no-cache'}).then(r => r.ok ? r.headers.get('etag') || r.headers.get('last-modified') : null).catch(() => null);
  ask().then(t => { tag = t; });
  document.addEventListener('visibilitychange', async () => {
    if (document.hidden || Date.now() - t0 < 18e5 || !tag) return; t0 = Date.now(); const t = await ask(); if (!t || t === tag || $('#fresh')) return;
    const b = document.createElement('button'); b.id = 'fresh'; b.textContent = 'Có dữ liệu mới, bấm để tải lại'; b.onclick = () => location.reload(); document.body.append(b);
  });
}
{
  bindSearch(); const label = bindTheme();
  const boot = () => load().then(() => {
    addEventListener('hashchange', () => route()); route(); watchFresh();
    new MutationObserver(() => { label(); route(true); }).observe(document.documentElement, {attributes: true, attributeFilter: ['data-theme']});
    matchMedia('(prefers-color-scheme: dark)').addEventListener('change', () => { label(); route(true); });
    document.fonts && document.fonts.ready.then(() => dispatchEvent(new Event('resize')));
  }).catch(e => { console.error(e); app.innerHTML = `<div class="empty"><h1>Không tải được dữ liệu thị trường</h1><p>Kiểm tra kết nối mạng rồi thử lại.</p><p><button class="btn" onclick="location.reload()">Tải lại trang</button></p></div>`; });
  boot();
}
