'use strict';
// Biểu đồ: plot() cho cột/đường đơn giản có tooltip, priceChart() cho nến với phóng to, kéo, chỉ báo.
const CLR = {s20: '#e39b2d', s50: '#3d7fd9', s200: '#b44fd6', bb: '#8a7fd6', blue: '#3d7fd9', orange: '#e39b2d'};
const colr = c => c && c[0] === '.' ? col(c.slice(1)) : c;

// Nhãn trục thời gian cho chuỗi ngày ISO: ưu tiên mốc đổi năm, rồi đổi tháng, rồi ngày; không chồng nhau.
function dateTicks(ds, X, minGap) {
  const n = ds.length; if (!n) return [];
  const span = (Date.parse(ds[n - 1]) - Date.parse(ds[0])) / 864e5, out = [];
  const cand = ds.map((d, i) => { const p = ds[i - 1]; if (!p) return null; return p.slice(0, 4) !== d.slice(0, 4) ? 2 : p.slice(0, 7) !== d.slice(0, 7) ? 1 : 0; });
  const put = (i, t) => { const x = X(i); if (out.every(o => Math.abs(o[0] - x) >= minGap)) out.push([x, t]); };
  cand.forEach((k, i) => { if (k === 2) put(i, ds[i].slice(0, 4)); });
  if (span < 1500) cand.forEach((k, i) => { if (k === 1) put(i, 'T' + +ds[i].slice(5, 7)); });
  if (span < 100) { const st = Math.max(1, Math.ceil(minGap / Math.max(1, X(1) - X(0)))); for (let i = Math.floor(st / 2); i < n; i += st) put(i, ds[i].slice(8, 10) + '/' + ds[i].slice(5, 7)); }
  return out;
}
const tickFmt = step => step >= 1 ? n0 : step >= .1 ? n1 : n2;
const shortTy = v => { const a = Math.abs(v); return (a >= 10 || !v ? n0 : n1).format(v) + ' tỷ'; };

/* o: {x:[nhãn], dates:bool, s:[{n:tên, t:'bar'|'line', d:[số], c:'.class'|màu, neg:màu khi âm, w}], fmt, axf, ref:[{v,label}], zero:bool} */
function plot(cv, o) {
  const draw = hover => {
    const k = canvas2d(cv); if (!k) return; const {g, W, H} = k;
    const ink = col('muted'), line = col('gridc'), n = o.x.length;
    const bars = o.s.filter(s => s.t === 'bar'), vals = o.s.flatMap(s => s.d).concat((o.ref || []).map(r => r.v)).filter(v => v != null && isFinite(v));
    if (!n || !vals.length) { g.fillStyle = ink; g.textAlign = 'center'; g.fillText('Chưa có dữ liệu', W / 2, H / 2); cv._hit = null; return; }
    let lo = Math.min(...vals), hi = Math.max(...vals);
    if (bars.length || o.zero) { lo = Math.min(0, lo); hi = Math.max(0, hi); }
    if (hi === lo) hi = lo + 1;
    const pad = (hi - lo) * .06; if (hi > 0 || !bars.length) hi += pad; if (lo < 0 || !bars.length) lo -= pad;
    const axf = o.axf || (v => tickFmt(step).format(v)), step = niceStep((hi - lo) / Math.max(2, Math.floor((H - 30) / 44)));
    const ticks = []; for (let v = Math.ceil(lo / step) * step; v <= hi; v += step) ticks.push(Math.abs(v) < step / 1e6 ? 0 : v);
    const R = Math.max(...ticks.map(v => g.measureText(axf(v)).width)) + 12, L = 4, T = 8, B = 22, PW = W - L - R, PH = H - T - B;
    const X = i => L + (i + .5) * PW / n, Y = v => T + (hi - v) / (hi - lo) * PH;
    g.strokeStyle = line; g.fillStyle = ink; g.textAlign = 'left';
    for (const v of ticks) { const y = Math.round(Y(v)) + .5; g.beginPath(); g.moveTo(L, y); g.lineTo(L + PW, y); g.stroke(); g.fillText(axf(v), W - R + 7, y); }
    const bw = PW / n, gw = Math.min(bars.length * 26, bw * (n > 60 ? .85 : .7)) / Math.max(1, bars.length);
    if (hover >= 0) { g.fillStyle = line; g.globalAlpha = .5; g.fillRect(X(hover) - bw / 2, T, bw, PH); g.globalAlpha = 1; }
    bars.forEach((s, j) => { const c = colr(s.c), neg = s.neg ? colr(s.neg) : c;
      s.d.forEach((v, i) => { if (v == null) return; g.fillStyle = v < 0 ? neg : c; const y0 = Y(0), y1 = Y(v); g.fillRect(X(i) - gw * bars.length / 2 + j * gw, Math.min(y0, y1), Math.max(1, gw - (gw > 6 ? 2 : 0)), Math.max(v ? 1 : 0, Math.abs(y1 - y0))); }); });
    if (lo < 0 && hi > 0) { g.strokeStyle = ink; const y = Math.round(Y(0)) + .5; g.beginPath(); g.moveTo(L, y); g.lineTo(L + PW, y); g.stroke(); }
    for (const r of o.ref || []) { g.strokeStyle = ink; g.setLineDash([4, 4]); const y = Math.round(Y(r.v)) + .5; g.beginPath(); g.moveTo(L, y); g.lineTo(L + PW, y); g.stroke(); g.setLineDash([]); }
    for (const s of o.s.filter(s => s.t === 'line')) { g.strokeStyle = colr(s.c); g.lineWidth = s.w || 2; g.lineJoin = 'round'; g.beginPath(); let on = false;
      s.d.forEach((v, i) => { if (v == null) { on = false; return; } on ? g.lineTo(X(i), Y(v)) : g.moveTo(X(i), Y(v)); on = true; }); g.stroke();
      if (n <= 14) { g.fillStyle = colr(s.c); s.d.forEach((v, i) => { if (v != null) { g.beginPath(); g.arc(X(i), Y(v), 3, 0, 7); g.fill(); } }); }
      if (hover >= 0 && s.d[hover] != null) { g.fillStyle = colr(s.c); g.beginPath(); g.arc(X(hover), Y(s.d[hover]), 4, 0, 7); g.fill(); } }
    g.lineWidth = 1; for (const r of o.ref || []) { const y = Math.round(Y(r.v)) + .5; if (r.l) { g.textAlign = 'left'; const w = g.measureText(r.l).width; g.fillStyle = col('panelc'); g.fillRect(L, y - 17, w + 6, 15); g.fillStyle = ink; g.fillText(r.l, L + 3, y - 9); } }
    g.fillStyle = ink; g.textAlign = 'center';
    if (o.dates) for (const [x, t] of dateTicks(o.x, X, 52)) g.fillText(t, Math.max(16, Math.min(W - R - 12, x)), H - B / 2);
    else { const mw = Math.max(...o.x.map(t => g.measureText(t).width)) + 8, every = Math.max(1, Math.ceil(mw / bw)); for (let i = n - 1; i >= 0; i -= every) g.fillText(o.x[i], X(i), H - B / 2); }
    cv._hit = x => x < L || x > L + PW ? -1 : Math.max(0, Math.min(n - 1, Math.floor((x - L) / bw)));
  };
  const tip = $('#tip');
  let h = -1;
  const move = e => {
    if (!cv._hit) return; const r = cv.getBoundingClientRect(), i = cv._hit(e.clientX - r.left);
    if (i !== h) { h = i; draw(h); }
    if (i < 0) { tip.hidden = true; return; }
    const fmt = o.fmt || F.n2;
    tip.innerHTML = `<h3>${o.dates ? fmtDate(o.x[i]) : esc(o.x[i])}</h3><table><tbody>${o.s.map(s => `<tr><td><i class="dot" style="background:${colr(s.d[i] < 0 && s.neg ? s.neg : s.c)}"></i>${esc(s.n)}</td><td class="num">${(s.fmt || fmt)(s.d[i])}</td></tr>`).join('')}</tbody></table>`;
    tip.hidden = false; placeTip(tip, e);
  };
  cv.onpointermove = move; cv.onpointerdown = move;
  cv.onpointerleave = () => { h = -1; tip.hidden = true; draw(-1); };
  draw(-1);
}
function placeTip(tip, e) {
  const w = tip.offsetWidth, h = tip.offsetHeight;
  tip.style.left = (e.clientX + 16 + w > innerWidth ? Math.max(8, e.clientX - w - 16) : e.clientX + 16) + 'px';
  tip.style.top = Math.max(8, Math.min(innerHeight - h - 8, e.clientY + 14)) + 'px';
}
// Vẽ và tự vẽ lại khi đổi cỡ. Gọi lại với cùng canvas thì thay nội dung, không gắn thêm bộ theo dõi.
function plotIn(cv, o) { cv._o = o; if (cv._ro) return plot(cv, o); cv._ro = true; onResize(cv, () => plot(cv, cv._o)); }
const legend = items => `<span class="legend">${items.map(([c, t]) => `<span><b style="background:${c[0] === '.' ? `var(--${c.slice(1)})` : c}"></b>${esc(t)}</span>`).join('')}</span>`;

// ---------- BIỂU ĐỒ GIÁ ----------
/* st: {tf, ind:{bb,rsi,macd,cmp,log,s20,s50,s200,ev}, range}; info: phần tử hiện giá trị tại con trỏ */
function priceChart(cv, st, {code, info, onView}) {
  let raw = null, idx = null, evs = [], rows = [], K = null, view = null, hv = null, geo = null, manual = false;
  const barsOf = r => st.tf === 'W' ? Math.ceil(r / 5) : st.tf === 'M' ? Math.ceil(r / 21) : r;
  const prep = () => {
    rows = raw ? VL.resample(raw, st.tf) : [];
    const cl = rows.map(r => r[4]), pos = new Map();
    K = {cl, s20: VL.sma(cl, 20), s50: VL.sma(cl, 50), s200: VL.sma(cl, 200), bb: VL.bollinger(cl, 20, 2), rsi: VL.rsi(cl, 14), macd: VL.macd(cl), va: VL.sma(rows.map(r => r[5]), 20)};
    // sự kiện gắn vào nến đầu tiên có ngày từ ngày không hưởng quyền trở đi
    let j = 0; for (const e of [...evs].sort((a, b) => a.d < b.d ? -1 : 1)) { while (j < rows.length && rows[j][0] < e.d) j++; if (j < rows.length && e.d >= rows[0][0]) (pos.get(j) || pos.set(j, []).get(j)).push(e); }
    K.ev = pos; K.idx = null;
    if (idx && idx.length) { let q = 0; K.idx = rows.map(r => { while (q < idx.length - 1 && idx[q + 1][0] <= r[0]) q++; return idx[q][0] <= r[0] ? idx[q][1] : null; }); }
  };
  const reset = () => { const n = rows.length, w = Math.min(n, Math.max(5, barsOf(st.range))); view = {a: n - w, b: n}; manual = false; };
  const clampView = () => {
    const n = rows.length, w = Math.max(10, Math.min(n, view.b - view.a)); let a = view.a;
    a = Math.max(0, Math.min(n - w, a)); view = {a, b: a + w};
  };
  const zoom = (f, cx = .5) => { const w = view.b - view.a, m = view.a + w * cx, nw = Math.max(10, Math.min(rows.length, w * f)); view = {a: m - nw * cx, b: m - nw * cx + nw}; clampView(); manual = true; onView && onView(); draw(); };
  const pan = d => { view.a += d; view.b += d; clampView(); manual = true; onView && onView(); draw(); };

  function render(c, W, H, dpr, title) {
    const g = c.getContext('2d'); g.setTransform(dpr, 0, 0, dpr, 0, 0); g.clearRect(0, 0, W, H);
    g.textBaseline = 'middle'; g.lineWidth = 1; g.font = '12px ' + FONT;
    const ink = col('muted'), line = col('gridc'), up = col('up'), dn = col('dn'), fg = col('inkc'), I = st.ind;
    if (title) { g.fillStyle = col('panelc'); g.fillRect(0, 0, W, H); g.fillStyle = fg; g.font = '700 18px ' + FONT; g.textAlign = 'left'; g.fillText(title, 10, 18); g.font = '12px ' + FONT; }
    if (!rows.length) { g.fillStyle = ink; g.textAlign = 'left'; g.fillText(raw ? 'Chưa có dữ liệu giá' : 'Đang tải biểu đồ…', 12, 24); return null; }
    const s0 = Math.max(0, Math.floor(view.a)), s1 = Math.min(rows.length, Math.ceil(view.b)), n = s1 - s0, D = rows.slice(s0, s1);
    const T = title ? 36 : 8, B = 22, gap = 12, rH = I.rsi ? 72 : 0, mH = I.macd ? 84 : 0, avail = H - B - T - (rH && rH + gap) - (mH && mH + gap);
    const PH = avail * .8, VT = T + PH + 6, VH = avail - PH - 6, cmp = I.cmp && K.idx;
    let lo = Infinity, hi = -Infinity, vmax = 0;
    const ext = v => { if (v != null && isFinite(v)) { if (v < lo) lo = v; if (v > hi) hi = v; } };
    let sp = null, ip = null;
    if (cmp) {   // cả hai đường cùng bắt đầu từ ngày đầu tiên mà chỉ số có số liệu
      const i0 = Math.max(0, D.findIndex((_, i) => K.idx[s0 + i] != null)), pb = D[i0][4], ib = K.idx[s0 + i0];
      sp = D.map((r, i) => i < i0 ? null : (r[4] / pb - 1) * 100); ip = D.map((_, i) => i < i0 || !ib ? null : (K.idx[s0 + i] / ib - 1) * 100);
    }
    D.forEach((r, i) => { vmax = Math.max(vmax, r[5]); if (cmp) { ext(sp[i]); ext(ip[i]); return; } ext(r[3]); ext(r[2]); for (const k of ['s20', 's50', 's200']) if (I[k]) ext(K[k][s0 + i]); if (I.bb) { ext(K.bb.up[s0 + i]); ext(K.bb.lo[s0 + i]); } });
    const log = I.log && !cmp && lo > 0, f = log ? Math.log : v => v, inv = log ? Math.exp : v => v;
    let a = f(lo), b = f(hi); const pad = (b - a) * .06 || Math.abs(b) * .02 || 1; a -= pad; b += pad;
    const Y = v => T + (b - f(v)) / (b - a) * PH, Yi = y => inv(b - (y - T) / PH * (b - a));
    const step = niceStep((inv(b) - inv(a)) / Math.max(2, Math.floor(PH / 56))), ticks = [];
    if (log) { const raw10 = []; for (let e = Math.floor(Math.log10(inv(a))) - 1; e <= Math.log10(inv(b)) + 1; e++) for (const m of [1, 1.5, 2, 3, 5, 7]) raw10.push(m * 10 ** e); let ly = 1e9; for (const v of raw10) if (v > inv(a) && v < inv(b) && ly - Y(v) >= 26) { ticks.push(v); ly = Y(v); } }
    else for (let v = Math.ceil(a / step) * step; v <= b; v += step) ticks.push(Math.abs(v) < step / 1e6 ? 0 : v);
    const pf = cmp ? v => (v > 0 ? '+' : '') + tickFmt(step).format(v) + '%' : v => (hi >= 1000 ? n0 : log ? (v < 10 ? n2 : n1) : tickFmt(step)).format(v);
    const last = rows[s1 - 1][4], lab = n2.format(last);
    const R = Math.max(46, g.measureText(lab).width + 14, ...ticks.map(v => g.measureText(pf(v)).width + 12)), PW = W - R - 4, off = s0 - view.a, vw = view.b - view.a;
    const X = i => 4 + (i + off + .5) * PW / vw, cw = Math.max(1, PW / vw * .7);
    g.strokeStyle = line; g.fillStyle = ink; g.textAlign = 'left';
    for (const v of ticks) { const y = Math.round(Y(v)) + .5; g.beginPath(); g.moveTo(4, y); g.lineTo(4 + PW, y); g.stroke(); if (cmp || Math.abs(y - Y(last)) > 15) g.fillText(pf(v), W - R + 6, y); }
    g.textAlign = 'center'; for (const [x, t] of dateTicks(D.map(r => r[0]), X, 58)) if (x > 12 && x < 4 + PW - 8) { g.fillText(t, x, H - B / 2); g.globalAlpha = .5; g.beginPath(); g.moveTo(Math.round(x) + .5, T); g.lineTo(Math.round(x) + .5, H - B); g.stroke(); g.globalAlpha = 1; }
    g.save(); g.beginPath(); g.rect(4, 0, PW, H); g.clip();
    g.globalAlpha = .4; D.forEach((r, i) => { g.fillStyle = r[4] >= r[1] ? up : dn; const vh = vmax ? r[5] / vmax * VH : 0; g.fillRect(X(i) - cw / 2, VT + VH - vh, cw, vh); }); g.globalAlpha = 1;
    const path = (arr, o0, c2, w, Yf = Y) => { g.strokeStyle = c2; g.lineWidth = w; g.lineJoin = 'round'; g.beginPath(); let on = false; for (let i = 0; i < n; i++) { const v = arr[o0 + i]; if (v == null) { on = false; continue; } on ? g.lineTo(X(i), Yf(v)) : g.moveTo(X(i), Yf(v)); on = true; } g.stroke(); g.lineWidth = 1; };
    if (vmax) path(K.va, s0, ink, 1, v => VT + VH - Math.min(1, v / vmax) * VH);
    if (cmp) { path(ip, 0, ink, 1.5); path(sp, 0, fg, 2); }
    else {
      if (I.bb) { g.fillStyle = 'rgba(120,120,200,.10)'; g.beginPath(); let k = 0; for (let i = 0; i < n; i++) { const v = K.bb.up[s0 + i]; if (v != null) k++ ? g.lineTo(X(i), Y(v)) : g.moveTo(X(i), Y(v)); } for (let i = n - 1; i >= 0; i--) { const v = K.bb.lo[s0 + i]; if (v != null) g.lineTo(X(i), Y(v)); } g.closePath(); g.fill(); path(K.bb.up, s0, CLR.bb, 1); path(K.bb.lo, s0, CLR.bb, 1); }
      if (cw < 1.6 && n > 900) path(K.cl, s0, fg, 1.4);      // quá dày để vẽ nến
      else D.forEach((r, i) => { const x = X(i); g.strokeStyle = g.fillStyle = r[4] >= r[1] ? up : dn; g.beginPath(); g.moveTo(Math.round(x) + .5, Y(r[2])); g.lineTo(Math.round(x) + .5, Y(r[3])); g.stroke(); const y1 = Y(Math.max(r[1], r[4])), y2 = Y(Math.min(r[1], r[4])); g.fillRect(x - cw / 2, y1, cw, Math.max(1, y2 - y1)); });
      for (const k of ['s20', 's50', 's200']) if (I[k]) path(K[k], s0, CLR[k], 1.5);
    }
    if (I.ev) for (const [i, es] of K.ev) if (i >= s0 && i < s1) { const x = X(i - s0), y = T + PH - 9; g.fillStyle = es.some(e => e.type === 'DIVIDEND') ? CLR.blue : CLR.s200; g.beginPath(); g.arc(x, y, 7, 0, 7); g.fill(); g.fillStyle = '#fff'; g.font = '700 9px ' + FONT; g.textAlign = 'center'; g.fillText(es.some(e => e.type === 'DIVIDEND') ? 'C' : 'T', x, y + .5); g.font = '12px ' + FONT; }
    g.restore();
    if (!cmp && last) { const pv = rows[s1 - 2], ly = Y(last); g.fillStyle = !pv || last >= pv[4] ? up : dn; g.fillRect(W - R + 1, ly - 9, R - 2, 18); g.fillStyle = '#fff'; g.textAlign = 'left'; g.fillText(lab, W - R + 6, ly); }
    let top = T + avail + gap;
    const pane = (h, label) => { g.strokeStyle = line; g.strokeRect(4.5, top + .5, PW - 1, h - 1); g.fillStyle = ink; g.textAlign = 'left'; return () => { g.fillStyle = ink; g.fillText(label, 10, top + 10); }; };
    const clip = (h, fn) => { g.save(); g.beginPath(); g.rect(4, top, PW, h); g.clip(); fn(); g.restore(); };
    if (I.rsi) {
      const lb = pane(rH, 'RSI 14'), Yr = v => top + (100 - v) / 100 * rH; g.setLineDash([3, 3]);
      for (const v of [30, 70]) { const y = Math.round(Yr(v)) + .5; g.beginPath(); g.moveTo(4, y); g.lineTo(4 + PW, y); g.stroke(); g.fillText(v, W - R + 6, y); } g.setLineDash([]);
      clip(rH, () => path(K.rsi, s0, CLR.s200, 1.5, Yr)); lb(); top += rH + gap;
    }
    if (I.macd) {
      const m = K.macd; let mx = 0; for (let i = s0; i < s1; i++) for (const arr of [m.macd, m.signal]) if (arr[i] != null) mx = Math.max(mx, Math.abs(arr[i])); mx = mx || 1;
      const lb = pane(mH, 'MACD 12,26,9'), Ym = v => top + mH / 2 - v / mx * mH * .45; g.beginPath(); g.moveTo(4, Math.round(Ym(0)) + .5); g.lineTo(4 + PW, Math.round(Ym(0)) + .5); g.stroke();
      clip(mH, () => { g.globalAlpha = .6; for (let i = 0; i < n; i++) { const v = m.hist[s0 + i]; if (v == null) continue; g.fillStyle = v >= 0 ? up : dn; g.fillRect(X(i) - cw / 2, Math.min(Ym(v), Ym(0)), cw, Math.abs(Ym(v) - Ym(0))); } g.globalAlpha = 1; path(m.macd, s0, CLR.blue, 1.5, Ym); path(m.signal, s0, CLR.orange, 1.5, Ym); });
      lb(); g.fillStyle = ink; g.textAlign = 'left'; g.fillText(n2.format(mx), W - R + 6, Ym(mx)); g.fillText(n2.format(-mx), W - R + 6, Ym(-mx));
    }
    return {g, X, Y, Yi, T, PH, PW, R, B, W, H, s0, s1, sp, ip, pf, cmp, vw, i: x => Math.max(s0, Math.min(s1 - 1, Math.floor((x - 4) / PW * vw + view.a)))};
  }
  function draw() {
    if (!alive(cv)) return;
    const dpr = devicePixelRatio || 1, W = cv.clientWidth, H = cv.clientHeight; if (!W || !H) return;
    cv.width = Math.round(W * dpr); cv.height = Math.round(H * dpr);
    if (rows.length && !view) reset();
    geo = render(cv, W, H, dpr); if (!geo) return;
    const {g, X, T, PH, PW, R, B, s0} = geo, i = hv ? geo.i(hv.x) : geo.s1 - 1, r = rows[i], ink = col('muted'), fg = col('inkc');
    if (hv) {
      const x = Math.round(X(i - s0)) + .5; g.strokeStyle = ink; g.setLineDash([3, 3]); g.beginPath(); g.moveTo(x, T); g.lineTo(x, H - B); g.stroke();
      const tag = (t, x0, y0, w) => { g.fillStyle = fg; g.fillRect(x0, y0, w, 18); g.fillStyle = col('panelc'); g.fillText(t, x0 + 5, y0 + 9.5); };
      g.textAlign = 'left';
      if (hv.y > T && hv.y < T + PH) { const y = Math.round(hv.y) + .5; g.beginPath(); g.moveTo(4, y); g.lineTo(4 + PW, y); g.stroke(); g.setLineDash([]); const v = geo.Yi(hv.y); tag(geo.cmp ? geo.pf(v) : n2.format(v), W - R + 1, y - 9, R - 2); }
      g.setLineDash([]); const dt = r[0].slice(8, 10) + '/' + r[0].slice(5, 7) + '/' + r[0].slice(0, 4), w = g.measureText(dt).width + 10; tag(dt, Math.max(4, Math.min(4 + PW - w, x - w / 2)), H - B + 2, w);
    }
    if (!info) return;
    const p = rows[i - 1], chg = p ? (r[4] / p[4] - 1) * 100 : null, I = st.ind, part = (l, v, c = '') => `<span>${l} <b class="${c}">${v}</b></span>`;
    info.innerHTML = `<span>${fmtDate(r[0])}</span>` + (geo.cmp ? part(esc(code), F.pct(geo.sp[i - s0]), pc(geo.sp[i - s0])) + part('VN-Index', F.pct(geo.ip[i - s0]), pc(geo.ip[i - s0]))
      : part('Mở', F.p(r[1])) + part('Cao', F.p(r[2])) + part('Thấp', F.p(r[3])) + part('Đóng', F.p(r[4])) + (chg == null ? '' : `<b class="${pc(chg)}">${F.pct(chg)}</b>`) + part('KL', F.vol(r[5])))
      + (I.rsi && K.rsi[i] != null ? part('RSI', n1.format(K.rsi[i])) : '') + (I.macd && K.macd.macd[i] != null ? part('MACD', n2.format(K.macd.macd[i])) : '')
      + (I.ev && K.ev.get(i) ? K.ev.get(i).map(e => `<span class="evl">${esc(e.label)}</span>`).join('') : '');
  }
  // ---- chuột, cảm ứng, bàn phím
  const pts = new Map(); let drag = null, pinch = 0;
  const xy = e => { const r = cv.getBoundingClientRect(); return {x: e.clientX - r.left, y: e.clientY - r.top}; };
  cv.style.touchAction = 'pan-y'; cv.tabIndex = 0;
  cv.onpointerdown = e => { if (!view || !geo) return; pts.set(e.pointerId, xy(e)); try { cv.setPointerCapture(e.pointerId); } catch {} if (pts.size === 1) drag = {x: xy(e).x, v: {...view}, moved: false}; else { drag = null; const [a, b] = [...pts.values()]; pinch = Math.abs(a.x - b.x) || 1; } hv = xy(e); draw(); };
  cv.onpointermove = e => {
    if (!view || !geo) return; const q = xy(e);
    if (pts.has(e.pointerId)) pts.set(e.pointerId, q);
    if (pts.size >= 2) { const [a, b] = [...pts.values()], d = Math.abs(a.x - b.x) || 1; if (Math.abs(d - pinch) > 2) { const f = pinch / d; pinch = d; hv = null; zoom(f, Math.max(0, Math.min(1, ((a.x + b.x) / 2 - 4) / geo.PW))); } return; }
    if (drag && Math.abs(q.x - drag.x) > 4) drag.moved = true;
    if (drag && drag.moved) { const d = (drag.x - q.x) / geo.PW * (drag.v.b - drag.v.a); view = {a: drag.v.a + d, b: drag.v.b + d}; clampView(); manual = true; onView && onView(); cv.style.cursor = 'grabbing'; }
    hv = q; draw();
  };
  const end = e => { pts.delete(e.pointerId); if (!pts.size) drag = null; cv.style.cursor = ''; if (e.type === 'pointercancel') { hv = null; draw(); } };
  cv.onpointerup = end; cv.onpointercancel = end;
  cv.onpointerleave = e => { if (e.pointerType === 'mouse' && !pts.size) { hv = null; draw(); } };
  cv.ondblclick = () => { reset(); onView && onView(); draw(); };
  cv.addEventListener('wheel', e => {
    if (!view || !geo) return;
    if (e.ctrlKey || e.metaKey) { e.preventDefault(); zoom(Math.exp(Math.max(-60, Math.min(60, e.deltaY)) / 160), Math.max(0, Math.min(1, (xy(e).x - 4) / geo.PW))); }
    else if (Math.abs(e.deltaX) > Math.abs(e.deltaY)) { e.preventDefault(); pan(e.deltaX / geo.PW * (view.b - view.a)); }
  }, {passive: false});
  cv.onkeydown = e => { if (!view) return; const w = view.b - view.a, k = {ArrowLeft: () => pan(-w * .1), ArrowRight: () => pan(w * .1), '+': () => zoom(.8), '=': () => zoom(.8), '-': () => zoom(1.25), Home: () => pan(-1e9), End: () => pan(1e9)}[e.key]; if (k) { e.preventDefault(); k(); } };
  onResize(cv, draw);
  return {
    data(d) { const keep = manual && view && rows.length ? rows.length - view.a : null, w = view ? view.b - view.a : 0; raw = d; prep(); if (keep) { view = {a: rows.length - keep, b: rows.length - keep + w}; clampView(); } else if (rows.length) reset(); draw(); },
    index(ix) { idx = ix; prep(); draw(); }, events(e) { evs = e; prep(); draw(); },
    refresh(keepView) { prep(); if (rows.length && !keepView) reset(); draw(); }, draw, zoom,
    get manual() { return manual; },
    png(title) { const c = document.createElement('canvas'); c.width = 2400; c.height = 1350; render(c, 1200, 675, 2, title); return new Promise(r => c.toBlob(r, 'image/png')); },
  };
}
