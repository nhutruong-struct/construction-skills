// Only the signed-off synthetic exercise inputs and their read-only results are embedded.
(()=>{
  const jobs=db.assignments, chooser=$('assignmentSelect'), controls=[...$('assignmentStages').querySelectorAll('button')];
  let state=0;
  const bytes=raw=>Uint8Array.from(atob(raw),x=>x.charCodeAt(0));
  const json=(v,f)=>save(JSON.stringify(v,null,2),f+'.json','application/json');
  const pick=()=>jobs.find(x=>x.code===chooser.value);
  function render(){
    const x=pick(), en=locale.isEnglish(), copy=x.copy;
    const stage=x.stages[Math.min(2,state)], returned=state===3, hand=x.handback;
    const label=(vi,english)=>en?english:vi;
    $('assignmentCount').textContent=jobs.length+label(' vị trí · ',' roles · ')+4*jobs.length+label(' ca',' checks');
    $('assignmentTitle').textContent=en?x.en:x.title;
    $('assignmentFirst').textContent=en?copy.first:x.first;
    $('assignmentTool').textContent=x.tool+' · '+x.profile;
    $('assignmentNote').textContent=copy.note[Number(en)];
    $('assignmentStatus').textContent=returned?label('Trả lại đúng dòng, mở lại đúng dự án','Returned row and reopened project'):
       label('Giá trị đối chứng','Expected values')+' · '+stage.id;
    controls.forEach((btn,i)=>btn.setAttribute('aria-pressed',String(state===i)));
    const body=$('assignmentExpected');
    body.replaceChildren();
    const values=returned?{[label('Dòng bị trả','Returned row')]:hand.outcome.row,
      [label('Vai trò nhận','Receiving role')]:locale.t((db.roles[hand.outcome.recipient]||db.crews[hand.outcome.recipient]).name),
      [label('Lần lưu sau sửa','Saved version')]:hand.outcome.versions,
      [label('Phê duyệt','Approved')]:label('Chưa duyệt','No')}:stage.expected;
    for(const [k,v] of Object.entries(values)){
      const path=k.split('.'), field=path.filter(part=>!/^\d+$/.test(part)).at(-1);
      const title=db.reviewLabels[x.tool+'.'+field]||db.reviewLabels[field];
      const subject=path[0]==='rows'?stage.result.rows[Number(path[1])]?.subject:'';
      const caption=returned?k:(subject?subject+' · ':'')+(title?title[Number(en)]:field);
      const status={pass:['Khớp','Pass'],unknown:['Chờ xác minh','Unverified'],warning:['Cần rà lại','Review'],
        fail:['Lệch','Mismatch'],info:['Ghi chú','Note']};
      const value=v===null?'—':typeof v==='number'?v.toLocaleString(en?'en-US':'vi-VN',{maximumFractionDigits:8}):
        typeof v==='boolean'?(v?label('Có','Yes'):label('Không','No')):
        field==='outcome'&&Object.hasOwn(status,v)?status[v][Number(en)]:String(v);
      body.append(make('dt',caption),make('dd',value));
    }
    const id=x.code+'-'+(returned?'returned':stage.id);
    const rejected=x.stages[1].result.rows.find(r=>r.subject===hand.outcome.row&&r.rule===hand.outcome.rule);
    const row=stage.result.rows.find(r=>r.subject===hand.outcome.row&&r.rule===hand.outcome.rule)||
      stage.result.rows.find(r=>r.subject===hand.outcome.row)||stage.result.rows[0];
    const source=stage.packet.assets[stage.packet.args.source_id];
    const original=row.evidence_rows.map(location=>({location,row:stage.packet.assets[location.asset_id].rows[location.position-1]}));
    $('assignmentDetail').textContent=JSON.stringify(returned?{handback:hand,issue:rejected}:{scope:source.scope,revision:source.revision,row,original},null,2);
    const pdf=$('assignmentPdf');
    pdf.hidden=returned||x.code!=='R36';
    pdf.onclick=pdf.hidden?null:()=>{
      const sheet=stage.packet.assets[source.sources.pdfs.asset_id].rows.find(r=>r.sheet_id==='S-01');
      save(bytes(sheet.content_b64),id+'-'+sheet.filename,'application/pdf');
    };
    $('assignmentEvidence').open=false;
    $('assignmentGuide').onclick=()=>show(records.find(r=>r.kind==='skill'&&r.key===x.skill));
    $('assignmentCmd').textContent=returned?'python -B -m examples.workbench.assignments --role '+x.code+' --output .qa/'+id:
      'python -B -m examples.workbench.trial --packet '+id+'.packet.json --output .qa/'+id;
    for(const name of ['assignmentPacket','assignmentTable','assignmentSheet'])$(name).hidden=returned;
    $('assignmentPacket').onclick=()=>save(db.reviewFiles[id].packet,id+'.packet.json','application/json');
    $('assignmentResult').onclick=()=>returned?json(hand,id+'.result'):
      save(db.reviewFiles[id].result,id+'.result.json','application/json');
    $('assignmentTable').onclick=()=>save(bytes(stage.csv),id+'.csv','text/csv');
    $('assignmentSheet').onclick=()=>save(bytes(stage.workbook),id+'.xlsx','application/vnd.openxmlformats-officedocument.spreadsheetml.sheet');
  }
  function options(){
    const prior=chooser.value;
    chooser.replaceChildren(...jobs.map(x=>{
      const opt=make('option',x.code+' · '+locale.t((db.roles[x.role]||db.crews[x.role]).name)+' — '+(locale.isEnglish()?x.en:x.title));
      opt.value=x.code;
      return opt;
    }));
    chooser.value=prior||jobs[0].code;
    render();
  }
  function selectRole(role){
    const job=jobs.find(x=>x.role===role);
    if(job){chooser.value=job.code;state=0;render()}
  }
  controls.forEach((b,i)=>b.onclick=()=>{state=i;render()});
  $('assignmentJump').onclick=()=>{
    selectRole($('reviewJob').value);
    $('assignmentHeading').focus({preventScroll:true});
    $('assignmentDesk').scrollIntoView({block:'start'});
  };
  chooser.onchange=()=>{state=0;render()};
  $('reviewJob').addEventListener('change',()=>selectRole($('reviewJob').value));
  document.addEventListener('review-role',e=>selectRole(e.detail));
  document.addEventListener('guide-language',options);
  options();
})();
