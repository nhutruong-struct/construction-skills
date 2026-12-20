// Run from the repo root with Playwright on NODE_PATH and Chrome installed.
// Pass .qa after the Python executable to keep downloads in .qa/learning17.
const {chromium} = require('playwright');
const assert = require('node:assert/strict');
const {execFileSync} = require('node:child_process');
const fs = require('node:fs');
const path = require('node:path');
const {pathToFileURL} = require('node:url');
const {clickDownload} = require('./download.js');

const steps = ['handover', 'audit', 'practice', 'feedback', 'draft', 'verify', 'handoff', 'readiness'];
const draftSteps = ['draft', 'verify', 'handoff'];
const exerciseSteps = ['practice', 'feedback'];

function pythonJson(python, code, input) {
  return JSON.parse(execFileSync(python, ['-B', '-X', 'utf8', '-c', code.join('\n')],
    {encoding: 'utf8', maxBuffer: 2 ** 24, input}));
}

function casesFromPython(python) {
  return pythonJson(python, [
    'import csv, io, json',
    'from examples.acceptance.roles import public_roles',
    'from servers import coach, start',
    'cases = {}',
    'for role, case in public_roles().items():',
    '    fields, draft = csv.reader(io.StringIO(case["pass"]["csv"]))',
    '    draft[3] = "MO"',
    '    profile = coach.profile(role)',
    '    cases[role] = dict(statement=case["statement"], title=case["title"], product=case["product"],',
    '                       fields=fields, draft=draft, exercise=profile["exercise"], answer=profile["answer"],',
    '                       cards={step: coach.step(role, step) for step in case["steps"]},',
    '                       notes={stage: start.build(role, stage) for stage in start.STAGES})',
    'modules = {skill: stage for stage, skill in start.STAGES.items()}',
    'print(json.dumps(dict(cases=cases, module_by_step={step: modules[skill] for step, skill in coach.FLOW.items()})))',
  ]);
}

async function main() {
  const python = process.argv[2] || '.venv/Scripts/python.exe';
  const qaDir = process.argv[3];
  const outputDir = qaDir && path.join(qaDir, 'learning17');
  const {cases, module_by_step: moduleByStep} = casesFromPython(python);
  assert.equal(Object.keys(cases).length, 38, 'Python role count');
  if (outputDir) {
    assert(fs.statSync(qaDir).isDirectory(), 'Expected an existing QA directory');
    fs.mkdirSync(outputDir, {recursive: true});
  }

  const browser = await chromium.launch({channel: process.env.CS_BROWSER || 'chrome', headless: true});
  try {
    const page = await browser.newPage({offline: true, acceptDownloads: true, locale: 'vi-VN'});
    page.setDefaultTimeout(5000);
    const errors = [];
    page.on('pageerror', error => errors.push(String(error)));
    await page.route(/^https?:/i, async route => {
      errors.push(route.request().url());
      await route.abort();
    });
    const el = id => page.locator('#' + id);
    const stepButton = step => el('steps').locator(`button[data-key="${step}"]`);
    const summary = id => el(id).locator(':scope > summary');
    const draftControls = el('draftInputs').locator('input, select');
    const csvDownloads = {};
    let noteCount = 0;

    async function download(id, filename, keepAs = filename) {
      const file = await clickDownload(page, el(id), filename);
      assert.equal(file.suggestedFilename(), filename);
      assert.equal(await file.failure(), null, filename);
      const bytes = fs.readFileSync(await file.path());
      if (outputDir) await file.saveAs(path.join(outputDir, keepAs));
      return bytes;
    }

    async function identify(role, entry) {
      await el('statement').fill(entry.statement);
      await el('find').click();
      assert.equal(await el('role').inputValue(), role, `${entry.statement} mapped to ${role}`);
      assert(await el('workspace').isVisible(), `${role} workspace`);
      assert(await el('matches').isHidden(), `${role} should not need clarification`);
      assert.equal(await el('headline').textContent(), entry.title, `${role} title`);
      assert.equal(await el('product').textContent(), entry.product, `${role} product`);
    }

    async function checkCard(role, step, entry) {
      const label = `${role}/${step}`;
      const expected = entry.cards[step];
      assert.equal(await el('steps').locator('[aria-pressed="true"]').getAttribute('data-key'), step, label);
      assert.equal(await el('progress').textContent(), `Bước ${steps.indexOf(step) + 1} / ${steps.length}`, label);
      assert(await el('task').isVisible(), `${label} task visibility`);
      assert.equal(await el('task').textContent(), expected.message, `${label} Python message`);
      assert.equal(await el('question').textContent(), expected.question, `${label} Python question`);
      assert.equal(await el('draftForm').isVisible(), draftSteps.includes(step), `${label} draft visibility`);
      const prompt = await el('prompt').inputValue();
      for (const part of [expected.message, expected.question, expected.guide]) {
        assert(prompt.includes(part), `${label} Python card text in AI prompt`);
      }
      assert.equal(prompt.includes(entry.answer), step === 'feedback', `${label} worked answer visibility`);
      assert.equal(prompt.includes(entry.exercise), step === 'practice', `${label} exercise visibility`);
      return prompt;
    }

    async function checkFullNote(role, module, entry) {
      const name = `${role}-${module}-day-du.md`;
      await summary('templates').click();
      const bytes = await download('full', name);
      const note = bytes.toString('utf8');
      assert(!note.includes(entry.answer), `${name} exposes the worked answer`);
      assert.equal(note.includes(entry.exercise), module === 'practice', `${name} exercise visibility`);
      assert(bytes.equals(Buffer.from(entry.notes[module], 'utf8')), `${name} differs from Python build()`);
      await summary('templates').click();
      noteCount++;
    }

    async function checkRole(role, entry, useFile) {
      await identify(role, entry);
      const notes = Object.fromEntries(steps.map(step => [step, `QA-${role}-${step} · Ghi chú kiểm thử`]));
      const practiceNotes = exerciseSteps.map(step => notes[step]);
      const checkedModules = new Set();
      const values = () => draftControls.evaluateAll(controls => controls.map(control => control.value));
      const feedback = stepButton('feedback');

      for (const step of steps) {
        if (step !== 'handover') await el('next').click();
        const prompt = await checkCard(role, step, entry);
        assert.equal(await el('response').inputValue(), '', `${role}/${step} opened with another step's note`);
        if (step === 'feedback') {
          assert(prompt.includes(notes.practice), `${role} feedback omitted learner's attempt`);
        }
        if (exerciseSteps.includes(step)) {
          assert(!prompt.includes(notes.handover) && !prompt.includes(entry.statement),
            `${role}/${step} leaked work context into the exercise`);
        } else {
          for (const note of practiceNotes) {
            assert(!prompt.includes(note), `${role}/${step} leaked exercise context into work`);
          }
        }
        const module = moduleByStep[step];
        if (!checkedModules.has(module)) {
          await checkFullNote(role, module, entry);
          checkedModules.add(module);
        }

        if (step === 'practice') {
          assert(await el('next').isDisabled(), `${role} advance should require an attempt`);
          assert(await feedback.isDisabled(), `${role} feedback should require an attempt`);
          await el('response').fill('   ');
          assert(await el('next').isDisabled() && await feedback.isDisabled(), `${role} whitespace opened feedback`);
        }
        await el('response').fill(notes[step]);
        if (step === 'practice') {
          assert(await el('next').isEnabled() && await feedback.isEnabled(), `${role} attempt did not unlock feedback`);
        }

        if (step === 'draft') {
          await summary('draftForm').click();
          assert.deepEqual(await values(), entry.fields.map(() => ''), `${role} exercise values in fresh draft`);
          assert(await el('saveDraft').isDisabled(), `${role} blank draft can be downloaded`);
          for (const [index, value] of entry.draft.entries()) {
            const control = draftControls.nth(index);
            if (index === 3) await control.selectOption(value);
            else await control.fill(value);
          }
          const workPrompt = await el('prompt').inputValue();
          const workRow = Object.fromEntries(entry.fields.map((field, i) => [field, entry.draft[i]]));
          const context = JSON.parse(workPrompt.split('\n\nGhi chú do tôi cung cấp\n').at(-1));
          assert.deepEqual(context['Dòng nháp chưa duyệt'], workRow, `${role} draft values in AI prompt`);
          for (const note of practiceNotes) assert(!workPrompt.includes(note), `${role} draft prompt leaked exercise`);
          const csv = await download('saveDraft', `${role}-nhap.csv`);
          csvDownloads[role] = csv.toString('base64');
          assert(!practiceNotes.some(note => csv.toString('utf8').includes(note)), `${role} draft CSV leaked exercise`);
        }
      }
      assert.deepEqual([...checkedModules].sort(), Object.keys(entry.notes).sort(), `${role} note stages`);

      const filename = `${role}-tiep-tuc.json`;
      const saved = await download('saveState', filename);
      const state = JSON.parse(saved);
      const {modeler, ...common} = state;
      assert.deepEqual(common, {version: 1, role, statement: entry.statement, step: 'readiness',
        answers: notes, draft: entry.draft, fields: entry.fields}, `${role} saved state`);
      assert.equal(Boolean(modeler), role === 'vn-bim-modeler', `${role} saved BIM Modeler state`);
      assert(!saved.toString('utf8').includes(entry.answer), `${role} saved state contains the worked answer`);

      await page.reload();
      assert(await el('workspace').isHidden(), `${role} restore must start without active session`);
      await summary('restore').click();
      if (useFile) {
        await el('loadFile').setInputFiles({name: filename, mimeType: 'application/json', buffer: saved});
        await el('resumeInfo').filter({hasText: 'Đã đọc thẻ.'}).waitFor();
      } else {
        await el('paste').fill(saved.toString('utf8'));
      }
      await el('resume').click();
      assert.equal(await el('role').inputValue(), role, `${role} restored role`);
      assert.equal(await el('statement').inputValue(), entry.statement, `${role} restored statement`);
      await checkCard(role, 'readiness', entry);
      assert.equal(await el('response').inputValue(), notes.readiness, `${role} restored current response`);
      const restored = await download('saveState', filename, `${role}-da-khoi-phuc.json`);
      assert.deepEqual(JSON.parse(restored), state, `${role} restored card differs from original`);
      await stepButton('draft').click();
      await summary('draftForm').click();
      assert.deepEqual(await values(), entry.draft, `${role} restored draft form`);
    }

    async function checkMissingSourceAndRoleSwitch() {
      await page.reload();
      await page.setViewportSize({width: 390, height: 900});
      const qs = 'vn-quantity-surveyor';
      const modeler = 'vn-bim-modeler';
      const handover = 'Chưa được bàn giao hồ sơ.';
      const attempt = 'QA-thieu-nguon · Đã ghi một dòng thử riêng.';
      await identify(qs, cases[qs]);
      await el('response').fill(handover);
      await el('next').click();
      assert.match(await el('task').textContent(), /Chưa có hồ sơ.*xin tài liệu/u);
      assert.match(await el('question').textContent(), /Ai có thể cung cấp mẫu đã kiểm và hồ sơ hiện hành/u);
      await el('next').click();
      await checkCard(qs, 'practice', cases[qs]);
      await el('response').fill(attempt);
      await stepButton('draft').click();
      await summary('draftForm').click();
      assert(await el('saveDraft').isDisabled(), 'Missing source should leave the draft empty');
      await el('role').selectOption(modeler);
      assert.equal(await el('statement').inputValue(), '', 'Old introduction retained on role switch');
      assert.equal(await el('headline').textContent(), cases[modeler].title);
      assert.equal(await el('response').inputValue(), '', 'Old handover note leaked into the new role');
      await stepButton('practice').click();
      assert.equal(await el('response').inputValue(), '', 'Old attempt leaked into the new role');
      assert(await stepButton('feedback').isDisabled(), 'Old attempt unlocked feedback for another role');
      await identify(qs, cases[qs]);
      assert.equal(await el('response').inputValue(), handover, 'Switching roles lost the original handover');
      await stepButton('practice').click();
      assert.equal(await el('response').inputValue(), attempt, 'Switching roles lost the original attempt');
    }

    await page.goto(pathToFileURL(path.resolve('index.html')).href);
    assert.deepEqual(await el('role').locator('optgroup option').evaluateAll(options =>
      options.map(option => option.value).sort()), Object.keys(cases).sort(), 'Page role choices');
    assert.deepEqual(await el('steps').locator('button').evaluateAll(buttons =>
      buttons.map(button => button.dataset.key)), steps, 'Page step sequence');
    for (const [i, [role, entry]] of Object.entries(cases).entries()) await checkRole(role, entry, i % 2 === 0);

    const rows = pythonJson(python, [
      'import base64, csv, io, json, sys',
      'print(json.dumps({role: list(csv.reader(io.StringIO(base64.b64decode(data).decode("utf-8-sig"))))',
      '                  for role, data in json.load(sys.stdin).items()}))',
    ], JSON.stringify(csvDownloads));
    for (const [role, entry] of Object.entries(cases)) {
      assert.deepEqual(rows[role], [entry.fields, entry.draft], `${role} draft CSV read independently in Python`);
    }
    await checkMissingSourceAndRoleSwitch();
    await page.reload();
    await el('statement').fill('Tôi là thợ sắt');
    await el('find').click();
    assert.equal(await el('role').inputValue(),'vn-foreman');
    assert.equal(await el('crewPicker').inputValue(),'vn-rebar-worker');
    const crews=await el('catalog').evaluate(node=>JSON.parse(node.textContent).crews);
    assert.equal(Object.keys(crews).length,11);
    for(const [key,item] of Object.entries(crews)){
      await el('crewPicker').selectOption(key);
      assert.equal((await download('crewFile',key+'.md')).toString(),item.text);
      assert.equal((await download('crewLog',key+'.csv')).toString(),'\ufeff'+item.csv);
      if(!item.tool)continue;
      const saved={version:1,role:key,step:'draft',answers:{},statement:'Tổ thi công',
        fields:item.fields,draft:item.fields.map((_,i)=>i===0?'DEMO-01':i===3?'MO':'')};
      await page.reload();
      await summary('restore').click();
      await el('paste').fill(JSON.stringify(saved));
      await el('resume').click();
      assert.equal(await el('role').inputValue(),'vn-foreman');
      assert.equal(await el('crewPicker').inputValue(),key);
      assert.equal(await draftControls.first().inputValue(),'DEMO-01');
    }
    assert.deepEqual(errors, []);
    console.log(`Learning offline OK: 38 roles × 8 steps, ${noteCount} byte-matched notes, ` +
      '38 restored cards and draft CSVs, missing source and role switch');
  } finally {
    await browser.close();
  }
}

main().catch(error => { console.error(error); process.exitCode = 1; });
