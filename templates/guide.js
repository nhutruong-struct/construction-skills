// Keep the complete role name and grouping in the embedded catalog.
(()=>{
  const icons={
    grid:'M3 3h7v7H3z M14 3h7v7h-7z M3 14h7v7H3z M14 14h7v7h-7z',
    arrow:'m9 5 7 7-7 7',
    calculator:'M6 2h12q2 0 2 2v16q0 2-2 2H6q-2 0-2-2V4q0-2 2-2Z M8 6h8v3H8z M8 13h.2m3.7 0h.2m3.7 0h.2M8 17h.2m3.7 0h.2M16 17h.2',
    cube:'m12 2 9 5v10l-9 5-9-5V7z M3 7l9 5 9-5M12 12v10 M7.5 4.5l9 5V13',
    helmet:'M3 16v-2a9 9 0 0 1 6-8.5M15 5.5A9 9 0 0 1 21 14v2 M10 12 9 5q0-1 1-1h4q1 0 1 1l-1 7 M3 16h18a1.5 1.5 0 0 1 0 3H3a1.5 1.5 0 0 1 0-3Z',
    compass:'M10 6a2 2 0 1 1 4 0 2 2 0 1 1-4 0 M12 4V2 M11 8 5 22 M13 8l6 14M4 13q7 7 16 0',
    case:'M4 7h16q2 0 2 2v10q0 2-2 2H4q-2 0-2-2V9q0-2 2-2Z M8 7V5q0-2 2-2h4q2 0 2 2v2 M2 12q10 4 20 0M12 13v3',
    building:'M2 21h20 M4 21V4q0-1 1-1h9q1 0 1 1v17M15 10h5v11M8 7h3 M8 11h3 M8 15h3 M9 19v2',
    check:'M9 5H6a2 2 0 0 0-2 2v13q0 2 2 2h12q2 0 2-2V7a2 2 0 0 0-2-2h-3 M9 3h6v4H9z M8 14l3 3 5-6',
    bolt:'M14 2 3 14h8l-1 8 11-12h-8z',
    target:'M4 12a8 8 0 1 1 16 0 8 8 0 1 1-16 0 M12 1v6 M12 17v6 M1 12h6 M17 12h6 M11 12h2',
    file:'M6 2h8l5 5v15H5V2z M14 2v6h5 M9 12h6M9 16h4',
    chart:'M3 3v18h18 M7 6h5 M10 11h8 M14 16h7',
    tools:'M7 3a6 6 0 0 0 7 8l7 7-3 3-7-7a6 6 0 0 1-8-7l4 4 4-4z',
    layers:'m12 3 10 5-10 5L2 8z M2 12l10 5 10-5 M2 16l10 5 10-5',
    shield:'M12 2q4 3 9 4v5q0 7-9 11-9-4-9-11V6q5-1 9-4z M8 12l3 3 5-6',
    tree:'M12 22v-8 M8 11l4 4 4-4 M8 18a6 6 0 0 1-2-11 6 6 0 0 1 12 0 6 6 0 0 1-2 11Z',
    cart:'M2 3h3l3 13h11l3-9H6 M10 20a1 1 0 1 1-2 0 1 1 0 1 1 2 0 M19 20a1 1 0 1 1-2 0 1 1 0 1 1 2 0',
  };
  const roleArt={
    target:`<circle cx="24" cy="24" r="17" fill="var(--shade)"/>
      <circle cx="24" cy="24" r="12" fill="var(--surface)"/>
      <circle cx="24" cy="24" r="6" fill="var(--paint)"/>
      <path d="M24 3v12m0 18v12M3 24h12m18 0h12M23 24h2"/>`,
    file:`<path fill="var(--shade)" d="M7 8h23l7 7v29H7Z"/>
      <path fill="var(--surface)" d="M11 4h20l10 10v26H11Z"/>
      <path fill="var(--paint)" d="M31 4v10h10M16 12h9v4h-9Z"/>
      <path d="M17 22h18m-18 5h18m-18 5h9m3 0 2 2 5-5"/>`,
    chart:`<rect x="5" y="8" width="38" height="32" rx="3" fill="var(--surface)"/>
      <path fill="var(--shade)" d="M5 15h38M14 5v6m20-6v6M10 19h13v4H10Zm19 12h9v4h-9Z"/>
      <path fill="var(--paint)" d="M17 25h16v4H17Z"/>`,
    tools:`<path fill="var(--shade)" d="M29 17 10 36l3 3 19-19 6-1 6-9-6-6-9 6Z"/>
      <path fill="var(--paint)" d="m16 24 8 8-10 10Q6 46 5 35Z"/>
      <path fill="var(--surface)" d="M7 8q-7 17 10 16l17 18q8 2 8-8L24 17Q24 0 9 6l8 8-4 4Z"/>
      <path d="m23 24 10 10m3 3 1 1"/>`,
    layers:`<path fill="var(--shade)" d="m4 33 20-10 20 10-20 11Z"/>
      <path fill="var(--paint)" d="m4 24 20-10 20 10-20 11Z"/>
      <path fill="var(--surface)" d="M4 15 24 4l20 11-20 11Z"/>
      <path d="m12 11 20 11M17 18l14-8m1 5 5-3"/>`,
    shield:`<path fill="var(--shade)" d="M23 4q10 6 19 6v12q-2 15-19 22Q7 37 6 22V10q8 0 17-6Z"/>
      <path fill="var(--paint)" d="M23 9q7 4 14 5v8q-2 11-14 17-11-6-12-17v-8q5-1 12-5Z"/>
      <path d="m16 23 5 5 10-11" stroke-width="3"/>`,
    tree:`<path fill="var(--shade)" d="m4 38 17-7 23 6-19 8Z"/>
      <path fill="var(--paint)" d="M20 33Q1 31 8 18q-1-7 7-8 7-12 15-1 9 1 8 10 9 11-10 14Z"/>
      <path d="M23 39V15m0 12-8-6m8 2 7-6m-7 15 9-6"/>`,
    cart:`<path fill="var(--shade)" d="m10 14 33-3-5 18-23 2Z"/>
      <path fill="var(--paint)" d="m11 18 31-3-2 9-26 3Z"/>
      <path d="M3 6h5l9 30h21M20 17l1 9m5-10v9m6-9-1 9"/>
      <circle cx="19" cy="40" r="3"/><circle cx="35" cy="40" r="3"/>`,
    calculator:`<g transform="translate(0 3.8) skewY(-9)">
      <path fill="var(--shade)" d="m35 7 4 3q1 1 1 3v25q0 3-3 3H15q-2 0-3-1l-4-3Z"/>
      <rect x="7" y="7" width="29" height="31" rx="3" fill="var(--surface)"/>
      <path fill="var(--paint)" d="M11 11h21v7H11z"/>
      <path d="M26 14v1m3-1v1M12 23h3m5 0h3m-11 5h3m5 0h3m-11 5h3m5 0h3" stroke-width="2.6"/>
      <rect x="27" y="22" width="5" height="12" rx="1" fill="var(--paint)"/>
    </g>`,
    cube:`<path fill="var(--surface)" d="m5 15 19-11 19 11v19L24 45 5 34Z"/>
      <path fill="var(--shade)" d="m24 26 19-11v19L24 45Z"/>
      <path d="m5 15 19 11m-19-1 19 11 19-11M14.5 9.5l19 11v19m0-30-19 11v19"/>
      <path fill="var(--paint)" d="m14.5 20.5 9.5-5.6 9.5 5.6v10L24 36l-9.5-5.5Z"/>
      <path d="M14.5 20.5 24 26l9.5-5.5M24 26v10"/>
    `,
    helmet:`<path fill="var(--paint)" d="M6 28C6 16 12 9 22 9c10 0 16 7 17 17l5 4v4l-14 5-26-6v-4Z"/>
      <path fill="var(--shade)" d="m4 29 25 6 15-5v4l-14 5-26-6Z"/>
      <path fill="var(--surface)" d="M17 10q3-3 7-3c6 0 10 8 11 16l-6 2c-1-9-5-15-12-15Z"/>
      <path d="m6 28 17 4m-12-8 3 1m3 .8 3 1m11 2.7 8-3.5M12 19q1-3 4-4"/>
    `,
    compass:`<path d="M5 39c0-7 27-9 36-3m2 3c0 3-8 5-17 5" stroke-width="1.5"/>
      <path fill="var(--shade)" d="M22 9V3h4v6m-4 6L9 36l4 2 12-21Z"/>
      <path fill="var(--surface)" d="m26 14 12 22-4 2-12-21Z"/>
      <path d="m11 37-2 4m27-4 2 4M11 23q13 5 26 0m-13 1v4"/>
      <circle cx="24" cy="13" r="6" fill="var(--paint)"/>
      <circle cx="24" cy="13" r="1" fill="currentColor"/>
    `,
    case:`<path fill="var(--shade)" d="m5 15 31-4 7 4v21l-31 5-7-5Z"/>
      <path fill="var(--surface)" d="m12 20 31-5v21l-31 5Z"/>
      <path fill="var(--paint)" d="m5 15 31-4 7 4v10l-15 5-16-1v-9Z"/>
      <path d="m12 20 31-5M5 25l7 4"/>
      <path fill="var(--surface)" d="m25 27 6-1v6l-6 1ZM16 14V9q0-2 2-2l9-1q2 0 2 2v5l-3 .5V9l-7 1v4.5Z"/>
    `,
    building:`<path fill="var(--surface)" d="m5 33 17-7 21 7-17 8Z"/>
      <path fill="var(--shade)" d="m5 33 21 8 17-8v3l-17 8-21-8Z"/>
      <path d="M8 33V24m9 12v-8m17 8v-8m6 5v-9M22 26V17"/>
      <path fill="var(--surface)" d="m5 22 17-7 21 7-17 8Z"/>
      <path fill="var(--paint)" d="m5 22 21 8 17-8v3l-17 8-21-8Z"/>
      <path d="M8 22V11m9 15V15m17 11V15m6 7V11M22 15V6"/>
      <path fill="var(--surface)" d="m5 11 17-7 21 7-17 8Z"/>
      <path fill="var(--shade)" d="m5 11 21 8 17-8v3l-17 8-21-8Z"/>
      <path d="M26 19v25" stroke-width="2.5"/>
    `,
    check:`<g transform="translate(0 3.5) skewY(-9)">
      <rect x="7" y="8" width="28" height="34" rx="3" fill="var(--shade)"/>
      <path fill="var(--surface)" d="M11 12h20v26H11z"/>
      <path fill="var(--paint)" d="M15 9h3a3 3 0 0 1 6 0h3v5H15Z"/>
      <path d="M15 20h11m-11 5h7m-7 5h3"/>
    </g>
      <circle cx="33" cy="33" r="11" fill="var(--paint)"/>
      <path d="m28 33 3.5 3.5L38 29" stroke-width="2.5"/>
    `,
    bolt:`<path fill="var(--shade)" d="M20 9V5h6v4l5 2 3-3 5 5-3 3 2 5h4v6h-4l-2 5 3 3-5 5-3-3-5 2v4h-6v-4l-5-2-3 3-5-5 3-3-2-5H4v-6h4l2-5-3-3 5-5 3 3Z"/>
      <circle cx="23" cy="24" r="11" fill="var(--surface)"/>
      <path fill="var(--paint)" d="M35 4 15 26h10l-6 17 20-24H29Z"/>
    `,
  };
  const cards={
    'bim-consultant':['BIM Consultant','Tư vấn áp dụng BIM','target'],
    'bim-specialist':['BIM Specialist','Quy tắc và thư viện BIM','tools'],
    'shopdrawing-engineer':['Kỹ sư Shopdrawing','Triển khai bản vẽ thi công','layers'],
    'quantity-surveyor':['Kỹ sư QS','Bóc tách khối lượng','calculator'],
    'bim-modeler':['BIM Modeler','Dựng mô hình BIM','cube'],
    'site-engineer':['Kỹ sư hiện trường','Thi công công trình','helmet'],
    'architect':['Kiến trúc sư','Thiết kế kiến trúc','compass'],
    'project-manager':['Giám đốc dự án','Điều hành dự án','case'],
    'structural-engineer':['Kỹ sư kết cấu','Thiết kế kết cấu','building'],
    'site-qa-qc':['Kỹ sư QA/QC','Kiểm soát chất lượng','check'],
    'mep-engineer':['Kỹ sư MEP','Hệ thống cơ điện','bolt'],
    'bim-coordinator':['Điều phối BIM','Phối hợp mô hình','layers'],
    'bim-manager':['Quản lý BIM','Quy trình và dữ liệu','cube'],
    'construction-surveyor':['Kỹ sư trắc đạc','Định vị công trình','target'],
    'contract-claims':['Chuyên viên hợp đồng','Thanh quyết toán','file'],
    'equipment-operator':['Vận hành máy','Cẩu tháp, máy xúc','tools'],
    'facility-manager':['Quản lý tòa nhà','Vận hành và bảo trì','building'],
    'foreman':['Đội trưởng thi công','Giám sát tổ thợ','helmet'],
    'formwork-worker':['Thợ cốp pha','Lắp dựng ván khuôn','layers'],
    'geotechnical-engineer':['Kỹ sư địa kỹ thuật','Địa chất công trình','layers'],
    'hse-engineer':['Kỹ sư HSE','An toàn lao động','shield'],
    'interior-designer':['Thiết kế nội thất','Bố trí không gian','compass'],
    'landscape-architect':['KTS cảnh quan','Thiết kế ngoại cảnh','tree'],
    'mason':['Thợ nề','Xây và hoàn thiện','building'],
    'mep-installer':['Thợ điện nước','Lắp đặt cơ điện','bolt'],
    'permit-specialist':['Pháp lý dự án','Hồ sơ cấp phép','file'],
    'planning-engineer':['Kỹ sư tiến độ','Lập và theo dõi kế hoạch','chart'],
    'procurement':['Chuyên viên mua hàng','Cung ứng vật tư','cart'],
    'project-coordinator':['Điều phối dự án','Theo dõi đầu việc','check'],
    'rebar-worker':['Thợ sắt','Gia công cốt thép','tools'],
    'site-accountant':['Kế toán công trường','Chi phí và chứng từ','calculator'],
    'site-manager':['Chỉ huy trưởng','Điều hành công trường','helmet'],
    'site-storekeeper':['Thủ kho','Nhập xuất vật tư','cube'],
    'survey-engineer':['Kỹ sư khảo sát','Trắc địa cho thiết kế','target'],
    'tender-engineer':['Kỹ sư đấu thầu','Hồ sơ dự thầu','case'],
    'welder':['Thợ hàn','Liên kết kim loại','bolt'],
  };
  function icon(name,illustrated=false){
    const ns='http://www.w3.org/2000/svg';
    const svg=document.createElementNS(ns,'svg');
    svg.setAttribute('class','ico');
    svg.setAttribute('aria-hidden','true');
    if(illustrated&&roleArt[name]){
      svg.setAttribute('viewBox','0 0 48 48');
      // Only the fixed SVG paths above are used here, never catalog text.
      svg.innerHTML=roleArt[name];
    }else{
      svg.setAttribute('viewBox','0 0 24 24');
      const path=document.createElementNS(ns,'path');
      path.setAttribute('d',icons[name]);
      svg.append(path);
    }
    return svg;
  }
  const cardInfo=id=>cards[id.slice(3)]||[db.roles[id].name,db.roles[id].group,'case'];
  function roleCard(id){
    const r=db.roles[id];
    const [label,description,symbol]=cardInfo(id);
    const button=make('button',null,'roleCard'), badge=make('span',null,'roleIcon'), text=make('span');
    button.dataset.role=id;
    button.title=r.name;
    button.onclick=()=>go(id);
    badge.append(icon(symbol,true));
    text.append(make('strong',label),make('small',description));
    button.append(badge,text,icon('arrow'));
    return button;
  }
  const featured=['quantity-surveyor','bim-modeler','site-engineer','architect',
    'project-manager','structural-engineer','site-qa-qc','mep-engineer'].map(key=>'vn-'+key);
  const labels=new Map([
    ['Quản lý và điều hành','Quản lý'],['Thiết kế và tư vấn','Thiết kế & BIM'],
    ['Thi công và hiện trường','Thi công'],['Kinh tế và đấu thầu','Kinh tế'],['Vận hành và hỗ trợ','Vận hành']
  ]);
  const tabs=$('groupTabs'), all=Object.keys(db.roles);
  // Suggestions are opt-in. A free-form introduction still follows the
  // same routing rules as the CLI unless the user chooses a list item.
  const input=$('statement'), list=$('roleSuggestions');
  const searchIndex=all.map(id=>{
    const [short,description,symbol]=cardInfo(id);
    const terms=[short,db.roles[id].name,description].flatMap(s=>[plain(s),plain(locale.english(s))]);
    return {id,short,description,symbol,terms};
  });
  let active=-1;
  function closeList(){
    list.hidden=true;
    active=-1;
    input.setAttribute('aria-expanded','false');
    input.removeAttribute('aria-activedescendant');
  }
  function showList(){
    closeList();
    const query=plain(input.value);
    if(query.length<2||role)return;
    const matches=searchIndex.filter(entry=>entry.terms.some(term=>term.includes(query)));
    if(!matches.length)return;
    const rank=entry=>entry.terms.includes(query)?0:entry.terms.some(term=>term.startsWith(query))?1:2;
    matches.sort((a,b)=>rank(a)-rank(b));
    list.replaceChildren(...matches.map(({id,short,description,symbol})=>{
      const option=make('li');
      option.id='suggest-'+id;
      option.setAttribute('role','option');
      option.setAttribute('aria-selected','false');
      option.append(icon(symbol),make('span',short),make('small',description));
      option.onclick=()=>{closeList();go(id)};
      return option;
    }));
    list.hidden=false;
    list.scrollTop=0;
    input.setAttribute('aria-expanded','true');
  }
  input.addEventListener('input',e=>{if(!e.isComposing)showList()});
  input.addEventListener('compositionstart',closeList);
  input.addEventListener('compositionend',()=>{if(document.activeElement===input)showList()});
  input.addEventListener('blur',closeList);
  list.addEventListener('mousedown',e=>e.preventDefault());
  input.addEventListener('keydown',e=>{
    if(e.isComposing)return;
    if(e.key==='Escape'&&!list.hidden){
      closeList();
      e.preventDefault();
    }else if(e.key==='Enter'){
      e.preventDefault();
      if(active!==-1)list.children[active].click();
      else {closeList();identify()}
    }else if(e.key==='ArrowDown'||e.key==='ArrowUp'){
      if(list.hidden)showList();
      if(list.hidden)return;
      e.preventDefault();
      if(active!==-1)list.children[active].setAttribute('aria-selected','false');
      const count=list.children.length;
      active=e.key==='ArrowDown'?(active+1)%count:active<=0?count-1:active-1;
      const option=list.children[active];
      option.setAttribute('aria-selected','true');
      input.setAttribute('aria-activedescendant',option.id);
      option.scrollIntoView({block:'nearest'});
    }
  });
  document.addEventListener('guide-language',closeList);

  $('totalRoles').textContent=all.length;
  const groupIcons=new Map([['Quản lý','case'],['Thiết kế & BIM','layers'],['Thi công','helmet'],
    ['Kinh tế','chart'],['Vận hành','tools']]);
  for(const group of [null,...new Set([...labels.keys(),...groups.keys()])]){
    if(group&&!groups.has(group))continue;
    const name=group?(labels.get(group)||group):'Nổi bật';
    const b=make('button',name);
    b.prepend(icon(groupIcons.get(name)||'grid'));
    b.setAttribute('aria-controls','roleGrid');
    b.onclick=()=>{
      for(const item of tabs.children)item.setAttribute('aria-pressed',String(item===b));
      const ids=group?all.filter(id=>db.roles[id].group===group):featured.filter(id=>db.roles[id]);
      $('roleGrid').replaceChildren(...ids.map(roleCard));
      $('roleStatus').textContent=name+' · '+ids.length+' vị trí';
    };
    tabs.append(b);
  }
  tabs.firstChild.click();
  $('backRoles').onclick=()=>{
    const last=$('role').value;
    selectRole('');
    setPreset('');
    $('choose').scrollIntoView();
    const focus=[...$('roleGrid').children].find(b=>b.dataset.role===last)||$('role');
    focus.focus({preventScroll:true});
    focus.scrollIntoView({block:'nearest'});
  };
  const compact=matchMedia('(max-width: 1080px)');
  const prompt=$('statement').placeholder;
  function resizePrompt(){
    $('statement').placeholder=compact.matches?'Nhập vị trí của bạn…':prompt;
  }
  compact.addEventListener('change',resizePrompt);
  resizePrompt();

  // The tab bar and the header use the same fragment identifiers as older guides.
  const links=[...$('trialNav').children];
  const trials=links.map(a=>$(a.hash.slice(1)));
  for(const link of links){
    const a=make('a',link.textContent);
    a.href=link.hash;
    $('practiceLinks').append(a);
  }
  function mark(el,selected){
    if(selected)el.setAttribute('aria-current','location');
    else el.removeAttribute('aria-current');
  }
  function showTrial(panel){
    trials.forEach((section,i)=>{
      section.hidden=panel!==section;
      mark(links[i],panel===section);
      mark($('practiceLinks').children[i],panel===section);
    });
    // On a phone the tabs scroll in one row: bring the current one into view.
    const strip=$('trialNav'), current=links[trials.indexOf(panel)];
    if(current&&strip.scrollWidth>strip.clientWidth){
      const s=strip.getBoundingClientRect(), c=current.getBoundingClientRect();
      strip.scrollLeft+=c.left-s.left-(s.width-c.width)/2;
    }
  }
  function followFragment(hash){
    const target=$(hash.slice(1));
    const panel=target?.closest('#practice > .major');
    if(!panel)return;
    showTrial(panel);
    const destination=panel===target?$('practice'):target;
    requestAnimationFrame(()=>destination.scrollIntoView());
  }
  showTrial(trials[0]);
  window.addEventListener('hashchange',()=>followFragment(location.hash));
  window.addEventListener('load',()=>followFragment(location.hash));

  const nav=$('siteNav'), menu=$('menuToggle');
  const menus=[...document.querySelectorAll('.siteHeader details')];
  function expand(open){
    nav.classList.toggle('expanded',open);
    menu.setAttribute('aria-expanded',String(open));
    menu.setAttribute('aria-label',open?'Đóng điều hướng':'Mở điều hướng');
    if(!open)for(const d of menus)if(nav.contains(d))d.open=false;
  }
  menu.onclick=()=>{
    const open=!nav.classList.contains('expanded');
    expand(open);
    if(open)nav.firstElementChild.focus();
  };
  matchMedia('(max-width: 950px)').addEventListener('change',()=>expand(false));
  function dismissOutside(target){
    for(const d of menus)if(!d.contains(target))d.open=false;
    if(!nav.contains(target)&&!menu.contains(target))expand(false);
  }
  document.addEventListener('focusin',e=>dismissOutside(e.target));
  document.addEventListener('click',e=>{
    if(e.defaultPrevented||e.ctrlKey||e.metaKey||e.shiftKey||e.altKey)return;
    const a=e.target.closest('a[href^="#"]');
    dismissOutside(e.target);
    if(!a)return;
    expand(false);
    followFragment(a.hash);
  });
  document.addEventListener('keydown',e=>{
    if(e.key!=='Escape')return;
    const current=menus.find(d=>d.open);
    if(current){
      current.open=false;
      current.querySelector('summary').focus();
    }else if(nav.classList.contains('expanded')){
      expand(false);
      menu.focus();
    }
  });
  // The logo returns to the start view, not only to the top of the page.
  document.querySelector('.siteHeader .logo').addEventListener('click',e=>{
    if(e.ctrlKey||e.metaKey||e.shiftKey||e.altKey)return;
    e.preventDefault();
    dismissOutside(e.target);
    selectRole('');
    setPreset('');
    $('statement').value='';
    if(location.hash)history.pushState(null,'',location.pathname+location.search);
    scrollTo({top:0});
  });

  const [start,practice,library,desktop,help]=nav.children;
  const sections=[['choose',start],['practice',practice],['workguide',help],
    ['library',library],['desktop',desktop],['setup',help],['faq',help]];
  let scheduled=false;
  function syncNavigation(){
    const top=document.querySelector('.siteHeader').offsetHeight+50;
    let current=start;
    for(const [id,item] of sections)if($(id).getBoundingClientRect().top<=top)current=item;
    for(const item of nav.children){
      if(item.tagName==='A')mark(item,item===current);
      else item.classList.toggle('selected',item===current);
    }
    scheduled=false;
  }
  function schedule(){
    if(!scheduled)requestAnimationFrame(syncNavigation);
    scheduled=true;
  }
  window.addEventListener('scroll',schedule,{passive:true});
  window.addEventListener('resize',schedule);
  schedule();
})();
