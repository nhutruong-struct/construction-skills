// Playwright against the generated local page. No network and no user profile.
const assert = require('node:assert/strict');
const path = require('node:path');
const {pathToFileURL} = require('node:url');
const {clickDownload} = require('./download.js');
const {readFile} = require('node:fs/promises');
const {chromium} = require('playwright');

async function main(){
  const browser = await chromium.launch({channel: process.env.CS_BROWSER || 'chrome',headless:true});
  try{
    const page = await browser.newPage({offline:true,acceptDownloads:true,viewport:{width:1366,height:900}});
    const errors=[];
    page.on('pageerror', e => errors.push(e.message));
    page.on('request', r => {if(/^https?:/i.test(r.url())) errors.push(r.url())});
    page.setDefaultTimeout(15000);
    const el = id => page.locator('#'+id);
    await page.goto(pathToFileURL(path.resolve('index.html')).href+'#reviews');
    await el('reviews').waitFor({state:'visible'});
    const data=JSON.parse(await el('catalog').textContent());
    const proof=JSON.parse(await readFile('examples/workbench/professional-results.json','utf8'));
    assert.deepEqual(data.professionalProof,proof);
    assert.equal(Object.keys(proof.roles).length,36);
    assert.equal(await el('auditRole').locator('option').count(),36);
    const tasks=[...data.workbench,...data.extendedCases];
    assert.equal(Object.keys(data.workbenchCommands).length,tasks.length+Object.keys(data.workbenchVariants).length);
    await el('reviewHub').locator('summary').click();
    assert(await el('reviewHubCommand').isVisible());
    assert((await el('reviewPrepare').innerText()).includes('examples.workbench.prepare'));
    assert(tasks.length>=14);
    let downloads=0;
    async function verifyJson(id,key,part,expected){
      const raw=await download(id);
      assert.deepEqual(raw,Buffer.from(data.reviewFiles[key][part],'utf8'),key+' '+part);
      assert.deepEqual(JSON.parse(raw.toString()),expected);
    }
    async function download(id){
      // Chrome can throttle a burst of ten downloads from the same document.
      // Pace real, independent click events like the other file:// review tests.
      if(downloads)await page.waitForTimeout(155);
      await el(id).evaluate(e=>e.scrollIntoView({block:'center',behavior:'instant'}));
      const file=await clickDownload(page,el(id)).catch(async error=>{
        console.error('Failed download',id,downloads,await el('reviewTask').inputValue(),errors);
        throw error;
      });
      const raw=await readFile(await file.path());
      downloads++;
      return raw;
    }
    await el('inboxDesk').locator('summary').click();
    for(const [fmt,info] of Object.entries(data.inbox.imports)){
      await el('batchFormat').selectOption(fmt);
      assert.match(await el('batchOrigin').innerText(),/145.*m²/);
      assert.match(await el('batchChanges').innerText(),/600 → 620/);
      assert.deepEqual(await download('batchDownload'),Buffer.from(info.zip,'base64'));
    }
    for(const [i,item] of data.inbox.matrix.entries()){
      await el('matrixStage').selectOption(String(i));
      assert((await el('matrixState').innerText()).startsWith(i===2?'3 / 3':'2 / 3'));
      await verifyJson('matrixInput','standards-'+i,'packet',item.packet);
      await verifyJson('matrixDownload','standards-'+i,'result',item.result);
      assert.deepEqual(await download('matrixCSV'),Buffer.from(item.csv,'base64'));
      assert.deepEqual(await download('matrixExcel'),Buffer.from(item.workbook,'base64'));
    }
    assert.equal(data.evidenceCases.length,8);
    for(const record of data.evidenceCases){
      await el('evidenceSelect').selectOption(record.code);
      assert.equal(await el('evidenceSummary').innerText(),record.vi);
      await verifyJson('evidencePacket',record.code,'packet',record.packet);
      await verifyJson('evidenceResult',record.code,'result',record.result);
    }
    assert.equal(await el('reviewJob').locator('option').count(),Object.keys(data.roles).length+1+Object.values(data.crews).filter(c=>c.tool).length);
    const crewLogs=Object.fromEntries(Object.entries(data.crews).filter(([,v])=>v.tool));
    assert.equal(Object.keys(crewLogs).length,6);
    for(const [role,info] of Object.entries({...data.roles,...crewLogs})){
      await el('reviewJob').selectOption(role);
      const actual=await el('reviewTask').locator('option').evaluateAll(options=>options.map(o=>o.value));
      const expected=tasks.filter(t=>!t.roles.length||t.roles.includes(role)).map(t=>t.name);
      assert.deepEqual(actual.sort(),expected.sort(),role);
      const alt=data.workbenchVariants[role];
      const record=proof.roles[role];
      if(!record){
        assert.equal(await el('reviewTask').inputValue(),data.positions[role].tool);
        const sample=tasks.find(t=>t.name===data.positions[role].tool);
        assert(info.cards.draft.skills.includes(sample.skill));
        await verifyJson('reviewPacket',sample.name,'packet',sample.packet);
        await verifyJson('reviewResult',sample.name,'result',sample.result);
        continue;
      }
      assert.equal(await el('reviewTask').inputValue(),record.tool);
      assert.equal(await el('auditRole').inputValue(),role);
      assert.equal(await el('auditAsk').innerText(),record.ask);
      assert.equal(await el('auditReviewer').innerText(),record.reviewer);
      assert((await el('auditCommand').innerText()).includes('--role '+role+' '));
      assert.equal(await el('auditChecks').locator('details').count(),6);
      assert.deepEqual(await el('auditChecks').locator('pre').evaluateAll(nodes=>nodes.map(n=>JSON.parse(n.textContent))),
                       record.checks.map(c=>c.expected));
      assert.deepEqual(JSON.parse((await download('auditGet')).toString()),{synthetic:true,...record});
      for(const t of tasks.filter(t=>actual.includes(t.name))){
        const spec=alt?.name===t.name?alt:t;
        assert((info.skills||info.cards.draft.skills).includes(spec.skill),role+' '+spec.skill);
      }
      if(alt){
        await el('reviewTask').selectOption(alt.name);
        const alias=role==='vn-site-storekeeper'?role+'-transfer':role;
        assert.equal(await el('reviewHubCommand').innerText(),data.workbenchCommands[alias].command);
        assert(data.workbenchCommands[alias].command.includes('requests/'+alias+'.json'));
        assert.equal(await el('reviewTask').inputValue(),alt.name);
        assert.equal(await el('reviewName').innerText(),alt.title);
        assert.equal(await el('reviewAsk').innerText(),alt.ask);
        await verifyJson('reviewPacket',role,'packet',alt.packet);
        await verifyJson('reviewResult',role,'result',alt.result);
        assert((await download('reviewCsv')).equals(Buffer.from(alt.csv,'base64')));
        assert((await download('reviewBook')).equals(await readFile(path.join('examples/workbench/books',role+'.xlsx'))));
      }
    }
    await el('auditRole').selectOption('vn-planning-engineer');
    await el('auditOpen').click();
    assert.equal(await el('reviewTask').inputValue(),'progress_quantity_track');
    await el('auditJump').click();
    assert.equal(await page.evaluate(()=>document.activeElement.id),'auditHeading');
    await el('auditChecks').locator('summary').nth(2).press('Enter');
    assert(await el('auditChecks').locator('pre').nth(2).isVisible());
    await el('auditPaths').click();
    assert(await el('auditJobView').isHidden());
    assert.equal(await el('auditPaths').getAttribute('aria-pressed'),'true');
    for(const route of proof.paths){
      await el('auditRoute').selectOption(String(route.id));
      assert.equal(await el('auditChange').innerText(),route.change);
      assert.equal(await el('auditSteps').locator('li').count(),route.steps.length);
      assert.equal(await el('auditDiff').locator('tr').count(),Object.keys(route.before).length);
      assert.equal(await el('auditDiff').locator('[data-changed="true"]').count(),
                   Object.keys(route.before).filter(k=>route.before[k]!==route.after[k]).length);
      assert.deepEqual(JSON.parse((await download('auditDownload')).toString()),
                       {synthetic:true,path:route,calls:proof.calls.filter(c=>c.path_id===route.id)});
    }
    await el('auditRoute').selectOption('1');
    if(process.env.CS_REVIEW_PREVIEW){
      await el('auditDesk').evaluate(e=>e.scrollIntoView({block:'start',behavior:'instant'}));
      await page.screenshot({path:path.join(process.env.CS_REVIEW_PREVIEW,'proof.png')});
    }
    await el('auditJobs').click();
    await el('reviewJob').selectOption('');
    for(const t of tasks){
      await el('reviewTask').selectOption(t.name);
      assert.equal(await el('reviewName').innerText(),t.title);
      const command=Object.values(data.workbenchCommands).find(item=>item.name===t.name&&item.primary);
      assert.equal(await el('reviewHubCommand').innerText(),command.command);
      assert(command.command.includes(' @hub call '+t.name+' '));
      assert(command.command.includes(' @hub call read_report '));
      assert.equal(command.command.includes(' @hub show-preview '),command.mode==='plan_and_approve');
      assert.equal(await el('reviewAsk').innerText(),t.ask);
      assert((await el('reviewCommand').innerText()).includes(t.name+'.packet.json'));
      assert.equal(await el('reviewRows').locator('article').count(),t.result.rows.length);
      const rowTrace=el('reviewRows').locator('details').first();
      if(await rowTrace.count()){
        await rowTrace.locator('summary').click();
        assert(await rowTrace.locator('dd').first().isVisible());
      }
      await el('reviewPending').check();
      assert.equal(await el('reviewRows').locator('article').count(),t.output.pending);
      await el('reviewPending').uncheck();
      await verifyJson('reviewPacket',t.name,'packet',t.packet);
      await verifyJson('reviewResult',t.name,'result',t.result);
      assert((await download('reviewCsv')).equals(Buffer.from(t.csv,'base64')));
      assert((await download('reviewBook')).equals(await readFile(path.join('examples/workbench/books',t.name+'.xlsx'))));
    }
    await el('reviewTask').selectOption('project_controls_report');
    if(process.env.CS_REVIEW_PREVIEW)await page.screenshot({path:path.join(process.env.CS_REVIEW_PREVIEW,'controls.png')});
    await el('languageMenu').locator('summary').click();
    await page.locator('button[data-language="en"]').click();
    for(const [role,t] of Object.entries(data.workbenchVariants)){
      await el('reviewJob').selectOption(role);
      await el('reviewTask').selectOption(t.name);
      assert.equal(await el('reviewName').innerText(),t.en);
      for(const id of ['reviewFirst','reviewAsk','reviewMetrics']){
        const s=await el(id).innerText();
        assert(!/[Ạ-ỹđĐ]/u.test(s),s);
      }
    }
    await el('reviewJob').selectOption('');
    for(const t of tasks){
      await el('reviewTask').selectOption(t.name);
      assert.equal(await el('reviewName').innerText(),t.en);
      for(const id of ['reviewFirst','reviewAsk','reviewMetrics','reviewState','reviewMode','reviewHubCopy']){
        const copy=await el(id).innerText();
        assert(!/[Ạ-ỹđĐ]/u.test(copy),id+' '+copy);
      }
    }
    for(const record of data.evidenceCases){
      await el('evidenceSelect').selectOption(record.code);
      assert.equal(await el('evidenceSummary').innerText(),record.en);
    }
    for(const stage of ['0','1','2']){
      await el('matrixStage').selectOption(stage);
      const copy=await el('inboxDesk').innerText();
      assert(!/[Ạ-ỹđĐ]/u.test(copy),copy);
    }
    assert.equal(await el('auditHeading').innerText(),'Verification by role');
    for(const role of Object.keys(proof.roles)){
      await el('auditRole').selectOption(role);
      for(const id of ['auditAsk','auditReviewer','auditChecks']){
        const copy=await el(id).locator('p,summary,h5').allTextContents();
        const content=copy.length?copy.join(' '):await el(id).innerText();
        assert(!/[Ạ-ỹđĐ]/u.test(content),role+' '+content);
      }
    }
    await el('auditPaths').click();
    for(const route of proof.paths){
      await el('auditRoute').selectOption(String(route.id));
      const content=await el('auditPathView').innerText();
      assert(!/[Ạ-ỹđĐ]/u.test(content),content);
    }
    await page.emulateMedia({colorScheme:'dark'});
    await page.waitForFunction(()=>document.documentElement.dataset.theme==='dark');
    for(const width of [320,390,768,900,1366]){
      await page.setViewportSize({width,height:800});
      for(const tab of ['auditPaths','auditJobs']){
      await el(tab).click();
      if(width===390&&tab==='auditJobs'&&process.env.CS_REVIEW_PREVIEW){
        await el('auditDesk').evaluate(e=>e.scrollIntoView({block:'start',behavior:'instant'}));
        await page.screenshot({path:path.join(process.env.CS_REVIEW_PREVIEW,'proof-mobile.png')});
      }
      const failures=await page.evaluate(()=>{
        const result=[];
        for(const element of document.querySelectorAll('#reviews, #reviews section, #reviews button, #reviewCommand, #auditCommand, #auditChecks, #auditSteps, #auditDiff')){
          if(element.scrollWidth>element.clientWidth+2)result.push([element.id||element.className,element.scrollWidth,element.clientWidth]);
        }
        return result;
      });
      assert.deepEqual(failures,[],tab+' '+width);
      }
    }
    assert.equal(downloads,293+4*(tasks.length-47)+2*Object.keys(data.positions).length);
    await page.goto(pathToFileURL(path.resolve('index.html')).href+'#home');
    await el('role').selectOption('vn-shopdrawing-engineer');
    await el('roleReview').click();
    assert.equal(await el('reviewJob').inputValue(),'vn-shopdrawing-engineer');
    assert.equal(await el('reviewTask').inputValue(),'shopdrawing_package_review');
    assert.deepEqual(errors,[]);
    console.log('Professional exercises: '+tasks.length+' tools, '+downloads+' byte/content-verified downloads, VI/EN, 5 widths.');
  }finally{await browser.close()}
}
main().catch(e=>{console.error(e);process.exitCode=1});
