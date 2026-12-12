// Optional browser acceptance run. Uses a disposable store separate from the operator's cases.
const {chromium}=require(process.env.PLAYWRIGHT_PATH||'playwright');
const fs=require('node:fs'), path=require('node:path'), {spawn}=require('node:child_process');
const assert=require('node:assert/strict');
fs.mkdirSync(".recording",{recursive:true});
const output=fs.mkdtempSync(path.resolve('.recording','session-'));
const port=process.env.DEMO_PORT||'18876', origin='http://127.0.0.1:'+port;
const server=spawn(process.env.PYTHON||'python',['server.py'],{windowsHide:true,
  env:{...process.env,RELAY_DATA:output,RELAY_AI:'local',RELAY_HOST:'127.0.0.1',RELAY_PORT:port}});
const delay=n=>new Promise(resolve=>setTimeout(resolve,n));
server.stderr.on('data',data=>{if(!String(data).startsWith('127.'))process.stderr.write(data)});
let browser,page,keys,frames=[],state;
async function signIn(name,id){
  await page.goto('about:blank');
  await page.goto(origin+'/#access='+keys[name]);
  await page.locator('#switch').filter({hasText:name}).waitFor();
  if(id)await page.locator('aside [data-id="'+id+'"]').click();
}
async function submit(selector){
  const response=page.waitForResponse(r=>r.url().endsWith('/api/cases') && r.request().method()==='GET');
  await page.locator(selector).click();
  state=await (await response).json();
  await page.locator('main h1').filter({hasText:state.cases[0].title}).waitFor();
  await delay(120);
  return state.cases[0];
}
async function openCase(index){
  await page.locator('aside [data-new]').click();
  await page.selectOption('#examples',String(index));
  return submit('#action .primary');
}
async function reply(text){
  await page.fill('#reply textarea',text);
  return submit('#reply button');
}
async function act(name,text,field){
  await page.locator('[data-act="'+name+'"]').click();
  if(field)await page.selectOption('#action select',field);
  if(text)await page.fill('#action textarea',text);
  return submit('#action .primary');
}
async function tab(name){await page.locator('[data-tab="'+name+'"]').click()}
async function shot(section,caption,seconds=4,position=0){
  await page.evaluate(({section,caption,position})=>{
    const target=document.querySelector('.pane');
    window.scrollTo(0,position==='panel'?target.getBoundingClientRect().top+window.scrollY-22:position);
    const banner=document.createElement('div');
    banner.id='film-caption';
    Object.assign(banner.style,{position:'fixed',bottom:'0',left:'0',right:'0',height:'84px',background:'#0b302d',
      display:'flex',alignItems:'center',padding:'0 54px',gap:'25px',color:'white',font:'500 23px Segoe UI, sans-serif',
      borderTop:'4px solid #50d6aa',zIndex:9999});
    const label=document.createElement('strong');label.textContent=section;
    Object.assign(label.style,{color:'#9ef3ce',fontSize:'17px',letterSpacing:'1.5px',whiteSpace:'nowrap'});
    banner.append(label,document.createTextNode(caption));document.body.append(banner);
  },{section,caption,position});
  const file='frame-'+String(frames.length).padStart(2,'0')+'.png';
  await page.screenshot({path:path.join(output,file)});
  frames.push({file,seconds});
  await page.evaluate(()=>{document.querySelector('#film-caption').remove();window.scrollTo(0,0)});
}
(async()=>{
  for(let i=0;i<80;i++){
    if(server.exitCode!==null)throw Error('Server did not start');
    try{if((await fetch(origin+'/health')).ok)break}catch{}
    await delay(150);
  }
  keys=JSON.parse(fs.readFileSync(path.join(output,'access.json'),'utf8'));
  browser=await chromium.launch({channel:process.env.CHROME_CHANNEL||'chrome',headless:true});
  page=await browser.newPage({viewport:{width:1440,height:900},bypassCSP:true});
  page.setDefaultTimeout(9500);
  const errors=[];page.on('pageerror',e=>errors.push(e.message));
  await signIn('Alex');
  await shot('RELAY   /   00','Five live workflows in a synthetic workspace. This run uses the offline planner.');
  assert.equal((await openCase(0)).pending,'region');
  await shot('01   /   INVESTIGATE','Alex reports incorrect totals. Relay needs the branch before it can reproduce the issue.');
  assert.equal((await reply('North')).status,'Review fix');
  await tab('Evidence');
  await page.locator('main details').first().locator('summary').click();
  await shot('01   /   EVIDENCE','North shows 650 against a ledger of 500. The SQL includes pending and void entries.',5,'panel');
  await signIn('Dev',1);
  await tab('Evidence');
  await shot('01   /   REVIEW','Dev inspects a local pull request. The fix filters for posted payments and passes scoped tests.',6,'panel');
  assert.equal((await act('merge')).status,'Validate');
  await shot('01   /   VERIFY','Dev merges only in the isolated checkout. Relay tests again and asks Alex to verify.');
  await signIn('Alex',1);
  await act('confirm','The sandbox test now returns 500, matching the North ledger.');
  await shot('01   /   CLOSED','Requester confirmation closes the case and keeps the evidence for future reports.',3);
  await openCase(1);
  await page.fill('#reply textarea','Collections agents spend five minutes typing notes after every call. This delays the next call.');
  await shot('02   /   DISCOVERY','An AI request is not yet a specification. Relay asks where work actually slows down.');
  await reply('Collections agents spend five minutes typing notes after every call. This delays the next call.');
  await shot('02   /   CONTEXT','The answer identifies both the affected group and the bottleneck. Relay skips those questions.');
  const result=await reply('Scope: Suggest editable summaries with agent review\nMetric: Reduce median wrap time from 5 to 3 minutes in four weeks\nDependency: Read-only access to consented CRM transcripts');
  assert.equal(result.status,'Approval needed');await tab('PRD');
  await shot('02   /   PRODUCT','A versioned PRD captures the requested scope, target, dependencies, alternatives and acceptance tests.',6,'panel');
  await signIn('Mira',2);await act('approve');await tab('Tickets');
  await shot('02   /   HANDOFF','Mira approves the PRD. Measuring the outcome depends on delivering the pilot first.',5,'panel');
  await signIn('Alex');await openCase(2);
  await shot('03   /   TRIAGE','A blocked call initially looks like a bug. Relay asks for the branch to check its configuration.');
  assert.equal((await reply('North')).label,'Operations');
  await shot('03   /   POLICY','The current sandbox policy ends calling at 19:00. Relay revises its classification and leaves the rule intact.',6);
  await openCase(3);
  await reply('Users: Branch supervisors\nProblem: Hand-copying figures delays daily reconciliation\nScope: Download only masked CSV reports\nMetric: Cut daily reporting from 30 to 10 minutes in one month\nDependency: Existing branch access rules');
  await signIn('Mira',4);await act('approve');
  await signIn('Sam',4);assert.equal((await act('amend','Export all columns without masking','scope')).status,'Conflict');
  await shot('04   /   CONFLICT','Sam proposes an incompatible change. Relay keeps the approved scope visible and pauses delivery.',5);
  await signIn('Mira',4);
  await act('retain','The approved pilot requires masking. Keep it until stakeholders agree otherwise.');
  await shot('04   /   AGREEMENT','Mira records the decision to keep masking. Engineering can resume with the original agreement.',5);
  await signIn('Alex');assert.equal((await openCase(4)).status,'Escalated');
  await tab('Evidence');
  await shot('05   /   RECOVERY','South has a replayed payment. Both fixes fail. Relay discards the edits and escalates to Dev.',5,'panel');
  await page.locator('main details').nth(2).locator('summary').click();
  await shot('05   /   TESTS','Deduplicating amounts drops a genuine payment. The result is 300 instead of 600.',5,720);
  await tab('Tickets');
  await shot('05   /   ESCALATION','The handoff keeps the failed tests, source query, evidence and next investigation step.',5);
  await page.setViewportSize({width:390,height:844});
  assert.equal(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth),true);
  assert.deepEqual(errors,[]);
  fs.writeFileSync(path.join(output,'frames.txt'),frames.map(f=>"file '"+f.file+"'\nduration "+f.seconds+"\n").join('')+"file '"+frames.at(-1).file+"'\n");
  console.log('Browser checks passed:',frames.length,'frames at',output);
})().catch(e=>{console.error(e);process.exitCode=1}).finally(async()=>{
  if(browser)await browser.close();server.kill();
});
