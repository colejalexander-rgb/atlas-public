// Income experiments (INCOME-06). Atlas keeps them, does every sum and gives every verdict: the page only shows and sends.
// One app: the list, the retail arbitrage test (190-resale.js), the government's surplus auctions and the strategy lab (196-strategylab.js).
const incomeBox=el('div',''),income={shown:false,view:'Experiments',tabs:null,body:null},plans={data:null,lost:'',read:'',asked:0,views:null,open:new Set(),records:new Map()},lots={data:null,lost:'',read:'',asked:0,views:null,timer:0}
const plansBox=el('div',''),lotsBox=el('div','')
incomeBox.id='income';plansBox.id='plans';lotsBox.id='lots'
const INCOME={'Experiments':()=>[plansBox,drawPlans,loadPlans],'Compare':()=>[compareBox,drawWeigh,loadWeigh],'Retail arbitrage':()=>[resaleBox,drawResale,loadResale],'Surplus auctions':()=>[lotsBox,drawLots,loadLots],'Strategy lab':()=>[labBox,drawLab,loadLab],'Settings':()=>[incomeSet,drawIncomeSet,()=>Promise.all([loadResale(),loadLots()])]}
const incomeSet=el('div',''),setForms=el('div','')
// The forms belong to the test and to the auctions. Each is made with its own page and stands here.
function drawIncomeSet(){
 if(!incomeSet.children.length)incomeSet.append(atlasSettingsLink('Income experiments'),setForms)
 if(income.view!=='Settings')return
 const at=setForms;at.className='split';if(!at.children.length)at.append(el('div',''),el('div',''))
 // Each has its own place, so that one which arrives late does not take the keyboard out of the other.
 ;[resale.views?.usual,lots.views?.rules].forEach((f,i)=>{const own=at.children[i];if(!f||own.firstChild!==f)own.replaceChildren(f||el('p',(i?lots:resale).lost||'Loading…'))})
}
function drawIncome(){
 if(!income.tabs){
  income.tabs=el('div','');income.body=el('div','');income.tabs.className='tabs apptabs';income.tabs.role='group';income.tabs.ariaLabel='Income experiments'
  income.tabs.append(...Object.keys(INCOME).filter(name=>name!=='Compare').map(name=>{const b=el('button',name);b.type='button';b.onclick=()=>goIncome(name);return b}));incomeBox.replaceChildren(income.tabs,income.body)
 }
 // The comparison is a page of Experiments, so that the bar holds no more than fits.
 for(const b of income.tabs.children)b.ariaCurrent=String(b.textContent===(income.view==='Compare'?'Experiments':income.view))
 const [box,draw]=INCOME[income.view]();if(income.body.firstChild!==box)income.body.replaceChildren(box);draw()
}
function goIncome(name){income.view=name;drawIncome();return loadIncome()}
function loadIncome(){return INCOME[income.view]()[2]()}
const incomeHolds=()=>!!(resale.data?.items.length||resale.data?.usual.revision>1||plans.data?.experiments.some(p=>p.own)||lots.data?.on||lots.data?.rules.revision>1)
// ─── What the forms share ───────────────────────────────────────────────────
function longField(box,label,most=400){
 const l=el('label',label),n=el('textarea','');n.className='field';n.rows=2;n.maxLength=most;n.said=label;l.className='wide';l.append(n);box.append(l);return n
}
function choice(box,label,...options){
 const l=el('label',label),n=el('select','');n.className='field';n.said=label;n.append(...options.map(([value,text])=>option(value,text)));l.append(n);box.append(l);return n
}
function wholeOf(n,digits=5){const v=n.value.trim().replaceAll(',','');if(!v)return null;if(!/^\d+$/.test(v)||v.length>digits){n.focus();throw Error(n.said+': enter a whole number.')}return +v}
// Dollars as typed, in cents. A loss has a minus in front.
function centsOf(n,least=-Infinity){
 const v=resaleFigure(n.value.trim().replace(/^\$/,'').replaceAll(',',''));if(!v)return null
 if(!/^-?\d{1,6}(\.\d{1,2})?$/.test(v)||+v<least){n.focus();throw Error(n.said+': enter dollars, such as 12.50.')}
 return Math.round(+v*100)
}
const inDollars=c=>c==null?'':(c/100).toFixed(2)
const madeId=()=>'e-'+crypto.randomUUID()
const lostText='Atlas did not answer. What you typed is still here. Try again: it cannot be added twice.'
// Drawing a list anew leaves the keyboard on the same button, link or fold, or on the fallback when that is gone.
function keepPlace(box,draw,fallback){
 const all=()=>[...box.querySelectorAll('button,a,summary')],name=n=>n.ariaLabel||n.tagName==='SUMMARY'&&n.closest('.plan')?.plan||n.textContent.replace(/: \d+$/,''),was=document.activeElement
 if(!box.contains?.(was)){draw();return}
 const key=name(was),nth=all().filter(n=>name(n)===key).indexOf(was);draw()
 if(box.contains(document.activeElement))return
 const same=all().filter(n=>name(n)===key&&!n.disabled&&n.offsetParent),to=same[nth]||same[0];if(to)to.focus({preventScroll:true});else fallback.focus()
}
// One form shows at a time, and none is ever thrown away with something typed in it.
const sheet={now:null,typed:false}
function sheetForm(button,build,send){
 const f=gigForm('',button,async()=>{
  const current=session,mine=me.turn
  try{const said=await send(me);if(current!==session||mine!==me.turn)return;shutSheet(me);const shown=await loadPlans();if(current!==session)return
   // What was read before the save says nothing about it. A form opened meanwhile keeps the keyboard.
   plans.views.told.textContent=plans.lost?'Saved. The list could not be read again yet.':typeof said!=='function'?said:shown?said():'Saved.';if(!sheet.now)plans.views.told.focus()}
  catch(e){if(current===session&&e.lost){me.f.go.textContent='Try again';throw Error(lostText)}throw e}
 }),me={f,n:{},turn:0,button}
 build(me);const close=el('button','Clear and close');close.type='button';close.onclick=()=>{if(f.go.ariaDisabled==='true'){f.said.textContent='Still saving. Wait a moment.';return}const back=me.from;shutSheet(me);loadPlans();(back?.isConnected?back:plans.views.told).focus()}
 f.end();f.box.append(close);f.box.hidden=true;f.box.oninput=()=>{sheet.typed=true;f.said.textContent=''}
 return me
}
// The form lets go of its fields by itself once its save has ended, so it is only put away here.
function shutSheet(me){me.turn++;me.f.box.hidden=true;if(sheet.now===me){sheet.now=null;sheet.typed=false}if(plans.views)plans.views.add.hidden=false}
function openSheet(me,title,fill){
 const was=sheet.now
 if(was&&(sheet.typed||was.f.go.ariaDisabled==='true')){was.f.said.textContent=was.f.go.ariaDisabled==='true'?'Still saving. Wait a moment.':'Save this or close it first.';was.f.box.scrollIntoView?.({block:'nearest'});Object.values(was.n)[0].focus();return}
 if(was)shutSheet(was)
 me.from=document.activeElement;me.turn++;me.f.release();me.f.box.children[0].textContent=title;me.f.go.textContent=me.button
 const first=fill(me.n);sheet.now=me;sheet.typed=false;me.f.box.hidden=false;plans.views.add.hidden=true;me.f.box.scrollIntoView?.({block:'nearest'});first.focus()
}
// Something else changed it first, perhaps an earlier try. What was typed stays, and saving again is the owner's choice.
async function overtaken(e,current,look){
 if(e.status!==409||current!==session)throw e
 await loadPlans();const now=current===session&&await look();if(!now)throw e
 throw Error('This was changed since the form was opened, perhaps by your earlier try. Check it in the list, then save again to replace it with what is here.')
}
// ─── The experiments ────────────────────────────────────────────────────────
const planOf=id=>plans.data?.experiments.find(p=>p.id===id)
const PLANWORD={idea:'Idea',parked:'Parked',waiting:'Waiting',stopped:'Ended'},PLANORDER=['paper','idea','waiting','parked','stopped']
function planWord(p){return p.stage==='paper'&&p.verdict?(!p.own&&!p.verdict.done&&p.verdict.answer==='keep going'?'Awaiting evidence':sentence(p.verdict.answer)):p.stage==='idea'&&p.own&&!p.lacking.length?'Ready to start':PLANWORD[p.stage]||sentence(p.stage)}
// The rules name their own columns. The page names its fields.
const LACK=[[/^question is/,'Question is'],[/^continue_if is/,'“Promising if” is'],[/^stop_if is/,'“Stop if” is'],[/^the passes must be from 1.*/,'Passes needed: from 1 to the number of records'],[/^say how many records.*/,'Records to finish: at least 1'],[/^limit the owner's minutes.*/,'Your minutes at most: at least 1'],[/^the end date must.*/,'End date is empty']]
const lackWord=t=>{for(const [a,b] of LACK)if(a.test(t))return t.replace(a,b);return sentence(t)}
const planCount=p=>{const v=p.verdict,l=p.limits;return v.done+' of '+many(l.records,'record')+' · '+v.passes+' passed · '+v.minutes+' of '+l.minutes+' minutes'}
function planLine(p){
 if(p.verdict)return planCount(p)+(p.stage==='stopped'?'':' · ends '+dayText(p.limits.end_date))
 if(p.stage==='stopped')return p.outcome||''
 return p.own&&p.lacking.length?many(p.lacking.length,'thing')+' missing before it can start':p.next_step||''
}
// True when this very answer is what is shown. A newer read may have overtaken it.
async function loadPlans(){
 const current=session,mine=++plans.asked,old=()=>current!==session||mine!==plans.asked
 try{
  const d=await api('income?today='+today(),undefined,false,10);if(old())return false;if(!d.experiments)throw Error('Atlas sent nothing to show.')
  plans.data=d;plans.lost='';plans.read=new Date().toLocaleTimeString()
 }catch(e){if(old())return false;plans.lost=e.message}
 drawPlans();showTag()
 await Promise.all([...plans.open].filter(id=>!plans.lost||!plans.records.has(id)).map(loadRecords))
}
async function loadRecords(id){
 const p=planOf(id);if(!p?.own||!p.started)return
 const current=session,asked=plans.asked
 let now;try{now={list:(await api('income/'+id+'/records',undefined,false,10)).records}}catch(e){now={why:e.message,list:plans.records.get(id)?.list}}
 if(current!==session||asked!==plans.asked)return
 plans.records.set(id,now);const box=[...plans.views.list.children].find(n=>n.plan===id)?.held;if(box)keepPlace(box,()=>fillRecords(box,p),plans.views.told)
}
function planForm(){
 return sheetForm('Save experiment',me=>{
  const n=me.n,b=me.f.fields;n.name=resaleField(b,'Name','',120,true);n.question=longField(b,'Question, answered with yes or no')
  n.continue_if=longField(b,'Promising if');n.stop_if=longField(b,'Stop if')
  n.records=resaleField(b,'Records to finish','numeric',5);n.passes=resaleField(b,'Passes needed','numeric',5);n.minutes=resaleField(b,'Your minutes at most','numeric',5)
  n.hourly_dollars=resaleField(b,'Hourly target, $ (optional)','numeric',5);n.end_date=resaleField(b,'End date','',10);n.end_date.type='date'
  n.needs_owner=choice(b,'Your time',['yes','Needs my time'],['no','Runs without me']);n.needs_owner.parentElement.className='wide';n.next_step=longField(b,'Next step')
  const l=el('label',''),t=el('input','');t.type='checkbox';l.className='tick wide';l.append(t,el('span','Start a new round. The count begins again, and earlier records stay but no longer count.'));b.append(l);n.new_round=t;me.round=l
 },async me=>{
  const n=me.n,current=session,body={needs_owner:n.needs_owner.value==='yes'};for(const k of ['name','question','continue_if','stop_if','next_step'])body[k]=n[k].value.trim()
  if(!body.name){n.name.focus();throw Error('Name: type a name first.')}
  for(const k of ['records','passes','minutes','hourly_dollars'])body[k]=wholeOf(n[k]);body.end_date=n.end_date.value||null
  try{await resaleWithin(api(me.old?'income/'+me.id+'?today='+today():'income',me.old?{...body,revision:me.old.revision,new_round:n.new_round.checked}:{...body,id:me.id}))}
  // Only a change made elsewhere is asked about again. A rule that needs a new round is said as Atlas says it.
  catch(e){await overtaken(e,current,()=>{const now=planOf(me.id);if(!now||now.revision===me.old?.revision)return;me.old=now;me.round.hidden=now.stage!=='paper';return now})}
  plans.open.add(me.id);return ()=>{const p=planOf(me.id);return p?'Saved. '+p.name+': '+planWord(p).toLowerCase()+'.'+(p.lacking.length?' '+planLine(p)+'.':''):'Saved.'}
 })
}
function openPlan(p){
 const me=plans.views.plan
 openSheet(me,p?'Change '+p.name:'New experiment',n=>{
  me.old=p||null;me.id=p?.id||madeId();for(const k in n)if(k!=='new_round'&&k!=='needs_owner')n[k].value=String((k in (p?.limits||{})?p.limits[k]:p?.[k])??'')
  n.needs_owner.value=p&&!p.needs_owner?'no':'yes';n.new_round.checked=false;me.round.hidden=p?.stage!=='paper';return n.name
 })
}
function recordForm(){
 return sheetForm('Save record',me=>{
  const n=me.n,b=me.f.fields;n.day=resaleField(b,'Day','',10);n.day.type='date';n.passed=choice(b,'Result',['','Choose'],['yes','Passed'],['no','Did not pass']);n.source=resaleField(b,'Source','',200,true)
  n.left=resaleField(b,'Left after all costs, $','',12);n.minutes=resaleField(b,'Your minutes','numeric',5);n.later=resaleField(b,'More minutes if done for real','numeric',5);n.spent=resaleField(b,'Really paid, $','decimal',12);n.note=longField(b,'Note')
 },async me=>{
  const n=me.n,current=session,r=me.old,body={}
  if(me.onlySpent)for(const k of RECORDED)body[k]=r[k]
  else{
   for(const k of ['day','source','passed'])if(!n[k].value.trim()){n[k].focus();throw Error(n[k].said+': fill this in first.')}
   Object.assign(body,{day:n.day.value,source:n.source.value.trim(),passed:n.passed.value==='yes',left:centsOf(n.left),minutes:wholeOf(n.minutes),later:wholeOf(n.later)??0,note:n.note.value.trim()})
   if(body.minutes==null){n.minutes.focus();throw Error('Your minutes: type 0 if it took none.')}
  }
  body.spent=centsOf(n.spent,0)??0
  try{await resaleWithin(api('income/'+me.plan+'/records'+(r?'/'+r.id:'')+'?today='+today(),r?{...body,revision:r.revision}:{...body,id:me.id}))}
  catch(e){await overtaken(e,current,async()=>{await loadRecords(me.plan);const now=plans.records.get(me.plan)?.list?.find(x=>x.id===me.id);if(!now||now.revision===r?.revision)return;me.old=now;return now})}
  return ()=>{const p=planOf(me.plan);return 'Saved.'+(p?.verdict?' '+sentence(p.verdict.answer)+': '+p.verdict.why+'.':'')}
 })
}
const RECORDED=['day','source','passed','left','minutes','later','note']
function openRecord(p,r){
 const me=plans.views.record,only=!!r&&!r.counts
 openSheet(me,(only?'Correct what was paid: ':r?'Correct a record: ':'New record: ')+p.name,n=>{
  me.plan=p.id;me.old=r||null;me.id=r?.id||madeId();me.onlySpent=only
  for(const k of ['day','source','note'])n[k].value=r?r[k]:k==='day'?today():''
  n.passed.value=r?r.passed?'yes':'no':'';n.left.value=inDollars(r?.left);n.minutes.value=r?r.minutes:'';n.later.value=r?.later||'';n.spent.value=r?.spent?inDollars(r.spent):''
  for(const k in n)n[k].parentNode.hidden=only&&k!=='spent'
  return only?n.spent:r?n.source:n.passed
 })
}
function endForm(){
 return sheetForm('End experiment',me=>{me.n.outcome=longField(me.f.fields,'What came of it, in a sentence');me.f.box.append(el('p','Its rules, records and this sentence are kept. Nothing in it can be changed afterwards.'))},async me=>{
  const outcome=me.n.outcome.value.trim();if(!outcome){me.n.outcome.focus();throw Error('Say in a sentence what came of it.')}
  const current=session
  try{await resaleWithin(api('income/'+me.id+'/stage?today='+today(),{revision:me.old.revision,stage:'stopped',outcome}))}
  catch(e){await overtaken(e,current,()=>{const now=planOf(me.id);if(!now||now.revision===me.old.revision)return;me.old=now;return now})}
  return 'Ended. It is kept at the end of the list.'
 })
}
function openEnd(p){const me=plans.views.end;openSheet(me,'End '+p.name,n=>{me.old=p;me.id=p.id;n.outcome.value='';return n.outcome})}
async function moveTo(p,stage,button){
 const current=session,v=plans.views;button.disabled=true;v.told.textContent=''
 try{await resaleWithin(api('income/'+p.id+'/stage?today='+today(),{revision:p.revision,stage}));if(current!==session)return
  await loadPlans();if(current!==session)return;v.told.textContent=p.name+(stage==='paper'?' has started. Its rules hold from the first record.':stage==='parked'?' is parked.':' is an idea again.')}
 catch(e){if(current!==session)return;await loadPlans();if(current!==session)return;v.told.textContent=e.message}
 if([button,document.body,null].includes(document.activeElement))v.told.focus()
}
function fillRecords(box,p){
 const held=plans.records.get(p.id),rows=held?.list
 box.replaceChildren(el('h4','Records'),...(held?.why?[el('p','The records could not be read again. '+held.why)]:[]),...(!held?[el('p','Reading the records…')]:rows?.length===0?[el('p','No record yet.')]:(rows||[]).map(r=>{
  const row=item(dayText(r.day)+' · '+r.source,r.passed?'Passed':'Did not pass',[r.left!=null&&usd(r.left)+' left',many(r.minutes,'minute'),r.later&&r.later+' more if done for real',r.spent&&usd(r.spent)+' paid'].filter(Boolean).join(' · '),r.note,r.counts?'':'From an earlier round, so it does not count.')
  if(p.stage==='paper'){const b=el('button','Correct');b.type='button';b.ariaLabel='Correct the record of '+dayText(r.day)+', '+r.source;b.onclick=()=>openRecord(p,r);row.append(b)}
  return row
 })))
}
// The experiment being tested: on paper and still running, or else on paper with its answer.
const testedPlan=all=>all.find(p=>p.stage==='paper'&&p.verdict?.answer==='keep going')||all.find(p=>p.stage==='paper')
// One press from the list to the test's own form for an item.
async function checkItem(){
 const current=session;await goIncome('Retail arbitrage')
 if(current!==session||income.view!=='Retail arbitrage'||!resale.views)return
 resale.views.form.open();resale.views.form.box.scrollIntoView?.({block:'nearest'})
}
// The tested one stands open with its verdict and presses, and its rules and records are in a fold. The others are folds.
function planCard(p,tested){
 const card=el(tested?'div':'details',''),fold=tested?el('details',''):card,top=el(tested?'div':'summary',''),state=el('span',planWord(p)),line=el('small',planLine(p)),acts=el('div',''),l=p.limits,v=p.verdict,answer=p.stage==='paper'&&v?.answer
 card.className='host plan'+(tested?' tested':'');card.plan=p.id;fold.open=plans.open.has(p.id)
 fold.ontoggle=()=>{if(!fold.isConnected)return;if(fold.open){if(!plans.open.has(p.id)){plans.open.add(p.id);loadRecords(p.id)}}else plans.open.delete(p.id)}
 state.className='standing'+(answer==='promising'?' good':answer==='stop'?' hot':'');top.className=tested?'head':'';if(tested&&!v)line.textContent='Progress is not known.';top.append(el('b',p.name),state,line);card.append(top)
 if(answer&&(p.own||v.done||answer!=='keep going')){
  const bar=el('div',''),fill=el('i',''),said=el('p','');bar.className='goal';bar.ariaHidden='true';fill.style.width=Math.min(100,v.done/l.records*100)+'%';bar.append(fill);said.className='verdict';said.append(el('b',sentence(v.answer)+': '),v.why+'.');card.append(bar,said)
 }
 if(p.lacking?.length){const list=el('ul','');list.append(...p.lacking.map(t=>el('li',lackWord(t))));card.append(el('p','Missing before it can start:'),list)}
 if(tested){fold.className='rules';fold.append(el('summary',p.own&&p.started?'Rules and records':'Rules'));card.append(acts,fold)}
 fold.append(facts([['Question',p.question||'not written yet'],['Promising if',p.continue_if||'not written yet'],['Stop if',p.stop_if||'not written yet'],...(p.next_step?[['Next step',p.next_step]]:[]),
  ...(l?[['Needs',(l.passes??'?')+' passes of '+(l.records??'?')],['Your minutes',l.minutes==null?'not set yet':'up to '+l.minutes],['Hourly target',l.hourly_dollars?'$'+l.hourly_dollars+(v?.hourly!=null&&v.passes?', so far '+usd(v.hourly):''):'none'],['Ends',l.end_date?dayText(l.end_date):'not set yet']]:[]),
  ...(p.own?[['Your time',p.needs_owner?'needed':'not needed']]:[]),...(p.started?[['Started',dayText(p.started)]]:[]),...(v?.spent?[['Really paid',usd(v.spent)]]:[]),...(p.ended?[['Ended',dayText(p.ended)],['Verdict then',v?sentence(v.answer)+': '+v.why+'.':'none, it never started']]:[]),...(p.outcome?[['What came of it',p.outcome]]:[])]))
 const add=(text,go,first)=>{const b=el('button',text);b.type='button';if(first)b.className='primary';b.ariaLabel=text+': '+p.name;b.onclick=()=>go(b);acts.append(b)}
 acts.className='acts'
 if(p.page==='resale'){
  if(tested)add('Check an item',checkItem,answer==='keep going')
  add('Open the test',()=>{goIncome('Retail arbitrage');[...income.tabs.children].find(b=>b.ariaCurrent==='true')?.focus()},!tested)
 }
 else if(p.own&&p.stage!=='stopped'){
  if(p.stage==='paper'){if(answer==='keep going')add('Add a record',()=>openRecord(p),true)}else if(!p.lacking.length)add('Start',b=>moveTo(p,'paper',b),true)
  add('Change',()=>openPlan(p));if(p.stage==='idea')add('Park',b=>moveTo(p,'parked',b));if(p.stage==='parked')add('Back to ideas',b=>moveTo(p,'idea',b));add('End',()=>openEnd(p))
 }
 if(!p.own)fold.append(el('p','This one is written in Atlas’s own files and cannot be changed here.'))
 if(!tested&&acts.children.length)card.append(acts)
 if(p.own&&p.started){card.held=el('div','');fillRecords(card.held,p);fold.append(card.held)}
 return card
}
function drawPlans(){
 const d=plans.data
 if(!d){plansBox.replaceChildren(el('p',plans.lost?'Your experiments could not be read. '+plans.lost:'Loading your experiments…'),...(plans.lost?[action('Try again',loadPlans)]:[]));return}
 let v=plans.views
 if(!v){
  v=plans.views={note:el('p',''),again:el('button','Read again'),add:el('button','New experiment'),told:el('p',''),list:el('div','')};v.plan=planForm();v.record=recordForm();v.end=endForm()
  const split=el('div',''),left=el('div',''),right=el('div','');split.className='split';v.told.role='status';v.told.tabIndex=-1;v.again.type=v.add.type='button';v.again.onclick=loadPlans;v.add.className='primary check';v.add.onclick=()=>openPlan()
  left.append(v.add,v.plan.f.box,v.record.f.box,v.end.f.box);right.append(v.told,v.list);split.append(right,left);plansBox.replaceChildren(v.note,v.again,jobRowOf(jobButton('Compare ways to earn',()=>goIncome('Compare'))),split)
 }
 v.note.textContent=plans.lost?'Read at '+plans.read+'. Not updated, so this may be old. '+plans.lost:'Paper only · No purchases'
 v.again.hidden=!plans.lost
 const tested=testedPlan(d.experiments),rank=p=>p===tested?-1:PLANORDER.indexOf(p.stage)
 keepPlace(v.list,()=>v.list.replaceChildren(...[...d.experiments].sort((a,b)=>rank(a)-rank(b)).map(p=>planCard(p,p===tested))),v.told)
}
// ─── Surplus auctions ───────────────────────────────────────────────────────
async function loadLots(){
 const current=session,mine=++lots.asked,old=()=>current!==session||mine!==lots.asked
 clearTimeout(lots.timer)
 try{const d=await api('auctions?today='+today(),undefined,false,10);if(old())return;if(!d.rules)throw Error('Atlas sent nothing to show.');lots.data=d;lots.lost='';lots.read=new Date().toLocaleTimeString()}
 catch(e){if(old())return;lots.lost=e.message}
 drawLots();showTag()
 if(lots.data?.running&&!lots.lost)lots.timer=setTimeout(()=>{if(current===session&&income.shown&&income.view==='Surplus auctions'&&tab==='Apps')loadLots()},3000)
}
function keyForm(){
 const f=gigForm('Turn the auctions on','Save key',async()=>{
  const current=session,key=n.value.trim();if(!key){n.focus();throw Error('Type the key first.')}
  try{await resaleWithin(api('auctions/key',{key}))}
  // The key is not kept for a second try. If the first one arrived after all, the list says so.
  catch(e){for(const k of [...pendingWrites.keys()])if(k.startsWith('auctions/key'))pendingWrites.delete(k);if(current===session)await loadLots();if(current===session&&lots.data?.on&&!lots.lost){lots.views.told.textContent='Atlas holds a key, but did not say that it is this one. To be sure, forget it and type yours again.';lots.views.told.focus();return}throw e}
  if(current!==session)return;n.value='';await loadLots();lots.views.told.textContent='The key is kept. Atlas reads the auctions now.';lots.views.told.focus()
 }),p=el('p','The government offers this list to programs, free. Get a key at '),a=el('a','api.data.gov'),n=gigField(f.fields,'Key from api.data.gov','password')
 a.href='https://api.data.gov/signup/';a.target='_blank';a.rel='noopener noreferrer';p.append(a,' with your email address and type it here. Atlas keeps it on this computer, never shows it again and leaves it out of backups.')
 n.autocomplete='off';n.maxLength=200;n.parentNode.className='wide';f.box.insertBefore?.(p,f.fields);f.end();f.empty=()=>{n.value=''};return f
}
function lotRules(){
 const f=gigForm('What to look for','Save choices',async()=>{
  const current=session,split=(v,by)=>v.split(by).map(x=>x.trim()).filter(Boolean),states=split(n.states.value.toUpperCase(),/[\s,;]+/),bad=states.find(s=>!/^[A-Z]{2}$/.test(s))
  if(bad){n.states.focus();throw Error('States: use two letters for each, such as TX, NM.')}
  try{await resaleWithin(api('auctions/rules',{revision:known,states,most_dollars:wholeOf(n.most,7),skip:split(n.skip.value,',')}))}
  catch(e){if(current!==session||e.status!==409)throw e;await loadLots();known=lots.data.rules.revision;throw Error('The choices were changed somewhere else, perhaps by your earlier try. What you typed is still here. Save again to keep it.')}
  if(current!==session)return
  const added=states.some(s=>!lots.data.rules.states.includes(s));edited=false;await loadLots();return 'Saved.'+(added&&lots.data.on?' Lots in a new state come with the next read.':'')
 }),n={},box=el('details','')
 n.states=resaleField(f.fields,'States, two letters each','',60,true);n.most=resaleField(f.fields,'Highest bid, $ (optional)','numeric',9);n.skip=resaleField(f.fields,'Skip lots with these words','',400,true);f.end()
 let known=0,edited=false;f.box.oninput=()=>{edited=true;f.said.textContent=''}
 const sum=el('summary','');box.append(sum,f.box)
 box.draw=r=>{
  sum.textContent=r.states.length?'Looking in '+r.states.join(', ')+(r.most_dollars!=null?', up to '+dollarsOnly(r.most_dollars):''):'What to look for: no state chosen yet'
  if(!edited&&r.revision!==known){if(!known)box.open=!r.states.length;known=r.revision;n.states.value=r.states.join(', ');n.most.value=r.most_dollars??'';n.skip.value=r.skip.join(', ')}
 }
 return box
}
const dollarsOnly=v=>'$'+v.toLocaleString('en-US')
function outLink(text,href,name){const a=el('a',text);a.className='look';a.href=href;a.target='_blank';a.rel='noopener noreferrer';a.referrerPolicy='no-referrer';a.ariaLabel=text+': '+name;return a}
function lotRow(l,over){
 const row=item(l.name,l.bid==null?'No bid seen':over?'Last bid seen '+usd(l.bid):usd(l.bid),[l.city&&l.city+', '+l.state||l.state,l.ends?(over&&l.ends<today()?'ended ':'ends ')+dayText(l.ends):'no end day given',many(l.bidders,'bidder'),l.reserve&&'reserve '+usd(l.reserve)].filter(Boolean).join(' · '),
  over?(l.listed?'':'No longer listed. ')+'Last seen '+ago(l.last_seen)+'. The final price is not known.':''),acts=el('div','')
 acts.className='acts';if(l.url)acts.append(outLink('Open the listing',l.url,l.name));acts.append(outLink('Look up sold prices',soldItems(l.name),l.name))
 if(!over){
  const b=el('button',l.aside?'Put back':'Set aside');b.type='button';b.ariaLabel=b.textContent+': '+l.name;acts.append(b)
  b.onclick=async()=>{
   const current=session,v=lots.views;b.disabled=true;v.told.textContent=''
   try{await resaleWithin(api('auctions/aside',{id:l.id,aside:!l.aside},true));if(current!==session)return;const idle=[b,document.body,null].includes(document.activeElement);await loadLots();if(current!==session)return;v.told.textContent=(l.aside?'Put back: ':'Set aside: ')+l.name;if(idle)v.told.focus()}
   catch(e){if(current===session){v.told.textContent=e.message;b.disabled=false}}
  }
 }
 row.append(acts);return row
}
// A fold stays as the owner left it when the list is drawn anew.
function foldAs(box,title){const open=lots.views.open;box.open=open.has(title);box.ontoggle=()=>{if(box.isConnected)box.open?open.add(title):open.delete(title)}}
function lotStatus(d){
 const box=el('div',''),good=d.good,last=d.last,open=good?Object.values(good.by_state).reduce((a,b)=>a+b,0):0;box.className='host'
 box.append(el('h3',d.running?'Reading the auctions…':good?'Read '+ago(good.at):'Not read yet'))
 if(last&&!last.ok)box.append(el('p','The last read, '+ago(last.at)+', failed. '+last.why+'.'))
 if(good){
  box.append(el('p',many(open,'open lot')+' in the country, '+d.counts.shortlist+' on your shortlist.'+(good.unread?' '+many(good.unread,'lot')+' could not be read.':'')))
  const more=el('details','');foldAs(more,'by state');more.append(el('summary','Open lots by state'),facts(Object.entries(good.by_state).sort((a,b)=>b[1]-a[1])));box.append(more)
 }
 const read=el('button','Read now'),drop=el('button','Forget the key'),acts=el('div','');acts.className='acts';read.type=drop.type='button';read.disabled=d.running
 const press=(b,path,said)=>b.onclick=async()=>{const current=session,v=lots.views;b.disabled=true;v.told.textContent='';try{await api(path,{},true);if(current!==session)return;await loadLots();if(current===session){v.told.textContent=said;v.told.focus()}}catch(e){if(current===session){v.told.textContent=e.message+(path.endsWith('read')&&d.read_from&&e.status===429?' From '+ago(d.read_from)+'.':'');b.disabled=false}}}
 press(read,'auctions/read','Atlas reads the auctions now.');press(drop,'auctions/forget','The key is forgotten and nothing more is read. The lots stay.');acts.append(read,drop);if(d.on)box.append(acts);else box.append(el('p','Off. Nothing more is read without a key.'))
 return box
}
function drawLots(){
 const d=lots.data
 if(!d){lotsBox.replaceChildren(el('p',lots.lost?'The surplus auctions could not be read. '+lots.lost:'Loading the surplus auctions…'),...(lots.lost?[action('Try again',loadLots)]:[]));return}
 let v=lots.views
 if(!v){
  v=lots.views={note:el('p',''),again:el('button','Read again'),top:el('div',''),key:keyForm(),rules:lotRules(),told:el('p',''),list:el('div',''),open:new Set()}
  const split=el('div',''),left=el('div',''),right=el('div','');split.className='split';v.told.role='status';v.told.tabIndex=-1;v.again.type='button';v.again.onclick=loadLots;v.rules.className='rules'
  left.append(v.key.box,v.top);right.append(v.told,v.list);split.append(left,right);lotsBox.replaceChildren(v.note,v.again,split)
 }
 v.note.textContent=lots.lost?'Read at '+lots.read+'. Not updated, so this may be old. '+lots.lost:'Government surplus that anyone may bid on. Atlas only collects the list. It never bids.'
 v.again.hidden=!lots.lost;v.key.box.hidden=d.on;if(d.on)v.key.empty();v.rules.draw(d.rules)
 keepPlace(v.top,()=>v.top.replaceChildren(...(d.on||d.good||d.last?[lotStatus(d)]:[])),v.told)
 const c=d.counts,left=[c.bid_too_high&&many(c.bid_too_high,'lot')+' above your highest bid',c.skipped_words&&many(c.skipped_words,'lot')+' with a skipped word',c.not_open_yet&&many(c.not_open_yet,'lot')+' not open yet'].filter(Boolean),more=(all,n)=>all.length<n?[el('p','The first '+all.length+' of '+n+'.')]:[]
 const folded=(title,rows,n,over)=>{const box=el('details','');box.className='host';foldAs(box,title);box.append(el('summary',title+': '+n),...rows.map(l=>lotRow(l,over)),...more(rows,n));return n?[box]:[]}
 const list=el('div','');list.className='host'
 list.append(el('h3','Shortlist, soonest end first'),...d.shortlist.map(l=>lotRow(l)),...more(d.shortlist,c.shortlist),...(d.shortlist.length?[]:[el('p',!d.rules.states.length?'Choose at least one state first, under Settings.':!d.good?'Nothing is read yet.':'No open lot fits your choices.')]),...(left.length?[el('p','Left out: '+left.join(', ')+'.')]:[]))
 keepPlace(v.list,()=>v.list.replaceChildren(list,...folded('Set aside',d.aside,c.aside),...folded('Over',d.over,c.over,true)),v.told)
 drawIncomeSet()
}
function forgetIncome(){
 income.shown=false;income.view='Experiments';income.tabs=income.body=null;clearTimeout(lots.timer);sheet.now=null;sheet.typed=false
 for(const box of [incomeBox,plansBox,lotsBox,incomeSet,setForms,labBox])box.replaceChildren()
 forgetWeigh();clearTimeout(lab.timer);lab.asked++;Object.assign(lab,{data:null,lost:''})
 plans.asked++;lots.asked++;Object.assign(plans,{data:null,read:'',lost:'',views:null,open:new Set(),records:new Map()});Object.assign(lots,{data:null,read:'',lost:'',views:null})
 for(const k of [...pendingWrites.keys()])if(k.startsWith('auctions/key'))pendingWrites.delete(k)
}
