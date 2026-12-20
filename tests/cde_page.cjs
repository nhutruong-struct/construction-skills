// Run from the repo root with Playwright on NODE_PATH and Chrome installed.
// Pass .qa after the Python executable to keep downloads and screenshots in .qa/cde16.
const {chromium} = require('playwright');
const assert = require('node:assert/strict');
const {execFileSync} = require('node:child_process');
const fs = require('node:fs');
const path = require('node:path');
const {pathToFileURL} = require('node:url');
const {clickDownload} = require('./download.js');

const keys = ['review', 'denied', 'stale', 'hold', 'recorded', 'duplicate', 'unknown', 'conflict'];
const widths = [320, 390, 500, 768, 820, 1024, 1280];
const vietnameseStatus = {
  review_only: /rà|xem xét|đối chiếu/iu,
  denied: /từ chối|quyền/iu,
  conflict: /xung đột/iu,
  hold: /giữ|chờ/iu,
  recorded: /đã ghi|biên nhận/iu,
  duplicate: /trùng|lặp/iu,
  uncertain: /chưa (rõ|xác định|biết|chắc|thể xác nhận)/iu,
};

// The downloads retain the CLI text. Check the corresponding Vietnamese caption separately.
function caption(text) {
  return text
    .replace("Quyền chung của dự án và tài liệu thiếu share.", "Quyền có hiệu lực trên cả dự án và tài liệu chưa bao gồm quyền chia sẻ (share).")
    .replace("Thiếu người phụ trách hoặc phân công theo bộ môn và mức cần thông tin.", "Chưa xác định người phụ trách hoặc chưa phân công theo bộ môn và mức độ thông tin cần thiết.");
}

async function main() {
  const python = process.argv[2] || '.venv/Scripts/python.exe';
  const qaDir = process.argv[3];
  const outputDir = qaDir && path.join(qaDir, 'cde16');
  const {cases, schema} = JSON.parse(execFileSync(python, ['-B', '-X', 'utf8', '-c', [
    'import json',
    'from examples.cde.trial import public_cde',
    'from servers.catalog import read_tools',
    'cases = {key: {part: json.dumps(case[part], ensure_ascii=False, indent=2)',
    '               for part in ("input", "output")}',
    '         for key, case in public_cde()["cases"].items()}',
    'print(json.dumps(dict(cases=cases, schema=read_tools()["cde_reconcile_delivery"])))',
  ].join('\n')], {encoding: 'utf8', maxBuffer: 2 ** 22}));
  assert.deepEqual(Object.keys(cases).sort(), [...keys].sort(), 'Python CDE scenarios');
  const outputs = Object.fromEntries(keys.map(key => [key, JSON.parse(cases[key].output)]));
  const receiptIds = new Set();
  for (const [key, output] of Object.entries(outputs)) {
    assert(Object.hasOwn(vietnameseStatus, output.status), `${key} CLI status`);
    assert.equal(output.write_allowed, false, `${key} CLI write permission`);
    assert.equal(output.sent, false, `${key} CLI sent flag`);
    if (output.receipt_id !== null) {
      assert.equal(typeof output.receipt_id, 'string', `${key} CLI receipt type`);
      assert(output.receipt_id.length > 0, `${key} CLI receipt ID`);
      receiptIds.add(output.receipt_id);
    }
  }
  if (outputDir) {
    assert(fs.statSync(qaDir).isDirectory(), 'Expected an existing QA directory');
    fs.mkdirSync(outputDir, {recursive: true});
  }

  const browser = await chromium.launch({channel: process.env.CS_BROWSER || 'chrome', headless: true});
  try {
    const page = await browser.newPage({offline: true, acceptDownloads: true, locale: 'vi-VN'});
    page.setDefaultTimeout(5000);
    const errors = [];
    page.on('pageerror', err => errors.push(String(err)));
    await page.route(/^https?:/i, async route => {
      errors.push(route.request().url());
      await route.abort();
    });
    const el = id => page.locator('#' + id);
    const section = el('cde');
    const caseButtons = section.locator('.cdeCases button[data-cde]');
    const caseButton = key => section.locator(`.cdeCases button[data-cde="${key}"]`);

    async function checkDownloads(key) {
      for (const [id, part] of [['cdeInput', 'input'], ['cdeOutput', 'output']]) {
        const name = `cde-${key}-${part}.json`;
        const file = await clickDownload(page, el(id), name);
        assert.equal(file.suggestedFilename(), name);
        assert.equal(await file.failure(), null, name);
        const actual = fs.readFileSync(await file.path());
        assert(actual.equals(Buffer.from(cases[key][part], 'utf8')), `${name} differs from Python JSON bytes`);
        if (outputDir) await file.saveAs(path.join(outputDir, name));
      }
    }

    async function checkCase(key, width) {
      const context = `${key} at ${width}px`;
      const output = outputs[key];
      await caseButton(key).click();
      const pressed = await caseButtons.evaluateAll(buttons =>
        buttons.filter(button => button.getAttribute('aria-pressed') === 'true').map(button => button.dataset.cde));
      assert.deepEqual(pressed, [key], `${context} selected scenario`);

      const status = el('cdeStatus');
      assert(await status.isVisible(), `${context} status visibility`);
      assert.equal(await status.getAttribute('data-status'), output.status, `${context} status code`);
      assert.match(await status.innerText(), vietnameseStatus[output.status], `${context} Vietnamese status`);

      const receipt = el('cdeReceipt');
      if (output.receipt_id !== null) {
        assert(await receipt.isVisible(), `${context} receipt visibility`);
        assert((await receipt.innerText()).includes(output.receipt_id), `${context} receipt ${output.receipt_id}`);
      } else if (await receipt.isVisible()) {
        const text = await receipt.innerText();
        for (const id of receiptIds) assert(!text.includes(id), `${context} stale receipt ${id}`);
      }

      for (const issue of output.issues) {
        const message = el('cdeIssues').getByText(caption(issue.message));
        assert(await message.first().isVisible(), `${context} issue ${issue.code} (${issue.message})`);
      }

      const guard = el('cdeGuard');
      assert(await guard.isVisible(), `${context} guard visibility`);
      const guardText = await guard.innerText();
      assert.match(guardText, /không gửi/iu, `${context} send guard`);
      assert.match(guardText, /không ghi/iu, `${context} write guard`);

      assert(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth),
        `${context} document overflow`);
      assert(await section.evaluate(node => node.scrollWidth <= node.clientWidth), `${context} section overflow`);
    }

    await page.goto(pathToFileURL(path.resolve('index.html')).href);
    assert.equal(await el('cdeJump').getAttribute('href'), '#cde');
    await el('cdeJump').click();
    assert.equal(new URL(page.url()).hash, '#cde');
    assert.deepEqual(await caseButtons.evaluateAll(buttons => buttons.map(button => button.dataset.cde).sort()),
      [...keys].sort(), 'Page CDE scenarios');

    for (const width of widths) {
      await page.setViewportSize({width, height: 900});
      for (const key of keys) {
        await checkCase(key, width);
        if (width === 1280) await checkDownloads(key);
        if (outputDir && key === 'recorded' && [390, 1280].includes(width)) {
          await section.screenshot({path: path.join(outputDir, `cde${width}.png`)});
        }
      }
    }

    const reader = el('reader');
    const readerText = el('readerText');
    await section.locator('[data-doc="docs/cde-snapshot.md"]').click();
    assert(await reader.isVisible());
    assert.match(await readerText.locator('h3').first().innerText(), /Đặc tả dữ liệu trích xuất ở chế độ chỉ đọc từ CDE/u);
    assert.match(await readerText.innerText(), /Bản chụp và phân trang/u);
    await el('closeDoc').click();
    assert(await reader.isHidden());
    await section.locator('[data-tool="cde_reconcile_delivery"]').click();
    assert(await reader.isVisible());
    assert.match(await readerText.innerText(), /Hợp đồng JSON/u);
    assert.deepEqual(JSON.parse(await readerText.locator('pre').textContent()), schema);
    await el('closeDoc').click();
    assert(await reader.isHidden());
    assert.deepEqual(errors, []);
    console.log('CDE offline OK: 8 scenarios at 7 widths, 16 byte-matched downloads, document and tool schema');
  } finally {
    await browser.close();
  }
}

main().catch(err => { console.error(err); process.exitCode = 1; });
