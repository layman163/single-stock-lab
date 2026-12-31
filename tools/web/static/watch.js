'use strict';
// The live form shares the parameter editor. Existing watches have immutable snapshots.
class WatchBoard {
  constructor(){
    this.frame='1Day';
    this.ids=[];
    this.first=true;
    this.data=null;
    this.highWater=null;
    this.busy=false;
    this.loading=false;
    this.serial=0;
    $('watchTab').onclick=()=>this.open();
    $('watchSync').onclick=()=>this.sync();
    $('watchFrames').onclick=e=>{
      const button=e.target.closest('[data-watch-frame]');
      if(button){this.frame=button.dataset.watchFrame;this.drawForm();}
    };
    $('watchWindow').onchange=()=>this.hints();
    $('watchSymbols').oninput=()=>this.hints();
    $('watchFeed').onchange=()=>this.hints();
    $('watchRules').onclick=e=>{
      const edit=e.target.closest('[data-edit]');
      const remove=e.target.closest('[data-drop]');
      if(edit)editor.open(edit.dataset.edit);
      if(remove){this.ids=this.ids.filter(k=>k!==remove.dataset.drop);this.drawRules();}
    };
    $('watchChoose').onclick=()=>this.pick();
    $('watchOptions').onchange=()=>this.selection();
    $('watchAll').onclick=()=>{
      const clear=this.checked().length===availableRules().length;
      for(const input of all('#watchOptions input'))input.checked=!clear;
      this.selection();
    };
    $('watchCancel').onclick=$('closeWatchPicker').onclick=()=>$('watchPicker').close();
    $('watchApply').onclick=()=>{
      this.ids=this.checked();$('watchPicker').close();this.drawRules();
    };
    $('watchForm').onsubmit=e=>{e.preventDefault();this.create();};
    $('watchRefresh').onclick=()=>this.poll(true);
    $('watchTest').onclick=()=>this.change({action:'test'},'测试提醒已提交给 macOS，请查看通知中心');
    $('watchRead').onclick=()=>this.change({action:'read',through:this.data?.alerts[0]?.seq||0});
    $('watchJobs').onclick=e=>{
      const el=e.target.closest('[data-action]');
      if(!el||this.busy)return;
      const id=el.closest('[data-job]').dataset.job, action=el.dataset.action;
      const job=this.data.items.find(j=>j.id===id);
      if(!job)return;
      if(action==='delete'){
        this.removing=id;
        $('watchDeleteDetail').textContent='停止并移除 '+job.ticker+' 的'+timeframes[job.timeframe]+'监控？已收到的提醒会保留。';
        $('watchDelete').showModal();return;
      }
      this.change({action,id,enabled:!job.desktop},action==='check'?'正在检查最新收盘行情':'');
    };
    $('watchKeep').onclick=()=>$('watchDelete').close();
    $('watchRemove').onclick=()=>{
      $('watchDelete').close();this.change({action:'delete',id:this.removing},'已移除监控');
    };
    for(const id of ['watchDelete','watchPicker'])$(id).onclick=e=>{if(e.target===$(id))$(id).close();};
    this.poll();
    setInterval(()=>{if(!document.hidden)this.poll();},5000);
    document.addEventListener('visibilitychange',()=>{if(!document.hidden)this.poll();});
  }
  open(){
    if(working||editor.watch)return;
    if(!$('library').hidden){selected=[...draft];library(false);dirty();}
    dates.close();closeExport();
    $('workspace').hidden=$('library').hidden=true;
    $('watchPanel').hidden=false;
    for(const id of ['deskTab','libTab','watchTab']){
      const el=$(id);
      el.classList.toggle('active',id==='watchTab');
      if(id==='watchTab')el.setAttribute('aria-current','page');
      else el.removeAttribute('aria-current');
    }
    editor.watch=this;
    if(this.first){this.first=false;this.sync();}
    else this.drawForm();
    if(location.hash!=='#monitor')history.replaceState(null,'','#monitor');
    window.scrollTo(0,0);this.poll();
  }
  exit(){
    editor.watch=null;
    $('watchPanel').hidden=true;
    $('watchTab').classList.remove('active');
    $('watchTab').removeAttribute('aria-current');
    if(location.hash==='#monitor')history.replaceState(null,'',location.pathname+location.search);
    displayRules();dirty();
  }
  sync(){
    this.frame=source==='ticker'?timeframe:'1Day';
    editor.mixSelection.set('watch','watch:'+this.frame);
    $('watchSymbols').value=source==='ticker'?ticker():'';
    this.ids=selected.filter(k=>k!=='hold');
    if(!this.ids.length)this.ids=['hold'];
    this.drawForm();
  }
  symbols(){
    return [...new Set($('watchSymbols').value.trim().toUpperCase().split(/[\s,，;；、]+/).filter(Boolean))];
  }
  drawForm(){
    $('watchFrames').innerHTML=Object.entries(timeframes).map(([tf,name])=>
      `<button type="button" aria-label="监控 ${name}" data-watch-frame="${tf}" aria-pressed="${tf===this.frame}">${name.replace(' 分钟','分').replace(' 小时','小时')}</button>`).join('');
    this.drawRules();this.hints();
  }
  hints(){
    const markets=[...new Set(this.symbols().map(t=>/^(?:SH|SS|SZ)?\.?\d{6}(?:\.(?:SH|SZ|SS))?$/.test(t)?'北京时间':/^(?:HK\.?)?\d{1,5}(?:\.HK)?$/.test(t)?'香港时间':'美东时间'))];
    const us=!markets.length||markets.includes('美东时间');
    const daily=this.frame==='1Day';
    $('watchFeedRow').hidden=!us||daily;
    $('watchSourceNote').textContent=daily?'日线在交易所收市约 30 分钟后检查。':us?
      ($('watchFeed').value==='iex'?'IEX 仅含单一交易所，信号可能与 SIP 回测不同。':'SIP 在每根 K 线收盘 15 分钟后再等 5 秒开始检查。'):'仅在行情源提供已收盘 K 线后判断。';
    $('watchTimes').hidden=$('watchWindow').value!=='custom';
    for(const k of ['watchBegin','watchFinish'])$(k).required=!$('watchTimes').hidden;
    $('watchZone').textContent='按'+(markets.length?markets.join('、'):'各交易所当地时间')+'的 K 线收盘时刻筛选。';
  }
  drawRules(){
    this.ids=editor.forPeriod(this.ids,'watch');
    $('watchCount').textContent=this.ids.length;
    $('watchInitialNote').hidden=!this.ids.some(id=>['hold','w75','stage','core','vol'].includes(id)||(isCombo(id)&&editor.get(id).method==='weighted'));
    $('watchRules').innerHTML=this.ids.map(id=>{
      const variants=editor.variants(id), name=groupName(id);
      const custom=variants.length>1||variants[0]!==id||variants.some(k=>editor.customized(k));
      return `<div class="rule" title="${variants.map(k=>describe(k,true)).join(' ')}">${dot(variants[0])}<span class="rule-name">${name}</span>
        <button type="button" class="edit-rule ${custom?'customized':''}" data-edit="${id}" aria-label="设置${name}提醒参数">${icon('sliders')}${isCombo(id)?'组合':custom?'已调整':'参数'}</button>
        <button type="button" class="icon-btn" aria-label="移除${name}提醒" data-drop="${id}">${icon('x')}</button></div>`;
    }).join('')||'<p class="note">请选择至少一条提醒策略。</p>';
    $('watchCreate').disabled=this.busy||!this.ids.length;
  }
  pick(){
    $('watchOptions').innerHTML=availableRules().map(id=>
      `<label title="${groups[id]?.description||describe(id,true)}"><input type="checkbox" value="${id}" ${this.ids.includes(id)?'checked':''}>${dot(editor.variants(id)[0])}<span>${groups[id]?.title||label(id,true)}</span></label>`).join('');
    this.selection();$('watchPicker').showModal();
  }
  checked(){return all('#watchOptions input:checked').map(el=>el.value);}
  selection(){
    const n=this.checked().length;
    $('watchApply').disabled=!n;
    $('watchApply').textContent='确定（'+n+'）';
    $('watchAll').textContent=n===availableRules().length?'取消全选':'全选';
  }
  error(text=''){
    $('watchError').textContent=text;$('watchError').hidden=!text;
  }
  create(){
    const tickers=this.symbols(), custom=$('watchWindow').value==='custom';
    if(!tickers.length)return this.error('请输入至少一个股票代码。');
    if(!this.ids.length)return this.error('请至少选择一条策略。');
    const fields={tickers,timeframe:this.frame,feed:$('watchFeed').value,
      start_date:$('watchFrom').value,end_date:$('watchThrough').value,
      begin:custom?$('watchBegin').value:'',finish:custom?$('watchFinish').value:'',
      desktop:!$('watchMac').hidden&&$('watchDesktop').checked,
      strategy_params:editor.selected(this.ids)};
    this.change({action:'add',...fields},'已添加监控 · '+tickers.length+' 只股票');
  }
  async change(body,success=''){
    if(this.busy)return;
    this.busy=true;this.serial++;this.error();
    $('watchCreate').disabled=$('watchTest').disabled=true;
    try{
      const data=await request('monitor',body);
      this.render(data);
      if(success)notify(success);
      if(body.action==='add'||body.action==='check'||body.action==='resume'){
        if(innerWidth<901)$('watchJobs').scrollIntoView({behavior:'smooth',block:'center'});
        setTimeout(()=>this.poll(),1300);
      }
    }catch(err){
      this.error(err.message);
      if(body.action!=='add')notify(err.message);
    }finally{
      this.busy=false;$('watchTest').disabled=false;$('watchCreate').disabled=!this.ids.length;
    }
  }
  async poll(manual=false){
    if(this.loading||this.busy)return;
    const serial=this.serial;
    this.loading=true;
    try{
      const data=await request('monitor');
      if(serial!==this.serial)return;
      this.render(data);
      if(manual)notify('已刷新监控状态');
    }catch(err){
      $('watchRuntime').textContent=err.message;
      if(manual)notify(err.message);
    }finally{this.loading=false;}
  }
  render(data){
    this.data=data;
    const previous=this.highWater;
    this.highWater=data.alerts[0]?.seq||0;
    if(previous!==null&&this.highWater>previous){
      const signals=data.alerts.filter(a=>a.seq>previous&&!a.late&&!a.seen);
      if(signals.length){
        const a=signals[0];
        notify(a.ticker+' · '+(a.side==='buy'?'买入':'卖出')+'信号 · '+a.name+(signals.length>1?' 等 '+signals.length+' 条':''));
      }
    }
    $('watchMac').hidden=!data.mac;
    $('watchBadge').hidden=!data.unread;
    $('watchBadge').textContent=data.unread>99?'99+':data.unread;
    $('watchTotal').textContent=data.items.length;
    $('unread').hidden=!data.unread;$('unread').textContent=data.unread+' 条未读';
    $('watchRead').disabled=!data.unread;
    const n=data.items.filter(j=>j.status==='active').length;
    $('watchRuntime').textContent=(n?n+' 个任务已启用。':'')+'关闭网页后仍可监控，请让运行服务的电脑保持唤醒。';
    const key=JSON.stringify(data.items);
    if(this.jobKey!==key){
      this.jobKey=key;
      const open=all('#watchJobs details[open]').map(x=>x.closest('[data-job]').dataset.job);
      $('watchJobs').innerHTML=data.items.map(j=>this.job(j,open.includes(j.id))).join('')||
        this.empty('search','还没有监控任务','选择股票、时段和策略，点击「开始监控」。');
    }
    const logKey=this.highWater+':'+data.unread;
    if(logKey!==this.logKey){
      this.logKey=logKey;
      $('watchLog').innerHTML=data.alerts.map(a=>this.alert(a)).join('')||
        this.empty('bell','暂无买卖信号','出现新信号时，这里会显示方向、收盘价和触发原因。');
    }
  }
  empty(key,title,desc){
    return `<div class="watch-empty"><span>${icon(key)}</span><strong>${title}</strong><p>${desc}</p></div>`;
  }
  zone(j){return {CNY:'北京',HKD:'香港',USD:'美东'}[j.currency];}
  dt(j,t){
    if(!t)return '—';
    return new Intl.DateTimeFormat('zh-CN',{timeZone:j.zone,month:'2-digit',day:'2-digit',hour:'2-digit',minute:'2-digit',second:'2-digit',hourCycle:'h23'}).format(new Date(t*1000));
  }
  price(a){return a.price==null?'—':moneySymbol[a.currency]+a.price.toLocaleString('en-US',{minimumFractionDigits:2,maximumFractionDigits:4});}
  job(j,expanded){
    const esc=WatchBoard.escape, live=j.status==='active', done=j.status==='done';
    const status=!live?(done?'已结束':'已暂停'):j.checking?'检查中':j.error?'待重试':!j.last_check?'等待检查':'监控中';
    const command=(action,name)=>`<button class="link" data-action="${action}">${name}</button>`;
    const provider=j.provider||(j.feed?'Alpaca '+j.feed.toUpperCase():'等待行情');
    const rules=Object.entries(j.params);
    const tags=rules.map(([k,p])=>`<span title="${esc(describeParams(k,p,j.timeframe!=='1Day'))}">${dot(k)}${esc(j.names[k])}</span>`).join('');
    const detail=rules.map(([k,p])=>`<p><b>${esc(j.names[k])}</b>　${esc(describeParams(k,p,j.timeframe!=='1Day'))}</p>`).join('');
    const window=j.begin?j.begin+'–'+j.finish:'常规交易时段';
    const dates=(j.start_date||j.start.slice(0,10))+' 至 '+(j.end_date||'手动停止');
    return `<article class="watch-item" data-job="${j.id}">
      <div class="row"><div class="watch-ticker"><b>${esc(j.ticker)}</b><span>${timeframes[j.timeframe]}</span>
        <span class="flag ${!live?'quiet':j.error?'warn':''}">${status}</span></div>
        <div class="watch-actions">${live?command('check','立即检查'):''}${done?'':command(live?'pause':'resume',live?'暂停':'恢复')}${command('delete','移除')}</div>
      </div>
      <div class="watch-meta">${esc(provider)} · ${this.zone(j)}时间 · ${window} · ${dates}</div>
      <div class="watch-tags">${tags}</div>
      <div class="watch-stats"><div><span>最近收盘</span><b>${this.price(j)}</b></div>
        <div><span>K 线收盘时间</span><b>${j.last_end?esc(j.last_end.slice(5)):'—'}</b></div>
        <div><span>下次检查 · ${this.zone(j)}</span><b>${this.dt(j,j.check_at)}</b></div></div>
      ${j.error?'<p class="watch-warn">'+esc(j.error)+'</p>':''}
      ${j.gap?'<p class="watch-warn">'+esc(j.gap)+'</p>':''}
      ${j.waiting.length?'<p class="watch-warn">历史不足，等待更多行情 · '+esc(j.waiting.map(k=>j.names[k]).join('、'))+'</p>':''}
      <div class="watch-foot"><details ${expanded?'open':''}><summary>任务详情</summary><p>上次检查 · ${this.dt(j,j.last_check)} · ${this.zone(j)}时间</p>
        ${detail}${j.notes.map(t=>'<p>'+esc(t)+'</p>').join('')}</details>
        ${this.data.mac&&!done?command('desktop',j.desktop?'关闭桌面提醒':'开启桌面提醒'):''}</div>
      </article>`;
  }
  alert(a){
    const esc=WatchBoard.escape, buy=a.side==='buy';
    return `<div class="watch-event ${a.seen?'':'new'}">
      <span class="signal ${buy?'buy':'sell'}">${buy?'买入':'卖出'}</span>
      <div><div class="watch-event-title"><b>${esc(a.ticker)}</b> · ${esc(a.name)} · ${this.price(a)}${a.late?' · 补记':''}</div>
        <p>${esc(a.reason)}${a.target==null?'':' · 模拟目标仓位 '+Number(a.target.toFixed(2))+'%'}</p>
        <small>${esc(a.end)} ${this.zone(a)}收盘 · ${timeframes[a.timeframe]} · ${esc(a.provider)}${a.delay?' · 延迟 '+a.delay+' 分钟':''} · ${this.dt(a,a.detected)} 检出</small></div>
    </div>`;
  }
  static escape(value){
    return String(value).replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;').replaceAll('"','&quot;').replaceAll("'",'&#39;');
  }
}
