// Run from the repo root with Playwright on NODE_PATH and Chrome installed.
// Screenshots go to .qa/accept17 by default. Pass a QA directory after the
// Python executable to retain downloads and screenshots under its accept17.
const {chromium} = require('playwright');
const assert = require('node:assert/strict');
const {execFileSync} = require('node:child_process');
const fs = require('node:fs');
const path = require('node:path');
const {pathToFileURL} = require('node:url');

const widths = [320, 390, 500, 768, 820, 1024, 1280];
const tabs = ['fm', 'roles', 'ifc'];
const fmKeys = ['keys', 'missing', 'drift', 'expired', 'base'];
const fmFiles = ['review.xlsx', 'assets.csv', 'equipment.ifc'];
const decisions = ['pass', 'hold'];
const roleSample = ['vn-facility-manager', 'vn-quantity-surveyor', 'vn-bim-modeler'];
// Compare Python release bytes directly, preserving 1.0 vs 1 on BCF camera coordinates.
const normalized = value => value.replace(/\s+/gu, ' ').trim();

// The downloads retain the CLI text. Check the corresponding Vietnamese caption separately.
function caption(text) {
  return text
    .replace("Giữ CHO dòng 2 của sổ còn vướng. Cần bổ sung", "Giữ dòng 2 ở trạng thái chờ (CHO). Cần bổ sung thông tin ở mục")
    .replace("đối chiếu nguồn giả định và ngày hẹn.", "kiểm tra lại nguồn dữ liệu mẫu và thời hạn.")
    .replace("Mười tường có giá trị của trường bị cấm.", "Có mười bức tường đã điền giá trị vào trường bị cấm.")
    .replace("Cấm tường ngay ở bước chọn đối tượng.", "Quy tắc không cho phép chọn tường ngay từ bước xác định đối tượng.")
    .replace("Hai tường cùng GlobalId, tách theo số STEP.", "Hai bức tường trùng GlobalId nên được phân biệt bằng số hiệu STEP.")
    .replace("Thiếu hoặc sai giá trị serial.", "Số sê-ri (serial) bị thiếu hoặc không hợp lệ.")
    .replace("Thiếu hoặc sai giá trị warranty_until.", "Ngày hết hạn bảo hành (warranty_until) bị thiếu hoặc không hợp lệ.")
    .replace("Cần đúng một hệ thống cho thiết bị.", "Mỗi thiết bị phải thuộc đúng một hệ thống.")
    .replace("Cần đúng một tài liệu loại manual.", "Cần có đúng một tài liệu hướng dẫn sử dụng (manual).")
    .replace("Khác danh sách yêu cầu ở trường ", "Giá trị không khớp với danh sách yêu cầu tại trường ")
    .replace("Đã so diện tích phòng P306 trên mặt bằng và bảng phòng.", "Đã đối chiếu diện tích phòng P306 trên mặt bằng với bảng thống kê phòng.");
}

async function main() {
  const python = process.argv[2] || '.venv/Scripts/python.exe';
  const qaDir = process.argv[3];
  const outputDir = path.join(qaDir || '.qa', 'accept17');
  const {fm, roles, ifc, bcf, schema, releaseBytes} = JSON.parse(execFileSync(python, ['-B', '-X', 'utf8', '-c', [
    'import json',
    'from examples.handover.trial import public_handover',
    'from examples.acceptance.roles import public_roles',
    'from examples.acceptance.ifc import public_ifc',
    'from examples.acceptance.bcf_trial import public_bcf',
    'from servers.catalog import read_tools',
    'from servers import release',
    'from base64 import b64encode',
    'files = {**release.KITS["acceptance"](release.ROOT), **release.KITS["handover"](release.ROOT)}',
    'encoded = {k:b64encode(v).decode("ascii") for k,v in files.items()}',
    'print(json.dumps(dict(fm=public_handover(), roles=public_roles(), ifc=public_ifc(),',
    '                      bcf=public_bcf(), releaseBytes=encoded, schema=read_tools()["bim_handover"])))',
  ].join('\n')], {encoding: 'utf8', maxBuffer: 2 ** 22}));
  const roleIds = Object.keys(roles);
  const ifcIds = ifc.cases.map(item => item.id);
  const findings = item => [...item.issues, ...item.warnings].map(issue => normalized(caption(issue.message)));
  const knownFmFindings = new Set(Object.values(fm.cases).flatMap(item => findings(item.output.fm)));
  assert.deepEqual(Object.keys(fm.cases).sort(), [...fmKeys].sort(), 'Python FM scenarios');
  assert.deepEqual(Object.keys(fm.files).sort(), [...fmFiles].sort(), 'Python FM files');
  assert.equal(roleIds.length, 38, 'Python review roles');
  assert.equal(new Set(ifcIds).size, 11, 'Python IFC scenarios');
  fs.mkdirSync(outputDir, {recursive: true});

  const browser = await chromium.launch({channel: process.env.CS_BROWSER || 'chrome', headless: true});
  try {
    const page = await browser.newPage({offline: true, acceptDownloads: true, locale: 'vi-VN'});
    page.setDefaultTimeout(5000);
    const errors = [];
    page.on('pageerror', error => errors.push(String(error)));
    page.on('console', message => {
      if (message.type() === 'error') errors.push(message.text());
    });
    await page.route(/^https?:/i, async route => {
      errors.push(route.request().url());
      await route.abort();
    });

    const section = page.locator('#acceptance');
    const el = id => section.locator('#' + id);
    const control = (attribute, key) => section.locator(`[${attribute}="${key}"]`);
    let downloads = 0;
    let retries = 0;

    async function checkPressed(attribute, keys, selected, context) {
      const states = await section.locator(`[${attribute}]`).evaluateAll((nodes, attr) =>
        nodes.map(node => [node.getAttribute(attr), node.getAttribute('aria-pressed')]).sort(), attribute);
      assert.deepEqual(states, keys.map(key => [key, String(key === selected)]).sort(), context);
    }

    async function checkOptions(id, keys) {
      const values = await el(id).locator('option:enabled').evaluateAll(options =>
        options.map(option => option.value).sort());
      assert.deepEqual(values, [...keys].sort(), `${id} options`);
    }

    async function checkWidth(context) {
      // Name the widest visible elements so a failure on another platform's fonts is diagnosable.
      const overflow = await page.evaluate(() => {
        if (document.documentElement.scrollWidth <= innerWidth) return null;
        const label = node => node.tagName.toLowerCase() + (node.id ? '#' + node.id : '') +
          [...node.classList].map(name => '.' + name).join('');
        const wide = [...document.body.querySelectorAll('*')]
          .map(node => [node, node.getBoundingClientRect()])
          .filter(([, box]) => box.width && box.right > innerWidth + 0.5)
          .sort((a, b) => b[1].right - a[1].right).slice(0, 5)
          .map(([node, box]) => `${label(node)} right=${Math.round(box.right)}`);
        return `scrollWidth=${document.documentElement.scrollWidth} innerWidth=${innerWidth} ${wide.join('; ')}`;
      });
      assert.equal(overflow, null, `${context}: document overflow`);
      assert(await section.evaluate(node => node.scrollWidth <= node.clientWidth),
        `${context}: section overflow`);
    }

    async function download(button, name, expected) {
      const released = Buffer.from(releaseBytes[name], 'base64');
      if (expected) assert(expected.equals(released), name + ' differs in Python package');
      else expected = released;
      assert(await button.isVisible(), `${name}: download control visibility`);
      // Headless Chromium on Linux occasionally drops an anchor download after many in a row,
      // although the click handler ran. Click again, as a user would, and accept only this file
      // so that a late download from an earlier attempt is not mistaken for another one.
      let file;
      for (let attempt = 1; !file; attempt++) {
        const waiting = page.waitForEvent('download', {predicate: item => item.suggestedFilename() === name, timeout: 5000});
        waiting.catch(() => {});
        await button.click();
        try {
          file = await waiting;
        } catch (error) {
          if (attempt === 3) {
            throw new Error(`${name}: no download after ${attempt} clicks; page errors: ${errors.join(' | ') || 'none'}`, {cause: error});
          }
          retries++;
        }
      }
      assert.equal(file.suggestedFilename(), name);
      assert.equal(await file.failure(), null, name);
      const actual = fs.readFileSync(await file.path());
      assert(actual.equals(expected), `${name}: expected ${expected.length} Python bytes, read ${actual.length}`);
      if (qaDir) await file.saveAs(path.join(outputDir, name));
      downloads++;
    }

    async function openTab(key) {
      await control('data-check-tab', key).click();
      await checkPressed('data-check-tab', tabs, key, `${key} tab state`);
      for (const [tab, id] of [['fm', 'fmDecision'], ['roles', 'reviewRole'], ['ifc', 'ifcScenario']]) {
        assert.equal(await el(id).isVisible(), tab === key, `${key} tab: ${id} visibility`);
      }
    }

    async function checkFm(key, width) {
      const context = `FM ${key} at ${width}px`;
      const entry = fm.cases[key];
      await control('data-fm', key).click();
      await checkPressed('data-fm', fmKeys, key, `${context}: selected scenario`);
      assert(await el('fmDecision').isVisible(), `${context}: decision visibility`);
      assert.equal(await el('fmDecision').getAttribute('data-complete'), String(entry.output.fm.complete), context);

      const expected = new Set(findings(entry.output.fm));
      const list = el('fmFindings');
      if (expected.size) assert(await list.isVisible(), `${context}: findings visibility`);
      const actual = normalized(await list.innerText());
      for (const message of knownFmFindings) {
        assert.equal(actual.includes(message), expected.has(message), `${context}: ${message}`);
      }
      for (const name of fmFiles) {
        const button = control('data-fm-file', name);
        assert.equal(await button.isVisible(), key === 'base', `${context}: ${name} visibility`);
        if (width === 1280 && key === 'base') await download(button, name, Buffer.from(fm.files[name], 'base64'));
      }
      await checkWidth(context);
      if (width === 1280) {
        await download(el('fmInput'), `handover-${key}-input.json`);
        await download(el('fmOutput'), `handover-${key}-output.json`);
      }
    }

    async function checkRole(roleId, width, saveFiles) {
      const entry = roles[roleId];
      assert.deepEqual(await el('reviewRole').selectOption(roleId), [roleId]);
      if (roleId === 'vn-site-qa-qc') {
        assert.match(await el('roleStatement').textContent(), /lịch kiểm tra lại phần tường xây/u);
      }
      const shift = JSON.parse(Buffer.from(releaseBytes['shift-results.json'],'base64')).roles[roleId];
      assert.equal(await el('shiftSummary').locator('li').count(), 3);
      assert.equal(await el('shiftAction').textContent(), caption(shift.resumption.pending.join(' ') + ' ' + shift.resumption.next_action));
      for (const ref of shift.resumption.sources) {
        assert((await el('shiftSources').textContent()).includes(ref.revision.slice(0, 12)));
      }
      for (const kind of decisions) {
        const context = `${roleId} ${kind} at ${width}px`;
        await control('data-record', kind).click();
        await checkPressed('data-record', decisions, kind, `${context}: selected record`);
        assert(await el('roleCheckOutcome').isVisible(), `${context}: outcome visibility`);
        assert.equal(await el('roleCheckOutcome').getAttribute('data-result'), kind, context);
        assert(await el('roleCaseNote').isVisible(), `${context}: note visibility`);
        assert(normalized(await el('roleCaseNote').innerText()).includes(normalized(caption(entry[kind].note))),
          `${context}: expected note ${entry[kind].note}`);
        await checkWidth(context);
        if (saveFiles) await download(el('reviewRoleCsv'), `${roleId}-${kind}.csv`, Buffer.from(entry[kind].csv, 'utf8'));
      }
      if (saveFiles) await download(el('reviewRoleJson'), `${roleId}-review.json`);
    }

    async function checkIfc(item, width) {
      const context = `IFC ${item.id} at ${width}px`;
      assert.deepEqual(await el('ifcScenario').selectOption(item.id), [item.id]);
      assert(await el('ifcVerdict').isVisible(), `${context}: verdict visibility`);
      assert.equal(await el('ifcVerdict').getAttribute('data-verdict'), item.verdict, context);
      assert(await el('ifcReason').isVisible(), `${context}: reason visibility`);
      assert(normalized(await el('ifcReason').innerText()).includes(normalized(caption(item.reason))),
        `${context}: expected reason ${item.reason}`);
      await checkWidth(context);
    }

    async function screenshot(tab, width) {
      if ([390, 1280].includes(width)) await section.screenshot({path: path.join(outputDir, `${tab}-${width}.png`)});
    }

    await page.goto(pathToFileURL(path.resolve('index.html')).href);
    const jump = page.locator('#acceptanceJump');
    assert.equal(await jump.getAttribute('href'), '#acceptance');
    await jump.click();
    assert.equal(new URL(page.url()).hash, '#acceptance');
    await checkPressed('data-check-tab', tabs, 'fm', 'Default acceptance tab');
    assert(await el('fmDecision').isVisible(), 'Default FM panel');

    for (const width of widths) {
      await page.setViewportSize({width, height: 900});
      await openTab('fm');
      for (const key of fmKeys) await checkFm(key, width);
      await screenshot('fm', width);

      await openTab('roles');
      await checkOptions('reviewRole', roleIds);
      if (!(await el('roleShift').evaluate(node => node.open))) await el('roleShift').locator('summary').click();
      assert(await el('shiftSummary').isVisible());
      if (width === 1280) await download(el('shiftDownload'), 'shift-results.json');
      for (const roleId of width === 1280 ? roleIds : roleSample) {
        await checkRole(roleId, width, width === 1280);
      }
      if (width === 1280) await checkRole('vn-bim-modeler', width, false);
      await screenshot('roles', width);

      await openTab('ifc');
      await checkOptions('ifcScenario', ifcIds);
      const figures = el('bcfFigures').locator('svg');
      assert.equal(await figures.count(), 2);
      for (const [index, count] of [5, 11].entries()) {
        const svg = figures.nth(index);
        assert(await svg.isVisible());
        assert.equal(await svg.locator('polygon').count(), count);
        assert.equal(await svg.locator('polygon[data-wall="overlap"]').count(), 1);
        assert(await svg.evaluate(element => Array.from(element.querySelectorAll('polygon')).every(p => {
          const box = p.getBBox();
          return box.x >= 0 && box.y >= 0 && box.width > 0 && box.height > 0
            && box.x + box.width <= 360 && box.y + box.height <= 240;
        })));
      }
      for (const item of ifc.cases) await checkIfc(item, width);
      if (width === 1280) {
        await download(el('ifcDownload'), 'ifc-results.json');
        await download(el('bcf3Download'), 'viewpoints.bcf', Buffer.from(bcf.data, 'base64'));
        await download(el('bcfGeometry'), 'geometry.ifc');
        await download(el('bcf3Receipt'), 'bcf3-receipt.json');
      }
      if ([390, 1280].includes(width)) await checkIfc(ifc.cases[0], width);
      await screenshot('ifc', width);
    }

    await openTab('fm');
    const reader = page.locator('#reader');
    const readerText = reader.locator('#readerText');
    const close = reader.locator('#closeDoc');
    await control('data-doc', 'docs/handover.md').click();
    assert(await reader.isVisible(), 'FM guide drawer');
    assert.match(await readerText.locator('h3').first().innerText(), /Kiểm tra hồ sơ bàn giao tài sản vận hành theo mẫu CS-FM-1/u);
    await close.click();
    assert(await reader.isHidden(), 'Close FM guide drawer');
    await control('data-tool', 'bim_handover').click();
    assert(await reader.isVisible(), 'FM tool drawer');
    assert.match(await readerText.innerText(), /Hợp đồng JSON/u);
    assert.deepEqual(JSON.parse(await readerText.locator('pre').textContent()), schema);
    await close.click();
    assert(await reader.isHidden(), 'Close FM tool drawer');
    assert.deepEqual(errors, [], 'Browser errors and unexpected network requests');
    assert.equal(downloads, 18 + roleIds.length * 3, 'Byte-matched downloads');
    console.log(`Acceptance offline OK: 5 FM scenarios, 76 role cases, 114 shift checks, 11 IFC scenarios, 2 views, ${downloads} downloads (${retries} repeated clicks), 7 widths`);
  } finally {
    await browser.close();
  }
}

main().catch(error => { console.error(error); process.exitCode = 1; });
