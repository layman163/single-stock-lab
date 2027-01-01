"use strict";
const $=id=>document.getElementById(id);
const el=(tag,content,cls)=>{
  const node=document.createElement(tag);
  if(content!==undefined)node.textContent=content;
  if(cls)node.className=cls;
  return node;
};
const dims={return:"收益",risk:"风险",robustness:"稳健性",holdout:"留出",stress:"压力",reliability:"可靠性"};
const scenarios={base:"基础费率",cost:"高手续费",lag:"延迟一天"};
let types={native:[],opensource:[],saved:[]}, selected=new Map(), activeType="all", report=null, running=false, timer=null, catalog=null;
const key=r=>r.engine+":"+r.id;
const pct=n=>n==null?"—":(n*100).toFixed(1)+"%";
const pp=n=>n==null?"—":(n>0?"+":"")+(n*100).toFixed(1)+" pp";
const num=n=>n==null?"—":n.toFixed(2);
const sign=n=>n==null?"":n>0?"eval-positive":n<0?"eval-negative":"";
const stored=id=>{try{return JSON.parse(localStorage.getItem("single-stock-lab:params:v1:1Day:"+id));}catch{return null;}};
async function api(body){
  const response=await fetch("/api/evaluation",{method:"POST",headers:{"Content-Type":"application/json","X-StockLab-Evaluation":"1"},body:JSON.stringify(body)});
  const data=await response.json();
  if(!response.ok)throw Error(data.error||"评判服务不可用。");
  return data;
}
function error(message){
  $("errorBox").textContent=message||"";
  $("errorBox").hidden=!message;
}
function sourceChanged(){
  const demo=$("dataSource").value==="demo";
  $("stockSection").hidden=demo;
  estimate();
}
function setDates(start,split,end){
  $("startDate").value=start;$("splitDate").value=split;$("endDate").value=end;estimate();
}
function symbols(){
  if($("dataSource").value==="demo")return ["DEMO"];
  return [...new Set([...document.querySelectorAll("#stockList input:checked")].map(x=>x.value)
    .concat($("extraSymbols").value.split(/[\s,，;；]+/).filter(Boolean).map(x=>x.toUpperCase())))];
}
function periodCount(){
  let count=3;
  if(!$("rolling").checked)return count;
  const first=$("startDate").value,last=$("endDate").value;
  if(!first||!last)return count;
  for(let i=0;i<20;i++){
    const y=Number(first.slice(0,4))+i+2, target=new Date(first+"T00:00:00Z");
    target.setUTCFullYear(y);if(first.endsWith("-02-29")&&target.getUTCMonth()===2)target.setUTCDate(0);
    target.setUTCDate(target.getUTCDate()-1);
    if(target.toISOString().slice(0,10)>last)break;
    count++;
  }
  return count;
}
function estimate(){
  const count=symbols().length, windows=periodCount();
  const n=[...selected.values()].filter(x=>x.engine==="native").length, p=selected.size-n;
  const native=count*windows*n*3, python=count*(windows*2+1)*p;
  $("selectedCount").textContent=selected.size+" 条已选择";
  const problems=[];
  if(!count||count>10)problems.push("请选择 1–10 只股票");
  if(!selected.size||selected.size>200)problems.push("请选择 1–200 条策略，大批量请使用策略管理");
  if(native>12000||python>20000)problems.push("超过批次上限，请减少策略或关闭滚动窗口");
  const dateValid=$("startDate").value<$("splitDate").value&&$("splitDate").value<$("endDate").value;
  if(!dateValid)problems.push("日期顺序无效");
  $("estimate").textContent=count+" 只股票 × "+windows+" 个窗口；"+native+" 个原生、"+python+" 次 Python 执行（含前缀检查）"+(problems.length?"。"+problems.join("；"):python>240?"。大型 Python 批次可能运行数小时；可随时停止或离开此页，服务仍会继续。":"。");
  $("startEvaluation").disabled=running||!catalog||problems.length>0;
}
function visible(){
  const query=$("strategySearch").value.trim().toLowerCase();
  const items=activeType==="all"?Object.values(types).flat().sort((a,b)=>a.title.localeCompare(b.title,"zh-CN")):types[activeType];
  return items.filter(r=>[r.title,r.id,r.framework].join(" ").toLowerCase().includes(query));
}
function drawStrategies(){
  const list=$("strategyList");list.replaceChildren();
  const rows=visible();
  if(!rows.length){list.append(el("p",activeType==="saved"?"尚无已保存的 Python 策略。":"没有匹配策略。","eval-note"));return;}
  for(const row of rows){
    const box=el("label",undefined,"strategy-option"), check=el("input");
    check.type="checkbox";check.checked=selected.has(key(row));check.disabled=running||(row.isolated&&!catalog.studio);
    check.addEventListener("change",()=>{if(check.checked)selected.set(key(row),row);else selected.delete(key(row));estimate();});
    const label=el("span",row.title);
    if(row.framework)label.append(el("small",row.framework+(row.status==="no_trades"?" · 合成样本无成交":"")));
    else if(row.params)label.append(el("small","已保存组合"));
    box.append(check,label);list.append(box);
  }
}
function populate(data){
  catalog=data;
  for(const stock of data.stocks){
    const label=el("label",undefined,"stock-option"), input=el("input");
    input.type="checkbox";input.checked=true;input.value=stock.symbol;input.addEventListener("change",estimate);
    const name=el("span");name.append(el("strong",stock.symbol),el("span",stock.name));label.title=stock.characteristic;
    label.append(input,name);$("stockList").append(label);
  }
  types.native=data.native.map(row=>({...row,title:stored(row.id)?.name||row.title}));
  for(let i=1;i<=4;i++){
    const id="combo"+i,params=stored(id);
    if(params?.members)types.native.push({engine:"native",id,title:params.name,params});
  }
  types.opensource=data.opensource;
  try{
    const library=JSON.parse(localStorage.getItem("stocklab.studio.v1")||"[]");
    types.saved=library.filter(row=>row.kind==="strategy"&&row.versions?.[0]?.entry).map(row=>{
      const v=row.versions[0];
      return {isolated:true,engine:"studio",id:"saved:"+row.id,title:row.name,code:v.code,entry:v.entry,params:v.params||{},frozen:v.frozen,framework:"本地保存版本 "+v.version};
    });
  }catch{/* Browser storage may be unavailable. */}
  if(new URLSearchParams(location.search).get("source")==="opensource"){
    activeType="opensource";
    document.querySelectorAll("[data-type]").forEach(b=>b.setAttribute("aria-pressed",String(b.dataset.type===activeType)));
  }
  if(!data.studio)$("progressDetail").textContent="当前环境无 Python 隔离执行器，仅原生策略可运行。";
  drawStrategies();estimate();
}
function busy(value){
  running=value;$("evaluationInputs").disabled=value;$("cancelEvaluation").disabled=!value;
  drawStrategies();estimate();
}
async function makePlan(){
  const strategies=[...selected.values()].map(row=>{
    if(row.engine==="studio"&&row.id.startsWith("saved:"))return {...row};
    if(row.engine==="native"){
      const params=($("savedParams").checked?stored(row.id):null)||row.params;
      return {engine:row.engine,id:row.id,...(params?{params}:{})};
    }
    return {engine:row.engine,id:row.id};
  });
  const saved=strategies.filter(r=>r.engine==="studio"&&r.id.startsWith("saved:"));
  if(saved.length){
    const library=JSON.parse(localStorage.getItem("stocklab.studio.v1")||"[]");
    for(const row of saved){
      const names=await StockLabDependencies.inspect(row.code);
      row.modules=StockLabDependencies.resolve(names,library,row.frozen).modules;
      delete row.frozen;
    }
  }
  return {action:"start",source:$("dataSource").value,symbols:symbols(),start:$("startDate").value,split:$("splitDate").value,
    end:$("endDate").value,rolling:$("rolling").checked,capital:Number($("capital").value),stake:Number($("stake").value),strategies};
}
async function refreshHistory(){
  try{
    const data=await api({action:"history"});
    $("historySelect").replaceChildren(new Option("选择已保存的报告",""));
    for(const entry of data.reports)$("historySelect").append(new Option(entry.label,entry.id));
  }catch(e){error(e.message);}
}
async function poll(){
  clearTimeout(timer);
  try{
    const state=await api({action:"status"});
    if(state.status==="running"){
      busy(true);$("progressBar").hidden=false;$("progressBar").max=state.total||1;$("progressBar").value=state.done||0;
      $("progressText").textContent="正在评判 "+(state.done||0)+" / "+(state.total||"计算中");
      $("progressDetail").textContent=(state.current||[]).join(" / ");
      timer=setTimeout(poll,1200);
    }else{
      busy(false);
      if(state.status==="complete"||state.status==="cancelled"){
        $("progressText").textContent=state.status==="complete"?"评判已完成":"已停止（部分结果不排名）";
        $("progressBar").hidden=false;$("progressBar").max=state.total||1;$("progressBar").value=state.done||0;
        $("progressDetail").textContent=state.done+" / "+state.total+" 个情景已处理。";
        render(state.report);refreshHistory();
      }else if(state.status==="failed"){error(state.error);$("progressText").textContent="评判未完成";$("progressBar").hidden=true;}
    }
  }catch(e){error(e.message);busy(false);$("progressText").textContent="连接中断，可刷新页面恢复任务状态。";}
}
const scoreView=window.stockLabScoreView($("engineFilter"),$("scoreHeading"));
function render(data){
  report=data;$("exportReport").disabled=false;
  $("diagExport").replaceChildren();window.stockLabDiagnostics($("diagExport"),data,data.rows,true);
  $("reportMeta").hidden=false;
  const p=data.plan, providers=Object.entries(data.provenance).map(([s,r])=>s+"："+r.provider).join("；");
  $("reportMeta").textContent=(p.source==="demo"?"合成演示（非真实行情） · ":"真实日线 · ")+p.symbols.length+" 只股票 · "+p.start+" 至 "+p.end+" · 留出自 "+p.split+" · "+providers;
  if(data.methodology?.version)$("reportMeta").textContent+=" · 评分 v"+data.methodology.version;
  $("scorePanel").hidden=false;$("matrixPanel").hidden=false;$("windowFilter").replaceChildren();
  for(const [id,title,start,end] of p.periods)$("windowFilter").append(new Option(title+" · "+start+" – "+end,id));
  const legacy=!data.methodology?.scored_scenarios;
  scoreView.update(data.summaries,legacy);
  if(legacy)$("reportMeta").textContent+=" · 历史成绩仅按原引擎查看";
  renderScores();renderMatrix();
}
function td(row,value,cls){row.append(el("td",value,cls));}
function renderScores(){
  if(!report)return;
  const rows=report.summaries.filter(scoreView.matches), body=$("scoreTable").tBodies[0];
  body.replaceChildren();$("dimensionsLegend").replaceChildren();
  const places=scoreView.places(rows);
  const legacy=!report.methodology?.scored_scenarios;
  let rank=0;
  for(const s of rows){
    const tr=el("tr"), title=el("td",s.title);
    const status=s.eligible?(legacy?"第 "+(++rank)+" 名":places.get(s)||"探索性评分"):
      report.cancelled?"不排名 · 任务已停止":
      s.not_run?"不排名 · "+s.not_run+" 项未运行":
      s.invalid_baselines?"不排名 · "+s.invalid_baselines+" 项基准无效":
      s.errors?"不排名 · "+s.errors+" 项失败":
      s.insolvent?"不排名 · 权益非正":
      s.prefix_failures?"不排名 · 前缀检查异常":"不排名 · 样本/成交不足";
    title.append(el("small",(s.basis||s.engine)+" · "+status));if(s.prefix_checks)title.append(el("small","前缀一致 "+(s.prefix_checks-s.prefix_failures)+"/"+s.prefix_checks));tr.append(title);
    td(tr,num(s.score),"eval-score");td(tr,pp(s.median_excess),sign(s.median_excess));td(tr,pp(s.worst_excess),sign(s.worst_excess));
    td(tr,pct(s.median_dd));td(tr,pct(s.win_rate));td(tr,pp(s.holdout_excess),sign(s.holdout_excess));td(tr,pp(s.rolling_excess),sign(s.rolling_excess));td(tr,pp(s.cost_delta),sign(s.cost_delta));td(tr,pp(s.delay_delta),sign(s.delay_delta));
    const sample=s.reliability_sample;
    if(sample){
      const coverage=el("td",(sample.completed-sample.no_fill)+"/"+sample.completed+" 分段有成交");
      coverage.append(el("small","基础拒单 "+sample.rejected+" 笔"));
      tr.append(coverage);
    }else td(tr,(s.base_completed-s.no_fill)+"/"+s.base_completed+" 基础有成交");
    body.append(tr);
    if(s.dimensions){
      const line=el("div",undefined,"dim-line");line.append(el("strong",s.title));
      for(const [id,name] of Object.entries(dims))line.append(el("span",name+" "+num(s.dimensions[id])+" · "+report.weights[id]+"%","dim-chip"));
      $("dimensionsLegend").append(line);
    }
  }
  if(!rows.length){const tr=el("tr"),cell=el("td","此引擎没有评判结果。");cell.colSpan=11;tr.append(cell);body.append(tr);}
}
function renderMatrix(){
  if(!report)return;
  const data=report.summaries.filter(scoreView.matches), table=$("matrixTable");
  const head=el("tr");head.append(el("th","股票"));
  for(const s of data)head.append(el("th",s.title));
  table.tHead.replaceChildren(head);table.tBodies[0].replaceChildren();
  const window=$("windowFilter").value;
  $("cellDetail").replaceChildren();
  for(const symbol of report.plan.symbols){
    const tr=el("tr");td(tr,symbol);
    for(const s of data){
      const rows=report.rows.filter(r=>r.symbol===symbol&&r.id===s.id&&r.engine===s.engine&&r.window===window);
      const base=rows.find(r=>r.scenario==="base"), cell=el("td"), val=base?.status==="ok"?base.excess:null;
      const b=el("button",base?.status==="ok"?pp(val):base?"失败":"未运行","matrix-cell "+(val==null?"matrix-flat":val>0?"matrix-up":val<0?"matrix-down":"matrix-flat"));
      b.type="button";b.disabled=!rows.length;b.addEventListener("click",()=>details(symbol,s.title,rows));cell.append(b);tr.append(cell);
    }
    table.tBodies[0].append(tr);
  }
}
function details(symbol,title,rows){
  const detail=$("cellDetail");detail.replaceChildren(el("h3",symbol+" · "+title+" · "+rows[0].window_title));
  const table=el("table"),head=el("tr");for(const name of ["情景","收益","基准","超额","回撤","Sharpe","下行波动","换手","成交 / 拒单"])head.append(el("th",name));
  table.append(head);
  for(const row of rows){
    const tr=el("tr");td(tr,scenarios[row.scenario]||row.scenario);
    if(row.status!=="ok"){const c=el("td",row.error);c.colSpan=8;tr.append(c);}
    else{
      td(tr,pct(row.metrics.ret));td(tr,pct(row.baseline.ret));td(tr,pp(row.excess),sign(row.excess));td(tr,pct(row.metrics.dd));td(tr,num(row.metrics.sharpe));td(tr,pct(row.metrics.downside));td(tr,num(row.metrics.turnover));td(tr,row.metrics.fills+" / "+row.metrics.rejected);
    }
    table.append(tr);
  }
  const scroller=el("div",undefined,"eval-scroll");scroller.append(table);detail.append(scroller);
  window.stockLabDiagnostics(detail,report,rows);
  const audit=rows.find(r=>r.metrics?.prefix_audit);if(audit)detail.append(el("p","截断前缀检查："+({consistent:"一致",mismatch:"不一致",error:"检查失败"}[audit.metrics.prefix_audit]),"eval-note"));
  const valid=rows.find(r=>r.actual_start);if(valid)detail.append(el("p","实际区间："+valid.actual_start+" 至 "+valid.actual_end+"，"+valid.sessions+" 个交易日。","eval-note"));
}
$("evaluationForm").addEventListener("submit",async e=>{
  e.preventDefault();error("");busy(true);$("progressText").textContent="正在提交评判任务…";
  try{await api(await makePlan());poll();}catch(e){busy(false);error(e.message);$("progressText").textContent="未能启动评判";}
});
$("cancelEvaluation").addEventListener("click",async()=>{try{await api({action:"cancel"});$("progressDetail").textContent="正在等当前情景结束后停止…";}catch(e){error(e.message);}});
$("dataSource").addEventListener("change",()=>{
  if($("dataSource").value==="demo")setDates("2021-01-04","2023-01-01","2024-12-31");
  else setDates("2018-01-02","2022-01-01","2023-12-29");
  sourceChanged();
});
$("referenceDates").addEventListener("click",()=>setDates("2018-01-02","2022-01-01","2023-12-29"));
$("allStocks").addEventListener("click",()=>{const boxes=[...document.querySelectorAll("#stockList input")], state=!boxes.every(x=>x.checked);boxes.forEach(x=>x.checked=state);estimate();});
for(const id of ["extraSymbols","startDate","splitDate","endDate","rolling"])$(id).addEventListener("input",estimate);
for(const b of document.querySelectorAll(".eval-picker-tabs button"))b.addEventListener("click",()=>{
  activeType=b.dataset.type;document.querySelectorAll(".eval-picker-tabs button").forEach(x=>x.setAttribute("aria-pressed",String(x===b)));drawStrategies();
});
$("strategySearch").addEventListener("input",drawStrategies);
$("selectVisible").addEventListener("click",()=>{
  for(const r of visible())if(!r.isolated||catalog.studio)selected.set(key(r),r);
  drawStrategies();estimate();
});
$("clearStrategies").addEventListener("click",()=>{selected.clear();drawStrategies();estimate();});
$("engineFilter").addEventListener("change",()=>{renderScores();renderMatrix();});
$("windowFilter").addEventListener("change",renderMatrix);
$("exportReport").addEventListener("click",()=>{
  if(!report)return;
  const url=URL.createObjectURL(new Blob([JSON.stringify(report,null,2)],{type:"application/json"}));
  const a=el("a");a.href=url;a.download="strategy-evaluation-"+report.plan.start+"-"+report.plan.end+".json";a.click();setTimeout(()=>URL.revokeObjectURL(url),3000);
});
$("loadHistory").addEventListener("click",async()=>{
  const id=$("historySelect").value;if(!id)return;
  try{const data=await api({action:"load",id});render(data.report);error("");}catch(e){error(e.message);}
});
(async()=>{try{populate(await api({action:"catalog"}));await refreshHistory();await poll();}catch(e){error(e.message);}})();
