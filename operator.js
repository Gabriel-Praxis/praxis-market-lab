/* No broker credentials or control tokens belong in source, logs or query strings. */
'use strict';
const $ = id => document.getElementById(id);
const demo = document.body.dataset.demo === 'true';
let token = demo ? '' : sessionStorage.getItem('praxisOperatorToken') || '';
let latest = null;
const fixture = {mode:'DEMO',connected:true,code:'SYNTHETIC_FIXTURE',profile:'weekly',symbol:'SPY',
  feed:'iex',market_open:false,position_count:0,open_order_count:0,orders_enabled:false,
  local_paper_capability:true,paused:false,data_revision:false,models:[
    {symbol:'SPY',trend_weight:.5,labels:0},{symbol:'QQQ',trend_weight:.5,labels:0},{symbol:'IWM',trend_weight:.5,labels:0}],
  decisions:[{symbol:'SPY',profile:'weekly',period:'DEMO PERIOD',execution:'SHADOW'},
    {symbol:'QQQ',profile:'monthly',period:'DEMO PERIOD',execution:'SHADOW'},
    {symbol:'IWM',profile:'intraday',period:'DEMO PERIOD',execution:'SHADOW_ONLY'}]};
function text(id,value){$(id).textContent=value;}
function render(data){
  latest=data;
  const stale=data.checked_at && Date.now()-Date.parse(data.checked_at)>150000;
  const ok=data.connected && !stale;
  text('connection',demo?'Preview only. These controls change a local fixture; no worker is connected.':
    ok?'Paper account and market-data checks succeeded.':stale?'Worker evidence is stale. Check the Windows process.':'Waiting for fresh paper and IEX evidence. '+(data.code||''));
  $('connection').className='notice '+(ok?'good':'bad');
  text('account',demo?'Fixture':ok?'Connected':'Unverified');
  text('checked',demo?'Invented values · no live evidence':data.last_success?new Date(data.last_success).toLocaleString():'No successful check');
  text('armed',data.orders_enabled?'Armed':'Disabled');
  text('capability',data.paused?'Review latch active':data.local_paper_capability?'Local paper capability enabled':'Shadow mode · local flag required');
  text('market',data.market_open===true?'Open':data.market_open===false?'Closed':'—');
  text('counts',`${data.position_count??'—'} / ${data.open_order_count??'—'}`);
  text('selection',`${data.profile} / ${data.symbol}`);
  $('arm').disabled=!ok || !data.local_paper_capability || data.paused || data.data_revision;
  text('command',data.last_command||'');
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
$('pair-form').addEventListener('submit',event=>{event.preventDefault();const value=$('token').value.trim();if(!/^[A-Za-z0-9_-]{43}$/.test(value)){text('command','Use the 43-character local control token.');return;}token=value;sessionStorage.setItem('praxisOperatorToken',token);$('token').value='';poll();});
$('select').addEventListener('click',()=>command('select',{profile:$('profile').value,symbol:$('symbol').value}));
$('check').addEventListener('click',()=>command('check'));
$('pause').addEventListener('click',()=>command('pause'));
$('cancel').addEventListener('click',()=>{if(demo||window.confirm('Request cancellation of this worker’s own pending paper orders? Fills already received remain positions.'))command('cancel');});
$('arm').addEventListener('click',()=>{if(demo||window.confirm('Enable this worker to submit virtual-money PAPER orders for up to eight hours?'))command('arm',{confirm:'PAPER ONLY'});});
$('unpair').addEventListener('click',()=>{token='';sessionStorage.removeItem('praxisOperatorToken');$('pair-panel').hidden=false;text('connection','Phone token forgotten here. Existing worker orders and arming are unchanged.');});
if(demo){$('demo-banner').hidden=false;$('pair-panel').hidden=true;text('mode','DEMO · NO ACCOUNT');text('arm','Arm demo fixture');text('unpair','Preview token is not required');$('unpair').disabled=true;}
poll();setInterval(poll,10000);
