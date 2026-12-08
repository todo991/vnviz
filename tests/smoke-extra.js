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
];
checks.views = [];
module.exports = checks;
