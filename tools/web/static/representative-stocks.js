'use strict';
// Shared by the workbench and Python editor. No external data access or orders;
// the selection only transfers a ticker and optional explicit date bounds.
window.StockLabRepresentative = (() => {
  let catalog=null, loading=null;
  const el=(tag, text, cls) => {
    const n=document.createElement(tag);
    if(text!==undefined)n.textContent=text;
    if(cls)n.className=cls;
    return n;
  };
  const button=(text, action, cls) => {
    const n=el('button',text,cls);n.type='button';n.onclick=action;return n;
  };
  async function load(){
    if(catalog)return catalog;
    if(!loading)loading=fetch('/representative-stocks.json',{redirect:'error',credentials:'same-origin'}).then(r=>{
      if(!r.ok)throw Error('读取失败');
      return r.json();
    }).then(data=>{
      if(data.schema!==1||!Array.isArray(data.stocks)||!data.reference)throw Error('格式不正确');
      return catalog=data;
    }).finally(()=>{loading=null;});
    return loading;
  }
  function mount(trigger,select){
    if(!trigger)return;
    const dialog=el('dialog',undefined,'rep-stock-dialog');
    dialog.id='representativeStockDialog';
    dialog.setAttribute('aria-labelledby','repStockTitle');
    const header=el('div',undefined,'rep-stock-head');
    const title=el('h2','典型股票库');title.id='repStockTitle';
    const close=button('×',()=>dialog.close(),'rep-stock-close');close.setAttribute('aria-label','关闭典型股票库');
    header.append(title,close);
    const meta=el('p','正在加载股票目录…','rep-stock-meta');
    const controls=el('div',undefined,'rep-stock-controls');
    const search=el('input');search.type='search';search.placeholder='搜索代码、名称、特征或策略';search.setAttribute('aria-label','搜索典型股票');
    const refLabel=el('label',undefined,'rep-stock-ref');
    const reference=el('input');reference.type='checkbox';
    refLabel.append(reference,document.createTextNode('使用 2018–2023 参考区间（日线）'));
    controls.append(search,refLabel);
    controls.hidden=true;
    const status=el('p','', 'rep-stock-status');status.setAttribute('role','status');
    const wrap=el('div',undefined,'rep-stock-scroll');
    const table=el('table');table.setAttribute('aria-label','典型股票及历史研究特征');
    const head=el('thead'),hr=el('tr');
    const headers=['代码 / 名称','核心特征','历史年化波动率','历史最大回撤','适合验证','操作'];
    for(const label of headers){const th=el('th',label);th.scope='col';hr.append(th);}
    head.append(hr);const body=el('tbody');table.append(head,body);wrap.append(table);
    wrap.hidden=true;
    const note=el('p','选择股票只修改回测设置，不会自动运行或提交订单。','rep-stock-note');
    dialog.append(header,meta,controls,status,wrap,note);
    document.body.append(dialog);
    let data=null;
    function render(){
      if(!data)return;
      const q=search.value.trim().toLowerCase();
      const rows=data.stocks.filter(r=>[r.symbol,r.name,r.characteristic,...r.strategy_types].join(' ').toLowerCase().includes(q));
      body.replaceChildren();
      for(const r of rows){
        const row=el('tr');row.dataset.stock=r.symbol;
        const name=el('td',undefined,'rep-stock-name');name.append(el('strong',r.symbol),el('span',r.name));row.append(name);
        const cell=(label,text,cls)=>{const td=el('td',text,cls);td.dataset.label=label;row.append(td);};
        cell('核心特征',r.characteristic,'rep-stock-character');
        cell('年化波动率',r.annual_volatility_pct.toFixed(1)+'%','rep-stock-number');
        cell('最大回撤',r.max_drawdown_pct.toFixed(1)+'%','rep-stock-number rep-stock-drawdown');
        cell('适合验证',r.strategy_types.join('、'),'rep-stock-strategy');
        const action=el('td',undefined,'rep-stock-action');
        const choose=button('选用',()=>{
          const range=reference.checked?{start:data.reference.start,end:data.reference.end}:null;
          dialog.close();
          select(r,range);
        },'rep-stock-select');
        choose.setAttribute('aria-label','选用 '+r.symbol);action.append(choose);row.append(action);body.append(row);
      }
      status.textContent=rows.length?('显示 '+rows.length+' / '+data.stocks.length+' 只股票'):'没有符合条件的股票，请尝试其他代码或关键词。';
      wrap.hidden=!rows.length;
    }
    search.oninput=render;
    trigger.addEventListener('click',async ()=>{
      if(dialog.open)return;
      dialog.showModal();
      if(data){search.value='';render();search.focus();return;}
      meta.textContent='正在加载股票目录…';status.replaceChildren();
      try{
        data=await load();
        const r=data.reference;
        meta.textContent='历史研究样本：'+r.provider+'，'+r.start+' 至 '+r.end+'（'+r.sessions+' 个交易日，'+r.adjustment+'）。'+r.provenance;
        controls.hidden=false;render();
        if(dialog.open)search.focus();
      }catch{
        meta.textContent='无法读取典型股票库。';
        status.replaceChildren(button('重试',()=>{dialog.close();trigger.click();},'rep-stock-select'));
      }
    });
    return dialog;
  }
  return {load,mount};
})();
