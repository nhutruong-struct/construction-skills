// Run from the repo root with Playwright on NODE_PATH and Chrome installed.
// Pass an existing QA directory after the Python executable to retain files under link15.
const {chromium} = require('playwright');
const assert = require('node:assert/strict');
const {execFileSync} = require('node:child_process');
const fs = require('node:fs');
const path = require('node:path');
const {pathToFileURL} = require('node:url');
const {clickDownload} = require('./download.js');

const scenarios = {
  base: {label: 'Đủ dữ liệu', status: /khớp với báo cáo mẫu/u},
  codes: {label: 'Sai mã hoặc tỷ lệ phân bổ', status: /tổng tỷ lệ phân bổ không đúng, sai mã WBS và thiếu mã BOQ/u},
  price: {label: 'Thiếu đơn giá', status: /thiếu đơn giá bê tông.*Chưa đủ đơn giá để so sánh tổng chi phí/u},
  reports: {label: 'Sai lệch báo cáo', status: /Ngày hoàn thành và chi phí bê tông ở bản B khác với báo cáo đối chứng/u},
};
const activities = {F: 'Ván khuôn', C1: 'Đổ đợt 1', C2: 'Đổ đợt 2'};
const revisions = [['before', 'A'], ['after', 'B']];
const headings = ['Bản', 'Công việc · WBS', 'Mã khối lượng · BOQ', 'Tỷ lệ', 'Khối lượng', 'Thành tiền (đ)'];
const widths = [320, 390, 500, 768, 820, 1024, 1280];
const fmt = new Intl.NumberFormat('vi-VN', {maximumFractionDigits: 6});
const money = value => value === null ? 'Chưa chốt' : fmt.format(Number(value)) + ' đ';
const day = date => date.slice(8) + '/' + date.slice(5, 7);

async function main() {
  const python = process.argv[2] || '.venv/Scripts/python.exe';
  const qaDir = process.argv[3];
  const outputDir = qaDir && path.join(qaDir, 'link15');
  if (outputDir) {
    assert(fs.statSync(qaDir).isDirectory(), 'Expected an existing QA directory');
    fs.mkdirSync(outputDir, {recursive: true});
  }
  const {demo, schema} = JSON.parse(execFileSync(python, ['-B', '-X', 'utf8', '-c', [
    'import json',
    'from examples.link.trial import public_link',
    'from servers.catalog import read_tools',
    'print(json.dumps(dict(demo=public_link(), schema=read_tools()["bim_link_4d5d"])))',
  ].join('\n')], {encoding: 'utf8', maxBuffer: 2 ** 22}));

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
    const scenarioButton = key => page.locator(`[data-link-case="${key}"]`);
    const activityButton = id => el('linkGantt').locator(`[data-activity="${id}"]`);

    async function download(id, name) {
      const file = await clickDownload(page, el(id), name);
      assert.equal(file.suggestedFilename(), name);
      assert.equal(await file.failure(), null, name);
      if (outputDir) await file.saveAs(path.join(outputDir, name));
      return fs.readFileSync(await file.path());
    }

    async function checkWidth(key, width) {
      await page.setViewportSize({width, height: 900});
      assert(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth),
        `${key} ${width}px document overflow`);
      assert(await el('link4d').evaluate(section => section.scrollWidth <= section.clientWidth),
        `${key} ${width}px section overflow`);
    }

    async function checkAllocation(output, activity = '') {
      const visibleLines = revisions.flatMap(([stage, label]) => output[stage].lines
        .filter(row => !activity || row.activity_id === activity)
        .map(row => [label, `${row.activity_id} · ${row.wbs_id}`, `${row.measure_id} · ${row.item_code}`,
          fmt.format(Number(row.weight) * 100) + '%',
          `${fmt.format(Number(row.quantity))} ${{m2: 'm²', m3: 'm³', ea: 'cái'}[row.unit] || row.unit}`,
          row.amount_vnd === null ? 'Thiếu đơn giá' : fmt.format(Number(row.amount_vnd))]));
      const rows = await el('linkRows').locator('.lkRow').evaluateAll(nodes =>
        nodes.map(node => Array.from(node.children, cell => cell.textContent)));
      assert.deepEqual(rows, [headings, ...visibleLines]);
      assert.equal(await el('linkAll').getAttribute('aria-pressed'), String(!activity));
      for (const id of Object.keys(activities)) {
        assert.equal(await activityButton(id).getAttribute('aria-pressed'), String(id === activity));
      }
      if (activity) assert((await el('linkFocus').innerText()).startsWith(activities[activity] + ' · '));
    }

    async function checkCalendar(input, output) {
      const start = Date.UTC(2026, 3, 27);
      const dates = Array.from({length: 11}, (_, index) => new Date(start + index * 86400000));
      const keys = dates.map(date => date.toISOString().slice(0, 10));
      const {holidays, weekdays} = input.schedule.after.calendar;
      const off = dates.map((date, index) => holidays.includes(keys[index]) ||
        !weekdays.includes(date.getUTCDay() || 7));
      assert.deepEqual(keys.filter((_, index) => off[index]),
        ['2026-04-30', '2026-05-01', '2026-05-02', '2026-05-03']);
      assert.deepEqual(await el('linkGantt').locator('span.lkDay').allTextContents(), keys.map(key => key.slice(8)));
      assert.deepEqual(await el('linkGantt').locator('span.lkDay.lkOff').allTextContents(),
        keys.filter((_, index) => off[index]).map(key => key.slice(8)));
      for (const [index, id] of Object.keys(activities).entries()) {
        const tasks = revisions.map(([stage]) => output[stage].forecast.activities.find(row => row.activity_id === id));
        const forecast = tasks.map(task => day(task.forecast_finish)).join(' → ');
        assert.equal(await activityButton(id).locator('small').innerText(), forecast);
        const ticks = await el('linkGantt').locator('.lkTick').evaluateAll((nodes, range) =>
          nodes.slice(range.from, range.to).map(node => [node.classList.contains('lkOff'),
            ...Array.from(node.children, marker => marker.className)]),
        {from: index * keys.length, to: (index + 1) * keys.length});
        const expected = keys.map((key, i) => [off[i], ...tasks.map((task, stage) =>
          !off[i] && key >= task.forecast_start && key <= task.forecast_finish ? ['lkA', 'lkB'][stage] : '')]);
        assert.deepEqual(ticks, expected, `${id} calendar bars`);
      }
      const finish = revisions.map(([stage]) => day(output[stage].forecast.forecast_finish)).join(' → ');
      const variance = output.after.forecast.finish_variance_days;
      assert((await el('linkFinish').innerText()).includes(`${finish}. Bản B trễ ${variance} ngày làm việc`));
    }

    await page.goto(pathToFileURL(path.resolve('index.html')).href);
    await el('linkJump').click();
    assert.equal(new URL(page.url()).hash, '#link4d');
    assert.match(await el('linkTitle').innerText(), /tiến độ đến chi phí thi công sàn tầng 2/u);
    assert.equal(await scenarioButton('base').getAttribute('aria-pressed'), 'true');

    // Return to the complete scenario to exercise recovery of totals and downloads after holds.
    for (const key of ['codes', 'price', 'reports', 'base']) {
      const {input, output} = demo.cases[key];
      const complete = key === 'base';
      await scenarioButton(key).click();
      for (const [name, {label}] of Object.entries(scenarios)) {
        assert.equal(await scenarioButton(name).innerText(), label);
        assert.equal(await scenarioButton(name).getAttribute('aria-pressed'), String(key === name));
      }
      assert.equal(output.complete, complete);
      if (!complete) {
        assert.equal(output.after.total_vnd, null);
        assert.equal(output.delta_vnd, null);
      }
      assert.deepEqual(await el('linkFacts').locator('span').allTextContents(),
        ['Kiểm tra', 'Bản A', 'Bản B', 'Chênh lệch']);
      assert.deepEqual(await el('linkFacts').locator('b').allTextContents(), [
        complete ? 'Khớp' : `${output.issues.length} điểm cần rà`,
        money(output.before.total_vnd), money(output.after.total_vnd),
        complete ? '+' + money(output.delta_vnd) : 'Chưa chốt',
      ]);
      const status = await el('linkStatus').innerText();
      assert.match(status, scenarios[key].status);
      if (key === 'price') assert(status.includes(money(output.after.subtotal_vnd)));
      for (const id of ['linkEffect', 'linkExcel', 'linkCsv', 'linkRates', 'linkControl']) {
        assert.equal(await el(id).isVisible(), complete, `${key} ${id}`);
      }
      assert.equal(await el('linkAlerts').isVisible(), !complete);
      if (complete) {
        const {quantity_vnd, rate_vnd, scope_vnd} = output.changes.effects;
        assert.deepEqual(await el('linkEffect').locator('b').allTextContents(),
          [quantity_vnd, rate_vnd, scope_vnd].map(value => '+' + money(value)));
      } else {
        assert.equal(await el('linkIssueCount').innerText(), `Xem ${output.issues.length} điểm cần rà`);
        await el('linkIssueCount').click();
        assert(await el('linkIssues').isVisible());
        assert.deepEqual(await el('linkIssues').locator('li').allTextContents(),
          output.issues.map(issue => `${issue.subject} · ${issue.message}`));
      }

      await checkCalendar(input, output);
      await checkAllocation(output);
      assert.deepEqual(JSON.parse(await download('linkIn', `link-${key}-input.json`)), input);
      assert.deepEqual(JSON.parse(await download('linkOut', `link-${key}-output.json`)), output);
      for (const width of widths) await checkWidth(key, width);
    }

    const {input, output} = demo.cases.base;
    await page.setViewportSize({width: 390, height: 900});
    for (const id of Object.keys(activities)) {
      await activityButton(id).click();
      await checkAllocation(output, id);
    }
    await activityButton('C2').click();
    await checkAllocation(output);
    await activityButton('F').click();
    await el('linkAll').click();
    await checkAllocation(output);

    const evidence = el('linkEvidence').locator('summary');
    await evidence.click();
    assert(await el('linkTrace').isVisible());
    for (const label of ['DEMO-RATES', 'P01', 'P02', 'VND']) {
      assert((await el('linkTrace').innerText()).includes(label), label);
    }
    assert.deepEqual(await el('linkControls').locator('div').allTextContents(), revisions.map(([stage, label]) => {
      const task = input.schedule[stage].planning_report.activities.find(row => row.activity_id === 'C2');
      const qs = money(input.boq[stage].qs_report.total_vnd);
      const subtotal = money(output[stage].subtotal_vnd);
      return `Báo cáo ${label} · Bộ phận kế hoạch dự báo ${day(task.forecast_finish)} · QS ghi ${qs} · Tổng các mục đã có đơn giá ${subtotal}`;
    }));
    await evidence.click();
    assert.deepEqual(JSON.parse(await download('linkControl', 'link-control.json')), demo.control);
    for (const [id, name] of [['linkCsv', 'wbs.csv'], ['linkRates', 'boq.xlsx'], ['linkExcel', 'review.xlsx']]) {
      assert.deepEqual(await download(id, name), Buffer.from(demo.files[name], 'base64'), name);
    }

    if (outputDir) {
      for (const width of [1280, 390]) {
        await checkWidth('base', width);
        await el('link4d').screenshot({path: path.join(outputDir, `link${width}.png`)});
      }
    }
    await el('linkGuide').click();
    assert(await el('reader').isVisible());
    assert(await el('readerText').locator('h3').first().isVisible());
    assert.match(await el('readerText').innerText(), /Planning[\s\S]*QS/u);
    await el('closeDoc').click();
    assert(await el('reader').isHidden());
    await el('linkTool').click();
    assert(await el('reader').isVisible());
    assert.match(await el('readerText').innerText(), /Hợp đồng JSON/u);
    assert.deepEqual(JSON.parse(await el('readerText').locator('pre').textContent()), schema);
    await el('closeDoc').click();
    assert(await el('reader').isHidden());
    assert.deepEqual(errors, []);
    console.log('Link offline OK: 4 scenarios, 3 activities, 12 downloads, Python data and schema, 7 widths');
  } finally {
    await browser.close();
  }
}

main().catch(err => { console.error(err); process.exitCode = 1; });
