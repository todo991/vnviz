'use strict';
// ---------- BỘ LỌC ----------
// Bộ lọc số: v là "min~max" (bỏ trống một đầu = không giới hạn). Mốc 0 là so sánh chặt: "0~" nghĩa là lớn hơn 0.
const num = (id, g, l, u, o, x = {}) => ({id, g, l, u, o, k: id, ...x});
const TY = 1e9;
const PERF_O = (a, b) => [['Tăng', '0~'], [`Tăng trên ${a}%`, a + '~'], [`Tăng trên ${b}%`, b + '~'], ['Giảm', '~0'], [`Giảm quá ${a}%`, '~-' + a], [`Giảm quá ${b}%`, '~-' + b]];
const NET_O = [['Mua ròng', '0~'], ['Mua ròng trên 10 tỷ', '10~'], ['Mua ròng trên 50 tỷ', '50~'], ['Bán ròng', '~0'], ['Bán ròng trên 10 tỷ', '~-10'], ['Bán ròng trên 50 tỷ', '~-50']];
const GROW_O = [['Tăng', '0~'], ['Trên 10%', '10~'], ['Trên 20%', '20~'], ['Trên 50%', '50~'], ['Trên 100%', '100~'], ['Giảm', '~0'], ['Giảm quá 20%', '~-20']];
const FILTERS = [
  {id: 'ex', g: 'mt', l: 'Sàn', opts: () => ['HOSE', 'HNX', 'UPCOM'].filter(k => M.stocks.some(s => s.ex === k)).map(k => [k === 'UPCOM' ? 'UPCoM' : k, k, s => s.ex === k])},
  {id: 'idx', g: 'mt', l: 'Rổ chỉ số', opts: () => [...new Set(M.stocks.map(s => s.idx).filter(Boolean))].sort((a, b) => a.localeCompare(b, 'vi', {numeric: true})).map(k => [k, k, s => s.idx === k])},
  {id: 'sec', g: 'mt', l: 'Ngành', dyn: 'sec'}, {id: 'ind', g: 'mt', l: 'Nhóm ngành', dyn: 'ind'},
  num('mc', 'mt', 'Vốn hoá', 'tỷ', [['Rất lớn, trên 100.000 tỷ', '100000~'], ['Lớn, 10.000–100.000 tỷ', '10000~100000'], ['Vừa, 1.000–10.000 tỷ', '1000~10000'], ['Nhỏ, 100–1.000 tỷ', '100~1000'], ['Siêu nhỏ, dưới 100 tỷ', '0~100'], ['Trên 10.000 tỷ', '10000~'], ['Trên 1.000 tỷ', '1000~']]),
  num('p', 'mt', 'Giá', 'nghìn đ', [['Dưới 5', '0~5'], ['5–10', '5~10'], ['10–20', '10~20'], ['20–50', '20~50'], ['Trên 50', '50~'], ['Trên 10', '10~']]),
  num('av', 'mt', 'KL trung bình 20 phiên', 'cp', [['Trên 50 nghìn', '50000~'], ['Trên 100 nghìn', '100000~'], ['Trên 500 nghìn', '500000~'], ['Trên 1 triệu', '1000000~'], ['Trên 5 triệu', '5000000~']], {k: 'avgVol'}),
  num('val', 'mt', 'Giá trị giao dịch phiên', 'tỷ', [['Trên 1 tỷ', '1~'], ['Trên 10 tỷ', '10~'], ['Trên 50 tỷ', '50~'], ['Trên 200 tỷ', '200~']], {s: TY}),
  num('rv', 'mt', 'KL tương đối', 'lần', [['Trên 1,5 lần', '1.5~'], ['Trên 2 lần', '2~'], ['Trên 3 lần', '3~'], ['Dưới 0,5 lần', '~0.5']], {k: 'relVol', gl: 'relVol'}),
  num('beta', 'mt', 'Beta', '', [['Dưới 0,5', '~0.5'], ['0,5–1', '0.5~1'], ['Trên 1', '1~'], ['Trên 1,5', '1.5~']]),
  num('ff', 'mt', 'Free float', '%', [['Dưới 20%', '~20'], ['Trên 30%', '30~'], ['Trên 50%', '50~']]),
  num('age', 'mt', 'Thời gian niêm yết', 'năm', [['Mới lên sàn, dưới 1 năm', '~1'], ['Dưới 3 năm', '~3'], ['Trên 5 năm', '5~'], ['Trên 10 năm', '10~']]),
  num('pe', 'cb', 'P/E', 'lần', [['Có lãi (dương)', '0~'], ['Dưới 5', '0~5'], ['Dưới 10', '0~10'], ['Dưới 15', '0~15'], ['Dưới 20', '0~20'], ['Trên 20', '20~'], ['Lỗ (âm)', '~0']]),
  num('pep', 'cb', 'P/E so với 5 năm của mã', '%', [['Rẻ, thấp hơn 80% lịch sử', '~20'], ['Dưới trung vị', '~50'], ['Đắt, cao hơn 80% lịch sử', '80~']]),
  num('pb', 'cb', 'P/B', 'lần', [['Dưới 1', '0~1'], ['Dưới 1,5', '0~1.5'], ['Dưới 2', '0~2'], ['Dưới 3', '0~3'], ['Trên 3', '3~']]),
  num('ps', 'cb', 'P/S', 'lần', [['Dưới 0,5', '0~0.5'], ['Dưới 1', '0~1'], ['Dưới 2', '0~2'], ['Trên 5', '5~']]),
  num('eve', 'cb', 'EV/EBITDA', 'lần', [['Dưới 5', '0~5'], ['Dưới 8', '0~8'], ['Dưới 12', '0~12'], ['Trên 15', '15~']]),
  num('roe', 'cb', 'ROE', '%', [['Dương', '0~'], ['Trên 10%', '10~'], ['Trên 15%', '15~'], ['Trên 20%', '20~'], ['Trên 25%', '25~'], ['Âm', '~0']]),
  num('roa', 'cb', 'ROA', '%', [['Dương', '0~'], ['Trên 5%', '5~'], ['Trên 10%', '10~'], ['Trên 15%', '15~'], ['Âm', '~0']]),
  num('gm', 'cb', 'Biên lợi nhuận gộp', '%', [['Trên 10%', '10~'], ['Trên 20%', '20~'], ['Trên 30%', '30~'], ['Trên 50%', '50~']]),
  num('npm', 'cb', 'Biên lợi nhuận ròng', '%', [['Dương', '0~'], ['Trên 5%', '5~'], ['Trên 10%', '10~'], ['Trên 20%', '20~'], ['Âm', '~0']]),
  num('revQ', 'cb', 'Doanh thu quý, so cùng kỳ', '%', GROW_O), num('niQ', 'cb', 'Lợi nhuận quý, so cùng kỳ', '%', GROW_O),
  num('revG', 'cb', 'Doanh thu 4 quý', '%', GROW_O), num('niG', 'cb', 'Lợi nhuận 4 quý', '%', GROW_O),
  num('ni3', 'cb', 'Tăng trưởng lợi nhuận 3 năm', '%/năm', [['Dương', '0~'], ['Trên 10%', '10~'], ['Trên 20%', '20~'], ['Trên 30%', '30~']]),
  num('pq', 'cb', 'Số quý có lãi liên tiếp', 'quý', [['Từ 4 quý', '4~'], ['Từ 8 quý', '8~'], ['Từ 12 quý', '12~'], ['Quý gần nhất lỗ', '~0.5']]),
  num('de', 'cb', 'Nợ vay / vốn chủ', 'lần', [['Không vay', '~0.01'], ['Dưới 0,5', '~0.5'], ['Dưới 1', '~1'], ['Trên 1', '1~'], ['Trên 2', '2~']]),
  num('cr', 'cb', 'Thanh toán hiện hành', 'lần', [['Trên 1', '1~'], ['Trên 1,5', '1.5~'], ['Trên 2', '2~'], ['Dưới 1', '~1']]),
  num('fs', 'cb', 'Điểm Piotroski', '/9', [['Khoẻ, từ 7', '7~'], ['Từ 5', '5~'], ['Yếu, đến 3', '~3']]),
  num('fcfy', 'cb', 'Dòng tiền tự do / vốn hoá', '%', [['Dương', '0~'], ['Trên 5%', '5~'], ['Trên 10%', '10~'], ['Âm', '~0']]),
  num('dy', 'cb', 'Tỷ suất cổ tức', '%', [['Có cổ tức', '0~'], ['Trên 2%', '2~'], ['Trên 4%', '4~'], ['Trên 6%', '6~'], ['Trên 8%', '8~']]),
  num('dyr', 'cb', 'Số năm trả cổ tức liên tiếp', 'năm', [['Từ 2 năm', '2~'], ['Từ 3 năm', '3~'], ['Từ 4 năm', '4~'], ['Từ 5 năm', '5~']]),
  num('up', 'cb', 'Chênh lệch giá mục tiêu', '%', [['Còn dư địa', '0~'], ['Trên 15%', '15~'], ['Trên 30%', '30~'], ['Giá đã vượt mục tiêu', '~0']]),
  num('tpn', 'cb', 'Số công ty chứng khoán theo dõi', '', [['Từ 1', '1~'], ['Từ 3', '3~'], ['Từ 5', '5~']]),
  num('pct', 'kt', 'Thay đổi phiên', '%', [['Tăng', '0~'], ['Tăng trên 2%', '2~'], ['Tăng trên 5%', '5~'], ['Giảm', '~0'], ['Giảm quá 2%', '~-2'], ['Giảm quá 5%', '~-5']]),
  {id: 'tr', g: 'kt', l: 'Trần, sàn', opts: () => [['Tăng trần', 'ce', s => bc(s) === 'ce'], ['Giảm sàn', 'fl', s => bc(s) === 'fl']]},
  num('gap', 'kt', 'Mở cửa so với tham chiếu', '%', [['Mở cao hơn 1%', '1~'], ['Mở cao hơn 3%', '3~'], ['Mở thấp hơn 1%', '~-1'], ['Mở thấp hơn 3%', '~-3']]),
  num('w', 'kt', 'Hiệu suất 1 tuần', '%', PERF_O(5, 10), {k: 'perfW'}), num('m', 'kt', 'Hiệu suất 1 tháng', '%', PERF_O(10, 20), {k: 'perfM'}),
  num('q', 'kt', 'Hiệu suất 3 tháng', '%', PERF_O(15, 30), {k: 'perfQ'}), num('h', 'kt', 'Hiệu suất 6 tháng', '%', PERF_O(20, 40), {k: 'perfH'}),
  num('ytd', 'kt', 'Từ đầu năm', '%', PERF_O(20, 50), {k: 'perfYTD'}), num('y', 'kt', 'Hiệu suất 1 năm', '%', [...PERF_O(20, 50), ['Tăng gấp đôi', '100~']], {k: 'perfY'}),
  num('rsi', 'kt', 'RSI (14)', '', [['Quá bán, dưới 30', '~30'], ['Dưới 40', '~40'], ['40–60', '40~60'], ['Trên 60', '60~'], ['Quá mua, trên 70', '70~']]),
  ...[20, 50, 200].map(k => num('s' + k, 'kt', 'So với SMA ' + k, '%', [['Giá trên SMA' + k, '0~'], ['Giá dưới SMA' + k, '~0'], ['Cao hơn trên 10%', '10~'], ['Thấp hơn trên 10%', '~-10']], {k: 'sma' + k, gl: 'sma'})),
  num('hi', 'kt', 'Cách đỉnh 52 tuần', '%', [['Sát đỉnh, trong 5%', '-5~'], ['Trong 10%', '-10~'], ['Thấp hơn trên 30%', '~-30'], ['Thấp hơn trên 50%', '~-50']], {k: 'fromHi'}),
  num('lo', 'kt', 'Cách đáy 52 tuần', '%', [['Sát đáy, trong 5%', '~5'], ['Trong 10%', '~10'], ['Cao hơn trên 50%', '50~'], ['Cao hơn trên 100%', '100~']], {k: 'fromLo'}),
  num('vola', 'kt', 'Biến động ngày', '%', [['Dưới 1,5%', '~1.5'], ['Trên 2,5%', '2.5~'], ['Trên 4%', '4~']]),
  {id: 'sig', g: 'kt', l: 'Tín hiệu kỹ thuật', opts: () => Object.entries(M.signals).map(([k, l]) => [l, k, s => (s.sig || []).includes(k)])},
  num('fnet', 'dt', 'Khối ngoại ròng phiên', 'tỷ', NET_O, {s: TY}), num('f5', 'dt', 'Khối ngoại ròng 5 phiên', 'tỷ', NET_O, {s: TY, gl: 'fnet'}), num('f20', 'dt', 'Khối ngoại ròng 20 phiên', 'tỷ', NET_O, {s: TY, gl: 'fnet'}),
  num('fo', 'dt', 'Sở hữu nước ngoài', '%', [['Trên 5%', '5~'], ['Trên 15%', '15~'], ['Trên 30%', '30~'], ['Trên 45%', '45~']]),
  num('room', 'dt', 'Room ngoại còn lại', '%', [['Dưới 5%', '~5'], ['Dưới 20%', '~20'], ['Trên 50%', '50~']]),
  num('t1', 'dt', 'Tự doanh ròng phiên', 'tỷ', NET_O, {s: TY, gl: 'td'}), num('t5', 'dt', 'Tự doanh ròng 5 phiên', 'tỷ', NET_O, {s: TY, gl: 'td'}), num('t20', 'dt', 'Tự doanh ròng 20 phiên', 'tỷ', NET_O, {s: TY, gl: 'td'}),
];
const FG = {all: 'Tất cả', mt: 'Mô tả', cb: 'Cơ bản', kt: 'Kỹ thuật', dt: 'Dòng tiền'};
const PRESETS = [
  ['Giá trị', {pe: '0~10', pb: '0~1.5', roe: '15~', mc: '1000~'}],
  ['Tăng trưởng', {revG: '10~', niG: '20~', roe: '15~', av: '50000~'}],
  ['Cổ tức đều', {dy: '4~', dyr: '5~', mc: '1000~'}],
  ['Tài chính khoẻ', {fs: '7~', de: '~0.5', fcfy: '0~', mc: '500~'}],
  ['Rẻ so với lịch sử', {pep: '~20', roe: '10~', pq: '8~', av: '50000~'}],
  ['Được khuyến nghị', {up: '15~', tpn: '3~'}],
  ['Dòng tiền lớn gom', {f20: '10~', t20: '10~'}],
  ['Xu hướng tăng', {s20: '0~', s50: '0~', s200: '0~', av: '100000~'}],
  ['Đột biến khối lượng', {rv: '2~', av: '100000~'}],
  ['Sát đỉnh 52 tuần', {hi: '-5~', av: '100000~'}],
  ['Quá bán', {rsi: '~30', av: '100000~'}],
];
const G = k => s => pc(s[k]), cPct = (h, k) => ({h, f: F.pct, k: G(k)}), cP1 = (h, k) => ({h, f: F.pct1, k: G(k)}), cTy = (h, k, c = 1) => ({h, f: F.ty, k: c ? G(k) : null, csv: v => v / TY});
const C = {
  c: {h: 'Mã', r: s => `<td class="code"><a href="#ma-${esc(s.c)}">${esc(s.c)}</a></td>`},
  n: {h: 'Tên', r: s => `<td class="name" title="${esc(s.nm)}">${esc(s.n)}</td>`},
  ex: {h: 'Sàn', r: s => `<td>${s.ex === 'UPCOM' ? 'UPCoM' : esc(s.ex)}</td>`}, sec: {h: 'Ngành'}, ind: {h: 'Nhóm ngành'},
  p: {h: 'Giá', f: F.p, k: bc}, pct: cPct('% phiên', 'pct'), vol: {h: 'Khối lượng', f: F.int}, val: cTy('GTGD (tỷ)', 'val', 0),
  mc: {h: 'Vốn hoá (tỷ)', f: F.int, g: 'mc'}, pe: {h: 'P/E', f: F.n2, g: 'pe'}, pb: {h: 'P/B', f: F.n2, g: 'pb'}, ps: {h: 'P/S', f: F.n2, g: 'ps'}, eve: {h: 'EV/EBITDA', f: F.n1, g: 'eve'}, pep: {h: 'P/E so 5 năm', f: v => v == null ? '—' : v + '%', g: 'pep'}, pbp: {h: 'P/B so 5 năm', f: v => v == null ? '—' : v + '%', g: 'pbp'},
  eps: {h: 'EPS (đ)', f: F.int, g: 'eps'}, bvps: {h: 'BVPS (đ)', f: F.int, g: 'bvps'}, dy: {h: 'Cổ tức', f: F.pc1, g: 'dy'}, dyr: {h: 'Số năm cổ tức', f: F.int, g: 'dyr'},
  roe: {h: 'ROE', f: F.pc1, g: 'roe'}, roa: {h: 'ROA', f: F.pc1, g: 'roa'}, gm: {h: 'Biên gộp', f: F.pc1, g: 'gm'}, npm: {h: 'Biên ròng', f: F.pc1, g: 'npm'},
  revT: {h: 'Doanh thu 4Q (tỷ)', f: F.int}, niT: {h: 'LNST 4Q (tỷ)', f: F.int, k: G('niT')}, revQ: cP1('DT quý', 'revQ'), niQ: cP1('LNST quý', 'niQ'), revG: cP1('DT 4Q', 'revG'), niG: cP1('LNST 4Q', 'niG'), ni3: cP1('LNST 3 năm', 'ni3'),
  de: {h: 'Nợ/VCSH', f: F.n2, g: 'de'}, cr: {h: 'TT hiện hành', f: F.n2, g: 'cr'}, fs: {h: 'Piotroski', f: F.int, g: 'fs'}, fcfy: cP1('FCF/vốn hoá', 'fcfy'), pq: {h: 'Quý lãi liên tiếp', f: F.int, g: 'pq'}, fq: {h: 'Kỳ BCTC'},
  tp: {h: 'Giá mục tiêu', f: F.p, g: 'tp'}, up: cP1('Chênh lệch', 'up'), tpn: {h: 'Số CTCK', f: F.int}, beta: {h: 'Beta', f: F.n2, g: 'beta'},
  perfW: cPct('1 tuần', 'perfW'), perfM: cPct('1 tháng', 'perfM'), perfQ: cPct('3 tháng', 'perfQ'), perfH: cPct('6 tháng', 'perfH'), perfYTD: cPct('Từ đầu năm', 'perfYTD'), perfY: cPct('1 năm', 'perfY'),
  vola: {h: 'Biến động ngày', f: F.pc1, g: 'vola'}, avgVol: {h: 'KLTB 20', f: F.int}, relVol: {h: 'KL tương đối', f: F.n2, g: 'relVol'}, gap: cPct('Gap', 'gap'),
  rsi: {h: 'RSI', f: F.n1, g: 'rsi'}, sma20: cPct('SMA20', 'sma20'), sma50: cPct('SMA50', 'sma50'), sma200: cPct('SMA200', 'sma200'), hi52: {h: 'Đỉnh 52T', f: F.p}, lo52: {h: 'Đáy 52T', f: F.p}, fromHi: cPct('Từ đỉnh', 'fromHi'), fromLo: cPct('Từ đáy', 'fromLo'),
  sh: {h: 'CP lưu hành', f: F.int}, ff: {h: 'Free float', f: F.pc1, g: 'ff'}, fo: {h: 'Sở hữu NN', f: F.pc1, g: 'fo'}, ld: {h: 'Ngày niêm yết', f: fmtDate},
  fnet: cTy('NN ròng (tỷ)', 'fnet'), fbuy: cTy('NN mua (tỷ)', 'fbuy', 0), fsell: cTy('NN bán (tỷ)', 'fsell', 0), f5: cTy('NN 5 phiên (tỷ)', 'f5'), f20: cTy('NN 20 phiên (tỷ)', 'f20'), room: {h: 'Room còn lại', f: F.pc1, g: 'room'},
  t1: cTy('Tự doanh (tỷ)', 't1'), t5: cTy('TD 5 phiên (tỷ)', 't5'), t20: cTy('TD 20 phiên (tỷ)', 't20'),
};
const TABS = {
  ov: ['Tổng quan', ['c', 'n', 'ex', 'sec', 'mc', 'pe', 'roe', 'p', 'pct', 'vol']],
  va: ['Định giá', ['c', 'mc', 'pe', 'pep', 'pb', 'ps', 'eve', 'eps', 'bvps', 'dy', 'tp', 'up', 'tpn', 'p', 'pct']],
  fi: ['Tài chính', ['c', 'fq', 'revT', 'niT', 'revQ', 'niQ', 'revG', 'niG', 'gm', 'npm', 'roe', 'roa', 'de', 'cr', 'fs', 'fcfy', 'p', 'pct']],
  dv: ['Cổ tức', ['c', 'n', 'dy', 'dyr', 'pe', 'roe', 'fcfy', 'de', 'mc', 'p', 'pct']],
  pf: ['Hiệu suất', ['c', 'perfW', 'perfM', 'perfQ', 'perfH', 'perfYTD', 'perfY', 'vola', 'avgVol', 'relVol', 'p', 'pct']],
  te: ['Kỹ thuật', ['c', 'beta', 'rsi', 'sma20', 'sma50', 'sma200', 'hi52', 'lo52', 'fromHi', 'fromLo', 'gap', 'p', 'pct']],
  ow: ['Sở hữu', ['c', 'n', 'mc', 'sh', 'ff', 'fo', 'room', 'ld', 'avgVol', 'val', 'p', 'pct']],
  fr: ['Dòng tiền', ['c', 'n', 'fnet', 'f5', 'f20', 't1', 't5', 't20', 'fo', 'room', 'val', 'p', 'pct']],
  cu: ['Tuỳ chọn', null],
  ch: ['Biểu đồ', ['c', 'n', 'ex', 'sec', 'mc', 'pe', 'p', 'pct', 'vol']],
};
const CDEF = ['c', 'n', 'mc', 'pe', 'pb', 'roe', 'niQ', 'dy', 'up', 'f20', 'perfM', 'p', 'pct'];
const SP = 50;
let scr = Object.assign({f: {}, tab: 'ov', sort: ['mc', -1], page: 0, g: 'mt', cols: CDEF}, store.get('vnviz-scr2', null) || {});
const FBY = Object.assign(Object.create(null), Object.fromEntries(FILTERS.map(f => [f.id, f])));
const cval = (s, k) => s[C[k].v || k];
const colsOf = () => (scr.tab === 'cu' ? scr.cols : TABS[scr.tab][1]).filter(k => own(C, k));
function clean() {   // trạng thái từ link hoặc bản lưu cũ có thể chứa khoá lạ
  if (!scr.f || typeof scr.f !== 'object') scr.f = {}; if (!own(FG, scr.g)) scr.g = 'mt'; if (!Array.isArray(scr.sort)) scr.sort = ['mc', -1];
  for (const [k, v] of Object.entries(scr.f)) { const f = FBY[k]; if (!f || typeof v !== 'string' || !v || (f.o && !parseRange(v))) delete scr.f[k]; }
  if (!own(TABS, scr.tab)) scr.tab = 'ov'; if (!own(C, scr.sort[0])) scr.sort = ['mc', -1]; if (!Array.isArray(scr.cols) || !scr.cols.some(k => own(C, k))) scr.cols = CDEF;
}
function parseRange(v) { const m = /^(-?[\d.]*)~(-?[\d.]*)$/.exec(v); if (!m || (m[1] === '' && m[2] === '')) return null; const a = m[1] === '' ? null : +m[1], b = m[2] === '' ? null : +m[2]; return (a !== null && isNaN(a)) || (b !== null && isNaN(b)) ? null : [a, b]; }
function tester(f, v) {
  if (f.dyn) return s => s[f.dyn] === v;
  if (f.opts) { const o = f.opts().find(o => o[1] === v); return o ? o[2] : () => true; }
  const [a, b] = parseRange(v), k = f.k, sc = f.s || 1;
  return s => { let x = s[k]; if (x == null) return false; x /= sc; return (a === null || (a === 0 ? x > 0 : x >= a)) && (b === null || (b === 0 ? x < 0 : x <= b)); };
}
function filterText(f, v) {
  if (f.dyn) return v;
  if (f.opts) return (f.opts().find(o => o[1] === v) || [v])[0];
  const o = f.o.find(o => o[1] === v); if (o) return o[0];
  const [a, b] = parseRange(v), nf = x => new Intl.NumberFormat('vi-VN', {maximumFractionDigits: 2}).format(x), u = f.u ? (f.u[0] === '%' || f.u[0] === '/' ? '' : ' ') + f.u : '';
  return a === null ? `đến ${nf(b)}${u}` : b === null ? `từ ${nf(a)}${u}` : `${nf(a)}–${nf(b)}${u}`;
}
function filtered(f = scr.f) { const ts = Object.entries(f).filter(([k]) => FBY[k]).map(([k, v]) => tester(FBY[k], v)); return M.stocks.filter(s => ts.every(t => t(s))); }
function sorted(rows) {
  const [k, d] = scr.sort;
  return rows.sort((a, b) => { const x = cval(a, k), y = cval(b, k); if (x == null) return y == null ? 0 : 1; if (y == null) return -1; return (typeof x === 'string' ? x.localeCompare(y, 'vi') : x - y) * d || (b.mc || 0) - (a.mc || 0); });
}
// ---- trạng thái <-> địa chỉ trang, để lưu dấu trang và chia sẻ
function scrQuery(o = scr) {
  const q = new URLSearchParams(); for (const [k, v] of Object.entries(o.f)) q.set(k, v);
  if (o.tab !== 'ov') q.set('tab', o.tab); if (o.sort[0] !== 'mc' || o.sort[1] !== -1) q.set('sort', (o.sort[1] < 0 ? '-' : '') + o.sort[0]);
  if (o.tab === 'cu') q.set('cols', o.cols.join('.'));
  return q.toString();
}
function scrFrom(qs) {
  const q = new URLSearchParams(qs); scr.f = {}; scr.page = 0; scr.tab = 'ov'; scr.sort = ['mc', -1];
  for (const [k, v] of q) { if (k === 'tab') scr.tab = v; else if (k === 'sort') scr.sort = v[0] === '-' ? [v.slice(1), -1] : [v, 1]; else if (k === 'cols') scr.cols = v.split('.'); else scr.f[k] = v; }
  clean();
}
const openScr = f => { scr.f = f; scr.page = 0; location.hash = 'bo-loc' + (scrQuery() ? '?' + scrQuery() : ''); };

function viewScreener(qs) {
  document.title = 'Bộ lọc cổ phiếu · VNViz';
  if (qs) scrFrom(qs); else clean();
  const uniq = k => [...new Set(M.stocks.map(s => s[k]))].sort((a, b) => a.localeCompare(b, 'vi')).map(x => [x, x]);
  const optsOf = f => f.dyn ? uniq(f.dyn) : f.opts ? f.opts() : f.o;
  app.innerHTML = `<h1>Bộ lọc cổ phiếu</h1>
  <div class="bar2 presets"><span class="muted">Mẫu có sẵn</span>${PRESETS.map((p, i) => `<button class="btn sm" data-pre="${i}">${esc(p[0])}</button>`).join('')}</div>
  <div class="bar2" id="saved"></div>
  <section class="panel"><div class="bar2" style="margin:0 0 10px">${seg('Nhóm tiêu chí', Object.entries(FG), 'fg', scr.g)}<span class="muted" style="font-size:13px">Chọn mức có sẵn, hoặc "Tuỳ chỉnh…" để tự nhập khoảng.</span></div>
    <div class="filters">${FILTERS.map(f => `<div class="flt" data-g="${f.g}"><label for="f-${f.id}">${gl(f.gl || f.k || f.id, esc(f.l))}</label><select id="f-${f.id}" data-f="${f.id}"><option value="">Bất kỳ</option>${optsOf(f).map(o => `<option value="${esc(o[1])}">${esc(o[0])}</option>`).join('')}${f.o ? '<option value="*">Tuỳ chỉnh…</option>' : ''}</select>${f.o ? `<div class="rng" hidden><input inputmode="decimal" data-lo="${f.id}" placeholder="từ" aria-label="${esc(f.l)}, từ"><input inputmode="decimal" data-hi="${f.id}" placeholder="đến" aria-label="${esc(f.l)}, đến"><span class="muted">${esc(f.u)}</span></div>` : ''}</div>`).join('')}</div></section>
  <div class="chips" id="chips"></div>
  <div class="bar2"><div class="seg wrap" role="group" aria-label="Nhóm cột">${Object.entries(TABS).map(([k, t]) => `<button class="btn" data-tab="${k}">${t[0]}</button>`).join('')}</div>
    <button class="btn" id="csv">${STANDALONE ? 'Tải CSV' : 'Sao chép CSV'}</button>${STANDALONE ? '<button class="btn" id="share">Sao chép link</button>' : ''}<span class="count" id="cnt" role="status"></span></div>
  <div id="cpick"></div>
  <div class="panel" style="padding:0"><div class="scroll tall" id="tbl"></div></div><div class="pager" id="pg"></div>`;
  const set = (id, v) => { if (v) scr.f[id] = v; else delete scr.f[id]; scr.page = 0; renderScr(); };
  $$('select[data-f]').forEach(el => el.onchange = () => {
    const id = el.dataset.f;
    if (el.value === '*') { const box = el.nextElementSibling; box.hidden = false; const cur = scr.f[id] && parseRange(scr.f[id]); box.children[0].value = cur && cur[0] != null ? cur[0] : ''; box.children[1].value = cur && cur[1] != null ? cur[1] : ''; box.children[0].focus(); el._cus = true; return; }
    el._cus = false; set(id, el.value);
  });
  // người dùng gõ số kiểu Việt Nam: "1.000" là một nghìn, "1,5" là một phẩy năm
  const pn = t => { t = t.trim().replace(/\s/g, ''); if (!t) return ''; t = /,/.test(t) ? t.replace(/\./g, '').replace(',', '.') : /^-?\d{1,3}(\.\d{3})+$/.test(t) ? t.replace(/\./g, '') : t; return isNaN(+t) ? '' : String(+t); };
  $$('.rng input').forEach(i => i.onchange = () => { const b = i.parentElement, id = i.dataset.lo || i.dataset.hi, lo = pn(b.children[0].value), hi = pn(b.children[1].value); set(id, lo === '' && hi === '' ? '' : lo + '~' + hi); });
  $$('[data-fg]').forEach(b => b.onclick = () => { scr.g = b.dataset.fg; renderScr(); });
  $$('[data-tab]').forEach(b => b.onclick = () => { scr.tab = b.dataset.tab; renderScr(); });
  $$('[data-pre]').forEach(b => b.onclick = () => { scr.f = {...PRESETS[b.dataset.pre][1]}; scr.page = 0; scr.g = 'all'; uncus(); renderScr(); });
  $('#csv').onclick = () => { const cols = colsOf(); exportCsv(`vnviz-${M.asOf}.csv`, cols.map(k => C[k].h), sorted(filtered()).map(s => cols.map(k => { const v = cval(s, k); return v != null && C[k].csv ? Math.round(C[k].csv(v) * 1000) / 1000 : v; }))); };
  if ($('#share')) $('#share').onclick = async () => toast(await copyText(location.href) ? 'Đã sao chép link bộ lọc này' : 'Trình duyệt chặn sao chép');
  renderSaved(); renderScr();
}
const uncus = () => $$('select[data-f]').forEach(e => { e._cus = false; });
function renderSaved() {
  const box = $('#saved'); let list = store.get('vnviz-saved', []); if (!Array.isArray(list)) list = [];
  box.innerHTML = `<span class="muted">Bộ lọc của tôi</span>${list.map((x, i) => `<span class="sv"><button class="btn sm" data-sv="${i}">${esc(x.n)}</button><button class="btn sm x" data-del="${i}" aria-label="Xoá bộ lọc ${esc(x.n)}">×</button></span>`).join('')}
    <form id="svf" class="wadd"><label class="sr" for="svn">Tên bộ lọc</label><input id="svn" maxlength="40" placeholder="Đặt tên để lưu" style="width:11em"><button class="btn sm">Lưu bộ lọc đang chọn</button></form>`;
  $('#svf').onsubmit = e => { e.preventDefault(); const n = $('#svn').value.trim(); if (!Object.keys(scr.f).length) return toast('Chọn ít nhất một điều kiện trước khi lưu'); if (!n) { $('#svn').focus(); return toast('Đặt tên cho bộ lọc'); }
    list = list.filter(x => x.n !== n); list.push({n, q: scrQuery()}); store.set('vnviz-saved', list); toast('Đã lưu "' + n + '" trên trình duyệt này'); renderSaved(); };
  $$('[data-sv]', box).forEach(b => b.onclick = () => { scrFrom(list[b.dataset.sv].q); scr.g = 'all'; uncus(); renderScr(); });
  $$('[data-del]', box).forEach(b => b.onclick = () => { list.splice(+b.dataset.del, 1); store.set('vnviz-saved', list); renderSaved(); });
}
function renderPick() {
  const box = $('#cpick'); if (scr.tab !== 'cu') { box.innerHTML = ''; return; }
  if (box.firstChild) return;
  box.innerHTML = `<details class="panel cpick" open><summary>Chọn cột hiển thị</summary><div>${Object.entries(C).filter(([k]) => k !== 'c').map(([k, c]) => `<label class="chk"><input type="checkbox" value="${k}" ${scr.cols.includes(k) ? 'checked' : ''}> ${esc(c.h)}</label>`).join('')}</div></details>`;
  $$('input', box).forEach(i => i.onchange = () => { scr.cols = i.checked ? [...scr.cols, i.value] : scr.cols.filter(k => k !== i.value); if (!scr.cols.includes('c')) scr.cols.unshift('c'); renderScr(); });
}
function renderScr() {
  store.set('vnviz-scr2', scr);
  const q = scrQuery(), h = '#bo-loc' + (q ? '?' + q : ''); if (location.hash !== h) try { history.replaceState(history.state, '', h); } catch {}
  $$('select[data-f]').forEach(el => {
    const f = FBY[el.dataset.f], v = scr.f[f.id] || '', cus = !!el._cus || (!!v && ![...el.options].some(o => o.value === v)), box = f.o && el.nextElementSibling;
    el.value = cus ? '*' : v;
    if (box) { box.hidden = !cus; const r = cus && v ? parseRange(v) : [null, null]; [0, 1].forEach(i => { if (document.activeElement !== box.children[i]) box.children[i].value = r[i] == null ? '' : F.raw(r[i]); }); }
    el.classList.toggle('on', !!v);
  });
  $$('.flt').forEach(d => { d.hidden = scr.g !== 'all' && d.dataset.g !== scr.g; });
  $$('[data-fg]').forEach(b => { const n = Object.keys(scr.f).filter(k => FBY[k] && (b.dataset.fg === 'all' || FBY[k].g === b.dataset.fg)).length; b.textContent = FG[b.dataset.fg] + (n ? ` (${n})` : ''); });
  press('fg', scr.g); press('tab', scr.tab);
  const act = Object.entries(scr.f);
  $('#chips').innerHTML = act.length ? act.map(([k, v]) => `<button class="chip" data-rm="${k}" aria-label="Bỏ điều kiện ${esc(FBY[k].l)}"><span class="muted">${esc(FBY[k].l)}</span> ${esc(filterText(FBY[k], v))} <b aria-hidden="true">×</b></button>`).join('') + '<button class="chip" id="reset">Xoá tất cả</button>' : '';
  $$('[data-rm]').forEach(b => b.onclick = () => { delete scr.f[b.dataset.rm]; const el = $('#f-' + b.dataset.rm); el._cus = false; scr.page = 0; renderScr(); });
  if ($('#reset')) $('#reset').onclick = () => { scr.f = {}; scr.page = 0; uncus(); renderScr(); };
  renderPick();
  const rows = sorted(filtered()), cols = colsOf(), pages = Math.max(1, Math.ceil(rows.length / SP));
  scr.page = Math.max(0, Math.min(scr.page, pages - 1));
  const slice = rows.slice(scr.page * SP, scr.page * SP + SP), isNum = k => !!C[k].f, tbl = $('#tbl');
  $('#cnt').textContent = `${n0.format(rows.length)} / ${n0.format(M.stocks.length)} mã`;
  tbl.innerHTML = !rows.length ? `<p class="empty">Không có mã nào khớp tất cả điều kiện.${act.length > 1 ? ' ' + loosen() : ''}</p>` : scr.tab === 'ch' ? '' : `<table class="stick"><thead><tr><th class="c1">${thBtn('c')}</th><th><span class="sr">Theo dõi</span></th>${cols.filter(k => k !== 'c').map(k => `<th class="${isNum(k) ? 'num' : ''}" ${ariaSort(k)}>${thBtn(k)}</th>`).join('')}</tr></thead>
    <tbody>${slice.map(s => `<tr data-c="${esc(s.c)}"><td class="code c1"><a href="#ma-${esc(s.c)}">${esc(s.c)}</a></td><td>${star(s.c)}</td>${cols.filter(k => k !== 'c').map(k => {
      const c = C[k]; if (c.r) return c.r(s); if (!c.f) return `<td>${esc(cval(s, k) || '—')}</td>`;
      return `<td class="num ${c.k ? c.k(s) : ''}">${c.f(cval(s, k))}</td>`; }).join('')}</tr>`).join('')}</tbody></table>`;
  if (scr.tab === 'ch' && rows.length) renderMinis(slice);
  $$('.thb', tbl).forEach(b => b.onclick = () => { const k = b.dataset.k; scr.sort = [k, scr.sort[0] === k ? -scr.sort[1] : (isNum(k) ? -1 : 1)]; scr.page = 0; renderScr(); const nb = $(`.thb[data-k="${k}"]`, tbl); if (nb) nb.focus({preventScroll: true}); });
  $('#pg').innerHTML = pages > 1 ? Array.from({length: pages}, (_, i) => i).filter(i => i < 1 || i >= pages - 1 || Math.abs(i - scr.page) <= 2)
    .map((i, j, a) => (j && i - a[j - 1] > 1 ? '<span class="muted" style="padding:8px 4px">…</span>' : '') + `<button class="btn" data-p="${i}" aria-label="Trang ${i + 1}" aria-pressed="${i === scr.page}">${i + 1}</button>`).join('') : '';
  $$('#pg [data-p]').forEach(b => b.onclick = () => { scr.page = +b.dataset.p; renderScr(); tbl.scrollTop = 0; $('#chips').scrollIntoView({block: 'start'}); });
  rowLinks();
}
F.raw = v => new Intl.NumberFormat('vi-VN', {maximumFractionDigits: 4}).format(v);
const ariaSort = k => scr.sort[0] === k ? `aria-sort="${scr.sort[1] > 0 ? 'ascending' : 'descending'}"` : '';
const thBtn = k => `<button class="thb" data-k="${k}" ${C[k].g ? `data-gl="${C[k].g}"` : ''}>${C[k].h}${scr.sort[0] === k ? (scr.sort[1] > 0 ? ' ▴' : ' ▾') : ''}</button>`;
// Khi không còn mã nào: chỉ ra điều kiện mà bỏ đi sẽ được nhiều mã nhất.
function loosen() {
  let best = null; for (const k of Object.keys(scr.f)) { const f = {...scr.f}; delete f[k]; const n = filtered(f).length; if (!best || n > best[1]) best = [k, n]; }
  return best && best[1] ? `Bỏ điều kiện "${esc(FBY[best[0]].l)}" thì còn ${n0.format(best[1])} mã.` : 'Thử bỏ bớt vài điều kiện.';
}
function renderMinis(list) {
  const tbl = $('#tbl');
  tbl.innerHTML = `<div class="minis">${list.map(s => `<a class="mini" href="#ma-${esc(s.c)}"><div class="mh"><b>${esc(s.c)}</b><span class="num ${bc(s)}">${F.p(s.p)}</span><span class="num ${pc(s.pct)}">${F.pct(s.pct)}</span></div><div class="mn">${esc(s.n)}</div><canvas data-c="${esc(s.c)}" aria-label="Biểu đồ 3 tháng ${esc(s.c)}"></canvas></a>`).join('')}</div>`;
  const got = {}, draw = () => $$('.mini canvas', tbl).forEach(cv => { const h = got[cv.dataset.c[0]]; if (h) drawMini(cv, h[cv.dataset.c] || []); });
  for (const L of new Set(list.map(s => s.c[0]))) loadHist(L).then(h => { got[L] = h; if (alive(tbl)) draw(); }).catch(() => {});
  tbl._draw = draw; if (!tbl._ro) { tbl._ro = true; onResize(tbl, () => tbl._draw()); }
}
function drawMini(cv, rows) {
  const k = canvas2d(cv); if (!k) return; const {g, W, H} = k;
  const cl = rows.map(r => r[4]), s20 = VL.sma(cl, 20), st = Math.max(0, rows.length - 66), D = rows.slice(st), n = D.length;
  if (!n) { g.fillStyle = col('muted'); g.font = '12px "Be Vietnam Pro",sans-serif'; g.fillText('Chưa có dữ liệu', 6, 16); return; }
  let lo = Infinity, hi = -Infinity; D.forEach(r => { lo = Math.min(lo, r[3]); hi = Math.max(hi, r[2]); });
  const pad = (hi - lo) * .05 || 1; lo -= pad; hi += pad;
  const X = i => (i + .5) * W / n, Y = v => (hi - v) / (hi - lo) * H, cw = Math.max(1, W / n * .65), up = col('up'), dn = col('dn');
  D.forEach((r, i) => { g.strokeStyle = g.fillStyle = r[4] >= r[1] ? up : dn; g.beginPath(); g.moveTo(Math.round(X(i)) + .5, Y(r[2])); g.lineTo(Math.round(X(i)) + .5, Y(r[3])); g.stroke(); const a = Y(Math.max(r[1], r[4])); g.fillRect(X(i) - cw / 2, a, cw, Math.max(1, Y(Math.min(r[1], r[4])) - a)); });
  g.strokeStyle = '#e39b2d'; g.lineWidth = 1.2; g.beginPath(); let on = false;
  D.forEach((_, i) => { const v = s20[st + i]; if (v == null) return; on ? g.lineTo(X(i), Y(v)) : g.moveTo(X(i), Y(v)); on = true; }); g.stroke();
}
