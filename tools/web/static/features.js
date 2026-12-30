(() => {
  'use strict';
  const el = name => document.getElementById('feature'+name);
  const dialog = el('Dialog'), selector = el('Source'), ticker = el('Ticker');
  const titles = {
    daily:'日线特征', bars:'原始日线', overnight:'隔夜', extended:'盘前与盘后', sessions:'分时段统计',
    financials:'财报与增长', valuation:'每日估值', quotes:'最优报价', trades:'逐笔成交',
    depth:'多档盘口', peers:'同市场排名', sectors:'行业 ETF 对比', sector_prices:'行业 ETF 复权价',
    relations:'供应链关系', news:'新闻与事件', DGS10:'10 年美债收益率', DEXCHUS:'美元兑人民币',
    VIXCLS:'VIX', CPIAUCSL:'美国 CPI', FEDFUNDS:'联邦基金有效利率', imports:'本地补充数据',
    hk_reports:'港股财务摘要',semantics:'文本语义向量',USREC:'美国衰退月份',cn_book:'沪深五档快照'
  };
  const groups = [
    ['个股日线',['daily','bars','financials','hk_reports','valuation','peers']],
    ['交易时段与盘口',['overnight','extended','sessions','quotes','trades','depth','cn_book']],
    ['事件与关系',['news','semantics','relations']],
    ['市场与宏观',['sectors','sector_prices','VIXCLS','DGS10','DEXCHUS','CPIAUCSL','FEDFUNDS','USREC']]
  ];
  const labels = {
    time_ny:'纽约时间',time_cn:'北京时间',day:'交易日',session:'时段',symbol:'代码',source:'来源',open:'开盘',close:'收盘',low:'最低',high:'最高',
    currency:'货币',volume:'成交量',vwap:'成交量加权均价',trade_count:'成交笔数',bars:'K 线数',first_ny:'首根开始',last_ny:'末根开始',
    available_utc:'可用时间 UTC',fetched_utc:'采集时间 UTC',start_utc:'开始时间 UTC',feature_version:'版本',
    ret_1:'日涨跌',total_ret_1:'含息日收益',momentum_20:'20 日动量',reversal_5:'5 日反转',breakout_20:'20 日突破',
    volume_ratio_20:'20 日量比',volume_z_20:'成交量标准分',volume_state:'量能状态',price_volume_corr_20:'20 日量价相关',
    divergence_5:'5 日背离',volatility_20:'年化波动率',downside_20:'年化下行偏差',ma_20:'20 日均价',volume_change:'成交量变化',
    turnover_vwap:'估算成交额',illiquidity_20:'非流动性估计',range_20:'20 日平均振幅',dividend:'每股股息',split:'拆股倍数',
    disclosed:'披露日',period_end:'报告期末',period_start:'报告期初',income:'累计利润',eps:'每股收益',equity:'股东权益',
    profit_yoy:'利润同比',roe_ttm:'滚动 ROE',roe_ytd:'累计加权 ROE',pe_ttm:'滚动市盈率',eps_ttm:'滚动每股收益',income_ttm:'滚动利润',
    sentiment:'词典情绪分',headline:'标题',event:'事件',topic_vector:'主题向量',published_utc:'发布 UTC',rank_20:'20 日排名',
    relative_20:'相对强度',pool_size:'样本数',corr_60:'60 日相关性',spread_bps:'价差 (bp)',imbalance:'最优档失衡',
    quote_ofi:'报价流失衡',bid:'买一价',ask:'卖一价',bid_size:'买一量',ask_size:'卖一量',value:'观测值',change:'变动',
    change_12m:'同比',series:'序列',return:'时段涨跌',depth_imbalance:'多档失衡',buy_1000_bps:'买入千股冲击 (bp)',
    counterparty:'关联方',role:'关系',degree:'累计关联方数',lsa_vector:'语义向量',price_usd:'成交价',size_shares:'股数',size_unit:'数量单位',form:'表格',
    operating_cash_usd:'经营现金流',revenue_usd:'营业收入',revenue_cny:'营业总收入',months:'累计月数',filing_source:'财报来源'
  };
  for(let i=2;i<=5;i++){
    for(const k of ['bid','ask','bid_size','ask_size'])labels[k+i]=labels[k].replace('一','一二三四五'[i-1]);
  }
  const percent = new Set(['ret_1','total_ret_1','momentum_20','reversal_5','volatility_20','downside_20','volume_change',
    'range_20','profit_yoy','roe_ttm','roe_ytd','relative_20','change_12m','return']);
  const words = {pre:'盘前',post:'盘后',overnight:'隔夜',earnings:'财报',deal:'并购',supply:'供应链',capital:'资本分配',
    product:'产品',risk:'风险',other:'其他',shares:'股',round_lots:'整手'};
  const fmt = n => n.toLocaleString('zh-CN',{maximumFractionDigits:6});
  let state, table='daily', timer, chart, seq=0, view=0;
  const notice = (text,err=false) => {el('Status').textContent=text;el('Status').dataset.error=err;};
  function showError(err){notice(err.message,true);}
  async function call(action,symbol,options={}){
    const res=await fetch('/api/features',{method:'POST',redirect:'error',cache:'no-store',
      headers:{'Content-Type':'application/json','X-StockLab-Features':'1'},
      body:JSON.stringify({action,symbol,...options})});
    if(!res.ok)throw Error((await res.json()).error||'无法读取本地特征库');
    return action==='export'?res.blob():res.json();
  }
  function renderMenu(){
    const menu=el('Menu');menu.replaceChildren();
    for(const [title,items] of groups){
      const h=document.createElement('h3');h.textContent=title;menu.append(h);
      for(const name of items){
        if(name==='hk_reports'&&!state.symbol.startsWith('HK')&&!state.tables[name])continue;
        const cn=/^(SH|SZ)\d{6}$/.test(state.symbol),hk=/^HK\d{5}$/.test(state.symbol);
        if(name==='cn_book'&&!cn)continue;
        if((cn||hk)&&['overnight','extended','sessions','quotes','trades','depth'].includes(name))continue;
        if(hk&&['financials','valuation'].includes(name)&&!state.tables[name])continue;
        const b=document.createElement('button'), count=document.createElement('small');
        b.textContent=titles[name];b.dataset.table=name;
        count.textContent=state.tables[name]?fmt(state.tables[name].rows):'—';
        b.append(count);b.onclick=()=>choose(name);menu.append(b);
      }
    }
  }
  function choose(name){
    table=name;selector.replaceChildren();
    if(table==='overnight'){
      for(const value of state.tables[table]?.sources||[])selector.add(new Option(value,value));
    }
    if(table==='extended'){
      selector.add(new Option('全部时段',''));
      selector.add(new Option('盘前','pre'));selector.add(new Option('盘后','post'));
    }
    selector.hidden=!selector.length;
    load().catch(showError);
  }
  function options(){
    return {table,...(selector.value?{[table==='overnight'?'source':'session']:selector.value}:{})};
  }
  function draw(columns,rows){
    const plot=el('Plot');
    if(!rows.length||!['overnight','extended','daily','bars','DEXCHUS','DGS10','CPIAUCSL','FEDFUNDS','VIXCLS'].includes(table))return;
    const get=(row,name)=>row[columns.indexOf(name)];
    const candles=['overnight','extended','bars'].includes(table);
    const field=columns.includes('close')?'close':'value';
    const x=rows.map(r=>(get(r,'time_ny')||get(r,'day')).slice(0,16).replace('T',' ')).reverse();
    const y=rows.map(r=>candles?['open','close','low','high'].map(k=>get(r,k)):get(r,field)).reverse();
    plot.hidden=false;
    chart=echarts.init(plot);
    chart.setOption({animation:false,grid:{top:12,bottom:30,left:58,right:25},
      tooltip:{trigger:'axis',renderMode:'richText',confine:true},
      xAxis:{type:'category',data:x,axisLabel:{hideOverlap:true,color:'#677589',formatter:t=>t.slice(5)},axisTick:{show:false}},
      yAxis:{type:'value',scale:true,splitNumber:4,splitLine:{lineStyle:{color:'#e5e9ee'}}},
      dataZoom:[{type:'inside',start:candles?Math.max(0,100-10000/y.length):0,end:100}],
      series:[candles?{type:'candlestick',data:y,itemStyle:{color:'#087f72',color0:'#d34b50',borderColor:'#087f72',borderColor0:'#d34b50'}}:
        {type:'line',name:labels[field],data:y,showSymbol:false,color:'#087f72',lineStyle:{width:1.6},areaStyle:{color:'#e9f7f3'}}]});
  }
  new ResizeObserver(()=>chart?.resize()).observe(el('Plot'));
  async function load(){
    const id=++view, meta=state.tables[table];
    for(const b of el('Menu').querySelectorAll('button'))b.setAttribute('aria-pressed',b.dataset.table===table);
    const grid=el('Table');grid.replaceChildren();grid.parentElement.scrollTo(0,0);
    el('Name').textContent=(groups[3][1].includes(table)?'':state.symbol+' · ')+titles[table];
    el('Backfill').hidden=!['overnight','extended'].includes(table)||!meta;
    el('Range').textContent=meta?'读取中…':'本地暂无记录';
    el('Export').disabled=true;chart?.dispose();chart=null;el('Plot').hidden=true;
    const hints={
      overnight:'纽约时间，20:00 起归入次一交易日。BOATS 与 SIP 分开查看，缺少成交的时段留空。',
      extended:'纽约时间，按交易所日历区分盘前与盘后。仅显示已结束的 5 分钟线。',
      sessions:'各行情源单独统计。当前时段仅统计已取得的 K 线，首末时间均为 K 线起点。',
      financials:'按披露日排列。美股为美元财报，A 股为人民币业绩公告。未提供的字段留空。',
      hk_reports:'来源未提供历史披露时点，财务摘要仅作观察，未用于历史回测。',
      cn_book:'腾讯财经五档快照，数量按来源原始单位。间隔采样不能还原逐笔委托和撤单。',
      semantics:'用同一股票最近 256 条文本在本机拟合 LSA，只能在同一批次内比较。从拟合完成时起可用。',
      quotes:'仅含每次采集对应收盘日的最后一页最优报价，最多 200 条。',trades:'每个采集日最多 200 条成交，未推断主动买卖方向。',
      valuation:'从披露后的首个交易日开始匹配。缺少可比期间或每股收益非正时，市盈率留空。',
      sectors:'仅比较 9 只行业 ETF，相对强度和相关性以 SPY 为基准。',peers:'比较库内同市场股票，至少需要两个有足够历史的样本。',
      depth:'将获授权的多档快照放入 data/feature_lab/inbox，再导入本地补充数据。',
      relations:'从 data/feature_lab/inbox 导入已核实的供应商和客户关系。',news:'词典情绪和主题向量来自本地文本分析。CSV 包含已获得的正文或摘要。',
      daily:'滚动窗口不足时留空。量能状态 1 表示放量，−1 表示缩量。原始日线与指标分开保存。'
    };
    el('Hint').textContent=hints[table]||(groups[3][1].includes(table)&&table!=='sector_prices'?'观测日期与发布时间可能不同。宏观历史在首次采集时才记为可用。':'');
    if(!meta)return;
    const {columns,data,count,first,last}=await call('read',state.symbol,options());
    if(id!==view)return;
    el('Range').textContent=fmt(count)+' 条 · '+(first||meta.first).slice(0,10)+' 至 '+(last||meta.last).slice(0,10)+' · 更新于 '+new Date(meta.saved).toLocaleString('zh-CN')+(count>300?' · 展示最近 300 条':'');
    el('Export').disabled=!count;
    const cols=columns.filter(k=>!['raw_prices','raw_event','payment'].includes(k));
    if(cols.includes('day')&&cols.includes('symbol')&&table!=='sessions'&&columns[0]!=='time_ny'){
      cols.splice(cols.indexOf('day'),1);cols.unshift('day');
    }
    const header=grid.createTHead().insertRow();
    for(const k of cols){
      const th=document.createElement('th');th.textContent=k==='day'&&columns.includes('series')?'观测日期':labels[k]||k;th.title=k;header.append(th);
    }
    const body=grid.createTBody();
    for(const row of data){
      const tr=body.insertRow();
      for(const k of cols){
        const cell=tr.insertCell(),v=row[columns.indexOf(k)];
        cell.textContent=v==null?'—':typeof v==='number'?(percent.has(k)?fmt(v*100)+'%':fmt(v)):
          (['session','event','size_unit'].includes(k)&&Object.hasOwn(words,v)?words[v]:v);
        if(k==='time_ny')cell.textContent=String(v).replace('T',' ');
        if(typeof v==='string'&&v.length>24)cell.title=v;
      }
    }
    draw(columns,data);
  }
  async function sync(action='status',poll=false){
    clearTimeout(timer);
    const id=++seq, symbol=ticker.value.trim(), previous=state;
    const result=await call(action,symbol);
    if(id!==seq||!dialog.open)return;
    state=result;
    if(!poll)ticker.value=result.symbol;
    el('Auto').checked=state.auto;
    el('Update').disabled=state.busy;
    el('Backfill').disabled=state.busy;
    el('Import').disabled=state.busy;
    el('Pool').replaceChildren(...state.pool.map(s=>new Option(s,s)));
    const issues=Object.entries(state.updates).filter(([,v])=>!v.ok).map(([k,v])=>(titles[k]||k)+' · '+v.note);
    notice(state.busy?'正在更新 '+state.symbol+' 的'+(titles[state.task]||'数据')+'… 可关闭窗口。':
      (state.auto?'服务运行期间自动更新':'按需读取')+'。'+(issues.length?issues.join('　'):'数据保存在本机 data/feature_lab。'),!state.busy&&!!issues.length);
    if(!poll||previous?.tables[table]?.saved!==state.tables[table]?.saved||previous?.busy!==state.busy){
      const old=selector.value;
      renderMenu();
      if(![...el('Menu').querySelectorAll('button')].some(b=>b.dataset.table===table))table='daily';
      choose(table);
      if(poll&&old&&[...selector.options].some(o=>o.value===old)&&selector.value!==old){selector.value=old;load().catch(showError);}
    }
    if(state.busy||state.auto)timer=setTimeout(()=>{if(ticker.value.trim().toUpperCase()===state.symbol)sync('status',true).catch(showError);},state.busy?2500:60000);
  }
  el('Read').onclick=()=>sync().catch(showError);
  el('Update').onclick=()=>sync('refresh').catch(showError);
  el('Backfill').onclick=()=>sync('backfill').catch(showError);
  el('Auto').onchange=()=>sync(el('Auto').checked?'enable':'disable').catch(showError);
  el('Import').onclick=()=>sync('local').catch(showError);
  ticker.onkeydown=e=>{if(e.key==='Enter')el('Read').click();};
  ticker.onchange=()=>sync().catch(showError);
  selector.onchange=()=>load().catch(showError);
  el('Export').onclick=async()=>{
    try{
      const blob=await call('export',state.symbol,options()), url=URL.createObjectURL(blob), a=document.createElement('a');
      a.href=url;a.download=state.symbol+'-'+table+'.csv';a.click();setTimeout(()=>URL.revokeObjectURL(url),5000);
    }catch(err){showError(err);}
  };
  document.getElementById('featuresTab').onclick=()=>{
    ticker.value=document.getElementById('ticker').value||'AAPL';
    const wanted=new URLSearchParams(location.search).get('table');
    if(groups.some(([,items])=>items.includes(wanted)))table=wanted;
    dialog.showModal();sync().catch(showError);
  };
  el('Close').onclick=()=>dialog.close();
  dialog.onclose=()=>{++seq;++view;clearTimeout(timer);chart?.dispose();chart=null;};
})();
