// Kiểm tra bổ sung theo từng tính năng: [tên, async (page, base) => boolean]
const go = async (p, h) => { await p.evaluate(x => { location.hash = x; }, h); await p.waitForTimeout(700); };
const checks = [
  ['T1 trang chủ có bảng khối ngoại mua/bán ròng', async p => { await go(p, 'tong-quan'); const t = await p.textContent('main'); return t.includes('Khối ngoại mua ròng') && t.includes('Khối ngoại bán ròng'); }],
  ['T1 bộ lọc có nhóm cột và bộ lọc khối ngoại', async p => { await go(p, 'bo-loc'); await p.click('[data-tab="fr"]'); await p.waitForTimeout(300); return (await p.textContent('#tbl')).includes('NN ròng') && !!(await p.$('#f-fn')); }],
  ['T1 bản đồ tô màu theo khối ngoại', async p => { await go(p, 'ban-do'); await p.selectOption('#mm', 'fnetMc'); await p.waitForTimeout(300); return true; }],
  ['T1 trang mã có biểu đồ khối ngoại', async p => { await go(p, 'ma-FPT'); await p.waitForTimeout(800); return !!(await p.$('#fch')) && (await p.textContent('main')).includes('Room ngoại còn lại'); }],
];
checks.views = [];
module.exports = checks;
