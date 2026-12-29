'use strict';

// A recipe copies the current timeframe's settings once. Draft changes never
// mutate a standalone rule, a previous result, or an existing watch.
class CombinationEditor {
  static recipes = [
    {name:'趋势确认',method:'all',rules:['supertrend','adx']},
    {name:'超跌反弹',method:'any',rules:['rsi','band']},
    {name:'量价投票',method:'vote',rules:['ma200','macd','cmf']},
    {name:'核心与趋势',method:'weighted',rules:['hold','cross'],weights:[60,40]}
  ];
  static validName(name){
    return /^[\u4e00-\u9fffA-Za-z0-9][\u4e00-\u9fffA-Za-z0-9 _·()（）-]{0,15}$/u.test(name);
  }
  constructor(editor,info){
    this.editor=editor;
    this.spec=info.combination;
    this.dialog=document.createElement('dialog');
    this.dialog.id='comboEditor';
    this.dialog.setAttribute('aria-labelledby','comboTitle');
    this.dialog.innerHTML=`
      <form id="comboForm" novalidate>
        <div class="row dialog-heading">
          <h2><span id="comboTitle"></span><span class="badge" id="comboPeriod"></span></h2>
          <button type="button" id="comboClose" class="icon-btn" aria-label="关闭组合编辑器">${icon('x')}</button>
        </div>
        <div class="mix-body">
          <div class="mix-top">
            <div class="param-field">
              <label for="comboName">组合名称</label>
              <input class="control" id="comboName" placeholder="给组合取个名字" maxlength="16" required autocomplete="off">
            </div>
            <div class="param-field">
              <label id="comboMethodLabel">组合方式</label>
              <div class="segment" id="comboMethods" role="group" aria-labelledby="comboMethodLabel">
                ${Object.entries(this.spec.methods).map(([key,title])=>
                  `<button type="button" data-method="${key}">${title}</button>`).join('')}
              </div>
            </div>
          </div>
          <div class="mix-recipes">
            <span>套用示例</span>
            ${CombinationEditor.recipes.map(({name},i)=>
              `<button type="button" data-recipe="${i}">${name}</button>`).join('')}
          </div>
          <div class="mix-preview">
            <div id="comboVotes" hidden>
              <label for="comboThreshold">至少</label>
              <select id="comboThreshold" aria-label="最低持有票数"></select>
              <span>票</span>
            </div>
            <p id="comboSummary" aria-live="polite"></p>
            <div id="comboBar" aria-hidden="true"></div>
          </div>
          <div class="row mix-heading">
            <h3>成员策略 <span id="comboCount" class="count"></span></h3>
            <span>参数独立保存</span>
          </div>
          <div id="comboMembers"></div>
          <div class="select" id="comboAddRow">
            <select id="comboAdd" class="control" aria-label="添加成员策略"></select>${icon('down')}
          </div>
          <p class="note">所有成员预热完成后，组合只生成一条仓位曲线和一组信号。需要对比时，可再单独勾选成员。</p>
        </div>
        <footer>
          <span id="comboError" role="alert"></span>
          <button type="button" class="control" id="comboCancel">取消</button>
          <button class="primary" id="comboSave" type="submit">保存组合</button>
        </footer>
      </form>`;
    document.body.append(this.dialog);
    $('comboClose').onclick=$('comboCancel').onclick=()=>this.dialog.close();
    this.dialog.onclick=e=>{
      if(e.target===this.dialog)this.dialog.close();
      const button=e.target.closest('button');
      if(!button)return;
      const {method,recipe,remove,toggle}=button.dataset;
      if(method){this.method=method;this.render();}
      if(recipe!==undefined)this.useRecipe(CombinationEditor.recipes[recipe]);
      if(remove!==undefined){
        this.members.splice(Number(remove),1);
        this.render();
        $('mix-rule-'+Math.min(Number(remove),this.members.length-1)).focus();
      }
      if(toggle!==undefined){
        const member=this.members[toggle];
        member.expanded=!member.expanded;
        button.setAttribute('aria-expanded',String(member.expanded));
        $('mix-fields-'+toggle).hidden=!member.expanded;
      }
    };
    $('comboForm').oninput=e=>{
      const input=e.target;
      if(input.tagName==='SELECT')return;
      const {index,key}=input.dataset;
      if(key)this.members[index].params[key]=input.valueAsNumber;
      else if(index!==undefined)this.members[index].weight=input.valueAsNumber;
      this.preview();
    };
    $('comboForm').onchange=e=>this.change(e.target);
    $('comboForm').onsubmit=e=>{e.preventDefault();this.save();};
  }
  open(id,onSave){
    this.id=id;
    this.onSave=onSave;
    const p=this.editor.get(id);
    this.method=p.method;
    this.threshold=p.threshold;
    this.members=p.members.map(m=>({...m,params:{...m.params},weight:m.weight??50}));
    this.originalName=p.name;
    $('comboName').value=p.name;
    $('comboTitle').textContent=this.editor.hasCombo(id)?'编辑组合':'新建组合';
    $('comboPeriod').textContent=timeframes[this.editor.period()];
    this.render();
    this.dialog.showModal();
    this.dialog.querySelector('.mix-body').scrollTop=0;
    $('comboName').focus({preventScroll:true});
    $('comboName').select();
  }
  member(rule,weight=50){
    return {rule,params:{...this.editor.get(rule)},weight};
  }
  useRecipe(recipe){
    if(!$('comboName').value.trim()||$('comboName').value===this.originalName){
      $('comboName').value=this.originalName=recipe.name;
    }
    this.method=recipe.method;
    this.threshold=undefined;
    this.members=recipe.rules.map((key,i)=>this.member(key,recipe.weights?.[i]));
    this.render();
  }
  change(input){
    if(input.id==='comboThreshold'){
      this.threshold=Number(input.value);
      this.preview();
    }else if(input.id==='comboAdd'&&input.value){
      this.members.push(this.member(input.value));
      this.render();
      $('mix-rule-'+(this.members.length-1)).focus();
    }else if(input.dataset.replace!==undefined){
      const i=input.dataset.replace;
      const {expanded,weight}=this.members[i];
      this.members[i]={...this.member(input.value,weight),expanded};
      this.render();
      $('mix-rule-'+i).focus();
    }else if(input.dataset.mode!==undefined){
      const i=input.dataset.mode,p=this.members[i].params;
      p.mode=input.value;
      if(p.mode==='bars')p.interval=21;
      else delete p.interval;
      this.render();
      $('mix-mode-'+i).focus();
    }
  }
  options(current){
    const grouped=new Map();
    const names={ma200:'价格均线',mom:'周期动量',month:'个股趋势',market:'基准趋势',
      w50:'固定仓位 · 方案 1',w75:'固定仓位 · 方案 2',w90:'固定仓位 · 方案 3'};
    for(const rule of this.spec.members){
      if(rule!==current&&(!this.allowed(rule)||this.members.some(m=>m.rule===rule)))continue;
      const [title,,category]=rules[rule];
      if(!grouped.has(category))grouped.set(category,[]);
      grouped.get(category).push(`<option value="${rule}" ${current===rule?'selected':''}>${names[rule]||title}</option>`);
    }
    return Array.from(grouped,([category,options])=>
      `<optgroup label="${category}">${options.join('')}</optgroup>`).join('');
  }
  allowed(rule){return this.method==='weighted'||this.spec.directional.includes(rule);}
  fields({rule,params:p},i){
    const calendar=p.mode==='calendar';
    const fields=this.editor.fields(rule,p.mode);
    const schedule=p.mode?`<div class="param-field">
      <label for="mix-mode-${i}">信号检查周期</label>
      <div class="select"><select id="mix-mode-${i}" data-mode="${i}" class="control">
        <option value="bars" ${calendar?'':'selected'}>按 K 线根数</option>
        <option value="calendar" ${calendar?'selected':''}>按自然月末</option>
      </select>${icon('down')}</div></div>`:'';
    return schedule+Object.entries(fields).map(([key,s])=>{
      const id='mix-'+i+'-'+key;
      let unit=s.unit;
      if(calendar&&key==='vol_window')unit='交易日';
      if(calendar&&rule!=='stage'&&['steps','samples'].includes(key))unit='个月';
      return `<div class="param-field">
        <label for="${id}">${s.label}</label>
        <div class="control">
          <input type="number" id="${id}" data-index="${i}" data-key="${key}" required
            inputmode="${s.min<0?'text':s.step===1?'numeric':'decimal'}" step="${s.step}" min="${s.min}" max="${s.max}"
            value="${Number.isFinite(p[key])?p[key]:''}">
          <span class="unit">${unit}</span>
        </div></div>`;
    }).join('');
  }
  row(m,i){
    const title=memberName(m.rule,m.params);
    const weight=this.method==='weighted'?`<label class="mix-weight">权重
      <input type="number" class="control" data-index="${i}" id="mix-weight-${i}" min="1" max="100" step="1"
        inputmode="numeric" value="${Number.isFinite(m.weight)?m.weight:''}" aria-label="成员 ${i+1} 权重" required>
      <span id="mix-share-${i}"></span></label>`:'';
    return `<fieldset class="mix-member" aria-label="成员 ${i+1}">
      <div class="mix-main">${dot(m.rule)}
        <div class="select">
          <select id="mix-rule-${i}" class="control" data-replace="${i}" aria-label="成员 ${i+1} 策略">${this.options(m.rule)}</select>
          ${icon('down')}
        </div>
        ${weight}
        <button type="button" class="link" data-toggle="${i}" aria-label="设置成员 ${i+1} ${title}参数"
          aria-controls="mix-fields-${i}" aria-expanded="${!!m.expanded}">${icon('sliders')}参数${icon('down')}</button>
        <button type="button" class="icon-btn" aria-label="移除成员 ${i+1} ${title}" data-remove="${i}"
          ${this.members.length<=2?'disabled title="至少保留两条策略"':''}>${icon('x')}</button>
      </div>
      <div class="mix-fields" id="mix-fields-${i}" ${m.expanded?'':'hidden'}>${this.fields(m,i)}</div>
      <p id="mix-detail-${i}" class="note"></p>
    </fieldset>`;
  }
  render(){
    const n=this.members.length;
    for(const b of this.dialog.querySelectorAll('[data-method]')){
      b.setAttribute('aria-pressed',String(b.dataset.method===this.method));
    }
    $('comboVotes').hidden=this.method!=='vote';
    if(this.method==='vote'){
      this.threshold=Math.min(n,this.threshold??Math.floor(n/2)+1);
      $('comboThreshold').innerHTML=this.members.map((_,i)=>`<option>${i+1}</option>`).join('');
      $('comboThreshold').value=this.threshold;
    }
    $('comboCount').textContent=n+' / '+this.spec.max_members;
    $('comboMembers').innerHTML=this.members.map((m,i)=>this.row(m,i)).join('');
    $('comboAddRow').hidden=n>=this.spec.max_members;
    $('comboAdd').innerHTML='<option value="">＋ 添加成员策略</option>'+this.options();
    this.preview();
  }
  preview(){
    const name=$('comboName').value.trim(),n=this.members.length;
    const weighted=this.method==='weighted';
    const summary={
      all:`${n} 条策略都建议持有时买入，任一退出即卖出。`,
      any:'任一策略建议持有时买入，全部退出才卖出。',
      vote:`${n} 条策略中至少 ${this.threshold} 条建议持有时买入，低于门槛时卖出。`,
      weighted:'按权重计算平均目标仓位，目标变化时才调仓。权重为 1 至 100 的整数，合计无需为 100。'
    };
    $('comboSummary').textContent=summary[this.method]+(weighted?'':'未发出新信号时沿用上次状态。');
    let error='';
    if(!CombinationEditor.validName(name))error='名称需为 1 至 16 个字符，以中文、字母或数字开头。';
    else if(this.spec.ids.some(k=>k!==this.id&&this.editor.hasCombo(k)&&this.editor.get(k).name===name)){
      error='已有同名组合，请换一个名称。';
    }
    $('comboName').setAttribute('aria-invalid',String(!!error));
    const weightsOK=weighted&&this.members.every(m=>Number.isInteger(m.weight)&&m.weight>=1&&m.weight<=100);
    const total=weightsOK?this.members.reduce((sum,m)=>sum+m.weight,0):0;
    $('comboBar').hidden=!weightsOK;
    $('comboBar').innerHTML=weightsOK?this.members.map(m=>
      `<span style="flex:${m.weight};background:${rules[m.rule][1]}"></span>`).join(''):'';
    this.members.forEach(({rule,params,weight},i)=>{
      const issue=this.editor.problem(rule,params);
      if(!issue){
        const title=memberName(rule,params);
        $('comboMembers').querySelector('[data-toggle="'+i+'"]').setAttribute('aria-label','设置成员 '+(i+1)+' '+title+'参数');
        $('comboMembers').querySelector('[data-remove="'+i+'"]').setAttribute('aria-label','移除成员 '+(i+1)+' '+title);
      }
      const detail=$('mix-detail-'+i);
      let problem=issue?.text;
      if(!this.allowed(rule))problem='此策略只适用于加权仓位。请替换成员或切换组合方式。';
      if(weighted){
        const bad=!Number.isInteger(weight)||weight<1||weight>100;
        $('mix-weight-'+i).setAttribute('aria-invalid',String(bad));
        $('mix-share-'+i).textContent=weightsOK?Number((100*weight/total).toFixed(1))+'%':'—';
        if(bad)problem='权重须为 1 至 100 的整数。';
      }
      for(const field of $('mix-fields-'+i).querySelectorAll('input')){
        field.setAttribute('aria-invalid',String(issue?.key===field.dataset.key));
      }
      detail.classList.toggle('mix-error',!!problem);
      detail.textContent=problem||describeParams(rule,params,this.editor.period()!=='1Day').replace('这条策略始终作为对照。','');
      if(problem&&!error)error='请检查第 '+(i+1)+' 条策略。';
    });
    $('comboError').textContent=error;
    $('comboSave').disabled=!!error;
    return !error;
  }
  save(){
    if(!this.preview())return;
    const members=this.members.map(({rule,params,weight})=>
      this.method==='weighted'?{rule,params,weight}:{rule,params});
    const config={name:$('comboName').value.trim(),method:this.method,members};
    if(this.method==='vote')config.threshold=this.threshold;
    this.dialog.close();
    this.onSave(config);
  }
}
