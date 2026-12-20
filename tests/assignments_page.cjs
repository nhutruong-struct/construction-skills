// Offline revision desk. Inspect real downloads and keep project files out of the browser.
const assert = require('node:assert/strict');
const path = require('node:path');
const {pathToFileURL} = require('node:url');
const {clickDownload} = require('./download.js');
const {readFile} = require('node:fs/promises');
const {chromium} = require('playwright');

async function main(){
  const browser=await chromium.launch({channel: process.env.CS_BROWSER || 'chrome',headless:true});
  try{
    const page=await browser.newPage({offline:true,acceptDownloads:true,viewport:{width:1366,height:900}});
    const errors=[];
    page.on('pageerror',e=>errors.push(e.message));
    page.on('request',r=>{if(/^https?:/i.test(r.url()))errors.push(r.url())});
    const el=id=>page.locator('#'+id);
    await page.goto(pathToFileURL(path.resolve('index.html')).href+'#reviews');
    await el('assignmentJump').click();
    const catalog=JSON.parse(await el('catalog').textContent());
    const data=catalog.assignments;
    assert.equal(data.length,await el('assignmentSelect').locator('option').count());
    const tabs=el('assignmentStages').locator('button');
    let downloads=0,stages=0;
    async function download(id){
      if(downloads)await page.waitForTimeout(160);
      const file=await clickDownload(page,el(id));
      const bytes=await readFile(await file.path());
      downloads++;
      return bytes;
    }
    for(const job of data){
      await el('reviewJob').selectOption(job.role);
      assert.equal(await el('assignmentSelect').inputValue(),job.code);
      assert.equal(await el('assignmentTitle').innerText(),job.title);
      assert.equal(await el('assignmentFirst').innerText(),job.first);
      assert.equal(await el('assignmentNote').innerText(),job.copy.note[0]);
      for(const [i,stage] of job.stages.entries()){
        await tabs.nth(i).click();
        assert.equal(await tabs.nth(i).getAttribute('aria-pressed'),'true');
        assert.equal(await el('assignmentExpected').locator('dd').count(),Object.keys(stage.expected).length);
        const detail=JSON.parse(await el('assignmentDetail').textContent());
        assert(detail.original.length>0);
        for(const {location,row} of detail.original) assert.equal(location.row_id,row.id);
        assert((await el('assignmentCmd').innerText()).includes(job.code+'-'+stage.id+'.packet.json'));
        assert.equal(await el('assignmentPdf').isVisible(),job.code==='R36');
        if(job.code==='R36'){
          const source=stage.packet.assets[stage.packet.args.source_id];
          const sheet=stage.packet.assets[source.sources.pdfs.asset_id].rows.find(r=>r.sheet_id==='S-01');
          const actual=await download('assignmentPdf');
          assert.deepEqual(actual,Buffer.from(sheet.content_b64,'base64'));
          assert.equal(actual.subarray(0,5).toString(),'%PDF-');
        }
        // Equality after JSON.parse alone would miss changed source digests.
        const key=job.code+'-'+stage.id;
        for(const [id,part] of [['assignmentPacket','packet'],['assignmentResult','result']]){
          const raw=await download(id);
          assert.deepEqual(raw,Buffer.from(catalog.reviewFiles[key][part],'utf8'),key+' '+part);
          assert.deepEqual(JSON.parse(raw.toString()),stage[part]);
          if(process.env.CS_REVIEW_PACKETS && part==='packet'){
            assert(/^R\d\d-(base|invalid|revised)$/.test(key));
            await require('node:fs/promises').writeFile(path.join(process.env.CS_REVIEW_PACKETS,key+'.packet.json'),raw,{flag:'wx'});
          }
        }
        if(i===1){
          assert.deepEqual(await download('assignmentTable'),Buffer.from(stage.csv,'base64'));
          assert.deepEqual(await download('assignmentSheet'),Buffer.from(stage.workbook,'base64'));
        }
        stages++;
      }
      await tabs.nth(3).click();
      assert(await el('assignmentPacket').isHidden());
      assert(await el('assignmentPdf').isHidden());
      assert.deepEqual(JSON.parse((await download('assignmentResult')).toString()),job.handback);
      assert.equal(JSON.parse(await el('assignmentDetail').textContent()).issue.subject,job.handback.outcome.row);
      stages++;
    }
    await el('languageMenu').locator('summary').click();
    await page.locator('button[data-language="en"]').click();
    await page.emulateMedia({colorScheme:'dark'});
    for(const job of data){
      await el('assignmentSelect').selectOption(job.code);
      assert.equal(await el('assignmentTitle').innerText(),job.en);
      assert.equal(await el('assignmentFirst').innerText(),job.copy.first);
      assert.equal(await el('assignmentNote').innerText(),job.copy.note[1]);
      await tabs.nth(3).click();
      const visible=await el('assignmentDesk').innerText();
      assert(!/[Ạ-ỹđĐ]/u.test(visible),job.code+' '+visible);
    }
    for(const width of [320,390,768,1024,1440]){
      await page.setViewportSize({width,height:850});
      for(const i of [1,3]){
        await tabs.nth(i).click();
        await el('assignmentEvidence').locator('summary').click();
        const wide=await el('assignmentDesk').evaluate(d=>[d,...d.querySelectorAll('select,button,section,pre,code,dl,dd')].filter(
            e=>e.clientWidth&&e.scrollWidth>e.clientWidth+2).map(e=>[e.id,e.clientWidth,e.scrollWidth]));
        assert.deepEqual(wide,[],width+' / '+i);
        if(process.env.CS_REVIEW_PREVIEW&&[390,1440].includes(width)&&i===1){
          await el('assignmentDesk').evaluate(d=>d.scrollIntoView({block:'start',behavior:'instant'}));
          await page.screenshot({path:path.join(process.env.CS_REVIEW_PREVIEW,'assignment-'+width+'.png')});
        }
      }
    }
    assert.equal(downloads,data.length*9+(data.some(x=>x.code==='R36')?3:0));
    assert.deepEqual(errors,[]);
    console.log('Revisions verified:',data.length,'evidence profiles,',stages,'stages,',downloads,'downloads, VI/EN, 5 widths');
  }finally{await browser.close()}
}
main().catch(error=>{console.error(error);process.exitCode=1});
