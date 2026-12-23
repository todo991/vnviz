'use strict';
// ---------- TỔNG QUAN ----------
const INAME = {VNINDEX: 'VN-Index', VN30: 'VN30', HNX: 'HNX-Index', UPCOM: 'UPCoM-Index'};
function sparkSvg(a) {
  const mn = Math.min(...a), mx = Math.max(...a), n = a.length;
  const pts = a.map((v, i) => `${(i / Math.max(1, n - 1) * 200).toFixed(1)},${(46 - (v - mn) / (mx - mn || 1) * 42).toFixed(1)}`).join(' ');
  return `<svg viewBox="0 0 200 48" preserveAspectRatio="none" aria-hidden="true"><polyline points="${pts}" fill="none" stroke="currentColor" class="${a[n - 1] >= a[0] ? 'up' : 'dn'}" stroke-width="1.6" vector-effect="non-scaling-stroke"/></svg>`;
}
const spark = h => sparkSvg(h.slice(-120).map(x => x[1]));
function miniTable(title, rows, valKey, valFmt, valHead, more) {
  return `<section class="panel"><h2>${title}</h2>${rows.length ? `<table><thead><tr><th>Mã</th><th class="num">Giá</th><th class="num">%</th><th class="num">${valHead}</th></tr></thead><tbody>${rows.map(s =>
    `<tr data-c="${esc(s.c)}"><td class="code"><a href="#ma-${esc(s.c)}" title="${esc(s.n)}">${esc(s.c)}</a></td><td class="num ${bc(s)}">${F.p(s.p)}</td><td class="num ${pc(s.pct)}">${F.pct(s.pct)}</td><td class="num">${valFmt(s[valKey])}</td></tr>`).join('')}</tbody></table>${more ? `<p class="more"><a href="#bo-loc?${more}">Xem tất cả</a></p>` : ''}` : '<p class="empty">Không có mã nào trong phiên này</p>'}</section>`;
}
const liveNote = () => M.live ? `<p class="note">Phiên ${fmtDate(M.asOf)} đang diễn ra. Số liệu lấy lúc ${esc(M.generated.slice(11))}, sẽ thay đổi đến khi đóng cửa.</p>` : '';
function viewHome() {
  const S = M.stocks, traded = S.filter(s => s.vol > 0 && s.p), liq = traded.filter(s => (s.avgVol || 0) >= 100000);
  const top = (a, f, n = 8) => [...a].sort(f).slice(0, n);
  const br = {ce: 0, up: 0, ref: 0, dn: 0, fl: 0}; for (const s of traded) br[bc(s)]++;
  const brN = traded.length || 1, BRN = {ce: 'Trần', up: 'Tăng', ref: 'Đứng giá', dn: 'Giảm', fl: 'Sàn'};
  const secs = VL.sectorStats(S, 'sec').filter(r => r.name !== 'Khác' && r.pct != null).map(r => [r.name, r.pct]).sort((a, b) => b[1] - a[1]);
  const smax = Math.max(...secs.map(x => Math.abs(x[1])), .5), vn = M.indices.VNINDEX;
  const headline = !vn ? 'Thị trường hôm nay' : `VN-Index ${vn.pct >= 0 ? 'tăng' : 'giảm'} ${n2.format(Math.abs(vn.pct))}% ${vn.pct >= 0 ? 'lên' : 'xuống'} ${n2.format(vn.close)} điểm`;
  const wa = watch.filter(c => BY[c]).slice(0, 12).map(c => BY[c]);
  const above = k => { const a = liq.filter(s => s[k] != null); return a.length ? a.filter(s => s[k] > 0).length / a.length * 100 : null; };
  const mac = M.macro || [];
  document.title = 'VNViz · ' + headline;
  app.innerHTML = `
  <h1>${esc(headline)}, ${n0.format(br.up + br.ce)} mã tăng và ${n0.format(br.dn + br.fl)} mã giảm</h1>${liveNote()}
  <div class="grid idx">${Object.keys(INAME).filter(k => M.indices[k] && VL.idxState(M.indices[k].date, M.asOf) !== 'off').map(k => { const x = M.indices[k], old = VL.idxState(x.date, M.asOf) === 'stale'; return `
    <a class="panel icard" href="#chi-so-${k}"${old ? ' style="opacity:.6"' : ''}><span class="nm">${INAME[k]}${old ? ` <small class="muted">phiên ${dm(x.date)}</small>` : ''}</span><span class="num ${pc(x.pct)}">${F.pct(x.pct)}</span>
    <span class="v">${n2.format(x.close)}</span><span class="num ${pc(x.chg)}">${(x.chg > 0 ? '+' : '') + n2.format(x.chg)}</span>
    ${spark(x.hist)}<span class="br muted"><span class="up">▲ ${x.adv ?? '—'}</span> · <span class="ref">■ ${x.unch ?? '—'}</span> · <span class="dn">▼ ${x.dec ?? '—'}</span> · ${F.int((x.val || 0) / 1e9)} tỷ</span></a>`; }).join('')}</div>
  ${wa.length ? `<section class="wstrip" aria-label="Mã đang theo dõi"><a href="#theo-doi" class="muted">Theo dõi</a>${wa.map(s => `<a href="#ma-${esc(s.c)}"><b>${esc(s.c)}</b> <span class="num ${bc(s)}">${F.p(s.p)}</span> <span class="num ${pc(s.pct)}">${F.pct(s.pct)}</span></a>`).join('')}</section>` : ''}
  <div class="grid home">
    <section class="panel mappanel"><div class="mapbar"><h2 style="margin:0">Bản đồ sàn HOSE, phiên ${fmtDate(M.asOf)}</h2>${scaleHTML('pct')}</div>
      <div class="fig"><canvas id="hm" role="img" aria-label="Bản đồ nhiệt cổ phiếu HOSE theo ngành"></canvas></div>
      <p class="muted hint">Diện tích ô theo vốn hoá, màu theo % thay đổi trong phiên. Tím là trần, xanh lam là sàn. <a href="#ban-do">Mở bản đồ đầy đủ</a></p></section>
    <div class="grid" style="align-content:start">
      <section class="panel"><h2>Độ rộng, ${n0.format(traded.length)} mã có giao dịch</h2>
        <div class="breadth">${Object.keys(br).map(k => `<i class="${k}" style="width:${br[k] / brN * 100}%;background:currentColor" title="${BRN[k]}: ${br[k]}"></i>`).join('')}</div>
        <div class="legend">${Object.keys(br).map(k => `<span><b class="${k}" style="background:currentColor"></b>${BRN[k]} ${n0.format(br[k])}</span>`).join('')}</div>
        <div class="meters">${[['sma20', 'Trên SMA20'], ['sma50', 'Trên SMA50'], ['sma200', 'Trên SMA200']].map(([k, l]) => { const v = above(k); return v == null ? '' : `<div><span>${l}</span><i><b style="width:${v}%"></b></i><span class="num">${n0.format(v)}%</span></div>`; }).join('')}<small class="muted">Tính trên ${n0.format(liq.length)} mã có khối lượng trung bình trên 100 nghìn cổ phiếu</small></div></section>
      <section class="panel"><h2>Ngành, % thay đổi theo vốn hoá</h2>${secs.map(([k, v]) => { const w = Math.abs(v) / smax * 50; return `
        <div class="srow"><a href="#bo-loc?${new URLSearchParams({sec: k})}" title="${esc(k)}">${esc(k)}</a><span class="t"><i class="${pc(v)}" style="background:currentColor;width:${w}%;left:${v >= 0 ? 50 : 50 - w}%"></i></span><span class="num ${pc(v)}">${F.pct(v)}</span></div>`; }).join('')}</section>
    </div>
  </div>
  <div class="grid two" style="margin-top:14px">
    <section class="panel"><h2>Tin mới</h2><div id="hn"><p class="empty">Đang tải…</p></div></section>
    <div class="grid" style="align-content:start"><section class="panel"><h2>Khối ngoại và tự doanh, 30 phiên</h2>${legend([[CLR.blue, 'Khối ngoại ròng (3 sàn)'], [CLR.orange, 'Tự doanh ròng']])}<canvas class="mc" id="hf"></canvas><p class="more"><a href="#dong-tien">Chi tiết dòng tiền</a></p></section>
    ${mac.length ? `<section class="panel"><h2>Hàng hoá và tỷ giá</h2><div class="mac">${mac.map(m => `<div title="${esc(m.u)}, ngày ${fmtDate(m.d)}"><span>${esc(m.n)}</span>${sparkSvg(m.h)}<b class="num">${m.v >= 1000 ? n0.format(m.v) : n2.format(m.v)}</b><span class="num ${pc(m.p1)}">${F.pct(m.p1)}</span></div>`).join('')}</div><p class="muted hint">Thay đổi so với phiên liền trước, số liệu đến ${fmtDate(mac.map(m => m.d).sort().pop())}.</p></section>` : ''}</div>
  </div>
  <section class="panel sec"><h2>Tín hiệu kỹ thuật phiên ${fmtDate(M.asOf)}</h2><div class="sigs">${Object.entries(M.signals).map(([k, l]) => { const n = S.filter(s => (s.sig || []).includes(k)).length; return `<button class="btn" data-sig="${esc(k)}" ${n ? '' : 'disabled'}><span>${esc(l)}</span><b>${n}</b></button>`; }).join('')}</div></section>
  <div class="grid sig">
    ${miniTable('Tăng mạnh nhất', top(liq, (a, b) => b.pct - a.pct), 'vol', F.vol, 'KL', 'av=100000~&pct=0~&sort=-pct')}
    ${miniTable('Giảm mạnh nhất', top(liq, (a, b) => a.pct - b.pct), 'vol', F.vol, 'KL', 'av=100000~&pct=~0&sort=pct')}
    ${miniTable('Giá trị giao dịch lớn nhất', top(traded, (a, b) => b.val - a.val), 'val', v => F.vol(v), 'GTGD', 'val=1~&sort=-val')}
    ${miniTable('Khối lượng đột biến', top(liq.filter(s => s.relVol), (a, b) => b.relVol - a.relVol), 'relVol', v => n1.format(v) + '×', 'KL/TB20', 'av=100000~&rv=1.5~&sort=-relVol')}
    ${miniTable('Khối ngoại mua ròng', top(traded.filter(s => s.fnet > 0), (a, b) => b.fnet - a.fnet), 'fnet', F.money, 'NN ròng', 'fnet=0~&tab=fr&sort=-fnet')}
    ${miniTable('Khối ngoại bán ròng', top(traded.filter(s => s.fnet < 0), (a, b) => a.fnet - b.fnet), 'fnet', F.money, 'NN ròng', 'fnet=~0&tab=fr&sort=fnet')}
    ${miniTable('Tự doanh mua ròng', top(S.filter(s => s.t1 > 0), (a, b) => b.t1 - a.t1), 't1', F.money, 'TD ròng', 't1=0~&tab=fr&sort=-t1')}
    ${miniTable('Tự doanh bán ròng', top(S.filter(s => s.t1 < 0), (a, b) => a.t1 - b.t1), 't1', F.money, 'TD ròng', 't1=~0&tab=fr&sort=t1')}
    ${miniTable('Sát đỉnh 52 tuần', top(liq.filter(s => s.fromHi >= -.5), (a, b) => b.pct - a.pct), 'hi52', F.p, 'Đỉnh 52T', 'av=100000~&hi=-0.5~&tab=te')}
    ${miniTable('Sát đáy 52 tuần', top(liq.filter(s => s.fromLo <= .5), (a, b) => a.pct - b.pct), 'lo52', F.p, 'Đáy 52T', 'av=100000~&lo=~0.5&tab=te')}
    ${miniTable('Quá mua, RSI trên 70', top(liq.filter(s => s.rsi > 70), (a, b) => b.rsi - a.rsi), 'rsi', F.n1, 'RSI', 'av=100000~&rsi=70~&tab=te&sort=-rsi')}
    ${miniTable('Quá bán, RSI dưới 30', top(liq.filter(s => s.rsi < 30), (a, b) => a.rsi - b.rsi), 'rsi', F.n1, 'RSI', 'av=100000~&rsi=~30&tab=te&sort=rsi')}
  </div>`;
  const cv = $('#hm'), hose = S.filter(s => s.ex === 'HOSE');
  onResize(cv, () => drawMap(cv, hose, 'pct', true)); bindMap(cv, () => 'pct');
  $$('[data-sig]').forEach(b => b.onclick = () => openScr({sig: b.dataset.sig}));
  rowLinks();
  const hn = $('#hn'), goN = () => loadNews().then(a => { if (!alive(hn)) return;
    const pick = a.filter(n => n[1] !== 'cb' && (n[1] !== 'vm' || true)).slice(0, 14); hn.innerHTML = pick.length ? `<ul class="news">${pick.map(n => newsRow(n[0], n[1], n[2], stripCode(n), n[4], n[5])).join('')}</ul><p class="more"><a href="#tin-tuc">Tất cả tin tức</a></p>` : '<p class="empty">Chưa có tin mới</p>'; }).catch(() => failBox(hn, goN, 'tin tức')); goN();
  const hf = $('#hf'); loadFlow().then(f => { if (alive(hf)) plotFlow(hf, f, 30); }).catch(() => { if (alive(hf)) plotFlow(hf, {}, 30); });
}
const stripCode = n => n[2].length === 1 && n[3].startsWith(n[2][0] + ':') ? n[3].slice(n[2][0].length + 1).trim() : n[3];
function flowSeries(f, n) {
  const I = f.idx || {}, days = (I.VNINDEX || []).slice(-n).map(r => r[0]), sum = new Map(days.map(d => [d, 0]));
  for (const c of ['VNINDEX', 'HNX', 'UPCOM']) for (const r of (I[c] || []).slice(-n - 30)) if (sum.has(r[0])) sum.set(r[0], sum.get(r[0]) + r[6]);
  const td = new Map((f.td || []).map(r => [r[0], r[1]]));
  return {days, fo: days.map(d => sum.get(d) / 1e9), td: days.map(d => td.has(d) ? td.get(d) / 1e9 : null)};
}
const plotFlow = (cv, f, n) => { const x = flowSeries(f, n); plotIn(cv, {x: x.days, dates: true, s: [{n: 'Khối ngoại', t: 'bar', d: x.fo, c: CLR.blue}, {n: 'Tự doanh', t: 'bar', d: x.td, c: CLR.orange}], fmt: v => v == null ? '—' : F.money(v * 1e9), axf: shortTy}); };

// ---------- DÒNG TIỀN ----------
let flSt = Object.assign({who: 'f', per: '1', n: 60}, store.get('vnviz-flow', {}));
function viewFlow() {
  document.title = 'Dòng tiền · VNViz';
  app.innerHTML = `<h1>Dòng tiền khối ngoại và tự doanh</h1>${liveNote()}
    <section class="panel"><div class="bar2" style="margin:0 0 8px"><p class="lead" id="flead"></p>${seg('Số phiên', [[30, '30 phiên'], [60, '60 phiên'], [120, '120 phiên']], 'fn', flSt.n)}</div>
      <div class="grid two"><figure><figcaption>Giá trị ròng mỗi phiên</figcaption>${legend([[CLR.blue, 'Khối ngoại'], [CLR.orange, 'Tự doanh']])}<canvas class="mc" id="g1"></canvas></figure>
      <figure><figcaption>Luỹ kế trong khoảng đã chọn</figcaption>${legend([[CLR.blue, 'Khối ngoại'], [CLR.orange, 'Tự doanh']])}<canvas class="mc" id="g2"></canvas></figure></div></section>
    <div class="bar2">${seg('Nhà đầu tư', [['f', 'Khối ngoại'], ['t', 'Tự doanh']], 'who', flSt.who)}${seg('Kỳ', [['1', 'Phiên gần nhất'], ['5', '5 phiên'], ['20', '20 phiên']], 'fp', flSt.per)}</div>
    <div class="grid two" id="ft"></div>
    <section class="panel sec"><h2 id="fsec"></h2><div class="gbars" id="fsb"></div></section>
    <div class="grid two sec"><section class="panel"><h2>Số mã tăng trừ số mã giảm trên HOSE</h2><canvas class="mc" id="g3"></canvas></section><section class="panel"><h2>Giá trị giao dịch HOSE</h2>${legend([[CLR.blue, 'Khớp lệnh'], [CLR.orange, 'Thoả thuận']])}<canvas class="mc" id="g4"></canvas></section></div>`;
  let fl = null;
  const save = () => { store.set('vnviz-flow', flSt); press('fn', flSt.n); press('who', flSt.who); press('fp', flSt.per); };
  const charts = () => {
    if (!fl) return; const n = flSt.n, x = flowSeries(fl, n); let a = 0, b = 0; plotFlow($('#g1'), fl, n);
    plotIn($('#g2'), {x: x.days, dates: true, zero: true, s: [{n: 'Khối ngoại', t: 'line', d: x.fo.map(v => a += v || 0), c: CLR.blue}, {n: 'Tự doanh', t: 'line', d: x.td.map(v => b += v || 0), c: CLR.orange}], fmt: v => F.money(v * 1e9), axf: shortTy});
    $('#flead').textContent = `${n} phiên qua, khối ngoại ${a >= 0 ? 'mua' : 'bán'} ròng ${n0.format(Math.abs(a))} tỷ, tự doanh ${b >= 0 ? 'mua' : 'bán'} ròng ${n0.format(Math.abs(b))} tỷ đồng`;
    const br = ((fl.br || {}).VNINDEX || []).slice(-n), val = (fl.val || []).slice(-n);
    plotIn($('#g3'), {x: br.map(r => r[0]), dates: true, s: [{n: 'Tăng trừ giảm', t: 'bar', d: br.map(r => r[1] - r[2]), c: '.up', neg: '.dn'}], fmt: v => (v > 0 ? '+' : '') + n0.format(v) + ' mã', axf: v => n0.format(v)});
    plotIn($('#g4'), {x: val.map(r => r[0]), dates: true, s: [{n: 'Khớp lệnh', t: 'line', d: val.map(r => r[1] / 1e9), c: CLR.blue}, {n: 'Thoả thuận', t: 'line', d: val.map(r => r[2] / 1e9), c: CLR.orange}], zero: true, fmt: v => n0.format(v) + ' tỷ', axf: shortTy});
  };
  const lists = () => {
    const k = flSt.who === 'f' ? {1: 'fnet', 5: 'f5', 20: 'f20'}[flSt.per] : 't' + flSt.per, who = flSt.who === 'f' ? 'Khối ngoại' : 'Tự doanh', a = M.stocks.filter(s => s[k]);
    const q = (d) => `${k}=${d > 0 ? '0~' : '~0'}&tab=fr&sort=${d > 0 ? '-' : ''}${k}`;
    $('#ft').innerHTML = miniTable(`${who} mua ròng nhiều nhất`, a.filter(s => s[k] > 0).sort((x, y) => y[k] - x[k]).slice(0, 15), k, F.money, 'Giá trị ròng', q(1)) + miniTable(`${who} bán ròng nhiều nhất`, a.filter(s => s[k] < 0).sort((x, y) => x[k] - y[k]).slice(0, 15), k, F.money, 'Giá trị ròng', q(-1));
    const sec = {}; for (const s of a) sec[s.sec] = (sec[s.sec] || 0) + s[k]; const l = Object.entries(sec).sort((x, y) => y[1] - x[1]), mx = Math.max(1, ...l.map(x => Math.abs(x[1])));
    $('#fsec').textContent = l.length ? `${who} mua ròng nhiều nhất ở ${l[0][0]}, bán ròng nhiều nhất ở ${l[l.length - 1][0]}` : 'Chưa có dữ liệu';
    $('#fsb').innerHTML = l.map(([n, v]) => { const w = Math.abs(v) / mx * 50; return `<div class="srow"><a href="#bo-loc?${new URLSearchParams({sec: n, tab: 'fr', sort: (v > 0 ? '-' : '') + k})}">${esc(n)}</a><span class="t"><i class="${pc(v)}" style="background:currentColor;width:${w}%;left:${v >= 0 ? 50 : 50 - w}%"></i></span><span class="num ${pc(v)}">${F.money(v)}</span></div>`; }).join('');
    rowLinks();
  };
  $$('[data-fn]').forEach(b => b.onclick = () => { flSt.n = +b.dataset.fn; save(); charts(); });
  $$('[data-who]').forEach(b => b.onclick = () => { flSt.who = b.dataset.who; save(); lists(); });
  $$('[data-fp]').forEach(b => b.onclick = () => { flSt.per = b.dataset.fp; save(); lists(); });
  lists(); loadFlow().then(f => { if (!alive($('#g1'))) return; fl = f; charts(); }).catch(() => { if (alive($('#flead'))) $('#flead').textContent = 'Không tải được chuỗi dòng tiền. Tải lại trang để thử lại.'; });
}

// ---------- TIN TỨC, GIAO DỊCH NỘI BỘ ----------
let nwSt = Object.assign({t: 'all', w: false}, store.get('vnviz-news', {}));
const ACT = {mua: ['Đã mua', 'up'], ban: ['Đã bán', 'dn'], dkmua: ['Đăng ký mua', 'up'], dkban: ['Đăng ký bán', 'dn'], vao: ['Thành cổ đông lớn', 'up'], ra: ['Thôi là cổ đông lớn', 'dn'], dk: ['Đăng ký giao dịch', ''], bc: ['Báo cáo giao dịch', '']};
function viewNews(tab) {
  document.title = 'Tin tức · VNViz'; const ins = tab === 'noi-bo';
  app.innerHTML = `<div class="mapbar"><h1 style="margin:0">${ins ? 'Giao dịch nội bộ và cổ đông lớn' : 'Tin tức và công bố thông tin'}</h1><div class="seg"><a class="btn" href="#tin-tuc" ${ins ? '' : 'aria-current="true"'}>Tin tức</a><a class="btn" href="#noi-bo" ${ins ? 'aria-current="true"' : ''}>Giao dịch nội bộ</a></div></div>
    <div class="bar2">${ins ? seg('Loại giao dịch', [['all', 'Tất cả'], ['buy', 'Mua'], ['sell', 'Bán'], ['big', 'Cổ đông lớn']], 'it', 'all') : seg('Loại tin', [['all', 'Tất cả'], ...Object.entries(KIND)], 'nt', nwSt.t)}
    <label class="wadd"><span class="sr">Lọc theo mã hoặc từ khoá</span><input id="nq" type="search" placeholder="Mã hoặc từ khoá" autocomplete="off"></label><label class="chk"><input type="checkbox" id="nw" ${nwSt.w ? 'checked' : ''}> Chỉ mã đang theo dõi</label><span class="count" id="ncnt" role="status"></span></div><section class="panel" id="nl" ${ins ? 'style="padding:0"' : ''}><p class="empty">Đang tải…</p></section>`;
  let a = null, lim = 80, it = 'all'; const box = $('#nl');
  const draw = () => {
    if (!a || !alive(box)) return; const q = fold($('#nq').value.trim()), own = $('#nw').checked, isCode = BY[q.toUpperCase()];
    const hit = (codes, text) => (!own || codes.some(isW)) && (!q || (isCode ? codes.includes(q.toUpperCase()) : fold(codes.join(' ') + ' ' + text).includes(q)));
    const l = ins ? a.filter(n => hit([n.c], n.t + ' ' + BY[n.c]?.n) && (it === 'all' || (it === 'buy' ? /mua$/.test(n.act) : it === 'sell' ? /ban$/.test(n.act) : n.act === 'vao' || n.act === 'ra' || n.role === 'Cổ đông lớn')))
      : a.filter(n => hit(n[2], n[3]) && (nwSt.t === 'all' || n[1] === nwSt.t));
    $('#ncnt').textContent = `${n0.format(l.length)} ${ins ? 'giao dịch, 120 ngày qua' : 'tin'}`;
    const more = l.length > lim ? `<p class="more" style="padding:0 14px 12px"><button class="btn" id="nm">Xem thêm</button></p>` : '';
    if (!l.length) box.innerHTML = `<p class="empty">${own && !watch.length ? 'Bạn chưa theo dõi mã nào.' : 'Không có mục nào khớp.'}</p>`;
    else if (ins) box.innerHTML = `<div class="scroll"><table class="stick"><thead><tr><th class="c1">Mã</th><th>Ngày</th><th>Giao dịch</th><th>Người giao dịch</th><th>Vai trò</th><th class="num">Số cổ phiếu</th><th class="num">Ước tính (tỷ)</th><th>Công bố</th></tr></thead><tbody>${l.slice(0, lim).map(n => { const s = BY[n.c] || {}, [lb, cl] = ACT[n.act] || ['', '']; return `<tr data-c="${esc(n.c)}"><td class="code c1"><a href="#ma-${esc(n.c)}">${esc(n.c)}</a></td><td>${fmtDate(n.d)}</td><td class="${cl}">${n.qty === 0 ? 'Không giao dịch' : lb}</td><td class="name">${esc(/^và /.test(n.who || '') ? '—' : n.who || '—')}</td><td class="name muted" title="${esc(n.role)}">${esc(n.role ? n.role[0].toUpperCase() + n.role.slice(1) : '—')}</td><td class="num">${n.qty ? F.int(n.qty) : '—'}</td><td class="num">${n.qty && s.p ? n1.format(n.qty * s.p / 1e6) : '—'}</td><td><a href="${esc(n.u)}" target="_blank" rel="noopener noreferrer">Xem</a></td></tr>`; }).join('')}</tbody></table></div>${more}`;
    else { let day = ''; box.innerHTML = l.slice(0, lim).map(n => { const d = n[0].slice(0, 10), h = d !== day ? `${day ? '</ul>' : ''}<h2 class="dayh">${dayName(d)}</h2><ul class="news">` : ''; day = d; return h + newsRow(n[0], n[1], n[2], stripCode(n), n[4], n[5]); }).join('') + '</ul>' + more; }
    const m = $('#nm'); if (m) m.onclick = () => { lim += 120; draw(); }; rowLinks();
  };
  $('#nq').oninput = () => { lim = 80; draw(); }; $('#nw').onchange = e => { nwSt.w = e.target.checked; store.set('vnviz-news', nwSt); draw(); };
  $$('[data-nt]').forEach(b => b.onclick = () => { nwSt.t = b.dataset.nt; store.set('vnviz-news', nwSt); press('nt', nwSt.t); lim = 80; draw(); });
  $$('[data-it]').forEach(b => b.onclick = () => { it = b.dataset.it; press('it', it); lim = 80; draw(); });
  const go = () => (ins ? loadInsider() : loadNews()).then(x => { a = x; draw(); }).catch(() => failBox(box, go, 'tin tức')); go();
  if (ins) box.insertAdjacentHTML('afterend', '<p class="muted hint">Tự tách từ tiêu đề công bố của các sở. Giá trị ước tính theo giá hiện tại, không phải giá giao dịch thật. HOSE thường không ghi khối lượng trong tiêu đề, bấm Xem để đọc bản gốc.</p>');
}

// ---------- BẢN ĐỒ ----------
let mapSt = store.get('vnviz-map', {u: 'HOSE', m: 'pct'});
const BXAX = {pe: 'P/E', pb: 'P/B', roe: 'ROE (%)', beta: 'Beta', rsi: 'RSI 14', fo: 'Sở hữu nước ngoài (%)', eve: 'EV/EBITDA', dy: 'Tỷ suất cổ tức (%)', de: 'Nợ vay / vốn chủ', npm: 'Biên lợi nhuận ròng (%)', fs: 'Điểm Piotroski'};
const BYAX = {pct: '1 phiên', perfW: '1 tuần', perfM: '1 tháng', perfQ: '3 tháng', perfH: '6 tháng', perfYTD: 'Từ đầu năm', perfY: '1 năm', niQ: 'Lợi nhuận quý so cùng kỳ', up: 'Chênh lệch giá mục tiêu'};
function viewMap() {
  document.title = 'Bản đồ thị trường · VNViz';
  mapSt = Object.assign({mode: 'tree', bx: 'pe', by: 'perfY', sec: ''}, mapSt);
  if (!own(METRICS, mapSt.m)) mapSt.m = 'pct'; if (!['HOSE', 'HNX', 'UPCOM', 'VN30', 'ALL'].includes(mapSt.u)) mapSt.u = 'HOSE'; if (mapSt.mode !== 'bub') mapSt.mode = 'tree'; if (!BXAX[mapSt.bx]) mapSt.bx = 'pe'; if (!BYAX[mapSt.by]) mapSt.by = 'perfY';
  if (mapSt.sec && !M.stocks.some(s => s.sec === mapSt.sec)) mapSt.sec = '';
  // Từ 28/12/2026 cổ phiếu niêm yết HNX chuyển sang HOSE: ẩn nút sàn không còn mã nào.
  const U = Object.fromEntries(Object.entries({HOSE: 'HOSE', HNX: 'HNX', UPCOM: 'UPCoM', VN30: 'VN30', ALL: 'Tất cả'})
    .filter(([k]) => k === 'ALL' || k === 'VN30' || M.stocks.some(s => s.ex === k)));
  if (!U[mapSt.u]) mapSt.u = U.HOSE ? 'HOSE' : 'ALL';
  app.innerHTML = `<div class="mapbar"><h1 style="margin:0;font-size:26px">Bản đồ thị trường</h1>
    <div class="seg" role="group" aria-label="Kiểu bản đồ"><button class="btn" data-mode="tree">Ô vuông</button><button class="btn" data-mode="bub">Bong bóng</button></div>
    <div class="seg" role="group" aria-label="Sàn">${Object.entries(U).map(([k, v]) => `<button class="btn" data-u="${k}">${v}</button>`).join('')}</div>
    <label for="ms">Ngành<select id="ms"><option value="">Tất cả ngành</option>${[...new Set(M.stocks.map(s => s.sec))].sort((a, b) => a.localeCompare(b, 'vi')).map(x => `<option>${esc(x)}</option>`).join('')}</select></label>
    <label for="mm" class="m-tree">Màu theo<select id="mm">${Object.entries(METRICS).map(([k, v]) => `<option value="${k}">${v[0]}</option>`).join('')}</select></label>
    <label for="bx" class="m-bub">Trục ngang<select id="bx">${Object.entries(BXAX).map(([k, v]) => `<option value="${k}">${v}</option>`).join('')}</select></label>
    <label for="by" class="m-bub">Trục dọc<select id="by">${Object.entries(BYAX).map(([k, v]) => `<option value="${k}">${v}</option>`).join('')}</select></label>
    <span id="msc" style="margin-left:auto"></span></div>
    <div class="fig bigmap"><canvas id="bm" class="m-tree" aria-label="Bản đồ nhiệt cổ phiếu theo ngành"></canvas><canvas id="bub" class="m-bub" aria-label="Bản đồ bong bóng cổ phiếu"></canvas></div>
    <p class="muted m-tree" style="font-size:13px;margin:6px 0 0">Diện tích ô theo vốn hoá. Rê chuột hoặc chạm để so sánh với các mã cùng nhóm ngành, bấm để mở trang mã. Bấm tên ngành để phóng to ngành đó.</p>
    <p class="muted m-bub" style="font-size:13px;margin:6px 0 0">Mỗi bong bóng là một mã, cỡ theo vốn hoá, màu theo hiệu suất trục dọc. Trục cắt bớt phần đuôi (P/E, P/B cao bất thường); mã ngoài khoảng được ghim ở mép. P/E, P/B chỉ tính mã có giá trị dương.</p>`;
  const cv = $('#bm'), bv = $('#bub');
  const list = () => M.stocks.filter(s => (mapSt.u === 'ALL' || (mapSt.u === 'VN30' ? s.idx === 'VN30' : s.ex === mapSt.u)) && (!mapSt.sec || s.sec === mapSt.sec));
  const draw = () => {
    app.querySelectorAll('[data-u]').forEach(b => b.setAttribute('aria-pressed', b.dataset.u === mapSt.u));
    app.querySelectorAll('[data-mode]').forEach(b => b.setAttribute('aria-pressed', b.dataset.mode === mapSt.mode));
    app.querySelectorAll('.m-tree').forEach(e => { e.hidden = mapSt.mode !== 'tree'; });
    app.querySelectorAll('.m-bub').forEach(e => { e.hidden = mapSt.mode !== 'bub'; });
    $('#mm').value = mapSt.m; $('#ms').value = mapSt.sec; $('#bx').value = mapSt.bx; $('#by').value = mapSt.by;
    const met = mapSt.mode === 'tree' ? mapSt.m : mapSt.by;
    $('#msc').innerHTML = scaleHTML(met);
    if (mapSt.mode === 'tree') drawMap(cv, list(), mapSt.m, false, mapSt.sec ? 'ind' : 'sec'); else drawBubble(bv, list(), mapSt.bx, mapSt.by);
    store.set('vnviz-map', mapSt);
  };
  app.querySelectorAll('[data-u]').forEach(b => b.onclick = () => { mapSt.u = b.dataset.u; draw(); });
  app.querySelectorAll('[data-mode]').forEach(b => b.onclick = () => { mapSt.mode = b.dataset.mode; draw(); });
  $('#ms').onchange = e => { mapSt.sec = e.target.value; draw(); };
  cv._head = name => { mapSt.sec = mapSt.sec ? '' : name; draw(); };
  $('#mm').onchange = e => { mapSt.m = e.target.value; draw(); };
  $('#bx').onchange = e => { mapSt.bx = e.target.value; draw(); };
  $('#by').onchange = e => { mapSt.by = e.target.value; draw(); };
  onResize(cv.parentElement, draw); bindMap(cv, () => mapSt.m); bindMap(bv, () => mapSt.by);
}
function drawBubble(cv, list, bx, by) {
  const k0 = canvas2d(cv); if (!k0) return; const {g, W, H} = k0;
  const pos = bx === 'pe' || bx === 'pb' || bx === 'eve';
  const pts = list.filter(s => s.mc > 0 && s[bx] != null && s[by] != null && (!pos || s[bx] > 0) && (s.avgVol || 0) > 0);
  const Q = VL.quantile, xs = pts.map(s => s[bx]), ys = pts.map(s => s[by]);
  if (!pts.length) { g.fillStyle = col('muted'); g.font = '14px "Be Vietnam Pro",sans-serif'; g.fillText('Không có dữ liệu cho cặp trục này', 16, 30); cv._find = () => null; return; }
  let x0 = Q(xs, .03), x1 = Q(xs, pos ? .92 : .97), y0 = Math.min(0, Q(ys, .02)), y1 = Math.max(0, Q(ys, .98));
  if (x1 === x0) x1 = x0 + 1; if (y1 === y0) y1 = y0 + 1;
  const px = (x1 - x0) * .03, py = (y1 - y0) * .05; x0 -= px; x1 += px; y0 -= py; y1 += py;
  const L = 56, Rm = 16, T = 12, B = 40, PW = W - L - Rm, PH = H - T - B;
  const X = v => L + (Math.min(x1, Math.max(x0, v)) - x0) / (x1 - x0) * PW, Y = v => T + (y1 - Math.min(y1, Math.max(y0, v))) / (y1 - y0) * PH;
  const ink = col('muted'), line = col('gridc'), fg = col('inkc'), cap = METRICS[by][1];
  g.font = '12px "Be Vietnam Pro",sans-serif'; g.textBaseline = 'middle'; g.strokeStyle = line; g.fillStyle = ink; g.lineWidth = 1;
  const sy = niceStep((y1 - y0) / Math.max(3, Math.floor(PH / 60))); g.textAlign = 'right';
  for (let v0 = Math.ceil(y0 / sy) * sy; v0 <= y1; v0 += sy) { const v = Math.abs(v0) < sy / 1e6 ? 0 : v0, y = Math.round(Y(v)) + .5; g.beginPath(); g.moveTo(L, y); g.lineTo(L + PW, y); g.stroke(); g.fillText((v > 0 ? '+' : '') + n0.format(v) + '%', L - 6, y); }
  const sx = niceStep((x1 - x0) / Math.max(3, Math.floor(PW / 90))); g.textAlign = 'center';
  for (let v = Math.ceil(x0 / sx) * sx; v <= x1; v += sx) { const x = Math.round(X(v)) + .5; g.beginPath(); g.moveTo(x, T); g.lineTo(x, T + PH); g.stroke(); g.fillText(sx < 1 ? n1.format(v) : n0.format(v), x, T + PH + 14); }
  g.fillText(BXAX[bx] + ' →', L + PW / 2, H - 9);
  g.strokeStyle = ink; g.beginPath(); g.moveTo(L, Math.round(Y(0)) + .5); g.lineTo(L + PW, Math.round(Y(0)) + .5); g.stroke();
  const med = VL.median(xs); g.setLineDash([4, 4]); g.beginPath(); g.moveTo(Math.round(X(med)) + .5, T); g.lineTo(Math.round(X(med)) + .5, T + PH); g.stroke(); g.setLineDash([]);
  g.save(); g.translate(14, T + PH / 2); g.rotate(-Math.PI / 2); g.textAlign = 'center'; g.fillText(/^perf|pct/.test(by) ? 'Hiệu suất ' + BYAX[by] : BYAX[by], 0, 0); g.restore();
  const mx = Math.max(...pts.map(s => s.mc)), rr = s => 2.5 + Math.sqrt(s.mc / mx) * Math.min(34, W / 30);
  const hits = pts.map(s => [X(s[bx]), Y(s[by]), rr(s), s]).sort((a, b) => b[2] - a[2]);
  g.strokeStyle = col('mapbg');
  for (const [x, y, r, s] of hits) { g.globalAlpha = .85; g.fillStyle = heat(s[by], cap); g.beginPath(); g.arc(x, y, r, 0, 7); g.fill(); g.globalAlpha = 1; g.stroke(); }
  g.fillStyle = fg; g.textAlign = 'center'; g.font = '600 11px "Be Vietnam Pro",sans-serif';
  const used = [];
  for (const [x, y, r, s] of hits.slice(0, 40)) {
    if (r < 7) continue;
    // tên nằm trong bong bóng nếu đủ rộng, không thì phía trên, sát mép trên thì phía dưới
    const w = g.measureText(s.c).width + 4, inside = r > w / 2 + 3, ty = inside ? y : y - r - 14 < T ? y + r + 8 : y - r - 7, bx = [x - w / 2, ty - 7, w, 13];
    if (used.some(u => bx[0] < u[0] + u[2] && u[0] < bx[0] + bx[2] && bx[1] < u[1] + u[3] && u[1] < bx[1] + bx[3])) continue;
    used.push(bx);
    if (inside) g.fillStyle = '#fff'; else { g.fillStyle = fg; g.strokeStyle = col('mapbg'); g.lineWidth = 3; g.lineJoin = 'round'; g.strokeText(s.c, x, ty); }
    g.fillText(s.c, x, ty);
  }
  const mt = 'Trung vị ' + n1.format(med); g.font = '12px "Be Vietnam Pro",sans-serif'; g.textAlign = 'left'; g.lineWidth = 4; g.strokeStyle = col('mapbg'); g.fillStyle = ink;
  g.strokeText(mt, X(med) + 4, T + PH - 8); g.fillText(mt, X(med) + 4, T + PH - 8);
  cv._find = (x, y) => { let best = null, bd = 1e9; for (const h of hits) { const d = Math.hypot(h[0] - x, h[1] - y) - h[2]; if (d < bd) { bd = d; best = h; } } return best && bd < 14 ? [0, 0, 0, 0, best[3]] : null; };
}


// ---------- NHÓM NGÀNH ----------
const PERS = [['pct', '1 phiên'], ['perfW', '1 tuần'], ['perfM', '1 tháng'], ['perfQ', '3 tháng'], ['perfH', '6 tháng'], ['perfYTD', 'Từ đầu năm'], ['perfY', '1 năm']];
let grp = Object.assign({lv: 'sec', per: 'pct', sort: ['mc', -1]}, store.get('vnviz-grp', {}));
function viewSectors() {
  document.title = 'Nhóm ngành · VNViz';
  app.innerHTML = `<div class="mapbar"><h1 style="margin:0">Nhóm ngành</h1>
    <div class="seg" role="group" aria-label="Cấp ngành"><button class="btn" data-lv="sec">ICB cấp 2</button><button class="btn" data-lv="ind">ICB cấp 3</button></div>
    <div class="seg" role="group" aria-label="Kỳ">${PERS.map(p => `<button class="btn" data-per="${p[0]}">${p[1]}</button>`).join('')}</div></div>
    <section class="panel"><h2 id="gtitle"></h2><div class="gbars" id="gbars"></div></section>
    <div class="panel" style="padding:0;margin-top:14px"><div class="scroll"><table id="gt" class="stick"></table></div></div>
    <p class="muted" style="font-size:13px">Hiệu suất bình quân theo vốn hoá; P/E, P/B, ROE, cổ tức và tăng trưởng lợi nhuận là trung vị của các mã trong ngành. Bấm một dòng để lọc cổ phiếu của ngành đó.</p>`;
  app.querySelectorAll('[data-lv]').forEach(b => b.onclick = () => { grp.lv = b.dataset.lv; renderGrp(); });
  app.querySelectorAll('[data-per]').forEach(b => b.onclick = () => { grp.per = b.dataset.per; renderGrp(); });
  renderGrp();
}
function renderGrp() {
  store.set('vnviz-grp', grp);
  app.querySelectorAll('[data-lv]').forEach(b => b.setAttribute('aria-pressed', b.dataset.lv === grp.lv));
  app.querySelectorAll('[data-per]').forEach(b => b.setAttribute('aria-pressed', b.dataset.per === grp.per));
  const rows = VL.sectorStats(M.stocks, grp.lv).filter(r => r.name !== 'Khác'), per = grp.per, pl = PERS.find(p => p[0] === per)[1];
  const bar = rows.filter(r => r[per] != null).sort((a, b) => b[per] - a[per]);
  const mx = Math.max(.5, ...bar.map(r => Math.abs(r[per])));
  $('#gtitle').textContent = bar.length ? `${pl}: mạnh nhất ${bar[0].name} (${F.pct(bar[0][per])}), yếu nhất ${bar[bar.length - 1].name} (${F.pct(bar[bar.length - 1][per])})` : pl;
  $('#gbars').innerHTML = bar.map(r => { const w = Math.abs(r[per]) / mx * 50; return `<div class="srow"><span title="${esc(r.name)}">${esc(r.name)}</span><span class="t"><i class="${pc(r[per])}" style="background:currentColor;width:${w}%;left:${r[per] >= 0 ? 50 : 50 - w}%"></i></span><span class="num ${pc(r[per])}">${F.pct(r[per])}</span></div>`; }).join('');
  const cols = [['name', 'Ngành'], ['n', 'Số mã', F.int], ['mc', 'Vốn hoá (tỷ)', F.int], ...PERS.map(p => [p[0], p[1], F.pct, 1]), ['pe', 'P/E', F.n2], ['pb', 'P/B', F.n2], ['roe', 'ROE', F.pc1], ['dy', 'Cổ tức', F.pc1], ['niG', 'LNST 4 quý', F.pct1, 1], ['fnet', 'NN ròng (tỷ)', F.ty, 1]];
  const [k, d] = grp.sort;
  rows.sort((a, b) => { const x = a[k], y = b[k]; if (x == null) return 1; if (y == null) return -1; return (typeof x === 'string' ? x.localeCompare(y, 'vi') : x - y) * d; });
  $('#gt').innerHTML = `<thead><tr>${cols.map(c => `<th class="${c[2] ? 'num' : 'c1'}" ${k === c[0] ? `aria-sort="${d > 0 ? 'ascending' : 'descending'}"` : ''}><button class="thb" data-k="${c[0]}">${c[1]}${k === c[0] ? (d > 0 ? ' ▴' : ' ▾') : ''}</button></th>`).join('')}</tr></thead>
    <tbody>${rows.map(r => `<tr data-g="${esc(r.name)}">${cols.map(c => c[2] ? `<td class="num ${c[3] ? pc(r[c[0]]) : ''}">${c[2](r[c[0]])}</td>` : `<td class="c1"><a href="#bo-loc?${new URLSearchParams({[grp.lv]: r.name})}"><b>${esc(r.name)}</b></a></td>`).join('')}</tr>`).join('')}</tbody>`;
  $$('#gt .thb').forEach(th => th.onclick = () => { const kk = th.dataset.k; grp.sort = [kk, grp.sort[0] === kk ? -grp.sort[1] : (kk === 'name' ? 1 : -1)]; renderGrp(); });
  $$('#gt tbody tr').forEach(tr => tr.onclick = e => { if (e.target.closest('a')) return; openScr({[grp.lv]: tr.dataset.g}); });
}

// ---------- LỊCH SỰ KIỆN ----------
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
let evPast = false, evSt = Object.assign({t: '', w: false}, store.get('vnviz-ev', {}));
function viewEvents() {
  document.title = 'Lịch sự kiện · VNViz';
  app.innerHTML = `<div class="mapbar"><h1 style="margin:0">Lịch sự kiện quyền</h1>
    <label for="et">Loại sự kiện<select id="et"><option value="">Tất cả</option>${Object.entries({DIVIDEND: 'Cổ tức tiền mặt', STOCKDIV: 'Cổ tức cổ phiếu', KINDDIV: 'Cổ phiếu thưởng', ISSUE: 'Phát hành thêm', MEETING: 'Họp ĐHCĐ', meetingRight: 'Chốt quyền ĐHCĐ'}).map(([k, v]) => `<option value="${k}">${v}</option>`).join('')}</select></label>
    <label class="chk" for="ew"><input type="checkbox" id="ew"> Chỉ mã đang theo dõi</label><button class="btn" id="ep" aria-pressed="false">Hiện cả sự kiện đã qua</button><span class="count" id="ecnt" role="status"></span></div><div id="evl"><p class="empty">Đang tải lịch…</p></div>
    <p class="muted" style="font-size:13px">Ngày ghi là ngày giao dịch không hưởng quyền (cổ tức, thưởng, phát hành) hoặc ngày họp/chốt quyền ĐHCĐ. Tỷ suất cổ tức tính trên giá đóng cửa gần nhất.</p>`;
  $('#et').value = evSt.t; $('#ew').checked = !!evSt.w;
  $('#ew').onchange = e => { evSt.w = e.target.checked; store.set('vnviz-ev', evSt); render(); };
  $('#et').onchange = e => { evSt.t = e.target.value; store.set('vnviz-ev', evSt); render(); };
  $('#ep').onclick = () => { evPast = !evPast; render(); };
  const box = $('#evl');
  const render = () => loadEvents().then(ev => {
    if (!alive(box)) return;
    const today = todayStr(), list = ev.filter(e => (evPast || e.d >= today) && (!evSt.t || e.type === evSt.t) && (!evSt.w || isW(e.c)));
    $('#ep').setAttribute('aria-pressed', evPast);
    $('#ecnt').textContent = `${n0.format(list.length)} sự kiện${evPast ? '' : ' sắp tới'}`;
    const days = {}; for (const e of list) (days[e.d] ??= []).push(e);
    box.innerHTML = Object.keys(days).length ? Object.entries(days).map(([d, a]) => `<section class="panel evday ${d < today ? 'past' : ''}"><h2>${dayName(d)}${d === today ? ' · hôm nay' : ''}</h2>${a.map(e => `
      <div class="evrow" data-c="${esc(e.c)}"><span class="code"><a href="#ma-${esc(e.c)}">${esc(e.c)}</a></span><span class="evl ev-${esc(e.type)}">${esc(e.label)}</span><span class="evn">${esc(e.note)}</span><span class="num">${esc(evValue(e))}</span></div>`).join('')}</section>`).join('')
      : `<p class="empty">${evSt.w && !watch.length ? 'Bạn chưa theo dõi mã nào.' : 'Không có sự kiện nào khớp.'}</p>`;
    rowLinks();
  }).catch(() => failBox(box, render, 'lịch sự kiện'));
  render();
}

// ---------- THEO DÕI & SO SÁNH ----------
const PAL = ['#3d7fd9', '#e39b2d', '#b44fd6', '#0fa958', '#e5383b', '#1ba8d6'];
let wSt = Object.assign({sel: null, r: 130}, store.get('vnviz-wst', {}));
function viewWatch() {
  document.title = 'Theo dõi · VNViz';
  watch = store.get('vnviz-watch', []); if (!Array.isArray(watch)) watch = [];
  watch = watch.filter(c => BY[c]);
  const sel = (Array.isArray(wSt.sel) ? wSt.sel : watch.slice(0, 6)).filter(c => isW(c)).slice(0, 6);
  app.innerHTML = `<div class="mapbar"><h1 style="margin:0">Danh mục theo dõi</h1>
    <form id="wadd" class="wadd"><label for="wc" class="sr">Thêm mã</label><input id="wc" placeholder="Thêm mã, ví dụ HPG" autocomplete="off" spellcheck="false"><button class="btn">Thêm</button></form><span class="count" id="wmsg"></span></div>
    ${watch.length ? `<div class="panel" style="padding:0"><div class="scroll"><table id="wt" class="stick"><thead><tr><th><span class="sr">Theo dõi</span></th><th>So sánh</th><th class="c1">Mã</th><th>Tên</th><th class="num">Giá</th><th class="num">% phiên</th><th class="num">1 tháng</th><th class="num">1 năm</th><th class="num">Vốn hoá (tỷ)</th><th class="num">P/E</th><th class="num">NN ròng (tỷ)</th></tr></thead><tbody>${watch.map(c => { const s = BY[c]; return `
      <tr data-c="${esc(c)}"><td>${star(c)}</td><td><input type="checkbox" data-cmp="${esc(c)}" aria-label="So sánh ${esc(c)}" ${sel.includes(c) ? 'checked' : ''}></td><td class="code c1"><a href="#ma-${esc(c)}">${esc(c)}</a></td><td class="name">${esc(s.n)}</td><td class="num ${bc(s)}">${F.p(s.p)}</td><td class="num ${pc(s.pct)}">${F.pct(s.pct)}</td><td class="num ${pc(s.perfM)}">${F.pct(s.perfM)}</td><td class="num ${pc(s.perfY)}">${F.pct(s.perfY)}</td><td class="num">${F.int(s.mc)}</td><td class="num">${F.n2(s.pe)}</td><td class="num ${pc(s.fnet)}">${F.ty(s.fnet)}</td></tr>`; }).join('')}</tbody></table></div></div>
    <section class="panel" style="margin-top:14px"><div class="bar2" style="margin:0 0 8px"><h2 style="margin:0">So sánh hiệu suất</h2><div class="seg" role="group" aria-label="Khoảng thời gian">${RANGES.map(r => `<button class="btn" data-wr="${r[1]}">${r[0]}</button>`).join('')}</div><span class="legend" id="cmpl"></span></div>
      <div class="chartwrap" style="height:clamp(280px,45vh,440px)"><canvas id="cmpc" aria-label="Biểu đồ so sánh hiệu suất"></canvas></div></section>
    <section class="panel" style="margin-top:14px;padding:14px 0 0"><h2 style="padding:0 14px">So sánh chỉ số</h2><div class="scroll"><table id="cmpm" class="stick"></table></div></section>`
    : `<section class="panel empty"><h2>Chưa có mã nào</h2><p>Bấm nút Theo dõi trên trang một mã, bấm ngôi sao trong bộ lọc, hoặc gõ mã vào ô Thêm ở trên. Danh mục được lưu trên trình duyệt này.</p></section>`}`;
  $('#wadd').onsubmit = e => { e.preventDefault(); const c = $('#wc').value.trim().toUpperCase(); if (!BY[c]) { $('#wmsg').textContent = 'Không có mã ' + c; return; } if (!isW(c)) togW(c); if (Array.isArray(wSt.sel) && wSt.sel.length < 6 && !wSt.sel.includes(c)) wSt.sel.push(c); store.set('vnviz-wst', wSt); viewWatch(); };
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
    const rowsM = [['Giá', s => F.p(s.p)], ['% phiên', s => F.pct(s.pct)], ['Vốn hoá (tỷ)', s => F.int(s.mc)], ['P/E', s => F.n2(s.pe)], ['P/B', s => F.n2(s.pb)], ['EV/EBITDA', s => F.n1(s.eve)], ['ROE', s => F.pc1(s.roe)], ['Biên ròng', s => F.pc1(s.npm)], ['Doanh thu 4 quý', s => F.pct1(s.revG)], ['Lợi nhuận 4 quý', s => F.pct1(s.niG)], ['Nợ vay / vốn chủ', s => F.n2(s.de)], ['Giá mục tiêu so giá nay', s => F.pct1(s.up)], ['Tỷ suất cổ tức', s => F.pc1(s.dy)], ['Hiệu suất 1 tháng', s => F.pct(s.perfM)], ['Hiệu suất 1 năm', s => F.pct(s.perfY)], ['RSI (14)', s => F.n1(s.rsi)], ['Beta', s => F.n2(s.beta)], ['NN ròng 20 phiên', s => F.money(s.f20)], ['Sở hữu NN', s => F.pc1(s.fo)]];
    $('#cmpm').innerHTML = cur.length ? `<thead><tr><th class="c1">Chỉ số</th>${cur.map((c, i) => `<th class="num" style="color:${PAL[i]}">${esc(c)}</th>`).join('')}</tr></thead><tbody>${rowsM.map(r => `<tr class="flat"><td class="c1">${r[0]}</td>${cur.map(c => `<td class="num">${r[1](BY[c])}</td>`).join('')}</tr>`).join('')}</tbody>` : '<tbody><tr><td class="empty">Chọn ít nhất một mã để so sánh</td></tr></tbody>';
  };
  onResize(cv, draw);
  for (const c of watch) loadHist(c).then(h => { if (!series[c]) { series[c] = h[c] || []; draw(); } }).catch(() => {});
  for (const c of watch) loadFull(c).then(rows => { if (!alive(cv)) return; series[c] = rows; draw(); }).catch(() => {});
  loadIdx().then(ix => { if (!document.body.contains(cv)) return; series._idx = ix; draw(); });
}
function drawCompare(cv, list, range, idx0) {
  const k0 = canvas2d(cv); if (!k0) return; const {g, W, H} = k0;
  const idx = (idx0 && idx0.length ? idx0 : (M.indices.VNINDEX && M.indices.VNINDEX.hist) || []).map(x => [x[0], 0, 0, 0, x[1]]);
  // Trục ngày = hợp các ngày giao dịch của mọi đường (chỉ số chỉ có từ 2017, cổ phiếu từ 2013).
  const all = new Set(idx.map(x => x[0])); for (const [, rows] of list) for (const r of rows) all.add(r[0]);
  const dates = [...all].sort().slice(-range);
  if (!dates.length) return;
  const L = VL, d0 = dates[0];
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


// ---------- DANH MỤC ĐẦU TƯ ----------
let pfN = 250;
const pfGet = () => { const a = store.get('vnviz-pf', []); return Array.isArray(a) ? a.filter(x => x && BY[x.c] && x.q > 0 && x.b >= 0) : []; };
const vnNum = t => { t = String(t).trim().replace(/\s/g, ''); t = /,/.test(t) ? t.replace(/\./g, '').replace(',', '.') : /^-?\d{1,3}(\.\d{3})+$/.test(t) ? t.replace(/\./g, '') : t; return t === '' ? NaN : +t; };
function viewPortfolio() {
  document.title = 'Danh mục · VNViz';
  const pf = pfGet().map(x => { const s = BY[x.c], v = s.p * x.q * 1e3, cost = x.b * x.q * 1e3; return {...x, s, v, cost, pl: v - cost, day: s.ref && s.last === M.asOf ? (s.p - s.ref) * x.q * 1e3 : 0}; }).sort((a, b) => b.v - a.v);
  const T = k => pf.reduce((t, x) => t + (x[k] || 0), 0), V = T('v'), K = T('cost'), day = T('day'), sg = v => (v > 0 ? '+' : v < 0 ? '−' : '') + n0.format(Math.abs(v));
  const div = pf.reduce((t, x) => t + x.v * (x.s.dy || 0) / 100, 0), beta = V ? pf.reduce((t, x) => t + x.v * (x.s.beta ?? 1), 0) / V : null;
  const by = k => { const o = {}; for (const x of pf) o[x.s[k]] = (o[x.s[k]] || 0) + x.v; return Object.entries(o).sort((a, b) => b[1] - a[1]); };
  app.innerHTML = `<div class="mapbar"><h1 style="margin:0">Danh mục đầu tư</h1>
    <form id="pfa" class="wadd pfa"><label><span class="muted">Mã</span><input id="pc" autocomplete="off" spellcheck="false" style="width:6em" required></label><label><span class="muted">Số cổ phiếu</span><input id="pq" inputmode="numeric" style="width:8em" required></label><label><span class="muted">Giá vốn (nghìn đ)</span><input id="pb" inputmode="decimal" style="width:8em" required></label><button class="btn pri">Thêm</button></form></div><p class="count" id="pmsg" role="status"></p>
  ${pf.length ? `<div class="grid idx stat"><div class="panel"><span class="muted">Tổng giá trị</span><b class="v">${n0.format(V)} đ</b></div>
    <div class="panel"><span class="muted">Lãi, lỗ chưa thực hiện</span><b class="v ${pc(V - K)}">${sg(V - K)} đ</b><span class="${pc(V - K)}">${K ? F.pct((V / K - 1) * 100) : ''}</span></div>
    <div class="panel"><span class="muted">Thay đổi phiên ${dm(M.asOf)}</span><b class="v ${pc(day)}">${sg(day)} đ</b><span class="${pc(day)}">${F.pct(V - day ? day / (V - day) * 100 : 0)}</span></div>
    <div class="panel"><span class="muted">Cổ tức tiền mặt 12 tháng qua</span><b class="v">${n0.format(div)} đ</b><span class="muted">${F.pc1(V ? div / V * 100 : 0)} giá trị danh mục</span></div>
    <div class="panel"><span class="muted">${gl('beta', 'Beta danh mục')}</span><b class="v">${F.n2(beta)}</b></div></div>
  <div class="panel sec" style="padding:0"><div class="scroll"><table class="stick"><thead><tr><th class="c1">Mã</th><th class="num">Số CP</th><th class="num">Giá vốn</th><th class="num">Giá</th><th class="num">% phiên</th><th class="num">Giá trị (đ)</th><th class="num">Tỷ trọng</th><th class="num">Lãi, lỗ (đ)</th><th class="num">%</th><th><span class="sr">Sửa</span></th></tr></thead><tbody>${pf.map(x => `
    <tr data-c="${esc(x.c)}"><td class="code c1"><a href="#ma-${esc(x.c)}">${esc(x.c)}</a></td><td class="num">${n0.format(x.q)}</td><td class="num">${F.p(x.b)}</td><td class="num ${bc(x.s)}">${F.p(x.s.p)}</td><td class="num ${pc(x.s.pct)}">${F.pct(x.s.pct)}</td><td class="num">${n0.format(x.v)}</td><td class="num">${F.pc1(V ? x.v / V * 100 : 0)}</td><td class="num ${pc(x.pl)}">${sg(x.pl)}</td><td class="num ${pc(x.pl)}">${x.cost ? F.pct(x.pl / x.cost * 100) : '—'}</td><td><button class="lnk" data-ed="${esc(x.c)}">Sửa</button> <button class="lnk" data-rmp="${esc(x.c)}" aria-label="Xoá ${esc(x.c)} khỏi danh mục">Xoá</button></td></tr>`).join('')}</tbody></table></div></div>
  <div class="grid two sec"><section class="panel"><div class="bar2" style="margin:0 0 8px"><h2 style="margin:0 auto 0 0">Nếu giữ nguyên danh mục này</h2>${seg('Khoảng thời gian', [[66, '3T'], [130, '6T'], [250, '1N'], [750, '3N']], 'pn', pfN)}</div><p class="lead" id="pl1"></p>${legend([[CLR.blue, 'Danh mục'], [CLR.orange, 'VN-Index']])}<canvas class="mc" id="p1" style="height:260px"></canvas><p class="muted hint">Mô phỏng theo số lượng hiện có và giá đã điều chỉnh, không phải lãi lỗ thật của bạn.</p></section>
    <section class="panel"><h2>Phân bổ theo ngành</h2><div class="gbars">${by('sec').map(([n, v]) => `<div class="srow"><span title="${esc(n)}">${esc(n)}</span><span class="t1"><i style="background:${CLR.blue};width:${v / V * 100}%"></i></span><span class="num">${F.pc1(v / V * 100)}</span></div>`).join('')}</div></section></div>
  <div class="grid two sec"><section class="panel"><h2>Tin mới của các mã đang giữ</h2><div id="pfn"><p class="empty">Đang tải…</p></div></section><section class="panel"><h2>Sự kiện quyền sắp tới</h2><div id="pfe"><p class="empty">Đang tải…</p></div></section></div>
  <div class="bar2"><button class="btn" id="pcsv">${STANDALONE ? 'Tải CSV' : 'Sao chép CSV'}</button><button class="btn" id="pimp">Nhập từ bảng tính</button></div>` : `<section class="panel empty"><h2>Chưa có cổ phiếu nào</h2><p>Nhập mã, số cổ phiếu và giá vốn ở trên để theo dõi lãi lỗ, tỷ trọng ngành và so với VN-Index.</p><button class="btn" id="pimp">Nhập từ bảng tính</button></section>`}
  <form id="pif" class="panel sec" hidden><h2>Nhập từ bảng tính</h2><p class="muted" style="margin:0 0 8px">Mỗi dòng gồm mã, số cổ phiếu, giá vốn (nghìn đồng), cách nhau bằng dấu tab hoặc chấm phẩy. Ví dụ: FPT; 1.000; 92,5. Mã đã có sẽ được thay bằng số mới.</p><label class="sr" for="pit">Danh sách</label><textarea id="pit" rows="5"></textarea><button class="btn pri">Nhập</button></form>
  <p class="muted hint">Danh mục chỉ lưu trong trình duyệt này, không gửi đi đâu. Xoá dữ liệu duyệt web sẽ mất danh mục, nên hãy lưu CSV để dự phòng.</p>`;
  const say = t => { $('#pmsg').textContent = t; }, save = a => store.set('vnviz-pf', a.map(({c, q, b}) => ({c, q, b})));
  let edit = null;
  $('#pfa').onsubmit = e => {
    e.preventDefault(); const c = $('#pc').value.trim().toUpperCase(), q = Math.round(vnNum($('#pq').value)), b = vnNum($('#pb').value);
    if (!BY[c]) return say(`Không có mã ${c}`); if (!(q > 0)) return say('Số cổ phiếu phải lớn hơn 0'); if (!(b >= 0)) return say('Giá vốn chưa đúng, nhập theo nghìn đồng, ví dụ 92,5');
    if (BY[c].p && b > BY[c].p * 50) return say(`Giá vốn ${n2.format(b)} nghìn đồng cao gấp nhiều lần giá ${c}. Nhập theo nghìn đồng, ví dụ ${F.p(BY[c].p)}`);
    const a = pfGet(), old = a.find(x => x.c === c);
    if (old && edit !== c) { old.b = (old.b * old.q + b * q) / (old.q + q); old.q += q; } else if (old) { old.q = q; old.b = b; } else a.push({c, q, b});
    save(a); viewPortfolio(); toast(old && edit !== c ? `Đã cộng thêm ${n0.format(q)} ${c}, giá vốn tính bình quân` : `Đã lưu ${c}`); $('#pc').focus();
  };
  $$('[data-ed]').forEach(b => b.onclick = () => { const x = pf.find(x => x.c === b.dataset.ed), raw = v => new Intl.NumberFormat('vi-VN', {maximumFractionDigits: 3}).format(v); edit = x.c; $('#pc').value = x.c; $('#pq').value = raw(x.q); $('#pb').value = raw(x.b); $('#pfa button').textContent = 'Lưu'; $('#pq').focus(); });
  $('#pc').oninput = () => { edit = null; $('#pfa button').textContent = 'Thêm'; };
  $$('[data-rmp]').forEach(b => b.onclick = () => { const a = pfGet(), x = a.find(x => x.c === b.dataset.rmp); save(a.filter(y => y !== x)); viewPortfolio(); $('#pmsg').innerHTML = `Đã xoá ${esc(x.c)}. <button class="lnk" id="undo">Hoàn tác</button>`; $('#undo').onclick = () => { save([...pfGet(), x]); viewPortfolio(); }; });
  $('#pimp').onclick = () => { $('#pif').hidden = false; $('#pit').focus(); $('#pif').scrollIntoView({block: 'nearest'}); };
  $('#pif').onsubmit = e => {
    e.preventDefault(); const a = pfGet(), bad = []; let ok = 0;
    for (const ln of $('#pit').value.split('\n')) { if (!ln.trim()) continue; const f = ln.split(/[\t;]/).map(x => x.trim()), c = (f[0] || '').toUpperCase(), q = Math.round(vnNum(f[1] || '')), b = vnNum(f[2] || ''); if (!BY[c] || !(q > 0) || !(b >= 0)) { bad.push(ln.trim().slice(0, 30)); continue; } const o = a.find(x => x.c === c); if (o) { o.q = q; o.b = b; } else a.push({c, q, b}); ok++; }
    if (ok) { save(a); viewPortfolio(); } say(`Đã nhập ${ok} mã${bad.length ? `, bỏ qua ${bad.length} dòng không đọc được: ${bad.slice(0, 3).join(' | ')}` : ''}`);
  };
  rowLinks(); if (!pf.length) return;
  $('#pcsv').onclick = () => exportCsv(`danh-muc-${M.asOf}.csv`, ['Mã', 'Số cổ phiếu', 'Giá vốn (nghìn đ)', 'Giá (nghìn đ)', 'Giá trị (đ)', 'Lãi lỗ (đ)'], pf.map(x => [x.c, x.q, Math.round(x.b * 1000) / 1000, x.s.p, Math.round(x.v), Math.round(x.pl)]));
  const cv = $('#p1'); let ser = null, ix = [];
  const draw = () => {
    if (!ser || !alive(cv)) return; press('pn', pfN);
    // chỉ vẽ từ ngày mọi mã trong danh mục đều đã có giá
    const start = ser.reduce((m, [, r]) => r.length && r[0][0] > m ? r[0][0] : m, ''), days = [...new Set(ser.flatMap(([, r]) => r.map(x => x[0])))].filter(d => d >= start).sort().slice(-pfN);
    if (days.length < 2) return; const at = rows => { let i = 0, last = null; return days.map(d => { while (i < rows.length && rows[i][0] <= d) last = rows[i++]; return last; }); };
    const L = ser.map(([x, r]) => [x.q, at(r)]), val = days.map((_, i) => L.reduce((t, [q, a]) => t + (a[i] ? a[i][4] * q : 0), 0)), idx = at(ix).map(r => r && r[1]), pct = a => { const b = a.find(v => v); return a.map(v => v && b ? (v / b - 1) * 100 : null); };
    const A = pct(val), B = pct(idx), a = A[A.length - 1], b = B[B.length - 1];
    $('#pl1').textContent = b == null ? '' : `${a >= b ? 'Hơn' : 'Kém'} VN-Index ${n1.format(Math.abs(a - b))} điểm phần trăm từ ${fmtDate(days[0])}`;
    plotIn(cv, {x: days, dates: true, zero: true, s: [{n: 'Danh mục', t: 'line', d: A, c: CLR.blue}, {n: 'VN-Index', t: 'line', d: B, c: CLR.orange}], fmt: F.pct, axf: v => (v > 0 ? '+' : '') + n0.format(v) + '%'});
  };
  $$('[data-pn]').forEach(b => b.onclick = () => { pfN = +b.dataset.pn; draw(); });
  Promise.all([Promise.all(pf.map(x => loadFull(x.c).catch(() => []).then(r => [x, r]))), loadIdx()]).then(([a, i]) => { ser = a.filter(x => x[1].length); ix = i; draw(); });
  const own = new Set(pf.map(x => x.c)), nb = $('#pfn'), eb = $('#pfe');
  const goN = () => loadNews().then(a => { if (!alive(nb)) return; const l = a.filter(n => n[2].some(c => own.has(c))).slice(0, 12); nb.innerHTML = l.length ? `<ul class="news">${l.map(n => newsRow(n[0], n[1], n[2], stripCode(n), n[4], n[5])).join('')}</ul>` : '<p class="empty">Không có tin nào trong 14 ngày qua.</p>'; }).catch(() => failBox(nb, goN, 'tin tức')); goN();
  const goE = () => loadEvents().then(ev => { if (!alive(eb)) return; const t = todayStr(), l = ev.filter(e => own.has(e.c) && e.d >= t).sort((a, b) => a.d < b.d ? -1 : 1).slice(0, 12); eb.innerHTML = l.length ? l.map(e => `<div class="evrow"><span>${fmtDate(e.d)}</span><span class="evl ev-${esc(e.type)}">${esc(e.label)}</span><span class="evn"><b>${esc(e.c)}</b> ${esc(e.note)}</span><span></span></div>`).join('') : '<p class="empty">Chưa có sự kiện nào được công bố.</p>'; }).catch(() => failBox(eb, goE, 'lịch sự kiện')); goE();
}
