// All figures come from the frozen offline run. This view has no upload or write-back path.
(()=>{
  const {report,workbook}=db.assurance, {counts:c,links,labels,roles}=report;
  const select=$('assuranceLink');
  const stories={
    L01:['Phân bổ lại 1 m² từ M02 sang M01. Kiểm tổng biên bản và phần đã nghiệm thu đầu kỳ trước khi điều chỉnh kế hoạch.',
         'Reallocate 1 m² from M02 to M01. Check the inspection total and opening balance before revising the plan.'],
    L02:['B5 cần ống ngày 20/07. Đối chiếu lịch giao với phiếu nhập, trừ cả hàng giữ lại và phần đã dành cho công việc khác.',
         'B5 needs pipe on 20 July. Check the delivery plan against receipts, deducting stock on hold or reserved for other work.'],
    L03:['Mốc BM1 tăng 10 mm ở đợt 2. Tính lại sai số khép và cao độ mực nước tại BH01. Giữ nguyên đợt 1 và hố độc lập BH02.',
         'BM1 rises by 10 mm in epoch 2. Recalculate the misclosure and BH01 water levels, leaving epoch 1 and BH02 untouched.'],
    L04:['Sửa công của P2 sau khi chốt ca. Tính lại năng suất và nhu cầu giờ công tại B5 trên cùng khối lượng thi công.',
         'Correct P2’s signed-off timesheet. Recalculate productivity and hours to complete B5 using the same installed quantity.'],
    L05:['Tệp cùng tên có nội dung mới. Đối chiếu đúng bản đã kiểm trước khi cập nhật vị trí EQ-01. Hai gói P04 và P05 cần xem lại.',
         'A file was replaced under the same name. Check the reviewed version before updating EQ-01’s location. Reopen P04 and P05.'],
    L06:['Phản hồi đến muộn chỉ áp dụng cho vòng một. Kiểm riêng tờ bản vẽ cũ, giữ vòng hai ở trạng thái chờ và tách biên nhận BIM.',
         'The late reply applies to round one only. Flag the outdated sheet, keep round two open and track BIM receipts separately.']
  };
  function paint(){
    const en=locale.isEnglish(), i=Number(en), key=select.value, link=links[key];
    const name=code=>code+' · '+locale.t((db.roles[roles[code].role]||db.crews[roles[code].role]).name);
    const fmt=value=>typeof value==='number'?value.toLocaleString(en?'en-US':'vi-VN',{maximumFractionDigits:6}):value;
    $('assuranceTitle').textContent=link[en?'en':'name'];
    $('assuranceRoute').textContent=name(link.sender)+' → '+name(link.recipient);
    $('assuranceStory').textContent=stories[key][i];
    const delta=$('assuranceDelta'), fixed=$('assuranceFixed'), evidence=$('assuranceSources');
    delta.replaceChildren();fixed.replaceChildren();evidence.replaceChildren();
    for(const [id,[a,b]] of Object.entries(link.changed)){
      const row=make('tr'), label=make('th',labels[id][i]);
      label.scope='row'; row.dataset.changed='true';
      row.append(label,make('td',fmt(a)),make('td',fmt(b)));
      delta.append(row);
    }
    for(const [id,v] of Object.entries(link.unchanged))fixed.append(make('dt',labels[id][i]),make('dd',fmt(v)));
    for(const x of link.sources)evidence.append(make('dt',x.id),make('dd',x.sha256));
    $('assuranceGet').onclick=()=>save(db.assurance.linkFiles[key],
      'handoff-'+key+'.json','application/json');
  }
  function setup(){
    const en=locale.isEnglish(), previous=select.value;
    $('assuranceCount').textContent=en?c.cases+' checks · '+(c.paths+c.variations)+' handoffs':
      c.cases+' ca · '+(c.paths+c.variations)+' tuyến';
    $('assuranceIntro').textContent=en?
      c.roles+' evidence profiles, each with six original checks and four new ones. The '+c.queries+' prompts and '+c.guards+' blocking scenarios are counted separately.':
      c.roles+' hồ sơ đối chứng, mỗi hồ sơ có sáu ca gốc và bốn ca bổ sung. '+c.queries+' câu giao việc và '+c.guards+' tình huống phải dừng được kiểm riêng.';
    select.replaceChildren(...Object.entries(links).map(([key,link])=>{
      const opt=make('option',key+' · '+(en?link.en:link.name));
      opt.value=key;return opt;
    }));
    if(previous)select.value=previous;
    paint();
  }
  select.onchange=paint;
  $('assuranceBaseline').onclick=()=>{
    $('auditPaths').click();
    $('auditHeading').focus({preventScroll:true});
    $('auditDesk').scrollIntoView({block:'start'});
  };
  $('assuranceJson').onclick=()=>save(db.assurance.payload,'assurance-results.json','application/json');
  $('assuranceExcel').onclick=()=>save(Uint8Array.from(atob(workbook),x=>x.charCodeAt(0)),'assurance-results.xlsx',
    'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet');
  document.addEventListener('guide-language',setup);
  setup();
})();
