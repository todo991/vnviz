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
