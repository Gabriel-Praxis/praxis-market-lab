/* No broker credentials or control tokens belong in source, logs or query strings. */
'use strict';
const $ = id => document.getElementById(id);
const demo = document.body.dataset.demo === 'true';
let token = demo ? '' : sessionStorage.getItem('praxisOperatorToken') || '';
let latest = null;
let researchValue=null;
const fixture = {version:3,mode:'DEMO',connected:true,code:'SYNTHETIC_FIXTURE',profile:'weekly',symbol:'SPY',
  feed:'iex',market_open:false,position_count:0,open_order_count:0,orders_enabled:false,
  local_paper_capability:true,paused:false,data_revision:false,models:[
    {symbol:'SPY',trend_weight:.5,labels:0},{symbol:'QQQ',trend_weight:.5,labels:0},{symbol:'IWM',trend_weight:.5,labels:0}],
  decisions:[{symbol:'SPY',profile:'weekly',period:'DEMO PERIOD',execution:'SHADOW'},
    {symbol:'QQQ',profile:'monthly',period:'DEMO PERIOD',execution:'SHADOW'},
    {symbol:'IWM',profile:'intraday',period:'DEMO PERIOD',execution:'SHADOW_ONLY'}],
  account_connected:false,market_data_connected:false,feedback:[],model_updates:[],legacy_unlabeled_decisions:0,
  label_protocol:'NEXT_SESSION_AFTER_OBSERVATION_V2',
  readiness:{account:false,market_data:false,account_unrestricted:false,ownership:false,no_pending_orders:true,
    ledger_review_clear:true,research_basis_clear:true,local_capability:true}};
fixture.news={code:'DEMO_NO_COLLECTOR',items:[],sources:[]};
const money=value=>value===null||value===undefined?'—':Number.isFinite(Number(value))?new Intl.NumberFormat(undefined,{style:'currency',currency:'USD'}).format(Number(value)):'—';
const percent=value=>value===null||value===undefined?'—':Number.isFinite(Number(value))?(Number(value)*100).toFixed(2)+'%':'—';
function text(id,value){$(id).textContent=value;}
function render(data){
  latest=data;
  const stale=data.checked_at && Date.now()-Date.parse(data.checked_at)>150000;
  const ok=data.connected && !stale;
  text('connection',demo?'Preview only. These controls change a local fixture; no worker is connected.':
    ok?'Paper account and market-data checks succeeded.':stale?'Worker evidence is stale. Check the Windows process.':
      data.account_connected?'Account reads succeeded; market data is unavailable. Orders disabled. '+(data.code||''):
      'Waiting for fresh paper and IEX evidence. '+(data.code||''));
  $('connection').className='notice '+(ok?'good':'bad');
  text('account',demo?'Fixture':data.account_connected&&!stale?'Connected':'Unverified');
  text('checked',demo?'Invented values · no live evidence':data.last_success?new Date(data.last_success).toLocaleString():'No successful check');
  text('armed',data.orders_enabled?'Armed':'Disabled');
  text('capability',data.paused?'Review latch active':data.local_paper_capability?'Local paper capability enabled':'Shadow mode · local flag required');
  text('market',data.market_open===true?'Open':data.market_open===false?'Closed':'—');
  text('counts',`${data.position_count??'—'} / ${data.open_order_count??'—'}`);
  text('selection',`${data.profile} / ${data.symbol}`);
  $('arm').disabled=!ok || !data.local_paper_capability || data.paused || data.data_revision ||
    (!demo && Object.values(data.readiness||{}).some(value=>value!==true));
  text('command',data.last_command||'');
  const labels={account:'Account reads',market_data:'Market data',account_unrestricted:'Account restrictions',
    ownership:'Position ownership',no_pending_orders:'Pending orders',ledger_review_clear:'Order journal',
    research_basis_clear:'Research time basis',local_capability:'Local paper capability'};
  $('readiness').replaceChildren();
  for(const [key,value] of Object.entries(data.readiness||{})){const card=document.createElement('article');
    const name=document.createElement('strong');name.textContent=labels[key]||key;
    const state=document.createElement('small');state.textContent=demo?'Preview fixture only':value?'Check passed':'Not ready / review required';
    card.append(name,state);$('readiness').append(card);}
  $('models').replaceChildren();
  for(const item of data.models||[]){const card=document.createElement('article');
    const name=document.createElement('strong');name.textContent=item.symbol;
    const info=document.createElement('small');info.textContent=`Trend ${Math.round(item.trend_weight*100)}% / momentum ${Math.round((1-item.trend_weight)*100)}% · ${item.labels} matured daily labels`;
    card.append(name,info);$('models').append(card);}
  $('decisions').replaceChildren();
  for(const item of data.decisions||[]){const row=document.createElement('tr');
    for(const field of ['symbol','profile','period','execution']){const cell=document.createElement('td');cell.textContent=item[field];row.append(cell);}
    $('decisions').append(row);}
  $('empty').hidden=!!data.decisions?.length;
  text('feedback-status',demo?'No live observations or matured labels in this preview.':
    `Protocol: next-session base after the observation date. ${data.legacy_unlabeled_decisions||0} older observations excluded where that basis was not recorded.`);
  $('feedback').replaceChildren();
  for(const item of data.feedback||[]){const row=document.createElement('tr');
    const values=[`${item.symbol} / ${item.profile}`,item.base_day||'Legacy',item.target_day,
      `${(item.trend_reward*100).toFixed(2)}% / ${(item.momentum_reward*100).toFixed(2)}%`];
    for(const value of values){const cell=document.createElement('td');cell.textContent=value;row.append(cell);}
    $('feedback').append(row);}
  const score=data.paper_scorecard||{};
  text('gross-pnl',demo?'Demo only':money(score.marked_gross_pnl));
  text('paper-dd',demo?'—':percent(score.sampled_gross_drawdown));
  text('paper-turnover',demo?'—':score.turnover_multiple?Number(score.turnover_multiple).toFixed(3)+'×':'—');
  text('broker-equity',demo?'—':money(score.broker_equity));
  text('paper-note',demo?'No broker-journal performance is present in this fixture.':score.valid_mark?
    'Gross own-fill accounting with a verified position match and current bid mark. Net results remain unavailable.':
    'A fresh, verified profit mark is unavailable. Retained historical marks must not be treated as a current account valuation.');
  text('paper-details',demo?'No real positions, fills or account values.':
    `Orders with fills: ${score.orders_with_fills??'—'} · observed fill updates: ${score.observed_fill_updates??'—'} · rejected: ${score.rejected_orders??'—'} · blocked: ${score.blocked_decisions??'—'} · uncertain: ${score.uncertain_orders??'—'} · decision-price shortfall: ${score.decision_price_shortfall_bps===null||score.decision_price_shortfall_bps===undefined?'unverified':Number(score.decision_price_shortfall_bps).toFixed(2)+' bps'}`);
  renderNews(data.news||{});
  renderTrial();
}
function renderNews(news){
  text('news-status',demo?'Preview only. No local news reader is connected.':
    `${news.code||'NOT_STARTED'}${news.stale?' · evidence stale':''} · ${(news.sources||[]).map(s=>s.source+': '+(s.ok?'read succeeded':s.code)).join(' / ')}`);
  $('news-items').replaceChildren();
  for(const item of (news.items||[]).slice(0,8)){
    const article=document.createElement('article');const title=document.createElement('h3');
    const link=document.createElement('a');link.textContent=item.title;link.href=item.url;link.target='_blank';link.rel='noopener noreferrer';title.append(link);
    const times=document.createElement('p');times.className='fine';
    times.textContent=`${item.publisher} · published ${item.published_at?new Date(item.published_at).toLocaleString():'unknown'} · first seen ${new Date(item.first_seen).toLocaleString()} · version observed ${new Date(item.observed_at).toLocaleString()} · ${(item.tags||[]).join(', ')}${item.available_for_research?'':' · unavailable: future or unknown publication time'}`;
    article.append(title,times);$('news-items').append(article);
  }
}
function renderTrial(){
  const value=researchValue?.comparison;
  if(!value){text('trial-status','No research comparison evidence loaded yet.');return;}
  const symbol=$('research-symbol').value,profile=$('research-profile').value,cost=Number($('research-cost').value);
  const rows=(value.books||[]).filter(r=>r.symbol===symbol&&r.profile===profile&&r.cost_bps===cost);
  const names={fixed_trend:'Fixed trend',adaptive_challenger:'Adaptive challenger',buy_and_hold:'Buy and hold',cash:'Cash'};
  const last=rows.map(r=>r.last_at).filter(Boolean).sort().at(-1);
  text('trial-status',demo?'DEMO · identical placeholder books; no experiment has been enrolled.':
    `${value.code} · plan ${value.plan_sha256?.slice(0,16)||'—'} · last observed mark ${last?new Date(last).toLocaleString():'none'} · main cost case ${value.primary_cost_bps} bps per side`);
  $('trial-books').replaceChildren();
  for(const policy of ['fixed_trend','adaptive_challenger','buy_and_hold','cash']){
    const item=rows.find(r=>r.policy===policy);if(!item)continue;
    const tr=document.createElement('tr');
    for(const cell of [names[policy],money(item.equity),percent(item.net_modeled_return),percent(item.sampled_drawdown),money(item.modeled_cost),`${item.observed_sessions} / ${item.observation_gaps}`]){
      const td=document.createElement('td');td.textContent=cell;tr.append(td);}
    $('trial-books').append(tr);
  }
  const cohort=(value.cohorts||[]).find(r=>r.symbol===symbol&&r.profile===profile&&r.cost_bps===cost);
  text('trial-verdict',demo?'All values are fixtures.':cohort?
    `${cohort.verdict.replaceAll('_',' ').toLowerCase()}. Model comparison only; no policy is promoted.`:
    'No matched observations yet. Enrollment begins only after installation and fresh post-freeze data.');
}
async function pollResearch(){
  if(demo){renderTrial();return;}
  if(!token)return;
  try{const response=await fetch('/api/research',{headers:{Authorization:'Bearer '+token},cache:'no-store'});
    if(!response.ok)throw new Error();researchValue=await response.json();renderTrial();
  }catch(_){text('trial-status','Research evidence unavailable. Check pairing and the worker; no performance is inferred.');}
}
async function poll(){
  if(demo){render(fixture);return;}
  $('pair-panel').hidden=!!token;
  if(!token)return;
  try{const response=await fetch('/api/status',{headers:{Authorization:'Bearer '+token},cache:'no-store'});
    if(response.status===401){token='';sessionStorage.removeItem('praxisOperatorToken');$('pair-panel').hidden=false;throw new Error();}
    if(!response.ok)throw new Error();
    render(await response.json());
  }catch(_){text('connection','Private worker unavailable or phone pairing required. Windows must be awake, online and running the operator.');$('connection').className='notice bad';$('arm').disabled=true;}
}
async function command(action,extra={}){
  if(demo){
    if(action==='arm')fixture.orders_enabled=true;
    if(['pause','select','cancel'].includes(action))fixture.orders_enabled=false;
    if(action==='select'){fixture.profile=extra.profile;fixture.symbol=extra.symbol;}
    fixture.last_command='DEMO: '+action+' changed the fixture only. No request was sent.';render(fixture);return;
  }
  if(!token){text('command','Pair this phone first.');return;}
  try{const response=await fetch('/api/control',{method:'POST',headers:{'Content-Type':'application/json',Authorization:'Bearer '+token},body:JSON.stringify({action,...extra})});
    if(!response.ok)throw new Error();text('command','Command queued. Waiting for worker evidence; this is not a trade confirmation.');setTimeout(poll,1500);
  }catch(_){text('command','Command not confirmed. Check the worker; do not assume an order was placed or canceled.');}
}
$('pair-form').addEventListener('submit',event=>{event.preventDefault();const value=$('token').value.trim();if(!/^[A-Za-z0-9_-]{43}$/.test(value)){text('command','Use the 43-character local control token.');return;}token=value;sessionStorage.setItem('praxisOperatorToken',token);$('token').value='';poll();pollResearch();});
$('select').addEventListener('click',()=>command('select',{profile:$('profile').value,symbol:$('symbol').value}));
$('check').addEventListener('click',()=>command('check'));
$('pause').addEventListener('click',()=>command('pause'));
$('cancel').addEventListener('click',()=>{if(demo||window.confirm('Request cancellation of this worker’s own pending paper orders? Fills already received remain positions.'))command('cancel');});
$('arm').addEventListener('click',()=>{if(demo||window.confirm('Enable this worker to submit virtual-money PAPER orders for up to eight hours?'))command('arm',{confirm:'PAPER ONLY'});});
$('unpair').addEventListener('click',()=>{token='';sessionStorage.removeItem('praxisOperatorToken');$('pair-panel').hidden=false;text('connection','Phone token forgotten here. Existing worker orders and arming are unchanged.');});
$('export').addEventListener('click',async()=>{
  try{let data;
    if(demo)data={report:'DEMO_ONLY_NO_ACCOUNT_EVIDENCE',fixture};
    else{if(!token)throw new Error();const response=await fetch('/api/evidence',{headers:{Authorization:'Bearer '+token},cache:'no-store'});if(!response.ok)throw new Error();data=await response.json();}
    const blob=new Blob([JSON.stringify(data,null,2)],{type:'application/json'});const url=URL.createObjectURL(blob);
    const link=document.createElement('a');link.href=url;link.download=demo?'praxis_preview_fixture.json':'praxis_redacted_status.json';
    document.body.append(link);link.click();link.remove();setTimeout(()=>URL.revokeObjectURL(url),10000);
  }catch(_){text('command','Status download unavailable. Pair the phone and check the worker connection.');}
});
for(const id of ['research-symbol','research-profile','research-cost'])$(id).addEventListener('change',renderTrial);
$('research-export').addEventListener('click',()=>{
  if(!researchValue){text('command','No research evidence loaded.');return;}
  const blob=new Blob([JSON.stringify(demo?{report:'DEMO_ONLY_NO_EXPERIMENT',...researchValue}:researchValue,null,2)],{type:'application/json'});
  const url=URL.createObjectURL(blob),link=document.createElement('a');link.href=url;link.download=demo?'praxis_demo_comparison.json':'praxis_shadow_research.json';
  document.body.append(link);link.click();link.remove();setTimeout(()=>URL.revokeObjectURL(url),10000);
});
if(demo){
  const books=[];
  for(const symbol of ['SPY','QQQ','IWM'])for(const profile of ['daily','weekly','monthly','quarterly','yearly','longterm'])for(const cost_bps of [5,10,25])for(const policy of ['fixed_trend','adaptive_challenger','buy_and_hold','cash'])
    books.push({symbol,profile,cost_bps,policy,equity:'1000',net_modeled_return:'0',sampled_drawdown:'0',modeled_cost:'0',observed_sessions:0,observation_gaps:0});
  researchValue={report:'DEMO_ONLY_NO_EXPERIMENT',comparison:{mode:'DEMO',code:'SYNTHETIC_FIXTURE',books,cohorts:[],primary_cost_bps:5,automatic_promotion:false}};
}
if(demo){$('demo-banner').hidden=false;$('pair-panel').hidden=true;text('mode','DEMO · NO ACCOUNT');text('arm','Arm demo fixture');text('unpair','Preview token is not required');$('unpair').disabled=true;}
poll();pollResearch();setInterval(poll,10000);setInterval(pollResearch,60000);
