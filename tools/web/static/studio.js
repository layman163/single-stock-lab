'use strict';

const $=id=>document.getElementById(id);
const icons={
  plus:'M12 5v14M5 12h14',x:'M6 6l12 12M18 6 6 18',save:'M4 3h13l4 4v14H3V3zM7 3v6h9V3M7 21v-8h10v8',
  layers:'m12 3 10 5-10 5L2 8zM2 12l10 5 10-5M2 16l10 5 10-5',code:'m7 7-5 5 5 5m10-10 5 5-5 5M14 4l-4 16',
  chart:'M3 3v18h18M6 15l5-5 4 3 6-8',play:'M7 4v16l13-8z',
  book:'M12 6Q6 3 2 5v14q4-2 10 1 6-3 10-1V5q-4-2-10 1v14',
  copy:'M9 9h12v12H9zM5 15H3V3h12v2',paste:'M8 6H4v15h16V6h-4M8 3h8v5H8zM8 12h8m-8 4h6',
  expand:'M4 9V4h5m6 0h5v5m0 6v5h-5m-6 0H4v-5',sliders:'M3 7h3m5 0h10M3 17h10m5 0h3M11 7a2.5 2.5 0 1 1-5 0 2.5 2.5 0 1 1 5 0M18 17a2.5 2.5 0 1 1-5 0 2.5 2.5 0 1 1 5 0',
  grid:'M3 3h7v7H3zM14 3h7v7h-7zM3 14h7v7H3zM14 14h7v7h-7z',
  scale:'M3 20h18M5 17v-4m5 4V9m5 8V5m5 12V2',shield:'m12 3 8 3v6q0 6-8 10-8-4-8-10V6zM8 12l3 3 5-6',
  wave:'M2 12h5l3-9 4 18 3-9h5',download:'M12 3v12m-5-5 5 5 5-5M4 16v5h16v-5'
};
function icon(name) {
  const ns='http://www.w3.org/2000/svg';
  const svg=document.createElementNS(ns,'svg'),path=document.createElementNS(ns,'path');
  svg.setAttribute('viewBox','0 0 24 24');svg.setAttribute('aria-hidden','true');svg.classList.add('i');
  path.setAttribute('d',icons[name]);svg.append(path);return svg;
}
for(const node of document.querySelectorAll('[data-i]')) node.replaceWith(icon(node.dataset.i));
function el(tag,text,cls=''){
  const node=document.createElement(tag);node.className=cls;
  if(text!=null)node.textContent=text;
  return node;
}
function button(label,action,cls='button'){
  const b=el('button',label,cls);b.type='button';b.onclick=action;return b;
}
let timer;
function toast(message){
  $('toast').textContent=message;$('toast').hidden=false;clearTimeout(timer);
  timer=setTimeout(()=>$('toast').hidden=true,3200);
}
function dialog(title){
  $('modalTitle').textContent=title;$('body').replaceChildren();
  if(!$('modal').open)$('modal').showModal();
  return $('body');
}
$('dismiss').onclick=()=>$('modal').close();
$('modal').onclick=e=>{if(e.target===$('modal'))$('modal').close();};

const samples=[
  ['双均线交叉','chart','cross',`import backtrader as bt


class MovingAverageCross(bt.Strategy):
    """快线上穿时建仓，下穿时平仓。"""
    params = dict(fast=10, slow=30, weight=0.90)

    def __init__(self):
        price = self.data.close
        fast = bt.ind.SMA(price, period=self.p.fast)
        slow = bt.ind.SMA(price, period=self.p.slow)
        self.cross = bt.ind.CrossOver(fast, slow)

    def next(self):
        if not self.position and self.cross > 0:
            self.order_target_percent(target=self.p.weight)
        elif self.position and self.cross < 0:
            self.close()
`],
  ['RSI 分批建仓','scale','rsi',`import backtrader as bt
from stocklab.btkit import target


class RsiSteps(bt.Strategy):
    params = dict(period=14, lower=32, upper=66, step=0.25)

    def __init__(self):
        self.rsi = bt.ind.RSI_Safe(period=self.p.period)

    def next(self):
        if self.rsi[0] < self.p.lower:
            weight = self.position.size * self.data.close[0]
            weight /= self.broker.getvalue()
            if weight < 0.90:
                target(self, min(0.90, weight + self.p.step))
        elif self.position and self.rsi[0] > self.p.upper:
            self.close()
`],
  ['海龟突破','wave','breakout',`import backtrader as bt


class TurtleBreakout(bt.Strategy):
    params = dict(entry=20, exit=10, risk=0.01, max_units=4)

    def __init__(self):
        self.top = bt.ind.Highest(self.data.high(-1), period=self.p.entry)
        self.floor = bt.ind.Lowest(self.data.low(-1), period=self.p.exit)
        self.atr = bt.ind.ATR(period=20)
        self.units = 0
        self.last_price = 0

    def notify_order(self, order):
        if order.status == order.Completed:
            if order.isbuy():
                self.units += 1
                self.last_price = order.executed.price
            else:
                self.units = 0

    def next(self):
        price, vol = self.data.close[0], self.atr[0]
        if vol <= 0:
            return
        if self.position and price < max(self.floor[0], self.last_price - 2 * vol):
            self.close()
            return
        entry = not self.position and price > self.top[0]
        add = self.position and price >= self.last_price + vol / 2
        if (entry or add) and self.units < self.p.max_units:
            size = min(self.broker.getvalue() * self.p.risk / vol,
                       self.broker.getcash() * 0.94 / price)
            if size >= 1:
                self.buy(size=int(size))
`],
  ['均值回归网格','grid','grid',`import backtrader as bt
from stocklab.btkit import target


class MeanGrid(bt.Strategy):
    # 以均线为中轴，按折价幅度分档调整仓位
    params = dict(period=30, spacing=0.025, levels=5)

    def __init__(self):
        self.mid = bt.ind.SMA(period=self.p.period)
        self.level = 0

    def next(self):
        discount = 1 - self.data.close[0] / self.mid[0]
        step = int(discount / self.p.spacing)
        level = max(0, min(self.p.levels, step))
        if level != self.level:
            target(self, 0.90 * level / self.p.levels)
            self.level = level
`],
  ['趋势与移动止损','shield','risk',`import backtrader as bt
from stocklab.btkit import RiskExit, Trend, target


class ProtectedTrend(bt.Strategy):
    params = dict(fast=12, slow=26, loss=0.08,
                  profit=0.20, trail=0.06)

    def __init__(self):
        self.trend = Trend(fast=self.p.fast, slow=self.p.slow)
        self.risk = RiskExit(self.p.loss, self.p.profit, self.p.trail)

    def next(self):
        exit_now = self.risk.triggered(self)
        if self.position and (exit_now or self.trend[0] < 0):
            self.close()
        elif not self.position and self.trend[0] > 0:
            target(self, 0.90)
`],
  ['自定义指标示例','code','indicator',`import backtrader as bt


class Bias(bt.Indicator):
    """收盘价相对均线的偏离比例。"""
    lines = ('value',)
    params = dict(period=20)

    def __init__(self):
        mean = bt.ind.SMA(self.data.close, period=self.p.period)
        self.lines.value = self.data.close / mean - 1


# 可将上面的 Bias 单独保存为指标，在其他策略中导入。
class BiasRevert(bt.Strategy):
    params = dict(period=20, low=-0.06, high=0.03)

    def __init__(self):
        self.bias = Bias(self.data, period=self.p.period)

    def next(self):
        if not self.position and self.bias[0] < self.p.low:
            self.order_target_percent(target=0.80)
        elif self.position and self.bias[0] > self.p.high:
            self.close()
`]
];


const words=['bt.Strategy','bt.Indicator','bt.ind.SMA','bt.ind.EMA','bt.ind.CrossOver','bt.ind.MACD',
  'bt.ind.RSI_Safe','bt.ind.ATR','bt.ind.Highest','bt.ind.Lowest','bt.ind.BollingerBands',
  'self.data.close[0]','self.data.open[0]','self.data.high[0]','self.data.low[0]','self.data.volume[0]',
  'self.position.size','self.position.price','self.buy()','self.sell()','self.close()','self.p.',
  'self.broker.getvalue()','self.broker.getcash()','self.order_target_percent(target=0.9)',
  "LabSignal(self.data, rule='cross', fast=20, slow=60)",'from stocklab.btkit import LabSignal',
  'from stocklab.btkit import Trend, RiskExit, target','import backtrader as bt','import talib'];
function hint(cm){
  const pos=cm.getCursor(),part=cm.getLine(pos.line).slice(0,pos.ch).match(/[\w.]*$/)[0];
  return {list:words.filter(w=>w.startsWith(part)),from:CodeMirror.Pos(pos.line,pos.ch-part.length),to:pos};
}
const cm=CodeMirror.fromTextArea($('sourceCode'),{
  mode:'python',theme:'lab',lineNumbers:true,indentUnit:4,tabSize:4,indentWithTabs:false,
  ariaLabel:'Python 策略源码',extraKeys:{
    'Ctrl-Space':c=>c.showHint({hint,completeSingle:false}),
    'Tab':c=>c.somethingSelected()?c.indentSelection('add'):c.replaceSelection('    '),
    'Shift-Tab':c=>c.indentSelection('subtract')
  }
});
cm.on('cursorActivity',()=>{const p=cm.getCursor();$('cursor').textContent='行 '+(p.line+1)+'，列 '+(p.ch+1);});
let active='',dirty=false,info=null,inspection=0,debounce,loading=false,pending=null,bad=null;
let years=3,lastRun=null,pinned=null,view='return',chart=null,page=0,busy=false;
const query=new URLSearchParams(location.search);
const storage='stocklab.studio.v1';
let library=[],frozenDependencies=null;
try{
  const stored=JSON.parse(localStorage.getItem(storage)||'[]');
  if(Array.isArray(stored))library=stored;
}catch{toast('当前浏览器无法读取策略库。');}
function storeLibrary(items){
  try{localStorage.setItem(storage,JSON.stringify(items));library=items;return true;}
  catch{toast('浏览器存储空间不足，未保存。请复制代码备份。');return false;}
}
function markDirty(){
  if(loading)return;
  dirty=true;$('unsaved').hidden=false;
  if(lastRun)$('context').textContent='设置已更新，以下为上一次回测 · '+lastRun.label;
}
function confirmChange(){
  return !dirty||confirm('当前代码或参数尚未保存，确定要替换吗？');
}
function loadCode(code,key,name,version=null,modified=false){
  $('ossRisk').hidden=true;
  $('ossRisk').textContent='';
  frozenDependencies=version?.frozen||null;
  loading=true;active=key;pending=version;info=null;
  cm.setValue(code);cm.clearHistory();cm.setCursor(0,0);
  $('file').textContent=name+'.py';dirty=modified;$('unsaved').hidden=!dirty;
  if(lastRun)$('context').textContent='以下为上一次回测 · '+lastRun.label;
  $('error').hidden=true;loading=false;drawShelf();clearTimeout(debounce);
  inspect();
}
const setupFields=['source','ticker','cash','fee','stake','start','end'];
function captureSetup(){
  return {years,...Object.fromEntries(setupFields.map(id=>[id,$(id).value]))};
}
function loadVersion(item,revision,restoreSetup=false){
  if(!confirmChange())return;
  $('modal').close();
  const setup=revision.setup;
  if(restoreSetup&&setup&&['ticker','csv','demo'].includes(setup.source)){
    for(const id of setupFields)if(typeof setup[id]==='string')$(id).value=setup[id];
    selectSource();selectRange(setup.years);
    if(setup.source==='csv')toast('此版本使用 CSV 行情，请重新选择文件。');
  }
  loadCode(revision.code,item.id,item.name,revision);
}
// Build examples only from the server's rule list and validated numeric values.
// Local names and user-supplied source never become part of this template.
let workbench=null;
const fragment=new URLSearchParams(location.hash.slice(1));
function signalTemplate(rule,useLink=false){
  if(!workbench||!Object.hasOwn(workbench.studio_signals,rule))return null;
  const schema=workbench.strategy_schema[rule],title=workbench.studio_signals[rule];
  let saved=null;
  try{
    const link=useLink&&fragment.get('settings');
    saved=JSON.parse(link||localStorage.getItem('single-stock-lab:params:v1:1Day:'+rule)||'null');
  }catch{}
  const fields=Object.entries(schema);
  const ordered=workbench.parameter_order[rule];
  const useSaved=saved&&fields.every(([k,s])=>{
    const n=saved[k];
    return Number.isFinite(n)&&n>=s.min&&n<=s.max&&Math.abs(n/s.step-Math.round(n/s.step))<1e-7;
  })&&(!ordered||saved[ordered[0]]<saved[ordered[1]]);
  const values=fields.map(([k,s])=>[k,useSaved?saved[k]:s.default]);
  const names=values.map(([k])=>k);
  const className=rule[0].toUpperCase()+rule.slice(1)+'Signal';
  const useTA=useLink&&query.get('indicators')==='talib'&&['cross','ma200','macd','channel','rsi','band','pullback'].includes(rule);
  const options="rule='"+rule+"'"+(useTA?", indicators='talib'":'');
  const params=values.map(([k,v])=>k+'='+(schema[k].step<1&&Number.isInteger(v)?v.toFixed(1):v)).join(', ');
  const call=names.map(k=>k+'=self.p.'+k).join(',\n            ');
  const snippet="from stocklab.btkit import LabSignal\n\n# 在 __init__ 中\nself."+rule+" = LabSignal(\n    self.data, "+options+",\n    "+params+"\n)";
  const code=[
    'import backtrader as bt',
    'from stocklab.btkit import LabSignal, target',
    '',
    '',
    'class '+className+'(bt.Strategy):',
    '    """'+title+' · 收盘判断，下一根开盘成交。"""',
    '    params = dict('+params+', weight=0.90)',
    '',
    '    def __init__(self):',
    '        self.state = LabSignal(',
    '            self.data, '+options+',',
    '            '+call,
    '        )',
    '',
    '    def next(self):',
    '        if self.state[0] > 0 and not self.position:',
    '            target(self, self.p.weight)',
    '        elif self.state[0] < 0 and self.position:',
    '            self.close()',''
  ].join('\n');
  return {code,snippet,title,useSaved};
}
function loadSignal(rule,linked=false){
  const template=signalTemplate(rule,linked);
  if(!template)return false;
  if(!confirmChange())return true;
  $('modal').close();
  loadCode(template.code,'workbench:'+rule,rule);
  toast(template.title+' · 已加载'+(template.useSaved?'工作台日线参数':'默认参数'));
  return true;
}
function openSignals(){
  const body=dialog('引用工作台信号');
  const select=el('select'),label=el('label','技术规则'),desc=el('p'),example=el('pre');
  select.id='signalRule';
  const names=workbench.studio_signals;
  for(const key of Object.keys(workbench.strategy_schema)){
    if(Object.hasOwn(names,key))select.add(new Option(names[key]+' · '+key,key));
  }
  if(active.startsWith('workbench:'))select.value=active.slice(10);
  label.append(select);
  select.onchange=()=>{
    const {snippet,useSaved}=signalTemplate(select.value);
    desc.textContent=(useSaved?'使用已保存的日线参数。':'使用默认日线参数。')+
      '在 next 中读取 self.'+select.value+'[0]。1 表示买入，−1 表示退出，0 表示保持原仓位。';
    example.textContent=snippet;
  };select.onchange();
  const actions=el('div',null,'row signal-actions');
  actions.append(button('复制引用代码',async()=>{
    try{await navigator.clipboard.writeText(example.textContent);toast('已复制导入语句和初始化代码。');}
    catch{
      const range=document.createRange();range.selectNodeContents(example);
      const sel=window.getSelection();sel.removeAllRanges();sel.addRange(range);
      toast('请按 Ctrl / ⌘ + C 复制。');
    }
  }),button('生成可回测策略',()=>loadSignal(select.value),'primary'));
  body.append(label,desc,example,el('p','生成策略会替换编辑器中的代码。你可以继续修改仓位和交易条件。','small'),actions);
}
function pastedCode(text){
  text=text.replace(/^\uFEFF/,'').replace(/\r\n?/g,'\n');
  const fence=text.match(/^\s*\x60{3}(?:python|py)?[ \t]*\n([\s\S]*?)\n[ \t]*\x60{3}\s*$/i);
  return fence&&!fence[1].includes('\x60\x60\x60')?fence[1]:text;
}
cm.on('beforeChange',(editor,change)=>{
  if(change.origin!=='paste'||change.from.line||change.from.ch||
     editor.indexFromPos(change.to)!==editor.getValue().length)return;
  const raw=change.text.join('\n'),clean=pastedCode(raw);
  if(raw!==clean)change.update(change.from,change.to,clean.split('\n'));
});


function openHelp(){
  const b=dialog('策略编辑器使用指南');
  for(const [title,msg] of [
    ['1　粘贴 Python 策略','接受单个 Backtrader 策略类，或含有指标和策略的完整文件。识别后选择要运行的策略类。示例使用日线，参数周期按交易日计算。'],
    ['2　调整参数','自动识别 params 中的数值、字符串、布尔和简单列表。列表用 JSON 填写。策略自行指定下单数量时，“默认股数”不生效。'],
    ['3　运行与对比','Ctrl / ⌘ + Enter 运行。选择“固定对比”，更改策略或参数再运行，可对比同一行情、费率和资金下的结果。价格按区间内拆股折算，不计现金分红、滑点、交收和各市场整手限制。买入持有按第二根开盘尽量买入整股。'],
    ['引用工作台信号','在「指标与风控」选择「工作台信号」。你可以复制引用语句，也可以直接生成带有日线参数的策略。仅复用信号算法，预热区间、分红、资金和成交按编辑器规则处理。'],
    ['复用指标','将 bt.Indicator 子类或独立函数保存为指标。打开另一策略，在我的库点“引用”插入导入语句，再在代码中调用。运行使用浏览器当前保存的最新版指标。'],
    ['运行限制','只加载允许的依赖、定义与常量，忽略原脚本的下载、主程序和绘图。支持 Backtrader、NumPy、pandas、TA-Lib。关闭预加载，初始化时请勿读取第一根价格。遇到 IS_BACKTEST 开关时自动使用当前历史行情。'],
    ['保存与快捷键','Ctrl / ⌘ + S 保存，Ctrl + 空格补全。每个名称保留最近 10 版代码和策略参数，只保存在本浏览器。请勿粘贴密钥或未审阅的代码。']
  ])b.append(el('h3',title),el('p',msg));
}
$('docs').onclick=openHelp;
function reference(){
  const b=dialog('指标与风控接口');
  b.append(el('p','这些组件可在策略中直接导入。所有风控条件均按收盘判断，下一根开盘执行市价单。'));
  for(const [desc,code] of [
    ['Backtrader 指标 · 在 __init__ 中声明','self.rsi = bt.ind.RSI_Safe(period=14)\nself.atr = bt.ind.ATR(period=20)\nself.mean = bt.ind.SMA(period=30)'],
    ['TA-Lib 指标适配器','self.ema = bt.talib.EMA(self.data.close, timeperiod=20)'],
    ['趋势指标 · 快慢指数均线差','from stocklab.btkit import Trend\n# 在 __init__ 中\nself.trend = Trend(fast=12, slow=26)'],
    ['目标仓位 · 可分批增减仓','from stocklab.btkit import target\n# 在 next 中\ntarget(self, 0.50)'],
    ['止损、止盈和跟踪止损 · 0 表示关闭','from stocklab.btkit import RiskExit\n# 在 __init__ 中\nself.exit = RiskExit(loss=0.08, profit=0.2, trail=0.06)\n# 在每根 next 中调用\nif self.exit.triggered(self):\n    self.close()']
  ])b.append(el('h3',desc),el('pre',code));
}
function item(label,i,fn,on=false){
  const b=button('',fn,'item'+(on?' active':''));
  b.append(icon(i),el('span',label));return b;
}
let ossCatalog=null;
const researchNotes=new Set(['SysStrat','QuantApp','StratPy','Falsify','TGTBT','WRG','Monagan','HuyQuant','Voleti','Xiao','XiaoResearch','XiaoDaily','Ozsoy','QSP','QuantiHack','Saraid','HackDaily','Rohith','Gowda','Finlib','OrchDaily','FinlibDaily','StocksX','StocksXDaily','StocksXRules','QuantSim','StocksXSignal','MingCe','LiangDaily','LabTargets','Ludoon','LabGuards','LudoonCalendar','LabFlow','GordeWeights','BLLResearch','TrendLab','CrazyAlgo','WCClassic','WCSignals','BTWeb','TradeBotDaily','Duckling','TradeBotResearch', 'NexusDaily', 'AcademyDaily', 'HimDaily','Dolinska', 'Emmadi', 'RavenDaily', 'LiuDaily','TradeLab','QuantVol', 'NiftyCash','QRDaily','StockDaily','SwingOffline','StocksXRecords', 'LiangDailyRecords', 'LudoonRecords','LiangTargets', 'LudoonSignals','StocksXClasses','StocksXMore', 'ViprasolTargets','XiaoSignals','MingCeFinal','OzsoyFinal','QSPFinal','ViprasolTargetsFinal']);
const ossUsable=r=>r.status==='validated'||r.status==='no_trades';
async function ossData(){
  if(ossCatalog)return ossCatalog;
  const r=await fetch('/opensource-strategies.json?v=oss-shards-1',{redirect:'error'});
  if(!r.ok)throw Error('开源目录读取失败。');
  const data=await r.json();
  if(data.schema!==1||!Array.isArray(data.entries))throw Error('开源目录格式不正确。');
  return ossCatalog=data;
}
function loadOss(row){
  if(!ossUsable(row)||typeof row.code!=='string')return toast('该示例尚不兼容当前编辑器。');
  if(!confirmChange())return;
  $('modal').close();
  loadCode(row.code,'opensource:'+row.id,row.entry,{entry:row.entry,params:row.params||{}});
  if(researchNotes.has(row.framework)){
    $('ossRisk').textContent=window.stockLabLedgerNote(row);
    $('ossRisk').hidden=false;
  }
  toast(row.title+' · '+(row.status==='validated'?'隔离验证通过':'合成样本无成交'));
}
function importOss(data){
  const current=new Set(library.map(x=>x.id));
  const records=[];
  for(const row of data.entries){
    if(!ossUsable(row)||typeof row.code!=='string')continue;
    const name='OSS '+row.title.slice(0,32)+' ['+row.id.slice(0,6)+']';
    const id='strategy:'+name;
    if(current.has(id))continue;
    current.add(id);
    records.push({name,kind:'strategy',id,versions:[{version:1,date:Date.now(),sourceUrl:row.sourceUrl,code:row.code,entry:row.entry,params:row.params||{},setup:captureSetup()}]});
  }
  if(!records.length)return toast('已导入全部可运行策略，不重复覆盖。');
  if(!confirm('导入 '+records.length+' 个开源策略到我的库？现有策略不被覆盖。'))return;
  if(storeLibrary([...records,...library])){drawShelf();toast('已导入 '+records.length+' 个策略。');$('modal').close();}
}
async function openOss(){
  const b=dialog('开源策略目录');
  b.append(el('p','正在读取目录…'));
  try{
    const data=await ossData();
    if(!$('modal').open||$('modalTitle').textContent!=='开源策略目录')return;
    b.replaceChildren();
    const n=data.summary;
    b.append(el('p',n.total+' 条来源记录 · '+data.rules.total+' 组可运行规则（按代码及已核对同源信号去重，含 '+data.rules.noTrades+' 组无成交） · '+n.excluded+' 条未兼容。各条保留原许可证和出处。'));
    const search=el('input');search.placeholder='搜索名称、策略类、出处、兼容性';search.setAttribute('aria-label','搜索开源策略');
    const actions=el('div',null,'row');actions.append(button('批量导入可运行策略',()=>importOss(data),'primary'));
    const results=el('div');
    const render=()=>{
      results.replaceChildren();const q=search.value.toLowerCase().trim();
      for(const row of data.entries.filter(x=>[x.title,x.path,x.entry,x.framework,x.reason].join(' ').toLowerCase().includes(q)).sort((a,b)=>Number(ossUsable(b))-Number(ossUsable(a)))){
        const line=el('div',null,'dialog-item');
        line.append(el('strong',row.title),el('p',row.framework+' · '+row.reason,'small'));
        if(researchNotes.has(row.framework))line.append(el('p',window.stockLabLedgerNote(row),'oss-risk'));
        const links=el('div',null,'row');
        if(ossUsable(row))links.append(button('打开策略',()=>loadOss(row)));
        if(/^https:\/\/github\.com\/(?:mementum\/backtrader|freqtrade\/freqtrade-strategies|QuantConnect\/Lean|davidzr\/freqtrade-strategies|jesse-ai\/example-strategies|gbeced\/pyalgotrade|je-suis-tm\/quant-trading|jasgin\/backtrader-backtests|codfish-zz\/cn-trader|fasiondog\/hikyuu|theonetrade\/pynecore-strategies|vnpy\/vnpy_ctastrategy|ta4j\/ta4j|fmzquant\/strategies|trading-developer\/tradingview-pine-scripts|askmike\/gekko|braverock\/quantstrat|charliedream1\/ai_quant_trade|bbeale\/py-trade-signal|namuan\/trading-utils|crypto49er\/Gekko-Strategies|faryhuo\/backtrader|wshobson\/maverick-mcp|Solano96\/AI-Strategies-StockMarket|Essa-Shakeel\/quant-100|MiniBtMaster\/minibt|yeonholee50\/ampyfin|KingOfNight\/solo-quant|IvanVenkov712\/Hypothiq|leejh3224\/bitrush|primitvd\/financial_benchmarking_simulation_strategies|WasabiWang\/dsl-quant-trading-hybrid|jerdaw\/finbot|krunlp\/AlgoT|QU3B1M\/python-backtesting|ohmura39\/BackTrader|ran803\/MACD_EMA-analysis-easy-|xiaxiaxiamagic\/msb|anson940315\/naive-trading-strategy-backtester|samrendra-singh\/Cross-PlatformBacktestingApplication|Debashis7307\/adaptive-regime-trader|texmaxcode\/OptionsLab|cpucorecore\/backtrader|iamnamja\/MrTrader|Just0sAnd1s\/Algo-Trader-mvp|samLeung24\/alpaca-market-data-terminal|localghosters\/StockForge|Softpandaa\/technical-analysis-backtest|constverum\/Quantdom|EternaHybridExchange\/tradingview-strategies|carlosrtarque-arch\/spy-volatility-targeting|scaso01\/quant-tools|SoulDancer27\/sysstrat|xozai\/quant_app|quantbirrd\/stratpy|bredy00\/falsify|ijmh2\/too-good-to-be-true-backtester|wrgdevs\/algorithmic-trading-backtester|bmonagan\/backtester|giahuygiahuy271105-create\/Quant_Trading|voletivinay532-cell\/stock-trend-lab|Saraid10\/Comprehensive-Stock-Backtester|LolStar123\/markets-backtesting|RohithDevarshetty\/devtools|harshith8gowda\/algorithmic-trading-system|vc-tr\/finlib|arnavryie\/orch-trading|iiooiioo888\/StocksX_V0|HarleyHu01\/QuantSim|ClayDong\/MingCe|244196806qq\/quant-research-platform|mangalvinayak13-vin\/Backtest-lab|4realinsane300\/quant-backtest-strategies|aryangorde8\/quantlab|adibhos\/technical-rules-replication|trustdan\/TrendLab|CrazyAlgo\/technical-analysis-strategies|whchien\/ai-trader|JavaLuSir\/backtrader_web|breeze101792\/TradeBot|ZKLOCK\/duckling|nexus4812\/backtrader-sandbox|10-academy-w-9\/crypto-trading-backtesting|akshayhim\/Algorithmic-Trading-Backtester|adolinska\/Stock-market-analysis|vamshikrishna-1234\/Algorithmic_Trading_Vamshi_Krishna|Stoymirov\/Raven_internship_task_2025|ytliu74\/Strategy_Optimizer|gistrec\/trade-lab|shreyescodes\/vol-regime-backtester|Sujal6308\/nifty-algo-reality-check|0xh0551\/Quant_research|yudabitrends\/stock-daily|zdh2292390\/swing-agent|Viprasol-Tech\/backtesting-python|riversxiao\/portforlio_construction)\/blob\/[a-f0-9]{40}\//.test(row.sourceUrl) || row.sourceUrl === "https://github.com/KevyQuant/RsiMacdLongTerm/blob/5a0c537424069116cfc6d1d2f1a37b35296dc53f259837ce5a2c43ba03c2cbf9/Backtest/BackTestKrakenRsiMacdSource.py"){
          const source=el('a','原始源码 ↗');source.href=row.sourceUrl;source.target='_blank';source.rel='noopener noreferrer';links.append(source);
        }
        line.append(links);results.append(line);
      }
      if(!results.children.length)results.append(el('p','未找到匹配策略。'));
    };
    search.oninput=render;b.append(actions,search,results);render();
  }catch(e){b.replaceChildren(el('p','无法读取目录，请刷新后重试。'));}
}
function drawShelf(){
  $('samples').replaceChildren();$('helpers').replaceChildren();$('saved').replaceChildren();
  for(const [title,i,key,code] of samples){
    $(key==='indicator'?'helpers':'samples').append(item(title,i,()=>{
      if(confirmChange())loadCode(code,key,key);
    },active===key));
  }
  $('samples').append(item('开源策略库','book',openOss,active.startsWith('opensource:')));
  if(workbench&&Object.keys(workbench.studio_signals).length){
    $('helpers').append(item('工作台信号','layers',openSignals,active.startsWith('workbench:')));
  }
  $('helpers').append(item('常用接口','book',reference));
  for(const saved of library){
    const row=el('div',null,'saved-item'+(active===saved.id?' active':''));
    const b=button('',()=>loadVersion(saved,saved.versions[0]),'');
    b.append(icon(saved.kind==='indicator'?'wave':'code'),el('span',saved.name));row.append(b);
    if(saved.kind==='indicator')row.append(button('引用',()=>{
      const stmt='from stocklab.custom import '+saved.name;
      if(cm.getValue().includes(stmt))return toast('已引用 '+saved.name);
      const after=cm.getValue().split('\n').reduce((n,l,i)=>l.startsWith('from __future__')?i+1:n,0);
      cm.replaceRange(stmt+'\n',CodeMirror.Pos(after,0));cm.focus();
      toast('已导入 '+saved.name+'，可在策略中调用。');
    },'ref'));
    $('saved').append(row);
  }
}
$('manage').onclick=()=>{
  const b=dialog('管理我的库');
  b.append(el('p','每个名称保留最近 10 个版本，数据仅存于本浏览器。'));
  if(!library.length)b.append(el('p','暂无保存的策略或指标。打开示例，点击“保存到我的库”即可添加。'));
  for(const saved of library){
    const line=el('div',null,'dialog-item');
    line.append(el('strong',(saved.kind==='indicator'?'指标 · ':'策略 · ')+saved.name));
    const row=el('div',null,'row'),v=el('select');
    v.setAttribute('aria-label',saved.name+' 版本');
    saved.versions.forEach((r,i)=>v.add(new Option('v'+r.version+' · '+new Date(r.date).toLocaleString(),i)));
    row.append(v,button('打开',()=>loadVersion(saved,saved.versions[v.selectedIndex])),
      button('删除',()=>{
        if(!confirm('确定删除 '+saved.name+' 的全部版本吗？'))return;
        if(storeLibrary(library.filter(x=>x.id!==saved.id))){
          if(active===saved.id){active='';markDirty();}
          drawShelf();$('manage').click();
        }
      },'subtle'));
    line.append(row);b.append(line);
  }
};
function save(){
  if(!info)return toast('请先完成代码识别。');
  const b=dialog('保存到我的库'),form=el('form'),mode=el('select'),name=el('input'),key=el('select');
  if(info.classes.length)mode.add(new Option('策略','strategy'));
  const helpers=[...info.indicators,...info.functions];
  if(helpers.length)mode.add(new Option('自定义指标','indicator'));
  helpers.forEach(k=>key.add(new Option(k,k)));
  const kindLabel=el('label','保存类型'),nameLabel=el('label','策略名称'),keyLabel=el('label','指标或函数名称');
  kindLabel.append(mode);nameLabel.append(name);keyLabel.append(key);
  const previous=library.find(x=>x.id===active);
  name.maxLength=48;name.value=previous?.name||$('entry').value;
  if(previous?.kind==='indicator'&&helpers.includes(previous.name)){mode.value='indicator';key.value=previous.name;}
  mode.onchange=()=>{
    nameLabel.hidden=mode.value==='indicator';keyLabel.hidden=!nameLabel.hidden;
    name.required=!nameLabel.hidden;
  };mode.onchange();
  const submit=el('button','保存版本','primary');
  const problem=el('p','','down');
  form.append(kindLabel,nameLabel,keyLabel,el('p','同名保存会新建版本。策略同时保存回测设置，CSV 文件需重新选择。仅保存在当前浏览器，请勿存入密钥。','small'),problem,submit);
  form.onsubmit=e=>{
    e.preventDefault();
    const tag=mode.value==='strategy'?name.value.trim():key.value;
    if(!tag){problem.textContent='请填写名称。';return;}
    if(mode.value==='indicator'&&info.custom.length){problem.textContent='请将依赖的指标定义放进同一文件后保存。';return;}
    const id=mode.value+':'+tag;
    const old=library.find(v=>v.id===id)?.versions||[];
    let params;
    try{
      if(Array.from($('parameters').querySelectorAll('input')).some(el=>!el.checkValidity()))
        throw new Error('请先填写有效的策略参数。');
      params=inputValues();
    }catch(err){problem.textContent=err.message;return;}
    const r={version:(old[0]?.version||0)+1,date:Date.now(),code:cm.getValue(),entry:$('entry').value,params};
    if(mode.value==='strategy'){
      r.setup=captureSetup();
      try{r.frozen=StockLabDependencies.resolve(info.custom,library,frozenDependencies);}
      catch(err){problem.textContent=err.message;return;}
    }
    if(!storeLibrary([{name:tag,kind:mode.value,id,versions:[r,...old].slice(0,10)},...library.filter(k=>k.id!==id)])){
      problem.textContent='保存失败，请检查存储空间。';return;
    }
    frozenDependencies=r.frozen||null;active=id;dirty=false;$('unsaved').hidden=true;$('file').textContent=tag+'.py';
    $('modal').close();drawShelf();toast('已保存 '+tag+' · v'+r.version);
  };
  b.append(form);if(name.required)name.select();
}
$('save').onclick=save;
$('new').onclick=()=>{if(confirmChange()){loadCode('','','strategy');cm.focus();}};
$('copy').onclick=async()=>{
  try{await navigator.clipboard.writeText(cm.getValue());toast('代码已复制');}
  catch{cm.focus();cm.execCommand('selectAll');toast('已选中，请按 Ctrl / ⌘ + C 复制。');}
};
$('paste').onclick=async()=>{
  if(!confirmChange())return;
  try{
    const code=await navigator.clipboard.readText();
    if(!code.trim())return toast('剪贴板没有代码。');
    loadCode(pastedCode(code),'','strategy',null,true);
  }catch{
    cm.focus();cm.execCommand('selectAll');toast('在编辑器内按 Ctrl / ⌘ + V 粘贴。');
  }
};
function expand(){
  const on=document.querySelector('.code').classList.toggle('expanded');
  $('expand').setAttribute('aria-label',on?'收起编辑器':'展开编辑器');
  $('expand').title=on?'收起编辑器':'展开编辑器';cm.refresh();cm.focus();
}
$('expand').onclick=expand;
window.addEventListener('beforeunload',e=>{if(dirty){e.preventDefault();e.returnValue=true;}});


async function post(payload){
  const response=await fetch('/api/studio',{
    method:'POST',redirect:'error',headers:{'Content-Type':'application/json','X-StockLab-Studio':'1'},
    body:JSON.stringify(payload)
  });
  const data=await response.json();
  if(!response.ok||data.error)throw new Error(data.error||'请求失败，请检查服务状态。');
  return data;
}
function statusText(message,invalid=false){
  $('parse').textContent=message;$('parse').classList.toggle('bad',invalid);
}
function highlight(message=''){
  if(bad)cm.removeLineClass(bad,'background','badline');
  const m=message.match(/strategy\.py 第 (\d+) 行/);
  bad=m?cm.addLineClass(Number(m[1])-1,'background','badline'):null;
  if(bad)cm.scrollIntoView({line:Number(m[1])-1,ch:0},80);
}
function updateButtons(){
  $('save').disabled=!info||!(info.classes.length||info.indicators.length||info.functions.length);
  $('run').disabled=busy||!info||!$('entry').value;
  $('run').querySelector('span').textContent=busy?'正在回测…':'运行回测';
}
function inputValues(){
  const values={};
  for(const field of $('parameters').querySelectorAll('[data-key]')){
    const {key,kind}=field.dataset;
    let v=field.value;
    if(kind==='boolean')v=v==='true';
    if(kind==='number')v=field.valueAsNumber;
    if(kind==='list'){
      try{v=JSON.parse(v);if(!Array.isArray(v))throw new Error();}
      catch{throw new Error('参数 '+key+' 需要 JSON 数组，例如 [5, 10, 20]。');}
    }
    values[key]=v;
  }
  return values;
}
function settings(saved={}){
  $('parameters').replaceChildren();
  const choice=info?.classes.find(c=>c.name===$('entry').value);
  if(choice)for(const [key,value] of Object.entries(choice.params)){
    const kind=Array.isArray(value)?'list':typeof value;
    const label=el('label',key);
    const field=el(kind==='boolean'?'select':'input');
    field.dataset.key=key;field.dataset.kind=kind;field.title=key;
    if(kind==='boolean'){
      field.add(new Option('True','true'));field.add(new Option('False','false'));
    }else if(kind==='number'){
      field.type='number';field.step='any';field.required=true;
    }
    const initial=Object.hasOwn(saved,key)?saved[key]:value;
    field.value=kind==='list'?JSON.stringify(initial):String(initial);
    field.oninput=markDirty;
    label.append(field);$('parameters').append(label);
  }
  updateButtons();
}
$('entry').onchange=()=>{settings();markDirty();};
function resetCheck(){
  inspection++;info=null;clearTimeout(debounce);highlight();
  $('entry').replaceChildren();$('parameters').replaceChildren();
  $('error').hidden=true;updateButtons();
}
async function inspect(){
  const code=cm.getValue();
  const previous=$('entry').value;
  resetCheck();
  const ticket=inspection;
  if(!code.trim())return statusText('请粘贴 Backtrader 策略类或指标。');
  statusText('正在识别策略…');
  try{
    const data=await post({action:'inspect',code});
    if(ticket!==inspection)return;
    info=data;
    const preferred=pending?.entry||previous;
    for(const c of info.classes)$('entry').add(new Option(c.name,c.name,false,c.name===preferred));
    settings(pending?.params);pending=null;
    const labels=[];
    if(info.classes.length)labels.push('已识别 '+info.classes.length+' 个策略');
    if(info.indicators.length)labels.push(info.indicators.length+' 个指标');
    if(info.functions.length)labels.push(info.functions.length+' 个函数');
    if(!labels.length)labels.push('未找到 bt.Strategy、bt.Indicator 或函数定义');
    if(info.custom.length)labels.push('引用 '+info.custom.join('、'));
    if(info.skipped.length)labels.push('已跳过依赖 '+info.skipped.join('、'));
    statusText(labels.join(' · '),$('save').disabled||Boolean(info.skipped.length));
  }catch(e){
    if(ticket!==inspection)return;
    statusText(e.message,true);highlight(e.message);
  }
}
cm.on('change',()=>{
  if(loading)return;
  frozenDependencies=null;markDirty();pending=null;resetCheck();statusText('正在等待输入…');debounce=setTimeout(inspect,550);
});
$('inspect').onclick=inspect;
function selectRange(n){
  years=n;
  for(const b of $('range').children)b.setAttribute('aria-pressed',Number(b.dataset.years)===n);
  $('dates').hidden=n!==-1;
  for(const id of ['start','end']){
    $(id).disabled=n!==-1;$(id).required=n===-1;
  }
}
let verifiedFeed='';
function feedLabel(){
  const us=$('source').value==='ticker'&&/^[A-Z][A-Z.-]{0,14}$/i.test($('ticker').value.trim());
  $('feed').textContent=us&&verifiedFeed?'Alpaca '+verifiedFeed+' · 日线':'日线';
  $('feed').title=us&&verifiedFeed?'已验证美股历史日线权限，实际数据来源见回测结果。':'';
}
async function initialize(){
  const signal=query.get('signal');
  const oss=query.get('opensource');
  const saved=fragment.get('saved');
  const record=saved&&library.find(x=>x.id===saved);
  if(record)loadVersion(record,record.versions[0],true);
  else if(oss){
    statusText('正在加载开源策略…');
    try{const data=await ossData();const row=data.entries.find(x=>x.id===oss&&ossUsable(x));if(!row)throw Error();loadOss(row);}
    catch{loadCode('','','strategy');toast('无法载入此开源策略，请从开源策略库重新打开。');}
  }
  else if(saved||query.get('new')==='1'){
    loadCode('','','strategy');
    if(saved)toast('当前浏览器中找不到此策略或指标。');
  }else if(!signal)loadCode(samples[0][3],samples[0][2],samples[0][2]);
  else{$('save').disabled=true;statusText('正在加载工作台参数…');}
  try{
    const response=await fetch('/api/health',{redirect:'error'});
    if(response.ok){
      const data=await response.json();
      verifiedFeed=(data.historical_feed||'').toUpperCase();feedLabel();
      if(data.studio_signals)workbench=data;
    }
  }catch{ /* Actual feed also appears with every completed run. */ }
  if(signal&&!oss&&!dirty&&!inspection&&!loadSignal(signal,true)){
    loadCode('','','strategy');toast('无法载入此信号，请从工作台重新打开。');
  }
  drawShelf();
}
$('ticker').oninput=feedLabel;
function selectSource(){
  feedLabel();
  $('tickerRow').hidden=$('ticker').disabled=$('source').value!=='ticker';
  $('csvRow').hidden=$('csv').disabled=$('source').value!=='csv';
  $('csv').required=!$('csv').disabled;
}
function markSettings(){
  $('error').hidden=true;
  if(lastRun)$('context').textContent='设置已更新，以下为上一次回测 · '+lastRun.label;
}
$('source').onchange=selectSource;
StockLabRepresentative.mount($('representativeStocksButton'),(row,reference)=>{
  if(busy)return;
  $('source').value='ticker';$('ticker').value=row.symbol;selectSource();
  if(reference){selectRange(-1);$('start').value=reference.start;$('end').value=reference.end;}
  markSettings();toast('已选用 '+row.symbol+' '+row.name+'，点击运行回测。');
});
$('config').oninput=markSettings;
for(const b of $('range').children)b.onclick=()=>{selectRange(Number(b.dataset.years));markSettings();};
document.addEventListener('keydown',async e=>{
  if(document.querySelector('dialog[open]')||e.defaultPrevented)return;
  if(e.key==='Escape'&&document.querySelector('.expanded'))expand();
  if(!e.metaKey&&!e.ctrlKey)return;
  const action=e.key.toLowerCase()==='s'?'save':e.key==='Enter'?'run':null;
  if(!action)return;
  e.preventDefault();
  if(!info&&cm.getValue().trim()){
    // A paste can be followed by Ctrl+Enter before the debounce timer fires.
    const check=inspect(),ticket=inspection;
    await check;
    if(ticket!==inspection||!info)return;
  }
  if(!$(action).disabled)$(action).click();
});

async function run(e){
  e.preventDefault();
  if(!info||busy||!$('entry').value)return;
  if(document.querySelector('.expanded'))expand();
  const ticket=inspection;
  const entry=$('entry').value,code=cm.getValue();
  $('error').hidden=true;highlight();
  try{
    const {modules}=StockLabDependencies.resolve(info.custom,library,frozenDependencies);
    const job={action:'run',code,entry,params:inputValues(),modules,
      source:$('source').value,ticker:$('ticker').value.trim().toUpperCase(),years:Math.max(0,years),
      cash:Number($('cash').value),fee:Number($('fee').value),stake:Number($('stake').value)};
    if(years<0){
      job.start=$('start').value;job.end=$('end').value;
      if(job.start>=job.end)throw new Error('结束日期应晚于起始日期。');
    }
    busy=true;$('inputs').disabled=true;updateButtons();
    if(job.source==='csv'){
      const file=$('csv').files[0];
      if(!file||file.size>5*1024*1024)throw new Error('请选择小于等于 5 MiB 的 CSV 文件。');
      job.prices=await file.text();
    }
    const result=await post(job);
    if(ticket!==inspection)return toast('编辑器内容已变更，请重新运行回测。');
    const {rows,symbol,provider,cached}=result;
    const label=[symbol,entry,rows[0][0]+' 至 '+rows.at(-1)[0],rows.length+' 根日线',provider+(cached?'（缓存）':'')].join(' · ');
    const {params,cash,fee,stake}=job;
    lastRun={...result,label,entry,params,cash,fee,stake};
    page=0;render();
    $('results').scrollIntoView({block:'start',behavior:'smooth'});
  }catch(err){
    if(ticket!==inspection)return;
    highlight(err.message);$('error').textContent=err.message;$('error').hidden=false;
  }finally{
    busy=false;$('inputs').disabled=false;updateButtons();
  }
}
$('config').onsubmit=run;


const format=n=>n.toLocaleString('zh-CN',{maximumFractionDigits:2,minimumFractionDigits:2});
const percent=n=>(n>0?'+':'')+format(n)+'%';
const color=n=>n>0?'up':n<0?'down':'';
function drawdown(data,cash){
  let peak=cash;
  return data.map(v=>{peak=Math.max(peak,v);return 100*(v/peak-1);});
}
function compatible(){
  return pinned&&pinned.symbol===lastRun.symbol&&pinned.cash===lastRun.cash&&pinned.fee===lastRun.fee&&
    JSON.stringify(pinned.rows)===JSON.stringify(lastRun.rows);
}
function render(){
  $('empty').hidden=true;$('report').hidden=false;$('exports').hidden=false;
  const {equity,baseline,fills,cash,rejected,cancelled,shortBars,label,currency}=lastRun;
  $('context').textContent=label;
  const net=equity.at(-1),ret=100*(net/cash-1),hold=100*(baseline.at(-1)/cash-1);
  const fees=fills.reduce((sum,row)=>sum+row[3],0);
  const dd=Math.min(...drawdown(equity,cash));
  $('metrics').replaceChildren();
  for(const [label,value,cls] of [
    ['策略收益',percent(ret),color(ret)],['买入持有',percent(hold),color(hold)],
    ['最大回撤',percent(dd),color(dd)],['期末权益 '+currency,format(net)],
    ['总手续费',format(fees)],['成交笔数',fills.length]
  ]){
    const box=el('div',null,'stat');
    box.append(el('span',label),el('strong',value,cls));$('metrics').append(box);
  }
  const notes=[...lastRun.notes];
  if(!fills.length)notes.unshift('本次无成交，请检查信号条件、预热周期和可用资金。');
  if(rejected)notes.push(rejected+' 笔订单被拒绝或资金不足。');
  if(cancelled)notes.push(cancelled+' 笔订单已撤销或过期。');
  if(shortBars)notes.push('有 '+shortBars+' 个交易日持有空头仓位，未模拟融券限制及费用。');
  if(pinned&&pinned!==lastRun){
    if(compatible()){
      const base=100*(pinned.equity.at(-1)/cash-1);
      notes.push('固定对比 '+pinned.entry+' 收益 '+percent(base)+'，当前策略相差 '+format(ret-base)+' 个百分点。');
    }else notes.push('固定结果的行情、资金或费率不一致，本次已隐藏对比曲线。');
  }
  $('warn').textContent=notes.join(' ');$('warn').hidden=!notes.length;
  $('pin').textContent=pinned?'取消固定':'固定对比';
  drawChart();drawTable();
}
function drawChart(){
  if(!lastRun)return;
  if(!chart){
    chart=echarts.init($('chart'));
    new ResizeObserver(()=>chart.resize()).observe($('chart'));
  }
  for(const b of $('views').children)b.setAttribute('aria-pressed',b.dataset.view===view);
  const {rows,cash,equity,baseline,fills}=lastRun;
  const dates=rows.map(r=>r[0]),candles=view==='candles',series=[];
  if(candles){
    series.push({type:'candlestick',name:'日线',data:rows.map(r=>[r[1],r[4],r[3],r[2]]),
      itemStyle:{color:'#0a957e',borderColor:'#0a957e',color0:'#cf6252',borderColor0:'#cf6252'}});
    for(const buy of [true,false])series.push({
      name:buy?'买入':'卖出',type:'scatter',symbol:'triangle',symbolRotate:buy?0:180,symbolSize:12,z:5,
      itemStyle:{color:buy?'#3671dc':'#dc8027',opacity:1,borderColor:'#fff',borderWidth:1},
      data:fills.filter(f=>(f[1]>0)===buy).map(f=>[dates[f[0]],f[2]])
    });
  }else{
    const line=(name,data,color,dashed=false)=>{
      const points=view==='return'?data.map(v=>100*(v/cash-1)):view==='drawdown'?drawdown(data,cash):data;
      series.push({name,type:'line',data:points.map(v=>+v.toFixed(3)),showSymbol:false,
        itemStyle:{color},lineStyle:{width:2,type:dashed?'dashed':'solid'}});
    };
    line('当前策略',equity,'#078779');line('买入持有',baseline,'#778ba7',true);
    if(pinned!==lastRun&&compatible())line('固定策略',pinned.equity,'#d2801f');
  }
  chart.setOption({
    animation:false,grid:{left:10,right:15,bottom:48,top:45,containLabel:true},
    tooltip:{trigger:'axis',renderMode:'richText',confine:true},
    legend:{top:6,textStyle:{color:'#526780'},itemWidth:18,itemHeight:9},
    xAxis:{type:'category',data:dates,boundaryGap:candles,axisLabel:{hideOverlap:true},axisLine:{lineStyle:{color:'#dfe6e8'}}},
    yAxis:{type:'value',scale:true,axisLabel:{formatter:v=>v+(view==='return'||view==='drawdown'?'%':'')},
      splitLine:{lineStyle:{color:'#edf1f5'}}},
    textStyle:{color:'#63758a'},series,
    dataZoom:[{type:'inside',zoomOnMouseWheel:'ctrl'},{type:'slider',height:17,bottom:7,borderColor:'transparent',showDetail:false}]
  },true);
}
for(const b of $('views').children)b.onclick=()=>{view=b.dataset.view;drawChart();};
function drawTable(){
  const {fills,rows}=lastRun;
  const size=12,pages=Math.ceil(fills.length/size);
  $('count').textContent=fills.length;$('pager').hidden=pages<=1;
  $('prev').disabled=!page;$('next').disabled=page+1>=pages;$('page').textContent=(page+1)+' / '+pages;
  $('trades').replaceChildren();
  for(const [i,n,price,fee,order] of fills.slice(page*size,(page+1)*size)){
    const tr=el('tr');
    tr.append(el('td',rows[i][0]),el('td',n>0?'买入':'卖出',color(n)),el('td',Math.abs(n)),
      el('td',format(price)),el('td',format(Math.abs(n)*price)),el('td',format(fee)),el('td',order));
    $('trades').append(tr);
  }
}
$('prev').onclick=()=>{page--;drawTable();};
$('next').onclick=()=>{page++;drawTable();};
$('pin').onclick=()=>{
  pinned=pinned?null:lastRun;render();
  toast(pinned?'已固定本次结果。调整参数或换个策略再运行即可对比。':'已取消固定。');
};
$('export').onclick=()=>{
  const link=el('a');
  const data={...lastRun,fills:lastRun.fills.map(([idx,size,price,fee,type])=>({date:lastRun.rows[idx][0],size,price,fee,type}))};
  link.href=URL.createObjectURL(new Blob([JSON.stringify(data)],{type:'application/json'}));
  link.download='stocklab-backtest.json';link.click();setTimeout(()=>URL.revokeObjectURL(link.href),5000);
};
if(['demo','csv'].includes(query.get('source')))$('source').value=query.get('source');
if(query.get('fee')==='0.25')$('fee').value='0.25';
if(query.get('ticker'))$('ticker').value=query.get('ticker').slice(0,20);
if(Number(query.get('cash'))>0)$('cash').value=query.get('cash');
if(query.has('years')&&[0,1,3,5].includes(Number(query.get('years'))))years=Number(query.get('years'));
if(query.get('start')&&query.get('end')){
  years=-1;$('start').value=query.get('start');$('end').value=query.get('end');
}
selectSource();selectRange(years);initialize();
