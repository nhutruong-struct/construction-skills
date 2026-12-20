// Run with Chrome and Playwright on NODE_PATH. No server or online translation.
const assert = require('node:assert/strict');
const path = require('node:path');
const {pathToFileURL} = require('node:url');
const {chromium} = require('playwright');

async function main() {
  const browser = await chromium.launch({channel: process.env.CS_BROWSER || 'chrome', headless: true});
  try {
    const url = pathToFileURL(path.resolve('index.html')).href;
    const page = await browser.newPage({offline: true, colorScheme: 'dark', locale: 'en-US'});
    const errors = [];
    page.on('pageerror', error => errors.push(error.message));
    page.on('request', request => { if (/^https?:/.test(request.url())) errors.push(request.url()); });
    page.setDefaultTimeout(5500);
    const el = selector => page.locator(selector);
    const choose = async (menu, value) => {
      await el('#' + menu + 'Menu summary').click();
      const option = el('[data-' + (menu === 'theme' ? 'theme-choice' : menu) + '="' + value + '"]');
      await option.click();
      assert.equal(await option.getAttribute('aria-pressed'), 'true');
    };
    const expectTheme = async theme => {
      await page.waitForFunction(mode => document.documentElement.dataset.theme === mode, theme);
      assert.equal(await page.evaluate(() => getComputedStyle(document.documentElement).colorScheme), theme);
    };
    const locale = () => el('html').getAttribute('lang');
    await page.goto(url);
    assert.equal(await locale(), 'vi');
    assert.equal(await el('html').getAttribute('data-preference'), 'system');
    assert.equal(await el('#trialNav a[href="#lot"]').textContent(), 'Xây tường');
    assert.equal(await el('#lotHeading').textContent(),
      'Đối chiếu khối lượng, tiến độ và chi phí công tác xây tường (4D/5D)');
    assert.match(await el('#cutFigures').textContent(), /Lỗ mở/);
    await expectTheme('dark');
    await page.emulateMedia({colorScheme: 'light'});
    await expectTheme('light');
    await choose('theme', 'dark');
    await expectTheme('dark');
    await page.emulateMedia({colorScheme: 'dark'});
    await page.emulateMedia({colorScheme: 'light'});
    await expectTheme('dark');
    await choose('language', 'en');
    await page.reload();
    assert.equal(await locale(), 'en');
    await expectTheme('dark');
    assert.equal(await el('h1').innerText(), 'Get started with AI');
    assert.equal(await el('#lotHeading').textContent(), 'Wall construction quantities, schedule and costs (4D/5D)');
    assert.match(await el('#cutFigures').textContent(), /Opening/i);
    assert.match(await el('#fieldArt').getAttribute('alt'), /AI illustration/i);
    assert.match(await el('#bbsDrawing').getAttribute('aria-label'), /centerline/i);
    assert.match(await el('#rcModel').getAttribute('aria-label'), /axonometric/i);
    assert.match(await el('#bcfFigures svg').first().getAttribute('aria-label'), /walls/i);
    assert(await el('.cover').evaluate(node => getComputedStyle(node, '::before').backgroundImage.startsWith('url(')));
    assert.match(await el('#bbsTotals').textContent(), /35\.738/);
    assert.match(await el('#bbsDrawing text').first().textContent(), /\d/);
    assert.match(await el('#fieldHeadline').textContent(), /4,800 × 3,000/);
    await el('#statement').fill('I am a site engineer');
    await el('#statement').press('Enter');
    assert.equal(await el('#role').inputValue(), 'vn-site-engineer');
    const note = 'Vị trí 12,5 m · never translate this';
    await el('#response').fill(note);
    await el('#steps [data-key="draft"]').click();
    await el('#draftForm summary').click();
    await el('#draftInputs input').first().fill('Nhận việc');
    await choose('language', 'vi');
    assert.equal(await el('#statement').inputValue(), 'I am a site engineer');
    assert.equal(await el('#draftInputs input').first().inputValue(), 'Nhận việc');
    assert.equal(await el('#draftForm').getAttribute('open'), '');
    assert.match(await el('#bbsTotals').textContent(), /35,738/);
    assert.match(await el('#bbsDrawing').getAttribute('aria-label'), /Đường tim/);
    await el('#steps [data-key="handover"]').click();
    assert.equal(await el('#response').inputValue(), note);
    await choose('language', 'en');
    assert.match(await el('#prompt').inputValue(), /Reply in English/);
    assert((await el('#prompt').inputValue()).includes(note));
    assert.equal(await el('#response').inputValue(), note);
    await el('#backRoles').click();
    await el('[data-role="vn-quantity-surveyor"]').click();
    assert.match(await el('#statement').inputValue(), /Quantity Surveyor/i);
    await el('#response').fill('No documents yet');
    await el('#next').click();
    assert.match(await el('#question').innerText(), /Who can provide/i);
    await el('#backRoles').click();

    // Exercise all roles and all eight steps, including the gated answer.
    const audit = await page.evaluate(async () => {
      let steps = 0;
      const problems = [];
      const tick = () => new Promise(resolve => queueMicrotask(resolve));
      const select = document.getElementById('role');
      for (const option of select.querySelectorAll('optgroup option')) {
        select.value = option.value;
        select.dispatchEvent(new Event('change'));
        for (const btn of document.querySelectorAll('#steps button')) {
          btn.click();
          await tick();
          if (btn.getAttribute('aria-pressed') !== 'true') problems.push(btn.dataset.key);
          for (const id of ['task', 'question', 'action', 'headline', 'prompt', 'response']) {
            const node = document.getElementById(id);
            const copy = id === 'prompt' ? node.value : id === 'response' ? node.placeholder : node.textContent;
            if (!copy || /[Ạ-ỹđĐ]/u.test(copy.replaceAll('Vườn Mây', ''))) problems.push([option.value, id, copy.slice(0, 75)]);
          }
          if (btn.dataset.key === 'practice') {
            const response = document.getElementById('response');
            response.value = 'Test response';
            response.dispatchEvent(new Event('input'));
          }
          steps++;
        }
      }
      return {steps, problems};
    });
    assert.equal(audit.steps, 304);
    assert.deepEqual(audit.problems, []);
    await el('#backRoles').click();
    await el('#search').fill('quantity surveyor');
    assert.match(await el('#results .hit').first().innerText(), /quantity surveyor/i);
    await el('#search').fill('');
    await el('[data-doc="docs/field.md"]').first().click();
    assert.match(await el('#readerText').innerText(), /English overview/);
    assert.equal(await el('#readerText [lang="vi"]').count(), 1);
    await el('#closeDoc').click();

    const widths = [320, 360, 390, 420, 506, 600, 768, 950, 951, 1101, 1251, 1440];
    for (const width of widths) {
      await page.setViewportSize({width, height: 850});
      const issues = await page.evaluate(async () => {
        const issues = [];
        for (const link of document.querySelectorAll('#trialNav a')) {
          link.click();
          await new Promise(requestAnimationFrame);
          if (document.documentElement.scrollWidth > innerWidth) issues.push(link.hash);
        }
        const bar = document.querySelector('.bar');
        if (bar.scrollWidth > bar.clientWidth + 1) issues.push('header');
        return issues;
      });
      assert.deepEqual(issues, [], 'Overflow at ' + width + ': ' + issues.join(', '));
    }
    await choose('theme', 'light');
    await page.emulateMedia({colorScheme: 'dark'});
    await expectTheme('light');
    await choose('theme', 'system');
    await expectTheme('dark');
    await choose('language', 'vi');
    await page.reload();
    assert.equal(await locale(), 'vi');
    assert.equal(await el('html').getAttribute('data-preference'), 'system');
    assert.deepEqual(await page.evaluate(() => Object.keys(localStorage).sort()),
      ['construction-skills.language', 'construction-skills.theme']);
    // A blocked localStorage must not prevent an in-memory language or theme change.
    await page.addInitScript(() => {
      Object.defineProperty(window, 'localStorage', {get() {throw new Error('Storage unavailable');}});
    });
    await page.reload();
    assert.equal(await locale(), 'vi');
    await choose('language', 'en');
    await choose('theme', 'light');
    await expectTheme('light');
    assert.equal(await locale(), 'en');
    assert.deepEqual(errors, []);
    console.log('Preferences OK: system, light, dark, vi/en, 304 steps, diagrams, drafts, local storage, 10 modules at 12 widths');
  } finally {
    await browser.close();
  }
}
main().catch(error => { console.error(error); process.exitCode = 1; });
