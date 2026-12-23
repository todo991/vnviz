'use strict';
// ---------- TRANG MÃ, TRANG CHỈ SỐ ----------
const RANGES = [['1T', 22], ['3T', 66], ['6T', 130], ['1N', 250], ['3N', 750], ['5N', 1250], ['Tất cả', 99999]];
let qSt = Object.assign({tf: 'D', range: 130, ind: {s20: true, s50: true, ev: true}, fin: 'q', val: 'pe'}, store.get('vnviz-chart2', {}));
if (!qSt.ind || typeof qSt.ind !== 'object') qSt.ind = {s20: true, s50: true, ev: true}; if (!['D', 'W', 'M'].includes(qSt.tf)) qSt.tf = 'D'; if (!RANGES.some(r => r[1] === qSt.range)) qSt.range = 130; if (qSt.fin !== 'y') qSt.fin = 'q'; if (qSt.val !== 'pb') qSt.val = 'pe';
const INDS = [['s20', 'SMA20'], ['s50', 'SMA50'], ['s200', 'SMA200'], ['bb', 'Bollinger'], ['rsi', 'RSI'], ['macd', 'MACD'], ['cmp', 'So với VN-Index'], ['ev', 'Sự kiện'], ['log', 'Thang log']];

// Khối biểu đồ giá dùng chung cho cổ phiếu và chỉ số.
function chartBlock(code, isIdx) {
  const inds = INDS.filter(([k]) => !(isIdx && (k === 'ev' || (k === 'cmp' && code === 'VNINDEX'))));
  return `<section class="panel" id="s-chart"><div class="bar2 chartbar" style="margin:0 0 6px">${seg('Khung thời gian', [['D', 'Ngày'], ['W', 'Tuần'], ['M', 'Tháng']], 'tf', qSt.tf)}${seg('Khoảng thời gian', RANGES.map(r => [r[1], r[0]]), 'r', qSt.range)}
    <details class="dd"><summary class="btn">Chỉ báo</summary><div class="ddm">${inds.map(([k, l]) => `<label class="chk"><input type="checkbox" data-ind="${k}" ${qSt.ind[k] ? 'checked' : ''}> ${l}</label>`).join('')}</div></details>
    <div class="seg" role="group" aria-label="Phóng to, thu nhỏ"><button class="btn" id="zo" aria-label="Thu nhỏ">−</button><button class="btn" id="zi" aria-label="Phóng to">+</button></div>
    <button class="btn" id="fs">Toàn màn hình</button>${STANDALONE ? '<button class="btn" id="png">Lưu ảnh</button>' : ''}<span class="legend" id="lg"></span></div>
    <div class="ohlc" id="ohlc"></div><div class="chartwrap" id="cw"><canvas id="ch" role="img" aria-label="Biểu đồ giá ${esc(code)}. Dùng phím mũi tên để kéo, phím cộng trừ để phóng to thu nhỏ"></canvas></div>
    <p class="muted hint"><span id="since"></span> Kéo để xem quá khứ, Ctrl + lăn chuột hoặc chụm hai ngón để phóng to, bấm đúp để về mặc định.</p></section>`;
}
function bindChart(code, name) {
  const cv = $('#ch'), box = $('#s-chart'), wrap = $('#cw');
  const pc_ = priceChart(cv, qSt, {code, info: $('#ohlc'), onView: () => press('r', '')});
  const ui = () => {
    press('tf', qSt.tf); press('r', pc_.manual ? '' : qSt.range);
    const I = qSt.ind, extra = (I.rsi ? 84 : 0) + (I.macd ? 96 : 0); wrap.style.height = box.matches(':fullscreen,.fsx') ? '' : extra ? `calc(clamp(320px,52vh,520px) + ${extra}px)` : '';
    const lg = I.cmp && code !== 'VNINDEX' ? [['var(--ink)', code], ['var(--mut)', 'VN-Index']] : [...['s20', 's50', 's200'].filter(k => I[k]).map(k => [CLR[k], 'SMA' + k.slice(1)]), ...(I.bb ? [[CLR.bb, 'Bollinger 20,2']] : [])];
    $('#lg').innerHTML = lg.map(x => `<span><b style="background:${x[0]}"></b>${esc(x[1])}</span>`).join('');
  };
  const save = () => store.set('vnviz-chart2', qSt);
  $$('[data-tf]', box).forEach(b => b.onclick = () => { qSt.tf = b.dataset.tf; save(); pc_.refresh(); ui(); });
  $$('[data-r]', box).forEach(b => b.onclick = () => { qSt.range = +b.dataset.r; save(); pc_.refresh(); ui(); });
  $$('[data-ind]', box).forEach(b => b.onchange = () => { qSt.ind = {...qSt.ind, [b.dataset.ind]: b.checked}; save(); ui(); pc_.draw(); });
  $('#zi').onclick = () => pc_.zoom(.7, 1); $('#zo').onclick = () => pc_.zoom(1.43, 1);
  const fsUi = () => { const on = document.fullscreenElement === box || box.classList.contains('fsx'); $('#fs').textContent = on ? 'Thoát' : 'Toàn màn hình'; ui(); };
  $('#fs').onclick = async () => {   // khung nhúng hoặc iPhone không cho toàn màn hình thật: phủ kín cửa sổ thay thế
    if (document.fullscreenElement) await document.exitFullscreen(); else if (box.classList.contains('fsx')) box.classList.remove('fsx');
    else { try { await box.requestFullscreen(); } catch { box.classList.add('fsx'); } }
    fsUi();
  };
  document.addEventListener('fullscreenchange', fsUi);
  const esc_ = e => { if (e.key === 'Escape' && box.classList.contains('fsx')) { box.classList.remove('fsx'); fsUi(); } };
  const shut = e => { const d = $('.dd[open]', box); if (d && !d.contains(e.target)) d.open = false; };
  addEventListener('keydown', esc_); addEventListener('pointerdown', shut);
  cleanup.push(() => { document.removeEventListener('fullscreenchange', fsUi); removeEventListener('keydown', esc_); removeEventListener('pointerdown', shut); });
  if ($('#png')) $('#png').onclick = async () => saveBlob(`${code}-${M.asOf}.png`, await pc_.png(`${code}  ${name}`));
  ui(); return pc_;
}

// ---- báo cáo tài chính
const FIN_ROWS = {
  NF: [['KẾT QUẢ KINH DOANH'], ['rev', 'Doanh thu thuần', 1], ['cogs', 'Giá vốn'], ['gp', 'Lợi nhuận gộp', 1], ['finr', 'Doanh thu tài chính'], ['finx', 'Chi phí tài chính'], ['int', 'Trong đó: lãi vay', 2], ['sell', 'Chi phí bán hàng'], ['adm', 'Chi phí quản lý'], ['op', 'Lợi nhuận thuần từ kinh doanh', 1], ['pbt', 'Lợi nhuận trước thuế'], ['pat', 'Lợi nhuận sau thuế'], ['ni', 'LNST của công ty mẹ', 1],
    ['CÂN ĐỐI KẾ TOÁN'], ['ta', 'Tổng tài sản', 1], ['ca', 'Tài sản ngắn hạn'], ['cash', 'Tiền và tương đương tiền', 2], ['sti', 'Đầu tư tài chính ngắn hạn', 2], ['rec', 'Phải thu ngắn hạn', 2], ['inv', 'Hàng tồn kho', 2], ['fa', 'Tài sản cố định'], ['liab', 'Nợ phải trả', 1], ['cl', 'Nợ ngắn hạn'], ['std', 'Vay ngắn hạn', 2], ['ltd', 'Vay dài hạn', 2], ['eq', 'Vốn chủ sở hữu', 1], ['chart', 'Vốn góp', 2],
    ['LƯU CHUYỂN TIỀN TỆ'], ['cfo', 'Từ hoạt động kinh doanh', 1], ['dep', 'Khấu hao', 2], ['capex', 'Mua sắm tài sản cố định', 2], ['cfi', 'Từ hoạt động đầu tư', 1], ['cff', 'Từ hoạt động tài chính', 1]],
  BK: [['KẾT QUẢ KINH DOANH'], ['nii', 'Thu nhập lãi thuần', 1], ['fee', 'Lãi thuần từ dịch vụ'], ['rev', 'Tổng thu nhập hoạt động', 1], ['adm', 'Chi phí hoạt động'], ['ppop', 'Lợi nhuận trước dự phòng', 1], ['prov', 'Chi phí dự phòng rủi ro'], ['pbt', 'Lợi nhuận trước thuế', 1], ['pat', 'Lợi nhuận sau thuế'], ['ni', 'LNST của ngân hàng mẹ', 1],
    ['CÂN ĐỐI KẾ TOÁN'], ['ta', 'Tổng tài sản', 1], ['loan', 'Cho vay khách hàng'], ['llr', 'Dự phòng rủi ro cho vay', 2], ['depo', 'Tiền gửi khách hàng'], ['liab', 'Nợ phải trả', 1], ['eq', 'Vốn chủ sở hữu', 1], ['chart', 'Vốn điều lệ', 2]],
  SC: [['KẾT QUẢ KINH DOANH'], ['rev', 'Doanh thu hoạt động', 1], ['fvtpl', 'Lãi tài sản tài chính (FVTPL)', 2], ['mgn', 'Lãi cho vay ký quỹ', 2], ['brk', 'Doanh thu môi giới', 2], ['cogs', 'Chi phí hoạt động'], ['gp', 'Lợi nhuận gộp', 1], ['finx', 'Chi phí tài chính'], ['adm', 'Chi phí quản lý'], ['op', 'Lợi nhuận thuần từ kinh doanh', 1], ['pbt', 'Lợi nhuận trước thuế'], ['ni', 'LNST của công ty mẹ', 1],
    ['CÂN ĐỐI KẾ TOÁN'], ['ta', 'Tổng tài sản', 1], ['liab', 'Nợ phải trả', 1], ['std', 'Vay ngắn hạn', 2], ['ltd', 'Vay dài hạn', 2], ['eq', 'Vốn chủ sở hữu', 1], ['chart', 'Vốn góp', 2]],
  IN: [['KẾT QUẢ KINH DOANH'], ['prem', 'Phí bảo hiểm thuần'], ['rev', 'Doanh thu thuần từ bảo hiểm', 1], ['gp', 'Lợi nhuận gộp bảo hiểm'], ['finr', 'Doanh thu tài chính'], ['finx', 'Chi phí tài chính'], ['adm', 'Chi phí quản lý'], ['pbt', 'Lợi nhuận trước thuế', 1], ['ni', 'LNST của công ty mẹ', 1],
    ['CÂN ĐỐI KẾ TOÁN'], ['ta', 'Tổng tài sản', 1], ['cash', 'Tiền và tương đương tiền'], ['sti', 'Đầu tư tài chính ngắn hạn'], ['liab', 'Nợ phải trả', 1], ['eq', 'Vốn chủ sở hữu', 1]],
};
const REVN = {NF: 'Doanh thu thuần', BK: 'Tổng thu nhập hoạt động', SC: 'Doanh thu hoạt động', IN: 'Doanh thu thuần'};
const pLab = p => p.includes('-Q') ? `Q${p.slice(6)}/${p.slice(2, 4)}` : p;
function renderFin(box, fin, code) {
  if (!alive(box)) return;
  if (!fin || !(fin.q.length + fin.y.length)) { box.innerHTML = '<p class="empty">Nguồn chưa có báo cáo tài chính của mã này.</p>'; return; }
  let per = qSt.fin; if (!fin[per].length) per = per === 'q' ? 'y' : 'q';
  const P = fin[per], D = fin[per.toUpperCase()], n = P.length, get = k => D[k] || P.map(() => null), lag = per === 'q' ? 4 : 1;
  const back = i => { const y = P[i], t = per === 'q' ? `${+y.slice(0, 4) - 1}${y.slice(4)}` : String(y - 1); return P.indexOf(t); };
  const yoy = (k, i) => { const j = back(i), a = get(k)[i], b = j < 0 ? null : get(k)[j]; return a == null || b == null || b <= 0 ? null : (a / b - 1) * 100; };
  const ratio = (a, b) => P.map((_, i) => get(a)[i] == null || !(get(b)[i] > 0) ? null : get(a)[i] / get(b)[i] * 100);
  const rev = get('rev'), ni = get('ni'), X = P.map(pLab), N = per === 'q' ? 12 : 10, cut = a => a.slice(-N);
  const l = n - 1, g = yoy('ni', l), last = `${per === 'q' ? 'Quý' : 'Năm'} ${pLab(P[l]).replace('Q', '')}: lãi ròng ${ni[l] == null ? '—' : F.tyn(ni[l]) + ' tỷ'}${g == null ? '' : `, ${g >= 0 ? 'tăng' : 'giảm'} ${n1.format(Math.abs(g))}% so với cùng kỳ`}`;
  const show = Math.min(n, 8), idx = P.map((_, i) => i).slice(-show).reverse();   // kỳ mới nhất ở cột đầu, đọc được ngay trên điện thoại
  const mg = fin.f === 'BK' ? [['Chi phí hoạt động / thu nhập', ratio('adm', 'rev'), CLR.orange], ['Lãi ròng / thu nhập', ratio('ni', 'rev'), CLR.blue]] : fin.f === 'NF' ? [['Biên gộp', ratio('gp', 'rev'), CLR.orange], ['Biên ròng', ratio('ni', 'rev'), CLR.blue]] : [['Biên ròng', ratio('ni', 'rev'), CLR.blue]];
  const bal = fin.f === 'BK' ? [['Cho vay khách hàng', get('loan'), CLR.blue], ['Tiền gửi khách hàng', get('depo'), CLR.orange]] : [['Vốn chủ sở hữu', get('eq'), CLR.blue], [fin.f === 'IN' ? 'Nợ phải trả' : 'Nợ vay', fin.f === 'IN' ? get('liab') : P.map((_, i) => get('eq')[i] == null ? null : (get('std')[i] || 0) + (get('ltd')[i] || 0)), CLR.orange]];
  box.innerHTML = `<div class="bar2" style="margin:0 0 10px"><p class="lead">${last}</p>${fin.q.length && fin.y.length ? seg('Kỳ báo cáo', [['q', 'Theo quý'], ['y', 'Theo năm']], 'fin', per) : ''}</div>
    <div class="grid trio"><figure><figcaption>${REVN[fin.f]} và lãi ròng (tỷ)</figcaption>${legend([[CLR.blue, REVN[fin.f]], [CLR.orange, 'LNST công ty mẹ']])}<canvas class="mc" id="f1"></canvas></figure>
      <figure><figcaption>${fin.f === 'BK' ? 'Hiệu quả hoạt động' : 'Biên lợi nhuận'} (%)</figcaption>${legend(mg.map(m => [m[2], m[0]]))}<canvas class="mc" id="f2"></canvas></figure>
      <figure><figcaption>${fin.f === 'BK' ? 'Cho vay và huy động' : 'Vốn chủ và nợ'} (tỷ)</figcaption>${legend(bal.map(m => [m[2], m[0]]))}<canvas class="mc" id="f3"></canvas></figure></div>
    <div class="scroll"><table class="fin stick"><thead><tr><th class="c1">Tỷ đồng</th>${idx.map(i => `<th class="num">${pLab(P[i])}</th>`).join('')}</tr></thead><tbody>${FIN_ROWS[fin.f].map(r => {
      if (r.length === 1) return `<tr class="gh"><td class="c1">${r[0]}</td>${idx.map(() => '<td></td>').join('')}</tr>`;
      if (!D[r[0]]) return ''; const main = r[2] === 1, kk = ['rev', 'ni'].includes(r[0]);
      return `<tr class="${main ? 'b' : r[2] === 2 ? 'sub' : ''}"><td class="c1">${r[1]}</td>${idx.map(i => `<td class="num ${get(r[0])[i] < 0 ? 'dn' : ''}">${F.tyn(get(r[0])[i])}</td>`).join('')}</tr>` + (kk ? `<tr class="sub"><td class="c1">so với cùng kỳ</td>${idx.map(i => { const v = yoy(r[0], i); return `<td class="num ${v == null ? 'muted' : pc(v)}">${F.pct1(v)}</td>`; }).join('')}</tr>` : ''); }).join('')}</tbody></table></div>
    <p class="muted hint">Số liệu theo báo cáo doanh nghiệp công bố, đơn vị tỷ đồng. Cột "so với cùng kỳ" để trống khi cùng kỳ bị lỗ. <button class="lnk" id="fcsv">${STANDALONE ? 'Tải CSV' : 'Sao chép CSV'}</button></p>`;
  const cX = cut(X);
  plotIn($('#f1'), {x: cX, s: [{n: REVN[fin.f], t: 'bar', d: cut(rev), c: CLR.blue}, {n: 'LNST công ty mẹ', t: 'bar', d: cut(ni), c: CLR.orange}], fmt: v => v == null ? '—' : F.tyn(v) + ' tỷ'});
  plotIn($('#f2'), {x: cX, zero: true, s: mg.map(m => ({n: m[0], t: 'line', d: cut(m[1]), c: m[2]})), fmt: F.pc1, axf: v => n0.format(v) + '%'});
  plotIn($('#f3'), {x: cX, s: bal.map(m => ({n: m[0], t: 'bar', d: cut(m[1]), c: m[2]})), fmt: v => v == null ? '—' : F.tyn(v) + ' tỷ'});
  $$('[data-fin]', box).forEach(b => b.onclick = () => { qSt.fin = b.dataset.fin; store.set('vnviz-chart2', qSt); renderFin(box, fin, code); });
  $('#fcsv').onclick = () => exportCsv(`${code}-bao-cao-tai-chinh-${per === 'q' ? 'quy' : 'nam'}.csv`, ['Chỉ tiêu (tỷ đồng)', ...X], FIN_ROWS[fin.f].filter(r => r.length > 1 && D[r[0]]).map(r => [r[1], ...get(r[0])]));
}

// ---- định giá so với lịch sử
function renderVal(box, v, s) {
  if (!alive(box)) return;
  if (!v || v.length < 6) { box.innerHTML = '<p class="empty">Chưa đủ lịch sử định giá cho mã này.</p>'; return; }
  const draw = () => {
    const pe = qSt.val === 'pe', i = pe ? 1 : 2, cap = pe ? 100 : 30, base = VL.median(v.map(r => r[i] > 0 && r[i] < cap ? r[i] : null)), top = Math.min(cap, Math.max(pe ? 25 : 3, Math.ceil(base * 4))), rows = v.filter(r => r[0] >= (+M.asOf.slice(0, 4) - 5) + M.asOf.slice(4)), xs = rows.map(r => r[i] > 0 && r[i] < cap ? r[i] : null);
    const ok = xs.filter(x => x != null), med = VL.median(ok), q1 = VL.quantile(ok, .2), q9 = VL.quantile(ok, .8), cur = pe ? s.pe : s.pb, pr = pe ? s.pep : s.pbp, nm = pe ? 'P/E' : 'P/B';
    box.innerHTML = `<div class="bar2" style="margin:0 0 8px"><p class="lead">${cur > 0 && med ? `${nm} ${n1.format(cur)}, ${cur < med ? 'thấp' : 'cao'} hơn ${n0.format(Math.abs(cur / med - 1) * 100)}% so với trung vị 5 năm (${n1.format(med)})` : `${nm} hiện không có ý nghĩa vì ${pe ? 'doanh nghiệp đang lỗ' : 'thiếu dữ liệu'}`}</p>${seg('Chỉ số định giá', [['pe', 'P/E'], ['pb', 'P/B']], 'val', qSt.val)}</div>
      <canvas class="mc" id="v1" style="height:220px" aria-label="${nm} theo tháng"></canvas><p class="muted hint">Mỗi điểm là phiên cuối tháng, 5 năm gần nhất.${pr != null ? ` Hiện tại cao hơn ${pr}% số tháng.` : ''} Hai đường mảnh là mức 20% và 80% của lịch sử. Tháng có ${nm} âm hoặc trên ${top} không vẽ.</p>`;
    plotIn($('#v1'), {x: rows.map(r => r[0]), dates: true, s: [{n: nm, t: 'line', d: xs.map(x => x > top ? null : x), c: CLR.blue}], fmt: F.n2, ref: ok.length ? [{v: med, l: 'Trung vị ' + n1.format(med)}, {v: q1}, {v: q9}] : []});
    $$('[data-val]', box).forEach(b => b.onclick = () => { qSt.val = b.dataset.val; store.set('vnviz-chart2', qSt); draw(); });
  };
  draw();
}
function renderRecs(box, rs, s) {
  if (!alive(box) || !rs || !rs.length) return;
  const old = rs[0].d < ((+M.asOf.slice(0, 4) - 1) + M.asOf.slice(4));
  box.innerHTML = `<section class="panel"><h2>Giá mục tiêu của các công ty chứng khoán</h2>${s.tp ? `<p class="lead">Trung bình ${F.p(s.tp)} từ ${s.tpn} công ty, <b class="${pc(s.up)}">${s.up >= 0 ? 'cao' : 'thấp'} hơn giá hiện tại ${n1.format(Math.abs(s.up))}%</b></p>` : old ? '<p class="muted">Các báo cáo dưới đây đã hơn 12 tháng, không dùng để tính giá mục tiêu trung bình.</p>' : ''}
    <div class="scroll" style="max-height:340px"><table><thead><tr><th>Ngày</th><th>Công ty</th><th>Khuyến nghị</th><th class="num">Giá mục tiêu</th><th class="num">So với giá nay</th></tr></thead><tbody>${rs.map(r => `<tr class="flat"><td>${fmtDate(r.d)}</td><td>${esc(r.f)}</td><td class="${/^(Mua|Khả quan|Tích)/.test(r.r) ? 'up' : /^(Bán|Kém|Giảm)/.test(r.r) ? 'dn' : ''}">${esc(r.r)}</td><td class="num" ${r.o ? `title="Giá gốc trong báo cáo: ${F.p(r.o)}"` : ''}>${F.p(r.t)}</td><td class="num ${r.t && s.p ? pc(r.t / s.p - 1) : ''}">${r.t && s.p ? F.pct1((r.t / s.p - 1) * 100) : '—'}</td></tr>`).join('')}</tbody></table></div>
    <p class="muted hint">Nghìn đồng, đã điều chỉnh theo chia tách và cổ tức sau ngày báo cáo.</p></section>`;
}
const KIND = {bc: 'Phân tích', nb: 'Nội bộ, CĐ lớn', qu: 'Quyền, cổ tức', tc: 'Tài chính', cb: 'Công bố', vm: 'Vĩ mô', dn: 'Tin tức'};
const newsRow = (d, k, codes, t, u, src) => `<li><time>${dm(d)}${d.length > 10 ? `<small>${esc(d.slice(11))}</small>` : ''}</time><span class="kd k-${esc(k)}">${KIND[k] || ''}</span><span class="nt">${codes.length ? `<b class="nc">${codes.slice(0, 5).map(codeLink).join(' ')}</b> ` : ''}<a href="${esc(u)}" target="_blank" rel="noopener noreferrer">${esc(t)}</a> <small class="muted">${esc(SRC[src] || src || '')}</small></span></li>`;
const SRC = {TAPCHICONGTHUONG: 'Tạp chí Công Thương', VNDIRECT: 'VNDIRECT', HOSE: 'HOSE', HNX: 'HNX', UPCOM: 'HNX', VSD: 'VSDC'};

function viewQuote(code) {
  const s = BY[code];
  if (!s) { app.innerHTML = `<div class="empty"><h1>Không tìm thấy mã ${esc(code)}</h1><p>Mã có thể đã huỷ niêm yết hoặc gõ nhầm. Thử tìm theo tên công ty ở ô tìm kiếm phía trên.</p><p><a href="#bo-loc">Mở bộ lọc cổ phiếu</a></p></div>`; document.title = 'VNViz'; return; }
  document.title = `${code} ${F.p(s.p)} (${F.pct(s.pct)}) · VNViz`;
  const k = bc(s), pcl = v => v == null || !v ? '' : pc(v), kv = (t, a) => `<div class="kvg"><h3>${t}</h3>${a.map(x => `<div><span>${x[3] ? gl(x[3], x[0]) : x[0]}</span><b class="${x[2] || ''}">${x[1]}</b></div>`).join('')}</div>`;
  const nf = s.eve != null || s.de != null || s.cr != null;
  const groups = [
    kv('Định giá', [['Vốn hoá', F.int(s.mc) + ' tỷ', '', 'mc'], ['P/E', F.n2(s.pe), '', 'pe'], ['P/B', F.n2(s.pb), '', 'pb'], ['P/S', F.n2(s.ps), '', 'ps'], ['EV/EBITDA', F.n1(s.eve), '', 'eve'], ['EPS', F.vnd(s.eps), '', 'eps'], ['BVPS', F.vnd(s.bvps), '', 'bvps'], ['Tỷ suất cổ tức', F.pc1(s.dy), '', 'dy'], ['Giá mục tiêu TB', F.p(s.tp), '', 'tp']]),
    kv('Sinh lời và tăng trưởng', [['ROE', F.pc1(s.roe), '', 'roe'], ['ROA', F.pc1(s.roa), '', 'roa'], ['Biên gộp', F.pc1(s.gm), '', 'gm'], ['Biên ròng', F.pc1(s.npm), '', 'npm'], ['Doanh thu quý', F.pct1(s.revQ), pcl(s.revQ), 'revQ'], ['Lợi nhuận quý', F.pct1(s.niQ), pcl(s.niQ), 'niQ'], ['Doanh thu 4 quý', F.pct1(s.revG), pcl(s.revG), 'revG'], ['Lợi nhuận 4 quý', F.pct1(s.niG), pcl(s.niG), 'niG'], ['Lợi nhuận 3 năm', s.ni3 == null ? '—' : F.pct1(s.ni3) + '/năm', pcl(s.ni3), 'ni3']]),
    kv('Tài chính và sở hữu', [...(nf ? [['Nợ vay / vốn chủ', F.n2(s.de), '', 'de'], ['Thanh toán hiện hành', F.n2(s.cr), '', 'cr'], ['Dòng tiền tự do / vốn hoá', F.pct1(s.fcfy), pcl(s.fcfy), 'fcfy'], ['Điểm Piotroski', s.fs == null ? '—' : s.fs + ' / 9', '', 'fs']] : []), ['Quý lãi liên tiếp', s.pq == null ? '—' : s.pq >= 14 ? '14 trở lên' : s.pq, '', 'pq'], ['Cổ phiếu lưu hành', F.int(s.sh)], ['Free float', F.pc1(s.ff), '', 'ff'], ['Sở hữu nước ngoài', F.pc1(s.fo), '', 'fo'], ['Room ngoại còn lại', F.pc1(s.room), '', 'room'], ['Ngày niêm yết', fmtDate(s.ld)]]),
    kv('Hiệu suất', [['1 tuần', F.pct(s.perfW), pc(s.perfW)], ['1 tháng', F.pct(s.perfM), pc(s.perfM)], ['3 tháng', F.pct(s.perfQ), pc(s.perfQ)], ['6 tháng', F.pct(s.perfH), pc(s.perfH)], ['Từ đầu năm', F.pct(s.perfYTD), pc(s.perfYTD)], ['1 năm', F.pct(s.perfY), pc(s.perfY)], ['Biến động ngày', F.pc1(s.vola), '', 'vola'], ['Beta', F.n2(s.beta), '', 'beta']]),
    kv('Kỹ thuật', [['RSI (14)', F.n1(s.rsi), '', 'rsi'], ['So với SMA20', F.pct(s.sma20), pc(s.sma20), 'sma'], ['So với SMA50', F.pct(s.sma50), pc(s.sma50), 'sma'], ['So với SMA200', F.pct(s.sma200), pc(s.sma200), 'sma'], ['Cách đỉnh 52 tuần', F.pct(s.fromHi), pc(s.fromHi)], ['Cách đáy 52 tuần', F.pct(s.fromLo), pc(s.fromLo)], ['KL trung bình 20 phiên', F.vol(s.avgVol)], ['KL tương đối', F.x(s.relVol), '', 'relVol']]),
  ];
  const peers = M.stocks.filter(p => p.ind === s.ind && p.mc > 0).sort((a, b) => b.mc - a.mc).slice(0, 12); if (!peers.includes(s)) peers.push(s);
  const pos = s.hi52 > s.lo52 && s.p ? Math.max(0, Math.min(100, (s.p - s.lo52) / (s.hi52 - s.lo52) * 100)) : null;
  const NAV = [['chart', 'Biểu đồ'], ['stat', 'Chỉ số'], ['fin', 'Tài chính'], ['val', 'Định giá'], ['flow', 'Dòng tiền'], ['news', 'Tin tức'], ['div', 'Cổ tức'], ['own', 'Cổ đông'], ['about', 'Doanh nghiệp'], ['peer', 'Cùng ngành']];
  app.innerHTML = `
  <div class="qhead"><div><h1>${esc(s.c)} <span class="muted qex">${esc(s.ex === 'UPCOM' ? 'UPCoM' : s.ex)}${s.idx ? ' · ' + esc(s.idx) : ''}</span> <button class="btn wbtn" id="star" data-w="${esc(s.c)}"><span></span> Theo dõi</button></h1><div>${esc(s.nm || s.n)}</div>
      <div class="qmeta"><a href="#bo-loc?${new URLSearchParams({sec: s.sec})}">${esc(s.sec)}</a>${s.ind && s.ind !== s.sec ? ` › <a href="#bo-loc?${new URLSearchParams({ind: s.ind})}">${esc(s.ind)}</a>` : ''}</div>${(s.sig || []).length ? `<div class="tags">${s.sig.map(x => `<span>${esc(M.signals[x] || x)}</span>`).join('')}</div>` : ''}</div>
    <div><div class="px ${k}">${F.p(s.p)}</div><div class="chg ${k}">${s.chg > 0 ? '+' : ''}${F.n2(s.chg)} (${F.pct(s.pct)})</div></div>
    <div class="qday"><div class="qmeta"><span>Tham chiếu <b class="ref">${F.p(s.ref)}</b></span><span>Trần <b class="ce">${F.p(s.ce)}</b></span><span>Sàn <b class="fl">${F.p(s.fl)}</b></span>
      <span>Mở cửa <b>${F.p(s.o)}</b></span><span>Cao <b>${F.p(s.h)}</b></span><span>Thấp <b>${F.p(s.l)}</b></span><span>Khối lượng <b>${F.int(s.vol)}</b></span><span>Giá trị <b>${F.vol(s.val)}</b></span><span>Phiên <b>${fmtDate(s.last)}${M.live ? ' (chưa chốt)' : ''}</b></span></div>
      ${pos == null ? '' : `<div class="r52"><span>${F.p(s.lo52)}</span><i><b style="left:${pos}%"></b></i><span>${F.p(s.hi52)}</span><small class="muted">52 tuần</small></div>`}</div></div>
  <nav class="qnav" aria-label="Các mục trong trang">${NAV.map(([a, b]) => `<button data-to="s-${a}">${b}</button>`).join('')}</nav>
  ${chartBlock(code)}
  <section class="panel sec" id="s-stat"><h2>Chỉ số chính${s.fq ? ` <small class="muted">báo cáo đến ${pLab(s.fq)}</small>` : ''}</h2><div class="kvs">${groups.join('')}</div></section>
  <section class="panel sec" id="s-fin"><h2>Báo cáo tài chính</h2><div id="finb"><p class="empty">Đang tải…</p></div></section>
  <div class="grid two sec" id="s-val"><section class="panel"><h2>Định giá so với lịch sử</h2><div id="valb"><p class="empty">Đang tải…</p></div></section><div id="recb"></div></div>
  <section class="panel sec" id="s-flow"><h2>Dòng tiền</h2><div class="grid two"><div><h3>Khối ngoại</h3>
    <div class="qmeta"><span>Mua <b>${F.vol(s.fbuy)}</b></span><span>Bán <b>${F.vol(s.fsell)}</b></span><span>Ròng phiên <b class="${pc(s.fnet)}">${F.money(s.fnet)}</b></span><span>5 phiên <b class="${pc(s.f5)}">${F.money(s.f5)}</b></span><span>20 phiên <b class="${pc(s.f20)}">${F.money(s.f20)}</b></span></div><canvas class="mc" id="fch" aria-label="Giá trị mua bán ròng của khối ngoại 60 phiên"></canvas></div>
    <div><h3>Tự doanh công ty chứng khoán</h3><div class="qmeta"><span>Ròng phiên${M.tdAsOf && M.tdAsOf !== M.asOf ? ' ' + dm(M.tdAsOf) : ''} <b class="${pc(s.t1)}">${F.money(s.t1)}</b></span><span>5 phiên <b class="${pc(s.t5)}">${F.money(s.t5)}</b></span><span>20 phiên <b class="${pc(s.t20)}">${F.money(s.t20)}</b></span></div><canvas class="mc" id="tch" aria-label="Giá trị mua bán ròng của tự doanh 60 phiên"></canvas></div></div></section>
  <section class="panel sec" id="s-news"><h2>Tin tức và công bố thông tin</h2><div id="newsb"><p class="empty">Đang tải…</p></div></section>
  <section class="panel sec" id="s-div"><h2>Cổ tức và sự kiện quyền</h2><div id="evp"><p class="empty">Đang tải…</p></div></section>
  <section class="panel sec" id="s-own"><h2>Cổ đông lớn và ban lãnh đạo</h2><div id="hold"><p class="empty">Đang tải…</p></div></section>
  <section class="panel sec" id="s-about"><h2>Giới thiệu doanh nghiệp</h2><div id="abt"><p class="empty">Đang tải…</p></div></section>
  <section class="panel sec" id="s-peer"><h2>Cùng nhóm ngành: ${esc(s.ind)}</h2><div class="scroll"><table class="stick"><thead><tr><th class="c1">Mã</th><th>Tên</th><th class="num">Vốn hoá (tỷ)</th><th class="num">P/E</th><th class="num">P/B</th><th class="num">ROE</th><th class="num">LNST 4 quý</th><th class="num">Cổ tức</th><th class="num">1 năm</th><th class="num">Giá</th><th class="num">% phiên</th></tr></thead>
      <tbody>${peers.map(p => `<tr data-c="${esc(p.c)}" class="${p === s ? 'me' : ''}"><td class="code c1"><a href="#ma-${esc(p.c)}">${esc(p.c)}</a></td><td class="name">${esc(p.n)}</td><td class="num">${F.int(p.mc)}</td><td class="num">${F.n2(p.pe)}</td><td class="num">${F.n2(p.pb)}</td><td class="num">${F.pc1(p.roe)}</td><td class="num ${pcl(p.niG)}">${F.pct1(p.niG)}</td><td class="num">${F.pc1(p.dy)}</td><td class="num ${pc(p.perfY)}">${F.pct(p.perfY)}</td><td class="num ${bc(p)}">${F.p(p.p)}</td><td class="num ${pc(p.pct)}">${F.pct(p.pct)}</td></tr>`).join('')}</tbody></table></div>
    <p style="margin:10px 0 0"><button class="btn" id="cmpb">So sánh ${esc(code)} với nhóm đầu ngành</button></p></section>`;
  rowLinks();
  { const b = $('#star'); starBtn(b); b.onclick = () => { togW(code); starBtn(b); }; }
  $$('[data-to]').forEach(b => b.onclick = () => $('#' + b.dataset.to).scrollIntoView({behavior: matchMedia('(prefers-reduced-motion: reduce)').matches ? 'auto' : 'smooth', block: 'start'}));
  $('#cmpb').onclick = () => { for (const p of [s, ...peers.filter(p => p !== s)].slice(0, 5)) if (!isW(p.c)) togW(p.c); wSt.sel = [code, ...peers.filter(p => p !== s).slice(0, 4).map(p => p.c)]; store.set('vnviz-wst', wSt); location.hash = 'theo-doi'; };

  // biểu đồ: bản 1 năm về trước cho nhanh, bản đầy đủ thay vào sau
  const ch = bindChart(code, s.nm || s.n), still = () => alive($('#ch')) && $('#star') && $('#star').dataset.w === code; let gotFull = false;
  const flow = rows => plotIn($('#fch'), {x: rows.slice(-60).map(r => r[0]), dates: true, s: [{n: 'Khối ngoại ròng', t: 'bar', d: rows.slice(-60).map(r => (r[6] || 0) / 1e9), c: '.up', neg: '.dn'}], fmt: v => v == null ? '—' : F.money(v * 1e9), axf: shortTy});
  loadHist(code).then(h => { if (gotFull || !still()) return; ch.data(h[code] || []); flow(h[code] || []); }).catch(() => { if (!gotFull && still()) $('#ohlc').textContent = 'Không tải được lịch sử giá. Kiểm tra kết nối rồi tải lại trang.'; });
  loadFull(code).then(rows => { if (!still() || !rows.length) return; gotFull = true; $('#since').textContent = 'Lịch sử từ ' + rows[0][0].split('-').reverse().join('/') + ', giá đã điều chỉnh.'; ch.data(rows); flow(rows); }).catch(() => {});
  loadIdx().then(ix => { if (still()) ch.index(ix); });
  const box = id => { const el = $(id); return el; };
  const fb = box('#finb'), goFin = () => loadFin(code).then(f => renderFin(fb, f, code)).catch(() => failBox(fb, goFin, 'báo cáo tài chính')); goFin();
  const vb = box('#valb'), rb = box('#recb'), eb = box('#evp'), ab = box('#abt'), tc = box('#tch');
  const goInfo = () => Promise.all([loadInfo(code), loadEvents().catch(() => [])]).then(([o, ev]) => {
    if (!alive(vb)) return;
    renderVal(vb, o.v, s); renderRecs(rb, o.r, s); if (!o.r) rb.parentElement.classList.remove('two');
    const all = new Map(), LB = {DIVIDEND: 'Cổ tức tiền mặt', STOCKDIV: 'Cổ tức cổ phiếu', KINDDIV: 'Cổ phiếu thưởng', ISSUE: 'Phát hành thêm'};
    for (const e of o.d || []) all.set(e.d + e.type + e.v, {d: e.d, type: e.type, label: LB[e.type], note: e.n, value: e.v, old: true});
    for (const e of ev.filter(e => e.c === code)) if (![...all.values()].some(x => x.d === e.d && x.type === e.type)) all.set(e.d + e.type + e.value, e);
    const list = [...all.values()].sort((a, b) => a.d < b.d ? 1 : -1), cash = list.filter(e => e.type === 'DIVIDEND' && e.value && e.d <= M.asOf), y1 = (+M.asOf.slice(0, 4) - 1) + M.asOf.slice(4), sum = cash.filter(e => e.d > y1).reduce((t, e) => t + e.value, 0), today = todayStr();
    ch.events(list.filter(e => LB[e.type]).map(e => ({d: e.d, type: e.type, label: `${e.label}${e.type === 'DIVIDEND' && e.value ? ' ' + n0.format(e.value) + ' đ' : e.value && e.type !== 'ISSUE' ? ' ' + n1.format(e.value) + '%' : ''}`})));
    eb.innerHTML = list.length ? `${sum ? `<p class="lead">12 tháng qua trả ${n0.format(sum)} đồng tiền mặt mỗi cổ phiếu${s.p ? `, bằng ${n1.format(sum / 10 / s.p)}% giá hiện tại` : ''}</p>` : ''}<div class="evs">${list.slice(0, 24).map(e => `<div class="evrow ${e.d > today ? 'soon' : ''}"><span>${fmtDate(e.d)}</span><span class="evl ev-${esc(e.type)}">${esc(e.label)}</span><span class="evn">${esc(e.note)}</span><span class="num">${e.type === 'DIVIDEND' && e.value ? n0.format(e.value) + ' đ/cp' : e.type !== 'ISSUE' && e.value ? n1.format(e.value) + '%' : ''}</span></div>`).join('')}</div><p class="muted hint">Ngày ghi là ngày giao dịch không hưởng quyền.</p>` : '<p class="empty">Nguồn không ghi nhận sự kiện quyền nào của mã này từ năm 2022.</p>';
    const p = o.p || {}, row = (a, b) => b ? `<div><span>${a}</span><b>${b}</b></div>` : '';
    ab.innerHTML = p.s || p.w || p.ad ? `<div class="about"><p>${esc(p.s || 'Nguồn chưa có phần giới thiệu.')}</p><div class="kvg">${row('Tên tiếng Anh', esc(p.en))}${row('Thành lập', p.fd ? fmtDate(p.fd) : '')}${row('Niêm yết', s.ld ? fmtDate(s.ld) : '')}${row('Nhân viên', p.em ? n0.format(p.em) : '')}${row('Địa chỉ', esc(p.ad))}${row('Điện thoại', esc(p.ph))}${row('Trang web', p.w ? `<a href="${esc(p.w)}" target="_blank" rel="noopener noreferrer">${esc(p.w.replace(/^https?:\/\/(www\.)?/, '').replace(/\/$/, ''))}</a>` : '')}</div></div>` : '<p class="empty">Nguồn chưa có thông tin giới thiệu.</p>';
    const t = o.t || []; if (t.length) loadFlow().catch(() => ({})).then(fl => { if (!alive(tc)) return; const days = ((fl.idx || {}).VNINDEX || []).slice(-60).map(r => r[0]), by = new Map(t.map(r => [r[0], r[1]])), x = days.length ? days : t.slice(-60).map(r => r[0]);
      plotIn(tc, {x, dates: true, s: [{n: 'Tự doanh ròng', t: 'bar', d: x.map(d => (by.get(d) || 0) / 1e9), c: '.up', neg: '.dn'}], fmt: v => v == null ? '—' : F.money(v * 1e9), axf: shortTy}); });
    else tc.outerHTML = '<p class="empty">Tự doanh không giao dịch mã này trong 6 tháng qua.</p>';
  }).catch(() => { for (const b of [vb, eb, ab]) failBox(b, goInfo, 'thông tin doanh nghiệp'); }); goInfo();
  const nb = box('#newsb'), goNews = () => loadTin(code).then(a => { if (!alive(nb)) return;
    const kinds = [...new Set(a.map(n => n[1]))]; let cur = '', all = false;
    const draw = () => { const l = a.filter(n => !cur || n[1] === cur); nb.innerHTML = a.length ? `${kinds.length > 1 ? `<div class="bar2" style="margin:0 0 6px">${seg('Loại tin', [['', 'Tất cả'], ...Object.keys(KIND).filter(k => kinds.includes(k)).map(k => [k, KIND[k]])], 'nk', cur)}</div>` : ''}<ul class="news">${l.slice(0, all ? 99 : 12).map(n => newsRow(n[0], n[1], [], n[2], n[3], n[4])).join('')}</ul>${l.length > 12 && !all ? `<button class="btn" id="nmore">Xem thêm ${l.length - 12} tin</button>` : ''}` : '<p class="empty">Không có tin nào trong 12 tháng qua.</p>';
      $$('[data-nk]', nb).forEach(b => b.onclick = () => { cur = b.dataset.nk; all = false; draw(); }); const m = $('#nmore', nb); if (m) m.onclick = () => { all = true; draw(); }; };
    draw(); }).catch(() => failBox(nb, goNews, 'tin tức')); goNews();
  const hb = box('#hold'), goHold = () => loadHolders(code).then(hh => { const a = hh[code] || []; if (!alive(hb)) return;
    const mx = Math.max(...a.map(x => x.pct || 0), 1);
    hb.innerHTML = a.length ? `<div class="scroll"><table><thead><tr><th>Tên</th><th>Vai trò</th><th class="num">Số cổ phiếu</th><th style="min-width:160px">Tỷ lệ sở hữu</th><th class="num">Cập nhật</th></tr></thead><tbody>${a.map(x => `
      <tr class="flat"><td class="name">${esc(x.name)}</td><td class="muted">${esc(x.role)}</td><td class="num">${F.int(x.shares)}</td><td><span class="own"><i style="width:${(x.pct || 0) / mx * 100}%"></i></span><span class="num">${x.pct == null ? '—' : n2.format(x.pct) + '%'}</span></td><td class="num muted">${fmtDate(x.date)}</td></tr>`).join('')}</tbody></table></div>` : '<p class="empty">Nguồn chưa có danh sách cổ đông của mã này.</p>'; }).catch(() => failBox(hb, goHold, 'danh sách cổ đông')); goHold();
}

// ---------- TRANG CHỈ SỐ ----------
function viewIndex(code) {
  const x = M.indices[code]; if (!x) return viewQuote(code);
  document.title = `${INAME[code] || code} ${F.n2(x.close)} (${F.pct(x.pct)}) · VNViz`;
  app.innerHTML = `<div class="qhead"><div><h1>${esc(INAME[code] || code)}</h1><div class="muted">Phiên ${fmtDate(x.date)}${M.live ? ', chưa chốt' : ''}</div></div><div><div class="px ${pc(x.chg)}">${F.n2(x.close)}</div><div class="chg ${pc(x.chg)}">${x.chg > 0 ? '+' : ''}${F.n2(x.chg)} (${F.pct(x.pct)})</div></div>
    <div class="qmeta"><span>Tăng <b class="up">${F.int(x.adv)}</b></span><span>Đứng giá <b class="ref">${F.int(x.unch)}</b></span><span>Giảm <b class="dn">${F.int(x.dec)}</b></span><span>Giá trị giao dịch <b>${F.vol(x.val)}</b></span></div></div>
    <div class="bar2">${Object.keys(INAME).filter(k => M.indices[k] && VL.idxState(M.indices[k].date, M.asOf) !== 'off').map(k => `<a class="btn" href="#chi-so-${k}" ${k === code ? 'aria-current="true"' : ''}>${INAME[k]}</a>`).join('')}</div>
    ${chartBlock(code, true)}<section class="panel sec"><h2>Hiệu suất</h2><div class="perfs" id="ip"></div></section>
    <section class="panel sec"><h2>Mã ảnh hưởng nhiều nhất phiên này</h2><div id="imp"></div></section>`;
  const ch = bindChart(code, INAME[code] || code);
  const go = () => loadFlow().then(f => {
    const rows = (f.idx || {})[code] || x.hist.map(r => [r[0], r[1], r[1], r[1], r[1], 0, 0]); if (!alive($('#ip'))) return;
    ch.data(rows); ch.index((f.idx || {}).VNINDEX ? f.idx.VNINDEX.map(r => [r[0], r[4]]) : []); $('#since').textContent = 'Lịch sử từ ' + rows[0][0].split('-').reverse().join('/') + '.';
    const L = rows[rows.length - 1], ago = (n, y) => { const d = new Date(L[0] + 'T00:00:00Z'); d.setUTCDate(d.getUTCDate() - n); if (y) d.setUTCFullYear(d.getUTCFullYear() - y); const t = d.toISOString().slice(0, 10); let b = null; for (const r of rows) { if (r[0] > t) break; b = r; } return b && (L[4] / b[4] - 1) * 100; };
    const y0 = rows.filter(r => r[0] < L[0].slice(0, 4)).pop();
    $('#ip').innerHTML = [['1 tuần', ago(7)], ['1 tháng', ago(30)], ['3 tháng', ago(91)], ['6 tháng', ago(182)], ['Từ đầu năm', y0 && (L[4] / y0[4] - 1) * 100], ['1 năm', ago(0, 1)], ['3 năm', ago(0, 3)], ['5 năm', ago(0, 5)]].map(([l, v]) => `<div><span class="muted">${l}</span><b class="${pc(v)}">${F.pct(v)}</b></div>`).join('');
  }).catch(() => { if (alive($('#ohlc'))) $('#ohlc').textContent = 'Không tải được lịch sử chỉ số.'; });
  go();
  // đóng góp xấp xỉ: thay đổi vốn hoá của mã trên tổng vốn hoá của rổ, nhân điểm chỉ số trước đó
  const mem = M.stocks.filter(s => s.mc > 0 && s.pct && (code === 'VN30' ? s.idx === 'VN30' : code === 'VNINDEX' ? s.ex === 'HOSE' : s.ex === code)), tot = M.stocks.filter(s => s.mc > 0 && (code === 'VN30' ? s.idx === 'VN30' : code === 'VNINDEX' ? s.ex === 'HOSE' : s.ex === code)).reduce((t, s) => t + s.mc / (1 + (s.pct || 0) / 100), 0);
  const w = mem.map(s => ({s, v: s.mc / (1 + s.pct / 100) * s.pct / 100 / tot * (x.close - x.chg)})).sort((a, b) => b.v - a.v), up = w.filter(o => o.v > 0).slice(0, 10), dn = w.filter(o => o.v < 0).slice(-10).reverse(), mx = Math.max(.01, ...w.map(o => Math.abs(o.v)));
  const col_ = (t, a) => `<div><h3>${t}</h3>${a.map(({s, v}) => `<div class="srow imp"><a href="#ma-${esc(s.c)}"><b>${esc(s.c)}</b></a><span class="t1"><i class="${pc(v)}" style="background:currentColor;width:${Math.abs(v) / mx * 100}%"></i></span><span class="num ${pc(v)}">${v > 0 ? '+' : ''}${n2.format(v)}</span><span class="num ${pc(s.pct)}">${F.pct(s.pct)}</span></div>`).join('') || '<p class="muted">Không có</p>'}</div>`;
  $('#imp').innerHTML = `<div class="grid two">${col_('Kéo lên (điểm)', up)}${col_('Kéo xuống (điểm)', dn)}</div><p class="muted hint">Ước tính theo vốn hoá toàn phần${code === 'VN30' ? '; VN30 thực tế tính theo tỷ lệ tự do chuyển nhượng và giới hạn tỷ trọng nên số thật sẽ khác' : ''}.</p>`;
}
