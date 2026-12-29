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
  adx:['ADX 趋势','#405b97','趋势跟踪'],
  stochastic:['随机指标','#965abf','均值回归'],
  cci:['CCI 顺势指标','#c07138','均值回归'],
  mfi:['资金流量 MFI','#4a8e39','量价分析'],
  cmf:['蔡金资金流 CMF','#127798','量价分析']
};
const scenarioNotes = {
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
const fixedWeight=['w50','w75','w90'];
// The library groups related engine rules. Reports keep the exact variant IDs.
const groups={
  w75:{title:'固定仓位',field:'仓位方案',ids:fixedWeight,
    terms:'定仓 50% 定仓 75% 定仓 90% 月调仓 定期调仓',description:'按设定的间隔恢复目标仓位。可选 50%、75%、90% 或自定义比例。'},
  month:{title:'趋势择时',field:'趋势依据',ids:['month','market'],options:['个股','市场基准'],
    terms:'个股趋势 基准趋势 月均线 周期趋势',description:'用个股或市场基准判断趋势。收盘值高于采样均线时持有个股，否则空仓。'},
  vol:{title:'目标波动率',field:'趋势过滤',ids:['vol','trendvol'],options:['关闭','开启'],
    terms:'趋势控波 控制波动率',description:'根据波动率调整仓位。开启趋势过滤后，仅在价格高于趋势均线时持仓。'}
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
  return mixTitle(p)+' · '+p.members.map(m=>memberName(m.rule,m.params)+(m.weight?' × '+m.weight:'')).join(' + ');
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
function describeParams(id,p,minute){
  if(isCombo(id))return mixLine(p)+'。'+p.members.map(m=>describeParams(m.rule,m.params,minute).replace('这条策略始终作为对照。','')).join(' ');
  const bars=p.mode==='bars', each=bars?'每隔 '+p.interval+' 根 K 线':'每个自然月末';
  const period=minute?'周期':'日';
  const trend=bars?'最近 '+p.samples+' 个采样收盘值的均线':p.samples+' 个月的月末均线';
  const volatility='用最近 '+p.vol_window+(bars?' 根 K 线':' 个交易日')+'的收益估算波动率，年化目标 '+p.target+'%，仓位上限 '+p.cap+'%。';
  switch(id){
    case 'supertrend':return '以 '+p.period+' '+period+' ATR 的 '+p.multiplier+' 倍构建跟踪带。收盘上穿上轨时持有，下破下轨时退出。';
    case 'adx':return '在 '+p.period+' '+period+' ADX 不低于 '+p.threshold+' 且正向指标高于负向指标时持有，否则空仓。';
    case 'stochastic':return p.period+' '+period+' %K 从不高于 '+p.buy+' 的区域上穿 '+p.smooth+' 期 %D 时买入，从不低于 '+p.sell+' 的区域下穿时卖出。';
    case 'cci':return '用 '+p.period+' '+period+' 典型价格计算 CCI。不高于 '+p.buy+' 时买入，不低于 '+p.sell+' 时退出。';
    case 'mfi':return '用 '+p.period+' '+period+' 价格和成交量计算 MFI。不高于 '+p.buy+' 时买入，不低于 '+p.sell+' 时退出。';
    case 'cmf':return '以收盘在高低区间的位置和成交量计算 '+p.period+' '+period+' CMF。高于 '+p.threshold+'% 时买入，低于 '+(p.threshold?-p.threshold:0)+'% 时退出。';
    case 'hold':return '用初始资金的 '+p.allocation+'% 买入整股并持续持有，其余资金留作现金。这条策略始终作为对照。';
    case 'w50':case 'w75':case 'w90':return each+'将股票仓位调至 '+p.weight+'%，剩余资产保留为现金。';
    case 'stage':return (bars?'从首根 K 线收盘起，':'从首个月末起，')+each+'释放 1/'+p.steps+' 的本金，共投入 '+p.steps+' 次。未用预算结转。';
    case 'core':return '用 '+p.core_weight+'% 的本金买入持有。其余 '+(100-p.core_weight)+'% '+each+'检查一次，价格高于'+trend+'时持有。';
    case 'month':return each+'检查一次。含息价格高于'+trend+'时持有，否则空仓。';
    case 'market':return each+'检查基准。基准高于'+trend+'时持有个股，使用自有行情时需另附基准 CSV。';
    case 'mom':return each+'检查过去 '+(bars?p.interval*p.steps+' 根 K 线':p.steps+' 个月')+'的含息收益，为正时持有，否则空仓。';
    case 'vol':return each+'检查一次。'+volatility;
    case 'trendvol':return each+'检查一次。高于'+trend+'时，'+volatility+'否则空仓。';
    case 'ma200':return '每根 K 线收盘时，含息价格高于 '+p.period+' '+period+'均线则持有，否则空仓。';
    case 'cross':return p.fast+' '+period+'均线高于 '+p.slow+' '+period+'均线时持有，否则空仓。';
    case 'macd':return p.fast+' 和 '+p.slow+' '+period+'指数均线之差高于其 '+p.signal+' '+period+'信号线时持有，否则空仓。';
    case 'channel':return '收盘价突破此前 '+p.entry+' '+period+'最高收盘价时买入，跌破此前 '+p.exit+' '+period+'最低收盘价时卖出。';
    case 'rsi':return p.period+' '+period+' RSI 不高于 '+p.buy+' 时买入，不低于 '+p.sell+' 时卖出。';
    case 'band':return '价格跌至 '+p.period+' '+period+'均线下方 '+p.multiplier+' 倍标准差时买入，回到均线或以上时卖出。';
    case 'pullback':return '站上 '+p.long+' '+period+'均线且 '+p.rsi_period+' '+period+' RSI 不高于 '+p.buy+' 时买入，回到 '+p.short+' '+period+'均线或跌破长期均线时卖出。';
  }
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
  $('status').lastElementChild.textContent=ok?'本地运行':'连接已断开';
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
  return JSON.stringify([source,source==='ticker'?ticker():null,intraday()?timeframe:'1Day',editor?.selected(selected),cap(),$('scenario').value,dates.get(),selected]);
}
function dirty() {
  error();
  $('changed').hidden=!data || stateKey()===last;
}
function displayRules(){
  if(!editor)return;
  selected=editor.forPeriod(selected,'desk');
  $('ruleCount').textContent=selected.length;
  $('ruleList').innerHTML=selected.map(id=>{
    const ids=editor.variants(id);
    const name=groupName(id), custom=ids.length>1||ids[0]!==id||ids.some(k=>editor.customized(k));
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
function scenarioNote(){
  const desc=scenarioNotes[$('scenario').value];
  $('scenarioNote').textContent=intraday()?desc.replace('次日开盘','下一根 K 线开盘').replace('一个交易日','一根 K 线'):desc;
}
$('scenario').onchange=()=>{
  scenarioNote();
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
  all('[data-tf]').forEach(b=>b.setAttribute('aria-pressed',String(b.dataset.tf===timeframe)));
}
function changePeriod(next){
  if(!Object.hasOwn(timeframes,next)||timeframe===next)return;
  const was=intraday();
  timeframe=next;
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
  $('exchange').textContent=!text?'':({USD:'美股',CNY:'A 股',HKD:'港股'})[unit];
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
  if(ticker()!==liveCode&&years===null){years=intraday()?60:3;customRange=null;}
  inputCurrency();usePeriod();dirty();
}
$('ticker').oninput=tickerChanged;
$('ticker').onfocus=()=>$('ticker').select();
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
  $('scenario').onchange(); prices=imported=rangeInFile=null;
  $('fileLabel').textContent='选择或拖入行情 CSV';
  if(benchmark)clearBench();
  timeframe='1Day';years=3;customRange=null;$('ticker').value='AAPL';
  setSource('ticker');displayRules();notify('已重置回测设置，保留策略参数');
};

function library(open) {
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
    draft=[...selected];category='';$('search').value='';drawCards();
  }
  window.scrollTo(0,0);
}
function drawCards() {
  const categories=['','我的组合',...new Set(catalog.map(id=>rules[id][2]))];
  $('categories').innerHTML=categories.map(cat=>`<button data-cat="${cat}" class="${category===cat?'on':''}">${cat||'全部策略'}</button>`).join('');
  const q=$('search').value.toLowerCase().trim();
  $('cards').innerHTML=availableRules().filter(id=>{
    const g=groups[id];
    const aliases=g?.ids.flatMap(k=>[k,rules[k][0],label(k,true)])||[];
    const terms=[id,rules[id][0],label(id,true),g?.title,g?.terms,...aliases];
    if(isCombo(id))terms.push(mixLine(editor.get(id)));
    return (!category||category===rules[id][2])&&terms.join(' ').toLowerCase().includes(q);
  }).map(id=>{
    const g=groups[id], title=g?.title||label(id,true);
    if(isCombo(id)){
      const p=editor.get(id);
      return `<article class="recipe-card">
        <button class="choice" data-key="${id}" aria-pressed="${draft.includes(id)}">
          <span class="row">${dot(id)}<span class="rule-name">${title}</span><small>组合</small><span class="tick">${icon('check')}</span></span>
          <span class="desc">${mixLine(p)}</span>
        </button>
        <div class="recipe-tools"><button class="link accent" data-change="${id}">${icon('sliders')}编辑组合</button>
        <button class="link" data-delete="${id}" aria-label="删除组合${title}">删除</button></div></article>`;
    }
    return `<button class="choice" data-key="${id}" aria-pressed="${draft.includes(id)}" ${id==='hold'?'aria-disabled="true"':''}>
      <span class="row">${dot(editor.variants(id)[0])}${title}<small>${rules[id][2]}</small><span class="tick">${icon(id==='hold'?'lock':'check')}</span></span>
      <span class="desc">${g?.description||describe(id,true)}</span></button>`;
  }).join('')||(category==='我的组合'&&!q?'<p class="empty-library">当前周期还没有组合。点击「新建组合」，把多条策略合成一套买卖信号。</p>':'<p class="note">未找到匹配的策略，请试试其他名称或代码。</p>');
  updateCount();
}
function updateCount(){
  $('selectedNum').textContent=draft.length;
  const count=availableRules().length;
  $('allRules').textContent=draft.length===count?'仅保留基准':'全选 '+count+' 条';
  $('libraryContext').textContent=timeframes[editor.period()]+' · '+catalog.length+' 组策略 · 多选可分别对比，新建组合可合并信号';
}
$('search').oninput=drawCards;
$('categories').onclick=e=>{const b=e.target.closest('button');if(b){category=b.dataset.cat;drawCards();}};
$('cards').onclick=e=>{
  const action=e.target.closest('[data-change],[data-delete]');
  if(action)return action.dataset.change?editor.compose(action.dataset.change):editor.removeCombo(action.dataset.delete);
  const el=e.target.closest('[data-key]');if(!el)return;
  const id=el.dataset.key;if(id==='hold')return;
  draft=draft.includes(id)?draft.filter(k=>k!==id):[...draft,id];
  el.setAttribute('aria-pressed',String(draft.includes(id)));updateCount();
};
$('allRules').onclick=()=>{draft=draft.length===availableRules().length?['hold']:[...catalog,...editor.combos()]; drawCards();};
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

function drawChart() {
  if(!data)return;
  const series=Object.entries(data.curves).filter(([id])=>!hidden.has(id)).map(([id,values])=>({
    id, label:label(id), color:rules[id][1], values
  }));
  dispose?.();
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
  if(table==='summary')return summaryCols;
  const fills=resultIntraday()?minuteFills:fillCols;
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
  if(['ret','cagr','dd'].includes(k))return pct(x);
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
  if(['ret','cagr','dd'].includes(k))cls=v>0?'positive':v<0?'negative':'';
  if(k==='side')cls=v==='买入'?'positive':'negative';
  return `<td class="${cls}">${text}</td>`;
}
function drawTable(){
  if(!data)return;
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
  if(paged){
    const pages=Math.ceil(list.length/perPage);
    $('pager').innerHTML=`<span>共 ${fmt.format(list.length)} 笔成交</span><div><button class="icon-btn" data-step="-1" aria-label="上一页" ${page===0?'disabled':''}>${icon('left')}</button>${page+1} / ${pages}<button class="icon-btn" data-step="1" aria-label="下一页" ${page+1>=pages?'disabled':''}>${icon('right')}</button></div>`;
  }
}
$('pager').onclick=e=>{
  const b=e.target.closest('[data-step]');if(!b||b.disabled)return;
  page+=Number(b.dataset.step);drawTable();
};
$('dataTable').onclick=e=>{
  const b=e.target.closest('[data-sort]'); if(!b)return;
  desc=sortKey===b.dataset.sort?!desc:true;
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
  const columns=cols(), rows=rowData();
  const header=columns.map(([k,v])=>v+(['terminal_base','price','fee','net'].includes(k)?' ('+resultUnit()+')':''));
  const lines=rows.map(r=>columns.map(([k])=>{
    if(k==='rule')return label(r[k])+' ('+r[k]+')';
    if(r[k]==null)return '';
    if(['ret','cagr','dd'].includes(k))return (100*r[k]).toFixed(4)+'%';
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
      '期末目标 '+Number((item.target*100).toFixed(2))+'%';
    return `<details><summary>${dot(id)}<b>${p.name}</b> · ${mixTitle(p)}<span>${status}</span></summary>
      <div>${parts.map(s=>'<span>'+s+'</span>').join('')}</div>
      <p>${item.first_ready?'首次就绪于 '+item.first_ready+'。':'尚未全部就绪。'}以上为期末信号目标，实际仓位以成交为准。</p></details>`;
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
  $('subline').innerHTML=`<span>${m.start===m.end?m.start:m.start+' 至 '+m.end}</span><span>${fmt.format(m.session_count||data.dates.length)} 个交易日</span>${nBars}<span class="initial">初始资金 ${resultMark()}${fmt.format(m.initial_base)}</span>${note}`;
  hidden.clear();
  $('legend').innerHTML=keys.map(id=>`<button data-series="${id}" aria-pressed="true" title="显示或隐藏${label(id)}">${dot(id)}${label(id)}</button>`).join('');
  $('fillFilter').innerHTML='<option value="">全部策略</option>'+keys.map(id=>`<option value="${id}">${label(id)}</option>`).join('');
  $('export').disabled=false;
  const files=[['report.zip','全部回测文件','ZIP'],['daily.csv',minute?'逐根 K 线账本':'每日账本','CSV'],['fills.csv','原始成交记录','CSV'],['cycles.csv','持仓周期明细','CSV'],['summary.json','汇总与参数','JSON']];
  if(minute)files.splice(1,0,['bars.csv','K 线行情与预热数据','CSV']);
  if(reports.length)files.splice(1,0,['decisions.csv','组合决策与成员仓位','CSV']);
  if(minute&&hasMarket(m.strategy_params,'bars')&&m.benchmark)files.splice(2,0,['benchmark.csv','同周期基准序列','CSV']);
  $('exportMenu').innerHTML=files.map(([file,text,type],i)=>`<a href="/download/${data.id}/${file}" download>${icon(i===0?'download':'file')}${text}<span>${type}</span></a>`).join('');
  $('changed').hidden=true;
  drawChart();showTable('summary');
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
    const result=await request('run',{capital,rules:active,scenario:$('scenario').value,...args,strategy_params});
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
    if(online)refreshAlpaca();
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
  if(action==='connect'){
    body.key_id=$('alpacaId').value.trim();
    body.secret=$('alpacaSecret').value.trim();
    body.remember=$('alpacaRemember').checked;
  }
  const controls=all('#alpacaPanel button,#alpacaPanel input');
  controls.forEach(el=>el.disabled=true);
  alpacaNotice(action==='disconnect'?'正在断开连接…':'正在验证历史日线和公司行动接口…');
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
  if(action==='test'){alpacaNotice('日线和公司行动接口验证通过。');return;}
  closeAlpaca();
  notify(action==='disconnect'?'已断开 Alpaca，恢复原行情源':'Alpaca '+profile.feed.toUpperCase()+' 已连接');
  if(!working&&!editor?.watch&&source==='ticker'&&$('exchange').textContent==='美股'&&ticker())await run(true);
}
$('alpacaForm').onsubmit=e=>{e.preventDefault();changeAlpaca('connect');};
$('alpacaTest').onclick=()=>changeAlpaca('test');
$('alpacaForget').onclick=()=>changeAlpaca('disconnect');
window.addEventListener('hashchange',()=>{if(location.hash==='#alpaca'&&!working)openAlpaca();
  else if(location.hash==='#monitor'&&watchUI&&!editor.watch&&!working)watchUI.open();});
async function init(){
  setBusy(true);
  try{
    const [info,sample]=await Promise.all([request('health'),request('validate',{prices:null}),refreshAlpaca()]);
    $('version').textContent='Single Stock Lab  v'+info.version;
    if(!info.mac_keychain){
      $('alpacaRemember').defaultChecked=$('alpacaRemember').checked=false;
      $('alpacaRemember').closest('label').hidden=true;
    }
    sampleDates=sample.dates;
    const params=new URLSearchParams(location.search);
    const startTicker=params.get('ticker')?.trim().toUpperCase();
    if(startTicker&&/^[A-Z0-9][A-Z0-9.-]{0,14}$/.test(startTicker))$('ticker').value=startTicker;
    if(Object.hasOwn(timeframes,params.get('timeframe'))){
      timeframe=params.get('timeframe');
      if(intraday())years=['0','5','20','60'].includes(params.get('days'))?Number(params.get('days')):60;
    }
    const requested=params.get('rules');
    const comboColors=['#006c67','#774cce','#bb426f','#ac721b'];
    info.combination.ids.forEach((id,i)=>{rules[id]=['策略组合 '+(i+1),comboColors[i],'我的组合'];});
    if(requested==='all')selected=[...catalog];
    else if(requested){
      const ids=requested.split(',');
      if(ids.every(id=>Object.hasOwn(rules,id)))selected=[...new Set(['hold',...ids.map(family)])];
    }
    editor=new StrategyEditor(info,params);
    setSource('ticker');
    watchUI=new WatchBoard();
    setBusy(false);
    if(location.hash==='#monitor')watchUI.open();
    else await run(true);
    if(location.hash==='#alpaca')openAlpaca();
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
      button.disabled = !value;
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

  function set(dates, start, end) {
    sessions = dates;
    if (dates.length < 2) selected = { start: "", end: "" };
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
