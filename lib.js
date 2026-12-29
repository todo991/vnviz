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
  function median(arr) {
    const a = arr.filter(v => v != null && isFinite(v)).sort((x, y) => x - y);
    if (!a.length) return null;
    const m = a.length >> 1; return a.length % 2 ? a[m] : (a[m - 1] + a[m]) / 2;
  }
  const PERF = ['pct', 'perfW', 'perfM', 'perfQ', 'perfH', 'perfYTD', 'perfY'];
  function sectorStats(stocks, key) {
    const g = new Map();
    for (const s of stocks) { const k = s[key] || 'Khác'; if (!g.has(k)) g.set(k, []); g.get(k).push(s); }
    return [...g].map(([name, a]) => {
      const r = {name, n: a.length, mc: a.reduce((t, s) => t + (s.mc > 0 ? s.mc : 0), 0)};
      for (const f of PERF) {
        let w = 0, v = 0; for (const s of a) if (s.mc > 0 && s[f] != null) { w += s.mc; v += s.mc * s[f]; }
        r[f] = w ? v / w : null;
      }
      r.pe = median(a.map(s => s.pe > 0 ? s.pe : null)); r.pb = median(a.map(s => s.pb > 0 ? s.pb : null));
      r.roe = median(a.map(s => s.roe)); r.dy = median(a.map(s => s.dy)); r.niG = median(a.map(s => s.niG)); r.fnet = a.reduce((t, s) => t + (s.fnet || 0), 0);
      return r;
    }).sort((x, y) => y.mc - x.mc);
  }
  function quantile(arr, q) {
    const a = arr.filter(v => v != null && isFinite(v)).sort((x, y) => x - y);
    if (!a.length) return null;
    const pos = (a.length - 1) * q, lo = Math.floor(pos), hi = Math.ceil(pos);
    return a[lo] + (a[hi] - a[lo]) * (pos - lo);
  }
  function normalize(xs) {
    const b = xs.findIndex(v => v != null && v !== 0);
    return xs.map((v, i) => b < 0 || i < b || v == null ? null : (v / xs[b] - 1) * 100);
  }
  // Lịch sử dài hạn theo cột (xem history.py) -> [[d,o,h,l,c,v,fnet], ...]
  function decodeFull(e) {
    const out = []; if (!e || !e.t0) return out;
    const q = e.q || 100; let t = Date.parse(e.t0 + 'T00:00:00Z');
    for (let i = 0; i < e.dd.length; i++) {
      t += e.dd[i] * 864e5;
      out.push([new Date(t).toISOString().slice(0, 10), e.o[i] / q, e.h[i] / q, e.l[i] / q, e.c[i] / q, e.v[i], e.f[i] * 1e6]);
    }
    return out;
  }
  // Lịch sử dài cũ hơn lịch sử 1 năm (ví dụ bản lưu chưa đăng lại): nối các phiên mới vào.
  // Mã có cổ tức/chia tách ở giữa thì quy phần cũ về mức giá điều chỉnh mới. Cả hai: [[d,o,h,l,c,v,fnet], ...] tăng dần.
  function extend(full, recent) {
    if (!recent.length) return full;
    if (!full.length) return recent;
    if (full[full.length - 1][0] >= recent[recent.length - 1][0]) return full;
    const old = new Map(full.map(r => [r[0], r[4]])), both = recent.filter(r => old.get(r[0]) > 0 && r[4] > 0).slice(0, 20);
    if (!both.length) return full;
    let k = median(both.map(r => r[4] / old.get(r[0]))); if (Math.abs(k - 1) < .003) k = 1;
    return full.filter(r => r[0] < recent[0][0]).map(r => [r[0], r[1] * k, r[2] * k, r[3] * k, r[4] * k, r[5], r[6]]).concat(recent);
  }
  // Trạng thái số liệu một chỉ số so với phiên mới nhất của thị trường.
  // 'live': cùng phiên; 'stale': chậm 1-10 ngày (ví dụ HNX-Index khi cổ phiếu tạm ngừng 24-25/12/2026);
  // 'off': chậm hơn 10 ngày, chỉ số đã ngừng tính (HNX-Index, HNX30 từ 28/12/2026). Không có ngày thì coi là 'live'.
  function idxState(date, asOf, maxDays = 10) {
    if (!date || !asOf || date >= asOf) return 'live';
    const gap = (Date.parse(asOf + 'T00:00:00Z') - Date.parse(date + 'T00:00:00Z')) / 864e5;
    return gap > maxDays ? 'off' : 'stale';
  }
  return {sma, ema, rsi, macd, bollinger, resample, median, sectorStats, quantile, normalize, decodeFull, extend, idxState};
});
