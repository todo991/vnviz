// Smoke test: mở từng màn hình, lỗi nếu có lỗi JS/console hoặc thiếu nội dung chính.
const {chromium} = require('playwright');
const BASE = process.argv[2] || 'http://localhost:8799';
const VIEWS = [
  ['tong-quan', 'h1', /VN-Index/],
  ['bo-loc', 'h1', /Bộ lọc/],
  ['ban-do', 'h1', /Bản đồ/],
  ['ma-FPT', 'h1', /FPT/],
];
const extra = require('./smoke-extra.js');
(async () => {
  const b = await chromium.launch();
  const p = await b.newPage({viewport: {width: 1280, height: 900}});
  const errs = [];
  p.on('pageerror', e => errs.push('pageerror: ' + e.message));
  p.on('console', m => { if (m.type() === 'error') errs.push('console: ' + m.text()); });
  let fail = 0;
  const check = (ok, msg) => { console.log((ok ? 'ok   ' : 'FAIL ') + msg); if (!ok) fail++; };
  await p.goto(BASE + '/#tong-quan'); await p.waitForSelector('h1', {timeout: 15000});
  for (const [h, sel, re] of VIEWS) {
    await p.evaluate(x => { location.hash = x; }, h); await p.waitForTimeout(700);
    const t = await p.textContent(sel).catch(() => '');
    check(re.test(t || ''), `#${h} ${sel} ~ ${re}`);
  }
  for (const [name, fn] of extra) {
    let ok = false, msg = '';
    try { ok = await fn(p, BASE); } catch (e) { msg = ' (' + e.message.split('\n')[0] + ')'; }
    check(ok, name + msg);
  }
  await p.setViewportSize({width: 400, height: 850});
  for (const h of ['tong-quan', 'bo-loc', 'ban-do', 'ma-FPT', ...extra.views || []]) {
    await p.evaluate(x => { location.hash = x; }, h); await p.waitForTimeout(500);
    const w = await p.evaluate(() => document.documentElement.scrollWidth);
    check(w <= 400, `#${h} không tràn ngang ở 400px (scrollWidth ${w})`);
  }
  check(errs.length === 0, 'không có lỗi JS' + (errs.length ? ': ' + errs.slice(0, 3).join(' | ') : ''));
  await b.close();
  console.log(fail ? `smoke: ${fail} FAIL` : 'smoke: all ok');
  process.exit(fail ? 1 : 0);
})();
