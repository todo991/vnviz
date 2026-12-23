// Kiểm tra từng tính năng: [tên, trang mở đầu, async page => true | chuỗi lỗi, tuỳ chọn phiên trình duyệt]
const go = async (p, h) => { await p.evaluate(x => { location.hash = x; }, h); await p.waitForTimeout(400); };
const txt = (p, s) => p.textContent(s);
const count = async p => +(await txt(p, '#cnt')).split('/')[0].replace(/\D/g, '');
const codes = p => p.$$eval('#tbl tbody tr', a => a.map(r => r.dataset.c));
const setLS = (p, k, v) => p.evaluate(([k, v]) => localStorage.setItem(k, JSON.stringify(v)), [k, v]);
const ready = p => p.waitForFunction(() => /Lịch sử từ/.test((document.querySelector('#since') || {}).textContent || ''));
module.exports = [
  // ---- tổng quan
  ['Tổng quan: khối ngoại, tự doanh, hàng hoá, tin mới', 'tong-quan', async p => { await p.waitForSelector('#hn li'); const t = await txt(p, 'main'); return ['Khối ngoại mua ròng', 'Tự doanh bán ròng', 'Hàng hoá và tỷ giá', 'Trên SMA200'].every(x => t.includes(x)) && !(await p.$('footer')); }],
  ['Tổng quan: bấm tín hiệu mở bộ lọc đúng tín hiệu', 'tong-quan', async p => { const n = +(await txt(p, '.sigs button:not(:disabled) b')); await p.click('.sigs button:not(:disabled)'); await p.waitForSelector('#cnt'); return await count(p) === n; }],
  ['Tổng quan: "Xem tất cả" mở bộ lọc cùng thứ tự', 'tong-quan', async p => { const c = await p.$eval('.sig .panel tbody tr', r => r.dataset.c); await p.click('.sig .panel .more a'); await p.waitForSelector('#cnt'); return (await codes(p)).slice(0, 3).includes(c); }],
  // ---- bộ lọc
  ['Bộ lọc: khoảng tuỳ chỉnh lọc đúng số', 'bo-loc', async p => {
    await p.click('[data-fg="cb"]'); await p.selectOption('#f-pe', '*'); await p.fill('[data-lo="pe"]', '5'); await p.fill('[data-hi="pe"]', '7,5'); await p.press('[data-hi="pe"]', 'Tab');
    const want = await p.evaluate(() => M.stocks.filter(s => s.pe >= 5 && s.pe <= 7.5).length); return await count(p) === want && want > 10 && /pe=5/.test(p.url()); }],
  ['Bộ lọc: số kiểu Việt Nam 1.000 là một nghìn', 'bo-loc', async p => { await p.selectOption('#f-mc', '*'); await p.fill('[data-lo="mc"]', '1.000'); await p.press('[data-lo="mc"]', 'Tab'); const w = await p.evaluate(() => M.stocks.filter(s => s.mc >= 1000).length); return await count(p) === w; }],
  ['Bộ lọc: mở lại từ link chia sẻ', 'bo-loc?roe=15~&pe=0~10&tab=va&sort=-dy', async p => {
    const w = await p.evaluate(() => M.stocks.filter(s => s.roe >= 15 && s.pe > 0 && s.pe <= 10).length), d = await p.evaluate(() => [...document.querySelectorAll('#tbl tbody tr')].map(r => BY[r.dataset.c].dy));
    return await count(p) === w && d.every((v, i) => !i || v == null || v <= d[i - 1]) && (await p.getAttribute('[data-tab="va"]', 'aria-pressed')) === 'true'; }],
  ['Bộ lọc: link có khoá lạ không làm hỏng trang', 'bo-loc?abc=1&pe=xyz&tab=__proto__&sort=-foo&cols=x', async p => await count(p) > 1000],
  ['Bộ lọc: mẫu, thẻ điều kiện, lưu, tải lại, xoá', 'bo-loc', async p => {
    await p.click('[data-pre="0"]'); const n = await count(p); await p.fill('#svn', 'Của tôi'); await p.click('#svf button'); await p.click('#reset'); if (await count(p) <= n) return 'xoá tất cả';
    await p.reload(); await p.waitForSelector('[data-sv]'); await p.click('[data-sv]'); if (await count(p) !== n) return 'mở bộ lọc đã lưu';
    await p.click('[data-rm]'); if (await count(p) < n) return 'bỏ một điều kiện'; await p.click('[data-del]'); return !(await p.$('[data-sv]')); }],
  ['Bộ lọc: không có kết quả thì gợi ý bỏ điều kiện nào', 'bo-loc?pe=~0&roe=25~&mc=100000~', async p => await count(p) === 0 && /Bỏ điều kiện|Thử bỏ/.test(await txt(p, '#tbl'))],
  ['Bộ lọc: mọi nhóm cột đều vẽ được, cột tuỳ chọn thêm bớt được', 'bo-loc', async p => {
    for (const t of await p.$$eval('[data-tab]', a => a.map(b => b.dataset.tab))) { await p.click(`[data-tab="${t}"]`); if (t !== 'ch' && !(await codes(p)).length) return t; if (/undefined|NaN/.test(await txt(p, '#tbl'))) return t + ' undefined'; }
    await p.click('[data-tab="cu"]'); const a = await p.$$eval('#tbl th', x => x.length); await p.check('.cpick input[value="fs"]'); return await p.$$eval('#tbl th', x => x.length) === a + 1; }],
  ['Bộ lọc: lưới biểu đồ', 'bo-loc', async p => { await p.click('[data-tab="ch"]'); await p.waitForTimeout(1500); return await p.$$eval('.mini canvas', a => a.filter(c => c.width > 0).length) >= 10; }],
  ['Bộ lọc: CSV tải về đủ dòng', 'bo-loc?idx=VN30', async p => { const [d] = await Promise.all([p.waitForEvent('download'), p.click('#csv')]); const t = require('fs').readFileSync(await d.path(), 'utf8').trim().split('\n'); return t.length === 31 || `${t.length} dòng`; }],
  // ---- bản đồ, ngành
  ['Bản đồ: mọi thước đo vẽ được, bấm ngành để phóng to', 'ban-do', async p => {
    for (const v of await p.$$eval('#mm option', a => a.map(o => o.value))) await p.selectOption('#mm', v); await p.selectOption('#mm', 'pct');
    const q = await p.$eval('#hm,.fig canvas', c => { const r = c.getBoundingClientRect(), h = c._heads[0]; return [r.x + h[0] + 20, r.y + h[1] + 6]; }); await p.mouse.click(...q); return (await p.$eval('#ms', e => e.value)).length > 0; }],
  ['Bản đồ bong bóng: đổi trục, có tooltip', 'ban-do', async p => {
    await p.click('[data-mode="bub"]'); for (const v of await p.$$eval('#bx option', a => a.map(o => o.value))) await p.selectOption('#bx', v); await p.selectOption('#bx', 'pb'); await p.waitForTimeout(200);
    const r = await (await p.$('#bub')).boundingBox(); for (let i = 0; i < 120; i++) { await p.mouse.move(r.x + r.width * (.1 + .8 * (i % 12) / 12), r.y + r.height * (.1 + .08 * Math.floor(i / 12))); if (await p.$eval('#tip', e => !e.hidden)) return true; } return false; }],
  ['Ngành: cấp 3 nhiều dòng hơn, bấm ngành mở bộ lọc', 'nganh', async p => { const a = await p.$$eval('#gt tbody tr', r => r.length); await p.click('[data-lv="ind"]'); const b = await p.$$eval('#gt tbody tr', r => r.length); await p.click('[data-lv="sec"]'); await p.click('#gt tbody tr:first-child td:nth-child(2)'); await p.waitForSelector('#f-sec'); return a >= 15 && b > a && (await p.$eval('#f-sec', e => e.value)).length > 0; }],
  // ---- trang mã
  ['Trang mã: biểu đồ đủ chỉ báo, khung thời gian, lịch sử từ ngày niêm yết', 'ma-FPT', async p => {
    await ready(p); if (!/13\/12\/2006/.test(await txt(p, '#since'))) return 'thiếu lịch sử từ 2006'; await p.click('.dd summary');
    for (const k of ['bb', 'rsi', 'macd', 's200', 'log', 'cmp']) await p.check(`[data-ind="${k}"]`); if (!/VN-Index/.test(await txt(p, '#lg'))) return 'so sánh'; await p.uncheck('[data-ind="cmp"]');
    await p.mouse.click(5, 500); for (const t of ['W', 'M', 'D']) await p.click(`[data-tf="${t}"]`); await p.click('[data-r="99999"]'); return /RSI/.test(await txt(p, '#ohlc')) && !(await p.$('.dd[open]')); }],
  ['Trang mã: kéo biểu đồ về quá khứ, phóng to bằng nút và phím', 'ma-FPT', async p => {
    await ready(p); await p.waitForTimeout(300); const r = await (await p.$('#ch')).boundingBox(), y = r.y + 120, d0 = (await txt(p, '#ohlc')).slice(0, 10);
    await p.mouse.move(r.x + 300, y); await p.mouse.down(); await p.mouse.move(r.x + 800, y, {steps: 6}); await p.mouse.up(); await p.mouse.move(5, 5); await p.waitForTimeout(100);
    const d1 = (await txt(p, '#ohlc')).slice(0, 10); if (d1 === d0) return 'không kéo được'; await p.click('#zi'); await p.focus('#ch'); await p.keyboard.press('End'); await p.waitForTimeout(100); return (await txt(p, '#ohlc')).slice(0, 10) === d0; }],
  ['Trang mã: lưu ảnh biểu đồ', 'ma-FPT', async p => { await ready(p); const [d] = await Promise.all([p.waitForEvent('download'), p.click('#png')]); return require('fs').statSync(await d.path()).size > 20000; }],
  ['Trang mã: báo cáo tài chính quý và năm, khớp nhau', 'ma-HPG', async p => {
    await p.waitForSelector('.fin'); const q = await p.$$eval('.fin th', a => a.map(x => x.textContent)); await p.click('[data-fin="y"]'); const y = await p.$$eval('.fin th', a => a.map(x => x.textContent));
    if (!/^Q\d\/\d\d$/.test(q[1]) || !/^20\d\d$/.test(y[1])) return q[1] + ' ' + y[1];
    return p.evaluate(async () => { const f = await loadFin('HPG'), Y = f.y[f.y.length - 1], s = f.q.reduce((t, k, i) => t + (k.startsWith(Y) ? f.Q.rev[i] : 0), 0); return Math.abs(s / f.Y.rev[f.y.length - 1] - 1) < .03; }); }],
  ['Trang mã: ngân hàng, chứng khoán, bảo hiểm có mẫu báo cáo riêng', 'ma-VCB', async p => { await p.waitForSelector('.fin'); if (!/Thu nhập lãi thuần/.test(await txt(p, '.fin'))) return 'VCB'; await go(p, 'ma-SSI'); await p.waitForSelector('.fin'); if (!/cho vay ký quỹ/.test(await txt(p, '.fin'))) return 'SSI'; await go(p, 'ma-BVH'); await p.waitForSelector('.fin'); return /bảo hiểm/.test(await txt(p, '.fin')); }],
  ['Trang mã: tên công ty, định giá, cổ tức, tin tức, cổ đông, giới thiệu', 'ma-FPT', async p => {
    await p.waitForSelector('#newsb li'); await p.waitForSelector('#hold td'); await p.waitForSelector('#v1'); const t = await txt(p, 'main');
    for (const x of ['Công ty Cổ phần FPT', 'trung vị 5 năm', 'Cổ tức tiền mặt', 'Trương Gia Bình', 'Trang web', 'Biên ròng']) if (!t.includes(x)) return 'thiếu ' + x; return true; }],
  ['Mọi mã đều mở được trang chi tiết (mẫu 60 mã)', 'ma-VIC', async p => p.evaluate(async () => { const bad = []; const step = Math.floor(M.stocks.length / 60); for (let i = 0; i < M.stocks.length; i += step) { const c = M.stocks[i].c; location.hash = 'ma-' + c; await new Promise(r => setTimeout(r, 60)); if (!document.querySelector('.qhead') || /undefined|NaN/.test(document.querySelector('main').innerText)) bad.push(c); } return bad.length ? bad.join() : true; })],
  ['Chuyển nhanh giữa hai mã không lẫn dữ liệu mã trước', 'tong-quan', async p => {
    await p.route(/data\/(holders|fin|info|tin)\/F\.json/, async r => { await new Promise(f => setTimeout(f, 1500)); r.continue(); }); await go(p, 'ma-FPT'); await go(p, 'ma-HPG'); await p.waitForTimeout(2200); const t = await txt(p, 'main'); return !t.includes('Trương Gia Bình') && t.includes('Trần Đình Long'); }],
  ['Lỗi mạng: hiện nút Thử lại và tải lại được', 'tong-quan', async p => {
    let n = 0; await p.route(/data\/fin\/F\.json/, r => n++ ? r.continue() : r.abort()); await go(p, 'ma-FPT'); await p.waitForSelector('#finb .empty button'); await p.click('#finb .empty button'); await p.waitForSelector('.fin'); return true; }],
  // ---- chỉ số, dòng tiền, tin tức, lịch
  ['Trang chỉ số: hiệu suất và mã ảnh hưởng', 'chi-so-VN30', async p => { await ready(p); return /%/.test(await txt(p, '#ip')) && await p.$$eval('#imp .srow', a => a.length) > 5; }],
  ['Dòng tiền: đổi nhà đầu tư, kỳ, số phiên', 'dong-tien', async p => { await p.waitForFunction(() => /ròng/.test(document.querySelector('#flead').textContent)); const a = await txt(p, '#flead'); await p.click('[data-fn="120"]'); await p.click('[data-who="t"]'); await p.click('[data-fp="20"]'); return a !== await txt(p, '#flead') && /Tự doanh mua ròng/.test(await txt(p, '#ft')) && await p.$$eval('#ft tbody tr', x => x.length) > 10; }],
  ['Tin tức: lọc loại, tìm theo mã, link mở tab mới', 'tin-tuc', async p => { await p.waitForSelector('#nl li'); await p.click('[data-nt="nb"]'); if (!(await p.$$eval('#nl .kd', a => a.every(x => /Nội bộ/.test(x.textContent))))) return 'loại'; await p.click('[data-nt="all"]'); await p.fill('#nq', 'vcb'); await p.waitForTimeout(100); const bad = await p.$$eval('#nl li', a => a.filter(x => !/VCB/.test(x.textContent)).length); return !bad && await p.$eval('#nl .nt > a', a => a.target === '_blank' && /^https?:/.test(a.href)); }],
  ['Giao dịch nội bộ: lọc mua bán', 'noi-bo', async p => { await p.waitForSelector('#nl tbody tr'); await p.click('[data-it="buy"]'); return await p.$$eval('#nl tbody tr', a => a.length > 3 && a.every(r => /mua|Không giao dịch/.test(r.textContent))); }],
  ['Lịch: mặc định chỉ sự kiện sắp tới, lọc loại', 'lich', async p => { await p.waitForSelector('.evday,.empty'); if (await p.$('.evday.past')) return 'còn sự kiện cũ'; await p.click('#ep'); await p.selectOption('#et', 'DIVIDEND'); const l = await p.$$eval('.evrow .evl', a => [...new Set(a.map(x => x.textContent))]); return l.length === 1 && l[0] === 'Cổ tức tiền mặt'; }],
  // ---- theo dõi, danh mục
  ['Theo dõi: gắn sao ở trang mã và bộ lọc, so sánh', 'ma-FPT', async p => { await p.click('#star'); await go(p, 'bo-loc'); await p.click('#tbl tr[data-c="VIC"] .star'); await go(p, 'theo-doi'); await p.click('[data-wr="1250"]'); const r = await p.$$eval('#wt tbody tr', a => a.map(x => x.dataset.c).join()); return r === 'FPT,VIC' && /EV\/EBITDA/.test(await txt(p, '#cmpm')) && await p.$eval('#cmpc', c => c.width > 0); }],
  ['Theo dõi: nút so sánh cùng ngành ở trang mã', 'ma-FPT', async p => { await p.click('#cmpb'); await p.waitForSelector('#cmpm th'); return await p.$$eval('#cmpm th', a => a.length) >= 4; }],
  ['Danh mục: thêm, cộng dồn, sửa, xoá, hoàn tác', 'danh-muc', async p => {
    const add = async (c, q, b) => { await p.fill('#pc', c); await p.fill('#pq', q); await p.fill('#pb', b); await p.click('#pfa button'); await p.waitForTimeout(50); }, get = () => p.evaluate(() => JSON.parse(localStorage.getItem('vnviz-pf') || '[]'));
    await add('fpt', '1.000', '40'); await add('FPT', '1000', '50,5'); let a = await get(); if (a.length !== 1 || a[0].q !== 2000 || a[0].b !== 45.25) return JSON.stringify(a);
    await add('XXXX', '1', '1'); if (!/Không có mã/.test(await txt(p, '#pmsg'))) return 'mã sai'; await add('FPT', '100', '95000'); if (!/nghìn đồng/.test(await txt(p, '#pmsg'))) return 'nhầm đơn vị';
    await p.click('[data-ed="FPT"]'); await p.fill('#pq', '300'); await p.click('#pfa button'); a = await get(); if (a[0].q !== 300) return 'sửa';
    const v = await p.evaluate(() => Math.round(BY.FPT.p * 300 * 1000)); if (!(await txt(p, '.stat')).includes(new Intl.NumberFormat('vi-VN').format(v))) return 'tổng giá trị';
    await p.click('[data-rmp]'); if ((await get()).length) return 'xoá'; await p.click('#undo'); return (await get()).length === 1; }],
  ['Danh mục: nhập từ bảng tính, báo dòng lỗi', 'danh-muc', async p => { await p.click('#pimp'); await p.fill('#pit', 'FPT\t1.000\t92,5\nHPG; 500; 20\nsai dòng'); await p.click('#pif button'); return await p.$$eval('table tbody tr[data-c]', a => a.length) === 2 && /bỏ qua 1/.test(await txt(p, '#pmsg')); }],
  // ---- khung trang
  ['Tìm kiếm: theo mã, theo tên không dấu, bằng phím', 'tong-quan', async p => { await p.keyboard.press('/'); await p.keyboard.type('hoa phat'); if (!/HPG/.test(await txt(p, '#sugg'))) return 'tên không dấu'; await p.fill('#q', 'vnm'); await p.keyboard.press('Enter'); await p.waitForTimeout(200); return /VNM/.test(await txt(p, 'h1')); }],
  ['Nền sáng tối: đổi và nhớ sau khi tải lại', 'tong-quan', async p => { const bg = () => p.evaluate(() => getComputedStyle(document.body).backgroundColor); const a = await bg(); await p.click('#theme'); const b = await bg(); await p.reload(); await p.waitForSelector('h1'); return a !== b && await bg() === b; }],
  ['Nút Quay lại về đúng vị trí đang đọc', 'tong-quan', async p => { await p.waitForLoadState('networkidle'); await p.evaluate(() => scrollTo(0, 1500)); await p.waitForTimeout(150); await go(p, 'ma-FPT'); if (await p.evaluate(() => scrollY) > 5) return 'trang mới không ở đầu'; await p.goBack(); await p.waitForTimeout(900); const y = await p.evaluate(() => scrollY); return Math.abs(y - 1500) < 60 || `y=${y}`; }],
  ['Dữ liệu trình duyệt bị hỏng vẫn chạy', 'tong-quan', async p => { for (const [k, v] of [['vnviz-watch', {a: 1}], ['vnviz-pf', 'x'], ['vnviz-scr2', {f: {pe: 5}, tab: 'zz', sort: ['q', 1]}], ['vnviz-map', {m: 'zzz', u: 'q'}], ['vnviz-chart2', {tf: 'Q', range: 'a', ind: null}], ['vnviz-wst', {sel: 5}]]) await setLS(p, k, v); await p.reload(); await p.waitForSelector('h1'); for (const h of ['bo-loc', 'ban-do', 'theo-doi', 'danh-muc', 'ma-FPT']) { await go(p, h); if (/gặp lỗi/.test(await txt(p, 'main'))) return h; } return true; }],
  ['Cảm ứng: chạm bản đồ lần đầu xem, lần hai mở', 'ban-do', async p => { await p.waitForTimeout(300); const q = await p.$eval('.fig canvas', c => { const r = c.getBoundingClientRect(), h = c._hits[0]; return [r.x + h[0] + h[2] / 2, r.y + h[1] + h[3] / 2]; }); await p.touchscreen.tap(...q); await p.waitForTimeout(150); if (!/ban-do/.test(p.url()) || await p.$eval('#tip', e => e.hidden)) return 'lần một'; await p.touchscreen.tap(...q); await p.waitForTimeout(300); return /#ma-/.test(p.url()); }, {viewport: {width: 400, height: 850}, hasTouch: true}],
];
