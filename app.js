{
'use strict';
// ---------- tiện ích ----------
const $ = (s, r = document) => r.querySelector(s);
const app = $('#app');
const esc = v => String(v ?? '').replace(/[&<>"']/g, c => ({'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'}[c]));
const NF = d => new Intl.NumberFormat('vi-VN', {minimumFractionDigits: d, maximumFractionDigits: d});
const n0 = NF(0), n1 = NF(1), n2 = NF(2);
const F = {
  p: v => v == null ? '—' : n2.format(v),
  n2: v => v == null ? '—' : n2.format(v),
  n1: v => v == null ? '—' : n1.format(v),
  int: v => v == null ? '—' : n0.format(v),
  pct: v => v == null ? '—' : (v > 0 ? '+' : '') + n2.format(v) + '%',
  pc1: v => v == null ? '—' : n1.format(v) + '%',
  vol: v => v == null ? '—' : v >= 1e9 ? n2.format(v / 1e9) + ' tỷ' : v >= 1e6 ? n2.format(v / 1e6) + ' tr' : v >= 1e3 ? n1.format(v / 1e3) + ' N' : n0.format(v),
  vnd: v => v == null ? '—' : n0.format(v) + ' đ',
  money: v => v == null ? '—' : (v < 0 ? '−' : v > 0 ? '+' : '') + F.vol(Math.abs(v)),
  ty: v => v == null ? '—' : n1.format(v / 1e9),
};
const pc = v => v == null || v === 0 ? 'ref' : v > 0 ? 'up' : 'dn';
const bc = s => !s.p || !s.ref ? 'ref' : s.ce && s.p >= s.ce ? 'ce' : s.fl && s.p <= s.fl ? 'fl' : s.p > s.ref ? 'up' : s.p < s.ref ? 'dn' : 'ref';
const fold = t => String(t).normalize('NFD').replace(/[̀-ͯ]/g, '').replace(/đ/gi, 'd').toLowerCase();
const store = {get(k, d) { try { return JSON.parse(localStorage.getItem(k)) ?? d; } catch { return d; } }, set(k, v) { try { localStorage.setItem(k, JSON.stringify(v)); } catch {} }};
const probe = document.createElement('span'); probe.hidden = true; document.body.append(probe);
const col = c => { probe.className = c; probe.hidden = false; const v = getComputedStyle(probe).color; probe.hidden = true; return v; };
const fmtDate = d => d ? d.slice(8, 10) + '/' + d.slice(5, 7) + '/' + d.slice(0, 4) : '—';

let M = null, BY = {}, cleanup = [];
const hist = {};
const loadHist = c => hist[c[0]] ??= fetch('data/hist/' + c[0] + '.json').then(r => r.json());
// Lịch sử đầy đủ (từ 2013) của một mã; nếu thiếu file thì dùng bản 1 năm.
const full = {};
const okJson = r => r.ok ? r.json() : Promise.reject(new Error(r.status));
const fullGrp = {};  // file gộp theo 2 ký tự đầu của mã: {MÃ: lịch sử theo cột}
const loadFull = c => full[c] ??= (fullGrp[c.slice(0, 2)] ??= fetch('data/full/' + c.slice(0, 2) + '.json').then(okJson))
  .then(g => { if (!g[c]) throw new Error('thiếu ' + c); return window.VNLib.decodeFull(g[c]); })
  .catch(() => loadHist(c).then(h => h[c] || []));
let idxFull = null;
const loadIdx = () => idxFull ??= fetch('data/full/_indices.json').then(okJson).then(o => o.VNINDEX || [])
  .catch(() => (M.indices.VNINDEX && M.indices.VNINDEX.hist) || []);
const holders = {};
const loadHolders = c => holders[c[0]] ??= fetch('data/holders/' + c[0] + '.json').then(r => r.ok ? r.json() : {}).catch(() => ({}));
function onResize(el, fn) { const ro = new ResizeObserver(() => fn()); ro.observe(el); cleanup.push(() => ro.disconnect()); }

// ---------- tải dữ liệu có tiến trình ----------
async function load() {
  const r = await fetch('data/market.json');
  const rd = r.body.getReader(); const parts = []; let got = 0; const est = 1.2e6;
  for (;;) {
    const {done, value} = await rd.read(); if (done) break;
    parts.push(value); got += value.length;
    $('#lp').style.width = Math.min(95, got / est * 100) + '%';
    $('#lt').textContent = n0.format(got / 1024) + ' KB';
  }
  const buf = new Uint8Array(got); let o = 0; for (const p of parts) { buf.set(p, o); o += p.length; }
  M = JSON.parse(new TextDecoder().decode(buf));
  M.signals = M.signals || {};
  FILTERS.find(f => f.id === 'sig').opts = Object.entries(M.signals).map(([k, l]) => [l, s => (s.sig || []).includes(k)]);
  for (const s of M.stocks) { BY[s.c] = s; s.fnetMc = s.mc > 0 && s.fnet != null ? s.fnet / (s.mc * 1e9) * 100 : null; }
}

// ---------- treemap (squarified) ----------
function squarify(vals, x, y, w, h) {
  const out = []; let i = 0;
  const worst = (sum, mx, mn, s) => Math.max(s * s * mx / (sum * sum), sum * sum / (s * s * mn));
  while (i < vals.length) {
    const s = Math.min(w, h); let sum = vals[i], mx = vals[i], mn = vals[i], j = i + 1, best = worst(sum, mx, mn, s);
    while (j < vals.length) {
      const v = vals[j], ns = sum + v, wr = worst(ns, Math.max(mx, v), Math.min(mn, v), s);
      if (wr > best) break; sum = ns; mx = Math.max(mx, v); mn = Math.min(mn, v); best = wr; j++;
    }
    if (w >= h) { const cw = h ? sum / h : 0; let yy = y; for (let k = i; k < j; k++) { const hh = cw ? vals[k] / cw : 0; out.push([x, yy, cw, hh]); yy += hh; } x += cw; w -= cw; }
    else { const ch = w ? sum / w : 0; let xx = x; for (let k = i; k < j; k++) { const ww = ch ? vals[k] / ch : 0; out.push([xx, y, ww, ch]); xx += ww; } y += ch; h -= ch; }
    i = j;
  }
  return out;
}
const METRICS = {pct: ['1 phiên', 4], perfW: ['1 tuần', 8], perfM: ['1 tháng', 15], perfQ: ['3 tháng', 25], perfYTD: ['Từ đầu năm', 40], perfY: ['1 năm', 50],
  fnetMc: ['Khối ngoại ròng phiên', .05, s => F.money(s.fnet), t => n2.format(t) + '%']};
const mlabel = (m, s) => (METRICS[m][2] || (x => F.pct(x[m])))(s);
const mix = (a, b, t) => a.map((v, i) => Math.round(v + (b[i] - v) * t));
function heat(v, cap, s, metric) {
  if (metric === 'pct' && s) { const c = bc(s); if (c === 'ce') return 'rgb(150,45,190)'; if (c === 'fl') return 'rgb(14,128,170)'; }
  if (v == null) return 'rgb(70,72,78)';
  const t = Math.max(-1, Math.min(1, v / cap)), z = [64, 67, 74];
  const c = t >= 0 ? (t < .5 ? mix(z, [22, 120, 68], t * 2) : mix([22, 120, 68], [30, 190, 100], t * 2 - 1))
                   : (t > -.5 ? mix(z, [140, 34, 40], -t * 2) : mix([140, 34, 40], [236, 60, 64], -t * 2 - 1));
  return `rgb(${c})`;
}
function scaleHTML(metric) {
  const cap = METRICS[metric][1], st = [-1, -.66, -.33, 0, .33, .66, 1];
  return '<div class="scale" aria-label="Thang màu">' + st.map(t => `<i style="background:${heat(t * cap, cap)}">${(t > 0 ? '+' : '') + (METRICS[metric][3] || (x => n0.format(x) + '%'))(t * cap)}</i>`).join('') + '</div>';
}
function drawMap(cv, list, metric, compact) {
  const dpr = devicePixelRatio || 1, W = cv.clientWidth, H = cv.clientHeight;
  if (!W || !H) return;
  cv.width = W * dpr; cv.height = H * dpr;
  const g = cv.getContext('2d'); g.setTransform(dpr, 0, 0, dpr, 0, 0);
  g.fillStyle = col('mapbg'); g.fillRect(0, 0, W, H);
  const cap = METRICS[metric][1], hits = [];
  const secs = {};
  for (const s of list) if (s.mc > 0) (secs[s.sec] ??= []).push(s);
  const sl = Object.entries(secs).map(([k, a]) => [k, a.sort((x, y) => y.mc - x.mc), a.reduce((t, s) => t + s.mc, 0)]).sort((a, b) => b[2] - a[2]);
  const tot = sl.reduce((t, x) => t + x[2], 0);
  const rs = squarify(sl.map(x => x[2] / tot * W * H), 0, 0, W, H);
  g.textAlign = 'center'; g.textBaseline = 'middle';
  sl.forEach(([name, arr, sum], i) => {
    let [x, y, w, h] = rs[i];
    const head = h > 44 && w > 70 ? 16 : 0;
    if (head) { g.fillStyle = col('maphead'); g.font = '600 11px "Be Vietnam Pro",sans-serif'; g.textAlign = 'left'; g.fillText(fit(g, name.toUpperCase(), w - 8), x + 4, y + 9); g.textAlign = 'center'; }
    const ix = x + 1, iy = y + head + 1, iw = Math.max(0, w - 2), ih = Math.max(0, h - head - 2);
    const r2 = squarify(arr.map(s => s.mc / sum * iw * ih), ix, iy, iw, ih);
    arr.forEach((s, k) => {
      const [a, b, c, d] = r2[k];
      g.fillStyle = heat(s[metric], cap, s, metric); g.fillRect(a, b, c, d);
      g.strokeStyle = col('mapbg'); g.lineWidth = 1; g.strokeRect(a + .5, b + .5, c - 1, d - 1);
      hits.push([a, b, c, d, s]);
      const fs = Math.min(compact ? 22 : 30, (c - 4) / (s.c.length * .8), d / 2.2);
      if (fs >= 8) {
        g.fillStyle = '#fff'; g.font = `700 ${fs}px "Be Vietnam Pro",sans-serif`;
        const two = d > fs * 2.6 && fs >= 10;
        g.fillText(s.c, a + c / 2, b + d / 2 - (two ? fs * .45 : 0));
        if (two) { g.font = `500 ${Math.max(9, fs * .55)}px "Be Vietnam Pro",sans-serif`; g.fillText(mlabel(metric, s), a + c / 2, b + d / 2 + fs * .6); }
      }
    });
  });
  cv._hits = hits;
}
function fit(g, t, w) { if (g.measureText(t).width <= w) return t; while (t.length > 1 && g.measureText(t + '…').width > w) t = t.slice(0, -1); return t + '…'; }
function bindMap(cv, metricFn) {
  const tip = $('#tip');
  const at = e => { const r = cv.getBoundingClientRect(), x = e.clientX - r.left, y = e.clientY - r.top; if (cv._find) return cv._find(x, y); return (cv._hits || []).find(h => x >= h[0] && x < h[0] + h[2] && y >= h[1] && y < h[1] + h[3]); };
  cv.onmousemove = e => {
    const h = at(e); if (!h) { tip.hidden = true; return; }
    const s = h[4], m = metricFn();
    const peers = M.stocks.filter(p => p.ind === s.ind && p.mc > 0).sort((a, b) => b.mc - a.mc).slice(0, 10);
    if (!peers.includes(s)) peers.push(s);
    tip.innerHTML = `<h3>${esc(s.c)} <span class="muted">${esc(s.ex)}</span></h3><div class="muted">${esc(s.n)}<br>${esc(s.sec)} › ${esc(s.ind)}</div>
      <table><tbody>${peers.map(p => `<tr class="${p === s ? 'me' : ''}"><td>${esc(p.c)}</td><td class="num ${bc(p)}">${F.p(p.p)}</td><td class="num ${pc(p[m])}">${mlabel(m, p)}</td></tr>`).join('')}</tbody></table>`;
    tip.hidden = false;
    const tw = tip.offsetWidth, th = tip.offsetHeight;
    tip.style.left = Math.min(innerWidth - tw - 8, e.clientX + 16) + 'px';
    tip.style.top = Math.max(8, Math.min(innerHeight - th - 8, e.clientY + 16)) + 'px';
  };
  cv.onmouseleave = () => { tip.hidden = true; };
  cv.onclick = e => { const h = at(e); if (h) location.hash = 'ma-' + h[4].c; };
  cleanup.push(() => { tip.hidden = true; });
}

// ---------- TỔNG QUAN ----------
const INAME = {VNINDEX: 'VN-Index', VN30: 'VN30', HNX: 'HNX-Index', UPCOM: 'UPCoM-Index'};
function spark(h) {
  const a = h.slice(-120).map(x => x[1]), mn = Math.min(...a), mx = Math.max(...a), n = a.length;
  const pts = a.map((v, i) => `${(i / (n - 1) * 200).toFixed(1)},${(46 - (v - mn) / (mx - mn || 1) * 42).toFixed(1)}`).join(' ');
  const up = a[n - 1] >= a[0];
  return `<svg viewBox="0 0 200 48" preserveAspectRatio="none" aria-hidden="true"><polyline points="${pts}" fill="none" stroke="currentColor" class="${up ? 'up' : 'dn'}" stroke-width="1.6" vector-effect="non-scaling-stroke"/></svg>`;
}
function miniTable(title, rows, valKey, valFmt, valHead) {
  return `<section class="panel"><h2>${title}</h2>${rows.length ? `<table><thead><tr><th>Mã</th><th class="num">Giá</th><th class="num">%</th><th class="num">${valHead}</th></tr></thead><tbody>${rows.map(s =>
    `<tr data-c="${esc(s.c)}"><td class="code"><a href="#ma-${esc(s.c)}">${esc(s.c)}</a></td><td class="num ${bc(s)}">${F.p(s.p)}</td><td class="num ${pc(s.pct)}">${F.pct(s.pct)}</td><td class="num">${valFmt(s[valKey])}</td></tr>`).join('')}</tbody></table>` : '<p class="empty">Không có mã nào hôm nay</p>'}</section>`;
}
function viewHome() {
  const S = M.stocks, traded = S.filter(s => s.vol > 0 && s.p), liq = traded.filter(s => (s.avgVol || 0) >= 100000);
  const top = (a, f, n = 8) => [...a].sort(f).slice(0, n);
  const br = {ce: 0, up: 0, ref: 0, dn: 0, fl: 0}; for (const s of traded) br[bc(s)]++;
  const brN = traded.length || 1;
  const BRN = {ce: 'Trần', up: 'Tăng', ref: 'Đứng giá', dn: 'Giảm', fl: 'Sàn'};
  const sec = {}; for (const s of traded) if (s.mc > 0 && s.sec !== 'Khác') { const o = sec[s.sec] ??= [0, 0]; o[0] += s.mc * s.pct; o[1] += s.mc; }
  const secs = Object.entries(sec).map(([k, [a, b]]) => [k, a / b]).sort((a, b) => b[1] - a[1]);
  const smax = Math.max(...secs.map(x => Math.abs(x[1])), .5);
  const vn = M.indices.VNINDEX;
  const headline = !vn ? 'Thị trường hôm nay' : `VN-Index ${vn.pct >= 0 ? 'tăng' : 'giảm'} ${n2.format(Math.abs(vn.pct))}% ${vn.pct >= 0 ? 'lên' : 'xuống'} ${n2.format(vn.close)} điểm`;
  app.innerHTML = `
  <h1>${esc(headline)}, ${br.up + br.ce} mã tăng và ${br.dn + br.fl} mã giảm</h1>
  <div class="grid idx">${['VNINDEX', 'VN30', 'HNX', 'UPCOM'].filter(k => M.indices[k] && window.VNLib.idxState(M.indices[k].date, M.asOf) !== 'off').map(k => { const x = M.indices[k], old = window.VNLib.idxState(x.date, M.asOf) === 'stale'; return `
    <div class="panel icard"${old ? ' style="opacity:.6"' : ''}><span class="nm">${INAME[k]}${old ? ` <small class="muted">phiên ${x.date.slice(8, 10)}/${x.date.slice(5, 7)}</small>` : ''}</span><span class="num ${pc(x.pct)}">${F.pct(x.pct)}</span>
    <span class="v">${n2.format(x.close)}</span><span class="num ${pc(x.chg)}">${(x.chg > 0 ? '+' : '') + n2.format(x.chg)}</span>
    ${spark(x.hist)}<span class="br muted"><span class="up">▲ ${x.adv ?? '—'}</span> · <span class="ref">■ ${x.unch ?? '—'}</span> · <span class="dn">▼ ${x.dec ?? '—'}</span> · GTGD ${F.int((x.val || 0) / 1e9)} tỷ</span></div>`; }).join('')}</div>
  <div class="grid home">
    <section class="panel mappanel"><div class="mapbar"><h2 style="margin:0">Bản đồ sàn HOSE, phiên ${fmtDate(M.asOf)}</h2>${scaleHTML('pct')}</div>
      <div class="fig"><canvas id="hm" aria-label="Bản đồ nhiệt cổ phiếu HOSE theo ngành"></canvas></div>
      <p class="muted" style="margin:6px 0 0;font-size:13px">Diện tích ô theo vốn hoá, màu theo % thay đổi trong phiên. Tím là trần, xanh lam là sàn. Bấm vào một ô để xem chi tiết mã. <a href="#ban-do">Mở bản đồ đầy đủ</a></p></section>
    <div class="grid" style="align-content:start">
      <section class="panel"><h2>Độ rộng thị trường, ${n0.format(traded.length)} mã có giao dịch</h2>
        <div class="breadth">${Object.keys(br).map(k => `<i class="${k}" style="width:${br[k] / brN * 100}%;background:currentColor" title="${BRN[k]}: ${br[k]}"></i>`).join('')}</div>
        <div class="legend">${Object.keys(br).map(k => `<span><b class="${k}" style="background:currentColor"></b>${BRN[k]} ${br[k]}</span>`).join('')}</div></section>
      <section class="panel"><h2>Ngành, % thay đổi theo vốn hoá</h2>${secs.map(([k, v]) => { const w = Math.abs(v) / smax * 50; return `
        <div class="srow"><span title="${esc(k)}">${esc(k)}</span><span class="t"><i class="${pc(v)}" style="background:currentColor;width:${w}%;left:${v >= 0 ? 50 : 50 - w}%"></i></span><span class="num ${pc(v)}">${F.pct(v)}</span></div>`; }).join('')}</section>
    </div>
  </div>
  <section class="panel" style="margin-top:14px"><h2>Tín hiệu kỹ thuật phiên ${fmtDate(M.asOf)}</h2><div class="sigs">${Object.entries(M.signals).map(([k, l]) => { const n = S.filter(s => (s.sig || []).includes(k)).length; return `<button class="btn" data-sig="${esc(k)}" ${n ? '' : 'disabled'}><span>${esc(l)}</span><b>${n}</b></button>`; }).join('')}</div></section>
  <div class="grid sig">
    ${miniTable('Tăng mạnh nhất', top(liq, (a, b) => b.pct - a.pct), 'vol', F.vol, 'KL')}
    ${miniTable('Giảm mạnh nhất', top(liq, (a, b) => a.pct - b.pct), 'vol', F.vol, 'KL')}
    ${miniTable('Giá trị giao dịch lớn nhất', top(traded, (a, b) => b.val - a.val), 'val', v => F.vol(v), 'GTGD')}
    ${miniTable('Khối ngoại mua ròng', top(traded.filter(s => s.fnet > 0), (a, b) => b.fnet - a.fnet), 'fnet', F.money, 'NN ròng')}
    ${miniTable('Khối ngoại bán ròng', top(traded.filter(s => s.fnet < 0), (a, b) => a.fnet - b.fnet), 'fnet', F.money, 'NN ròng')}
    ${miniTable('Khối lượng đột biến', top(liq.filter(s => s.relVol), (a, b) => b.relVol - a.relVol), 'relVol', v => n1.format(v) + '×', 'KL/TB20')}
    ${miniTable('Đỉnh 52 tuần mới', top(liq.filter(s => s.p >= s.hi52 * .995), (a, b) => b.pct - a.pct), 'hi52', F.p, 'Đỉnh 52T')}
    ${miniTable('Đáy 52 tuần mới', top(liq.filter(s => s.p <= s.lo52 * 1.005), (a, b) => a.pct - b.pct), 'lo52', F.p, 'Đáy 52T')}
    ${miniTable('Quá mua, RSI trên 70', top(liq.filter(s => s.rsi > 70), (a, b) => b.rsi - a.rsi), 'rsi', F.n1, 'RSI')}
    ${miniTable('Quá bán, RSI dưới 30', top(liq.filter(s => s.rsi < 30), (a, b) => a.rsi - b.rsi), 'rsi', F.n1, 'RSI')}
  </div>`;
  const cv = $('#hm'), hose = S.filter(s => s.ex === 'HOSE');
  onResize(cv, () => drawMap(cv, hose, 'pct', true));
  bindMap(cv, () => 'pct');
  app.querySelectorAll('[data-sig]').forEach(b => b.onclick = () => { scr.f = {sig: M.signals[b.dataset.sig]}; scr.page = 0; store.set('vnviz-scr', scr); location.hash = 'bo-loc'; });
  rowLinks();
}
function rowLinks() {
  app.querySelectorAll('tbody tr[data-c]').forEach(tr => tr.onclick = e => { if (e.target.closest('a,button,input')) return; location.hash = 'ma-' + tr.dataset.c; });
  app.querySelectorAll('button.star[data-w]').forEach(b => b.onclick = () => { togW(b.dataset.w); starBtn(b); });
}
let watch = store.get('vnviz-watch', []);
if (!Array.isArray(watch)) watch = [];
const isW = c => watch.includes(c);
function togW(c) { watch = store.get('vnviz-watch', watch); if (!Array.isArray(watch)) watch = []; watch = isW(c) ? watch.filter(x => x !== c) : [...watch, c]; store.set('vnviz-watch', watch); }
function starBtn(b) { const on = isW(b.dataset.w); b.setAttribute('aria-pressed', on); b.setAttribute('aria-label', (on ? 'Bỏ theo dõi ' : 'Theo dõi ') + b.dataset.w); b.querySelector('span').textContent = on ? '★' : '☆'; }
const star = c => `<button class="star" data-w="${esc(c)}" aria-pressed="${isW(c)}" aria-label="${isW(c) ? 'Bỏ theo dõi' : 'Theo dõi'} ${esc(c)}"><span>${isW(c) ? '★' : '☆'}</span></button>`;

// ---------- BỘ LỌC ----------
const R = (key, opts) => ({key, opts});
const FILTERS = [
  {id: 'ex', l: 'Sàn', opts: [['HOSE', s => s.ex === 'HOSE'], ['HNX', s => s.ex === 'HNX'], ['UPCOM', s => s.ex === 'UPCOM']]},
  {id: 'sec', l: 'Ngành', dyn: 'sec'},
  {id: 'ind', l: 'Nhóm ngành', dyn: 'ind'},
  {id: 'mc', l: 'Vốn hoá', opts: [['Rất lớn, trên 100.000 tỷ', s => s.mc > 1e5], ['Lớn, 10.000–100.000 tỷ', s => s.mc >= 1e4 && s.mc <= 1e5], ['Vừa, 1.000–10.000 tỷ', s => s.mc >= 1e3 && s.mc < 1e4], ['Nhỏ, 100–1.000 tỷ', s => s.mc >= 100 && s.mc < 1e3], ['Siêu nhỏ, dưới 100 tỷ', s => s.mc < 100], ['Trên 1.000 tỷ', s => s.mc >= 1e3], ['Trên 10.000 tỷ', s => s.mc >= 1e4]]},
  {id: 'p', l: 'Giá (nghìn đ)', opts: [['Dưới 5', s => s.p < 5], ['5–10', s => s.p >= 5 && s.p < 10], ['10–20', s => s.p >= 10 && s.p < 20], ['20–50', s => s.p >= 20 && s.p < 50], ['Trên 50', s => s.p >= 50], ['Trên 10', s => s.p >= 10]]},
  {id: 'pct', l: 'Thay đổi phiên', opts: [['Tăng', s => s.pct > 0], ['Giảm', s => s.pct < 0], ['Tăng trên 2%', s => s.pct > 2], ['Tăng trên 5%', s => s.pct > 5], ['Giảm quá 2%', s => s.pct < -2], ['Giảm quá 5%', s => s.pct < -5], ['Tăng trần', s => bc(s) === 'ce'], ['Giảm sàn', s => bc(s) === 'fl']]},
  {id: 'av', l: 'KL trung bình 20 phiên', opts: [['Trên 50 nghìn', s => s.avgVol > 5e4], ['Trên 100 nghìn', s => s.avgVol > 1e5], ['Trên 500 nghìn', s => s.avgVol > 5e5], ['Trên 1 triệu', s => s.avgVol > 1e6], ['Trên 5 triệu', s => s.avgVol > 5e6]]},
  {id: 'rv', l: 'KL tương đối', opts: [['Trên 1,5 lần', s => s.relVol > 1.5], ['Trên 2 lần', s => s.relVol > 2], ['Trên 3 lần', s => s.relVol > 3], ['Dưới 0,5 lần', s => s.relVol < .5]]},
  {id: 'pe', l: 'P/E', opts: [['Dương', s => s.pe > 0], ['Dưới 5', s => s.pe > 0 && s.pe < 5], ['Dưới 10', s => s.pe > 0 && s.pe < 10], ['Dưới 15', s => s.pe > 0 && s.pe < 15], ['Dưới 20', s => s.pe > 0 && s.pe < 20], ['Trên 20', s => s.pe > 20], ['Âm (lỗ)', s => s.pe < 0]]},
  {id: 'pb', l: 'P/B', opts: [['Dưới 1', s => s.pb > 0 && s.pb < 1], ['Dưới 1,5', s => s.pb > 0 && s.pb < 1.5], ['Dưới 2', s => s.pb > 0 && s.pb < 2], ['Dưới 3', s => s.pb > 0 && s.pb < 3], ['Trên 3', s => s.pb > 3]]},
  {id: 'roe', l: 'ROE', opts: [['Dương', s => s.roe > 0], ['Trên 10%', s => s.roe > 10], ['Trên 15%', s => s.roe > 15], ['Trên 20%', s => s.roe > 20], ['Trên 25%', s => s.roe > 25], ['Âm', s => s.roe < 0]]},
  {id: 'dy', l: 'Tỷ suất cổ tức', opts: [['Có cổ tức', s => s.dy > 0], ['Trên 2%', s => s.dy > 2], ['Trên 4%', s => s.dy > 4], ['Trên 6%', s => s.dy > 6], ['Trên 8%', s => s.dy > 8]]},
  {id: 'fo', l: 'Sở hữu nước ngoài', opts: [['Trên 5%', s => s.fo > 5], ['Trên 15%', s => s.fo > 15], ['Trên 30%', s => s.fo > 30], ['Trên 45%', s => s.fo > 45]]},
  {id: 'w', l: 'Hiệu suất 1 tuần', opts: [['Tăng', s => s.perfW > 0], ['Tăng trên 5%', s => s.perfW > 5], ['Tăng trên 10%', s => s.perfW > 10], ['Giảm', s => s.perfW < 0], ['Giảm quá 5%', s => s.perfW < -5], ['Giảm quá 10%', s => s.perfW < -10]]},
  {id: 'm', l: 'Hiệu suất 1 tháng', opts: [['Tăng', s => s.perfM > 0], ['Tăng trên 10%', s => s.perfM > 10], ['Tăng trên 20%', s => s.perfM > 20], ['Giảm', s => s.perfM < 0], ['Giảm quá 10%', s => s.perfM < -10], ['Giảm quá 20%', s => s.perfM < -20]]},
  {id: 'y', l: 'Hiệu suất 1 năm', opts: [['Tăng', s => s.perfY > 0], ['Tăng trên 20%', s => s.perfY > 20], ['Tăng trên 50%', s => s.perfY > 50], ['Tăng gấp đôi', s => s.perfY > 100], ['Giảm', s => s.perfY < 0], ['Giảm quá 30%', s => s.perfY < -30]]},
  {id: 'rsi', l: 'RSI (14)', opts: [['Quá bán, dưới 30', s => s.rsi < 30], ['Dưới 40', s => s.rsi < 40], ['40–60', s => s.rsi >= 40 && s.rsi <= 60], ['Trên 60', s => s.rsi > 60], ['Quá mua, trên 70', s => s.rsi > 70]]},
  {id: 's20', l: 'SMA 20', opts: [['Giá trên SMA20', s => s.sma20 > 0], ['Giá dưới SMA20', s => s.sma20 < 0], ['Trên 10% so với SMA20', s => s.sma20 > 10], ['Dưới 10% so với SMA20', s => s.sma20 < -10]]},
  {id: 's50', l: 'SMA 50', opts: [['Giá trên SMA50', s => s.sma50 > 0], ['Giá dưới SMA50', s => s.sma50 < 0]]},
  {id: 's200', l: 'SMA 200', opts: [['Giá trên SMA200', s => s.sma200 > 0], ['Giá dưới SMA200', s => s.sma200 < 0]]},
  {id: 'hi', l: 'Đỉnh/đáy 52 tuần', opts: [['Sát đỉnh, trong 5%', s => s.fromHi > -5], ['Cách đỉnh trên 30%', s => s.fromHi < -30], ['Cách đỉnh trên 50%', s => s.fromHi < -50], ['Sát đáy, trong 5%', s => s.fromLo < 5], ['Cao hơn đáy trên 50%', s => s.fromLo > 50]]},
  {id: 'sig', l: 'Tín hiệu kỹ thuật', opts: []},
  {id: 'fn', l: 'Khối ngoại', opts: [['Mua ròng phiên', s => s.fnet > 0], ['Bán ròng phiên', s => s.fnet < 0], ['Mua ròng trên 10 tỷ', s => s.fnet > 1e10], ['Bán ròng trên 10 tỷ', s => s.fnet < -1e10], ['Mua ròng 5 phiên', s => s.f5 > 0], ['Bán ròng 5 phiên', s => s.f5 < 0], ['Mua ròng 20 phiên', s => s.f20 > 0], ['Bán ròng 20 phiên', s => s.f20 < 0], ['Room còn dưới 5%', s => s.room != null && s.room < 5]]},
  {id: 'beta', l: 'Beta', opts: [['Dưới 0,5', s => s.beta < .5], ['0,5–1', s => s.beta >= .5 && s.beta <= 1], ['Trên 1', s => s.beta > 1], ['Trên 1,5', s => s.beta > 1.5]]},
];
const PRESETS = [
  ['Giá trị', {pe: 'Dưới 10', pb: 'Dưới 1,5', roe: 'Trên 15%', mc: 'Trên 1.000 tỷ'}],
  ['Cổ tức cao', {dy: 'Trên 6%', mc: 'Trên 1.000 tỷ'}],
  ['Quá bán', {rsi: 'Quá bán, dưới 30', av: 'Trên 100 nghìn'}],
  ['Đột biến khối lượng', {rv: 'Trên 2 lần', av: 'Trên 100 nghìn'}],
  ['Sát đỉnh 52 tuần', {hi: 'Sát đỉnh, trong 5%', av: 'Trên 100 nghìn'}],
  ['Xu hướng tăng', {s20: 'Giá trên SMA20', s50: 'Giá trên SMA50', s200: 'Giá trên SMA200', av: 'Trên 100 nghìn'}],
];
const C = {
  c: {h: 'Mã', r: s => `<td class="code"><a href="#ma-${esc(s.c)}">${esc(s.c)}</a></td>`},
  n: {h: 'Tên', r: s => `<td class="name" title="${esc(s.nm)}">${esc(s.n)}</td>`},
  ex: {h: 'Sàn'}, sec: {h: 'Ngành'}, ind: {h: 'Nhóm ngành'},
  p: {h: 'Giá', f: F.p, k: bc}, pct: {h: '% phiên', f: F.pct, k: s => pc(s.pct)},
  vol: {h: 'Khối lượng', f: F.int}, val: {h: 'GTGD (tỷ)', f: v => v == null ? '—' : n1.format(v / 1e9)},
  mc: {h: 'Vốn hoá (tỷ)', f: F.int}, pe: {h: 'P/E', f: F.n2}, pb: {h: 'P/B', f: F.n2}, ps: {h: 'P/S', f: F.n2},
  eps: {h: 'EPS (đ)', f: F.int}, bvps: {h: 'BVPS (đ)', f: F.int}, dy: {h: 'Cổ tức', f: F.pc1}, roe: {h: 'ROE', f: F.pc1},
  roa: {h: 'ROA', f: F.pc1}, gm: {h: 'Biên gộp', f: F.pc1}, beta: {h: 'Beta', f: F.n2},
  perfW: {h: '1 tuần', f: F.pct, k: s => pc(s.perfW)}, perfM: {h: '1 tháng', f: F.pct, k: s => pc(s.perfM)},
  perfQ: {h: '3 tháng', f: F.pct, k: s => pc(s.perfQ)}, perfH: {h: '6 tháng', f: F.pct, k: s => pc(s.perfH)},
  perfYTD: {h: 'Từ đầu năm', f: F.pct, k: s => pc(s.perfYTD)}, perfY: {h: '1 năm', f: F.pct, k: s => pc(s.perfY)},
  vola: {h: 'Biến động ngày', f: F.pc1}, avgVol: {h: 'KLTB 20', f: F.int}, relVol: {h: 'KL tương đối', f: F.n2},
  rsi: {h: 'RSI', f: F.n1}, sma20: {h: 'SMA20', f: F.pct, k: s => pc(s.sma20)}, sma50: {h: 'SMA50', f: F.pct, k: s => pc(s.sma50)},
  sma200: {h: 'SMA200', f: F.pct, k: s => pc(s.sma200)}, hi52: {h: 'Đỉnh 52T', f: F.p}, lo52: {h: 'Đáy 52T', f: F.p},
  fromHi: {h: 'Từ đỉnh', f: F.pct, k: s => pc(s.fromHi)}, fromLo: {h: 'Từ đáy', f: F.pct, k: s => pc(s.fromLo)},
  sh: {h: 'CP lưu hành', f: F.int}, ff: {h: 'Free float', f: F.pc1}, fo: {h: 'Sở hữu NN', f: F.pc1},
  fnet: {h: 'NN ròng (tỷ)', f: F.ty, k: s => pc(s.fnet)}, fbuy: {h: 'NN mua (tỷ)', f: F.ty}, fsell: {h: 'NN bán (tỷ)', f: F.ty},
  f5: {h: 'Ròng 5 phiên (tỷ)', f: F.ty, k: s => pc(s.f5)}, f20: {h: 'Ròng 20 phiên (tỷ)', f: F.ty, k: s => pc(s.f20)}, room: {h: 'Room còn lại', f: F.pc1},
};
const TABS = {
  ov: ['Tổng quan', ['c', 'n', 'ex', 'sec', 'mc', 'pe', 'p', 'pct', 'vol']],
  va: ['Định giá', ['c', 'mc', 'pe', 'pb', 'ps', 'eps', 'bvps', 'dy', 'roe', 'roa', 'gm', 'p', 'pct']],
  pf: ['Hiệu suất', ['c', 'perfW', 'perfM', 'perfQ', 'perfH', 'perfYTD', 'perfY', 'vola', 'avgVol', 'relVol', 'p', 'pct']],
  te: ['Kỹ thuật', ['c', 'beta', 'rsi', 'sma20', 'sma50', 'sma200', 'hi52', 'lo52', 'fromHi', 'fromLo', 'p', 'pct']],
  ow: ['Sở hữu', ['c', 'n', 'mc', 'sh', 'ff', 'fo', 'avgVol', 'val', 'p', 'pct']],
  fr: ['Khối ngoại', ['c', 'n', 'fnet', 'fbuy', 'fsell', 'f5', 'f20', 'fo', 'room', 'p', 'pct']],
  ch: ['Biểu đồ', ['c', 'n', 'ex', 'sec', 'mc', 'pe', 'p', 'pct', 'vol']],
};
const SP = 50;
let scr = store.get('vnviz-scr', null) || {f: {}, tab: 'ov', sort: ['mc', -1], page: 0};
function filtered() {
  const act = FILTERS.filter(f => scr.f[f.id]);
  return M.stocks.filter(s => act.every(f => {
    const v = scr.f[f.id];
    if (f.dyn) return s[f.dyn] === v;
    const o = f.opts.find(o => o[0] === v); return !o || o[1](s);
  }));
}
function viewScreener() {
  const uniq = k => [...new Set(M.stocks.map(s => s[k]))].sort((a, b) => a.localeCompare(b, 'vi')).map(x => [x]);
  app.innerHTML = `<h1>Bộ lọc cổ phiếu</h1>
  <div class="bar2"><span class="muted" style="font-size:14px">Mẫu lọc:</span>${PRESETS.map((p, i) => `<button class="btn" data-pre="${i}">${esc(p[0])}</button>`).join('')}<button class="btn" id="reset">Xoá bộ lọc</button></div>
  <section class="panel filters">${FILTERS.map(f => `<label for="f-${f.id}">${esc(f.l)}<select id="f-${f.id}" data-f="${f.id}"><option value="">Bất kỳ</option>${(f.dyn ? uniq(f.dyn) : f.opts).map(o => `<option>${esc(o[0])}</option>`).join('')}</select></label>`).join('')}</section>
  <div class="bar2"><div class="seg" role="group" aria-label="Nhóm cột">${Object.entries(TABS).map(([k, t]) => `<button class="btn" data-tab="${k}">${t[0]}</button>`).join('')}</div>
    <button class="btn" id="copy">Sao chép CSV</button><span class="count" id="cnt"></span></div>
  <div class="panel" style="padding:0"><div class="scroll" id="tbl"></div></div><div class="pager" id="pg"></div>`;
  app.querySelectorAll('select[data-f]').forEach(el => el.onchange = () => { scr.f[el.dataset.f] = el.value; if (!el.value) delete scr.f[el.dataset.f]; scr.page = 0; renderScr(); });
  app.querySelectorAll('[data-tab]').forEach(b => b.onclick = () => { scr.tab = b.dataset.tab; renderScr(); });
  app.querySelectorAll('[data-pre]').forEach(b => b.onclick = () => { scr.f = {...PRESETS[b.dataset.pre][1]}; scr.page = 0; renderScr(); });
  $('#reset').onclick = () => { scr.f = {}; scr.page = 0; renderScr(); };
  $('#copy').onclick = async () => {
    const cols = TABS[scr.tab][1], rows = sorted(filtered());
    const csv = [cols.map(k => C[k].h).join(','), ...rows.map(s => cols.map(k => { const v = s[k]; return typeof v === 'string' ? '"' + v.replace(/"/g, '""') + '"' : v ?? ''; }).join(','))].join('\n');
    try { await navigator.clipboard.writeText(csv); $('#copy').textContent = 'Đã sao chép ' + rows.length + ' dòng'; } catch { $('#copy').textContent = 'Trình duyệt chặn sao chép'; }
    setTimeout(() => { const b = $('#copy'); if (b) b.textContent = 'Sao chép CSV'; }, 2500);
  };
  renderScr();
}
function renderMinis(list) {
  $('#tbl').innerHTML = `<div class="minis">${list.map(s => `<a class="mini" href="#ma-${esc(s.c)}"><div class="mh"><b>${esc(s.c)}</b><span class="num ${bc(s)}">${F.p(s.p)}</span><span class="num ${pc(s.pct)}">${F.pct(s.pct)}</span></div><div class="mn">${esc(s.n)}</div><canvas data-c="${esc(s.c)}" aria-label="Biểu đồ 3 tháng ${esc(s.c)}"></canvas></a>`).join('')}</div>`;
  const tbl = $('#tbl'), draw = () => tbl.querySelectorAll('.mini canvas').forEach(cv => { const h = hist[cv.dataset.c[0]]; if (h && h.done) drawMini(cv, h.done[cv.dataset.c] || []); });
  for (const L of new Set(list.map(s => s.c[0]))) loadHist(L).then(h => { hist[L].done = h; draw(); }).catch(() => {});
  onResize(tbl, draw);
}
function drawMini(cv, rows) {
  const dpr = devicePixelRatio || 1, W = cv.clientWidth, H = cv.clientHeight;
  if (!W || !H) return;
  cv.width = W * dpr; cv.height = H * dpr;
  const g = cv.getContext('2d'); g.setTransform(dpr, 0, 0, dpr, 0, 0);
  const cl = rows.map(r => r[4]), s20 = window.VNLib.sma(cl, 20), st = Math.max(0, rows.length - 66), D = rows.slice(st), n = D.length;
  if (!n) { g.fillStyle = col('muted'); g.font = '12px "Be Vietnam Pro",sans-serif'; g.fillText('Chưa có dữ liệu', 6, 16); return; }
  let lo = Infinity, hi = -Infinity; D.forEach(r => { lo = Math.min(lo, r[3]); hi = Math.max(hi, r[2]); });
  const pad = (hi - lo) * .05 || 1; lo -= pad; hi += pad;
  const X = i => (i + .5) * W / n, Y = v => (hi - v) / (hi - lo) * H, cw = Math.max(1, W / n * .65), up = col('up'), dn = col('dn');
  D.forEach((r, i) => { g.strokeStyle = g.fillStyle = r[4] >= r[1] ? up : dn; g.beginPath(); g.moveTo(Math.round(X(i)) + .5, Y(r[2])); g.lineTo(Math.round(X(i)) + .5, Y(r[3])); g.stroke(); const a = Y(Math.max(r[1], r[4])); g.fillRect(X(i) - cw / 2, a, cw, Math.max(1, Y(Math.min(r[1], r[4])) - a)); });
  g.strokeStyle = '#e39b2d'; g.lineWidth = 1.2; g.beginPath(); let on = false;
  D.forEach((_, i) => { const v = s20[st + i]; if (v == null) return; on ? g.lineTo(X(i), Y(v)) : g.moveTo(X(i), Y(v)); on = true; }); g.stroke();
}
function sorted(rows) {
  const [k, d] = scr.sort;
  return rows.sort((a, b) => { const x = a[k], y = b[k]; if (x == null) return 1; if (y == null) return -1; return (typeof x === 'string' ? x.localeCompare(y, 'vi') : x - y) * d; });
}
function renderScr() {
  store.set('vnviz-scr', scr);
  app.querySelectorAll('select[data-f]').forEach(el => { el.value = scr.f[el.dataset.f] || ''; el.classList.toggle('on', !!el.value); });
  app.querySelectorAll('[data-tab]').forEach(b => b.setAttribute('aria-pressed', b.dataset.tab === scr.tab));
  const rows = sorted(filtered()), cols = TABS[scr.tab][1], pages = Math.max(1, Math.ceil(rows.length / SP));
  scr.page = Math.min(scr.page, pages - 1);
  const slice = rows.slice(scr.page * SP, scr.page * SP + SP);
  $('#cnt').textContent = `${n0.format(rows.length)} / ${n0.format(M.stocks.length)} mã`;
  const isNum = k => !!C[k].f;
  $('#tbl').innerHTML = rows.length ? `<table><thead><tr><th class="num">#</th><th><span class="sr">Theo dõi</span></th>${cols.map(k => `<th class="s ${isNum(k) ? 'num' : ''}" data-k="${k}" ${scr.sort[0] === k ? `aria-sort="${scr.sort[1] > 0 ? 'ascending' : 'descending'}"` : ''}>${C[k].h}</th>`).join('')}</tr></thead>
    <tbody>${slice.map((s, i) => `<tr data-c="${esc(s.c)}"><td class="num muted">${scr.page * SP + i + 1}</td><td>${star(s.c)}</td>${cols.map(k => {
      const c = C[k]; if (c.r) return c.r(s); if (!c.f) return `<td>${esc(s[k])}</td>`;
      return `<td class="num ${c.k ? c.k(s) : ''}">${c.f(s[k])}</td>`; }).join('')}</tr>`).join('')}</tbody></table>`
    : '<p class="empty">Không có mã nào khớp tất cả điều kiện. Thử bỏ bớt một bộ lọc.</p>';
  if (scr.tab === 'ch' && rows.length) renderMinis(slice);
  $('#tbl').querySelectorAll('th.s').forEach(th => th.onclick = () => { const k = th.dataset.k; scr.sort = [k, scr.sort[0] === k ? -scr.sort[1] : (isNum(k) ? -1 : 1)]; renderScr(); });
  $('#pg').innerHTML = pages > 1 ? Array.from({length: pages}, (_, i) => i).filter(i => i < 2 || i >= pages - 2 || Math.abs(i - scr.page) <= 2)
    .map((i, j, a) => (j && i - a[j - 1] > 1 ? '<span class="muted" style="padding:8px 4px">…</span>' : '') + `<button class="btn" data-p="${i}" aria-pressed="${i === scr.page}">${i + 1}</button>`).join('') : '';
  $('#pg').querySelectorAll('[data-p]').forEach(b => b.onclick = () => { scr.page = +b.dataset.p; renderScr(); $('#tbl').scrollIntoView({block: 'nearest'}); });
  rowLinks();
}

// ---------- BẢN ĐỒ ----------
let mapSt = store.get('vnviz-map', {u: 'HOSE', m: 'pct'});
const BXAX = {pe: 'P/E', pb: 'P/B', roe: 'ROE (%)', beta: 'Beta', rsi: 'RSI 14', fo: 'Sở hữu nước ngoài (%)'};
const BYAX = {pct: '1 phiên', perfW: '1 tuần', perfM: '1 tháng', perfQ: '3 tháng', perfYTD: 'Từ đầu năm', perfY: '1 năm'};
function viewMap() {
  mapSt = Object.assign({mode: 'tree', bx: 'pe', by: 'perfY'}, mapSt);
  // Từ 28/12/2026 cổ phiếu niêm yết HNX chuyển sang HOSE: ẩn nút sàn không còn mã nào.
  const U = Object.fromEntries(Object.entries({HOSE: 'HOSE', HNX: 'HNX', UPCOM: 'UPCoM', ALL: 'Toàn thị trường'})
    .filter(([k]) => k === 'ALL' || M.stocks.some(s => s.ex === k)));
  if (!U[mapSt.u]) mapSt.u = U.HOSE ? 'HOSE' : 'ALL';
  app.innerHTML = `<div class="mapbar"><h1 style="margin:0;font-size:26px">Bản đồ thị trường</h1>
    <div class="seg" role="group" aria-label="Kiểu bản đồ"><button class="btn" data-mode="tree">Ô vuông</button><button class="btn" data-mode="bub">Bong bóng</button></div>
    <div class="seg" role="group" aria-label="Sàn">${Object.entries(U).map(([k, v]) => `<button class="btn" data-u="${k}">${v}</button>`).join('')}</div>
    <label for="mm" class="m-tree">Màu theo<select id="mm">${Object.entries(METRICS).map(([k, v]) => `<option value="${k}">${v[0]}</option>`).join('')}</select></label>
    <label for="bx" class="m-bub">Trục ngang<select id="bx">${Object.entries(BXAX).map(([k, v]) => `<option value="${k}">${v}</option>`).join('')}</select></label>
    <label for="by" class="m-bub">Trục dọc<select id="by">${Object.entries(BYAX).map(([k, v]) => `<option value="${k}">${v}</option>`).join('')}</select></label>
    <span id="msc" style="margin-left:auto"></span></div>
    <div class="fig bigmap"><canvas id="bm" class="m-tree" aria-label="Bản đồ nhiệt cổ phiếu theo ngành"></canvas><canvas id="bub" class="m-bub" aria-label="Bản đồ bong bóng cổ phiếu"></canvas></div>
    <p class="muted m-tree" style="font-size:13px;margin:6px 0 0">Diện tích ô theo vốn hoá, nhóm theo ngành ICB cấp 2. Rê chuột để so sánh với các mã cùng nhóm ngành, bấm để mở trang mã.</p>
    <p class="muted m-bub" style="font-size:13px;margin:6px 0 0">Mỗi bong bóng là một mã, cỡ theo vốn hoá, màu theo hiệu suất trục dọc. Trục cắt bớt phần đuôi (P/E, P/B cao bất thường); mã ngoài khoảng được ghim ở mép. P/E, P/B chỉ tính mã có giá trị dương.</p>`;
  const cv = $('#bm'), bv = $('#bub');
  const list = () => mapSt.u === 'ALL' ? M.stocks : M.stocks.filter(s => s.ex === mapSt.u);
  const draw = () => {
    app.querySelectorAll('[data-u]').forEach(b => b.setAttribute('aria-pressed', b.dataset.u === mapSt.u));
    app.querySelectorAll('[data-mode]').forEach(b => b.setAttribute('aria-pressed', b.dataset.mode === mapSt.mode));
    app.querySelectorAll('.m-tree').forEach(e => { e.hidden = mapSt.mode !== 'tree'; });
    app.querySelectorAll('.m-bub').forEach(e => { e.hidden = mapSt.mode !== 'bub'; });
    $('#mm').value = mapSt.m; $('#bx').value = mapSt.bx; $('#by').value = mapSt.by;
    const met = mapSt.mode === 'tree' ? mapSt.m : mapSt.by;
    $('#msc').innerHTML = scaleHTML(met);
    if (mapSt.mode === 'tree') drawMap(cv, list(), mapSt.m, false); else drawBubble(bv, list(), mapSt.bx, mapSt.by);
    store.set('vnviz-map', mapSt);
  };
  app.querySelectorAll('[data-u]').forEach(b => b.onclick = () => { mapSt.u = b.dataset.u; draw(); });
  app.querySelectorAll('[data-mode]').forEach(b => b.onclick = () => { mapSt.mode = b.dataset.mode; draw(); });
  $('#mm').onchange = e => { mapSt.m = e.target.value; draw(); };
  $('#bx').onchange = e => { mapSt.bx = e.target.value; draw(); };
  $('#by').onchange = e => { mapSt.by = e.target.value; draw(); };
  onResize(cv.parentElement, draw); bindMap(cv, () => mapSt.m); bindMap(bv, () => mapSt.by);
}
function drawBubble(cv, list, bx, by) {
  const dpr = devicePixelRatio || 1, W = cv.clientWidth, H = cv.clientHeight;
  if (!W || !H) return;
  cv.width = W * dpr; cv.height = H * dpr;
  const g = cv.getContext('2d'); g.setTransform(dpr, 0, 0, dpr, 0, 0); g.clearRect(0, 0, W, H);
  const pos = bx === 'pe' || bx === 'pb';
  const pts = list.filter(s => s.mc > 0 && s[bx] != null && s[by] != null && (!pos || s[bx] > 0) && (s.avgVol || 0) > 0);
  const Q = window.VNLib.quantile, xs = pts.map(s => s[bx]), ys = pts.map(s => s[by]);
  if (!pts.length) { g.fillStyle = col('muted'); g.font = '14px "Be Vietnam Pro",sans-serif'; g.fillText('Không có dữ liệu cho cặp trục này', 16, 30); cv._find = () => null; return; }
  let x0 = Q(xs, .03), x1 = Q(xs, pos ? .92 : .97), y0 = Math.min(0, Q(ys, .02)), y1 = Math.max(0, Q(ys, .98));
  if (x1 === x0) x1 = x0 + 1; if (y1 === y0) y1 = y0 + 1;
  const px = (x1 - x0) * .03, py = (y1 - y0) * .05; x0 -= px; x1 += px; y0 -= py; y1 += py;
  const L = 56, Rm = 16, T = 12, B = 40, PW = W - L - Rm, PH = H - T - B;
  const X = v => L + (Math.min(x1, Math.max(x0, v)) - x0) / (x1 - x0) * PW, Y = v => T + (y1 - Math.min(y1, Math.max(y0, v))) / (y1 - y0) * PH;
  const ink = col('muted'), line = col('gridc'), fg = col('inkc'), cap = METRICS[by][1];
  g.font = '12px "Be Vietnam Pro",sans-serif'; g.textBaseline = 'middle'; g.strokeStyle = line; g.fillStyle = ink; g.lineWidth = 1;
  const sy = niceStep((y1 - y0) / Math.max(3, Math.floor(PH / 60))); g.textAlign = 'right';
  for (let v = Math.ceil(y0 / sy) * sy; v <= y1; v += sy) { const y = Math.round(Y(v)) + .5; g.beginPath(); g.moveTo(L, y); g.lineTo(L + PW, y); g.stroke(); g.fillText((v > 0 ? '+' : '') + n0.format(v) + '%', L - 6, y); }
  const sx = niceStep((x1 - x0) / Math.max(3, Math.floor(PW / 90))); g.textAlign = 'center';
  for (let v = Math.ceil(x0 / sx) * sx; v <= x1; v += sx) { const x = Math.round(X(v)) + .5; g.beginPath(); g.moveTo(x, T); g.lineTo(x, T + PH); g.stroke(); g.fillText(sx < 1 ? n1.format(v) : n0.format(v), x, T + PH + 14); }
  g.fillText(BXAX[bx] + ' →', L + PW / 2, H - 9);
  g.strokeStyle = ink; g.beginPath(); g.moveTo(L, Math.round(Y(0)) + .5); g.lineTo(L + PW, Math.round(Y(0)) + .5); g.stroke();
  const med = window.VNLib.median(xs); g.setLineDash([4, 4]); g.beginPath(); g.moveTo(Math.round(X(med)) + .5, T); g.lineTo(Math.round(X(med)) + .5, T + PH); g.stroke(); g.setLineDash([]);
  g.textAlign = 'left'; g.fillText('Trung vị ' + n1.format(med), X(med) + 4, T + 8);
  g.save(); g.translate(14, T + PH / 2); g.rotate(-Math.PI / 2); g.textAlign = 'center'; g.fillText('Hiệu suất ' + BYAX[by], 0, 0); g.restore();
  const mx = Math.max(...pts.map(s => s.mc)), rr = s => 2.5 + Math.sqrt(s.mc / mx) * Math.min(34, W / 30);
  const hits = pts.map(s => [X(s[bx]), Y(s[by]), rr(s), s]).sort((a, b) => b[2] - a[2]);
  g.strokeStyle = col('mapbg');
  for (const [x, y, r, s] of hits) { g.globalAlpha = .85; g.fillStyle = heat(s[by], cap); g.beginPath(); g.arc(x, y, r, 0, 7); g.fill(); g.globalAlpha = 1; g.stroke(); }
  g.fillStyle = fg; g.textAlign = 'center'; g.font = '600 11px "Be Vietnam Pro",sans-serif';
  const used = [];
  for (const [x, y, r, s] of hits.slice(0, 40)) {
    if (r < 7) continue;
    const w = g.measureText(s.c).width + 4, bx = [x - w / 2, y - r - 14, w, 13];
    if (bx[1] < T || used.some(u => bx[0] < u[0] + u[2] && u[0] < bx[0] + bx[2] && bx[1] < u[1] + u[3] && u[1] < bx[1] + bx[3])) continue;
    used.push(bx); g.fillText(s.c, x, y - r - 7);
  }
  cv._find = (x, y) => { let best = null, bd = 1e9; for (const h of hits) { const d = Math.hypot(h[0] - x, h[1] - y) - h[2]; if (d < bd) { bd = d; best = h; } } return best && bd < 14 ? [0, 0, 0, 0, best[3]] : null; };
}


// ---------- NHÓM NGÀNH ----------
const PERS = [['pct', '1 phiên'], ['perfW', '1 tuần'], ['perfM', '1 tháng'], ['perfQ', '3 tháng'], ['perfH', '6 tháng'], ['perfYTD', 'Từ đầu năm'], ['perfY', '1 năm']];
let grp = Object.assign({lv: 'sec', per: 'pct', sort: ['mc', -1]}, store.get('vnviz-grp', {}));
function viewSectors() {
  app.innerHTML = `<div class="mapbar"><h1 style="margin:0">Nhóm ngành</h1>
    <div class="seg" role="group" aria-label="Cấp ngành"><button class="btn" data-lv="sec">ICB cấp 2</button><button class="btn" data-lv="ind">ICB cấp 3</button></div>
    <div class="seg" role="group" aria-label="Kỳ">${PERS.map(p => `<button class="btn" data-per="${p[0]}">${p[1]}</button>`).join('')}</div></div>
    <section class="panel"><h2 id="gtitle"></h2><div class="gbars" id="gbars"></div></section>
    <div class="panel" style="padding:0;margin-top:14px"><div class="scroll"><table id="gt"></table></div></div>
    <p class="muted" style="font-size:13px">Hiệu suất bình quân theo vốn hoá; P/E, P/B, ROE là trung vị của các mã trong ngành. Bấm một dòng để lọc cổ phiếu của ngành đó.</p>`;
  app.querySelectorAll('[data-lv]').forEach(b => b.onclick = () => { grp.lv = b.dataset.lv; renderGrp(); });
  app.querySelectorAll('[data-per]').forEach(b => b.onclick = () => { grp.per = b.dataset.per; renderGrp(); });
  renderGrp();
}
function renderGrp() {
  store.set('vnviz-grp', grp);
  app.querySelectorAll('[data-lv]').forEach(b => b.setAttribute('aria-pressed', b.dataset.lv === grp.lv));
  app.querySelectorAll('[data-per]').forEach(b => b.setAttribute('aria-pressed', b.dataset.per === grp.per));
  const rows = window.VNLib.sectorStats(M.stocks, grp.lv).filter(r => r.name !== 'Khác'), per = grp.per, pl = PERS.find(p => p[0] === per)[1];
  const bar = rows.filter(r => r[per] != null).sort((a, b) => b[per] - a[per]);
  const mx = Math.max(.5, ...bar.map(r => Math.abs(r[per])));
  $('#gtitle').textContent = bar.length ? `${pl}: mạnh nhất ${bar[0].name} (${F.pct(bar[0][per])}), yếu nhất ${bar[bar.length - 1].name} (${F.pct(bar[bar.length - 1][per])})` : pl;
  $('#gbars').innerHTML = bar.map(r => { const w = Math.abs(r[per]) / mx * 50; return `<div class="srow"><span title="${esc(r.name)}">${esc(r.name)}</span><span class="t"><i class="${pc(r[per])}" style="background:currentColor;width:${w}%;left:${r[per] >= 0 ? 50 : 50 - w}%"></i></span><span class="num ${pc(r[per])}">${F.pct(r[per])}</span></div>`; }).join('');
  const cols = [['name', 'Ngành'], ['n', 'Số mã', F.int], ['mc', 'Vốn hoá (tỷ)', F.int], ...PERS.map(p => [p[0], p[1], F.pct, 1]), ['pe', 'P/E', F.n2], ['pb', 'P/B', F.n2], ['roe', 'ROE', F.pc1], ['fnet', 'NN ròng (tỷ)', F.ty, 1]];
  const [k, d] = grp.sort;
  rows.sort((a, b) => { const x = a[k], y = b[k]; if (x == null) return 1; if (y == null) return -1; return (typeof x === 'string' ? x.localeCompare(y, 'vi') : x - y) * d; });
  $('#gt').innerHTML = `<thead><tr>${cols.map(c => `<th class="s ${c[2] ? 'num' : ''}" data-k="${c[0]}" ${k === c[0] ? `aria-sort="${d > 0 ? 'ascending' : 'descending'}"` : ''}>${c[1]}</th>`).join('')}</tr></thead>
    <tbody>${rows.map(r => `<tr data-g="${esc(r.name)}">${cols.map(c => c[2] ? `<td class="num ${c[3] ? pc(r[c[0]]) : ''}">${c[2](r[c[0]])}</td>` : `<td><b>${esc(r.name)}</b></td>`).join('')}</tr>`).join('')}</tbody>`;
  $('#gt').querySelectorAll('th.s').forEach(th => th.onclick = () => { const kk = th.dataset.k; grp.sort = [kk, grp.sort[0] === kk ? -grp.sort[1] : (kk === 'name' ? 1 : -1)]; renderGrp(); });
  $('#gt').querySelectorAll('tbody tr').forEach(tr => tr.onclick = () => { scr.f = {[grp.lv]: tr.dataset.g}; scr.page = 0; store.set('vnviz-scr', scr); location.hash = 'bo-loc'; });
}

// ---------- LỊCH SỰ KIỆN ----------
let EV = null;
const loadEvents = () => EV ??= fetch('data/events.json').then(r => r.ok ? r.json() : []).catch(() => []);
const todayStr = () => { const d = new Date(); return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`; };
const WD = ['Chủ nhật', 'Thứ hai', 'Thứ ba', 'Thứ tư', 'Thứ năm', 'Thứ sáu', 'Thứ bảy'];
const dayName = d => WD[new Date(+d.slice(0, 4), +d.slice(5, 7) - 1, +d.slice(8, 10)).getDay()] + ', ' + fmtDate(d);
function evValue(e) {
  const s = BY[e.c];
  if (e.type === 'DIVIDEND' && e.value) return `${n0.format(e.value)} đ/cp` + (s && s.p ? ` · ${n2.format(e.value / 10 / s.p)}%` : '');
  if ((e.type === 'STOCKDIV' || e.type === 'KINDDIV') && e.value) return `${n1.format(e.value)}%`;
  if (e.type === 'ISSUE' && e.value) return `giá ${n0.format(e.value)} đ`;
  return '';
}
let evSt = Object.assign({t: '', w: false}, store.get('vnviz-ev', {}));
function viewEvents() {
  app.innerHTML = `<div class="mapbar"><h1 style="margin:0">Lịch sự kiện quyền</h1>
    <label for="et">Loại sự kiện<select id="et"><option value="">Tất cả</option>${Object.entries({DIVIDEND: 'Cổ tức tiền mặt', STOCKDIV: 'Cổ tức cổ phiếu', KINDDIV: 'Cổ phiếu thưởng', ISSUE: 'Phát hành thêm', MEETING: 'Họp ĐHCĐ', meetingRight: 'Chốt quyền ĐHCĐ'}).map(([k, v]) => `<option value="${k}">${v}</option>`).join('')}</select></label>
    <label class="chk" for="ew"><input type="checkbox" id="ew"> Chỉ mã đang theo dõi</label><span class="count" id="ecnt"></span></div><div id="evl"><p class="empty">Đang tải lịch…</p></div>
    <p class="muted" style="font-size:13px">Ngày ghi là ngày giao dịch không hưởng quyền (cổ tức, thưởng, phát hành) hoặc ngày họp/chốt quyền ĐHCĐ. Tỷ suất cổ tức tính trên giá đóng cửa gần nhất.</p>`;
  $('#et').value = evSt.t; $('#ew').checked = !!evSt.w;
  $('#ew').onchange = e => { evSt.w = e.target.checked; store.set('vnviz-ev', evSt); render(); };
  $('#et').onchange = e => { evSt.t = e.target.value; store.set('vnviz-ev', evSt); render(); };
  const render = () => loadEvents().then(ev => {
    const box = $('#evl'); if (!box) return;
    const list = ev.filter(e => (!evSt.t || e.type === evSt.t) && (!evSt.w || isW(e.c))), today = todayStr();
    $('#ecnt').textContent = `${n0.format(list.length)} sự kiện`;
    const days = {}; for (const e of list) (days[e.d] ??= []).push(e);
    box.innerHTML = Object.keys(days).length ? Object.entries(days).map(([d, a]) => `<section class="panel evday ${d < today ? 'past' : ''}"><h2>${dayName(d)}${d === today ? ' · hôm nay' : ''}</h2>${a.map(e => `
      <div class="evrow" data-c="${esc(e.c)}"><span class="code"><a href="#ma-${esc(e.c)}">${esc(e.c)}</a></span><span class="evl ev-${esc(e.type)}">${esc(e.label)}</span><span class="evn">${esc(e.note)}</span><span class="num">${esc(evValue(e))}</span></div>`).join('')}</section>`).join('')
      : '<p class="empty">Không có sự kiện nào trong khoảng thời gian này.</p>';
  });
  render();
}

// ---------- THEO DÕI & SO SÁNH ----------
const PAL = ['#3d7fd9', '#e39b2d', '#b44fd6', '#0fa958', '#e5383b', '#1ba8d6'];
let wSt = Object.assign({sel: null, r: 130}, store.get('vnviz-wst', {}));
function viewWatch() {
  watch = store.get('vnviz-watch', []); if (!Array.isArray(watch)) watch = [];
  watch = watch.filter(c => BY[c]);
  const sel = (wSt.sel || watch.slice(0, 6)).filter(c => isW(c)).slice(0, 6);
  app.innerHTML = `<div class="mapbar"><h1 style="margin:0">Danh mục theo dõi</h1>
    <form id="wadd" class="wadd"><label for="wc" class="sr">Thêm mã</label><input id="wc" placeholder="Thêm mã, ví dụ HPG" autocomplete="off" spellcheck="false"><button class="btn">Thêm</button></form><span class="count" id="wmsg"></span></div>
    ${watch.length ? `<div class="panel" style="padding:0"><div class="scroll"><table id="wt"><thead><tr><th><span class="sr">Theo dõi</span></th><th>So sánh</th><th>Mã</th><th>Tên</th><th class="num">Giá</th><th class="num">% phiên</th><th class="num">1 tháng</th><th class="num">1 năm</th><th class="num">Vốn hoá (tỷ)</th><th class="num">P/E</th><th class="num">NN ròng (tỷ)</th></tr></thead><tbody>${watch.map(c => { const s = BY[c]; return `
      <tr data-c="${esc(c)}"><td>${star(c)}</td><td><input type="checkbox" data-cmp="${esc(c)}" aria-label="So sánh ${esc(c)}" ${sel.includes(c) ? 'checked' : ''}></td><td class="code"><a href="#ma-${esc(c)}">${esc(c)}</a></td><td class="name">${esc(s.n)}</td><td class="num ${bc(s)}">${F.p(s.p)}</td><td class="num ${pc(s.pct)}">${F.pct(s.pct)}</td><td class="num ${pc(s.perfM)}">${F.pct(s.perfM)}</td><td class="num ${pc(s.perfY)}">${F.pct(s.perfY)}</td><td class="num">${F.int(s.mc)}</td><td class="num">${F.n2(s.pe)}</td><td class="num ${pc(s.fnet)}">${F.ty(s.fnet)}</td></tr>`; }).join('')}</tbody></table></div></div>
    <section class="panel" style="margin-top:14px"><div class="bar2" style="margin:0 0 8px"><h2 style="margin:0">So sánh hiệu suất</h2><div class="seg" role="group" aria-label="Khoảng thời gian">${RANGES.map(r => `<button class="btn" data-wr="${r[1]}">${r[0]}</button>`).join('')}</div><span class="legend" id="cmpl"></span></div>
      <div class="chartwrap" style="height:clamp(280px,45vh,440px)"><canvas id="cmpc" aria-label="Biểu đồ so sánh hiệu suất"></canvas></div></section>
    <section class="panel" style="margin-top:14px;padding:14px 0 0"><h2 style="padding:0 14px">So sánh chỉ số</h2><div class="scroll"><table id="cmpm"></table></div></section>`
    : `<section class="panel empty"><h2>Chưa có mã nào</h2><p>Bấm nút Theo dõi trên trang một mã, bấm ngôi sao trong bộ lọc, hoặc gõ mã vào ô Thêm ở trên. Danh mục được lưu trên trình duyệt này.</p></section>`}`;
  $('#wadd').onsubmit = e => { e.preventDefault(); const c = $('#wc').value.trim().toUpperCase(); if (!BY[c]) { $('#wmsg').textContent = 'Không có mã ' + c; return; } if (!isW(c)) togW(c); if (wSt.sel && wSt.sel.length < 6 && !wSt.sel.includes(c)) wSt.sel.push(c); store.set('vnviz-wst', wSt); viewWatch(); };
  rowLinks();
  app.querySelectorAll('#wt button.star').forEach(b => b.onclick = () => { togW(b.dataset.w); viewWatch(); });
  if (!watch.length) return;
  const cv = $('#cmpc');
  app.querySelectorAll('[data-cmp]').forEach(ch => ch.onchange = () => {
    const cur = [...app.querySelectorAll('[data-cmp]:checked')].map(x => x.dataset.cmp);
    if (cur.length > 6) { ch.checked = false; $('#wmsg').textContent = 'So sánh tối đa 6 mã'; return; }
    wSt.sel = cur; store.set('vnviz-wst', wSt); draw();
  });
  app.querySelectorAll('[data-wr]').forEach(b => b.onclick = () => { wSt.r = +b.dataset.wr; store.set('vnviz-wst', wSt); draw(); });
  const series = {};
  const draw = () => {
    const cur = [...app.querySelectorAll('[data-cmp]:checked')].map(x => x.dataset.cmp);
    app.querySelectorAll('[data-wr]').forEach(b => b.setAttribute('aria-pressed', +b.dataset.wr === wSt.r));
    $('#cmpl').innerHTML = cur.map((c, i) => `<span><b style="background:${PAL[i]}"></b>${esc(c)}</span>`).join('') + '<span><b style="background:var(--mut)"></b>VN-Index</span>';
    drawCompare(cv, cur.map((c, i) => [c, series[c] || [], PAL[i]]), wSt.r, series._idx);
    const rowsM = [['Giá', s => F.p(s.p)], ['% phiên', s => F.pct(s.pct)], ['Vốn hoá (tỷ)', s => F.int(s.mc)], ['P/E', s => F.n2(s.pe)], ['P/B', s => F.n2(s.pb)], ['ROE', s => F.pc1(s.roe)], ['Tỷ suất cổ tức', s => F.pc1(s.dy)], ['Hiệu suất 1 tháng', s => F.pct(s.perfM)], ['Hiệu suất 1 năm', s => F.pct(s.perfY)], ['RSI (14)', s => F.n1(s.rsi)], ['Beta', s => F.n2(s.beta)], ['NN ròng 20 phiên', s => F.money(s.f20)], ['Sở hữu NN', s => F.pc1(s.fo)]];
    $('#cmpm').innerHTML = cur.length ? `<thead><tr><th>Chỉ số</th>${cur.map((c, i) => `<th class="num" style="color:${PAL[i]}">${esc(c)}</th>`).join('')}</tr></thead><tbody>${rowsM.map(r => `<tr style="cursor:default"><td>${r[0]}</td>${cur.map(c => `<td class="num">${r[1](BY[c])}</td>`).join('')}</tr>`).join('')}</tbody>` : '<tbody><tr><td class="empty">Chọn ít nhất một mã để so sánh</td></tr></tbody>';
  };
  onResize(cv, draw);
  for (const c of watch) loadHist(c).then(h => { if (!series[c]) { series[c] = h[c] || []; draw(); } }).catch(() => {});
  for (const c of watch) loadFull(c).then(rows => { if (!document.body.contains(cv)) return; series[c] = rows; draw(); });
  loadIdx().then(ix => { if (!document.body.contains(cv)) return; series._idx = ix; draw(); });
}
function drawCompare(cv, list, range, idx0) {
  const dpr = devicePixelRatio || 1, W = cv.clientWidth, H = cv.clientHeight;
  if (!W || !H) return;
  cv.width = W * dpr; cv.height = H * dpr;
  const g = cv.getContext('2d'); g.setTransform(dpr, 0, 0, dpr, 0, 0); g.clearRect(0, 0, W, H);
  const idx = (idx0 && idx0.length ? idx0 : (M.indices.VNINDEX && M.indices.VNINDEX.hist) || []).map(x => [x[0], 0, 0, 0, x[1]]);
  // Trục ngày = hợp các ngày giao dịch của mọi đường (chỉ số chỉ có từ 2017, cổ phiếu từ 2013).
  const all = new Set(idx.map(x => x[0])); for (const [, rows] of list) for (const r of rows) all.add(r[0]);
  const dates = [...all].sort().slice(-range);
  if (!dates.length) return;
  const L = window.VNLib, d0 = dates[0];
  const toPct = rows => { const m = new Map(rows.map(r => [r[0], r[4]])); let last = null; const before = rows.filter(r => r[0] <= d0).pop(); if (before) last = before[4]; return L.normalize(dates.map(d => { const v = m.get(d); if (v != null) last = v; return last; })); };
  const lines = list.map(([c, rows, color]) => [c, toPct(rows), color]);
  lines.push(['VN-Index', toPct(idx), col('muted')]);
  let lo = 0, hi = 0; for (const [, a] of lines) for (const v of a) if (v != null) { lo = Math.min(lo, v); hi = Math.max(hi, v); }
  const pad = (hi - lo) * .06 || 1; lo -= pad; hi += pad;
  g.font = '12px "Be Vietnam Pro",sans-serif';
  const Lm = Math.max(48, 12 + g.measureText('+' + n0.format(Math.max(Math.abs(lo), Math.abs(hi))) + '%').width), Rr = W < 520 ? 84 : 112, B = 22, T = 8, PW = W - Rr - Lm, PH = H - B - T, n = dates.length;
  const X = i => Lm + i / Math.max(1, n - 1) * PW, Y = v => T + (hi - v) / (hi - lo) * PH;
  const ink = col('muted'), line = col('gridc');
  g.font = '12px "Be Vietnam Pro",sans-serif'; g.textBaseline = 'middle'; g.strokeStyle = line; g.fillStyle = ink; g.textAlign = 'left';
  const step = niceStep((hi - lo) / Math.max(3, Math.floor(PH / 55)));
  for (let v = Math.ceil(lo / step) * step; v <= hi; v += step) { const y = Math.round(Y(v)) + .5; g.beginPath(); g.moveTo(Lm, y); g.lineTo(Lm + PW, y); g.stroke(); g.textAlign = 'right'; v = Math.abs(v) < step / 1e6 ? 0 : v; g.fillText((v > 0 ? '+' : '') + n0.format(v) + '%', Lm - 6, y); }
  g.textAlign = 'center'; const every = Math.max(1, Math.ceil(n / Math.max(2, Math.floor(PW / 90))));
  for (let i = Math.floor(every / 2); i < n; i += every) g.fillText(n <= 260 ? dates[i].slice(8, 10) + '/' + dates[i].slice(5, 7) : dates[i].slice(5, 7) + '/' + dates[i].slice(2, 4), X(i), H - B / 2);
  for (const [c, a, color] of lines.slice().reverse()) {
    g.strokeStyle = color; g.lineWidth = c === 'VN-Index' ? 1.5 : 2; g.setLineDash(c === 'VN-Index' ? [5, 4] : []); g.beginPath(); let on = false;
    a.forEach((v, i) => { if (v == null) return; on ? g.lineTo(X(i), Y(v)) : g.moveTo(X(i), Y(v)); on = true; }); g.stroke(); g.setLineDash([]);
  }
  const ends = lines.map(([c, a, color]) => { const v = [...a].reverse().find(x => x != null); return v == null ? null : [c, v, color]; }).filter(Boolean).sort((a, b) => b[1] - a[1]);
  let prevY = -1e9; g.textAlign = 'left'; g.font = '600 12px "Be Vietnam Pro",sans-serif';
  for (const [c, v, color] of ends) { const y = Math.max(Y(v), prevY + 14); prevY = y; g.fillStyle = color; g.fillText(`${W < 520 ? '' : c + ' '}${(v > 0 ? '+' : '') + n1.format(v)}%`, Lm + PW + 6, y); }
  g.lineWidth = 1;
}

// ---------- CHI TIẾT MÃ ----------
const RANGES = [['1 tháng', 22], ['3 tháng', 66], ['6 tháng', 130], ['1 năm', 250], ['3 năm', 750], ['5 năm', 1250], ['Tất cả', 99999]];
let qRange = store.get('vnviz-range', 130);
const qOpt = Object.assign({tf: 'D', ind: {}}, store.get('vnviz-chart', {}));
function viewQuote(code) {
  const s = BY[code];
  if (!s) { app.innerHTML = `<h1>Không tìm thấy mã ${esc(code)}</h1><p><a href="#bo-loc">Về bộ lọc</a></p>`; return; }
  document.title = s.c + ' · VNViz';
  cleanup.push(() => { document.title = 'VNViz chứng khoán'; });
  const k = bc(s);
  const kv = [['Vốn hoá', F.int(s.mc) + ' tỷ'], ['P/E', F.n2(s.pe)], ['P/B', F.n2(s.pb)], ['P/S', F.n2(s.ps)], ['EPS 4 quý', F.vnd(s.eps)], ['BVPS', F.vnd(s.bvps)],
    ['ROE', F.pc1(s.roe)], ['ROA', F.pc1(s.roa)], ['Biên lợi nhuận gộp', F.pc1(s.gm)], ['Tỷ suất cổ tức', F.pc1(s.dy)], ['Beta', F.n2(s.beta)], ['CP lưu hành', F.vol(s.sh)],
    ['Free float', F.pc1(s.ff)], ['Sở hữu nước ngoài', F.pc1(s.fo)], ['Đỉnh 52 tuần', F.p(s.hi52)], ['Đáy 52 tuần', F.p(s.lo52)], ['Cách đỉnh 52T', F.pct(s.fromHi), pc(s.fromHi)], ['Cách đáy 52T', F.pct(s.fromLo), pc(s.fromLo)],
    ['RSI (14)', F.n1(s.rsi)], ['So với SMA20', F.pct(s.sma20), pc(s.sma20)], ['So với SMA50', F.pct(s.sma50), pc(s.sma50)], ['So với SMA200', F.pct(s.sma200), pc(s.sma200)], ['KLTB 20 phiên', F.vol(s.avgVol)], ['KL tương đối', s.relVol == null ? '—' : n2.format(s.relVol) + '×'],
    ['Biến động ngày', F.pc1(s.vola)], ['Hiệu suất 1 tuần', F.pct(s.perfW), pc(s.perfW)], ['Hiệu suất 1 tháng', F.pct(s.perfM), pc(s.perfM)], ['Hiệu suất 3 tháng', F.pct(s.perfQ), pc(s.perfQ)], ['Hiệu suất 6 tháng', F.pct(s.perfH), pc(s.perfH)], ['Từ đầu năm', F.pct(s.perfYTD), pc(s.perfYTD)], ['Hiệu suất 1 năm', F.pct(s.perfY), pc(s.perfY)]];
  const peers = M.stocks.filter(p => p.ind === s.ind && p.mc > 0).sort((a, b) => b.mc - a.mc).slice(0, 12);
  if (!peers.includes(s)) peers.push(s);
  app.innerHTML = `
  <div class="qhead"><div><h1>${esc(s.c)} <span class="muted" style="font-weight:500;font-size:.6em">${esc(s.ex)}</span> <button class="btn wbtn" id="star" data-w="${esc(s.c)}"><span></span> Theo dõi</button></h1><div>${esc(s.nm || s.n)}</div>
      <div class="qmeta"><span>${esc(s.sec)} › ${esc(s.ind)}</span></div>${(s.sig || []).length ? `<div class="tags">${s.sig.map(k => `<span>${esc(M.signals[k] || k)}</span>`).join('')}</div>` : ''}</div>
    <div><div class="px ${k}">${F.p(s.p)}</div><div class="chg ${k}">${s.chg > 0 ? '+' : ''}${F.n2(s.chg)} (${F.pct(s.pct)})</div></div>
    <div class="qmeta"><span>Tham chiếu <b class="ref">${F.p(s.ref)}</b></span><span>Trần <b class="ce">${F.p(s.ce)}</b></span><span>Sàn <b class="fl">${F.p(s.fl)}</b></span>
      <span>Mở cửa <b>${F.p(s.o)}</b></span><span>Cao <b>${F.p(s.h)}</b></span><span>Thấp <b>${F.p(s.l)}</b></span><span>Khối lượng <b>${F.int(s.vol)}</b></span><span>Giá trị <b>${F.vol(s.val)}</b></span><span>Phiên <b>${fmtDate(s.last)}</b></span></div></div>
  <section class="panel"><div class="bar2 chartbar" style="margin:0 0 8px">
    <div class="seg" role="group" aria-label="Khung thời gian">${[['D', 'Ngày'], ['W', 'Tuần'], ['M', 'Tháng']].map(t => `<button class="btn" data-tf="${t[0]}">${t[1]}</button>`).join('')}</div>
    <div class="seg" role="group" aria-label="Khoảng thời gian">${RANGES.map(r => `<button class="btn" data-r="${r[1]}">${r[0]}</button>`).join('')}</div>
    <div class="seg" role="group" aria-label="Chỉ báo">${[['bb', 'Bollinger'], ['rsi', 'RSI'], ['macd', 'MACD'], ['cmp', 'So với VN-Index']].map(t => `<button class="btn" data-ind="${t[0]}">${t[1]}</button>`).join('')}</div>
    <span class="legend" id="lg"></span><span class="muted" id="since" style="font-size:12px"></span><span class="ohlc muted" id="ohlc" style="flex-basis:100%"></span></div>
    <div class="chartwrap"><canvas id="ch" aria-label="Biểu đồ nến giá ${esc(s.c)}"></canvas></div></section>
  <section class="panel" style="margin-top:14px"><h2>Khối ngoại</h2>
    <div class="qmeta" style="margin-bottom:8px"><span>Mua <b>${F.vol(s.fbuy)}</b></span><span>Bán <b>${F.vol(s.fsell)}</b></span><span>Ròng phiên <b class="${pc(s.fnet)}">${F.money(s.fnet)}</b></span><span>Ròng 5 phiên <b class="${pc(s.f5)}">${F.money(s.f5)}</b></span><span>Ròng 20 phiên <b class="${pc(s.f20)}">${F.money(s.f20)}</b></span><span>Sở hữu NN <b>${F.pc1(s.fo)}</b></span><span>Room ngoại còn lại <b>${F.pc1(s.room)}</b></span></div>
    <div class="chartwrap" style="height:180px"><canvas id="fch" aria-label="Giá trị mua bán ròng của khối ngoại 60 phiên"></canvas></div></section>
  <div id="evp"></div>
  <div id="hold"></div>
  <div class="grid qgrid">
    <section class="panel"><h2>Chỉ số cơ bản và kỹ thuật</h2><div class="kv">${kv.map(x => `<div><span>${x[0]}</span><b class="${x[2] || ''}">${x[1]}</b></div>`).join('')}</div></section>
    <section class="panel" style="padding:14px 0 0"><h2 style="padding:0 14px">Cùng nhóm ngành: ${esc(s.ind)}</h2><div class="scroll"><table><thead><tr><th>Mã</th><th>Tên</th><th class="num">Vốn hoá (tỷ)</th><th class="num">P/E</th><th class="num">P/B</th><th class="num">ROE</th><th class="num">1 năm</th><th class="num">Giá</th><th class="num">% phiên</th></tr></thead>
      <tbody>${peers.map(p => `<tr data-c="${esc(p.c)}" ${p === s ? 'style="font-weight:700;background:var(--hover)"' : ''}><td class="code"><a href="#ma-${esc(p.c)}">${esc(p.c)}</a></td><td class="name">${esc(p.n)}</td><td class="num">${F.int(p.mc)}</td><td class="num">${F.n2(p.pe)}</td><td class="num">${F.n2(p.pb)}</td><td class="num">${F.pc1(p.roe)}</td><td class="num ${pc(p.perfY)}">${F.pct(p.perfY)}</td><td class="num ${bc(p)}">${F.p(p.p)}</td><td class="num ${pc(p.pct)}">${F.pct(p.pct)}</td></tr>`).join('')}</tbody></table></div></section>
  </div>
  <p class="muted" style="font-size:13px">Xem thêm báo cáo tài chính trên <a href="https://dstock.vndirect.com.vn/tong-quan/${encodeURIComponent(s.c)}" target="_blank" rel="noopener">VNDirect dstock</a>.</p>`;
  rowLinks();
  { const b = $('#star'); starBtn(b); b.onclick = () => { togW(code); starBtn(b); }; }
  const evBox = $('#evp'), holdBox = $('#hold');
  loadEvents().then(ev => { const a = ev.filter(e => e.c === code), box = evBox; if (!a.length || !document.body.contains(box)) return;
    box.innerHTML = `<section class="panel" style="margin-top:14px"><h2>Sự kiện quyền</h2>${a.map(e => `<div class="evrow"><span>${fmtDate(e.d)}</span><span class="evl ev-${esc(e.type)}">${esc(e.label)}</span><span class="evn">${esc(e.note)}</span><span class="num">${esc(evValue(e))}</span></div>`).join('')}</section>`; });
  loadHolders(code).then(hh => { const a = hh[code] || [], box = holdBox; if (!a.length || !document.body.contains(box)) return;
    const mx = Math.max(...a.map(x => x.pct || 0), 1);
    box.innerHTML = `<section class="panel" style="margin-top:14px;padding:14px 0 0"><h2 style="padding:0 14px">Cổ đông lớn và ban lãnh đạo</h2><div class="scroll"><table><thead><tr><th>Tên</th><th>Vai trò</th><th class="num">Số cổ phiếu</th><th style="min-width:160px">Tỷ lệ sở hữu</th><th class="num">Cập nhật</th></tr></thead><tbody>${a.map(x => `
      <tr style="cursor:default"><td class="name">${esc(x.name)}</td><td class="muted">${esc(x.role)}</td><td class="num">${F.int(x.shares)}</td><td><span class="own"><i style="width:${(x.pct || 0) / mx * 100}%"></i></span><span class="num">${x.pct == null ? '—' : n2.format(x.pct) + '%'}</span></td><td class="num muted">${fmtDate(x.date)}</td></tr>`).join('')}</tbody></table></div></section>`; });
  const cv = $('#ch'); let data = null, hover = -1;
  const wrap = cv.parentElement, base = wrap.style.height;
  const setR = () => {
    app.querySelectorAll('[data-r]').forEach(b => b.setAttribute('aria-pressed', +b.dataset.r === qRange));
    app.querySelectorAll('[data-tf]').forEach(b => b.setAttribute('aria-pressed', b.dataset.tf === qOpt.tf));
    app.querySelectorAll('[data-ind]').forEach(b => b.setAttribute('aria-pressed', !!qOpt.ind[b.dataset.ind]));
    const extraH = (qOpt.ind.rsi ? 84 : 0) + (qOpt.ind.macd ? 96 : 0);
    wrap.style.height = extraH ? `calc(clamp(320px,52vh,520px) + ${extraH}px)` : base;
    const lg = qOpt.ind.cmp ? [[col('inkc'), esc(code)], [col('muted'), 'VN-Index']] : [['#e39b2d', 'SMA20'], ['#3d7fd9', 'SMA50'], ...(qOpt.ind.bb ? [['#8a7fd6', 'Bollinger 20,2']] : [])];
    $('#lg').innerHTML = lg.map(x => `<span><b style="background:${x[0]}"></b>${x[1]}</span>`).join('');
  };
  const save = () => { store.set('vnviz-chart', qOpt); setR(); draw(); };
  app.querySelectorAll('[data-r]').forEach(b => b.onclick = () => { qRange = +b.dataset.r; store.set('vnviz-range', qRange); save(); });
  app.querySelectorAll('[data-tf]').forEach(b => b.onclick = () => { qOpt.tf = b.dataset.tf; save(); });
  app.querySelectorAll('[data-ind]').forEach(b => b.onclick = () => { qOpt.ind[b.dataset.ind] = !qOpt.ind[b.dataset.ind]; save(); });
  let qIdx = M.indices.VNINDEX && M.indices.VNINDEX.hist;
  const draw = () => drawChart(cv, data, {range: qRange, tf: qOpt.tf, ind: qOpt.ind, idx: qIdx, hover, code});
  setR();
  onResize(cv, draw);
  const fcv = $('#fch'); onResize(fcv, () => drawFlow(fcv, data));
  let gotFull = false;
  loadHist(code).then(h => { if (gotFull || !document.body.contains(cv)) return; data = (h[code] || []); if (!data.length) $('#ohlc').textContent = 'Chưa có dữ liệu lịch sử'; draw(); drawFlow(fcv, data); })
    .catch(() => { if (!gotFull) $('#ohlc').textContent = 'Không tải được lịch sử giá'; });
  loadFull(code).then(rows => { if (!document.body.contains(cv) || !rows.length) return; gotFull = true; data = rows; $('#since').textContent = 'Lịch sử từ ' + fmtDate(rows[0][0]); draw(); drawFlow(fcv, data); }).catch(() => {});
  loadIdx().then(ix => { if (!document.body.contains(cv) || !ix.length) return; qIdx = ix; draw(); });
  cv.onmousemove = e => { if (!cv._x) return; const r = cv.getBoundingClientRect(); hover = cv._x(e.clientX - r.left); draw(); };
  cv.onmouseleave = () => { hover = -1; draw(); };
}
function drawFlow(cv, rows) {
  const dpr = devicePixelRatio || 1, W = cv.clientWidth, H = cv.clientHeight;
  if (!W || !H || !rows || !rows.length) return;
  cv.width = W * dpr; cv.height = H * dpr;
  const g = cv.getContext('2d'); g.setTransform(dpr, 0, 0, dpr, 0, 0);
  const D = rows.slice(-60), n = D.length, R = 58, B = 20, PW = W - R - 4, PH = H - B - 6;
  const mx = Math.max(1, ...D.map(r => Math.abs(r[6] || 0)));
  const Y = v => 6 + PH / 2 - v / mx * PH / 2, X = i => 4 + (i + .5) * PW / n, bw = Math.max(1, PW / n * .7);
  const up = col('up'), dn = col('dn'), ink = col('muted'), line = col('gridc');
  g.strokeStyle = line; g.beginPath(); g.moveTo(4, Math.round(Y(0)) + .5); g.lineTo(4 + PW, Math.round(Y(0)) + .5); g.stroke();
  D.forEach((r, i) => { const v = r[6] || 0; g.fillStyle = v >= 0 ? up : dn; const y = Y(Math.max(v, 0)); g.fillRect(X(i) - bw / 2, y, bw, Math.max(v ? 1 : 0, Math.abs(Y(v) - Y(0)))); });
  g.fillStyle = ink; g.font = '12px "Be Vietnam Pro",sans-serif'; g.textBaseline = 'middle'; g.textAlign = 'left';
  for (const v of [mx, 0, -mx]) g.fillText(F.money(v).replace('+', ''), W - R + 6, Y(v));
  g.textAlign = 'center'; const every = Math.max(1, Math.ceil(n / Math.max(2, Math.floor(PW / 90))));
  for (let i = Math.floor(every / 2); i < n; i += every) g.fillText(D[i][0].slice(8, 10) + '/' + D[i][0].slice(5, 7), X(i), H - B / 2);
}
function drawChart(cv, rows0, o) {
  const dpr = devicePixelRatio || 1, W = cv.clientWidth, H = cv.clientHeight;
  if (!W || !H) return;
  cv.width = W * dpr; cv.height = H * dpr;
  const g = cv.getContext('2d'); g.setTransform(dpr, 0, 0, dpr, 0, 0); g.clearRect(0, 0, W, H);
  if (!rows0) { g.fillStyle = col('muted'); g.font = '14px "Be Vietnam Pro",sans-serif'; g.fillText('Đang tải biểu đồ…', 12, 24); return; }
  const L = window.VNLib, rows = L.resample(rows0, o.tf);
  if (!rows.length) return;
  const cl = rows.map(r => r[4]), s20 = L.sma(cl, 20), s50 = L.sma(cl, 50), bb = o.ind.bb ? L.bollinger(cl, 20, 2) : null;
  const bars = o.tf === 'W' ? Math.ceil(o.range / 5) : o.tf === 'M' ? Math.ceil(o.range / 21) : o.range;
  const st = Math.max(0, rows.length - bars), D = rows.slice(st), n = D.length;
  const R = 58, B = 22, T = 8, gap = 12, rH = o.ind.rsi ? 72 : 0, mH = o.ind.macd ? 84 : 0;
  const avail = H - B - T - (rH && rH + gap) - (mH && mH + gap), PH = avail * .8, VT = T + PH + 6, VH = avail - PH - 6, PW = W - R - 4;
  const X = i => 4 + (i + .5) * PW / n;
  const ink = col('muted'), line = col('gridc'), up = col('up'), dn = col('dn'), fg = col('inkc');
  const cmp = o.ind.cmp && o.idx && o.idx.length;
  let sp = null, ip = null;
  if (cmp) {
    const im = new Map(o.idx), base = D[0][4];
    let last = null; ip = D.map(r => { const v = im.get(r[0]); if (v != null) last = v; return last; });
    if (o.tf !== 'D') { let j = 0; const ix = o.idx; ip = D.map(r => { while (j < ix.length - 1 && ix[j + 1][0] <= r[0]) j++; return ix[j][0] <= r[0] ? ix[j][1] : null; }); }
    const ib = ip.find(v => v != null);
    sp = D.map(r => (r[4] / base - 1) * 100); ip = ip.map(v => v == null || !ib ? null : (v / ib - 1) * 100);
  }
  let lo = Infinity, hi = -Infinity, vmax = 0;
  const ext = v => { if (v != null && isFinite(v)) { lo = Math.min(lo, v); hi = Math.max(hi, v); } };
  D.forEach((r, i) => {
    vmax = Math.max(vmax, r[5]);
    if (cmp) { ext(sp[i]); ext(ip[i]); return; }
    ext(r[3]); ext(r[2]); ext(s20[st + i]); ext(s50[st + i]); if (bb) { ext(bb.up[st + i]); ext(bb.lo[st + i]); }
  });
  const pad = (hi - lo) * .06 || 1; lo -= pad; hi += pad;
  const Y = v => T + (hi - v) / (hi - lo) * PH;
  g.font = '12px "Be Vietnam Pro",sans-serif'; g.textBaseline = 'middle'; g.lineWidth = 1;
  const yAxis = (a, b, top, h, fmt, ticks) => {
    const step = niceStep((b - a) / Math.max(2, ticks)); g.strokeStyle = line; g.fillStyle = ink; g.textAlign = 'left';
    for (let v = Math.ceil(a / step) * step; v <= b; v += step) { const y = Math.round(top + (b - v) / (b - a) * h) + .5; g.beginPath(); g.moveTo(4, y); g.lineTo(4 + PW, y); g.stroke(); g.fillText(fmt(Math.abs(v) < step / 1e6 ? 0 : v), W - R + 6, y); }
  };
  yAxis(lo, hi, T, PH, cmp ? (v => (v > 0 ? '+' : '') + n0.format(v) + '%') : (v => n2.format(v)), Math.floor(PH / 60));
  g.textAlign = 'center'; g.fillStyle = ink;
  const every = Math.max(1, Math.ceil(n / Math.max(2, Math.floor(PW / 90))));
  for (let i = Math.floor(every / 2); i < n; i += every) { const d = D[i][0]; g.fillText(o.tf === 'D' && n <= 260 ? d.slice(8, 10) + '/' + d.slice(5, 7) : d.slice(5, 7) + '/' + d.slice(2, 4), X(i), H - B / 2); }
  const cw = Math.max(1, PW / n * .7);
  D.forEach((r, i) => { g.fillStyle = r[4] >= r[1] ? up : dn; g.globalAlpha = .4; const vh = vmax ? r[5] / vmax * VH : 0; g.fillRect(X(i) - cw / 2, VT + VH - vh, cw, vh); g.globalAlpha = 1; });
  const path = (arr, off, c, w, Yf = Y) => { g.strokeStyle = c; g.lineWidth = w; g.beginPath(); let on = false; for (let i = 0; i < n; i++) { const v = arr[off + i]; if (v == null) continue; on ? g.lineTo(X(i), Yf(v)) : g.moveTo(X(i), Yf(v)); on = true; } g.stroke(); g.lineWidth = 1; };
  if (cmp) { path(ip, 0, ink, 1.5); path(sp, 0, fg, 2); }
  else {
    if (bb) {
      g.fillStyle = 'rgba(120,120,200,.10)'; g.beginPath(); let k = 0;
      for (let i = 0; i < n; i++) { const v = bb.up[st + i]; if (v == null) continue; k++ ? g.lineTo(X(i), Y(v)) : g.moveTo(X(i), Y(v)); }
      for (let i = n - 1; i >= 0; i--) { const v = bb.lo[st + i]; if (v != null) g.lineTo(X(i), Y(v)); }
      g.closePath(); g.fill(); path(bb.up, st, '#8a7fd6', 1); path(bb.lo, st, '#8a7fd6', 1);
    }
    D.forEach((r, i) => {
      const [, op, h, l, c] = r, x = X(i); g.strokeStyle = g.fillStyle = c >= op ? up : dn;
      g.beginPath(); g.moveTo(Math.round(x) + .5, Y(h)); g.lineTo(Math.round(x) + .5, Y(l)); g.stroke();
      const y1 = Y(Math.max(op, c)), y2 = Y(Math.min(op, c)); g.fillRect(x - cw / 2, y1, cw, Math.max(1, y2 - y1));
    });
    path(s20, st, '#e39b2d', 1.5); path(s50, st, '#3d7fd9', 1.5);
    const last = D[n - 1][4], ly = Y(last); g.fillStyle = last >= (D[n - 2] || D[n - 1])[4] ? up : dn;
    g.fillRect(W - R + 1, ly - 9, R - 2, 18); g.fillStyle = '#fff'; g.textAlign = 'left'; g.fillText(n2.format(last), W - R + 6, ly);
  }
  let top = T + avail + gap;
  const rs = o.ind.rsi ? L.rsi(cl, 14) : null, md = o.ind.macd ? L.macd(cl) : null;
  if (rs) {
    const Yr = v => top + (100 - v) / 100 * rH;
    g.strokeStyle = line; g.strokeRect(4.5, top + .5, PW - 1, rH - 1); g.setLineDash([3, 3]);
    for (const v of [30, 70]) { g.beginPath(); g.moveTo(4, Math.round(Yr(v)) + .5); g.lineTo(4 + PW, Math.round(Yr(v)) + .5); g.stroke(); }
    g.setLineDash([]); g.fillStyle = ink; g.textAlign = 'left'; g.fillText('RSI 14', 10, top + 10); for (const v of [30, 70]) g.fillText(v, W - R + 6, Yr(v));
    path(rs, st, '#b44fd6', 1.5, Yr); top += rH + gap;
  }
  if (md) {
    let a = 0; for (let i = 0; i < n; i++) for (const arr of [md.macd, md.signal]) { const v = arr[st + i]; if (v != null) a = Math.max(a, Math.abs(v)); }
    a = a || 1; const Ym = v => top + mH / 2 - v / a * mH / 2 * .9;
    g.strokeStyle = line; g.strokeRect(4.5, top + .5, PW - 1, mH - 1); g.beginPath(); g.moveTo(4, Math.round(Ym(0)) + .5); g.lineTo(4 + PW, Math.round(Ym(0)) + .5); g.stroke();
    for (let i = 0; i < n; i++) { const v = md.hist[st + i]; if (v == null) continue; g.fillStyle = v >= 0 ? up : dn; g.globalAlpha = .6; g.fillRect(X(i) - cw / 2, Math.min(Ym(v), Ym(0)), cw, Math.abs(Ym(v) - Ym(0))); g.globalAlpha = 1; }
    path(md.macd, st, '#3d7fd9', 1.5, Ym); path(md.signal, st, '#e39b2d', 1.5, Ym);
    g.fillStyle = ink; g.textAlign = 'left'; g.fillText('MACD 12,26,9', 10, top + 10); g.fillText(n2.format(a), W - R + 6, Ym(a)); g.fillText(n2.format(-a), W - R + 6, Ym(-a));
  }
  cv._x = px => Math.max(0, Math.min(n - 1, Math.floor((px - 4) / PW * n)));
  const i = o.hover >= 0 && o.hover < n ? o.hover : n - 1, r = D[i];
  if (o.hover >= 0) { g.strokeStyle = ink; g.setLineDash([3, 3]); g.beginPath(); g.moveTo(Math.round(X(i)) + .5, T); g.lineTo(Math.round(X(i)) + .5, H - B); g.stroke(); g.setLineDash([]); }
  const el = document.getElementById('ohlc'); if (!el) return;
  const extra = (rs && rs[st + i] != null ? `  RSI ${n1.format(rs[st + i])}` : '') + (md && md.macd[st + i] != null ? `  MACD ${n2.format(md.macd[st + i])}` : '');
  if (cmp) el.textContent = `${fmtDate(r[0])}  ${o.code} ${F.pct(sp[i])}  ·  VN-Index ${F.pct(ip[i])}` + extra;
  else { const prev = D[i - 1] || rows[st - 1], chg = prev ? (r[4] / prev[4] - 1) * 100 : null;
    el.textContent = `${fmtDate(r[0])}  Mở ${n2.format(r[1])}  Cao ${n2.format(r[2])}  Thấp ${n2.format(r[3])}  Đóng ${n2.format(r[4])}  ${chg == null ? '' : F.pct(chg)}  KL ${F.vol(r[5])}` + extra; }
}
function niceStep(x) { const p = 10 ** Math.floor(Math.log10(x)), f = x / p; return (f < 1.5 ? 1 : f < 3 ? 2 : f < 7 ? 5 : 10) * p; }

// ---------- tìm kiếm ----------
function bindSearch() {
  const q = $('#q'), ul = $('#sugg'); let items = [], sel = 0;
  const show = () => {
    const t = fold(q.value.trim()); if (!t || !M) { ul.hidden = true; return; }
    const T = t.toUpperCase();
    items = M.stocks.filter(s => s.c.startsWith(T)).sort((a, b) => a.c.length - b.c.length || (b.mc || 0) - (a.mc || 0))
      .concat(M.stocks.filter(s => !s.c.startsWith(T) && fold(s.n + ' ' + s.nm).includes(t)).sort((a, b) => (b.mc || 0) - (a.mc || 0))).slice(0, 8);
    sel = 0; ul.hidden = !items.length;
    ul.innerHTML = items.map((s, i) => `<li role="option" data-i="${i}" aria-selected="${i === sel}"><b>${esc(s.c)}</b><span>${esc(s.n)} · ${esc(s.ex)}</span></li>`).join('');
  };
  const go = s => { if (!s) return; location.hash = 'ma-' + s.c; q.value = ''; ul.hidden = true; q.blur(); };
  q.oninput = show;
  q.onkeydown = e => {
    if (e.key === 'ArrowDown' || e.key === 'ArrowUp') { e.preventDefault(); sel = (sel + (e.key === 'ArrowDown' ? 1 : -1) + items.length) % items.length; ul.querySelectorAll('li').forEach((li, i) => li.setAttribute('aria-selected', i === sel)); }
    if (e.key === 'Escape') ul.hidden = true;
  };
  $('#search').onsubmit = e => { e.preventDefault(); go(items[sel] || BY[q.value.trim().toUpperCase()]); };
  ul.onmousedown = e => { const li = e.target.closest('li'); if (li) { e.preventDefault(); go(items[+li.dataset.i]); } };
  q.onblur = () => setTimeout(() => { ul.hidden = true; }, 150);
  addEventListener('keydown', e => { if (e.key === '/' && document.activeElement.tagName !== 'INPUT') { e.preventDefault(); q.focus(); } });
}

// ---------- điều hướng ----------
function route() {
  cleanup.forEach(f => f()); cleanup = [];
  const h = decodeURIComponent(location.hash.slice(1)) || 'tong-quan';
  const v = h.startsWith('ma-') ? 'ma' : ['bo-loc', 'ban-do', 'nganh', 'lich', 'theo-doi'].includes(h) ? h : 'tong-quan';
  document.querySelectorAll('.tabs a').forEach(a => { if (a.dataset.v === v) a.setAttribute('aria-current', 'page'); else a.removeAttribute('aria-current'); });
  if (v === 'ma') viewQuote(h.slice(3).toUpperCase()); else if (v === 'bo-loc') viewScreener(); else if (v === 'ban-do') viewMap(); else if (v === 'nganh') viewSectors(); else if (v === 'lich') viewEvents(); else if (v === 'theo-doi') viewWatch(); else viewHome();
  scrollTo(0, 0);
}
bindSearch();
load().then(() => {
  addEventListener('hashchange', route); route();
  new MutationObserver(route).observe(document.documentElement, {attributes: true, attributeFilter: ['data-theme']});
  matchMedia('(prefers-color-scheme: dark)').addEventListener('change', route);
}).catch(e => { app.innerHTML = `<div class="empty"><h1>Không tải được dữ liệu</h1><p>${esc(e.message)}</p></div>`; });
}
