'use strict';
const $ = id => document.getElementById(id);
const localSettings = ['127.0.0.1', 'localhost'].includes(location.hostname);
if (!localSettings) $('alpacaButton').hidden = true;
function clearPairingHash() {
  if (location.hash.startsWith('#pair=')) history.replaceState(null, '', location.pathname + location.search);
}
clearPairingHash();
window.addEventListener('hashchange', clearPairingHash);
const all = selector => Array.from(document.querySelectorAll(selector));
const icons = {
  mix:'M5 4v3c0 5 7 2 7 8m7-11v3c0 5-7 2-7 8v5m-4-4 4 4 4-4M3 4h4m10 0h4',
  trash:'M3 6h18M9 6V3h6v3M5 6l1 15h12l1-15M10 10v7m4-7v7',
  code:'m7 7-5 5 5 5m10-10 5 5-5 5M14 4l-4 16',
  bell:'M18 9a6 6 0 1 0-12 0c0 6-2.7 6.3-2.7 8h17.4C20.7 15.3 18 15 18 9ZM10 20.5a2.5 2.5 0 0 0 4 0',
  book:'M12 6c-3-2-6-2-10-1v14c4-1 7-1 10 1 3-2 6-2 10-1V5c-4-1-7-1-10 1v14',
  sliders:'M3 7h3m5 0h10M3 17h10m5 0h3M11 7a2.5 2.5 0 1 1-5 0 2.5 2.5 0 1 1 5 0M18 17a2.5 2.5 0 1 1-5 0 2.5 2.5 0 1 1 5 0',
  reset:'M3 4v6h6M3 10a9 9 0 1 1 .5 6',
  database:'M4 6a8 3 0 1 1 16 0 8 3 0 1 1-16 0M4 6v12c0 4 16 4 16 0V6M4 12c0 4 16 4 16 0',
  upload:'M12 16V3m-5 5 5-5 5 5M4 15v5h16v-5',
  download:'M12 3v13m-5-5 5 5 5-5M3.5 15v5.5h17V15',
  calendar:'M5 5h14q2 0 2 2v12q0 2-2 2H5q-2 0-2-2V7q0-2 2-2M7.5 3v4m9-4v4M3 10h18',
  down:'m6 9 6 6 6-6', up:'m6 15 6-6 6 6', left:'m15 6-6 6 6 6',right:'m9 6 6 6-6 6',
  play:'M6 4.6Q6 3 7.5 3.9l12 7.2q1.5.9 0 1.8l-12 7.2Q6 21 6 19.4Z',
  plus:'M5 12h14M12 5v14',x:'m6 6 12 12M18 6 6 18',
  lock:'M6 10h12q2 0 2 2v7q0 2-2 2H6q-2 0-2-2v-7q0-2 2-2M8 10V7a4 4 0 1 1 8 0v3m-4 5v2',
  expand:'M3 9V4q0-1 1-1h5m6 0h5q1 0 1 1v5M3 15v5q0 1 1 1h5m6 0h5q1 0 1-1v-5',
  shrink:'M9 3v6H3m18 0h-6V3M3 15h6v6m6 0v-6h6',
  search:'M17 10.5a6.8 6.8 0 1 1-13.6 0 6.8 6.8 0 1 1 13.6 0M15.3 15.3l5.7 5.7',
  check:'m5 12 4 4L19 6',sort:'m8 9 4-4 4 4m-8 6 4 4 4-4',
  file:'M14 3H6a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V9ZM14 3v6h6M8 13h8m-8 4h5',
};
function icon(key) {
  return `<svg aria-hidden="true" viewBox="0 0 24 24" class="ico"><path d="${icons[key]}"${key==='play'?' fill="currentColor"':''}/></svg>`;
}
all('i[data-icon]').forEach(node => node.outerHTML=icon(node.dataset.icon));

const rules = {
  hold:['买入持有','#3478ef','仓位管理'],
  w75:['月调仓 75%','#0ba58b','仓位管理'],
  ma200:['200 日均线','#f09a36','趋势跟踪'],
  vol:['目标波动率','#8e66db','风险控制'],
  w50:['月调仓 50%','#cb587f','仓位管理'],
  w90:['月调仓 90%','#1495ba','仓位管理'],
  stage:['分批投入','#929e2e','仓位管理'],
  core:['核心持仓','#db6e45','仓位管理'],
  month:['月均线','#4671a9','趋势跟踪'],
  market:['基准趋势','#be4bdb','趋势跟踪'],
  mom:['年度动量','#3baa48','动量突破'],
  trendvol:['趋势控波','#8158ad','风险控制'],
  cross:['双均线','#ce5762','趋势跟踪'],
  macd:['MACD 指标','#467d77','动量突破'],
  channel:['通道突破','#985b36','动量突破'],
  rsi:['相对强弱 RSI','#6a79d0','均值回归'],
  band:['布林带','#ab8432','均值回归'],
  pullback:['趋势回调','#34a2a1','均值回归'],
  supertrend:['超级趋势','#dc6251','趋势跟踪'],
  chandelier:['突破与吊灯退出','#aa4563','动量突破'],
  kama:['KAMA 自适应均线','#365ac3','趋势跟踪'],
  adx:['ADX 趋势','#405b97','趋势跟踪'],
  stochastic:['随机指标','#965abf','均值回归'],
  cci:['CCI 顺势指标','#c07138','均值回归'],
  mfi:['资金流量 MFI','#4a8e39','量价分析'],
  cmf:['蔡金资金流 CMF','#127798','量价分析']
};
const scenarioNotes = {
  sip:'单边费率 0.05% · 收盘 15 分 5 秒后，取首个可用开盘价。同步对比无延迟结果。',
  base:'单边费率 0.05% · 次日开盘成交',cost:'单边费率 0.25% · 次日开盘成交',lag:'单边费率 0.05% · 额外延迟一个交易日',
  div:'单边费率 0.05% · 现金股息折减 30%',cash:'单边费率 0.05% · 已到账现金年息 3%',combined:'单边费率 0.25% · 额外延迟一个交易日 · 股息折减 30%'
};
const dot = id=>`<span class="dot" style="--color:${rules[id][1]}"></span>`;
const timeframes={'1Min':'1 分钟','5Min':'5 分钟','15Min':'15 分钟','30Min':'30 分钟','1Hour':'1 小时','1Day':'日线'};
let timeframe='1Day';
const intraday=()=>source==='ticker' && timeframe!=='1Day';
const resultIntraday=()=>!!data?.meta?.minutes;
const resultZone=()=>({USD:'美东时间',CNY:'北京时间',HKD:'香港时间'})[resultUnit()];
let editor,watchUI;
let studioSignals=null;
const pythonCategory='我的 Python';
const fixedWeight=['w50','w75','w90'];
// The library groups related engine rules. Reports keep the exact variant IDs.
const groups={
  w75:{title:'固定仓位',field:'仓位方案',ids:fixedWeight,
    terms:'定仓 50% 定仓 75% 定仓 90% 月调仓 定期调仓',description:'定期调整股票和现金的比例。每种比例分开回测。'},
  month:{title:'趋势择时',field:'趋势依据',ids:['month','market'],options:['个股','市场基准'],
    terms:'个股趋势 基准趋势 月均线 周期趋势',description:'分别看个股和大盘的走势，比较两种做法买卖同一只股票的时机。'},
  vol:{title:'目标波动率',field:'趋势过滤',ids:['vol','trendvol'],options:['关闭','开启'],
    terms:'趋势控波 控制波动率',description:'按价格起伏调整股票占比。也可加入趋势条件，股价不高于均线时不持股。'}
};
const familyOf=Object.fromEntries(Object.entries(groups).flatMap(([family,g])=>g.ids.map(id=>[id,family])));
const family=id=>familyOf[id]||id;
const catalog=Object.keys(rules).filter(id=>family(id)===id);
const isCombo=id=>editor?.combination.ids.includes(id)??false;
const availableRules=()=>[...editor.combos(),...catalog];
const components=params=>Object.entries(params).flatMap(([id,p])=>
  isCombo(id)?p.members.map(m=>[m.rule,m.params]):[[id,p]]);
const hasMarket=(params,mode)=>components(params).some(([id,p])=>id==='market'&&(!mode||p.mode===mode));
const deepEqual=(a,b)=>a===b||(a&&b&&typeof a==='object'&&typeof b==='object'&&
  Array.isArray(a)===Array.isArray(b)&&Object.keys(a).length===Object.keys(b).length&&
  Object.keys(a).every(k=>Object.hasOwn(b,k)&&deepEqual(a[k],b[k])));
function memberName(id,p){
  if(fixedWeight.includes(id))return '固定仓位 '+p.weight+'%';
  if(id==='ma200')return p.period+' 周期均线';
  return {month:'个股趋势',mom:'周期动量',market:'基准趋势'}[id]||rules[id][0];
}
function mixTitle(p){
  if(p.method==='vote')return p.members.length+' 票中至少 '+p.threshold+' 票';
  return editor.combination.methods[p.method];
}
function mixLine(p){
  return mixTitle(p)+' · '+p.members.map(m=>memberName(m.rule,m.params)).join('、');
}
function groupName(id){
  const g=groups[id];
  if(!g)return label(id,true);
  const active=editor.variants(id);
  if(active.length>1)return g.title+' · '+active.length+' 组';
  const key=active[0];
  if(id==='w75')return g.title+' '+editor.get(key).weight+'%';
  if(id==='month')return g.title+(key==='market'?' · 基准':' · 个股');
  return g.title+(key==='trendvol'?' · 趋势':'');
}
const ruleParams=(id,editing)=>editing?editor.get(id):data.meta.strategy_params[id];
const scheduleText=p=>p.mode==='bars'?'每 '+p.interval+' 根':'自然月末';
function label(id,editing=false){
  const p=ruleParams(id,editing), minute=editing?editor.period()!=='1Day':resultIntraday();
  if(isCombo(id))return p.name;
  if(id==='ma200')return p.period+(minute?' 周期均线':' 日均线');
  if(id==='hold'&&p.allocation!==100)return '买入持有 '+p.allocation+'%';
  if(fixedWeight.includes(id)){
    const params=editing?editor.selected(selected):data.meta.strategy_params;
    const same=Object.entries(params).filter(([k,v])=>fixedWeight.includes(k)&&v.weight===p.weight);
    const suffix=same.length>1?' · '+(fixedWeight.indexOf(id)+1)+' 号':'';
    return '固定仓位 '+p.weight+'%'+suffix;
  }
  if(id==='month')return '个股趋势';
  if(id==='market')return '基准趋势';
  if(id==='trendvol')return '趋势控波';
  if(id==='mom')return p.mode==='bars'?'周期动量':p.steps===12?'年度动量':p.steps+' 个月动量';
  return rules[id][0];
}
// One rule description is shared by the library, parameter preview and saved runs.
// A member contributes a desired position. Only the combination places orders.
function ruleSteps(id,p,minute,member=false){
  const bars=p.mode==='bars';
  const mean=n=>minute?`最近 ${n} 根的平均收盘价`:` ${n} 日均线`;
  const trend=bars?`最近 ${p.samples} 次检查的平均收盘价`:`最近 ${p.samples} 个月末的平均收盘价`;
  const schedule=bars?`每隔 ${p.interval} 根 K 线`:'每月最后一个交易日收盘';
  const periodic=rows=>({rows,when:schedule});
  const technical=(history,rows)=>({rows,history,when:minute?'每根 K 线收盘':'每个交易日收盘'});
  const signals=(buy,sell)=>[[member?'持股':'买入',buy],[member?'空仓':'卖出',sell]];
  switch(id){
    case 'hold':return member?{when:'始终',rows:[['占比',`始终建议用所分配资金的 ${p.allocation}% 持股`]]}:
      {when:'第一根 K 线收盘',rows:[
        ['买入',`用本金的 ${p.allocation}%，在预算内尽量多买整股`],
        ['之后','不再主动买卖，剩下的钱留作现金']
      ]};
    case 'w50':case 'w75':case 'w90':return periodic(member?
      [['占比',`始终建议用所分配资金的 ${p.weight}% 持股`]]:
      [['目标',`股票占账户总值的 ${p.weight}%，现金占 ${100-p.weight}%`],
       ['调整','股票占比偏低就补买，偏高就卖掉超出的部分']]);
    case 'stage':return periodic(member?
      [['占比',`分 ${p.steps} 次增加目标。每次加上它所分管资金的 1/${p.steps}，直到全部投入`]]:
      [['买入',p.steps===1?'第一次检查时投入全部本金':`把本金分成 ${p.steps} 份，每次用一份买股，上次没用完的钱一起用`],
       ['之后','投完就一直拿着，策略不会主动卖出']]);
    case 'core':return periodic(member?
      [[`100%`,`收盘价高于${trend}`],[`${p.core_weight}%`,'收盘价等于或低于这个平均值']]:
      [['长期',`用本金的 ${p.core_weight}% 在开始时买入，一直持有`],
       ['其余',`剩下的 ${100-p.core_weight}% 在收盘价高于${trend}时买入，等于或低于时卖出`]]);
    case 'month':case 'market':{
      const ref=id==='month'?'这只股票':'市场基准';
      return periodic(signals(`${ref}的收盘价高于它${trend}`,`${ref}的收盘价等于或低于这个平均值`));
    }
    case 'mom':{
      const past=bars?`${p.interval*p.steps} 根 K 线前`:`${p.steps} 个月前的月末`;
      return periodic(signals(`算上分红，股票现在的价值高于 ${past}的价值`,'和当时一样，或比当时低'));
    }
    case 'vol':case 'trendvol':return periodic([
      ...(id==='trendvol'?[['过滤',`收盘价等于或低于${trend}时，股票比例为 0%`]]:[]),
      ['估算',`用最近 ${p.vol_window} ${bars?'根 K 线':'个交易日'}的涨跌幅估算年化波动率`],
      ['占比',`目标波动率 ${p.target}% 除以估算值，股票最多占 ${p.cap}%`]
    ]);
    case 'ma200':return technical(p.period,signals(
      `收盘价高于${mean(p.period)}`,'收盘价等于或低于这条均线'));
    case 'cross':return technical(p.slow,signals(
      minute?`最近 ${p.fast} 根的平均收盘价高于最近 ${p.slow} 根的平均收盘价`:
        `${p.fast} 日均线高于 ${p.slow} 日均线`,'短期平均价等于或低于长期平均价'));
    case 'macd':return technical(p.slow+p.signal,signals(
      `${p.fast} 期快线减 ${p.slow} 期慢线，差值高于 ${p.signal} 期信号线`,'差值等于或低于信号线'));
    case 'channel':return technical(p.entry+1,signals(
      `收盘价比前 ${p.entry} 根 K 线的收盘价都高`,`收盘价比前 ${p.exit} 根 K 线的收盘价都低`));
    case 'rsi':case 'cci':case 'mfi':{
      const indicator=id.toUpperCase();
      return technical(p.period+(id==='cci'?0:1),signals(
        `${p.period} 期 ${indicator} 小于或等于 ${p.buy}`,`${indicator} 大于或等于 ${p.sell}`));
    }
    case 'band':return technical(p.period,signals(
      '收盘价低于中线，并且碰到或跌破下轨',`收盘价回到中线（${mean(p.period)}）或更高`));
    case 'pullback':return technical(Math.max(p.long,p.short,p.rsi_period+1),signals(
      `收盘价高于${mean(p.long)}、低于${mean(p.short)}，且 ${p.rsi_period} 期 RSI 不超过 ${p.buy}`,
      '收盘价升到短期均线或以上，或跌到长期均线或以下'));
    case 'supertrend':return technical(p.period+1,signals(
      '收盘价超过上方参考线，转为看涨后就持股','看涨后，收盘价跌破下方参考线'));
    case 'chandelier':return technical(Math.max(p.entry+1,p.period),signals(
      `收盘价超过此前 ${p.entry} 根的最高价，且没有跌破退出线`,
      `收盘价低于最近 ${p.period} 根的最高价减去 ${p.multiplier} 倍平均真实波幅（ATR）`));
    case 'kama':return technical(p.period+1,signals(
      '收盘价高于考夫曼自适应均线（KAMA）','收盘价等于或低于 KAMA'));
    case 'adx':return technical(2*p.period,signals(
      `${p.period} 期 ADX 至少为 ${p.threshold}，且上涨力量（+DI）大于下跌力量（−DI）`,
      `ADX 低于 ${p.threshold}，或上涨力量不再强于下跌力量`));
    case 'stochastic':return technical(p.period+p.smooth,signals(
      `上一根快线 K 不超过 ${p.buy}，也不高于慢线 D。这一根 K 高于 D`,
      `上一根 K 至少为 ${p.sell}，也不低于 D。这一根 K 低于 D`));
    case 'cmf':return technical(p.period,signals(
      `${p.period} 期 CMF 高于 ${p.threshold}%`,`CMF 低于 ${-p.threshold}%`));
  }
}
function describeParams(id,p,minute,member=false){
  if(isCombo(id))return comboDecision(p)+' '+p.members.map(m=>
    memberName(m.rule,m.params)+(m.weight?'（权重 '+m.weight+'）':'')+' '+describeParams(m.rule,m.params,minute,true)
  ).join(' ');
  const {when,rows}=ruleSteps(id,p,minute,member);
  const timing=member&&id==='hold'?'':when+'检查。';
  const extra=indicatorText(id,p);
  return timing+(extra?extra+' ':'')+rows.map(([key,text])=>`【${key}】${text}。`).join('')+
    (id==='hold'&&!member?'这条策略始终作为对照。':'');
}

function describe(id,editing=false){
  return describeParams(id,ruleParams(id,editing),editing?editor.period()!=='1Day':resultIntraday());
}
const fmt = new Intl.NumberFormat('en-US');
const decimal = new Intl.NumberFormat('en-US',{minimumFractionDigits:2,maximumFractionDigits:2});
const pct = x=>x==null?'—':(x>0?'+':'')+(100*x).toFixed(2)+'%';
const defaults=['hold','w75','ma200','vol'];
let selected=[...defaults], draft=[], category='', working=false, data=null, mode='return', table='summary';
let source='ticker', sampleDates=[], prices=null, benchmark=null, imported=null, rangeInFile=null;
let years=3, liveSessions=[], liveCode='', customRange=null;
const ticker=()=>$('ticker').value.trim().toUpperCase();
const randomTicker=()=>source==='ticker'&&ticker().startsWith('RANDMU');
const moneySymbol={USD:'$', CNY:'¥', HKD:'HK$'};
const resultUnit=()=>data?.meta?.quote?.currency||'USD';
const resultMark=()=>moneySymbol[resultUnit()];
let dispose=null, hidden=new Set(), last='', timer, sortKey=null, desc=false, page=0;
const dates=initializeDates(()=>{
  if(source==='ticker'){years=null;customRange=dates.get();markYears();}
  dirty();
});
const cap=()=>{
  const raw=$('capital').value.trim();
  return /^(?:\d+|\d{1,3}(?:,\d{3})+)$/.test(raw)?Number(raw.replaceAll(',','')):NaN;
};

function notify(message) {
  $('toast').textContent=message;
  $('toast').hidden=false;
  clearTimeout(timer);
  timer=setTimeout(()=>$('toast').hidden=true,2200);
}
function error(message='') {
  const target=$('error');
  if(source==='ticker')$('tickerBox').append(target);
  else $('run').before(target);
  target.textContent=message;
  target.hidden=!message;
}
function status(ok) {
  $('status').className=ok?'up':'down';
  $('status').lastElementChild.textContent=ok?($('status').dataset.label||'本地运行'):'连接已断开';
}
async function request(path,params) {
  let response;
  try{
    const headers={'Content-Type':'application/json'};
    if(path==='monitor')headers['X-StockLab-Monitor']='1';
    if(path==='alpaca')headers['X-StockLab-Settings']='1';
    response=await fetch('/api/'+path,params?{method:'POST',headers,body:JSON.stringify(params),redirect:'error',cache:'no-store'}:{headers,cache:'no-store'});
  }catch{
    status(false);
    throw new Error(localSettings ? '无法连接本地服务，请检查电脑上的网页版是否已启动。' :
      '无法连接工作台，请检查 Wi-Fi 和电脑上的局域网服务。');
  }
  status(true);
  const obj=await response.json();
  if (!response.ok) throw new Error(obj.error||'请求失败，请重试。');
  return obj;
}
function setBusy(value) {
  working=value;
  $('watchTab').disabled=value||!watchUI;
  for(const id of ['fields','reset','libTab','alpacaButton']) $(id).disabled=value;
}
function stateKey() {
  return JSON.stringify([source,$('offlineDaily').checked,source==='ticker'?ticker():null,intraday()?timeframe:'1Day',editor?.selected(selected),cap(),$('scenario').value,$('indicators').value,dates.get(),selected]);
}
function dirty() {
  error();
  $('changed').hidden=!data || stateKey()===last;
}
function adjusted(id,ids=editor.variants(id)){
  return ids.length>1||ids[0]!==id||ids.some(k=>editor.customized(k));
}
function displayRules(){
  if(!editor)return;
  selected=editor.forPeriod(selected,'desk');
  $('ruleCount').textContent=selected.length;
  $('ruleList').innerHTML=selected.map(id=>{
    const ids=editor.variants(id);
    const name=groupName(id), custom=adjusted(id,ids);
    const detail=ids.map(k=>describe(k,true)).join(' ');
    return `<div class="rule" title="${detail}">${dot(ids[0])}<span class="rule-name">${name}</span>
      <button type="button" class="edit-rule${custom?' customized':''}" data-edit="${id}" aria-haspopup="dialog"
        aria-label="设置${name}参数">${icon('sliders')}${isCombo(id)?'组合':custom?'已调整':'参数'}</button>
      ${id==='hold'?`<span class="lock" title="始终保留买入持有作为对照">${icon('lock')}</span>`:
      `<button type="button" class="icon-btn" aria-label="移除${name}" data-remove="${id}">${icon('x')}</button>`}</div>`;
  }).join('');
}
$('ruleList').onclick=e=>{
  if(working)return;
  const edit=e.target.closest('[data-edit]');
  if(edit)return editor.open(edit.dataset.edit);
  const el=e.target.closest('[data-remove]');
  if(!el)return;
  selected=selected.filter(id=>id!==el.dataset.remove);
  displayRules();dirty();
};
$('mixDesk').onclick=$('mixLibrary').onclick=$('mixWatch').onclick=()=>editor.compose();
let sessionFeed=null;
function scenarioNote(){
  const sipAllowed=intraday()&&$('exchange').textContent==='美股'&&
    (localSettings?profile.feed:sessionFeed)==='sip';
  $('sipScenario').hidden=!sipAllowed;
  if(!sipAllowed&&$('scenario').value==='sip')$('scenario').value='base';
  const desc=scenarioNotes[$('scenario').value];
  $('scenarioNote').textContent=intraday()?desc.replace('次日开盘','下一根 K 线开盘').replace('一个交易日','一根 K 线'):desc;
}
$('scenario').onchange=()=>{
  scenarioNote();
  dirty();
};
$('indicators').onchange=()=>{
  $('indicatorNote').hidden=$('indicators').value!=='talib';
  dirty();
};
$('capital').onfocus=()=>{ $('capital').value=$('capital').value.replaceAll(',',''); $('capital').select(); };
$('capital').onblur=()=>{const n=cap(); if(Number.isInteger(n) && n>0)$('capital').value=fmt.format(n);};
$('capital').oninput=dirty;
function markYears(){
  const values=intraday()?[5,20,60,0]:[1,3,5,0];
  $('years').setAttribute('aria-label',intraday()?'最近交易日':'回测年数');
  all('[data-years]').forEach((b,i)=>{
    b.dataset.years=String(values[i]);
    b.textContent=values[i]?values[i]+(intraday()?' 日':' 年'):'全部';
    b.setAttribute('aria-pressed',String(values[i]===years));
  });
  all('[data-tf]').forEach(b=>{b.setAttribute('aria-pressed',String(b.dataset.tf===timeframe));b.disabled=randomTicker()&&b.dataset.tf!=='1Day';});
}
function changePeriod(next){
  if(!Object.hasOwn(timeframes,next)||timeframe===next||randomTicker()&&next!=='1Day')return;
  const was=intraday();
  timeframe=next;
  if(intraday())$('offlineDaily').checked=false;
  if(was!==intraday()&&(years!==null||customRange?.start===customRange?.end)){
    years=intraday()?60:3;customRange=null;
  }
  scenarioNote();displayRules();usePeriod();dirty();
}
all('[data-tf]').forEach(b=>b.onclick=()=>changePeriod(b.dataset.tf));
function inputCurrency(){
  const text=ticker();
  let unit='USD';
  if(source==='ticker'){
    if(/^(?:HK\.?\d{1,5}|\d{1,5}(?:\.HK)?)$/.test(text))unit='HKD';
    else if(/\d{6}/.test(text))unit='CNY';
  }
  if(randomTicker())unit='USD';
  $('offlineDaily').disabled=randomTicker();
  if(randomTicker())$('offlineDaily').checked=false;
  $('exchange').textContent=!text?'':randomTicker()?'随机日线':({USD:'美股',CNY:'A 股',HKD:'港股'})[unit];
  scenarioNote();
  document.querySelector('.money span:first-child').textContent=moneySymbol[unit];
  document.querySelector('.money span:last-child').textContent=unit;
  all('[data-symbol]').forEach(b=>b.classList.toggle('active',b.dataset.symbol===text));
}
function usePeriod(){
  markYears();
  if(!liveSessions.length||ticker()!==liveCode){
    dates.set([], '', '');return;
  }
  if(years===null&&customRange){
    dates.set(liveSessions,customRange.start,customRange.end);return;
  }
  const lastDay=liveSessions.at(-1);
  if(intraday()){
    dates.set(liveSessions,liveSessions[Math.max(0,liveSessions.length-(years||liveSessions.length))],lastDay);
    return;
  }
  const target=String(Number(lastDay.slice(0,4))-years)+lastDay.slice(4);
  const first=years?liveSessions.find(d=>d>=target):liveSessions[0];
  dates.set(liveSessions,first,lastDay);
}
function setSource(kind) {
  if(source==='file'&&prices)rangeInFile=dates.get();
  source=kind;
  if(randomTicker()){timeframe='1Day';years=0;customRange=null;}
  $('periodBox').hidden=source!=='ticker';
  displayRules();scenarioNote();markYears();
  $('fileBox').hidden=source!=='file';
  $('tickerBox').hidden=$('years').hidden=source!=='ticker';
  all('[data-source]').forEach(b=>b.setAttribute('aria-pressed',String(b.dataset.source===source)));
  if (source==='file') dates.set(imported?.dates||[],rangeInFile?.start||'',rangeInFile?.end||'');
  else if(source==='demo')dates.set(sampleDates,'2021-12-31','2024-12-31');
  else usePeriod();
  inputCurrency();
  dirty();
}
all('[data-source]').forEach(b=>b.onclick=()=>{
  if(b.dataset.source!==source)setSource(b.dataset.source);
});
all('[data-years]').forEach(b=>b.onclick=()=>{
  years=Number(b.dataset.years);customRange=null;usePeriod();dirty();
});
function tickerChanged(){
  if(randomTicker()){timeframe='1Day';years=0;customRange=null;displayRules();scenarioNote();}
  if(ticker()!==liveCode&&years===null){years=intraday()?60:3;customRange=null;}
  inputCurrency();usePeriod();dirty();
}
$('ticker').oninput=tickerChanged;
$('ticker').onfocus=()=>$('ticker').select();
StockLabRepresentative.mount($('representativeStocksButton'),(row,reference)=>{
  if(working)return;
  $('ticker').value=row.symbol;
  if(source!=='ticker')setSource('ticker');
  tickerChanged();
  if(reference){
    if(intraday())changePeriod('1Day');
    years=null;customRange=reference;markYears();
    // Explicit bounds are displayed before the new ticker's sessions are loaded.
    dates.set([],reference.start,reference.end,true);
    dirty();
  }
  notify('已选用 '+row.symbol+' '+row.name+'，点击运行回测。');
});
all('[data-symbol]').forEach(b=>b.onclick=()=>{
  $('ticker').value=b.dataset.symbol;tickerChanged();run();
});
function clearBench() {
  benchmark=null; $('benchmark').value=''; $('benchStatus').hidden=true;
  $('benchmarkLabel').hidden=false; last=''; dirty();
}
$('clearBench').onclick=clearBench;
async function loadFile(file,asBenchmark=false){
  if(!file||working||source!=='file')return;
  setBusy(true);error();
  try{
    if(!/\.csv$/i.test(file.name)) throw new Error('请使用 CSV 格式的文件。');
    if(file.size>5*1024*1024)throw new Error('每份 CSV 文件不能超过 5 MiB。');
    let text;
    try{text=new TextDecoder('utf-8',{fatal:true}).decode(await file.arrayBuffer());}
    catch{throw new Error('读取失败，请将文件另存为 UTF-8 编码的 CSV。');}
    const result=await request('validate',{prices:text});
    if(asBenchmark) {
      if(imported?.symbol===result.symbol) throw new Error('请使用另一只标的的行情作为基准。');
      benchmark=text;
      $('benchStatus').hidden=false;
      $('benchStatus').firstElementChild.textContent='基准 · '+result.symbol+' / '+result.sessions+' 个交易日';
      $('benchmarkLabel').hidden=true;
    }else{
      imported=result; prices=text;
      dates.set(result.dates,result.start,result.end);
      $('fileLabel').textContent=`${result.symbol} · ${result.sessions} 个交易日 · 更换`;
    }
    last='';dirty();
  }catch(err){error(err.message);}
  finally{setBusy(false);}
}
for(const key of ['prices','benchmark']) $(key).onchange=e=>{
  const file=e.target.files[0];e.target.value='';loadFile(file,key==='benchmark');
};
$('drop').ondragover=e=>{e.preventDefault();$('drop').classList.add('drag');};
$('drop').ondragleave=()=>$('drop').classList.remove('drag');
$('drop').ondrop=e=>{
  e.preventDefault();$('drop').classList.remove('drag');loadFile(e.dataTransfer.files[0]);
};
$('reset').onclick=()=>{
  selected=[...defaults]; $('capital').value='10,000'; $('scenario').value='base';
  $('indicators').value='builtin'; $('indicators').onchange();
  $('scenario').onchange(); prices=imported=rangeInFile=null;
  $('fileLabel').textContent='选择或拖入行情 CSV';
  if(benchmark)clearBench();
  timeframe='1Day';years=3;customRange=null;$('ticker').value='AAPL';
  setSource('ticker');displayRules();notify('已重置回测设置，保留策略参数');
};

function library(open,filter='') {
  if(working)return;
  if(editor.watch)watchUI.exit();
  $('workspace').hidden=open;$('library').hidden=!open;
  for(const tab of ['deskTab','libTab']){
    const active=(tab==='libTab')===open;
    $(tab).classList.toggle('active',active);
    if(active) $(tab).setAttribute('aria-current','page');
    else $(tab).removeAttribute('aria-current');
  }
  if(open){
    draft=[...selected];category=filter;$('search').value='';drawCards();
  }else if(['#library','#combos','#python','#opensource'].includes(location.hash))history.replaceState(null,'',location.pathname+location.search);
  window.scrollTo(0,0);
}
// Examples are experiments the reader can try, separate from their saved settings.
// The library shows a short summary. Indicator definitions and
// worked examples use the active variant, including edited thresholds.
function indicatorText(id,p){
  switch(id){
    case 'ma200':case 'cross':
      return '均线就是把一段时间内的收盘价加起来取平均，包括刚收盘的这一根。';
    case 'macd':
      return `两条线都是指数均线，更看重近期价格。快线对涨跌的反应更快。两线相减得到差值（DIF），信号线是这个差值的平均线，越近的数字占比越大。`;
    case 'channel':
      return '只比较已经收盘的价格。比较时不含当前这根，也不看盘中最高价和最低价。';
    case 'rsi':
      return 'RSI 用 0 到 100 表示近期涨跌的强弱。越接近 0，说明最近下跌的力量越强。';
    case 'band':
      return `中线是最近 ${p.period} 根的平均收盘价。下轨比中线低 ${p.multiplier} 倍标准差，价格波动越大，两条线通常离得越远。`;
    case 'pullback':
      return '长均线看大方向，短均线看最近几根。RSI 越低，说明近期下跌的力量越强。';
    case 'supertrend':
      return `参考线会跟着价格移动。用 ${p.period} 期平均真实波幅（ATR）乘 ${p.multiplier} 来算距离。波幅越大，参考线通常离价格越远。`;
    case 'chandelier':
      return `突破看之前的最高价。吊灯退出线把刚收盘的这根也算进去，使用 ${p.period} 期 ATR 衡量包括跳空在内的波动。若两条条件同时成立，优先退出。`;
    case 'kama':
      return `用最近 ${p.period} 次涨跌的净变化幅度除以各次涨跌幅度之和。价格越朝一个方向走，均线反应越快。快慢平滑周期分别为 ${p.fast} 和 ${p.slow}。`;
    case 'adx':
      return 'ADX 只衡量趋势有多强。要看趋势向上还是向下，还要比较 +DI 和 −DI。';
    case 'stochastic':
      return `快线 K 表示收盘价在最近 ${p.period} 根 K 线的最高价和最低价之间的位置，0 是最低，100 是最高。慢线 D 是最近 ${p.smooth} 个 K 值的平均数。`;
    case 'cci':
      return '把最高价、最低价和收盘价相加后除以 3。CCI 看这个数偏离近期均值有多远，负数表示偏低。';
    case 'mfi':
      return 'MFI 把成交量算进涨跌强弱，读数从 0 到 100。高、低、收盘三价的平均值下跌时，成交量越大，读数通常越低。';
    case 'cmf':
      return '每根 K 线收盘越接近最高价，CMF 越倾向于正数，越接近最低价则越倾向于负数。成交量大的 K 线对 CMF 影响更大。';
    case 'market':
      return '市场基准是用来观察大盘走势的参照物。实际买卖的仍是你选的股票。';
    case 'vol':case 'trendvol':
      return '波动率衡量价格上下波动的幅度。这里的百分比是想控制的波动大小，和预期收益无关。';
    default:return '';
  }
}
const readableNumber=n=>Number(n.toFixed(2)).toLocaleString('zh-CN',{maximumFractionDigits:2});
function lesson(id,p){
  const tip=(goal,example,note)=>({goal,example,note});
  const cash=n=>readableNumber(n*100);
  switch(id){
    case 'hold':return tip('一开始买入，一直拿到回测结束。用它和其他策略比收益、比回撤。',[
      ['假设本金是 10,000',`拿出 ${cash(p.allocation)} 买股票`],
      ['之后价格上涨或下跌','持股数量不主动调整']
    ],'实际只能买整股，还要留出手续费。调低初始投入比例，作为对照的这条曲线也会跟着变。');
    case 'w50':case 'w75':case 'w90':{
      const gap=Math.min(10,p.weight);
      return tip('定期把股票和现金调回约定比例，避免股票占比越来越高或越来越低。',[
        [`账户共 10,000，目标 ${p.weight}%`,`股票应值 ${cash(p.weight)}`],
        ...(p.weight===100?[]:[[`如果股票值 ${cash(Math.min(100,p.weight+gap))}`,`卖出约 ${cash(Math.min(100-p.weight,gap))}`]]),
        [`如果股票值 ${cash(p.weight-gap)}`,`买入约 ${cash(gap)}`]
      ],'目标比例按当时的账户总值计算。两次检查之间比例会变化，股价一直跌时也可能继续补买。');
    }
    case 'stage':return tip(p.steps===1?'只在第一次检查时投入本金，之后一直持有。':'按计划分几次买入，不用一次把钱全投进去。',[
      [`本金 12,000，分 ${p.steps} 次`,`每次预算约 ${readableNumber(12000/p.steps)}`],
      ['如果当次预算不够买一股',p.steps>1?'有下一批时合并使用':'留下现金'],
      ['最后一批投完','继续持有，不再追加']
    ],'钱都来自最初的本金。回测时间太短，可能还没等到最后一批。上涨很快时，分批买入会错过一部分涨幅。');
    case 'core':return tip('把本金分成两笔。一笔长期持股，另一笔只在股价高于均线时持股。',[
      ['本金 10,000',`${cash(p.core_weight)} 长期持有，${cash(100-p.core_weight)} 看趋势`],
      ['检查时收盘价 105，平均价 100','两部分都持股'],
      ['下次收盘价 97，平均价 100','只卖出看趋势的那部分']
    ],'只在开始时分一次钱。此后两部分各自涨跌，长期持有的部分不会定期调回原来的比例。');
    case 'month':case 'market':{
      const market=id==='market',name=market?'市场基准':'股票';
      return tip(market?'看大盘决定是否买这只股票。大盘低于或等于平均水平时卖出股票。':
        '定期看这只股票的收盘价。高于过去几次的平均水平就持股，否则留现金。',[
        [`${name}收盘值 105，平均值 100`,'买入这只股票'],
        [`下次${name}收盘值 100，平均值 100`,'卖出这只股票']
      ],market?'个股可能和大盘走反方向。分时基准缺少对应时点时，会跳过那一次判断。':
        '平均值包含本次收盘价。只在约定的时间检查，期间即使跌破平均价，也要等到下一次检查。');
    }
    case 'mom':return tip('比较现在和过去的价格。算上分红涨了就持股，没涨就留现金。',[
      ['假设过去的起点为 100','作为比较基准'],
      ['如果算上分红后变为 108','上涨 8%，买入或继续持有'],
      ['如果只值 100 或更低','卖出或保持空仓']
    ],(p.mode==='bars'?`每 ${p.interval} 根检查一次，回看 ${p.steps} 期就是往前数 ${p.interval*p.steps} 根。`:
      `比较相隔 ${p.steps} 个月的两次月末收盘，需要 ${p.steps+1} 个月末的记录。`)+
      '只比起点和终点，中间的大跌不会直接触发退出。');
    case 'vol':case 'trendvol':{
      const filter=id==='trendvol';
      const half=Math.min(50,p.cap), estimate=p.target*100/half;
      return tip(filter?'先看股价是否高于均线，只有高于均线才按波动大小决定买多少。':
        '价格起伏大时少拿股票，起伏小时多拿一些。大涨和大跌都会增加波动。',[
        ...(filter?[['收盘价不高于趋势均线','不持股。以下假设已高于均线']]:[]),
        [`目标 ${p.target}%，估算波动 ${readableNumber(estimate)}%`,`股票占 ${half}%`],
        [`估算波动翻倍到 ${readableNumber(estimate*2)}%`,`降至 ${readableNumber(half/2)}%`]
      ],`估算波动为零时按上限 ${p.cap}% 计算。价格突然大跌时，过去的波动未必能及时反映风险。`);
    }
    case 'ma200':return tip('收盘价高过均线就持股，回到均线或更低就卖。',[
      ['收盘价 105，均线 100','买入'],
      ['收盘价 103，均线 101','继续持有'],
      ['收盘价 102，均线 102','两者相等，卖出']
    ],'只看收盘时谁更高。第一次判断时已经在均线上方也能买。价格在均线附近来回走时，可能频繁买卖。');
    case 'cross':return tip('看最近的平均价有没有超过较长一段时间的平均价。超过就持股。',[
      ['短期平均价 98，长期 100','先不买'],
      ['短期平均价 102，长期 100','买入'],
      ['短期平均价 100，长期 100','相等就卖出']
    ],'比较两条均线，不直接拿今天的价格来比。均线反映过去的价格，遇到急涨急跌时可能反应较慢。');
    case 'macd':return tip('看短期走势有没有变强。即使股价仍在下跌，跌势减缓也可能触发买入。',[
      ['快线 99，慢线 100','差值为 −1'],
      ['信号线为 −2，差值为 −1','−1 比 −2 高，买入'],
      ['后来差值降到信号线或以下','卖出']
    ],'差值高于信号线就满足买入条件，不必等差值变成正数。股价来回波动时，可能频繁买卖。');
    case 'channel':return tip('收盘价创出近期新高就买，创出近期新低才卖。',[
      [`前 ${p.entry} 根最高收盘价 100，这次也是 100`,'只是持平，不买'],
      ['下一次收盘价 101，超过此前最高收盘价 100','买入'],
      [`后来前 ${p.exit} 根最低收盘价 95，这次收在 94`,'卖出']
    ],'盘中一度冲高、收盘又跌回来，不算突破。买入后如果很快掉头，可能要等跌到近期低点以下才卖。');
    case 'rsi':case 'cci':case 'mfi':{
      const name=id.toUpperCase();
      const [goal,note]={
        rsi:['跌得比较急时买入，等读数回升后卖出，尝试抓反弹。','一到低位就买，不等价格先反弹。如果买入后继续跌，可能迟迟等不到卖点。'],
        cci:['用 CCI 找偏低的买点，等读数回升到卖出线就卖出。','价格几乎不变时，可能没有新信号。读数很低也可能是持续下跌的开始。'],
        mfi:['把成交量也算进来。下跌一方很强时买入，等读数回升后卖出。','它根据价格和成交量估算强弱，不能直接看出有多少钱流入。当前没有成交量，或统计期内没有有效涨跌时，保持原来的判断。']
      }[id];
      return tip(goal,[
        [`${name} 降到 ${p.buy}`,'达到买入线，买入'],
        [`回升到 ${readableNumber((p.buy+p.sell)/2)}`,'还没到卖出线，继续拿着'],
        [`升到 ${p.sell}`,'达到卖出线，卖出']
      ],'读数在两条线之间时，原来没买就继续等，已经买了就继续持有。'+note);
    }
    case 'band':return tip('价格跌到平常波动范围的下边缘时买入，回到平均价就卖出。',[
      ['假设中线为 100，下轨为 90','收在 92，先不买'],
      ['收盘价刚好碰到下轨 90','买入'],
      ['后来收盘价回到当时的中线','卖出，不用等到上方的线']
    ],'股价可能沿着下线继续跌。中线和下轨重合时，收盘价等于中线就按卖出处理。');
    case 'pullback':return tip('股价还在长期均线上方时，等它短期下跌再买。回到短期均线或跌到长期均线就卖。',[
      ['长期均线 90，短期均线 100','先看价格是否在两者之间'],
      [`收盘 95，RSI 为 ${p.buy}`,'三个条件都满足，买入'],
      ['之后收盘价碰到任一均线','卖出']
    ],'买入后，仅仅 RSI 回升还不够卖出。如果跌到长期均线，即使还没反弹也会卖。');
    case 'supertrend':return tip('向上突破时买入。买完改看下方那条线，跌破才卖。',[
      ['上方参考线 105，收盘 106','突破，买入'],
      ['下方参考线 99，收盘 99','只是碰到，继续持有'],
      ['下方参考线仍是 99，收盘 98','跌破，卖出']
    ],'两条参考线会移动。盘中碰线、收盘又回去不会触发切换。即使发出卖出信号，也不保证能按线上的价格卖掉。');
    case 'chandelier':{
      const line=110-2*p.multiplier;
      return tip('收盘突破前高时买入，随后用近期高点和波动幅度决定何时退出。',[
        [`前 ${p.entry} 根最高价 100，收盘 101，退出线在收盘价下方`,'突破，买入'],
        [`后来最近 ${p.period} 根最高价 110，ATR 为 2`,`退出线为 110 减 ${p.multiplier} × 2，即 ${readableNumber(line)}`],
        [`这根收在 ${readableNumber(line-0.1)}`,'低于退出线，卖出']
      ],'高点移出窗口或波动放大时，退出线也会下降。只在收盘后判断，无法保证按退出线的价格成交。');
    }
    case 'kama':return tip('根据价格移动的方向性调节均线的反应速度。收盘价高于均线时持有。',[
      [`最近 ${p.period} 次涨跌合计上涨 4，绝对变化之和为 10`,'效率比为 0.4'],
      ['假设更新后 KAMA 为 100，收盘 102','高于均线，买入'],
      ['后来收盘 101，KAMA 也为 101','等于均线，卖出']
    ],'用最初一段的简单均线作为起点。连续横盘时效率比为零，均线仍按慢速平滑。反复穿越均线可能导致频繁交易。');
    case 'adx':return tip('上涨方向占优，而且趋势足够强，两个条件同时满足才买。',[
      [`ADX 为 ${p.threshold}，+DI 为 18，−DI 为 26`,'下跌力量更大，不买'],
      [`ADX 为 ${p.threshold}，+DI 为 26，−DI 为 18`,'上涨占优，买入'],
      ['之后 +DI 和 −DI 相等','上涨不再占优，卖出']
    ],'下跌时 ADX 也可能很高。只看它的数字大小，容易把强烈的下跌误认为买点。');
    case 'stochastic':return tip('等价格在低位出现向上转折才买，在高位出现向下转折才卖。',[
      [`上一根 K 为 ${p.buy}，且 K 不高于 D`,'到低位了，先等'],
      ['这一根 K 高于 D','出现向上交叉，买入'],
      [`后来 K 在 ${p.sell} 或以上且不低于 D，下一根 K 低于 D`,'出现向下交叉，卖出']
    ],'先看上一根是否在规定区域，再看这一根有没有交叉。只到低位或高位不会触发买卖。最近这段时间的最高价和最低价相同时，需重新积累有效数据。');
    case 'cmf':return tip('看成交量大的时候，股价常收在高处还是低处。偏高就买，明显偏低就卖。',[
      [`CMF 为 ${p.threshold+1}%`,'超过买入线，买入'],
      [`CMF 回到 ${-p.threshold}%`,'恰好在线上，继续持有'],
      [`CMF 降到 ${-p.threshold-1}%`,'低于卖出线，卖出']
    ],'两条线之间或刚好在线上都不改变原来的判断。当前这根没有成交量，也不发新信号。CMF 不能直接衡量资金净流入。');
  }
}

// Describe an unmodified preset only while its rules still match the snapshot.
function classicFor(id){
  const template=editor.classic(id);
  if(!template)return null;
  const value=editor.get(id);
  return deepEqual({...value,name:template.name},template)?template:null;
}
// "Holding" is a state, not a requirement for simultaneous buy signals.
function comboDecision(p){
  const n=p.members.length;
  return {
    all:`要 ${n} 条规则都支持持股才买入。只要有一条不再支持，就全部卖出。`,
    any:'有一条规则支持持股就买入。等所有规则都不再支持时，才全部卖出。',
    vote:`${n} 条规则各投一票。至少 ${p.threshold} 票支持持股就买入，少于 ${p.threshold} 票就全部卖出。`,
    weighted:'每条规则分管一部分资金。把各自希望买股票的金额加起来，就是组合的目标。'
  }[p.method];
}
function shareText(value){
  return readableNumber(value)+'%';
}
function memberShare(p,m){
  return m.weight*100/p.members.reduce((sum,x)=>sum+x.weight,0);
}
function classicTips(id,p){
  const {cross,ma200,channel,rsi,cmf,adx}=Object.fromEntries(p.members.map(m=>[m.rule,m.params]));
  const simple=(goal,example,note)=>({goal,example,note});
  switch(id){
    case 'combo5':return simple('用双均线看整体趋势，用 MACD 看近期变化。',[
      [`${cross.fast} 期均线高于 ${cross.slow} 期均线，MACD 暂不看好`,'均线支持，买入'],
      ['短均线降到长均线下方，MACD 已转强','仍有一个支持，继续持有'],
      ['两者都不再支持持股','全部卖出']
    ],'两条规则都在看同一只股票的价格。行情反复时，频繁买卖会增加手续费。');
    case 'combo6':{
      const [core,trend,breakout]=p.members.map(m=>memberShare(p,m));
      const target=w=>`${shareText(w)}，约 ${readableNumber(100*w)}`;
      return simple(`长期持股占 ${shareText(core)}，均线管 ${shareText(trend)}，通道突破管 ${shareText(breakout)}。`,[
        ['账户共 10,000，两条规则都不支持',target(core)],
        [`只有均线支持持股（收盘价高于 ${ma200.period} 期均线）`,target(core+trend)],
        ['只有通道突破规则支持持股',target(core+breakout)],
        ['均线和通道都支持持股',target(100)]
      ],`示例都按账户总值 10,000 计算。通道看前 ${channel.entry} 根的最高收盘价和前 ${channel.exit} 根的最低收盘价。即使两条规则都转弱，仍会保留底仓，股票下跌时仍会亏损。`);
    }
    case 'combo7':return simple('股价高于均线就持股。即使跌到均线下方，短期跌得急也可能买入。',[
      [`收盘价低于 ${ma200.period} 期均线，RSI 降到 ${rsi.buy}`,'RSI 支持，买入'],
      [`RSI 升到 ${rsi.sell}，股价已高于均线`,'均线支持，继续持有'],
      ['股价回到均线，RSI 仍不支持持股','全部卖出']
    ],'两条规则各自判断。即使长期走势很弱，RSI 也可以单独触发买入，随后价格可能继续下跌。');
    case 'combo8':return simple('上涨时跟着均线持股。下跌时，布林带或 RSI 也能单独触发买入。',[
      ['股价低于均线，收盘碰到布林带下轨','布林带支持，买入'],
      [`回到布林带中线，但此前跌到 ${rsi.buy} 的 RSI 还没回升到 ${rsi.sell}`,'RSI 支持，继续持有'],
      ['均线、布林带和 RSI 都不再支持','全部卖出']
    ],'一个信号消失，另一个可能还在。即使价格走弱，组合也可能很长时间都没有卖出。');
    case 'combo9':return simple('股价是否高于均线、上涨趋势是否够强、放量时是否常收在高位，各投一票。',[
      [`收盘价高于 ${ma200.period} 期均线，另外两项不支持`,'只有 1 票，先不买'],
      [`均线仍支持，ADX 达到 ${adx.threshold} 且上涨力量更强`,'已有 2 票，买入'],
      [`ADX 不再支持，CMF 低于 ${-cmf.threshold}%，只剩均线`,'只剩 1 票，卖出']
    ],'两票和三票都按满仓处理。均线和 ADX 都受到价格影响，可能同时发出错误信号。');
    case 'combo10':{
      const core=memberShare(p,p.members[0]);
      return simple(`把账户的 ${shareText(core)} 留作长期持股。只用均线决定其余 ${shareText(100-core)} 要不要买。`,[
        [`账户共 10,000，收盘价高于 ${ma200.period} 期均线`,'目标 100%，股票约值 10,000'],
        ['若收盘价等于或低于均线',`目标 ${shareText(core)}，股票约值 ${readableNumber(core*100)}`]
      ],'示例按同一个账户总值比较两种情况。均线需要足够的历史数据，首次买入前也要等它能算出来。保留下来的股票仍会随股价下跌。');
    }
  }
}
function customTips(p){
  const n=p.members.length;
  const goal={
    weighted:'先给每条规则分配一部分钱，再算总共要买多少股票。',
    all:'所有规则意见一致才买，少一条支持就退出。',
    any:'有一条规则看好就买，等最后一条也不看好才卖。',
    vote:`由 ${n} 条规则投票决定是否持股。达到票数就全买，没达到就留现金。`
  }[p.method];
  if(p.method==='weighted'){
    const m=p.members[0], share=memberShare(p,m);
    const target=m.params.allocation??m.params.weight??(m.rule==='core'?m.params.core_weight:
      m.rule==='stage'?100/m.params.steps:m.params.cap??100);
    return {goal,example:[
      [`账户共 10,000，${memberName(m.rule,m.params)} 分到 ${shareText(share)}`,`分管约 ${readableNumber(share*100)}`],
      [`这条规则希望把其中 ${shareText(target)} 买成股票`,`贡献约 ${readableNumber(share*target)} 的股票市值`],
      ['再加上其余规则各自的金额','得到整个组合的目标']
    ],note:'权重表示这条规则分管的比例。它自己想买多少也会影响结果。权重相加不用正好等于 100。'};
  }
  const need=p.method==='vote'?p.threshold:p.method==='any'?1:n;
  return {goal,example:[
    [`${need-1} 条规则支持持股`,'没达到要求，先不买'],
    [`增加到 ${need} 条支持`,'买入，目标为 100%'],
    [`降到 ${need-1} 条支持`,'卖出，目标为 0%']
  ],note:'统计的是目前有几条规则仍支持持股，不要求它们在同一根 K 线上同时发出买入信号。'};
}
function usageFor(id){
  if(isCombo(id)){
    const classic=classicFor(id);
    return classic?classicTips(id,classic):customTips(editor.get(id));
  }
  const ids=editor.variants(id);
  const main=lesson(ids[0],editor.get(ids[0]));
  return ids.length>1?{...main,goal:groups[id].description}:main;
}

function stepList(rows){
  return `<span class="rule-steps">${rows.map(([key,text])=>
    `<span><b>${key}</b><span>${text}</span></span>`).join('')}</span>`;
}
function activePlans(id){
  return editor.variants(id).map(key=>{
    const p=editor.get(key);
    return {key,p,...ruleSteps(key,p,editor.period()!=='1Day')};
  });
}
function strategyRow(id){
  const combo=isCombo(id), title=groups[id]?.title||label(id,true);
  const kind=combo?(classicFor(id)?'经典组合':'我的组合'):rules[id][2];
  const summary=combo?mixLine(editor.get(id)):usageFor(id).goal;
  const canRewrite=studioSignals&&Object.hasOwn(studioSignals,id)&&!editor.watch&&editor.period()==='1Day';
  return `<article class="strategy-row">
    <button type="button" class="library-fields choice" data-key="${id}" aria-pressed="${draft.includes(id)}" ${id==='hold'?'aria-disabled="true"':''}>
      <span class="choice-name">
        <span class="tick">${icon(id==='hold'?'lock':'check')}</span>
        ${dot(editor.variants(id)[0])}<span class="choice-title" title="${title}">${title}</span>
      </span>
      <span class="library-kind">${kind}</span>
      <span class="library-summary" title="${summary}">${summary}</span>
    </button>
    <div class="strategy-tools">
      ${combo?`<button type="button" class="link" data-change="${id}" aria-label="编辑组合${title}" title="编辑组合">${icon('sliders')}<span>编辑组合</span></button>
        <button type="button" class="link" data-delete="${id}" aria-label="删除组合${title}" title="删除组合">${icon('trash')}</button>`:''}
      ${canRewrite?`<a class="link as-python" data-rule="${id}" href="/studio?signal=${id}" aria-label="用 Python 改写${title}" title="用 Python 改写">${icon('code')}<span>用 Python 改写</span></a>`:''}
      <button type="button" class="link accent" data-usage="${id}" aria-haspopup="dialog" aria-label="查看${title}的用法示例" title="用法示例"><span>用法示例</span>${icon('right')}</button>
    </div></article>`;
}
function planSummary({key,p,when,rows}){
  const heading=groups[family(key)]?(key==='vol'?'不看趋势':key==='trendvol'?'先看趋势':memberName(key,p))+' · ':'';
  const explanation=indicatorText(key,p);
  return `<div class="strategy-plan"><strong>当前设置 · ${heading}${when}</strong>
    ${explanation?`<p class="indicator-help">${explanation}</p>`:''}${stepList(rows)}</div>`;
}
function planDetails({key,p,history}){
  const detail=[];
  if(history)detail.push(`至少有 ${history} 根 K 线才能判断买入。回测开始前的行情也能用来计算指标。`);
  if(p.mode==='bars'){
    detail.push(`从第一根 K 线收盘开始，之后每隔 ${p.interval} 根检查一次，跨日继续计数。`);
    if(p.samples)detail.push(`算均线时每隔 ${p.interval} 根取一个收盘价，最近 ${p.samples} 次包含这次。`);
  }else if(p.mode==='calendar'){
    detail.push('按月检查时，取每月最后一个已确认交易日的日线收盘数据。');
  }
  if(key==='core')detail.push('长期部分从第一根收盘开始安排买入。只有另一部分按设定的间隔检查。');
  if(key==='mfi')detail.push('把每根的最高价、最低价和收盘价取平均，再乘以成交量。按这个平均价比上一根高还是低，分别统计上涨和下跌时的金额。');
  if(key==='stochastic')detail.push('这里的快线 K 和慢线 D 是随机指标里的两条线，常标作 %K 和 %D。');
  if(key==='mom'&&p.mode==='bars')detail.push('按根数比较时需要起点和终点，算上当前一根共需 '+(p.steps*p.interval+1)+' 根。');
  return detail.join('');
}
function combinationSummary(p){
  const parts=p.members.map(m=>{
    const {rule,params,weight}=m;
    const plan=ruleSteps(rule,params,editor.period()!=='1Day',true);
    const heading=memberName(rule,params)+(weight?` · 权重 ${weight}（占 ${shareText(memberShare(p,m))}）`:'');
    const explanation=indicatorText(rule,params);
    return `<div class="mix-rule-info"><b>${heading}</b>
      ${rule==='hold'?'':`<span class="mix-check">${plan.when}</span>`}
      ${explanation?`<p>${explanation}</p>`:''}${stepList(plan.rows)}</div>`;
  }).join('');
  const weighted=p.method==='weighted';
  return `<div class="strategy-plan"><strong>当前设置 · ${mixTitle(p)}</strong>
    <p class="indicator-help">${comboDecision(p)}</p>
    <p>${weighted?'目标仓位指股票占账户总值的比例。只有目标变了才调整。':'这里数的是现在还支持持股的规则，不要求它们同时发出买入信号。'}</p>
    <details class="mix-guide"><summary>查看 ${p.members.length} 条规则各自怎么判断</summary>${parts}</details></div>`;
}
function workedExample(rows){
  return `<ol class="worked-example">${rows.map(([given,action])=>
    `<li><span>${given}</span><b>${action}</b></li>`).join('')}</ol>`;
}
function showUsage(id){
  const combo=isCombo(id), chosen=draft.includes(id);
  const tips=usageFor(id), title=groups[id]?.title||label(id,true);
  const frame=timeframes[editor.period()];
  const plans=combo?[]:activePlans(id);
  const config=combo?editor.get(id):null;
  $('strategyTitle').innerHTML=`${dot(editor.variants(id)[0])}${title}<span class="badge">${frame}</span>`;
  $('strategyGoal').textContent=tips.goal;
  $('strategySettings').innerHTML=combo?combinationSummary(config):plans.map(planSummary).join('');
  $('strategyExample').innerHTML=plans.length<=1?workedExample(tips.example):
    plans.map(({key,p})=>`<h4>${memberName(key,p)}</h4>${workedExample(lesson(key,p).example)}`).join('');
  $('strategyNote').textContent=plans.length>1?
    [...new Set(plans.map(({key,p})=>lesson(key,p).note))].join(' '):tips.note;
  const delayed=['lag','combined'].includes($('scenario').value);
  const execution=$('scenario').value==='sip'?'等 15 分 5 秒，再取首个实际可用的 K 线开盘价':
    delayed?'再等一根，到第 2 根 K 线开盘时模拟成交':'在下一根 K 线开盘时模拟成交';
  const directional=combo?config.method!=='weighted':editor.combination.directional.includes(plans[0].key);
  const position=directional?(combo?'买入时以满仓为目标，卖出时清仓。':'空仓时尽量用可用现金买整股。重复买入信号不加仓，卖出时全部卖掉。'):'';
  const mix=combo?'各条规则不单独买卖。等每条规则都有足够数据后，组合才开始交易。没有新信号时，沿用上次的判断。':'';
  $('strategyTiming').textContent=position+mix+'收盘后判断，'+execution+'。';
  const definitions=[...new Set(plans.map(planDetails).filter(Boolean))];
  if(combo||plans.some(plan=>plan.history)){
    definitions.unshift(frame==='日线'?'技术指标的 1 期就是 1 根日线，对应 1 个交易日。':
      `技术指标的 1 期是 1 根 ${frame} K 线。比如 20 期均线就用最近 20 根的收盘价取平均。`);
  }
  if(combo||!['hold','w75','stage'].includes(id)){
    definitions.push('计算指标时，价格会计入现金分红并处理拆股。模拟买卖用的是实际开盘价。');
  }
  definitions.push('示例数字只用来说明规则。手续费、可用现金和只能买整股等限制，都可能让实际持股比例与目标有差别。');
  $('strategyExtra').innerHTML=definitions.map(t=>`<p>${t}</p>`).join('');
  $('strategyMore').open=false;
  const control=combo?'组合':adjusted(id)?'已调整':'参数';
  $('strategyNext').textContent=combo?'点「编辑组合」可改规则。':'应用后点「'+control+'」改设置。';
  $('selectStrategy').textContent=chosen?'返回策略库':'加入对比';
  $('selectStrategy').onclick=()=>{
    if(!chosen)$('cards').querySelector(`[data-key="${id}"]`).click();
    $('strategyGuide').close();
  };
  $('strategyGuide').showModal();
  $('strategyBody').scrollTop=0;
}

$('closeStrategy').onclick=()=>$('strategyGuide').close();
$('strategyGuide').onclick=e=>{if(e.target===$('strategyGuide'))$('strategyGuide').close();};
function studioLink({signal,saved,blank,opensource}={}){
  const params=new URLSearchParams({cash:String(cap()),source:source==='file'?'csv':source});
  if(source==='ticker'&&ticker())params.set('ticker',ticker());
  if(source==='ticker'&&!intraday()){
    if(years!==null)params.set('years',String(years));
    else if(customRange){
      params.set('start',customRange.start);params.set('end',customRange.end);
    }
  }
  if(blank)params.set('new','1');
  if(opensource)params.set('opensource',opensource);
  if(signal){
    params.set('signal',signal);
    if(['cost','combined'].includes($('scenario').value))params.set('fee','0.25');
    if($('indicators').value==='talib')params.set('indicators','talib');
  }
  // Keep local identifiers and custom values in the browser, never in HTTP logs.
  const fragment=saved?{saved}:signal?{settings:JSON.stringify(editor.get(signal))}:null;
  return '/studio?'+params+(fragment?'#'+new URLSearchParams(fragment):'');
}
function drawPythonRows(q){
  const cards=$('cards');cards.replaceChildren();
  let saved;
  try{saved=JSON.parse(localStorage.getItem('stocklab.studio.v1')||'[]');}catch{}
  const add=(parent,cls,text)=>{
    const child=document.createElement('span');
    child.className=cls;child.textContent=text;parent.append(child);return child;
  };
  if(!Array.isArray(saved)){
    $('libraryContext').textContent='';
    add(cards,'empty-library','无法读取本浏览器的策略库。请检查网站存储权限。');return;
  }
  const valid=saved.filter(x=>x?.versions?.[0]&&['strategy','indicator'].includes(x.kind)&&typeof x.name==='string');
  for(const item of valid){
    const v=item.versions[0],isRule=item.kind==='strategy';
    const label=isRule?'Python 策略':'自定义指标';
    if(![item.name,v.entry,label].join(' ').toLowerCase().includes(q))continue;
    const row=document.createElement('a');
    row.className='strategy-row python-row';row.href=studioLink({saved:item.id});
    const fields=add(row,'library-fields','');
    const name=add(fields,'choice-name','');
    name.innerHTML=icon('code');
    add(name,'choice-title',item.name).title=item.name;
    add(fields,'library-kind',label);
    const source=v.setup?.source;
    const market=source==='demo'?'合成示例':source==='csv'?'CSV':v.setup?.ticker;
    const detail=isRule?[v.entry,market,Object.keys(v.params||{}).length+' 个参数'].filter(Boolean).join(' · '):'from stocklab.custom import '+item.name;
    const summary=['v'+v.version,new Date(v.date).toLocaleDateString('zh-CN'),detail].join(' · ');
    add(fields,'library-summary',summary).title=summary;
    add(row,'python-open',isRule?'打开策略 →':'查看指标 →');
    cards.append(row);
  }
  const count=valid.filter(x=>x.kind==='strategy').length;
  $('libraryContext').textContent=q?'找到 '+cards.childElementCount+' 条':count+' 个策略 · '+(valid.length-count)+' 个指标';
  if(!cards.children.length){
    add(cards,'empty-library',q?'没有匹配的 Python 策略或指标。':'打开一个示例或粘贴代码，点击「保存到我的库」，即可在这里查看。');
  }
}
window.addEventListener('storage',e=>{
  if(e.key==='stocklab.studio.v1'&&category===pythonCategory&&!$('library').hidden)drawCards();
});
let openSourceCatalog=null,openSourceLoading=null;
const openSourceCategory='开源策略';
const ossRunnable=row=>row.status==='validated'||row.status==='no_trades';
function drawOpenSourceRows(q){
  const cards=$('cards');cards.replaceChildren();
  const add=(parent,cls,text)=>{
    const child=document.createElement('span');child.className=cls;
    child.textContent=text;parent.append(child);return child;
  };
  if(!openSourceCatalog){
    $('libraryContext').textContent='正在加载 开源策略目录…';
    add(cards,'empty-library','正在读取开源策略清单。');
    if(!openSourceLoading)openSourceLoading=fetch('/opensource-strategies.json?v=oss-shards-1',{redirect:'error'})
      .then(r=>{if(!r.ok)throw Error('读取失败');return r.json();})
      .then(data=>{
        if(data.schema!==1||!Array.isArray(data.entries))throw Error('目录格式不正确');
        openSourceCatalog=data;
        if(category===openSourceCategory)drawCards();
      }).catch(()=>{
        if(category===openSourceCategory){cards.replaceChildren();add(cards,'empty-library','开源目录加载失败，请稍后刷新。');}
      }).finally(()=>{openSourceLoading=null;});
    return;
  }
  const data=openSourceCatalog,order={validated:0,no_trades:1,excluded:2};
  const rows=data.entries.filter(r=>[r.title,r.entry,r.path,r.framework,r.status,r.reason,r.note].join(' ').toLowerCase().includes(q))
    .sort((a,b)=>(order[a.status]??3)-(order[b.status]??3));
  for(const item of rows){
    if(!/^[a-f0-9]{16}$/.test(item.id))continue;
    const usable=ossRunnable(item);
    const row=document.createElement('a');row.className='strategy-row python-row';
    const canRun=usable&&Boolean(studioSignals)&&!editor.watch;
    if(canRun)row.href=studioLink({opensource:item.id});
    else if(/^https:\/\/github\.com\/(?:mementum\/backtrader|freqtrade\/freqtrade-strategies|QuantConnect\/Lean|davidzr\/freqtrade-strategies|jesse-ai\/example-strategies|gbeced\/pyalgotrade|je-suis-tm\/quant-trading|jasgin\/backtrader-backtests|codfish-zz\/cn-trader|fasiondog\/hikyuu|theonetrade\/pynecore-strategies|vnpy\/vnpy_ctastrategy|ta4j\/ta4j|fmzquant\/strategies|trading-developer\/tradingview-pine-scripts|askmike\/gekko|braverock\/quantstrat|charliedream1\/ai_quant_trade|bbeale\/py-trade-signal|namuan\/trading-utils|crypto49er\/Gekko-Strategies|faryhuo\/backtrader|wshobson\/maverick-mcp|Solano96\/AI-Strategies-StockMarket|Essa-Shakeel\/quant-100|MiniBtMaster\/minibt|yeonholee50\/ampyfin|KingOfNight\/solo-quant|IvanVenkov712\/Hypothiq|leejh3224\/bitrush|primitvd\/financial_benchmarking_simulation_strategies|WasabiWang\/dsl-quant-trading-hybrid|jerdaw\/finbot|krunlp\/AlgoT|QU3B1M\/python-backtesting|ohmura39\/BackTrader|ran803\/MACD_EMA-analysis-easy-|xiaxiaxiamagic\/msb|anson940315\/naive-trading-strategy-backtester|samrendra-singh\/Cross-PlatformBacktestingApplication|Debashis7307\/adaptive-regime-trader|texmaxcode\/OptionsLab|cpucorecore\/backtrader|iamnamja\/MrTrader|Just0sAnd1s\/Algo-Trader-mvp|samLeung24\/alpaca-market-data-terminal|localghosters\/StockForge|Softpandaa\/technical-analysis-backtest|constverum\/Quantdom|EternaHybridExchange\/tradingview-strategies|carlosrtarque-arch\/spy-volatility-targeting|scaso01\/quant-tools|SoulDancer27\/sysstrat|xozai\/quant_app|quantbirrd\/stratpy|bredy00\/falsify|ijmh2\/too-good-to-be-true-backtester|wrgdevs\/algorithmic-trading-backtester|bmonagan\/backtester|giahuygiahuy271105-create\/Quant_Trading|voletivinay532-cell\/stock-trend-lab|enesozs\/Quant-Strategy-Research-Platform|4realinsane300\/quant-strategies-playbook|LolStar123\/markets-backtesting|Saraid10\/Comprehensive-Stock-Backtester|RohithDevarshetty\/devtools|harshith8gowda\/algorithmic-trading-system|vc-tr\/finlib|arnavryie\/orch-trading|iiooiioo888\/StocksX_V0|HarleyHu01\/QuantSim|ClayDong\/MingCe|244196806qq\/quant-research-platform|mangalvinayak13-vin\/Backtest-lab|4realinsane300\/quant-backtest-strategies|aryangorde8\/quantlab|adibhos\/technical-rules-replication|trustdan\/TrendLab|CrazyAlgo\/technical-analysis-strategies|whchien\/ai-trader|JavaLuSir\/backtrader_web|breeze101792\/TradeBot|ZKLOCK\/duckling|nexus4812\/backtrader-sandbox|10-academy-w-9\/crypto-trading-backtesting|akshayhim\/Algorithmic-Trading-Backtester|adolinska\/Stock-market-analysis|vamshikrishna-1234\/Algorithmic_Trading_Vamshi_Krishna|Stoymirov\/Raven_internship_task_2025|ytliu74\/Strategy_Optimizer|gistrec\/trade-lab|shreyescodes\/vol-regime-backtester|Sujal6308\/nifty-algo-reality-check|0xh0551\/Quant_research|yudabitrends\/stock-daily|zdh2292390\/swing-agent|Viprasol-Tech\/backtesting-python|riversxiao\/portforlio_construction)\/blob\/[a-f0-9]{40}\//.test(item.sourceUrl) || item.sourceUrl === "https://github.com/KevyQuant/RsiMacdLongTerm/blob/5a0c537424069116cfc6d1d2f1a37b35296dc53f259837ce5a2c43ba03c2cbf9/Backtest/BackTestKrakenRsiMacdSource.py"){
      row.href=item.sourceUrl;row.target='_blank';row.rel='noopener noreferrer';
    }
    const fields=add(row,'library-fields',''),name=add(fields,'choice-name','');
    name.innerHTML=icon('code');add(name,'choice-title',item.title).title=item.path+' · '+item.entry;
    const label=item.status==='validated'?'已验证':item.status==='no_trades'?'无成交示例':'未兼容';
    add(fields,'library-kind',(item.framework||'Backtrader')+' · '+label+(usable&&!canRun?' · 仅查阅':''));
    const detail=item.id==='99d6c54687edb6a3'&&item.fills===308?'历史验收 308 笔 · 修复版 309 笔 · '+item.entry:usable?item.entry+' · '+item.fills+' 笔合成成交 · '+Object.keys(item.params||{}).length+' 个参数':item.reason;
    add(fields,'library-summary',detail).title=(globalThis.stockLabLedgerNote?.(item)??item.note)+' '+(item.reason||'');
    add(row,'python-open',canRun?'打开策略 →':'查看源码 ↗');cards.append(row);
  }
  const n=data.summary;
  $('libraryContext').textContent=q?'找到 '+rows.length+' 条':n.total+' 条来源记录 · '+data.rules.total+' 组可运行规则（按代码及已核对同源信号去重，含 '+data.rules.noTrades+' 组无成交） · '+n.excluded+' 条未兼容';
  if(!rows.length)add(cards,'empty-library','没有匹配的开源策略。');
}
function drawCards() {
  const categories=['','我的组合',...new Set(catalog.map(id=>rules[id][2]))];
  if(!editor.watch)categories.splice(2,0,...(studioSignals?[pythonCategory,openSourceCategory]:[openSourceCategory]));
  if([pythonCategory,openSourceCategory].includes(category)&&!categories.includes(category))category='';
  $('categories').innerHTML=categories.map(cat=>`<button data-cat="${cat}" aria-pressed="${category===cat}">${cat||'全部策略'}</button>`).join('');
  const q=$('search').value.toLowerCase().trim();
  const python=category===pythonCategory,oss=category===openSourceCategory;
  $('library').classList.toggle('python-library',python||oss);
  $('pythonHint').hidden=!python;$('opensourceHint').hidden=!oss;
  if($('opensourceBatch'))$('opensourceBatch').hidden=!oss||!studioSignals;
  $('opensourceHint').querySelector('span').textContent=studioSignals?
    '开源平台及社区策略 · 源码与出处可追溯。通过隔离回测的条目可在单股日线编辑器运行；未兼容示例仅供查阅。':
    '当前环境不支持 Python 安全隔离，仅提供完整开源目录、兼容性和源码链接；请在支持隔离执行的工作台运行。';
  $('nameHeading').textContent=python||oss?'名称':'策略名称';
  $('summaryHeading').textContent=oss?'验证与详情':python?'版本与详情':'规则摘要';
  if(python)return drawPythonRows(q);
  if(oss)return drawOpenSourceRows(q);

  const exact=[],names=[],related=[];
  for(const id of availableRules()){
    if(category&&category!==rules[id][2])continue;
    if(!q||id===q){exact.push(id);continue;}
    const group=groups[id];
    const aliases=group?.ids.flatMap(k=>[k,rules[k][0],label(k,true)])||[];
    const titles=[id,rules[id][0],label(id,true),group?.title,...aliases].filter(Boolean).map(t=>t.toLowerCase());
    if(titles.includes(q)){exact.push(id);continue;}
    if(titles.some(t=>t.includes(q))){names.push(id);continue;}
    const terms=[group?.terms,usageFor(id).goal,...editor.variants(id).map(key=>describe(key,true))];
    if(isCombo(id))terms.push(mixLine(editor.get(id)),classicFor(id)?'经典组合':'');
    if(terms.join(' ').toLowerCase().includes(q))related.push(id);
  }
  const rows=[...exact,...names,...related];
  const empty=category==='我的组合'&&!q?'当前周期还没有组合。点击「新建组合」，把多条策略合成一套买卖信号。':
    '未找到匹配的策略，请试试其他名称、代码或用途。';
  $('cards').innerHTML=rows.map(strategyRow).join('')||`<p class="empty-library">${empty}</p>`;
  const context=q||category?'共 '+rows.length+' 条':catalog.length+' 组策略 · '+editor.combos().length+' 个组合';
  $('libraryContext').textContent=timeframes[editor.period()]+' · '+context;
  updateCount();
}
function updateCount(){
  $('selectedNum').textContent=draft.length;
  const button=$('allRules');
  const visible=all('#cards [data-key]').map(b=>b.dataset.key).filter(id=>id!=='hold');
  button.hidden=!visible.length;
  // Preserve the dedicated combination-only comparison and the original full catalog order.
  if(category==='我的组合'||(!category&&!$('search').value.trim())){
    const combos=category==='我的组合';
    const ids=combos?['hold',...visible]:[...catalog,...editor.combos()];
    const complete=draft.length===ids.length&&ids.every(id=>draft.includes(id));
    button.textContent=complete?'仅保留基准':combos?'只选这 '+visible.length+' 个组合':'全选 '+ids.length+' 条';
    button.onclick=()=>{draft=complete?['hold']:ids;drawCards();};
  }else{
    const complete=visible.every(id=>draft.includes(id));
    button.textContent=(complete?'取消选择 ':'全选 ')+visible.length+' 条';
    button.onclick=()=>{
      draft=complete?draft.filter(id=>!visible.includes(id)):[...new Set([...draft,...visible])];
      drawCards();
    };
  }
}
$('search').oninput=drawCards;
$('categories').onclick=e=>{const b=e.target.closest('button');if(b){category=b.dataset.cat;drawCards();}};
$('cards').onclick=e=>{
  const signal=e.target.closest('[data-rule].as-python');
  if(signal){
    signal.href=studioLink({signal:signal.dataset.rule});return;
  }
  const usage=e.target.closest('[data-usage]');
  if(usage)return showUsage(usage.dataset.usage);
  const action=e.target.closest('[data-change],[data-delete]');
  if(action)return action.dataset.change?editor.compose(action.dataset.change):editor.removeCombo(action.dataset.delete);
  const el=e.target.closest('[data-key]');if(!el)return;
  const id=el.dataset.key;if(id==='hold')return;
  draft=draft.includes(id)?draft.filter(k=>k!==id):[...draft,id];
  el.setAttribute('aria-pressed',String(draft.includes(id)));updateCount();
};
$('choose').onclick=$('libTab').onclick=()=>{if($('library').hidden)library(true);};
$('cancel').onclick=()=>library(false);
$('apply').onclick=()=>{selected=[...draft];displayRules();dirty();library(false);};
$('deskTab').onclick=()=>{if(editor?.watch){library(false);if(!data)run(true);return;}if(!$('library').hidden) $('apply').click();else window.scrollTo(0,0);};
function guide(csv){
  $('guide').showModal();
  $('guide').querySelector('section').scrollTop=0;
  if(csv)$('csvSection').scrollIntoView({block:'start'});
}
$('help').onclick=()=>guide(false);
$('csvHelp').onclick=()=>guide(true);
$('closeGuide').onclick=()=>$('guide').close();
$('guide').addEventListener('click',e=>{if(e.target===$('guide'))$('guide').close();});

let signalState;
function drawChart() {
  if(!data)return;
  dispose?.();
  const signals=mode==='signals';
  $('chartTitle').textContent=signals?'价格与信号':'策略表现';
  $('plot').hidden=$('legend').hidden=signals;
  $('signalPanel').hidden=$('signalKey').hidden=!signals;
  if(signals){
    dispose=window.drawSignalChart(data,signalState,resultMark(),resultZone());
    return;
  }
  const series=Object.entries(data.curves).filter(([id])=>!hidden.has(id)).map(([id,values])=>({
    id, label:label(id), color:rules[id][1], values
  }));
  dispose=window.drawLabChart($('plot'),{dates:data.dates,series,mode,initial:data.meta.initial_base,unit:resultMark(),timezone:resultZone()});
}
$('legend').onclick=e=>{
  const b=e.target.closest('[data-series]'); if(!b)return;
  const id=b.dataset.series;
  if(hidden.has(id))hidden.delete(id);
  else if(hidden.size+1<Object.keys(data.curves).length) hidden.add(id);
  else return notify('请至少保留一条曲线');
  b.setAttribute('aria-pressed',String(!hidden.has(id))); drawChart();
};
all('[data-mode]').forEach(b=>b.onclick=()=>{
  mode=b.dataset.mode;
  all('[data-mode]').forEach(el=>el.setAttribute('aria-pressed',String(el===b)));
  drawChart();
});
$('expand').onclick=()=>{
  const large=$('graph').classList.toggle('expanded');
  $('expand').innerHTML=icon(large?'shrink':'expand');
  $('expand').title=large?'还原图表':'放大图表';
  $('expand').setAttribute('aria-label',$('expand').title);
};
function closeExport(){
  $('exportMenu').hidden=true;
  $('export').setAttribute('aria-expanded','false');
}
$('export').onclick=()=>{
  if(!$('exportMenu').hidden)return closeExport();
  $('exportMenu').hidden=false;
  $('export').setAttribute('aria-expanded','true');
};
document.addEventListener('click',e=>{
  if(!e.target.closest('#export'))closeExport();
});
document.addEventListener('keydown',e=>{
  if(e.key!=='Escape'||document.querySelector('dialog[open]'))return;
  if(!$('exportMenu').hidden)closeExport();
  else if($('graph').classList.contains('expanded'))$('expand').click();
  else if(!$('library').hidden)library(false);
});

const summaryCols=[
  ['rule','策略名称'],['terminal_base','期末权益'],['ret','累计收益'],['cagr','年化收益'],
  ['dd','最大回撤'],['sr','夏普比率'],['orders','成交笔数']
];
const fillCols=[
  ['rule','策略名称'],['day','成交日期'],['side','方向'],['shares','股数'],['price','成交价'],['fee','手续费'],['net','净现金流']
];
const minuteFills=[fillCols[0],['signal','信号 K 线'],['day','成交时间'],...fillCols.slice(2)];
function cols(){
  const delayed=data?.meta.scenario==='sip';
  if(table==='summary')return delayed?
    [...summaryCols.slice(0,3),['next_open_ret','无延迟收益'],['delay_effect','延迟影响（百分点）'],...summaryCols.slice(3)]:summaryCols;
  const fills=delayed?[...minuteFills.slice(0,2),['available','SIP 可见时间'],...minuteFills.slice(2)]:
    resultIntraday()?minuteFills:fillCols;
  if(!Object.keys(data.meta.combination_status||{}).length)return fills;
  const fields=resultIntraday()?fills:[fills[0],['signal','信号日期'],...fills.slice(1)];
  return [...fields,['basis','组合信号依据']];
}
function decisionText(f){
  if(!f.member_targets)return '';
  const p=data.meta.strategy_params[f.rule];
  const weighted=p.method==='weighted';
  const total=weighted?p.members.reduce((t,m)=>t+m.weight,0):1;
  const votes=p.members.filter(m=>f.member_targets[m.rule]>0);
  const parts=(weighted?p.members:votes).map(m=>memberName(m.rule,m.params)+
    (weighted?' '+Number((f.member_targets[m.rule]*m.weight*100/total).toFixed(2))+'%':''));
  const lead=weighted?'目标 '+Number((f.target*100).toFixed(2))+'%':votes.length+'/'+p.members.length+' 票持有';
  return lead+(parts.length?' · '+parts.join('、'):'');
}
const perPage=12;
// Observations stay bound to the last completed run, even if a new ticker
// has been typed or another request finishes after this view is replaced.
let marketKind='market', marketSets=new Map();
const marketNumber=new Intl.NumberFormat('zh-CN',{maximumFractionDigits:8});
function setupMarket(){
  marketKind='market';
  marketSets=new Map();
  const {chart,dates,meta}=data;
  const ready=chart?.volumes?.length===dates.length;
  document.querySelector('[data-table="market"]').hidden=!ready;
  $('marketKinds').replaceChildren();
  if(!ready)return;
  const names={market:'K 线行情',...data.market_sources};
  for(const [kind,name] of Object.entries(names)){
    const button=document.createElement('button');
    button.type='button';
    button.dataset.kind=kind;
    button.textContent=name;
    button.setAttribute('aria-pressed',String(kind===marketKind));
    $('marketKinds').append(button);
  }
  const source=meta.quote?.provider||(meta.demo?'合成行情':'本地 CSV');
  const columns=[['stamp',resultIntraday()?'当地时间':'交易日'],['volume','成交量（股）']];
  let note='价格单位 '+resultUnit()+'，仅展示回测区间。';
  if(chart.activity){
    columns.push(['trade_count','市场成交笔数'],['vwap','VWAP']);
    const counts=chart.activity.reduce((n,pair)=>n+(pair[0]!=null),0);
    const averages=chart.activity.reduce((n,pair)=>n+(pair[1]!=null),0);
    note+='成交笔数'+(counts===averages?'与 VWAP ':'')+'覆盖 '+fmt.format(counts)+' / '+fmt.format(dates.length)+' 根。';
    if(counts!==averages)note+='VWAP 覆盖 '+fmt.format(averages)+' 根。';
    if(meta.minutes===60)note+='小时 VWAP 按半小时成交量加权。';
  }else if(meta.quote?.currency==='USD'){
    note+='当前来源未提供成交笔数和 VWAP。';
  }
  columns.push(['open','开盘'],['high','最高'],['low','最低'],['close','收盘'],
    ['split','拆股倍数'],['dividend','每股分红']);
  marketSets.set('market',{columns,source,note,count:dates.length,at(index){
    const i=dates.length-1-index;
    const [o,c,l,h]=chart.candles[i];
    return [dates[i],chart.volumes[i],...(chart.activity?.[i]||[]),o,h,l,c,...(chart.actions[i]||[1,0])];
  }});
}
function marketFile(kind){
  return '/download/'+data.id+'/'+kind+'.csv';
}
async function selectMarket(kind,retry=false){
  const run=data, sets=marketSets;
  marketKind=kind;page=0;sortKey=null;
  $('tableWrap').scrollLeft=0;
  if(sets.has(kind)&&!retry)return drawTable();
  sets.set(kind,{loading:true});
  drawTable();
  try{
    const item=await request('observations',{id:run.id,dataset:kind});
    if(run!==data)return;
    sets.set(kind,{...item,count:item.rows.length,at:i=>item.rows[i]});
    if(item.rows.length){
      const link=document.createElement('a');
      link.href=marketFile(kind);link.download='';
      link.innerHTML=icon('file');
      link.append(document.createTextNode(data.market_sources[kind]));
      const ext=document.createElement('span');
      ext.textContent='CSV';link.append(ext);
      $('exportMenu').append(link);
    }
  }catch(err){
    sets.set(kind,{error:err.message});
  }
  if(run===data&&table==='market'&&marketKind===kind)drawTable();
}
$('marketKinds').onclick=e=>{
  const b=e.target.closest('[data-kind]');
  if(b)selectMarket(b.dataset.kind);
};
$('marketRetry').onclick=()=>selectMarket(marketKind,true);
$('marketConnect').onclick=()=>openAlpaca();
function drawMarketTable(){
  const item=marketSets.get(marketKind);
  const count=item?.count||0, name=data.market_sources[marketKind];
  const bars=marketKind==='market';
  $('filterWrap').hidden=true;
  $('marketRetry').hidden=!item?.error;
  $('marketConnect').hidden=!(bars&&localSettings&&data.meta.quote?.currency==='USD'&&!data.chart.activity);
  for(const button of $('marketKinds').children){
    button.setAttribute('aria-pressed',String(button.dataset.kind===marketKind));
  }
  const first=count&&!bars?item.rows[count-1][0].slice(0,10):'';
  const last=count&&!bars?item.rows[0][0].slice(0,10):'';
  const range=first?(first===last?first:first+' 至 '+last)+'。':'';
  $('marketInfo').textContent=item?.loading?'正在获取'+name+'，可先查看其他表格…':
    item?.error||[item.source,range+item.note].join(' · ');
  $('marketInfo').title=item.fetched?'获取于 '+new Date(item.fetched).toLocaleString('zh-CN'):'';
  $('downloadTable').disabled=!count;
  $('pager').hidden=!count;
  $('tableWrap').setAttribute('aria-busy',String(!!item?.loading));
  $('tableWrap').scrollTop=0;
  const el=$('dataTable');
  el.replaceChildren();
  if(!count){
    if(!item.loading&&!item.error){
      const td=el.createTBody().insertRow().insertCell();
      td.className='empty';
      td.textContent='所选区间内没有适用记录';
    }
    return;
  }
  const header=el.createTHead().insertRow();
  const orderKey=sortKey||item.columns[0][0];
  const descending=sortKey?desc:true;
  for(const [key,text] of item.columns){
    const th=document.createElement('th'), button=document.createElement('button');
    const sorted=orderKey===key;
    th.scope='col';
    th.setAttribute('aria-sort',sorted?(descending?'descending':'ascending'):'none');
    button.dataset.sort=key;button.type='button';
    button.classList.toggle('sorted',sorted);
    button.textContent=text;
    button.insertAdjacentHTML('beforeend',icon(sorted?(descending?'down':'up'):'sort'));
    th.append(button);header.append(th);
  }
  // A million-bar minute run should cost only a page of DOM and rows
  // until the user explicitly requests a non-chronological sort.
  const col=item.columns.findIndex(([key])=>key===orderKey);
  if(col>0&&(item.orderKey!==orderKey||item.desc!==desc)){
    const values=Array.from({length:count},(_,i)=>item.at(i)[col]);
    item.order=Array.from(values.keys()).sort((i,j)=>{
      const a=values[i],b=values[j];
      if(a==null||b==null)return Number(a==null)-Number(b==null);
      return (desc?-1:1)*(typeof a==='string'?a.localeCompare(b):a-b);
    });
    item.orderKey=orderKey;item.desc=desc;
  }
  const body=el.createTBody();
  for(let n=page*perPage;n<Math.min(count,(page+1)*perPage);n++){
    const idx=col>0?item.order[n]:descending?n:count-1-n;
    const tr=body.insertRow();
    for(const value of item.at(idx)){
      const td=tr.insertCell();
      td.textContent=value==null?'—':typeof value==='number'?marketNumber.format(value):value;
      if(value!=null)td.title=String(value);
    }
  }
  drawPager(count,bars?'根 K 线':'条记录');
}
function rowData(){
  let list;
  if(table==='summary')list=Object.entries(data.meta.results).map(([rule,obj])=>({rule,...obj}));
  else{
    const filter=$('fillFilter').value;
    list=data.fills.filter(f=>!filter||f.rule===filter).map(f=>({...f,side:f.units>0?'买入':'卖出',shares:Math.abs(f.units),basis:decisionText(f)}));
  }
  if(sortKey)list.sort((a,b)=>{
    const x=a[sortKey],y=b[sortKey];
    if(x==null)return y==null?0:1;
    if(y==null)return -1;
    const cmp=typeof x==='string'?x.localeCompare(y):x-y;
    return desc?-cmp:cmp;
  });
  return list;
}
function cellText(k,x){
  if(x==null)return '—';
  if(k==='rule')return label(x);
  if(k==='delay_effect')return (x>0?'+':'')+(100*x).toFixed(2);
  if(['ret','cagr','dd','next_open_ret'].includes(k))return pct(x);
  if(k==='price')return resultMark()+x.toLocaleString('en-US',{minimumFractionDigits:2,maximumFractionDigits:6});
  if(['terminal_base','fee','net'].includes(k))return (x<0?'-':'')+resultMark()+decimal.format(Math.abs(x));
  if(k==='sr')return x.toFixed(2);
  if(k==='shares')return fmt.format(x);
  return String(x);
}
function tableCell(k,v) {
  const text=cellText(k,v);
  if(k==='basis')return `<td class="mix-basis">${v||'—'}</td>`;
  if(k==='rule')return `<td title="${describe(v)}">${dot(v)}${text}${v==='hold'&&table==='summary'?'<span class="tag">基准</span>':''}</td>`;
  let cls='';
  if(['ret','cagr','dd','delay_effect','next_open_ret'].includes(k))cls=v>0?'positive':v<0?'negative':'';
  if(k==='side')cls=v==='买入'?'positive':'negative';
  return `<td class="${cls}">${text}</td>`;
}
function drawTable(){
  if(!data)return;
  $('marketTools').hidden=table!=='market';
  $('tableWrap').classList.toggle('market-view',table==='market');
  if(table==='market')return drawMarketTable();
  $('tableWrap').removeAttribute('aria-busy');
  const columns=cols(), list=rowData(), paged=table==='fills';
  const rows=paged?list.slice(page*perPage,(page+1)*perPage):list;
  const header=columns.map(([key,text])=>{
    if(key==='rule'||key==='side')return `<th>${text}</th>`;
    const sorted=sortKey===key;
    return `<th aria-sort="${sorted?(desc?'descending':'ascending'):'none'}"><button class="${sorted?'sorted':''}" data-sort="${key}">${text}${icon(sorted?(desc?'down':'up'):'sort')}</button></th>`;
  }).join('');
  const body=rows.map(row=>`<tr>${columns.map(([key])=>tableCell(key,row[key])).join('')}</tr>`).join('');
  $('dataTable').innerHTML=`<thead><tr>${header}</tr></thead><tbody>${body||'<tr><td class="empty" colspan="'+columns.length+'">所选区间内没有成交</td></tr>'}</tbody>`;
  $('tableWrap').scrollTop=0;
  $('filterWrap').hidden=!paged;
  $('downloadTable').disabled=!rows.length;
  $('pager').hidden=!paged||!list.length;
  if(paged)drawPager(list.length,'笔成交');
}
function drawPager(count,unit){
  const pages=Math.ceil(count/perPage);
  $('pager').innerHTML='<span>共 '+fmt.format(count)+' '+unit+'</span><div>'+
    '<button class="icon-btn" data-step="-1" aria-label="上一页" '+(page===0?'disabled':'')+'>'+icon('left')+'</button>'+
    (page+1)+' / '+pages+'<button class="icon-btn" data-step="1" aria-label="下一页" '+
    (page+1>=pages?'disabled':'')+'>'+icon('right')+'</button></div>';
}
$('pager').onclick=e=>{
  const b=e.target.closest('[data-step]');if(!b||b.disabled)return;
  page+=Number(b.dataset.step);drawTable();
};
$('dataTable').onclick=e=>{
  const b=e.target.closest('[data-sort]'); if(!b)return;
  const defaultKey=table==='market'?marketSets.get(marketKind).columns[0][0]:null;
  desc=sortKey===b.dataset.sort?!desc:!!sortKey||defaultKey!==b.dataset.sort;
  sortKey=b.dataset.sort; page=0;drawTable();
};
function showTable(key){
  table=key;page=0;sortKey=null;
  all('[data-table]').forEach(b=>{
    b.classList.toggle('active',b.dataset.table===table);
    b.setAttribute('aria-pressed',String(b.dataset.table===table));
  });
  $('tableWrap').scrollLeft=0;
  drawTable();
}
all('[data-table]').forEach(b=>b.onclick=()=>showTable(b.dataset.table));
$('fillFilter').onchange=()=>{page=0;drawTable();};
$('downloadTable').onclick=()=>{
  if(table==='market'){
    const link=document.createElement('a');
    link.href=marketFile(marketKind);link.download='';
    document.body.append(link);link.click();link.remove();
    return;
  }
  const columns=cols(), rows=rowData();
  const header=columns.map(([k,v])=>v+(['terminal_base','price','fee','net'].includes(k)?' ('+resultUnit()+')':''));
  const lines=rows.map(r=>columns.map(([k])=>{
    if(k==='rule')return label(r[k])+' ('+r[k]+')';
    if(r[k]==null)return '';
    if(k==='delay_effect')return (100*r[k]).toFixed(4);
    if(['ret','cagr','dd','next_open_ret'].includes(k))return (100*r[k]).toFixed(4)+'%';
    return r[k];
  }));
  if(table==='summary'){
    header.push('策略参数');
    rows.forEach((r,i)=>{
      const p=data.meta.strategy_params[r.rule];
      if(isCombo(r.rule)){lines[i].push(JSON.stringify(p));return;}
      const values=Object.entries(editor.schema[r.rule]).map(([key,s])=>{
        const unit=p.mode==='calendar'&&key==='vol_window'?'交易日':s.unit;
        return s.label+' '+p[key]+unit;
      });
      if(p.mode)values.push(scheduleText(p));
      lines[i].push(values.join(' · '));
    });
  }
  const csv=[header,...lines].map(cells=>cells.map(x=>/[",\r\n]/.test(x)?'"'+String(x).replaceAll('"','""')+'"':x).join(',')).join('\r\n');
  const url=URL.createObjectURL(new Blob(['\uFEFF',csv],{type:'text/csv;charset=utf-8;'}));
  const a=document.createElement('a');
  const periodic=components(data.meta.strategy_params).some(([,p])=>p.mode);
  const timing=!periodic?'':data.meta.strategy_mode==='mixed'?'-mixed':data.meta.rebalance_bars?'-every'+data.meta.rebalance_bars:'-calendar';
  a.href=url; a.download=`${data.meta.symbol}-${data.meta.timeframe||'1Day'}${timing}-${table}-${data.meta.end}.csv`;
  document.body.append(a);a.click();a.remove();setTimeout(()=>URL.revokeObjectURL(url),4000);
};

function displayResult(){
  const m=data.meta;
  setupMarket();
  signalState={hidden:new Set()};
  const q=m.quote;
  const keys=Object.keys(m.results);
  const minute=resultIntraday(), tf=timeframes[m.timeframe]||'日线';
  $('timeBadge').hidden=!minute;
  $('timeBadge').textContent=tf+' · '+resultZone();
  $('symbolBadge').hidden=false;
  $('symbolBadge').textContent=q?(q.name===q.symbol?q.symbol:q.name+' · '+q.symbol):m.symbol+(m.demo?' · 合成行情':' · 本地 CSV');
  $('quoteInfo').hidden=!q;
  const reports=Object.entries(m.combination_status||{});
  $('mixResults').hidden=!reports.length;
  $('mixResults').innerHTML=reports.map(([id,item])=>{
    const p=m.strategy_params[id];
    const parts=p.members.map(({rule,params,weight},i)=>{
      const state=item.waiting.includes(rule)?'等待数据':Number((item.levels[i]*100).toFixed(2))+'%';
      return memberName(rule,params)+(weight?' × '+weight:'')+'　'+state;
    });
    const status=item.waiting.length?'等待 '+item.waiting.map(k=>memberName(k,p.members.find(m=>m.rule===k).params)).join('、')+' 就绪':
      '期末目标仓位 '+Number((item.target*100).toFixed(2))+'%';
    return `<details><summary>${dot(id)}<b>${p.name}</b> · ${mixTitle(p)}<span>${status}</span></summary>
      <div>${parts.map(s=>'<span>'+s+'</span>').join('')}</div>
      <p>${item.first_ready?'首次就绪于 '+item.first_ready+'。':'尚未全部就绪。'}这是最后一根 K 线收盘时，组合希望用来持股的资金比例。100% 表示满仓，0% 表示只留现金。最后的信号可能还没成交，实际持股请看「成交记录」。</p></details>`;
  }).join('');
  if(q){
    $('quoteSource').textContent=q.provider+' · '+tf+(q.cached?' · 本地缓存':'')+(q.benchmark_name?' · 基准 '+q.benchmark_name:'');
    $('quoteSource').title='行情获取于 '+q.fetched+(q.payment_sources.length?'，支付日来源 '+q.payment_sources.join('、'):'');
    $('quoteClose').textContent='期末收盘 '+resultMark()+decimal.format(q.close);
    $('quoteNotes').textContent=q.notes.join('。');
    $('quoteNotes').hidden=!q.notes.length;
  }
  const note=m.scenario==='base'?'':`<span>${$('scenario').selectedOptions[0].textContent}</span>`;
  const nBars=minute?`<span>${fmt.format(m.bar_count)} 根 K 线</span>`:'';
  const engine=m.indicators==='talib'?'<span title="适用技术策略使用 TA-Lib 计算">TA-Lib</span>':'';
  $('subline').innerHTML=`<span>${m.start===m.end?m.start:m.start+' 至 '+m.end}</span><span>${fmt.format(m.session_count||data.dates.length)} 个交易日</span>${nBars}<span class="initial">初始资金 ${resultMark()}${fmt.format(m.initial_base)}</span>${engine}${note}`;
  hidden.clear();
  $('legend').innerHTML=keys.map(id=>`<button data-series="${id}" aria-pressed="true" title="显示或隐藏${label(id)}">${dot(id)}${label(id)}</button>`).join('');
  $('fillFilter').innerHTML='<option value="">全部策略</option>'+keys.map(id=>`<option value="${id}">${label(id)}</option>`).join('');
  $('export').disabled=false;
  const files=[['report.zip','全部回测文件','ZIP'],['daily.csv',minute?'逐根 K 线账本':'每日账本','CSV'],['fills.csv','原始成交记录','CSV'],['cycles.csv','持仓周期明细','CSV'],['summary.json','汇总与参数','JSON']];
  if(minute)files.splice(1,0,['bars.csv','K 线行情与预热数据','CSV']);
  if(m.scenario==='sip')files.splice(1,0,['execution.csv','信号可见与可成交时刻','CSV']);
  if(data.chart?.volumes)files.splice(1,0,['market.csv','区间市场数据','CSV']);
  if(reports.length)files.splice(1,0,['decisions.csv','组合决策与成员仓位','CSV']);
  if(minute&&hasMarket(m.strategy_params,'bars')&&m.benchmark)files.splice(2,0,['benchmark.csv','同周期基准序列','CSV']);
  $('exportMenu').innerHTML=files.map(([file,text,type],i)=>`<a href="/download/${data.id}/${file}" download>${icon(i===0?'download':'file')}${text}<span>${type}</span></a>`).join('');
  $('changed').hidden=true;
  drawChart();showTable(table==='market'&&marketSets.has('market')?'market':'summary');
}
async function run(initial=false){
  if(working)return;
  const fileMode=source==='file',online=source==='ticker';
  if(online&&!ticker())return error('请输入股票代码，例如 AAPL、600519 或 00700。');
  if(fileMode&&!prices)return error('请先选择个股行情 CSV。');
  const capital=cap();
  if(!Number.isInteger(capital)||capital<1||capital>1000000000){
    error('请输入 1 到 1,000,000,000 之间的整数。');$('capital').focus();return;
  }
  const active=editor.expand(selected);
  const strategy_params=editor.selected(selected);
  if(fileMode && hasMarket(strategy_params) && !benchmark)return error('使用基准趋势策略时，请添加一份基准 CSV。');
  dates.close();error();setBusy(true);
  $('loading').hidden=false;$('loading').textContent=online?'正在获取 '+ticker()+' 的'+timeframes[timeframe]+'行情并回测…':'正在计算回测结果…';
  $('run').lastElementChild.textContent='正在回测…';
  try{
    const args=online?{ticker:ticker(),timeframe,...(years===null?dates.get():(intraday()?{days:years}:{years}))}:
      {...dates.get(),prices:fileMode?prices:null,benchmark:fileMode?benchmark:null};
    if(online&&$('offlineDaily').checked)args.offline=true;
    const indicators=$('indicators').value;
    const result=await request('run',{capital,rules:active,scenario:$('scenario').value,indicators,...args,strategy_params});
    if(!result.chart||result.meta?.indicators!==indicators)
      throw new Error('图表或指标版本不一致，请重启网页版并刷新。');
    if(!deepEqual(strategy_params,result.meta?.strategy_params))
      throw new Error('策略参数未正确生效，请重新启动网页版并刷新。');
    if(online){
      if(!result.meta.quote)throw new Error('服务版本过旧，请重新启动网页版。');
      if(intraday()&&result.meta.timeframe!==timeframe)throw new Error('服务版本过旧，未返回所选 K 线周期，请重启网页版。');
      liveCode=ticker();$('ticker').value=liveCode;liveSessions=result.sessions;
      dates.set(liveSessions,result.meta.start,result.meta.end);
      if(years===null)customRange=dates.get();
      inputCurrency();
    }
    data=result;last=stateKey();displayResult();
    if(online&&!randomTicker())refreshAlpaca();
    if(!initial){
      notify('回测完成 · '+selected.length+' 条策略'+(active.length>selected.length?' · '+active.length+' 组方案':''));
      if(innerWidth<=900)$('results').scrollIntoView({behavior:'smooth',block:'start'});
    }
  }catch(err){
    error(err.message);
    if(!data)$('loading').textContent='回测未完成，请检查参数后重试';
  }finally{
    $('loading').hidden=!!data;
    $('run').lastElementChild.textContent='运行回测';setBusy(false);
  }
}
$('settingsForm').onsubmit=e=>{e.preventDefault();run();};
let profile={configured:false,state:'missing',source:'none'},checking=false;
const settingsPanel=$('alpacaPanel');
function alpacaNotice(text='',error=false){
  $('alpacaMessage').classList.toggle('problem',error);
  $('alpacaMessage').hidden=!text;
  $('alpacaMessage').textContent=text;
}
function renderAlpaca(info) {
  profile=info;
  scenarioNote();
  const state=info.state, feed=info.feed?.toUpperCase();
  const issue=state==='error';
  $('alpacaButton').dataset.state=state;
  $('alpacaButton').querySelector('span').textContent=issue?'Alpaca · 检查连接':
    info.configured?'Alpaca · '+(feed||'已配置'):'连接 Alpaca';
  $('alpacaState').textContent=issue?'连接异常':info.configured?
    (state==='verified'?'已验证':'已配置')+(feed?' · '+feed:''):'未连接';
  $('alpacaState').classList.toggle('neutral',!info.configured||issue);
  $('alpacaHint').textContent=info.configured?
    '美股优先使用 Alpaca，收盘后按需增量更新。A 股和港股继续使用原行情源。':
    '连接后，美股优先使用 Alpaca 的已收盘日线。未连接时仍可使用原行情源。';
  $('alpacaSaved').hidden=!info.configured;
  $('alpacaForm').hidden=info.configured;
  $('paperSave').hidden=info.paper_backup!=='available';
  $('paperBackup').hidden=info.configured||info.paper_backup!=='saved';
  $('alpacaConfirm').hidden=true;
  $('alpacaCancel').textContent=info.configured?'取消更换':'暂不连接';
  $('alpacaChange').hidden=$('alpacaRemove').hidden=info.source==='environment';
  $('alpacaRemember').disabled=info.source==='keychain';
  const stores={keychain:'Mac 钥匙串',session:'本次服务内存',environment:'本机环境变量'};
  $('alpacaDetails').textContent=info.configured?'密钥来源 · '+stores[info.source]+
    (feed==='IEX'?'。IEX 仅覆盖单一交易所。':feed==='SIP'?'。SIP 汇总全美交易所历史行情。':''):'';
}
async function refreshAlpaca(){
  if(!localSettings)return;
  try{
    const next=await request('alpaca');
    if(!checking&&!settingsPanel.open)renderAlpaca(next);
  }catch{
    if(!checking&&!settingsPanel.open)renderAlpaca({configured:false,state:'error',message:'无法读取本机行情设置，请重启服务。'});
  }
}
function openAlpaca(){
  if(!localSettings)return notify('请在电脑的本机工作台设置 Alpaca 密钥。');
  if(settingsPanel.open)return;
  renderAlpaca(profile);
  alpacaNotice(profile.message||'',true);
  settingsPanel.showModal();
}
function closeAlpaca(){
  if(!checking)settingsPanel.close();
}
settingsPanel.oncancel=e=>{if(checking)e.preventDefault();};
settingsPanel.onclose=()=>{
  $('alpacaForm').reset();
  alpacaNotice();
  if(location.hash==='#alpaca')history.replaceState(null,'',location.pathname+location.search);
};
$('alpacaButton').onclick=openAlpaca;
$('alpacaClose').onclick=closeAlpaca;
$('alpacaCancel').onclick=()=>{
  if(profile.configured){$('alpacaForm').reset();renderAlpaca(profile);alpacaNotice();}
  else closeAlpaca();
};
$('alpacaChange').onclick=()=>{
  $('alpacaSaved').hidden=true;
  $('alpacaForm').hidden=false;
  $('alpacaId').focus();alpacaNotice();
};
$('alpacaRemove').onclick=()=>{
  $('alpacaSaved').hidden=true;$('alpacaConfirm').hidden=false;
  $('alpacaConfirmText').textContent=profile.source==='keychain'?
    '将删除本应用保存在 Mac 钥匙串中的 Alpaca 密钥。Alpaca 账户和本机历史数据不受影响。':
    '将从服务内存清除密钥，后续美股查询会恢复使用原行情源。';
  alpacaNotice();
};
$('alpacaKeep').onclick=()=>renderAlpaca(profile);
async function changeAlpaca(action){
  if(!localSettings||checking)return;
  checking=true;
  const body={action};
  if(action==='connect'||action==='backup'){
    body.key_id=$('alpacaId').value.trim();
    body.secret=$('alpacaSecret').value.trim();
    body.remember=$('alpacaRemember').checked;
  }
  const controls=all('#alpacaPanel button,#alpacaPanel input');
  controls.forEach(el=>el.disabled=true);
  alpacaNotice(action==='disconnect'?'正在断开连接…':action==='backup'?
    '正在加密并校验备份…':'正在验证历史日线和公司行动接口…');
  let updated=false;
  try{
    const result=await request('alpaca',body);
    profile=result;updated=true;
  }catch(e){alpacaNotice(e.message,true);}
  finally{
    delete body.key_id;delete body.secret;
    $('alpacaSecret').value='';
    controls.forEach(el=>el.disabled=false);
    $('alpacaRemember').disabled=profile.source==='keychain';
    checking=false;
  }
  if(!updated)return;
  $('alpacaForm').reset();
  renderAlpaca(profile);
  if(action==='backup'){alpacaNotice('已加密保存到 OneDrive/key 并通过解密校验。可点「从 OneDrive 连接」加载。');return;}
  if(action==='test'){alpacaNotice('日线和公司行动接口验证通过。');return;}
  closeAlpaca();
  notify(action==='disconnect'?'已断开 Alpaca，恢复原行情源':'Alpaca '+profile.feed.toUpperCase()+' 已连接');
  if(!working&&!editor?.watch&&source==='ticker'&&$('exchange').textContent==='美股'&&ticker())await run(true);
}
$('alpacaForm').onsubmit=e=>{e.preventDefault();changeAlpaca('connect');};
$('alpacaBackup').onclick=()=>{if($('alpacaForm').reportValidity())changeAlpaca('backup');};
$('alpacaRestore').onclick=()=>changeAlpaca('restore');
$('alpacaTest').onclick=()=>changeAlpaca('test');
$('alpacaForget').onclick=()=>changeAlpaca('disconnect');
// Existing bookmarks for the retired view open the editable presets.
function normalizeLibraryLink(){
  if(location.hash==='#trials')history.replaceState(null,'','#combos');
}
window.addEventListener('hashchange',()=>{
  normalizeLibraryLink();
  if(location.hash==='#alpaca'&&!working)openAlpaca();
  else if(location.hash==='#python'&&editor&&!working&&studioSignals)library(true,pythonCategory);
  else if(location.hash==='#opensource'&&editor&&!working&&!editor.watch)library(true,openSourceCategory);
  else if(location.hash==='#combos'&&editor&&!working){
    if($('library').hidden)library(true,'我的组合');
    else {category='我的组合';$('search').value='';drawCards();}
  }else if(location.hash==='#library'&&editor&&$('library').hidden)library(true);
  else if(location.hash==='#monitor'&&watchUI&&!editor.watch&&!working)watchUI.open();});
async function init(){
  normalizeLibraryLink();
  setBusy(true);
  try{
    const [info,sample]=await Promise.all([request('health'),request('validate',{prices:null}),refreshAlpaca()]);
    $('version').textContent='Single Stock Lab  v'+info.version;
    if(!info.mac_keychain){
      $('alpacaRemember').defaultChecked=$('alpacaRemember').checked=false;
      $('alpacaRemember').closest('label').hidden=true;
    }
    if(!localSettings&&info.historical_feed){
      sessionFeed=info.historical_feed;
      $('status').dataset.label='Alpaca · '+info.historical_feed.toUpperCase()+' 历史';
      $('status').title='美股历史日线权限已验证，实际数据来源见回测结果。';
      status(true);
    }
    for(const link of all(".evaluation-link"))link.hidden=!info.evaluation;
    if(info.studio){
      studioSignals=info.studio_signals||{};
      for(const link of all('.studio-link')){
        link.hidden=false;
        link.addEventListener('click',()=>{
          link.href=studioLink({blank:link.dataset.new});
        });
      }
    }
    sampleDates=sample.dates;
    const params=new URLSearchParams(location.search);
    const startTicker=params.get('ticker')?.trim().toUpperCase();
    if(startTicker&&/^[A-Z0-9][A-Z0-9.-]{0,14}$/.test(startTicker))$('ticker').value=startTicker;
    if(Object.hasOwn(timeframes,params.get('timeframe'))){
      timeframe=params.get('timeframe');
      if(intraday())years=['0','5','20','60'].includes(params.get('days'))?Number(params.get('days')):60;
    }
    if(info.features&&localSettings){
      $('featuresTab').hidden=$('offlineLine').hidden=false;
      $('offlineDaily').checked=!intraday()&&params.get('offline')==='1';
      $('offlineDaily').onchange=()=>{
        if($('offlineDaily').checked&&intraday())changePeriod('1Day');
        displayRules();dirty();
      };
    }
    if(info.talib){
      const option=$('indicators').querySelector('[value="talib"]');
      option.disabled=false;
      option.textContent='TA-Lib';
    }
    if(params.get('view')==='signals')document.querySelector('[data-mode="signals"]').click();
    const requested=params.get('rules');
    const comboColors=['#006c67','#774cce','#bb426f','#ac721b','#226aa6','#a14b31','#733998','#bc3e72','#127650','#937021'];
    info.combination.ids.forEach((id,i)=>{rules[id]=['策略组合 '+(i+1),comboColors[i],'我的组合'];});
    if(requested==='all')selected=[...catalog];
    else if(requested){
      const ids=requested.split(',');
      if(ids.every(id=>Object.hasOwn(rules,id)))selected=[...new Set(['hold',...ids.map(family)])];
    }
    editor=new StrategyEditor(info,params);
    setSource(params.get('source')==='demo'?'demo':'ticker');
    const needsSIP=params.get('scenario')==='sip';
    if(needsSIP&&!$('sipScenario').hidden){
      $('scenario').value='sip';
      scenarioNote();
    }
    if(info.monitoring===false){
      $('watchTab').title='监控由原工作台运行';
    }else watchUI=new WatchBoard();
    setBusy(false);
    if(params.get('view')==='features'&&!$('featuresTab').hidden){
      $('loading').textContent='选择策略和行情后，点击「运行回测」查看结果';
      $('featuresTab').click();
    }else if(location.hash==='#monitor'&&watchUI)watchUI.open();
    else if(['#library','#combos','#python','#opensource'].includes(location.hash)){
      $('loading').textContent='选好策略和行情后，点击「运行回测」查看结果';
      library(true,location.hash==='#combos'?'我的组合':location.hash==='#python'?pythonCategory:location.hash==='#opensource'?openSourceCategory:'');
    }else if(needsSIP&&$('sipScenario').hidden){
      error('此链接需要 Alpaca SIP 美股分时行情。请检查连接和周期，或选择其他情景后运行。');
      $('loading').textContent='尚未运行 SIP 延迟回测';
    }else await run(true);
    if(location.hash==='#alpaca')openAlpaca();
    else if(params.get('view')==='market'&&marketSets.has('market')){
      showTable('market');
      document.querySelector('.panel.data').scrollIntoView({block:'start'});
    }
  }catch(err){
    setBusy(!editor);error(err.message);$('loading').textContent='请刷新页面重试';
  }
}
init();
function initializeDates(onChange) {
  const range = document.querySelector("#dateRange");
  const picker = range.querySelector("#picker");
  const buttons = [...range.querySelectorAll("[data-date]")];
  let sessions = [], selected = { start: "", end: "" };
  let active, available, valid, months, month;
  const two = n => String(n).padStart(2, "0");

  function update() {
    for (const button of buttons) {
      const value = selected[button.dataset.date];
      button.querySelector("span").textContent = value || (source==='ticker'?(button.dataset.date==='start'?'自动匹配':'最新收盘'):'请选择行情');
      button.disabled = !value || sessions.length < 2;
      button.setAttribute("aria-expanded", String(button === active));
      button.classList.toggle("open", button === active);
    }
  }

  function close(restore = false) {
    const previous = active;
    active = null;
    picker.hidden = true;
    picker.replaceChildren();
    update();
    if (restore === true) previous?.focus({ preventScroll: true });
  }

  function set(dates, start, end, preset=false) {
    sessions = dates;
    if (dates.length < 2) selected = preset && /^\d{4}-\d{2}-\d{2}$/.test(start) && /^\d{4}-\d{2}-\d{2}$/.test(end) && start<end ? {start,end} : { start: "", end: "" };
    else {
      const last = dates.includes(end) && (intraday()||end>dates[0]) ? end : dates.at(-1);
      selected = { start: dates.includes(start) && (intraday()?start<=last:start<last) ? start : dates[0], end: last };
    }
    close();
  }

  function choose(day) {
    if (!valid.has(day)) return;
    const key = active.dataset.date;
    const changed = selected[key] !== day;
    selected[key] = day;
    close(true);
    if (changed) onChange();
  }

  function button(parent, text, className, action) {
    const node = document.createElement("button");
    node.type = "button";
    node.className = className;
    node.textContent = text;
    node.addEventListener("click", action);
    parent.append(node);
    return node;
  }

  function paint(focus) {
    const current = selected[active.dataset.date];
    const year = month.slice(0, 4);
    const index = months.indexOf(month);
    picker.innerHTML = '<div class="row"></div><div class="month-grid"></div><div class="picker-bottom"></div>';
    const [header, grid, bottom] = picker.children;
    function arrow(offset, label) {
      const dest = months[index + offset];
      const node = button(header, "", "icon-btn", () => {
        month = dest;
        paint(offset === -1 ? ".row button:first-child" : ".row button:last-child");
      });
      node.disabled = !dest;
      node.setAttribute("aria-label", label);
      node.innerHTML = '<svg class="ico" viewBox="0 0 24 24" aria-hidden="true"><path d="' +
        (offset < 0 ? "M15 5l-7 7 7 7" : "M9 5l7 7-7 7") + '"/></svg>';
    }
    function select(values, value, unit, change) {
      const node = document.createElement("select");
      node.setAttribute("aria-label", unit === "年" ? "年份" : "月份");
      for (const v of values) node.add(new Option(Number(v) + unit, v));
      node.value = value;
      node.addEventListener("change", () => change(node.value));
      header.append(node);
    }
    arrow(-1, "上个月");
    select(new Set(months.map(m => m.slice(0, 4))), year, "年", y => {
      const choices = months.filter(m => m.startsWith(y));
      month = choices.find(m => m.slice(5) >= month.slice(5)) || choices.at(-1);
      paint('select[aria-label="年份"]');
    });
    select(months.filter(m => m.startsWith(year)).map(m => m.slice(5)), month.slice(5), "月", m => {
      month = year + "-" + m;
      paint('select[aria-label="月份"]');
    });
    arrow(1, "下个月");

    for (const weekday of "一二三四五六日") {
      const node = document.createElement("span");
      node.textContent = weekday;
      grid.append(node);
    }
    const first = new Date(month + "-01T00:00:00Z");
    const mondayOffset = (first.getUTCDay() + 6) % 7;
    first.setUTCMonth(first.getUTCMonth() + 1, 0);
    for (let i = 0; i < mondayOffset; i++) grid.append(document.createElement("span"));
    for (let d = 1; d <= first.getUTCDate(); d++) {
      const date = month + "-" + two(d);
      const node = button(grid, d, date === current ? "chosen" : "", () => choose(date));
      node.disabled = !valid.has(date);
      node.dataset.day = date;
      node.setAttribute("aria-label", date);
      node.setAttribute("aria-pressed", String(date === current));
    }
    const start = active.dataset.date === "start";
    const edge = start ? sessions[0] : sessions.at(-1);
    const shortcut = button(bottom, start ? "首个交易日" : "最后交易日", "link accent", () => choose(edge));
    shortcut.title = edge;
    button(bottom, "取消", "link quiet", () => close(true));
    if (focus) {
      const target = picker.querySelector(focus);
      (target && !target.disabled ? target : header.querySelector("select")).focus({ preventScroll: true });
    }
  }

  for (const trigger of buttons) {
    trigger.setAttribute("aria-controls", "picker");
    trigger.addEventListener("click", () => {
      if (active === trigger) return close(true);
      active = trigger;
      const type = active.dataset.date;
      available = sessions.filter(d => type === "start" ?
        (intraday()?d<=selected.end:d<selected.end) : (intraday()?d>=selected.start:d>selected.start));
      valid = new Set(available);
      months = [...new Set(available.map(d => d.slice(0, 7)))];
      month = selected[type].slice(0, 7);
      picker.hidden = false;
      picker.setAttribute("aria-label", type === "start" ? "选择起始交易日" : "选择结束交易日");
      update();
      paint(".chosen");
      picker.scrollIntoView({ block: "nearest", inline: "nearest" });
    });
  }
  picker.addEventListener("keydown", event => {
    const date = event.target.dataset.day;
    if (!date) return;
    const delta = { ArrowLeft: -1, ArrowRight: 1 }[event.key];
    if (!delta) return;
    event.preventDefault();
    const day = available[available.indexOf(date) + delta];
    if (!day) return;
    month = day.slice(0, 7);
    paint('[data-day="' + day + '"]');
  });
  document.addEventListener("keydown", event => {
    if (active && event.key === "Escape") {
      event.preventDefault();
      close(true);
    }
  });
  const outside = event => { if (active && !range.contains(event.target)) close(); };
  document.addEventListener("pointerdown", outside);
  document.addEventListener("focusin", outside);
  return { set, get: () => ({ ...selected }), close };
}
