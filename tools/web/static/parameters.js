'use strict';
// One validated snapshot per (K-line period, rule). Results never consult the editor.
class StrategyEditor {
  constructor(info, query) {
    this.schema=info.strategy_schema;
    this.periodic=new Set(info.periodic_rules);
    this.order=info.parameter_order;
    this.combination=info.combination;
    this.cache=new Map();
    this.presets=new Map();
    if(!this.schema||!this.combination||!Object.keys(rules).every(id=>
      this.schema[id]||this.combination.ids.includes(id))) {
      throw new Error('请重新启动网页版以使用独立策略参数。');
    }
    // Legacy links supplied a shared schedule. Apply it once as an initial value.
    if(intraday()&&(query.has('mode')||query.has('every'))){
      const n=Number(query.get('every'));
      const schedule=query.get('mode')==='calendar'?{mode:'calendar'}:
        {mode:'bars',interval:Number.isInteger(n)&&n>=1&&n<=252?n:21};
      for(const id of this.periodic)this.presets.set(this.key(id),schedule);
    }
    this.profiles=new Map();
    this.composer=new CombinationEditor(this,info);
    this.mixSelection=new Map();
    // Preserve explicit variants in old bookmarks, including multi-rule comparisons.
    const linked=(query.get('rules')||'').split(',');
    if(linked.every(id=>Object.hasOwn(rules,id))){
      for(const [key,group] of Object.entries(groups)){
        const ids=[...new Set(linked.filter(k=>group.ids.includes(k)))];
        if(ids.length>1||(ids.length===1&&ids[0]!==key))this.profiles.set(this.profileKey(key),ids);
      }
    }
    this.dialog=$('ruleEditor');
    $('variantTabs').onclick=e=>{
      const tab=e.target.closest('[data-variant]');
      if(tab)this.switchVariant(tab.dataset.variant);
    };
    $('compareVariants').onchange=e=>{
      const other=e.target.dataset.also;
      if(!other)return;
      if(e.target.checked)this.included.add(other);
      else this.included.delete(other);
    };
    $('ruleForm').onsubmit=e=>{e.preventDefault();this.save();};
    $('editorFields').oninput=()=>this.preview();
    $('editorFields').onchange=()=>this.preview();
    $('defaultRule').onclick=()=>this.render(this.defaults(this.id));
    $('cancelRule').onclick=$('closeEditor').onclick=()=>this.dialog.close();
    this.dialog.onclick=e=>{if(e.target===this.dialog)this.dialog.close();};
  }
  period(){return this.watch?.frame||(intraday()?timeframe:'1Day');}
  // Keep each period's selections separate. Slot 1 on a daily chart may
  // refer to an entirely different recipe than slot 1 on a 5-minute chart.
  forPeriod(ids,context){
    const key=context+':'+this.period();
    const prior=this.mixSelection.get(context);
    if(prior===key)return ids.filter(k=>!isCombo(k)||this.hasCombo(k));
    this.mixSelection.set(context,key);
    if(!prior)return ids.filter(k=>!isCombo(k)||this.hasCombo(k));
    this.mixSelection.set(prior,ids.flatMap((id,index)=>isCombo(id)?[{id,index}]:[]));
    const restored=ids.filter(k=>!isCombo(k));
    for(const {id,index} of this.mixSelection.get(key)||[]){
      if(this.hasCombo(id))restored.splice(index,0,id);
    }
    return restored;
  }
  combos(){return this.combination.ids.filter(id=>this.hasCombo(id));}
  classic(id){
    const {classics,intraday_classics}=this.combination;
    return (intraday_classics?.[this.period()]??classics)?.[id];
  }
  loadCombinations(){
    // Read every saved name before offering defaults, even when the first
    // request is for a single slot (e.g. a bookmarked comparison).
    const names=new Set(), missing=[];
    for(const id of this.combination.ids){
      const key=this.key(id);
      let raw=null;
      try{raw=localStorage.getItem(key);}catch{/* Session-only configuration. */}
      let value=null;
      try{
        const p=JSON.parse(raw);
        if(this.validCombo(p))value=p;
      }catch{/* Ignore damaged entries without overwriting them. */}
      if(value)names.add(value.name);
      if(raw===null&&this.classic(id))missing.push(id);
      this.cache.set(key,value);
    }
    for(const id of missing){
      const preset=this.classic(id);
      if(!this.validCombo(preset))continue;
      let name=preset.name;
      for(let n=2;names.has(name);n++)name=preset.name+' '+n;
      names.add(name);
      this.cache.set(this.key(id),{...preset,name});
    }
  }
  hasCombo(id){
    const key=this.key(id);
    if(!this.cache.has(key))this.loadCombinations();
    return !!this.cache.get(key);
  }
  validCombo(p){
    const spec=this.combination;
    if(!p||typeof p.name!=='string'||!CombinationEditor.validName(p.name)||p.name!==p.name.trim()||
      typeof p.method!=='string'||!Object.hasOwn(spec.methods,p.method)||!Array.isArray(p.members)||
      p.members.length<2||p.members.length>spec.max_members)return false;
    const weighted=p.method==='weighted',allowed=weighted?spec.members:spec.directional;
    if(p.method==='vote'&&(!Number.isInteger(p.threshold)||p.threshold<1||p.threshold>p.members.length))return false;
    return p.members.every(m=>m&&allowed.includes(m.rule)&&!this.problem(m.rule,m.params)&&
      (!weighted||(Number.isInteger(m.weight)&&m.weight>0&&m.weight<=100)))&&
      new Set(p.members.map(m=>m.rule)).size===p.members.length;
  }
  newCombination(id,selection){
    const chosen=this.expand(selection).filter(k=>k!=='hold'&&!isCombo(k));
    const recipe=CombinationEditor.recipes[0];
    const useSelection=chosen.length>=2&&chosen.length<=this.combination.max_members;
    const ids=useSelection?chosen:recipe.rules;
    const weighted=ids.some(k=>!this.combination.directional.includes(k));
    let name=useSelection?'策略组合 '+id.slice('combo'.length):recipe.name;
    const names=this.combos().map(k=>this.get(k).name);
    while(names.includes(name))name+=' 2';
    return {name,method:weighted?'weighted':'all',members:ids.map(rule=>({
      rule,params:{...this.get(rule)},...(weighted?{weight:1}:{})
    }))};
  }
  compose(id){
    const inLibrary=!$('library').hidden;
    const selection=this.watch?.ids||(inLibrary?draft:selected);
    id=id||this.combination.ids.find(k=>!this.hasCombo(k));
    if(!id){
      notify('当前周期已有 '+this.combination.ids.length+' 个组合，请编辑已有组合或在策略库中删除一个。');
      return;
    }
    this.composer.open(id,value=>{
      const key=this.key(id);
      this.cache.set(key,value);
      let stored=true;
      try{localStorage.setItem(key,JSON.stringify(value));}catch{stored=false;}
      if(!selection.includes(id))selection.splice(selection[0]==='hold'?1:0,0,id);
      if(this.watch)this.watch.drawRules();
      else if(inLibrary){category='我的组合';$('search').value='';drawCards();displayRules();dirty();}
      else {displayRules();dirty();$('ruleList').scrollTop=0;}
      notify(stored?'已保存组合 · '+value.name:'组合仅在本次页面内生效');
    });
  }
  removeCombo(id){
    if(!this.hasCombo(id))return;
    const name=this.get(id).name;
    if(!window.confirm('从当前周期的策略库删除「'+name+'」？已创建的监控和回测报告会保留。'))return;
    const key=this.key(id);
    try{
      // A missing classic falls back to the preset. Explicit null remembers removal.
      if(this.classic(id))localStorage.setItem(key,'null');
      else localStorage.removeItem(key);
    }catch{/* Session-only configuration. */}
    this.cache.set(key,null);
    draft=draft.filter(k=>k!==id);
    selected=selected.filter(k=>k!==id);
    if(watchUI.frame===this.period())watchUI.ids=watchUI.ids.filter(k=>k!==id);
    for(const ctx of ['desk','watch']){
      const context=ctx+':'+this.period();
      this.mixSelection.set(context,(this.mixSelection.get(context)||[]).filter(entry=>entry.id!==id));
    }
    drawCards();displayRules();dirty();
  }
  key(id){return 'single-stock-lab:params:v1:'+this.period()+':'+id;}
  defaults(id){
    const p=Object.fromEntries(Object.entries(this.schema[id]).map(([k,v])=>[k,v.default]));
    if(this.periodic.has(id))Object.assign(p,this.period()!=='1Day'?{mode:'bars',interval:21}:{mode:'calendar'});
    return p;
  }
  get(id){
    if(isCombo(id)&&!this.hasCombo(id))return this.newCombination(id,this.watch?.ids||(!$('library').hidden?draft:selected));
    const key=this.key(id);
    if(!this.cache.has(key)){
      let value=this.defaults(id);
      if(this.presets.has(key)){
        Object.assign(value,this.presets.get(key));
        if(value.mode==='calendar')delete value.interval;
      }
      try{
        const saved=JSON.parse(localStorage.getItem(key));
        if(saved&&!this.problem(id,saved))value=saved;
      }catch{/* The page still works with browser storage disabled. */}
      this.cache.set(key,value);
    }
    return this.cache.get(key);
  }
  profileKey(group){return this.key('group:'+group);}
  variants(group){
    if(!groups[group])return [group];
    const key=this.profileKey(group);
    if(!this.profiles.has(key)){
      let ids=[group];
      try{
        const saved=JSON.parse(localStorage.getItem(key));
        if(Array.isArray(saved)&&saved.length&&saved.every(k=>groups[group].ids.includes(k)))ids=[...new Set(saved)];
      }catch{/* Use the original default and preserve old per-variant parameters. */}
      this.profiles.set(key,ids);
    }
    return this.profiles.get(key);
  }
  expand(ids){return ids.flatMap(id=>this.variants(id));}
  selected(ids){return Object.fromEntries(this.expand(ids).map(id=>[id,this.get(id)]));}
  customized(id){
    if(isCombo(id))return true;
    const defaults=this.defaults(id), values=this.get(id);
    return Object.keys(defaults).some(k=>defaults[k]!==values[k]);
  }
  fields(id,mode){
    const specs={...this.schema[id]};
    if(mode==='bars')specs.interval={label:fixedWeight.includes(id)?'调仓间隔':'检查间隔',unit:'根',min:1,max:252,step:1,default:21};
    return specs;
  }
  problem(id,p){
    if(!p||typeof p!=='object'||Array.isArray(p))return {text:'参数无效。'};
    const periodic=this.periodic.has(id);
    if(periodic&&!['bars','calendar'].includes(p.mode))return {text:'请选择检查周期。'};
    const fields=this.fields(id,p.mode);
    if(Object.keys(p).some(k=>!(periodic&&k==='mode')&&!Object.hasOwn(fields,k)))return {text:'包含未知参数。'};
    for(const [key,s] of Object.entries(fields)){
      const n=p[key];
      if(!Number.isFinite(n)||n<s.min||n>s.max||Math.abs(n/s.step-Math.round(n/s.step))>1e-8){
        const range=s.min+' 至 '+s.max;
        return {key,text:s.label+'须为 '+range+(s.step===1?' 之间的整数。':' 之间的数，最多一位小数。')};
      }
    }
    const order=this.order[id];
    if(order&&p[order[0]]>=p[order[1]]){
      return {key:order[0],text:fields[order[0]].label+'须小于'+fields[order[1]].label+'。'};
    }
    return null;
  }
  open(group){
    if((working&&!this.watch)||!(this.watch?.ids||selected).includes(group))return;
    if(isCombo(group))return this.compose(group);
    this.group=group;
    this.included=new Set(this.variants(group));
    this.id=this.variants(group)[0];
    this.pending=new Map();
    $('editorPeriod').textContent=timeframes[this.period()];
    $('editorScope').textContent=groups[group]?'可切换方案分别编辑。仅保存当前方案和勾选的对比方案。':
      '仅对本策略的'+(intraday()?' ':'')+timeframes[this.period()]+'生效。保存后，点击「运行回测」查看结果。';
    if(this.watch)$('editorScope').textContent='保存到当前周期。已创建的监控不会受影响。';
    this.render(this.get(this.id));
    this.dialog.showModal();
    this.dialog.scrollTop=0;
    $('editorFields').querySelector('input,select')?.focus({preventScroll:true});
  }
  variantText(id){
    const g=groups[this.group];
    if(this.group==='w75'){
      const weight=k=>(this.pending.get(k)||this.get(k)).weight;
      const repeated=g.ids.some(k=>id!==k&&weight(k)===weight(id));
      return weight(id)+'%'+(repeated?' · '+(g.ids.indexOf(id)+1)+' 号':'');
    }
    if(this.group==='vol')return id==='vol'?'不过滤':'趋势过滤';
    return g.options[g.ids.indexOf(id)];
  }
  drawVariants(){
    const g=groups[this.group];
    $('editorName').innerHTML=dot(this.id)+(g?.title||label(this.id,true));
    $('variantPicker').hidden=$('compareVariants').hidden=!g;
    if(!g)return;
    $('variantLabel').textContent=g.field;
    $('variantTabs').innerHTML=g.ids.map((id,i)=>
      `<button type="button" data-variant="${id}" aria-pressed="${id===this.id}">${g.options?.[i]||this.variantText(id)}</button>`
    ).join('');
    $('compareVariants').innerHTML='<span>同时对比</span>'+g.ids.filter(k=>k!==this.id).map(id=>
      `<label><input type="checkbox" data-also="${id}" ${this.included.has(id)?'checked':''}>${this.variantText(id)}</label>`
    ).join('');
  }
  switchVariant(id){
    if(this.id===id)return;
    const p=this.read();
    if(this.problem(this.id,p)){
      $('editorFields').querySelector('[aria-invalid=true]')?.focus();
      return;
    }
    this.pending.set(this.id,p);
    // Moving between compared variants keeps both. A new selection replaces
    // the active variant unless it has already been checked for comparison.
    if(!this.included.has(id))this.included.delete(this.id);
    this.included.add(id);
    this.id=id;
    this.render(this.pending.get(id)||this.get(id));
    $('variantTabs').querySelector('[data-variant="'+id+'"]').focus({preventScroll:true});
  }
  render(p){
    this.drawVariants();
    const id=this.id, fixed=fixedWeight.includes(id);
    const input=(key,s)=>`<div class="param-field" data-field="${key}">
      <label for="param-${key}">${s.label}</label>
      <div class="control"><input id="param-${key}" type="number" required
        inputmode="${s.min<0?'text':s.step===1?'numeric':'decimal'}" step="${s.step}" min="${s.min}" max="${s.max}"
        value="${p[key]??s.default}" aria-describedby="editorMessage">
        <span class="unit">${s.unit}</span></div></div>`;
    const fields=Object.entries(this.schema[id]).map(([key,s])=>input(key,s)).join('');
    let schedule='';
    if(this.periodic.has(id)){
      schedule=`<div class="param-grid schedule">
        <div class="param-field"><label for="param-mode">${fixed?'调仓周期':'信号检查周期'}</label>
          <div class="select"><select class="control" id="param-mode">
            <option value="bars" ${p.mode==='bars'?'selected':''}>按 K 线根数</option>
            <option value="calendar" ${p.mode==='calendar'?'selected':''}>按自然月末</option>
          </select>${icon('down')}</div></div>
        ${input('interval',this.fields(id,'bars').interval)}</div>`;
    }
    $('editorFields').innerHTML='<div class="param-grid">'+fields+'</div>'+schedule;
    this.preview();
  }
  read(){
    const p={};
    for(const key of Object.keys(this.schema[this.id]))p[key]=$('param-'+key).valueAsNumber;
    if(this.periodic.has(this.id)){
      p.mode=$('param-mode').value;
      if(p.mode==='bars')p.interval=$('param-interval').valueAsNumber;
    }
    return p;
  }
  preview(){
    const p=this.read(), bad=this.problem(this.id,p);
    if(p.mode){
      const box=$('param-interval');
      box.closest('.param-field').hidden=box.disabled=p.mode!=='bars';
      const unit=$('editorFields').querySelector('[data-field="vol_window"] .unit');
      if(unit)unit.textContent=p.mode==='calendar'?'交易日':'根';
      for(const key of ['samples','steps']){
        const el=$('editorFields').querySelector('[data-field="'+key+'"] .unit');
        if(el&&this.id!=='stage')el.textContent=p.mode==='calendar'?'个月':'期';
      }
    }
    for(const el of $('editorFields').querySelectorAll('input')){
      el.setAttribute('aria-invalid',String(!!bad&&el.id==='param-'+bad.key));
    }
    $('editorMessage').classList.toggle('problem',!!bad);
    $('editorMessage').textContent=bad?bad.text:describeParams(this.id,p,this.period()!=='1Day');
    if(this.group==='w75'&&!bad){
      this.pending.set(this.id,p);
      for(const button of $('variantTabs').querySelectorAll('button')){
        button.textContent=this.variantText(button.dataset.variant);
      }
      for(const checkbox of $('compareVariants').querySelectorAll('input')){
        checkbox.nextSibling.textContent=this.variantText(checkbox.dataset.also);
      }
    }
    $('saveRule').disabled=!!bad;
  }
  save(){
    const p=this.read(), id=this.id;
    if(this.problem(id,p))return this.preview();
    this.pending.set(id,p);
    const active=[id,...Array.from(this.included).filter(k=>k!==id)];
    const updates=[];
    for(const variant of active){
      if(!this.pending.has(variant))continue;
      const key=this.key(variant), value=this.pending.get(variant);
      this.cache.set(key,value);
      this.presets.delete(key);
      updates.push([key,value]);
    }
    if(groups[this.group]){
      const key=this.profileKey(this.group);
      this.profiles.set(key,active);
      updates.push([key,active]);
    }
    let persistent=true;
    try{
      for(const [key,value] of updates)localStorage.setItem(key,JSON.stringify(value));
    }catch{persistent=false;}
    this.dialog.close();
    if(this.watch)this.watch.drawRules();
    else {displayRules();dirty();}
    $(this.watch?'watchRules':'ruleList').querySelector('[data-edit="'+this.group+'"]')?.focus({preventScroll:true});
    notify(persistent?'已保存 · '+groupName(this.group):'浏览器未允许存储，本次页面内生效');
  }
}
