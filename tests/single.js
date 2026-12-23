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
  check('trang FPT có báo cáo tài chính', !!(await p.$('.fin'))); check('trang FPT có tin tức', !!(await p.$('#newsb li'))); check('trang FPT có cổ đông lớn', (await p.textContent('#hold')).length > 50);
  check('không có lỗi JS', errs.length === 0); if (errs.length) console.log(errs);
  await b.close(); process.exit(ok ? 0 : 1);
})();
