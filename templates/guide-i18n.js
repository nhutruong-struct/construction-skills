// The original package, record identifiers, file exports and user input stay in their
// source language. Translate interface text and attributes only, including SVG text.
const locale=(()=>{
  const {strings:dictionary,library}=JSON.parse(document.getElementById('english').textContent);
  const normalized=s=>s.trim().replace(/\s+/g,' ');
  const patterns=[];
  for(const [key,target] of Object.entries(dictionary)){
    if(!/\{\d+\}/.test(key))continue;
    const parts=key.split(/\{\d+\}/);
    const escaped=parts.map(s=>s.replace(/[.*+?^${}()|[\]\\]/g,'\\$&'));
    patterns.push({prefix:parts[0],suffix:parts.at(-1),weight:parts.join('').length,
      match:new RegExp('^'+escaped.join('(.+?)')+'$','u'),target});
  }
  patterns.sort((a,b)=>b.weight-a.weight);
  const cache=new Map();
  function english(source,depth=0){
    const key=normalized(source);
    if(!key)return source;
    if(Object.hasOwn(dictionary,key))return dictionary[key];
    if(cache.has(key))return cache.get(key);
    if(depth>4||key.length>3000)return source;
    for(const rule of patterns){
      if(!key.startsWith(rule.prefix)||!key.endsWith(rule.suffix))continue;
      const values=rule.match.exec(key);
      if(!values)continue;
      const result=rule.target.replace(/\{(\d+)\}/g,(_,n)=>english(values[Number(n)+1]||'',depth+1));
      cache.set(key,result);
      return result;
    }
    // Some controls compose multiple labels with separators.
    if(source.includes('\n')||key.includes(' · ')){
      return source.split(/(\n+| · )/).map((s,i)=>i%2?s:english(s,depth+1)).join('');
    }
    // Switch separators in metric values originating in vi-VN. Never parse or
    // round the value. Leave version numbers, IDs, ISO dates and file paths intact.
    return source.replace(/(?<![\w.,/])(?:\d{1,3}(?:\.\d{3})+(?:,\d+)?|\d+,\d+)(?!\d|[.,]\d)/g,
      number=>number.replace(/[.,]/g,c=>c==='.'?',':'.'));
  }
  const isEnglish=()=>preferences.language==='en';
  const t=s=>isEnglish()?english(s):s;
  // The log uses different terminology from the filters and diagram controls.
  function field(name){
    if(!isEnglish())return name;
    return dictionary['field.'+name]??english(name);
  }
  const attributes=['alt','aria-label','aria-description','aria-valuetext','placeholder','title','label','data-label','content'];
  const originals=new WeakMap();
  function render(node,key,source,write){
    if(!source||!source.trim())return;
    const states=originals.get(node);
    const previous=states?.get(key);
    const raw=previous&&source===previous.display?previous.raw:source;
    let display=raw;
    if(isEnglish()){
      const isField=key==='text'&&node.parentElement.closest('#draftInputs label');
      const value=isField?field(raw.trim()):english(raw.trim());
      if(value!==raw.trim())display=raw.match(/^\s*/)[0]+value+raw.match(/\s*$/)[0];
    }
    if(display!==source){
      if(!states)originals.set(node,new Map());
      originals.get(node).set(key,{raw,display});
      write(display);
    }
  }
  const skip='script,style,pre,code,[translate="no"]';
  function translate(node){
    if(node.nodeType===Node.TEXT_NODE){
      render(node,'text',node.data,value=>{node.data=value});
    }else if(node.nodeType===Node.ELEMENT_NODE){
      if(node.matches(skip))return;
      for(const attr of attributes){
        if(node.hasAttribute(attr))render(node,attr,node.getAttribute(attr),value=>node.setAttribute(attr,value));
      }
      if(node.tagName!=='TEXTAREA')for(const child of node.childNodes)translate(child);
    }
  }
  // Rendering keeps the original DOM, event handlers, selected tab, form values
  // and SVG coordinates intact. Only newly changed subtrees need another pass.
  const observer=new MutationObserver(records=>{
    observer.disconnect();
    try{
      for(const change of records){
        const parent=change.target.nodeType===Node.TEXT_NODE?change.target.parentElement:change.target;
        if(!parent?.isConnected||parent.closest(skip))continue;
        if(change.type==='childList'){
          for(const child of change.addedNodes)if(child.isConnected)translate(child);
        }else if(change.type==='attributes'){
          const name=change.attributeName;
          render(parent,name,parent.getAttribute(name),v=>parent.setAttribute(name,v));
        }else translate(change.target);
      }
    }finally{watch()}
  });
  function watch(){
    if(isEnglish())observer.observe(document.body,{childList:true,subtree:true,characterData:true,
      attributes:true,attributeFilter:attributes});
  }
  function controls(){
    document.getElementById('languageCode').textContent=preferences.language.toUpperCase();
    for(const button of document.querySelectorAll('[data-language]'))
      button.setAttribute('aria-pressed',String(button.dataset.language===preferences.language));
    for(const button of document.querySelectorAll('[data-theme-choice]'))
      button.setAttribute('aria-pressed',String(button.dataset.themeChoice===preferences.theme));
  }
  function applyLanguage(){
    observer.disconnect();
    controls();
    translate(document.querySelector('title'));
    translate(document.querySelector('meta[name="description"]'));
    translate(document.body);
    watch();
    document.dispatchEvent(new Event('guide-language'));
  }
  function start(){
    for(const button of document.querySelectorAll('.prefMenu button')){
      button.onclick=()=>{
        const menu=button.closest('details');
        menu.open=false;
        menu.querySelector('summary').focus({preventScroll:true});
        if(button.hasAttribute('data-language')){
          preferences.set('language',button.dataset.language);
          applyLanguage();
        }else{
          preferences.set('theme',button.dataset.themeChoice);
          controls();
        }
      };
    }
    applyLanguage();
  }
  return {start,t,field,english,isEnglish,library};
})();
