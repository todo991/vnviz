// Kiểm tra bổ sung theo từng tính năng: [tên, async (page, base) => boolean]
const go = async (p, h) => { await p.evaluate(x => { location.hash = x; }, h); await p.waitForTimeout(700); };
const checks = [
  ['T1 trang chủ có bảng khối ngoại mua/bán ròng', async p => { await go(p, 'tong-quan'); const t = await p.textContent('main'); return t.includes('Khối ngoại mua ròng') && t.includes('Khối ngoại bán ròng'); }],
  ['T1 bộ lọc có nhóm cột và bộ lọc khối ngoại', async p => { await go(p, 'bo-loc'); await p.click('[data-tab="fr"]'); await p.waitForTimeout(300); return (await p.textContent('#tbl')).includes('NN ròng') && !!(await p.$('#f-fn')); }],
  ['T1 bản đồ tô màu theo khối ngoại', async p => { await go(p, 'ban-do'); await p.selectOption('#mm', 'fnetMc'); await p.waitForTimeout(300); return true; }],
  ['T1 trang mã có biểu đồ khối ngoại', async p => { await go(p, 'ma-FPT'); await p.waitForTimeout(800); return !!(await p.$('#fch')) && (await p.textContent('main')).includes('Room ngoại còn lại'); }],
  ['T3 biểu đồ: khung tuần/tháng, BB, RSI, MACD, so sánh VN-Index', async p => {
    await go(p, 'ma-FPT'); await p.waitForTimeout(800);
    for (const sel of ['[data-tf="W"]', '[data-ind="bb"]', '[data-ind="rsi"]', '[data-ind="macd"]', '[data-ind="cmp"]', '[data-tf="M"]', '[data-tf="D"]']) { await p.click(sel); await p.waitForTimeout(150); }
    const box = await p.$eval('#ch', c => { const r = c.getBoundingClientRect(); return [r.x, r.y, r.width, r.height]; });
    await p.mouse.move(box[0] + box[2] / 2, box[1] + box[3] / 3); await p.waitForTimeout(150);
    const on = await p.$$eval('[data-ind][aria-pressed="true"]', a => a.map(b => b.dataset.ind).sort().join());
    for (const sel of ['[data-ind="bb"]', '[data-ind="rsi"]', '[data-ind="macd"]', '[data-ind="cmp"]']) await p.click(sel);
    return on.includes('bb') && on.includes('cmp') && on.includes('macd') && on.includes('rsi') && /VN-Index/.test(await p.textContent('#ohlc').catch(() => '') + await p.textContent('.chartbar'));
  }],
  ['T2 tab Ngành: bảng ngành, cấp 3 nhiều dòng hơn, bấm ngành mở bộ lọc', async p => {
    await go(p, 'nganh');
    const h = await p.textContent('h1'); const n2 = await p.$$eval('#gt tbody tr', r => r.length);
    await p.click('[data-lv="ind"]'); await p.waitForTimeout(200); const n3 = await p.$$eval('#gt tbody tr', r => r.length);
    await p.click('[data-per="perfY"]'); await p.waitForTimeout(200);
    await p.click('[data-lv="sec"]'); await p.waitForTimeout(200);
    await p.click('#gt tbody tr:first-child'); await p.waitForTimeout(500);
    const sel = await p.$eval('#f-sec', e => e.value).catch(() => '');
    await p.click('#reset');
    return /Nhóm ngành/.test(h) && n2 >= 15 && n3 > n2 && sel.length > 0;
  }],
  ['T4 bộ lọc dạng lưới biểu đồ', async p => {
    await go(p, 'bo-loc'); await p.click('[data-tab="ch"]'); await p.waitForTimeout(1500);
    const n = await p.$$eval('.minis .mini canvas', a => a.filter(c => c.width > 0).length);
    const t = await p.textContent('.minis .mini');
    await p.click('[data-tab="ov"]');
    return n >= 10 && /VIC/.test(t);
  }],
  ['T5 tín hiệu: trang chủ liệt kê, bấm mở bộ lọc theo tín hiệu', async p => {
    await go(p, 'tong-quan');
    const n = await p.$$eval('.sigs button', a => a.length);
    await p.click('.sigs button'); await p.waitForTimeout(600);
    const v = await p.$eval('#f-sig', e => e.value).catch(() => '');
    const cnt = await p.textContent('#cnt');
    await p.click('#reset');
    return n >= 5 && v.length > 0 && !/^0 /.test(cnt);
  }],
  ['T6 bản đồ bong bóng: đổi trục, rê chuột có tooltip', async p => {
    await go(p, 'ban-do'); await p.click('[data-mode="bub"]'); await p.waitForTimeout(400);
    await p.selectOption('#bx', 'pb'); await p.selectOption('#by', 'perfY'); await p.waitForTimeout(300);
    const cv = await p.$('#bub'); const r = await cv.boundingBox();
    let tip = false;
    for (let i = 0; i < 40 && !tip; i++) { await p.mouse.move(r.x + r.width * (0.2 + 0.6 * Math.random()), r.y + r.height * (0.2 + 0.6 * Math.random())); await p.waitForTimeout(40); tip = await p.$eval('#tip', e => !e.hidden); }
    await p.click('[data-mode="tree"]');
    return tip;
  }],
  ['T7 lịch sự kiện: nhóm theo ngày, lọc loại, trang mã hiện sự kiện', async p => {
    await go(p, 'lich'); await p.waitForTimeout(500);
    const h = await p.textContent('h1'); const days = await p.$$eval('.evday', a => a.length);
    await p.selectOption('#et', 'DIVIDEND'); await p.waitForTimeout(200);
    const labels = await p.$$eval('.evrow .evl', a => [...new Set(a.map(x => x.textContent))]);
    const code = await p.textContent('.evrow .code a');
    await p.selectOption('#et', '');
    await go(p, 'ma-' + code.trim()); await p.waitForTimeout(800);
    const q = await p.textContent('main');
    return /Lịch sự kiện/.test(h) && days >= 3 && labels.length === 1 && labels[0] === 'Cổ tức tiền mặt' && q.includes('Sự kiện quyền');
  }],
  ['T8 trang mã có bảng cổ đông lớn', async p => {
    await go(p, 'ma-FPT'); await p.waitForTimeout(1000);
    const t = await p.textContent('#hold').catch(() => '');
    return t.includes('Cổ đông lớn và ban lãnh đạo') && t.includes('Trương Gia Bình');
  }],
  ['T9 theo dõi: gắn sao trang mã và bộ lọc, so sánh, lọc lịch theo danh mục', async p => {
    await p.evaluate(() => localStorage.removeItem('vnviz-watch'));
    await go(p, 'ma-FPT'); await p.click('#star'); await p.waitForTimeout(150);
    const pressed = await p.$eval('#star', b => b.getAttribute('aria-pressed'));
    await go(p, 'bo-loc'); await p.click('#tbl tbody tr[data-c="VIC"] .star'); await p.waitForTimeout(150);
    await go(p, 'theo-doi'); await p.waitForTimeout(1200);
    const rows = await p.$$eval('#wt tbody tr', a => a.map(r => r.dataset.c).sort().join());
    const lg = await p.textContent('#cmpl'); const cvOk = await p.$eval('#cmpc', c => c.width > 0);
    const mt = await p.textContent('#cmpm');
    await go(p, 'lich'); await p.check('#ew'); await p.waitForTimeout(300);
    const evCodes = await p.$$eval('.evrow', a => [...new Set(a.map(r => r.dataset.c))]);
    await p.uncheck('#ew');
    await p.evaluate(() => localStorage.removeItem('vnviz-watch'));
    return pressed === 'true' && rows === 'FPT,VIC' && /FPT/.test(lg) && /VIC/.test(lg) && cvOk && /P\/E/.test(mt) && evCodes.every(c => c === 'FPT' || c === 'VIC');
  }],
  ['Fix: chuyển nhanh giữa hai mã không hiện cổ đông của mã trước', async (p) => {
    const ctx = await p.context().browser().newContext(); const q = await ctx.newPage();
    await q.route('**/data/holders/F.json', async r => { await new Promise(res => setTimeout(res, 2500)); r.continue(); });
    await q.goto(p.url().split('#')[0] + '#ma-FPT'); await q.waitForSelector('#hold', {state: 'attached', timeout: 15000});
    await q.evaluate(() => { location.hash = 'ma-HPG'; }); await q.waitForTimeout(3500);
    const t = await q.textContent('#hold'); await ctx.close();
    return !t.includes('Trương Gia Bình');
  }],
  ['Full: trang mã tải lịch sử đầy đủ, có khoảng 3 năm/5 năm', async p => {
    await go(p, 'ma-FPT'); await p.waitForTimeout(1500);
    const since = await p.textContent('#since');
    await p.click('[data-r="99999"]'); await p.waitForTimeout(200); await p.click('[data-r="130"]');
    return /Lịch sử từ \d\d\/\d\d\/2013/.test(since) && !!(await p.$('[data-r="750"]')) && !!(await p.$('[data-r="1250"]'));
  }],
  ['Full: so sánh trong Theo dõi có nút 5 năm', async p => {
    await p.evaluate(() => localStorage.setItem('vnviz-watch', JSON.stringify(['FPT', 'VNM'])));
    await go(p, 'theo-doi'); await p.waitForTimeout(1500); await p.click('[data-wr="1250"]'); await p.waitForTimeout(300);
    const ok = await p.$eval('#cmpc', c => c.width > 0) && /FPT/.test(await p.textContent('#cmpl'));
    await p.click('[data-wr="130"]'); await p.evaluate(() => localStorage.removeItem('vnviz-watch'));
    return ok;
  }],
];
checks.views = ['nganh', 'lich', 'theo-doi'];
module.exports = checks;
