// Hàm thuần dùng chung cho trình duyệt (window.VNLib) và Node (module.exports). Có test trong tests/lib.test.js.
(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory();
  else root.VNLib = factory();
})(typeof self !== 'undefined' ? self : this, function () {
  'use strict';
  function sma(xs, n) {
    const out = new Array(xs.length).fill(null); let sum = 0;
    for (let i = 0; i < xs.length; i++) { sum += xs[i]; if (i >= n) sum -= xs[i - n]; if (i >= n - 1) out[i] = sum / n; }
    return out;
  }
  function ema(xs, n) {
    const out = new Array(xs.length).fill(null), k = 2 / (n + 1);
    if (xs.length < n) return out;
    let e = 0; for (let i = 0; i < n; i++) e += xs[i]; e /= n; out[n - 1] = e;
    for (let i = n; i < xs.length; i++) { e += (xs[i] - e) * k; out[i] = e; }
    return out;
  }
  function rsi(xs, n = 14) {
    const out = new Array(xs.length).fill(null);
    if (xs.length <= n) return out;
    let g = 0, l = 0;
    for (let i = 1; i <= n; i++) { const d = xs[i] - xs[i - 1]; if (d > 0) g += d; else l -= d; }
    g /= n; l /= n;
    const val = () => l === 0 ? (g === 0 ? 50 : 100) : 100 - 100 / (1 + g / l);
    out[n] = val();
    for (let i = n + 1; i < xs.length; i++) {
      const d = xs[i] - xs[i - 1];
      g = (g * (n - 1) + Math.max(d, 0)) / n; l = (l * (n - 1) + Math.max(-d, 0)) / n; out[i] = val();
    }
    return out;
  }
  function macd(xs, fast = 12, slow = 26, sig = 9) {
    const a = ema(xs, fast), b = ema(xs, slow);
    const m = xs.map((_, i) => a[i] == null || b[i] == null ? null : a[i] - b[i]);
    const first = m.findIndex(v => v != null), signal = new Array(xs.length).fill(null);
    if (first >= 0) ema(m.slice(first), sig).forEach((v, i) => { signal[first + i] = v; });
    return {macd: m, signal, hist: m.map((v, i) => v == null || signal[i] == null ? null : v - signal[i])};
  }
  function bollinger(xs, n = 20, k = 2) {
    const mid = sma(xs, n), up = mid.slice(), lo = mid.slice();
    for (let i = n - 1; i < xs.length; i++) {
      let v = 0; for (let j = i - n + 1; j <= i; j++) v += (xs[j] - mid[i]) ** 2;
      const sd = Math.sqrt(v / n); up[i] = mid[i] + k * sd; lo[i] = mid[i] - k * sd;
    }
    return {mid, up, lo};
  }
  function periodKey(d, tf) {
    if (tf === 'M') return d.slice(0, 7);
    const t = Date.UTC(+d.slice(0, 4), +d.slice(5, 7) - 1, +d.slice(8, 10)), wd = (new Date(t).getUTCDay() + 6) % 7;
    return new Date(t - wd * 864e5).toISOString().slice(0, 10);
  }
  function resample(rows, tf) {
    if (tf !== 'W' && tf !== 'M') return rows;
    const out = []; let key = null, cur = null;
    for (const r of rows) {
      const k = periodKey(r[0], tf);
      if (k !== key) { key = k; cur = [r[0], r[1], r[2], r[3], r[4], r[5] || 0, r[6] || 0]; out.push(cur); continue; }
      cur[0] = r[0]; cur[2] = Math.max(cur[2], r[2]); cur[3] = Math.min(cur[3], r[3]); cur[4] = r[4];
      cur[5] += r[5] || 0; cur[6] += r[6] || 0;
    }
    return out;
  }
  return {sma, ema, rsi, macd, bollinger, resample};
});
