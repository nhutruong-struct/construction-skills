// Verify the published dossier in an offline tab, including the actual download bytes.
const assert = require('node:assert/strict');
const path = require('node:path');
const {pathToFileURL} = require('node:url');
const {clickDownload} = require('./download.js');
const {readFile} = require('node:fs/promises');
const {chromium} = require('playwright');

async function main(){
  const browser=await chromium.launch({channel: process.env.CS_BROWSER || 'chrome',headless:true});
  try{
    const page=await browser.newPage({offline:true,acceptDownloads:true,viewport:{width:1440,height:950}});
    const errors=[];
    page.on('pageerror',e=>errors.push(e.message));
    page.on('request',r=>{if(/^https?:/i.test(r.url()))errors.push(r.url())});
    const el=id=>page.locator('#'+id);
    const source='examples/workbench/assurance-results';
    const report=JSON.parse(await readFile(source+'.json','utf8'));
    let downloaded=0, views=0;
    async function download(id,name){
      const file=await clickDownload(page,el(id),name,{timeout:6000});
      assert.equal(file.suggestedFilename(),name);
      downloaded++;
      return readFile(await file.path());
    }
    await page.goto(pathToFileURL(path.resolve('index.html')).href+'#reviews');
    await el('assuranceDesk').locator(':scope > summary').click();
    assert.equal(await el('assuranceLink').locator('option').count(),6);
    for(const en of [false,true]){
      if(en){
        await el('languageMenu').locator('summary').click();
        await page.locator('button[data-language="en"]').click();
        await page.emulateMedia({colorScheme:'dark'});
        assert.equal(await el('assuranceLink').inputValue(),'L06');
      }
      const copy=await el('assuranceDesk').innerText();
      for(const value of ['36','360','12','108','324'])assert(copy.includes(value));
      assert(copy.includes(en?'field verification':'chờ kiểm trực tiếp'));
      const details=el('assuranceDesk').locator('.assurance-sources');
      if(!en)await details.locator('summary').click();
      for(const [code,link] of Object.entries(report.links)){
        await el('assuranceLink').selectOption(code);
        assert.equal(await el('assuranceTitle').innerText(),en?link.en:link.name);
        const label=id=>report.labels[id][Number(en)];
        const fmt=x=>typeof x==='number'?x.toLocaleString(en?'en-US':'vi-VN',{maximumFractionDigits:6}):x;
        const delta=await el('assuranceDelta').locator('th,td').allTextContents();
        assert.deepEqual(delta,Object.entries(link.changed).flatMap(([id,[a,b]])=>[label(id),fmt(a),fmt(b)]));
        assert.deepEqual(await el('assuranceFixed').locator('dt,dd').allTextContents(),
                         Object.entries(link.unchanged).flatMap(([id,v])=>[label(id),fmt(v)]));
        assert.deepEqual(await el('assuranceSources').locator('dd').allTextContents(),link.sources.map(x=>x.sha256));
        const text=await el('assuranceDesk').innerText();
        assert(text.includes(link.sender)&&text.includes(link.recipient));
        if(en)assert(!/[Ạ-ỹđĐ]/u.test(text),code+' '+text);
        if(!en){
          const packet=JSON.parse(await download('assuranceGet','handoff-'+code+'.json'));
          assert.deepEqual(packet,{synthetic:true,issued:false,id:code,link});
        }
        for(const width of [320,390,768,1024,1440]){
          await page.setViewportSize({width,height:950});
          const wide=await el('assuranceDesk').evaluate(d=>[d,...d.querySelectorAll('select,button,section,dl,dd,table,p,summary')].filter(
            e=>e.clientWidth&&e.scrollWidth>e.clientWidth+2&&!/auto|scroll/.test(getComputedStyle(e).overflowX)).map(e=>[e.id||e.tagName,e.clientWidth,e.scrollWidth]));
          assert.deepEqual(wide,[],width+' / '+code+' / '+en);
          if(process.env.CS_REVIEW_PREVIEW&&code==='L03'&&[390,1440].includes(width)){
            await details.locator('summary').click();
            await el('assuranceDesk').evaluate(d=>d.scrollIntoView({block:'start',behavior:'instant'}));
            await page.screenshot({path:path.join(process.env.CS_REVIEW_PREVIEW,'assurance-'+width+'-'+(en?'en':'vi')+'.png')});
            await details.locator('summary').click();
          }
          views++;
        }
      }
      if(!en)assert.deepEqual(await download('assuranceJson','assurance-results.json'),await readFile(source+'.json'));
      else assert.deepEqual(await download('assuranceExcel','assurance-results.xlsx'),await readFile(source+'.xlsx'));
    }
    await el('assuranceBaseline').click();
    assert.equal(await el('auditPaths').getAttribute('aria-pressed'),'true');
    assert.equal(await page.evaluate(()=>document.activeElement.id),'auditHeading');
    assert.equal(downloaded,8);
    assert.equal(views,60);
    assert.deepEqual(errors,[]);
    console.log('Assurance verified:',views,'views,',downloaded,'downloads, VI/EN, 5 widths');
  }finally{await browser.close()}
}
main().catch(error=>{console.error(error);process.exitCode=1});
