// Mở file dashboard đơn lẻ qua file:// và kiểm tra mọi trang chạy được, không lỗi JS.
const {chromium} = require('playwright');
const path = require('path');
(async () => {
  const f = 'file://' + path.resolve(__dirname, '../dist/vnviz-dashboard.html');
  const b = await chromium.launch(); const p = await b.newPage({viewport: {width: 1280, height: 900}});
  const errs = []; p.on('pageerror', e => errs.push(e.message));
  let ok = true;
  const check = (name, cond) => { console.log((cond ? 'ok   ' : 'FAIL ') + name); ok = ok && cond; };
  await p.goto(f + '#tong-quan'); await p.waitForSelector('#loading', {state: 'detached', timeout: 20000});
  check('trang chủ có bảng khối ngoại', (await p.textContent('main')).includes('Khối ngoại mua ròng'));
  check('không còn chú thích nguồn dữ liệu ở cuối trang', !(await p.$('footer')));
  for (const h of ['bo-loc', 'ban-do', 'nganh', 'dong-tien', 'tin-tuc', 'noi-bo', 'lich', 'theo-doi', 'danh-muc', 'chi-so-VNINDEX']) { await p.evaluate(x => { location.hash = x; }, h); await p.waitForTimeout(600); check('#' + h + ' hiển thị', (await p.textContent('main')).trim().length > 40); }
  await p.evaluate(() => { location.hash = 'ma-FPT'; }); await p.waitForTimeout(2000);
  check('trang FPT có biểu đồ giá', !/Đang tải|Không tải được/.test(await p.textContent('#ohlc')) && (await p.textContent('#ohlc')).length > 10);
  check('biểu đồ FPT có đủ lịch sử từ ngày niêm yết 2006', /13\/12\/2006/.test(await p.textContent('#since')));
  // giải nén trong trình duyệt phải khớp từng số với file gốc
  const fs = require('fs'), dir = path.resolve(__dirname, '../data/full'); let rows = 0, diff = [];
  for (const k of ['FP', 'HP', 'VI', 'RE', 'A3', 'YT']) { const g = JSON.parse(fs.readFileSync(`${dir}/${k}.json`, 'utf8')); const h = await p.evaluate(u => fetch(u).then(r => r.json()), `data/full/${k}.json`);
    for (const c in g) { rows += g[c].c.length; for (const s of ['t0', 'q', 'dd', 'o', 'h', 'l', 'c', 'v', 'f']) if (JSON.stringify(g[c][s]) !== JSON.stringify(h[c] && h[c][s])) diff.push(c + '.' + s); } }
  check(`lịch sử nhúng khớp file gốc (${rows} phiên)`, rows > 1000 && !diff.length); if (diff.length) console.log(diff.slice(0, 5));
  check('trang FPT có báo cáo tài chính', !!(await p.$('.fin'))); check('trang FPT có tin tức', !!(await p.$('#newsb li'))); check('trang FPT có cổ đông lớn', (await p.textContent('#hold')).length > 50);
  check('không có lỗi JS', errs.length === 0); if (errs.length) console.log(errs);
  await b.close(); process.exit(ok ? 0 : 1);
})();
