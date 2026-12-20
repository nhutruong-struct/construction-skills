// Published samples only. The site never reads local project data or invokes a bridge.
(()=>{
  const box=$('reviewJob'), list=$('reviewTask'), checks=$('reviewPending');
  const tasks=[...db.workbench,...db.extendedCases];
  const pending=row=>['fail','unknown','warning'].includes(row.outcome);
  const statuses={pass:'Đã đối chiếu',fail:'Sai lệch',warning:'Cần rà',unknown:'Còn thiếu',info:'Ghi nhận'};
  const bytes=encoded=>Uint8Array.from(atob(encoded),x=>x.charCodeAt(0));
  const option=(key,name)=>{
    const el=make('option',name);
    el.value=key;
    return el;
  };
  box.append(option('','Tất cả vị trí'));
  for(const id of Object.keys(db.roles).sort((a,b)=>(db.roles[a]||db.crews[a]).name.localeCompare((db.roles[b]||db.crews[b]).name,'vi'))){
    box.append(option(id,(db.roles[id]||db.crews[id]).name));
  }
  const crewGroup=document.createElement('optgroup');
  crewGroup.label=locale.t('Đội trưởng nhập thay cho tổ thợ');
  for(const [id,crew] of Object.entries(db.crews))if(crew.tool)crewGroup.append(option(id,crew.name));
  box.append(crewGroup);
  const variant=item=>db.workbenchVariants[box.value]?.name===item.name ? db.workbenchVariants[box.value]:item;
  const selected=()=>variant(tasks.find(item=>item.name===list.value));
  function detail(){
    const item=selected(), rows=$('reviewRows');
    rows.replaceChildren();
    for(const row of item.result.rows){
      if(checks.checked&&!pending(row))continue;
      const entry=make('article'), text=make('div');
      entry.dataset.pending=String(pending(row));
      const heading=make('strong',row.subject+' · '+row.rule), detail=make('p',row.detail);
      for(const node of [heading,detail])node.setAttribute('translate','no');
      text.append(heading,detail);
      const fields=Object.entries(row).filter(([k])=>!['subject','outcome','rule','detail'].includes(k));
      if(fields.length){
        const trace=make('details'), values=make('dl');
        trace.append(make('summary','Xem số liệu và căn cứ'));
        values.setAttribute('translate','no');
        for(const [k,v] of fields){
          const value=v===null?'—':typeof v==='object'?JSON.stringify(v,null,2):String(v);
          values.append(make('dt',k),make('dd',value));
        }
        trace.append(values);
        text.append(trace);
      }
      entry.append(make('b',statuses[row.outcome]),text);
      rows.append(entry);
    }
    if(!rows.childElementCount)rows.append(make('p','Không có dòng nào cần xử lý.'));
    rows.scrollTop=0;
  }
  function paint(){
    const item=selected(), name=item.name;
    const file=(item.role||name)+'.packet.json';
    $('reviewName').textContent=item.title;
    $('reviewAsk').textContent=item.ask;
    $('reviewFirst').textContent=item.first;
    $('reviewNotice').textContent='';
    const runner=item.extended?'extended':'trial';
    $('reviewCommand').textContent='python -B -m examples.workbench.'+runner+' --packet '+file+' --output .qa/'+name;
    const alias=item.role==='vn-site-storekeeper'?item.role+'-transfer':item.role;
    const request=alias?db.workbenchCommands[alias]:Object.values(db.workbenchCommands).find(x=>x.name===name&&x.primary);
    $('reviewMode').textContent=request.mode==='read_only'?
      'Chỉ đọc nguồn mẫu. Xem kết quả và tối đa 25 dòng đầu của báo cáo.':
      'Bản xem cục bộ trong chế độ lập và duyệt. Lệnh không gửi dữ liệu hoặc tạo kế hoạch thực thi.';
    $('reviewHubCommand').textContent=request.command;
    $('reviewState').textContent=item.output.pending+' / '+item.output.total+' '+locale.t('dòng cần xử lý');
    $('reviewPacket').onclick=()=>save(db.reviewFiles[item.role||name].packet,file,'application/json');
    $('reviewBook').onclick=()=>save(bytes(item.workbook),name+'.xlsx','application/vnd.openxmlformats-officedocument.spreadsheetml.sheet');
    $('reviewCsv').onclick=()=>save(bytes(item.csv),name+'.csv','text/csv');
    $('reviewResult').onclick=()=>save(db.reviewFiles[item.role||name].result,name+'.result.json','application/json');
    $('reviewSkill').onclick=()=>show(records.find(r=>r.kind==='skill'&&r.key===item.skill));
    $('reviewSpec').onclick=()=>show(records.find(r=>r.kind==='tool'&&r.key===name));
    const metrics=$('reviewMetrics');
    metrics.replaceChildren();
    for(const key of item.highlights.slice(0,6)){
      const value=item.result.summary[key], wrapper=make('div');
      const label=db.reviewLabels[item.name+'.'+key]||db.reviewLabels[key]||[key.replaceAll('_',' '),key.replaceAll('_',' ')];
      const dt=make('dt',label[locale.isEnglish()?1:0]);
      const display=value===null?'—':typeof value==='boolean'?locale.t(value?'Có':'Không'):
          typeof value==='number'?value.toLocaleString(locale.isEnglish()?'en-US':'vi-VN',{maximumFractionDigits:6}):String(value);
      wrapper.setAttribute('translate','no');
      wrapper.dataset.metric=key;
      wrapper.append(dt,make('dd',display));
      metrics.append(wrapper);
    }
    detail();
  }
  const batch=$('batchFormat'), stage=$('matrixStage'), inbox=db.inbox;
  function renderInbox(){
    const source=inbox.imports[batch.value];
    const row=source.changes.find(r=>r.rule==='changed'), prior=row.previous;
    const file=row.sheet||row.source;
    const numbers=new Intl.NumberFormat(locale.isEnglish()?'en-US':'vi-VN');
    $('batchOrigin').textContent=file+' · '+row.cells.Gross+' · '+numbers.format(row.original.Gross)+' '+row.original.Unit+' → '+row.mapped.Gross+' '+row.mapped.Unit;
    const qty=(a,b)=>a+' → '+b+' m²';
    $('batchChanges').replaceChildren();
    const captions=[['T24 · Tổng ghi trên phiếu',qty(prior.Gross,row.mapped.Gross)],['T24 · Phần sửa lại',qty(prior.Rework,row.mapped.Rework)],
      ['Sản lượng mới trong tuần',qty(...source.results.map(x=>x.actual))],['Khối lượng đã nghiệm thu',qty(...source.results.map(x=>x.accepted))]];
    for(const [label,v] of captions)$('batchChanges').append(make('dt',locale.t(label)),make('dd',v));
    $('batchDownload').onclick=()=>save(bytes(source.zip),'sample-'+batch.value+'.zip','application/zip');
    const matrix=inbox.matrix[Number(stage.value)], s=matrix.result.summary, name='standards-'+stage.value;
    const status=locale.isEnglish()?'requirements traced':'yêu cầu đã truy được căn cứ';
    $('matrixState').textContent=s.traced+' / '+s.requirements+' '+status;
    $('matrixLines').replaceChildren();
    for(const item of matrix.result.rows){
      const phrase=item.outcome==='info'?'Đã truy vị trí điều khoản':s.conflicts?'Hai căn cứ cần đối chiếu':'Chờ xác nhận ngoại lệ';
      $('matrixLines').append(make('dt',item.subject),make('dd',locale.t(phrase)));
    }
    $('matrixInput').onclick=()=>save(db.reviewFiles[name].packet,name+'.packet.json','application/json');
    $('matrixDownload').onclick=()=>save(db.reviewFiles[name].result,name+'.result.json','application/json');
    $('matrixCSV').onclick=()=>save(bytes(matrix.csv),name+'.csv','text/csv');
    $('matrixExcel').onclick=()=>save(bytes(matrix.workbook),name+'.xlsx','application/vnd.openxmlformats-officedocument.spreadsheetml.sheet');
  }
  batch.onchange=stage.onchange=renderInbox;
  document.addEventListener('guide-language',renderInbox);
  renderInbox();
  const picker=$('evidenceSelect'), comparisons=db.evidenceCases;
  const priorMetric=[
    ['Sản lượng mới','New output'],['Số chuyến','Trip count'],['Chênh lệch số thanh','Bar count difference'],
    ['Số phiếu đã loại','Excluded records'],['Điểm hoàn công','As-built point'],['Kết quả kiểm gói','Package check'],
    ['Lũy kế / còn lại','Cumulative / remaining'],['Phiếu chuyển ca','Carried forward']
  ];
  function evidence(){
    const i=picker.selectedIndex, record=comparisons[i], filename=record.code+'.packet.json';
    $('evidenceKey').textContent=record.key+' · '+record.change;
    $('evidenceSummary').textContent=locale.isEnglish()?record.en:record.vi;
    $('evidencePriorMetric').textContent=priorMetric[i][Number(locale.isEnglish())];
    $('evidencePrior').textContent=record.prior;
    $('evidenceCommand').textContent='python -B -m examples.workbench.trial --packet '+filename+' --output .qa/'+record.code;
    $('evidencePacket').onclick=()=>save(db.reviewFiles[record.code].packet,filename,'application/json');
    $('evidenceResult').onclick=()=>save(db.reviewFiles[record.code].result,record.code+'.result.json','application/json');
  }
  function listEvidence(){
    const old=picker.value;
    picker.replaceChildren(...comparisons.map(r=>option(r.code,r.code+' · '+locale.t((db.roles[r.role]||db.crews[r.role]).name))));
    picker.value=old||comparisons[0].code;
    evidence();
  }
  picker.onchange=evidence;
  listEvidence();
  document.addEventListener('guide-language',listEvidence);
  function filter(id=''){
    box.value=id;
    const allowed=tasks.filter(t=>!id||!t.roles.length||t.roles.includes(id)).map(variant);
    const primary=db.positions[id]?.tool||proof.roles[id]?.tool;
    const order=t=>t.name===primary?-1:t.role?0:t.roles.length?1:2;
    if(id){
      allowed.sort((a,b)=>order(a)-order(b));
      showJob(id);
    }
    list.replaceChildren(...allowed.map(t=>option(t.name,t.title)));
    checks.checked=false;
    paint();
  }
  box.onchange=()=>filter(box.value);
  list.onchange=()=>{checks.checked=false;paint()};
  checks.onchange=detail;
  async function copyCommand(id){
    try{
      await navigator.clipboard.writeText($(id).textContent);
      $('reviewNotice').textContent='Đã sao chép lệnh.';
    }catch{
      const range=document.createRange();
      range.selectNodeContents($(id));
      getSelection().removeAllRanges();
      getSelection().addRange(range);
      $('reviewNotice').textContent='Lệnh đã được chọn. Nhấn Ctrl+C để sao chép.';
    }
  }
  $('reviewCopy').onclick=()=>copyCommand('reviewCommand');
  $('reviewHubCopy').onclick=()=>copyCommand('reviewHubCommand');
  const proof=db.professionalProof, roster=$('auditRole'), routeList=$('auditRoute');
  const labels={
    complete:'Đủ dữ liệu',missing:'Chưa nhận đủ hồ sơ',invalid:'Sai mã, đơn vị hoặc phạm vi',
    revised:'Bản sửa mới và dữ liệu trùng',denied:'Thiếu công cụ hoặc quyền',returned:'Bàn giao và trả lại'
  };
  const sortRoles=(a,b)=>(db.roles[a]||db.crews[a]).name.localeCompare((db.roles[b]||db.crews[b]).name,'vi');
  for(const id of Object.keys(proof.roles).sort(sortRoles))roster.append(option(id,(db.roles[id]||db.crews[id]).name));
  for(const path of proof.paths)routeList.append(option(String(path.id),path.title));
  const download=(content,name)=>save(JSON.stringify({synthetic:true,...content},null,2),name+'.json','application/json');
  function showJob(id){
    if(!proof.roles[id])return;
    roster.value=id;
    const record=proof.roles[id], group=$('auditChecks');
    $('auditAsk').textContent=record.ask;
    $('auditReviewer').textContent=record.reviewer;
    $('auditCount').textContent=record.checks.filter(c=>c.passed).length+' / '+record.checks.length+' '+locale.t('ca khớp');
    $('auditCommand').textContent='python -B -m examples.workbench.proof --role '+id+' --output .qa/'+id+'-proof';
    $('auditGet').onclick=()=>download(record,id+'.checks');
    group.replaceChildren();
    for(const [i,check] of record.checks.entries()){
      const row=make('details'), heading=make('summary'), note=make('p');
      heading.append(make('span',String(i+1).padStart(2,'0')),make('strong',labels[check.id]));
      row.open=i===0;
      if(check.id==='returned')note.append(make('code',record.key),' · ',make('span',record.reviewer));
      else note.textContent=check.action;
      row.append(heading,note);
      if(check.command)row.append(make('code',check.command,'wb-tool'));
      row.append(make('h5','Kết quả dùng để đối chiếu'),make('pre',JSON.stringify(check.expected,null,2)));
      if(check.files.length){
        row.append(make('h5','Tệp sau khi chạy lại'),make('code',check.files.join(' · '),'wb-files'));
      }
      group.append(row);
    }
  }
  function showPath(){
    const path=proof.paths.find(p=>String(p.id)===routeList.value);
    $('auditChange').textContent=path.change;
    const steps=$('auditSteps'), body=$('auditDiff');
    steps.replaceChildren();
    for(const item of path.steps){
      const li=make('li');
      li.append(make('strong',(db.roles[item.role]||db.crews[item.role]).name),make('code',item.key,'wb-tool'),make('p',item.check),
                make('code',item.tool,'wb-files'));
      steps.append(li);
    }
    body.replaceChildren();
    const fmt=v=>v===null?'—':typeof v==='number'?v.toLocaleString(locale.isEnglish()?'en-US':'vi-VN',
      {maximumFractionDigits:6}):typeof v==='boolean'?locale.t(v?'Có':'Không'):typeof v==='object'?JSON.stringify(v):String(v);
    for(const key of path.metrics){
      const tr=make('tr'), name=make('th',path.labels[key]);
      name.scope='row';
      tr.dataset.changed=String(JSON.stringify(path.before[key])!==JSON.stringify(path.after[key]));
      tr.append(name,make('td',fmt(path.before[key])),make('td',fmt(path.after[key])));
      body.append(tr);
    }
    $('auditOutcome').replaceChildren(make('strong',path.reviewer),' · ',make('span',path.outcome));
    $('auditDownload').onclick=()=>download({path,calls:proof.calls.filter(c=>c.path_id===path.id)},'handoff-'+path.id);
  }
  function toggle(paths){
    $('auditJobs').setAttribute('aria-pressed',String(!paths));
    $('auditPaths').setAttribute('aria-pressed',String(paths));
    $('auditJobView').hidden=paths;
    $('auditPathView').hidden=!paths;
  }
  $('auditJobs').onclick=()=>toggle(false);
  $('auditPaths').onclick=()=>toggle(true);
  $('auditJump').onclick=()=>{
    if(box.value)showJob(box.value);
    toggle(false);
    $('auditHeading').focus({preventScroll:true});
    $('auditDesk').scrollIntoView({block:'start'});
  };
  $('auditOpen').onclick=()=>{
    filter(roster.value);
    list.focus({preventScroll:true});
    $('reviewTitle').scrollIntoView({block:'start'});
  };
  roster.onchange=()=>showJob(roster.value);
  routeList.onchange=showPath;
  document.addEventListener('guide-language',()=>{showJob(roster.value);showPath()});
  showJob(roster.value);
  showPath();
  document.addEventListener('guide-language',paint);
  filter();
  document.addEventListener('review-role',e=>filter(e.detail));
})();
