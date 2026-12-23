// Smoke test: mỗi kiểm tra chạy trong một phiên trình duyệt riêng, nhiều phiên song song.
// Hỏng nếu thiếu nội dung, có lỗi JS/console, hoặc trang tràn ngang ở màn hình 400px.
const {chromium} = require('playwright');
const BASE = process.argv[2] || 'http://localhost:8799', JOBS = 4;
const VIEWS = {
  'tong-quan': /VN-Index/, 'bo-loc': /Bộ lọc/, 'ban-do': /Bản đồ/, nganh: /Nhóm ngành/, 'dong-tien': /Dòng tiền/, 'tin-tuc': /Tin tức/, 'noi-bo': /Giao dịch nội bộ/,
  lich: /Lịch sự kiện/, 'theo-doi': /theo dõi/, 'danh-muc': /Danh mục/, 'ma-FPT': /FPT/, 'ma-VCB': /VCB/, 'chi-so-VNINDEX': /VN-Index/, 'ma-KHONGCO': /Không tìm thấy/,
};
const extra = require('./smoke-extra.js');
(async () => {
  const b = await chromium.launch(); let fail = 0;
  const check = (ok, msg) => { console.log((ok ? 'ok   ' : 'FAIL ') + msg); if (!ok) fail++; };
  const run = async (name, hash, fn, opt = {}) => {
    const ctx = await b.newContext({viewport: {width: 1280, height: 900}, permissions: ['clipboard-read', 'clipboard-write'], ...opt}), p = await ctx.newPage(), errs = [];
    p.setDefaultTimeout(12000);
    p.on('pageerror', e => errs.push(e.message));
    p.on('console', m => { if (m.type() === 'error' && !/fonts\.g|net::ERR_/.test(m.text() + (m.location().url || ''))) errs.push(m.text()); });
    let ok = false, msg = '';
    try { await p.goto(`${BASE}/#${hash}`); await p.waitForSelector('h1'); ok = await fn(p); if (typeof ok === 'string') { msg = ok; ok = false; } } catch (e) { msg = e.message.split('\n')[0]; }
    if (errs.length) { ok = false; msg += ' lỗi JS: ' + errs.slice(0, 2).join(' | '); }
    check(ok, name + (msg ? ` (${msg})` : '')); await ctx.close();
  };
  const jobs = [];
  for (const [h, re] of Object.entries(VIEWS)) {
    jobs.push(() => run(`#${h} mở được`, h, async p => { await p.waitForLoadState('networkidle'); return re.test(await p.textContent('h1')) && !/Đang tải|undefined|NaN/.test(await p.innerText('main')); }));
    jobs.push(() => run(`#${h} không tràn ngang ở 400px`, h, async p => { await p.waitForLoadState('networkidle'); const w = await p.evaluate(() => document.documentElement.scrollWidth); return w <= 400 || `scrollWidth ${w}`; }, {viewport: {width: 400, height: 850}, hasTouch: true}));
  }
  for (const [name, hash, fn, opt] of extra) jobs.push(() => run(name, hash, fn, opt));
  await Promise.all(Array.from({length: JOBS}, async () => { while (jobs.length) await jobs.shift()(); }));
  await b.close();
  console.log(fail ? `smoke: ${fail} FAIL` : 'smoke: all ok');
  process.exit(fail ? 1 : 0);
})();
