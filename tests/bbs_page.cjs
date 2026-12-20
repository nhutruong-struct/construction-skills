// Run from the repo root with Playwright on NODE_PATH and Chrome installed.
const {chromium} = require('playwright');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const {pathToFileURL} = require('node:url');
const {clickDownload} = require('./download.js');
const {execFileSync} = require('node:child_process');

async function main() {
  const report = JSON.parse(execFileSync(process.argv[2] || 'python',
    ['-B', '-X', 'utf8', '-m', 'examples.lots.bbs_review'], {encoding:'utf8'}));
  const stock = JSON.parse(execFileSync(process.argv[2] || 'python',
    ['-B', '-X', 'utf8', '-c', 'import json; from examples.lots.bbs_stock import public_stock; print(json.dumps(public_stock()))'],
    {encoding:'utf8', maxBuffer:2**22}));
  const browser = await chromium.launch({channel: process.env.CS_BROWSER || 'chrome', headless:true});
  try {
    const page = await browser.newPage({offline:true, acceptDownloads:true});
    page.setDefaultTimeout(5000);
    const errors = [];
    page.on('pageerror', err => errors.push(String(err)));
    page.on('request', req => { if (/^https?:/.test(req.url())) errors.push(req.url()); });
    const el = id => page.locator('#' + id);
    async function download(id) {
      const file = await clickDownload(page, el(id));
      return fs.readFileSync(await file.path());
    }
    await page.goto(pathToFileURL(path.resolve('index.html')).href);
    await el('lotLink').click();
    assert(page.url().endsWith('#stock'));
    await page.locator('#stockLedger summary').click();
    for (const rev of ['A','B']) {
      await page.locator('[data-stock-rev="'+rev+'"]').click();
      assert.deepEqual(await download('stockExcel'), fs.readFileSync('examples/lots/samples/bbs-stock-'+rev+'.xlsx'));
      for (const mode of ['empty','missing','stock']) {
        await page.locator('[data-stock-mode="'+mode+'"]').click();
        const {case:trial,csv} = stock[rev][mode];
        const o = trial.output;
        assert.equal(await page.locator('.stockBar').count(), o.patterns.length);
        assert.equal(await page.locator('#stockLots tbody tr').count(), o.balance.lots.length);
        assert.equal(await page.locator('#stockPrices tbody tr').count(), o.cost.by_size.length);
        const shown = await el('stockFacts').innerText();
        assert(shown.includes(mode==='missing'?'Chưa đủ đơn giá':o.cost.total_vnd.toLocaleString('vi-VN')));
        if (mode==='missing') assert((await el('stockDifference').innerText()).includes('15,9'));
        assert.deepEqual(JSON.parse(await download('stockIn')), trial.input);
        assert.deepEqual(JSON.parse(await download('stockOut')), o);
        assert.equal((await download('stockCsv')).toString(),csv);
        for (const width of [320,390,500,768,820,1024,1280]) {
          await page.setViewportSize({width, height:900});
          assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth), mode+' '+width);
          if (process.argv[3] && mode==='stock' && rev==='B' && [390,1280].includes(width))
            await el('stock').screenshot({path:path.join(process.argv[3], 'stock'+width+'.png')});
        }
      }
    }
    for (const id of ['stockGuide','stockTool']) {
      await el(id).click();
      assert((await el('readerText').innerText()).includes('bbs_stock_review'));
      await el('closeDoc').click();
    }
    console.log('Stock offline OK: 6 scenarios, 20 downloads, CLI data, 7 widths');
    await page.locator('[data-example*="QS"]').first().click();
    await el('roleBbs').click();
    assert(page.url().endsWith('#bbs'));
    const db = JSON.parse(await el('catalog').textContent()).bbs;
    for (const rev of ['A','B']) {
      await page.locator('[data-bbs="'+rev+'"]').click();
      const entry = db.revisions[rev];
      for (const r of report.checks[rev].rows) {
        await page.locator('#bbsRows [data-mark="'+r.mark+'"]').click();
        assert((await el('bbsType').innerText()).includes(r.element_id));
        assert.equal(await page.locator('#bbsDrawing path').getAttribute('d'), entry.drawings[r.mark].path);
      }
      assert.deepEqual(await download('bbsExcel'), fs.readFileSync('examples/lots/samples/'+entry.filename));
      assert.equal((await download('bbsCsv')).toString(), entry.csv);
      for (const key of ['Input','Output'])
        assert.deepEqual(JSON.parse(await download('bbs'+key)), entry.case[key.toLowerCase()]);
    }
    await el('qsCheck').click();
    assert(await el('qsSolution').isHidden());
    await el('qsCount').fill('2');
    await el('qsLength').fill('150');
    await el('qsMass').fill('2,9');
    await el('qsCheck').click();
    assert.match(await el('qsResult').innerText(), /2\/3/);
    await el('qsMass').fill('2,925');
    assert(await el('qsSolution').isHidden());
    await el('qsCheck').click();
    assert.match(await el('qsResult').innerText(), /Khớp cả 3/);
    assert.deepEqual(await download('qsCsv'), fs.readFileSync('examples/lots/samples/bbs-review.csv'));
    assert.deepEqual(JSON.parse(await download('qsReport')), report);
    assert.equal((await download('qsBlank')).toString(), '\ufeff'+db.handover);
    await page.locator('#bbsMore summary').click();
    assert.deepEqual(JSON.parse(await download('bbsProof')), JSON.parse(fs.readFileSync('examples/lots/bbs-observations.json')));
    for (const width of [320,390,500,768,820,1024,1280]) {
      await page.setViewportSize({width, height:900});
      assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));
      if (process.argv[3] && [390,1280].includes(width))
        await el('qsPractice').screenshot({path:path.join(process.argv[3], 'qs'+width+'.png')});
    }
    await el('qsReset').click();
    assert(await el('qsSolution').isHidden());
    assert.equal(await el('qsMass').inputValue(), '');
    assert.deepEqual(errors, []);
    console.log('QS offline OK: 14 diagrams, 12 downloads, 7 widths, CLI report and practice flow');
  } finally {
    await browser.close();
  }
}
main().catch(err=>{console.error(err); process.exitCode=1;});
