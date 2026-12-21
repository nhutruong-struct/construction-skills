// node tests/navigation_page.cjs .venv/Scripts/python.exe
// Requires Chrome and Playwright. Reads the built local file with networking disabled.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const {execFileSync} = require('node:child_process');
const {pathToFileURL} = require('node:url');
const {clickDownload} = require('./download.js');
const {chromium} = require('playwright');

async function main() {
  const browser = await chromium.launch({channel: process.env.CS_BROWSER || 'chrome', headless: true});
  try {
    const file = pathToFileURL(path.resolve('index.html')).href;
    const errors = [];
    const page = await browser.newPage({offline: true, viewport: {width: 1440, height: 910}});
    const el = id => page.locator('#' + id);
    const tabs = page.locator('#groupTabs button');
    const trial = id => page.locator('#trialNav a[href="#' + id + '"]');
    page.setDefaultTimeout(6000);
    page.on('pageerror', e => errors.push(e.message));
    page.on('request', r => { if (/^https?:/.test(r.url())) errors.push(r.url()); });
    await page.goto(file);
    assert.deepEqual(await page.evaluate(() => {
      const missing = [...document.querySelectorAll('a[href^="#"]')].filter(a => !document.getElementById(a.hash.slice(1)));
      const duplicates = [...document.querySelectorAll('[id]')].filter(el => document.getElementById(el.id) !== el);
      return [...missing, ...duplicates].map(e => e.outerHTML.slice(0, 100));
    }), []);

    // The logo returns to the start view: no role, an empty statement and no fragment.
    const startView = () => page.evaluate(() => [document.body.classList.contains('active'),
      document.getElementById('workspace').hidden, document.getElementById('statement').value, location.hash]);
    await page.getByRole('button', {name: 'QS thầu phụ'}).click();
    assert.deepEqual(await startView(), [true, false, await el('statement').inputValue(), ''], 'Example opens a role');
    await page.locator('.siteHeader .logo').click();
    assert.deepEqual(await startView(), [false, true, '', ''], 'Logo restores the start view');

    const names = await el('role').locator('optgroup option').evaluateAll(opts => Object.fromEntries(
      opts.map(o => [o.value, o.label])));
    assert.equal(Object.keys(names).length, 38);
    assert.equal(await el('roleGrid').locator('button').count(), 8);
    // A suggestion must be clickable even where it covers examples and category filters.
    const input = el('statement');
    const list = el('roleSuggestions');
    for (const width of [375, 820, 1440]) {
      await page.setViewportSize({width, height: 830});
      await input.fill('bim');
      assert.equal(await input.getAttribute('aria-expanded'), 'true');
      assert(await list.locator('[role=option]').count() >= 5);
      for (const row of await list.locator('[role=option]').all()) {
        await row.scrollIntoViewIfNeeded();
        assert(await row.evaluate(item => {
          const r = item.getBoundingClientRect();
          return [0.2, 0.5, 0.8].every(x => item.contains(document.elementFromPoint(
            r.left + r.width * x, r.top + r.height / 2)));
        }), 'Obscured role suggestion at ' + width);
      }
      await input.press('ArrowDown');
      const selected = list.locator('[aria-selected=true]');
      assert.equal(await input.getAttribute('aria-activedescendant'), await selected.getAttribute('id'));
      await input.press('Escape');
      assert.equal(await input.getAttribute('aria-expanded'), 'false');
      assert.equal(await input.getAttribute('aria-activedescendant'), null);
      assert.equal(await input.inputValue(), 'bim');
      await input.fill('ky su hien truong');
      await input.press('ArrowDown');
      await input.press('Enter');
      assert.equal(await el('role').inputValue(), 'vn-site-engineer');
      assert(await list.isHidden());
      await el('backRoles').click();
      await input.fill('quantity surv');
      await list.locator('#suggest-vn-quantity-surveyor').click();
      assert.equal(await el('role').inputValue(), 'vn-quantity-surveyor');
      await el('backRoles').click();
    }
    await input.fill('BIM');
    await input.press('Enter');
    assert(await list.isHidden());
    assert(await el('matches').isVisible(), 'Enter alone should keep ambiguous routing');
    await input.fill('');
    const seen = [];
    for (let i = 1; i < await tabs.count(); i++) {
      await tabs.nth(i).click();
      const ids = await el('roleGrid').locator('button').evaluateAll(items => items.map(b => b.dataset.role));
      for (const id of ids) {
        await page.locator('#roleGrid button[data-role="' + id + '"]').click();
        assert.equal(await el('role').inputValue(), id);
        assert.equal(await el('headline').textContent(), names[id]);
        await el('backRoles').click();
        assert(await el('intro').isVisible());
        assert.equal(await tabs.nth(i).getAttribute('aria-pressed'), 'true');
        seen.push(id);
      }
    }
    assert.deepEqual(seen.sort(), Object.keys(names).sort());
    await tabs.first().click();
    const zip = await clickDownload(page, page.locator('header .download'), 'vn-nhan-viec.zip');
    assert.equal(zip.suggestedFilename(), 'vn-nhan-viec.zip');
    assert.deepEqual(fs.readFileSync(await zip.path()), execFileSync(process.argv[2] || 'python',
      ['-B', '-c', 'import sys; from servers.bundle import build_bundle; sys.stdout.buffer.write(build_bundle())'],
      {maxBuffer: 2 ** 24}));

    // The AI illustration must never replace a capture in the evidence download.
    for (const year of ['2024', '2025']) {
      await page.locator('[data-host-test="' + year + '"]').click();
      await el('fieldArt').evaluate(img => img.decode());
      assert(await el('fieldArt').isVisible());
      assert(await el('fieldImage').isHidden());
      assert.equal(await el('fieldArtButton').getAttribute('aria-pressed'), 'true');
      assert.equal(await el('fieldYear').textContent(), 'Ảnh gốc ' + year);
      const capture = await clickDownload(page, el('fieldFile'), 'AutoCAD-' + year + '-CS06.png');
      const expected = fs.readFileSync('templates/field-' + year + '.png');
      assert.equal(capture.suggestedFilename(), 'AutoCAD-' + year + '-CS06.png');
      assert.deepEqual(fs.readFileSync(await capture.path()), expected);
      await el('fieldImageButton').click();
      assert(await el('fieldArt').isHidden());
      assert(await el('fieldImage').isVisible());
      assert.equal(await el('fieldImage').getAttribute('src'), 'data:image/png;base64,' + expected.toString('base64'));
      assert((await el('fieldCaption').innerText()).includes('AutoCAD ' + year));
      await el('fieldArtButton').click();
      assert(await el('fieldArt').isVisible());
      assert(await el('fieldCaption').isHidden());
    }
    for (const id of ['revit', 'navis']) {
      await page.locator('[data-host-test="' + id + '"]').click();
      assert(await el('fieldModes').isHidden());
      assert(await el('fieldVisual').isVisible());
      assert(await el('fieldCaption').isVisible());
    }
    await page.locator('[data-host-test="2024"]').click();

    const summary = page.locator('#siteNav summary').first();
    await summary.click();
    assert(await el('practiceLinks').isVisible());
    await page.keyboard.press('Escape');
    assert(await el('practiceLinks').isHidden());
    assert(await summary.evaluate(s => s === document.activeElement));
    await summary.click();
    await el('statement').click();
    assert(await el('practiceLinks').isHidden());
    const ids = await el('trialNav').locator('a').evaluateAll(links => links.map(a => a.hash.slice(1)));
    assert.equal(ids.length, 10);
    async function checkTrial(id) {
      await el(id).waitFor({state: 'visible'});
      assert.equal(new URL(page.url()).hash, '#' + id);
      assert.equal(await trial(id).getAttribute('aria-current'), 'location');
      assert.equal(await page.locator('#practice > .major:visible').count(), 1);
    }
    await trial('stock').click();
    await trial('bbs').click();
    await page.goBack();
    await checkTrial('stock');
    await page.goForward();
    await checkTrial('bbs');
    await page.goto(file + '#openingDemo');
    await page.reload();
    await el('openingDemo').waitFor({state: 'visible'});
    assert.equal(await trial('lot').getAttribute('aria-current'), 'location');
    await page.goto(file + '#bbs');
    await page.reload();
    await checkTrial('bbs');
    await page.locator('button[data-role="vn-quantity-surveyor"]').click();
    await el('roleDemo').click();
    await checkTrial('workflows');
    assert.equal(await page.locator('#tradeChoices [aria-pressed=true]').getAttribute('data-trade'), 'D');
    await el('backRoles').click();

    const widths = [320, 375, 390, 600, 768, 820, 950, 1024, 1280, 1440];
    async function checkButtonInsets(width) {
      const gaps = await el('find').evaluate(button => {
        const b = button.getBoundingClientRect(), frame = button.parentElement.getBoundingClientRect();
        return [b.top - frame.top, frame.right - b.right, frame.bottom - b.bottom];
      });
      assert(Math.max(...gaps) - Math.min(...gaps) < 0.5, 'Start button insets at ' + width + ': ' + gaps);
    }
    await el('role').selectOption('vn-bim-modeler');
    const stage = el('bimStage');
    const border = await stage.evaluate(e => getComputedStyle(e).borderColor);
    await el('action').focus();
    await page.keyboard.press('Tab');
    assert(await stage.evaluate(e => e === document.activeElement));
    const focused = await stage.evaluate(e => {
      const s = getComputedStyle(e);
      return [s.borderColor, s.borderWidth, s.outlineStyle, s.outlineOffset, s.boxShadow];
    });
    assert.notEqual(focused[0], border);
    assert.deepEqual(focused.slice(1), ['1px', 'none', '0px', 'none']);
    await page.keyboard.press('ArrowDown');
    assert.equal(await stage.evaluate(e => e.selectedIndex), 1);
    await page.keyboard.press('Tab');
    assert(await page.locator('#bimChecks input').first().evaluate(e => e === document.activeElement));
    for (const width of widths) {
      await page.setViewportSize({width, height: 830});
      await checkButtonInsets(width);
      const issues = await page.evaluate(() => {
        const issues = [];
        for (const field of document.querySelectorAll('select')) {
          const style = getComputedStyle(field);
          if (style.appearance !== 'none' || style.backgroundImage === 'none' ||
              !style.backgroundPositionX.includes('px') || parseFloat(style.paddingRight) < 30)
            issues.push(field.id || 'draft');
        }
        for (const link of document.querySelectorAll('#workspace aside a:not([hidden])')) {
          if (link.textContent.endsWith('↓') || getComputedStyle(link, '::after').content === 'none' ||
              link.scrollWidth > link.clientWidth) issues.push(link.id);
        }
        return issues;
      });
      assert.deepEqual(issues, [], 'Role controls at ' + width);
    }
    await page.emulateMedia({forcedColors: 'active'});
    assert(await stage.evaluate(e => getComputedStyle(e).appearance !== 'none' && getComputedStyle(e).backgroundImage === 'none'));
    await page.emulateMedia({forcedColors: 'none'});
    await el('backRoles').click();
    for (const width of widths) {
      await page.setViewportSize({width, height: 830});
      await checkButtonInsets(width);
      await page.evaluate(() => scrollTo(0, 0));
      // The header always offers the source repository, and it stays inside the viewport.
      const repo = await page.evaluate(() => {
        const a = document.getElementById('repoLink'), r = a.getBoundingClientRect();
        return [a.getAttribute('href'), a.target, a.rel, r.width > 0 && r.left >= 0 && r.right <= innerWidth + 0.5, document.documentElement.scrollWidth <= innerWidth];
      });
      assert.deepEqual(repo, ['https://github.com/nhutruong-struct/construction-skills', '_blank', 'noopener', true, true], 'Repository link at ' + width);
      if (width <= 950) {
        await el('menuToggle').click();
        await summary.click();
        await page.keyboard.press('Escape');
        assert(await el('siteNav').isVisible());
        await page.keyboard.press('Escape');
        assert(await el('siteNav').isHidden());
        await el('menuToggle').click();
      }
      await summary.click();
      await page.locator('#practiceLinks a[href="#navis"]').click();
      await checkTrial('navis');
      assert(await el('practiceLinks').isHidden());
      if (width <= 680) {
        // Phones: the practice tabs scroll in one row and a direct link brings its tab into view;
        // no field is under 16px, or iOS Safari zooms into it on focus.
        await page.evaluate(() => { document.getElementById('trialNav').scrollLeft = 0; location.hash = '#lot'; });
        await checkTrial('lot');
        const phone = await page.evaluate(() => {
          const strip = document.getElementById('trialNav'), s = strip.getBoundingClientRect();
          const rows = new Set([...strip.children].map(a => Math.round(a.getBoundingClientRect().top))).size;
          const c = strip.querySelector('[aria-current]').getBoundingClientRect();
          const small = [...document.querySelectorAll('input:not([type=checkbox],[type=radio],[type=file]),select,textarea')]
            .filter(f => parseFloat(getComputedStyle(f).fontSize) < 16).map(f => f.id || f.name);
          return [rows, c.left >= s.left - 1 && c.right <= s.right + 1, small];
        });
        assert.deepEqual(phone, [1, true, []], 'Phone layout at ' + width);
      }
      if (width === 375) {
        // Code blocks keep readable contrast, and reader tables wrap at spaces instead of
        // breaking words letter by letter (they scroll sideways when too wide).
        const faint = await page.evaluate(() => {
          const lum = c => { const [r, g, b] = c.match(/[\d.]+/g).map(Number); return (0.2126 * r + 0.7152 * g + 0.0722 * b) / 255; };
          return [...document.querySelectorAll('pre')].filter(p => {
            const s = getComputedStyle(p);
            return !s.backgroundColor.startsWith('rgba(0, 0, 0, 0') && Math.abs(lum(s.color) - lum(s.backgroundColor)) < 0.4;
          }).map(p => p.id || p.className || 'pre');
        });
        assert.deepEqual(faint, [], 'Low-contrast code blocks');
        const broken = await page.evaluate(() => {
          document.querySelector('[data-doc="docs/assignments.md"]').click();
          const canvas = document.createElement('canvas').getContext('2d');
          const words = [];
          for (const cell of document.querySelectorAll('#reader td,#reader th')) {
            const s = getComputedStyle(cell);
            canvas.font = `${s.fontWeight} ${s.fontSize} ${s.fontFamily}`;
            const room = cell.clientWidth - parseFloat(s.paddingLeft) - parseFloat(s.paddingRight) + 1;
            const clone = cell.cloneNode(true);
            clone.querySelectorAll('code').forEach(c => c.remove());
            words.push(...clone.textContent.split(/[\s/-]+/).filter(w => w && canvas.measureText(w).width > room));
          }
          document.getElementById('reader').close();
          return words;
        });
        assert.deepEqual(broken, [], 'Reader table words broken at 375');
      }
      for (const id of ids) {
        await trial(id).click();
        await checkTrial(id);
        assert.equal(await page.evaluate(() => document.documentElement.scrollWidth), width, id + ' overflow at ' + width);
      }
    }
    assert.deepEqual(errors, []);
    console.log('Navigation offline OK: 38 role cards, ZIP, menus, direct links and history, 10 modules at 10 widths');
  } finally {
    await browser.close();
  }
}
main().catch(err => { console.error(err); process.exitCode = 1; });
