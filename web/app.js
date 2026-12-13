'use strict';
const $ = selector => document.querySelector(selector);
const app = $('#app'), dialog = $('#dialog');
const esc = value => String(value ?? '').replace(/[&<>"']/g, ch =>
  ({'&':'&amp;', '<':'&lt;', '>':'&gt;', '"':'&quot;', "'":'&#39;'}[ch]));
const logo = `<div class="brand"><span class="mark"><svg width="25" height="25" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5"><path d="M3 15L11 7H20M14 2L20 7L14 13M4 9L8 5M9 19H17L21 15"/></svg></span>Relay</div>`;
const samples = [
  ['01 / Collection totals','The collection dashboard is showing incorrect numbers.'],
  ['02 / Product discovery','We need AI to improve agent productivity.'],
  ['03 / Calling hours','The system is not allowing agents to call customers after 7 PM. Please fix this.'],
  ['04 / Competing requests','We need an option to download reports.'],
  ['05 / Failed repair','South collection totals are incorrect.']
];
const labels = {approve:'Approve PRD', amend:'Propose change', retain:'Keep agreement', accept:'Accept revision',
  merge:'Merge in sandbox', reject:'Reject patch', correct:'Correct classification', confirm:'Verify & close',
  reopen:'Reopen case', complete:'Complete ticket', block:'Flag blocker', retry:'Reinvestigate',
  link:'Confirm duplicate', distinct:'Keep separate',note:'Add note',reply:'Send reply',create:'Open case'};
const prompts = {confirm:'How did you verify the original outcome?',complete:'What was delivered? Include test or measurement evidence.',
  correct:'What evidence supports the correction?',reopen:'What is still wrong?',amend:'Proposed replacement text',
  accept:'Why accept this change?',retain:'Why keep the previous agreement?',block:'What is blocking delivery?',
  reject:'Why should the proposed fix be rejected?',note:'Add a note or feedback for the case team.'};
let state, key=sessionStorage.getItem('relay')||'', selected=Number(sessionStorage.getItem('selected')),
    tab='Activity', busy=false, timer;
if(location.hash.startsWith('#access=')){
  key=location.hash.slice(8);
  history.replaceState(null,'','/');
}
const current = () => state?.cases.find(c=>c.id===selected);
const badge = s => `<span class="pill ${['Conflict','Escalated','Failed'].includes(s)?'bad':
  ['Closed','Passed','Review fix','Validate'].includes(s)?'good':s==='Needs context'?'warn':''}">${esc(s)}</span>`;
const button = (a, primary=false) => `<button data-act="${a}" class="${primary?'primary':''}">${labels[a]}</button>`;
const block = x => `<pre>${esc(typeof x==='string'?x:JSON.stringify(x,null,2))}</pre>`;
const pairs = obj => `<dl>${Object.entries(obj).map(([k,v])=>`<dt>${esc(k)}</dt><dd>${Array.isArray(v)?
  '<ul>'+v.map(i=>' <li>'+esc(i)+'</li>').join('')+'</ul>':esc(v)}</dd>`).join('')}</dl>`;
function notice(s){
  clearTimeout(timer); $('#notice').textContent=s;$('#notice').hidden=false;
  timer=setTimeout(()=>$('#notice').hidden=true,4500);
}
async function api(body){
  const res=await fetch('/api/cases',{method:body?'POST':'GET',
    headers:{Authorization:'Bearer '+key,'Content-Type':'application/json'},body:body?JSON.stringify(body):undefined});
  const data=await res.json();
  if(!res.ok) throw Error(data.error);
  return data;
}
function signIn(error=''){
  app.innerHTML=`<form class="signin stack" id="login">${logo}<h1>Open your workspace</h1>
    <p class="muted">Use your local role key from .data/access.json or the private launch page.</p>
    <input type="password" required aria-label="Access key" placeholder="Local access key" autocomplete="off">
    <button class="primary">Sign in</button><p class="error">${esc(error)}</p></form>`;
}
async function load(){
  try{
    state=await api();sessionStorage.setItem('relay',key);
    if(!current())selected=state.cases[0]?.id||0;
    render();
  }catch(e){signIn(e.message)}
}
function inbox(filter=''){
  return state.cases.filter(c=>(c.id+' '+c.title+' '+c.label+' '+c.status).toLowerCase().includes(filter.toLowerCase()))
    .map(c=>`<button class="case ${c.id===selected?'active':''}" data-id="${c.id}">
    <span class="bar"><small>#${c.id}</small>${badge(c.status)}</span><b>${esc(c.title)}</b></button>`).join('')
    ||'<p class="muted">No matching cases.</p>';
}
function empty(){
  return `<section class="hero stack"><div class="eyebrow">Product & engineering</div>
    <h1>What needs attention?</h1><p>Describe a problem in your own words. Relay gathers evidence, checks assumptions and tracks the outcome.</p>
    ${state.role==='requester'?'<button class="primary" data-new>＋ Open a case</button>':'<p>Sign in as Alex to report an issue.</p>'}</section>
    ${state.role==='requester'?`<h2>Try a sandbox scenario</h2><div class="samples">${samples.map(([name,text],i)=>
      `<button class="sample" data-sample="${i}"><span class="eyebrow">${name}</span>${text}</button>`).join('')}</div>`:''}`;
}
function evidence(c){
  const r=c.review;
  if(c.dialer)return `<h2>Policy lookup</h2>${block(c.dialer)}`;
  if(!r)return '<h2>Reported facts</h2>'+pairs(c.facts)+'<p class="muted">No sandbox repair has run.</p>';
  return `<div class="bar"><h2>Sandbox investigation</h2>${badge(r.ready?'Passed':'Failed')}</div>
    <p>${esc(r.finding)}</p>
    <div class="tags">${badge('Dashboard '+r.api.total)}${badge('Ledger '+r.api.ledger)}${badge(r.api.region)}</div>
    <p>${esc(r.api.log)}</p><details><summary>Database rows, SQL and baseline</summary>
    ${block(r.api.rows)+block(r.source)+block(r.base.output)}</details>
    ${r.attempts.map((a,i)=>`<div class="item stack"><div class="bar"><strong>${i+1}. ${esc(a.hypothesis)}</strong>${badge(a.pass?'Passed':'Failed')}</div>
    <details><summary>Test output</summary>${block(a.query)+block(a.output)}</details></div>`).join('')}
    ${r.ready?`<h3>Local pull request #${c.id}</h3><small>fix/posted-totals → main · ${esc(r.head.slice(0,9))}</small>${block(r.diff)}`:''}
    ${r.validation?block(r.validation):''}`;
}
function panel(c){
  if(tab==='Evidence')return evidence(c);
  if(tab==='PRD')return c.prd?`<div class="bar"><h2>Product requirements · v${c.versions.length}</h2>
    ${badge(c.approved?'Approved by '+c.approved:'Draft')}</div>${pairs(c.prd)}
    <details><summary>Version history (${c.versions.length})</summary>${block(c.versions)}</details>`:'<h2>Discovery in progress</h2>'+pairs(c.facts);
  if(tab==='Tickets')return '<h2>Engineering queue</h2>'+c.tickets.map((t,i)=>`<div class="item stack">
    <div class="bar"><strong>${i+1}. ${esc(t.task)}</strong>${badge(t.status)}</div>
    <p>${esc(t.details)}</p>${pairs({'Acceptance':t.acceptance,'Depends on':t.depends.join(', ')||'None','Evidence':t.evidence||'Pending'})}</div>`).join('');
  return `<div class="bar"><h2>Activity</h2><small>Newest first · ${c.events.length} events</small></div>`+
    [...c.events].reverse().map(e=>`<div class="item"><div class="bar"><strong>${esc(e.actor)} · ${esc(e.kind)}</strong>
      <small>${new Date(e.at).toLocaleTimeString()}</small></div><p>${esc(e.text)}</p></div>`).join('');
}
function detail(c){
  const actions=c.actions.filter(a=>a!=='reply' && a!=='note');
  const last=[...c.events].reverse().find(e=>e.kind==='next');
  const tabs=['Activity','Evidence',...((c.prd||c.route==='product')?['PRD']:[]),...(c.tickets.length?['Tickets']:[])];
  if(!tabs.includes(tab))tab='Activity';
  return `<div class="bar"><div class="eyebrow">Case #${c.id} / ${esc(c.requester)} / Revision ${c.revision}</div>
    <div class="tags">${badge(c.label)}${badge(c.status)}</div></div><h1>${esc(c.title)}</h1>
    <div class="grid"><div>
    <section class="box stack next"><div class="eyebrow">${c.status==='Closed'?'Outcome':'Next · '+esc(c.owner)}</div>
    <h2>${esc(last?.text)}</h2>
    ${c.conflict?pairs({'Agreed':c.conflict.old,['Proposed by '+c.conflict.by]:c.conflict.new}):''}
    ${c.proposed&&c.actions.includes('link')?'<p>Possible match with case #'+c.proposed+'. Same incident?</p>':''}
    ${c.actions.includes('reply')?`<form id="reply" class="stack"><textarea aria-label="Reply" required maxlength="2400" placeholder="Add context or answer in your own words…"></textarea><button class="primary">Send reply</button></form>`:''}
    <div class="row">${actions.map((a,i)=>button(a,i===0&&!c.actions.includes('reply'))).join('')}${c.actions.includes('note')?button('note'):''}</div></section>
    <nav class="pane">${tabs.map(a=>`<button class="tab ${a===tab?'chosen':''}" data-tab="${a}">${a}</button>`).join('')}</nav>
    <section class="box stack">${panel(c)}</section></div>
    <div><section class="box stack"><h3>Decision summary</h3><p>${esc(c.reason)}</p>
    <div class="item"><span class="eyebrow">Known facts</span>${Object.keys(c.facts).length?pairs(c.facts):'<p class="muted">Awaiting context</p>'}</div></section>
    ${c.related.length?`<section class="box stack"><h3>Related cases</h3>${c.related.map(p=>`<button data-id="${p.id}">#${p.id} · ${esc(p.title)}</button>`).join('')}</section>`:''}
    <section class="box stack"><h3>Trace</h3>${pairs({'Last turn planner':c.stats.at(-1)?.engine,'Last turn':c.stats.at(-1)?.ms+' ms',
      'Reported tokens across all turns':c.stats.reduce((n,s)=>n+s.tokens,0),'Follow-up':['Closed','Watching'].includes(c.status)?'—':new Date(c.due*1000).toLocaleString()})}
      <details><summary>Turn history</summary>${c.stats.map((s,i)=>`<p class="muted">${i+1}. ${esc(s.engine)} · ${s.ms} ms · ${s.tokens} tokens</p>`).join('')}</details>
      <button id="export">Download case JSON</button></section></div></div>`;
}
function render(){
  sessionStorage.setItem('selected',selected);
  app.innerHTML=`<header class="bar">${logo}<div class="row"><small>${esc(state.model)} · Synthetic workspace</small>
    <button id="refresh">Refresh</button><button id="switch">${state.who} / ${state.role} ↗</button></div></header>
    <div class="layout"><aside><div class="bar"><h2>Cases</h2>${badge(state.cases.length)}</div>
    ${state.role==='requester'?'<button class="primary" data-new>＋ New case</button>':''}
    <input id="filter" placeholder="Search cases…" aria-label="Filter cases"><div id="inbox">${inbox()}</div></aside>
    <main>${current()?detail(current()):empty()}</main></div>`;
}
function modal(action, sample){
  const c=current();
  const fields=action==='correct'?['Bug','New feature','Enhancement','Operations']:action==='amend'?
    Object.keys(c.facts).filter(k=>['users','problem','metric','scope','dependency'].includes(k)):[];
  const prompt=action==='create'?'What would you like to solve?':prompts[action];
  dialog.innerHTML=`<form id="action" class="stack" data-action="${action}">
    <div class="bar"><h2>${labels[action]}</h2><button type="button" id="cancel" aria-label="Cancel">×</button></div>
    ${action==='create'?`<select id="examples" aria-label="Sample report"><option value="">Start from a sample (optional)</option>${samples.map(([n],i)=>`<option value="${i}">${n}</option>`).join('')}</select>`:''}
    ${fields.length?`<select aria-label="Field">${fields.map(k=>'<option>'+k+'</option>').join('')}</select>`:''}
    ${prompt?`<label>${prompt}<textarea required maxlength="2400" rows="4">${esc(samples[sample]?.[1])}</textarea></label>`:
    `<p>Confirm this action on case #${c.id} as ${state.who}?</p>`}
    <p class="muted">Use synthetic data only. Actions are logged.</p><p class="error"></p><button class="primary">${labels[action]}</button></form>`;
  dialog.showModal();
}
document.addEventListener('click',e=>{
  const b=e.target.closest('button');if(!b||busy)return;
  const d=b.dataset;
  if(b.id==='cancel')dialog.close();
  if(b.id==='switch'){sessionStorage.removeItem('relay');key='';signIn()}
  if(b.id==='refresh')load();
  if(b.id==='export'){
    const a=document.createElement('a');a.href=URL.createObjectURL(new Blob([JSON.stringify(current(),null,2)],{type:'application/json'}));
    a.download='case-'+selected+'.json';a.click();setTimeout(()=>URL.revokeObjectURL(a.href),1000);
  }
  if(d.id){selected=Number(d.id);tab='Activity';render();window.scrollTo(0,0)}
  if(d.tab){tab=d.tab;render()}
  if('new' in d || 'sample' in d)modal('create',d.sample);
  if(d.act)modal(d.act);
});
document.addEventListener('input',e=>{
  if(e.target.id==='filter')$('#inbox').innerHTML=inbox(e.target.value);
  if(e.target.id==='examples')$('#action textarea').value=samples[e.target.value]?.[1]||'';
});
document.addEventListener('submit',async e=>{
  e.preventDefault();if(busy)return;
  const form=e.target;
  if(form.id==='login'){key=form.querySelector('input').value.trim();return load()}
  const action=form.dataset.action||'reply';
  const send=form.querySelector('.primary');busy=true;send.disabled=true;send.textContent='Working…';
  try{
    const result=await api({id:selected,revision:current()?.revision,action,text:form.querySelector('textarea')?.value||'',
      field:form.querySelector('select')?.value});
    selected=result.id;dialog.close();tab='Activity';await load();window.scrollTo(0,0);
  }catch(ex){
    if(dialog.open)$('#action .error').textContent=ex.message;else notice(ex.message);
  }finally{busy=false;send.disabled=false;send.textContent=labels[action]}
});
// Signal changes without overwriting an in-progress reply or review.
setInterval(async()=>{
  if(!key||!state||busy||document.hidden||dialog.open)return;
  try{const updated=await api();if(updated.cases.some(c=>state.cases.find(p=>p.id===c.id)?.revision!==c.revision))
    notice('Case updates available. Refresh to view.')}catch{}
},15000);
if(key)load();else signIn();
