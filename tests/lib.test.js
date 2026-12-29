const test = require('node:test');
const assert = require('node:assert/strict');
const L = require('../lib.js');
const close = (a, b, eps = 1e-9) => assert.ok(Math.abs(a - b) < eps, `${a} ≈ ${b}`);

test('sma: null trước đủ kỳ, trung bình trượt sau đó', () => {
  assert.deepEqual(L.sma([1, 2, 3, 4, 5], 3), [null, null, 2, 3, 4]);
});
test('ema: khởi tạo bằng SMA rồi làm mượt với k=2/(n+1)', () => {
  const e = L.ema([1, 2, 3, 4, 5], 3);
  assert.deepEqual(e.slice(0, 2), [null, null]);
  close(e[2], 2); close(e[3], 3); close(e[4], 4);
  const f = L.ema([2, 4, 6, 10], 2); // seed (2+4)/2=3, k=2/3
  close(f[2], 3 + (6 - 3) * 2 / 3); close(f[3], f[2] + (10 - f[2]) * 2 / 3);
});
test('rsi: chuỗi chỉ tăng cho 100, chỉ giảm cho 0', () => {
  const up = Array.from({length: 30}, (_, i) => 10 + i);
  const r = L.rsi(up, 14);
  assert.equal(r[13], null); assert.equal(r[14], 100); assert.equal(r[29], 100);
  assert.equal(L.rsi(up.slice().reverse(), 14)[29], 0);
});
test('macd: chuỗi hằng cho macd, signal, hist bằng 0', () => {
  const m = L.macd(Array(60).fill(5));
  close(m.macd[59], 0); close(m.signal[59], 0); close(m.hist[59], 0);
  assert.equal(m.macd[24], null); assert.notEqual(m.macd[25], null);
});
test('bollinger: chuỗi hằng có dải rộng 0; độ lệch chuẩn tổng thể', () => {
  const b = L.bollinger(Array(25).fill(7), 20, 2);
  close(b.up[24], 7); close(b.lo[24], 7); close(b.mid[24], 7);
  const c = L.bollinger([2, 4, 4, 4, 5, 5, 7, 9], 8, 2); // sd tổng thể = 2
  close(c.mid[7], 5); close(c.up[7], 9); close(c.lo[7], 1);
});
test('resample tuần: gộp OHLCV và khối ngoại theo tuần bắt đầu thứ Hai', () => {
  const rows = [
    ['2026-11-30', 10, 12, 9, 11, 100, 1], ['2026-12-01', 11, 13, 10, 12, 200, 2], ['2026-12-04', 12, 14, 8, 13, 300, -1],
    ['2026-12-07', 13, 15, 12, 14, 50, 5],
  ];
  assert.deepEqual(L.resample(rows, 'W'), [['2026-12-04', 10, 14, 8, 13, 600, 2], ['2026-12-07', 13, 15, 12, 14, 50, 5]]);
  assert.equal(L.resample(rows, 'D'), rows);
});
test('resample tháng', () => {
  const rows = [['2026-11-27', 1, 2, 1, 2, 10, 0], ['2026-12-01', 2, 3, 1, 3, 20, 0], ['2026-12-02', 3, 5, 2, 4, 30, 0]];
  assert.deepEqual(L.resample(rows, 'M'), [['2026-11-27', 1, 2, 1, 2, 10, 0], ['2026-12-02', 2, 5, 1, 4, 50, 0]]);
});

test('median: số lẻ, số chẵn, bỏ null, rỗng', () => {
  assert.equal(L.median([3, 1, 2]), 2);
  assert.equal(L.median([4, 1, 3, 2]), 2.5);
  assert.equal(L.median([null, 5, undefined]), 5);
  assert.equal(L.median([]), null);
});
test('sectorStats: hiệu suất theo vốn hoá, trung vị P/E dương, gom theo khoá', () => {
  const st = [
    {sec: 'A', mc: 300, pct: 1, perfW: 2, pe: 10, pb: 1, roe: 20},
    {sec: 'A', mc: 100, pct: -3, perfW: null, pe: -5, pb: 3, roe: -10},
    {sec: 'A', mc: 0, pct: 50, pe: 8, pb: 2, roe: 5},
    {sec: 'B', mc: 50, pct: 2, pe: 20, pb: 2, roe: 10},
  ];
  const r = L.sectorStats(st, 'sec');
  const a = r.find(x => x.name === 'A');
  assert.equal(a.n, 3); assert.equal(a.mc, 400);
  assert.equal(a.pct, 0);            // (300*1 + 100*-3) / 400; mc=0 bị bỏ khỏi bình quân
  assert.equal(a.perfW, 2);          // chỉ mã có giá trị
  assert.equal(a.pe, 9);             // trung vị P/E dương: 10, 8
  assert.equal(a.pb, 2); assert.equal(a.roe, 5); assert.equal(a.dy, null);
  assert.equal(r[0].name, 'A');      // sắp xếp theo vốn hoá giảm dần
});

test('quantile: nội suy tuyến tính, bỏ null', () => {
  assert.equal(L.quantile([1, 2, 3, 4, 5], 0), 1);
  assert.equal(L.quantile([5, 1, 3, 2, 4], 0.5), 3);
  assert.equal(L.quantile([1, 2, 3, 4], 0.5), 2.5);
  assert.equal(L.quantile([0, 10, null], 0.25), 2.5);
  assert.equal(L.quantile([], 0.5), null);
});

test('normalize: % thay đổi so với giá trị đầu tiên khác 0, giữ null', () => {
  assert.deepEqual(L.normalize([10, 11, null, 9]), [0, 10.000000000000009, null, -9.999999999999998]);
  assert.deepEqual(L.normalize([null, 0, 4, 5]), [null, null, 0, 25]);
  assert.deepEqual(L.normalize([]), []);
});

test('decodeFull giải mã lịch sử theo cột', () => {
  const e = {t0: '2016-02-26', dd: [0, 3, 1], o: [1000, 1010, 990], h: [1020, 1030, 1000], l: [990, 1000, 980], c: [1010, 1020, 985], v: [5, 6, 7], f: [2, 0, -3]};
  assert.deepStrictEqual(L.decodeFull(e), [
    ['2016-02-26', 10, 10.2, 9.9, 10.1, 5, 2e6],
    ['2016-02-29', 10.1, 10.3, 10, 10.2, 6, 0],
    ['2016-03-01', 9.9, 10, 9.8, 9.85, 7, -3e6]]);
  assert.deepStrictEqual(L.decodeFull({t0: null, dd: []}), []);
});
test('idxState: cùng phiên, chậm vài ngày, đã ngừng tính', () => {
  assert.equal(L.idxState('2026-12-28', '2026-12-28'), 'live');
  assert.equal(L.idxState(undefined, '2026-12-28'), 'live');           // dữ liệu cũ chưa có trường date
  assert.equal(L.idxState('2026-12-23', '2026-12-25'), 'stale');       // HNX-Index lúc tạm ngừng 24-25/12
  assert.equal(L.idxState('2026-12-23', '2027-01-05'), 'off');         // HNX-Index sau khi ngừng tính từ 28/12
});

test('extend: nối phiên mới, quy phần cũ về mức điều chỉnh mới', () => {
  const r = (d, p) => [d, p, p, p, p, 100, 0];
  const full = [r('2026-01-02', 10), r('2026-01-05', 12), r('2026-01-06', 14)];
  assert.deepEqual(L.extend(full, [r('2026-01-05', 12), r('2026-01-06', 14), r('2026-01-07', 15)]).map(x => x[4]), [10, 12, 14, 15]);
  // thưởng 1:1 ngày 07/01: phần cũ giảm một nửa, không gãy
  assert.deepEqual(L.extend(full, [r('2026-01-05', 6), r('2026-01-06', 7), r('2026-01-07', 7.5)]).map(x => x[4]), [5, 6, 7, 7.5]);
  assert.equal(L.extend(full, [r('2026-01-06', 14)]), full);          // đã mới nhất
  assert.equal(L.extend(full, [r('2026-02-02', 9)]), full);           // không có phiên trùng thì không nối bừa
  assert.deepEqual(L.extend([], [r('2026-01-07', 1)]).length, 1);
});
