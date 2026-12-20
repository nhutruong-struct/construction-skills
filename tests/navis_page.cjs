// Run from the repo root with Playwright on NODE_PATH and Chrome installed.
// Pass an existing output directory after the Python executable to retain QA files.
const {chromium} = require('playwright');
const assert = require('node:assert/strict');
const {execFileSync} = require('node:child_process');
const {createHash} = require('node:crypto');
const fs = require('node:fs');
const path = require('node:path');
const {pathToFileURL} = require('node:url');
const {clickDownload} = require('./download.js');

const scenarios = {
  match: {label: 'Khớp với bảng kiểm', decision: /I-1.*25 mm.*I-2/u},
  drift: {label: 'Sai lệch dữ liệu', decision: /Tạm dừng.*khác nhau về mã, trạng thái và dấu/u},
  held: {label: 'Chờ kiểm tra trạng thái', decision: /khớp.*hai trạng thái/u},
};
const widths = [320, 390, 500, 768, 820, 1024, 1280];

async function main() {
  const python = process.argv[2] || '.venv/Scripts/python.exe';
  const outputDir = process.argv[3];
  if (outputDir) assert(fs.statSync(outputDir).isDirectory(), 'Expected an existing QA directory');
  const {demo, schema} = JSON.parse(execFileSync(python, ['-B', '-X', 'utf8', '-c', [
    'import json',
    'from examples.field.navis_trial import public_navis',
    'from servers.navis_reconcile import spec',
    'schema = dict(spec(), domain="workflow", phase=2.5, effect="read", strict=True)',
    'print(json.dumps(dict(demo=public_navis(), schema=schema)))',
  ].join('\n')], {encoding: 'utf8', maxBuffer: 2 ** 22}));

  const browser = await chromium.launch({channel: process.env.CS_BROWSER || 'chrome', headless: true});
  try {
    const page = await browser.newPage({offline: true, acceptDownloads: true});
    page.setDefaultTimeout(5000);
    const errors = [];
    page.on('pageerror', err => errors.push(String(err)));
    await page.route(/^https?:/i, async route => {
      errors.push(route.request().url());
      await route.abort();
    });
    const el = id => page.locator('#' + id);
    const scenarioButton = key => page.locator(`button[data-navis="${key}"]`);
    const sources = page.locator('#navis details');
    const summary = sources.locator('summary');

    async function download(id, name) {
      const file = await clickDownload(page, el(id), name);
      assert.equal(file.suggestedFilename(), name);
      assert.equal(await file.failure(), null, name);
      if (outputDir) await file.saveAs(path.join(outputDir, name));
      return fs.readFileSync(await file.path());
    }

    async function checkWidth(key, width) {
      await page.setViewportSize({width, height: 900});
      assert(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth), `${key} ${width}px`);
    }

    await page.goto(pathToFileURL(path.resolve('index.html')).href);
    assert.match(await el('navisLink').innerText(), /v0\.14\.0/u);
    await el('navisLink').click();
    assert.equal(new URL(page.url()).hash, '#navis');
    assert.match(await el('navisTitle').innerText(), /Đối chiếu kết quả kiểm tra va chạm trong Navisworks/u);
    const introduction = await el('navis').innerText();
    for (const label of ['Mô phỏng ngoại tuyến', 'Chưa thử trên Navisworks Manage', 'chưa kèm góc nhìn mô hình']) {
      assert(introduction.toLowerCase().includes(label.toLowerCase()), label);
    }
    assert.equal(await scenarioButton('match').getAttribute('aria-pressed'), 'true');
    await summary.click();
    assert(await el('navisSource').isVisible());

    // Revisit the passing case last to verify the draft controls recover after both holds.
    for (const key of ['drift', 'held', 'match']) {
      await scenarioButton(key).click();
      for (const [name, {label}] of Object.entries(scenarios)) {
        assert.equal(await scenarioButton(name).innerText(), label);
        assert.equal(await scenarioButton(name).getAttribute('aria-pressed'), String(name === key));
      }
      const {input, output} = demo.cases[key];
      const facts = el('navisFacts');
      assert.deepEqual(await facts.locator('span').allTextContents(), ['Đối chiếu', 'Mô hình', 'Kết quả', 'Bản nháp BCF']);
      assert.deepEqual(await facts.locator('b').allTextContents(), [
        output.matched ? 'Khớp' : 'Có sai lệch',
        String(input.capture.models.report.count),
        String(output.rows.length),
        output.review ? String(output.review.draft_topics.length) : 'Tạm dừng',
      ]);
      assert.match(await el('navisDecision').innerText(), scenarios[key].decision);
      assert.equal(await el('navisBcf').isVisible(), key === 'match');
      assert.equal(await el('navisReceipt').isVisible(), key === 'match');

      const saved = new Map(output.rows.map(row => [row.result_id, row]));
      const reference = new Map(input.reference.results.map(row => [row.result_id, row]));
      const resultIds = [...new Set([...saved.keys(), ...reference.keys()])];
      const issueIds = new Set(output.issues.map(issue => issue.result_id));
      const shortId = id => '…' + id.slice(-3);
      const rowValue = row => row ? `${row.status} · ${row.signed_distance_mm}` : 'Thiếu';
      const rows = page.locator('#navisRows .nvRow');
      assert.equal(await rows.count(), resultIds.length + 1);
      assert.deepEqual(await rows.first().locator('.nvScale i').allTextContents(), ['−20', '0', '+60 mm']);
      for (const [index, id] of resultIds.entries()) {
        const row = rows.nth(index + 1);
        const distance = saved.get(id)?.signed_distance_mm;
        assert.equal(await row.locator('b').innerText(), shortId(id));
        assert.equal(await row.locator('span').first().innerText(), rowValue(saved.get(id)));
        assert.equal(await row.locator('span').last().innerText(), rowValue(reference.get(id)));
        assert.equal(await row.evaluate(node => node.classList.contains('warn')), issueIds.has(id));
        const bar = row.locator('.nvAxis i');
        assert.equal(await bar.count(), distance === undefined ? 0 : 1);
        if (distance !== undefined) {
          assert.equal(await bar.evaluate(node => node.classList.contains('pen')), distance < 0);
        }
      }
      assert.deepEqual(await page.locator('#navisIssues p').allTextContents(), output.issues.map(issue => (
        (issue.result_id ? shortId(issue.result_id) + ' · ' : '') + issue.message
      )));
      assert(await sources.evaluate(node => node.open));
      const source = await el('navisSource').innerText();
      for (const value of [input.source, input.revision, input.scope, input.test_id, input.last_run,
        `${input.capture.results.pages.length} trang kết quả`, 'Đơn vị ban đầu là mét.']) {
        assert(source.includes(value), `${key} source: ${value}`);
      }
      assert.deepEqual(await page.locator('#navisIds div').allTextContents(), resultIds.map(id => {
        const row = saved.get(id) || reference.get(id);
        return `${id} · ${row.item_a} / ${row.item_b}`;
      }));
      assert.deepEqual(JSON.parse(await download('navisIn', `navis-${key}-input.json`)), input);
      assert.deepEqual(JSON.parse(await download('navisOut', `navis-${key}-output.json`)), output);
      for (const width of widths) await checkWidth(key, width);
    }

    const bcf = await download('navisBcf', 'navis-match.bcfzip');
    assert.deepEqual(bcf, Buffer.from(demo.data, 'base64'));
    const receipt = JSON.parse(await download('navisReceipt', 'navis-receipt.json'));
    assert.deepEqual(receipt, demo.receipt);
    assert.equal(receipt.sha256, createHash('sha256').update(bcf).digest('hex'));

    await summary.click();
    assert(await el('navisSource').isHidden());
    if (outputDir) {
      for (const width of [1280, 390]) {
        await checkWidth('match', width);
        await el('navis').screenshot({path: path.join(outputDir, `navis${width}.png`)});
      }
    }
    await el('navisGuide').click();
    assert(await el('reader').isVisible());
    assert.match(await el('readerText').locator('h3').first().innerText(), /Navisworks.*BCF/u);
    assert.match(await el('readerText').innerText(), /Bộ thử ngoại tuyến/u);
    await el('closeDoc').click();
    assert(await el('reader').isHidden());
    await el('navisTool').click();
    assert(await el('reader').isVisible());
    assert.match(await el('readerText').innerText(), /Hợp đồng JSON/u);
    assert.deepEqual(JSON.parse(await el('readerText').locator('pre').textContent()), schema);
    await el('closeDoc').click();
    assert(await el('reader').isHidden());
    assert.deepEqual(errors, []);
    console.log('Navis offline OK: 3 scenarios, 8 downloads, CLI data and schema, 7 widths');
  } finally {
    await browser.close();
  }
}

main().catch(err => { console.error(err); process.exitCode = 1; });
