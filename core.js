'use strict';
// Phần dùng chung của mọi trang: định dạng số, tải dữ liệu, bản đồ nhiệt, ngôi sao theo dõi, chú giải thuật ngữ.
const $ = (s, r = document) => r.querySelector(s);
const $$ = (s, r = document) => [...r.querySelectorAll(s)];
const app = $('#app'), VL = window.VNLib;
const esc = v => String(v ?? '').replace(/[&<>"']/g, c => ({'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'}[c]));
const NF = d => new Intl.NumberFormat('vi-VN', {minimumFractionDigits: d, maximumFractionDigits: d});
const n0 = NF(0), n1 = NF(1), n2 = NF(2);
const F = {
  p: v => v == null ? '—' : n2.format(v),
  n2: v => v == null ? '—' : n2.format(v),
  n1: v => v == null ? '—' : n1.format(v),
  int: v => v == null ? '—' : n0.format(v),
  pct: v => v == null ? '—' : (v > 0 ? '+' : '') + n2.format(v) + '%',
  pct1: v => v == null ? '—' : (v > 0 ? '+' : '') + (Math.abs(v) >= 1000 ? n0 : n1).format(v) + '%',
  pc1: v => v == null ? '—' : n1.format(v) + '%',
  vol: v => v == null ? '—' : v >= 1e9 ? n2.format(v / 1e9) + ' tỷ' : v >= 1e6 ? n2.format(v / 1e6) + ' tr' : v >= 1e3 ? n1.format(v / 1e3) + ' N' : n0.format(v),
  vnd: v => v == null ? '—' : n0.format(v) + ' đ',
  money: v => v == null ? '—' : (v < 0 ? '−' : v > 0 ? '+' : '') + F.vol(Math.abs(v)),
  ty: v => v == null ? '—' : n1.format(v / 1e9),
  tyn: v => v == null ? '—' : (Math.abs(v) < 100 && v % 1 ? n1 : n0).format(v),   // số đã ở đơn vị tỷ
  x: v => v == null ? '—' : n2.format(v) + '×',
};
const pc = v => v == null || v === 0 ? 'ref' : v > 0 ? 'up' : 'dn';
const bc = s => !s.p || !s.ref ? 'ref' : s.ce && s.p >= s.ce ? 'ce' : s.fl && s.p <= s.fl ? 'fl' : s.p > s.ref ? 'up' : s.p < s.ref ? 'dn' : 'ref';
const fold = t => String(t).normalize('NFD').replace(/[̀-ͯ]/g, '').replace(/đ/gi, 'd').toLowerCase();
const store = {get(k, d) { try { return JSON.parse(localStorage.getItem(k)) ?? d; } catch { return d; } }, set(k, v) { try { localStorage.setItem(k, JSON.stringify(v)); } catch {} }};
const probe = document.createElement('span'); probe.hidden = true; document.body.append(probe);
const col = c => { probe.className = c; probe.hidden = false; const v = getComputedStyle(probe).color; probe.hidden = true; return v; };
const fmtDate = d => d ? esc(d.slice(8, 10) + '/' + d.slice(5, 7) + '/' + d.slice(0, 4)) : '—';
const dm = d => esc(d.slice(8, 10) + '/' + d.slice(5, 7));
const FONT = '"Be Vietnam Pro",system-ui,sans-serif';
const alive = el => el && document.body.contains(el);
// Trang mở thẳng trong trình duyệt (không nằm trong khung của ứng dụng khác): tải file và link chia sẻ mới dùng được.
const STANDALONE = (() => { try { return window.self === window.top; } catch { return false; } })();

let M = null, BY = Object.create(null), cleanup = [];
function onResize(el, fn) {
  let raf = 0; const ro = new ResizeObserver(() => { cancelAnimationFrame(raf); raf = requestAnimationFrame(() => alive(el) && fn()); });
  ro.observe(el); fn(); cleanup.push(() => ro.disconnect());
}
function canvas2d(cv) {
  const dpr = devicePixelRatio || 1, W = cv.clientWidth, H = cv.clientHeight;
  if (!W || !H) return null;
  cv.width = Math.round(W * dpr); cv.height = Math.round(H * dpr);
  const g = cv.getContext('2d'); g.setTransform(dpr, 0, 0, dpr, 0, 0); g.clearRect(0, 0, W, H);
  g.font = '12px ' + FONT; g.textBaseline = 'middle'; g.lineWidth = 1;
  return {g, W, H};
}

// ---------- tải dữ liệu ----------
const okJson = r => r.ok ? r.json() : Promise.reject(new Error('HTTP ' + r.status));
const files = {};
// Mỗi file chỉ tải một lần; lỗi mạng thì xoá khỏi bộ nhớ để lần mở sau thử lại. File chưa có (404) trả về `none`.
const getJson = (url, none) => files[url] ??= fetch(url).then(okJson).catch(e => {
  delete files[url];
  if (none !== undefined && e.message === 'HTTP 404') return none;
  throw e;
});
const loadHist = c => getJson('data/hist/' + c[0] + '.json', {});
const full = {};
// Lịch sử đầy đủ (sớm nhất từ 2000) của một mã; nếu thiếu file thì dùng bản 1 năm.
const loadFull = c => full[c] ??= getJson('data/full/' + c.slice(0, 2) + '.json')
  .then(g => { if (!g[c]) throw new Error('thiếu ' + c); return VL.decodeFull(g[c]); })
  .then(rows => rows.length && rows[rows.length - 1][0] >= M.asOf ? rows : loadHist(c).then(h => VL.extend(rows, h[c] || []), () => rows))
  .catch(() => { delete full[c]; return loadHist(c).then(h => h[c] || []); });
const loadFlow = () => getJson('data/flow.json', {});
const loadIdx = () => loadFlow().then(f => f.idx && f.idx.VNINDEX ? f.idx.VNINDEX.map(r => [r[0], r[4]]) : (M.indices.VNINDEX || {}).hist || [])
  .catch(() => (M.indices.VNINDEX || {}).hist || []);
// Cổ đông nằm trong data/info; chỉ đọc data/holders khi chưa chạy fetch_more.py.
const loadHolders = c => loadInfo(c).then(o => Object.keys(o).length ? {[c]: o.h || []} : getJson('data/holders/' + c[0] + '.json', {}));
const loadEvents = () => getJson('data/events.json', []);
const loadFin = c => getJson('data/fin/' + c[0] + '.json', {}).then(o => o[c] || null);
const loadInfo = c => getJson('data/info/' + c[0] + '.json', {}).then(o => o[c] || {});
const loadTin = c => getJson('data/tin/' + c[0] + '.json', {}).then(o => o[c] || []);
const loadNews = () => getJson('data/news.json', []);
const loadInsider = () => getJson('data/insider.json', []);
const failBox = (el, retry, what) => {
  if (!alive(el)) return;
  el.innerHTML = `<div class="empty"><p>Không tải được ${esc(what)}. Kiểm tra kết nối rồi thử lại.</p><button class="btn">Thử lại</button></div>`;
  $('button', el).onclick = () => { el.innerHTML = '<p class="empty">Đang tải…</p>'; retry(); };
};

async function load() {
  const r = await fetch('data/market.json');
  if (!r.ok) throw new Error('Máy chủ trả về mã ' + r.status);
  const rd = r.body.getReader(), parts = []; let got = 0; const est = 1.9e6;
  for (;;) {
    const {done, value} = await rd.read(); if (done) break;
    parts.push(value); got += value.length;
    $('#lp').style.width = Math.min(95, got / est * 100) + '%';
    $('#lt').textContent = n0.format(got / 1024) + ' KB';
  }
  M = JSON.parse(await new Blob(parts).text());
  M.signals = M.signals || {};
  for (const s of M.stocks) {
    BY[s.c] = s;
    s.fnetMc = s.mc > 0 && s.fnet != null ? s.fnet / (s.mc * 1e9) * 100 : null;
    s.gap = s.vol > 0 && s.o && s.ref ? (s.o / s.ref - 1) * 100 : null;
    s.age = s.ld ? (Date.parse(M.asOf) - Date.parse(s.ld)) / 31557600000 : null;
  }
}

// ---------- chú giải thuật ngữ ----------
const GL = {
  mc: 'Vốn hoá: giá nhân số cổ phiếu đang lưu hành.',
  pe: 'P/E: giá chia lợi nhuận trên mỗi cổ phiếu (4 quý gần nhất). P/E âm nghĩa là doanh nghiệp đang lỗ.',
  pb: 'P/B: giá chia giá trị sổ sách trên mỗi cổ phiếu.',
  ps: 'P/S: vốn hoá chia doanh thu 4 quý gần nhất.',
  eve: 'EV/EBITDA: (vốn hoá + nợ vay + lợi ích cổ đông thiểu số − tiền và đầu tư ngắn hạn) chia lợi nhuận trước thuế, lãi vay và khấu hao 4 quý. Không tính cho ngân hàng, chứng khoán, bảo hiểm.',
  eps: 'EPS: lợi nhuận sau thuế trên mỗi cổ phiếu, 4 quý gần nhất.',
  bvps: 'BVPS: vốn chủ sở hữu trên mỗi cổ phiếu.',
  roe: 'ROE: lợi nhuận sau thuế 4 quý chia vốn chủ sở hữu bình quân.',
  roa: 'ROA: lợi nhuận sau thuế 4 quý chia tổng tài sản bình quân.',
  gm: 'Biên lợi nhuận gộp: lợi nhuận gộp chia doanh thu thuần, 4 quý gần nhất.',
  npm: 'Biên lợi nhuận ròng: lợi nhuận sau thuế của công ty mẹ chia doanh thu thuần (ngân hàng: tổng thu nhập hoạt động), 4 quý gần nhất.',
  dy: 'Tỷ suất cổ tức tiền mặt 12 tháng so với giá hiện tại.',
  dyr: 'Số năm liên tiếp có trả cổ tức tiền mặt, tính đến năm nay. Nguồn có dữ liệu cổ tức từ năm 2022 nên con số này bị giới hạn.',
  revQ: 'Doanh thu quý gần nhất so với cùng kỳ năm trước.',
  niQ: 'Lợi nhuận sau thuế quý gần nhất so với cùng kỳ. Để trống nếu cùng kỳ bị lỗ.',
  revG: 'Doanh thu 4 quý gần nhất so với 4 quý trước đó.',
  niG: 'Lợi nhuận sau thuế 4 quý gần nhất so với 4 quý trước đó. Để trống nếu kỳ trước bị lỗ.',
  ni3: 'Tăng trưởng kép lợi nhuận sau thuế theo năm trong 3 năm gần nhất.',
  de: 'Nợ vay (ngắn và dài hạn) chia vốn chủ sở hữu.',
  cr: 'Tài sản ngắn hạn chia nợ ngắn hạn. Trên 1 là đủ tài sản ngắn hạn để trả nợ ngắn hạn.',
  fs: 'Điểm Piotroski (0–9): chấm 9 tiêu chí về lợi nhuận, dòng tiền, đòn bẩy và hiệu quả, so 4 quý gần nhất với 4 quý trước. Từ 7 trở lên là khoẻ. Chỉ tính cho doanh nghiệp phi tài chính.',
  fcfy: 'Dòng tiền tự do 4 quý (tiền từ kinh doanh trừ mua sắm tài sản cố định) chia vốn hoá.',
  pq: 'Số quý có lãi liên tiếp tính đến quý gần nhất (đếm tối đa 14 quý).',
  pep: 'P/E hiện tại cao hơn bao nhiêu % số tháng trong 5 năm gần nhất của chính mã đó. Càng thấp càng rẻ so với lịch sử.',
  pbp: 'P/B hiện tại cao hơn bao nhiêu % số tháng trong 5 năm gần nhất của chính mã đó.',
  tp: 'Trung bình giá mục tiêu mới nhất của từng công ty chứng khoán trong 12 tháng, đã điều chỉnh theo chia tách và cổ tức.',
  up: 'Chênh lệch giữa giá mục tiêu trung bình và giá hiện tại.',
  beta: 'Beta: mức biến động so với thị trường. Trên 1 là biến động mạnh hơn VN-Index.',
  vola: 'Mức biến động giá bình quân mỗi phiên trong 20 phiên.',
  rsi: 'RSI 14 phiên: trên 70 là quá mua, dưới 30 là quá bán.',
  sma: 'Chênh lệch giữa giá và trung bình động đơn giản của n phiên.',
  relVol: 'Khối lượng phiên chia khối lượng trung bình 20 phiên trước.',
  gap: 'Chênh lệch giữa giá mở cửa và giá tham chiếu.',
  fo: 'Tỷ lệ cổ phiếu do nhà đầu tư nước ngoài nắm giữ.',
  room: 'Phần cổ phiếu nước ngoài còn được mua, tính trên giới hạn sở hữu.',
  ff: 'Tỷ lệ cổ phiếu tự do chuyển nhượng.',
  fnet: 'Giá trị mua trừ giá trị bán của nhà đầu tư nước ngoài.',
  td: 'Giá trị mua trừ giá trị bán của khối tự doanh các công ty chứng khoán.',
};
const gl = (k, label) => GL[k] ? `<span class="gl" tabindex="0" data-gl="${k}">${label}</span>` : label;
{
  const tip = $('#tip'); let cur = null;
  const show = el => {
    cur = el; tip.innerHTML = `<div class="gltip">${esc(GL[el.dataset.gl])}</div>`; tip.hidden = false;
    const r = el.getBoundingClientRect(), w = tip.offsetWidth, h = tip.offsetHeight;
    tip.style.left = Math.max(8, Math.min(innerWidth - w - 8, r.left)) + 'px';
    tip.style.top = (r.bottom + h + 10 < innerHeight ? r.bottom + 6 : Math.max(8, r.top - h - 6)) + 'px';
  };
  const hide = () => { if (cur) { cur = null; tip.hidden = true; } };
  addEventListener('mouseover', e => { const el = e.target.closest && e.target.closest('[data-gl]'); if (el) show(el); else hide(); });
  addEventListener('focusin', e => { const el = e.target.closest('[data-gl]'); if (el) show(el); else hide(); });
  addEventListener('scroll', hide, {passive: true});
  addEventListener('keydown', e => { if (e.key === 'Escape') hide(); });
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
// nhãn, ngưỡng đậm nhất, cách ghi giá trị một mã, cách ghi thang màu, điểm giữa của thang
const METRICS = {pct: ['1 phiên', 4], perfW: ['1 tuần', 8], perfM: ['1 tháng', 15], perfQ: ['3 tháng', 25], perfH: ['6 tháng', 35], perfYTD: ['Từ đầu năm', 40], perfY: ['1 năm', 50],
  fnetMc: ['Khối ngoại ròng phiên', .05, s => F.money(s.fnet), t => n2.format(t) + '%'],
  relVol: ['Khối lượng tương đối', 2, s => s.relVol == null ? '—' : n1.format(s.relVol) + '×', t => n1.format(t) + '×', 1],
  pe: ['P/E', 20, s => F.n1(s.pe), t => n0.format(t), 12, -1], roe: ['ROE', 20, s => F.pc1(s.roe), t => n0.format(t) + '%', 5],
  niQ: ['Lợi nhuận quý so cùng kỳ', 60, s => F.pct1(s.niQ)], up: ['Chênh lệch giá mục tiêu', 40, s => F.pct1(s.up)]};
const mlabel = (m, s) => (METRICS[m][2] || (x => F.pct(x[m])))(s);
const mix = (a, b, t) => a.map((v, i) => Math.round(v + (b[i] - v) * t));
function heat(v, cap, s, metric) {
  if (metric === 'pct' && s) { const c = bc(s); if (c === 'ce') return 'rgb(150,45,190)'; if (c === 'fl') return 'rgb(14,128,170)'; }
  if (v == null) return 'rgb(70,72,78)';
  const mt = METRICS[metric] || [], mid = mt[4] || 0;
  if (metric === 'pe' && v <= 0) return 'rgb(110,30,36)';
  const t = Math.max(-1, Math.min(1, (v - mid) / (cap - (mid && cap > mid ? mid : 0)))) * (mt[5] || 1), z = [64, 67, 74];
  const c = t >= 0 ? (t < .5 ? mix(z, [22, 120, 68], t * 2) : mix([22, 120, 68], [30, 190, 100], t * 2 - 1))
                   : (t > -.5 ? mix(z, [140, 34, 40], -t * 2) : mix([140, 34, 40], [236, 60, 64], -t * 2 - 1));
  return `rgb(${c})`;
}
function scaleHTML(metric) {
  const [, cap, , fmt, mid = 0] = METRICS[metric], w = mid && cap > mid ? cap - mid : cap, vs = mid ? [-.66, -.33, 0, .33, .66, 1] : [-1, -.66, -.33, 0, .33, .66, 1];
  return '<div class="scale" aria-label="Thang màu">' + vs.map(t => mid + t * w).filter(v => metric !== 'pe' && metric !== 'relVol' || v > 0).map(v => `<i style="background:${heat(v, cap, null, metric)}">${fmt ? fmt(v) : (v > 0 ? '+' : '') + n0.format(v) + '%'}</i>`).join('') + '</div>';
}
function drawMap(cv, list, metric, compact, by = 'sec') {
  const k2 = canvas2d(cv); if (!k2) return; const {g, W, H} = k2;
  g.fillStyle = col('mapbg'); g.fillRect(0, 0, W, H);
  const cap = METRICS[metric][1], hits = [], heads = [];
  const secs = {};
  for (const s of list) if (s.mc > 0) (secs[s[by]] ??= []).push(s);
  const sl = Object.entries(secs).map(([k, a]) => [k, a.sort((x, y) => y.mc - x.mc), a.reduce((t, s) => t + s.mc, 0)]).sort((a, b) => b[2] - a[2]);
  const tot = sl.reduce((t, x) => t + x[2], 0);
  const rs = squarify(sl.map(x => x[2] / tot * W * H), 0, 0, W, H);
  g.textAlign = 'center'; g.textBaseline = 'middle';
  sl.forEach(([name, arr, sum], i) => {
    let [x, y, w, h] = rs[i];
    const head = h > 44 && w > 70 ? 16 : 0;
    if (head) { heads.push([x, y, w, head, name]); g.fillStyle = col('maphead'); g.font = '600 11px "Be Vietnam Pro",sans-serif'; g.textAlign = 'left'; g.fillText(fit(g, name.toUpperCase(), w - 8), x + 4, y + 9); g.textAlign = 'center'; }
    const ix = x + 1, iy = y + head + 1, iw = Math.max(0, w - 2), ih = Math.max(0, h - head - 2);
    const r2 = squarify(arr.map(s => s.mc / sum * iw * ih), ix, iy, iw, ih);
    arr.forEach((s, k) => {
      const [a, b, c, d] = r2[k];
      g.fillStyle = heat(s[metric], cap, s, metric); g.fillRect(a, b, c, d);
      g.strokeStyle = col('mapbg'); g.lineWidth = 1; g.strokeRect(a + .5, b + .5, c - 1, d - 1);
      hits.push([a, b, c, d, s]);
      const fs = Math.min(compact ? 22 : 30, (c - 6) / (s.c.length * .84), d / 2.2);
      if (fs >= 8) {
        g.fillStyle = '#fff'; g.font = `700 ${fs}px "Be Vietnam Pro",sans-serif`;
        const two = d > fs * 2.6 && fs >= 10;
        g.fillText(s.c, a + c / 2, b + d / 2 - (two ? fs * .45 : 0));
        if (two) { g.font = `500 ${Math.max(9, fs * .55)}px "Be Vietnam Pro",sans-serif`; const t = mlabel(metric, s); if (g.measureText(t).width <= c - 3) g.fillText(t, a + c / 2, b + d / 2 + fs * .6); }
      }
    });
  });
  cv._hits = hits; cv._heads = heads;
  if (!hits.length) { g.fillStyle = col('muted'); g.font = '14px ' + FONT; g.fillText('Không có mã nào trong lựa chọn này', W / 2, H / 2); }
}
function fit(g, t, w) { if (g.measureText(t).width <= w) return t; while (t.length > 1 && g.measureText(t + '…').width > w) t = t.slice(0, -1); return t + '…'; }
// Chuột: rê để xem, bấm để mở. Màn cảm ứng: chạm lần đầu để xem, chạm lại cùng mã để mở.
function bindMap(cv, metricFn) {
  const tip = $('#tip'); let picked = null;
  const at = e => { const r = cv.getBoundingClientRect(), x = e.clientX - r.left, y = e.clientY - r.top; if (cv._find) return cv._find(x, y); return (cv._hits || []).find(h => x >= h[0] && x < h[0] + h[2] && y >= h[1] && y < h[1] + h[3]); };
  const show = (e, touch) => {
    const h = at(e); if (!h) { tip.hidden = true; return null; }
    const s = h[4], m = metricFn();
    const peers = M.stocks.filter(p => p.ind === s.ind && p.mc > 0).sort((a, b) => b.mc - a.mc).slice(0, 8);
    if (!peers.includes(s)) peers.push(s);
    tip.innerHTML = `<h3>${esc(s.c)} <span class="muted">${esc(s.ex)}</span></h3><div class="muted">${esc(s.n)}<br>${esc(s.sec)} › ${esc(s.ind)}</div>
      <table><thead><tr><th></th><th class="num">Giá</th><th class="num">${esc(METRICS[m][0])}</th></tr></thead><tbody>${peers.map(p => `<tr class="${p === s ? 'me' : ''}"><td>${esc(p.c)}</td><td class="num ${bc(p)}">${F.p(p.p)}</td><td class="num ${pc(p[m])}">${mlabel(m, p)}</td></tr>`).join('')}</tbody></table>${touch ? '<p class="muted" style="margin:6px 0 0">Chạm lần nữa để mở trang mã</p>' : ''}`;
    tip.hidden = false; placeTip(tip, e); return s;
  };
  cv.onpointermove = e => { if (e.pointerType !== 'touch') show(e); };
  cv.onpointerleave = e => { if (e.pointerType !== 'touch') tip.hidden = true; };
  cv.onclick = e => {
    const r = cv.getBoundingClientRect(), X = e.clientX - r.left, Y = e.clientY - r.top, hd = cv._head && (cv._heads || []).find(q => X >= q[0] && X < q[0] + q[2] && Y >= q[1] && Y < q[1] + q[3]);
    if (hd) { tip.hidden = true; return cv._head(hd[4]); }
    const h = at(e); if (!h) { tip.hidden = true; picked = null; return; }
    if (e.pointerType === 'touch' && picked !== h[4]) { picked = show(e, true); return; }
    location.hash = 'ma-' + h[4].c;
  };
  const away = e => { if (e.target !== cv) { tip.hidden = true; picked = null; } };
  addEventListener('pointerdown', away); addEventListener('scroll', away, {passive: true});
  cleanup.push(() => { tip.hidden = true; removeEventListener('pointerdown', away); removeEventListener('scroll', away); });
}

// ---------- dòng bảng, ngôi sao theo dõi ----------
function rowLinks(root = app) {
  $$('tr[data-c],.evrow[data-c]', root).forEach(tr => tr.onclick = e => { if (e.target.closest('a,button,input') || String(getSelection())) return; location.hash = 'ma-' + tr.dataset.c; });
  $$('button.star[data-w]', root).forEach(b => b.onclick = () => { togW(b.dataset.w); starBtn(b); });
}
let watch = store.get('vnviz-watch', []);
if (!Array.isArray(watch)) watch = [];
const own = (o, k) => Object.prototype.hasOwnProperty.call(o, k);
const isW = c => watch.includes(c);
function togW(c) { watch = store.get('vnviz-watch', watch); if (!Array.isArray(watch)) watch = []; watch = isW(c) ? watch.filter(x => x !== c) : [...watch, c]; store.set('vnviz-watch', watch); }
function starBtn(b) { const on = isW(b.dataset.w); b.setAttribute('aria-pressed', on); b.setAttribute('aria-label', (on ? 'Bỏ theo dõi ' : 'Theo dõi ') + b.dataset.w); b.querySelector('span').textContent = on ? '★' : '☆'; }
const star = c => `<button class="star" data-w="${esc(c)}" aria-pressed="${isW(c)}" aria-label="${isW(c) ? 'Bỏ theo dõi' : 'Theo dõi'} ${esc(c)}"><span>${isW(c) ? '★' : '☆'}</span></button>`;
const codeLink = c => BY[c] ? `<a href="#ma-${esc(c)}">${esc(c)}</a>` : esc(c);
const seg = (label, items, attr, cur) => `<div class="seg" role="group" aria-label="${label}">${items.map(([k, v]) => `<button class="btn" data-${attr}="${k}" aria-pressed="${String(k) === String(cur)}">${v}</button>`).join('')}</div>`;
const press = (attr, cur, root = app) => $$(`[data-${attr}]`, root).forEach(b => b.setAttribute('aria-pressed', b.dataset[attr] === String(cur)));
const niceStep = x => { const p = 10 ** Math.floor(Math.log10(x)), f = x / p; return (f < 1.5 ? 1 : f < 3 ? 2 : f < 7 ? 5 : 10) * p; };

// Tải một file văn bản hoặc ảnh về máy. Trong khung nhúng trình duyệt chặn tải file: trả về false để nơi gọi sao chép thay.
function saveBlob(name, blob) {
  if (!STANDALONE) return false;
  const a = document.createElement('a'); a.href = URL.createObjectURL(blob); a.download = name; document.body.append(a); a.click(); a.remove();
  setTimeout(() => URL.revokeObjectURL(a.href), 5000); return true;
}
async function copyText(t) {
  try { await navigator.clipboard.writeText(t); return true; } catch {}
  const ta = document.createElement('textarea'); ta.value = t; ta.style.cssText = 'position:fixed;opacity:0'; document.body.append(ta); ta.select();
  let ok = false; try { ok = document.execCommand('copy'); } catch {} ta.remove(); return ok;
}
function toast(msg) {
  let t = $('#toast'); if (!t) { t = document.createElement('div'); t.id = 'toast'; t.setAttribute('role', 'status'); document.body.append(t); }
  t.textContent = msg; t.classList.add('on'); clearTimeout(t._h); t._h = setTimeout(() => t.classList.remove('on'), 2600);
}
const csvOf = (head, rows) => [head, ...rows].map(r => r.map(v => v == null ? '' : typeof v === 'number' ? v : /[",\n]/.test(v) ? '"' + String(v).replace(/"/g, '""') + '"' : v).join(',')).join('\n');
async function exportCsv(name, head, rows) {
  const t = csvOf(head, rows);
  if (saveBlob(name, new Blob(['\ufeff' + t], {type: 'text/csv;charset=utf-8'}))) return toast(`Đã tải ${name}, ${n0.format(rows.length)} dòng`);
  toast(await copyText(t) ? `Đã sao chép ${n0.format(rows.length)} dòng CSV, dán vào bảng tính để dùng` : 'Trình duyệt chặn cả tải file và sao chép');
}
