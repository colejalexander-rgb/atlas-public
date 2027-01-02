// Three ways to earn on paper, and the way from a role to its cash (INCOME-08). Atlas does the sums. Only a press puts
// a figure into the Finance what-if, which keeps nothing: no hoped-for money reaches the records.
const compareBox=el('div',''),weigh={data:null,lost:'',read:'',asked:0,views:null},journey={role:null,trying:false,earn:null}
compareBox.id='compare'
const SIDES={experiment:'An experiment you have',gig:'Temporary gig work',idea:'A service or software idea'}
const CHOICE=[['','Not decided'],['go','Go on'],['wait','Wait'],['drop','Drop']]
const STATE={comparable:'Comparable',inconclusive:'Inconclusive',blocked:'Blocked'}
async function loadWeigh(){
 const current=session,mine=++weigh.asked,old=()=>current!==session||mine!==weigh.asked
 try{const d=await api('income/compare?today='+today(),undefined,false,10);if(old())return;if(!d.slots)throw Error('Atlas sent nothing to show.');weigh.data=d;weigh.lost='';weigh.read=new Date().toLocaleTimeString();dropStale(d)}
 catch(e){if(old())return;weigh.lost=e.message}
 drawWeigh()
}
const dollarsOf=c=>c<0?'-'+usd(-c):usd(c)
function sideShown(s){
 const lines=[],g=s.recorded,x=s.experiment
 if(s.state==='comparable')lines.push(el('p',dollarsOf(s.net)+' left after costs, '+dollarsOf(s.hourly)+' an hour of your time, before tax. On paper only.'))
 lines.push(...s.why.map(t=>el('p',t)))
 if(g)lines.push(el('p','GigCheck: '+many(g.shifts,'shift')+' since '+dayText(g.since)+', '+dollarsOf(g.hourly)+' an hour after car costs, before tax.'+(s.from_shifts?' The figures above use this.':'')))
 if(x)lines.push(el('p','Its own record: '+x.answer+', '+x.why+'.'+(x.hourly==null?'':' '+dollarsOf(x.hourly)+' an hour on its records.')))
 if(s.revision)lines.push(el('p','Your choice: '+CHOICE.find(([v])=>v===s.choice)[1].toLowerCase()+'.'+(s.choice==='go'&&s.state==='blocked'?' A stop rule has failed since you chose it.':'')))
 if(s.state==='comparable'&&s.net>0&&!s.preview)lines.push(el('p','Write the days to first money to preview it in Finance.'))
 if(s.old)lines.push(el('p','Typed '+many(s.old,'day')+' ago. Check that it still holds.'))
 const rows=[['Evidence that someone pays',s.demand],['Days to first money',s.first_days],['Your time, minutes',s.minutes],['Money it would bring in',s.money==null?null:dollarsOf(s.money)],['Costs',s.costs==null?null:dollarsOf(s.costs)],['Uncertainty',s.uncertainty],['Next free test',s.next_test],['Stop rule',s.stop_if]]
 if(s.revision){const more=el('details','');more.className='rules';more.append(el('summary','What is written down'),facts(rows.map(([k,v])=>[k,v===null||v===''?'not written':v])));lines.push(more)}
 return lines
}
function sideCard(slot){
 const card=el('div',''),head=el('div',''),title=el('h3',SIDES[slot]),state=el('span',''),name=el('b',''),body=el('div',''),acts=el('div',''),fold=el('details',''),sum=el('summary','')
 card.className='host plan';fold.className='rules';head.className='head';state.className='standing';head.append(title,state);acts.className='acts'
 let known=-1,edited=false,shown
 // What was filled in, so that after a change made elsewhere the fields nobody touched here take the new values.
 const held=s=>({plan:s.plan,name:s.name,demand:s.demand,uncertainty:s.uncertainty,next_test:s.next_test,stop_if:s.stop_if,choice:s.choice,first_days:String(s.first_days??''),minutes:String(s.minutes??''),money:inDollars(s.money),costs:inDollars(s.costs),stop_met:s.stop_met}),was={}
 const fill=(s,all)=>{for(const [k,value] of Object.entries(held(s))){const x=n[k];if(!x)continue;const at=k==='stop_met'?'checked':'value';if(all||x[at]===was[k])x[at]=value;was[k]=value}}
 const f=gigForm('Write it down','Save',async()=>{
  const current=session,body={revision:known,stop_met:n.stop_met.checked,choice:n.choice.value,checked:seen.checked}
  for(const k of ['plan','name','demand','uncertainty','next_test','stop_if'])body[k]=n[k]?n[k].value.trim():''
  body.first_days=wholeOf(n.first_days,3);body.minutes=wholeOf(n.minutes,5);body.money=centsOf(n.money,0);body.costs=centsOf(n.costs,0)
  try{await resaleWithin(api('income/compare/'+slot+'?today='+today(),body))}
  catch(e){
   if(current!==session)return
   if(e.lost)throw Error('Atlas did not answer. What you typed is still here. Try again.')
   if(e.status!==409)throw e
   await loadWeigh();const now=weigh.data.slots.find(s=>s.slot===slot)
   if(now.revision===known)throw e
   fill(now,false);known=now.revision;throw Error('This was changed somewhere else, perhaps by your earlier try. What you typed is still here. Save again to keep it.')
  }
  if(current!==session)return
  edited=false;seen.checked=false;await loadWeigh();return weigh.lost?'Saved. It could not be read again yet.':'Saved.'
 }),n={},b=f.fields
 if(slot==='experiment')n.plan=choice(b,'Which experiment',['','Choose'])
 n.name=resaleField(b,slot==='experiment'?'Name (empty uses the experiment’s)':'Name','',120,true);n.demand=longField(b,'Evidence that someone pays')
 n.money=resaleField(b,'Money it would bring in, $','decimal',12);n.costs=resaleField(b,'Costs, $','decimal',12);n.minutes=resaleField(b,'Your time, minutes','numeric',5);n.first_days=resaleField(b,'Days to first money','numeric',3)
 n.uncertainty=longField(b,'What is uncertain');n.next_test=longField(b,'Next free test');n.stop_if=longField(b,'Stop rule')
 const l=el('label',''),t=el('input','');t.type='checkbox';l.className='tick wide';l.append(t,el('span','The stop rule has been met'));b.append(l);n.stop_met=t
 const again=el('label',''),seen=el('input','');seen.type='checkbox';again.className='tick wide';again.append(seen,el('span','I checked these figures again today'));b.append(again)
 n.choice=choice(b,'Your choice',...CHOICE)
 if(slot==='gig')b.append(el('p','Leave money and costs empty to use your GigCheck shifts.'))
 f.end();f.box.oninput=f.box.onchange=()=>{edited=true;f.said.textContent=''}
 fold.append(sum,f.box);card.append(head,name,body,acts,fold)
 card.draw=(s,experiments)=>{
  sum.textContent=s.revision?'Change: '+SIDES[slot]:'Write it down: '+SIDES[slot]
  state.textContent=STATE[s.state];state.className='standing'+(s.state==='blocked'?' hot':s.state==='comparable'?' good':'');name.textContent=s.name||'Nothing written yet'
  const said=JSON.stringify(s)
  if(said!==shown){
   shown=said;const atPreview=acts.contains?.(document.activeElement)
   body.replaceChildren(...sideShown(s))
   const go=s.preview&&jobButton('Preview in Finance',()=>previewCash(shownSide(slot)));if(go)go.ariaLabel='Preview in Finance: '+SIDES[slot]
   acts.replaceChildren(...(go?[go]:[]));if(atPreview)(go||sum).focus({preventScroll:true})
  }
  // The list of experiments changes without this place changing.
  const names=JSON.stringify(experiments)
  if(n.plan&&names!==n.plan.listed){const chosen=known<0?s.plan:n.plan.value;n.plan.listed=names;n.plan.replaceChildren(option('','Choose'),...experiments.map(e=>option(e.id,e.name)));n.plan.value=chosen}
  if(edited||s.revision===known)return
  known=s.revision;fill(s,true)
 }
 return card
}
const shownSide=slot=>weigh.data.slots.find(s=>s.slot===slot)
function drawWeigh(){
 const d=weigh.data
 if(!d){compareBox.replaceChildren(el('p',weigh.lost?'The comparison could not be read. '+weigh.lost:'Loading the comparison…'),...(weigh.lost?[action('Try again',loadWeigh)]:[]));return}
 let v=weigh.views
 if(!v){
  v=weigh.views={note:el('p',''),again:el('button','Read again'),back:el('div',''),cards:Object.keys(SIDES).map(sideCard)}
  const list=el('div','');list.className='split';v.again.type='button';v.again.onclick=loadWeigh;list.append(...v.cards);compareBox.replaceChildren(v.note,v.again,v.back,list)
 }
 v.note.textContent=weigh.lost?'Read at '+weigh.read+'. Not updated, so this may be old. '+weigh.lost:'Paper only. No hoped-for money is counted in your cash.'
 v.again.hidden=!weigh.lost
 v.back.replaceChildren(jobRowOf(jobButton('Back to experiments',()=>turnTo('Experiments')),...(journey.role?[backToRole()]:[])))
 d.slots.forEach((s,i)=>v.cards[i].draw(s,d.experiments))
}
// ─── The way from a role to its cash, and back ──────────────────────────────
// A press that changes the page keeps the keyboard at the open view.
function turnTo(view){goIncome(view);[...income.tabs.children].find(b=>b.ariaCurrent==='true')?.focus()}
const backToRole=()=>jobButton('Back to the role: '+flat(journey.role.title),()=>goNeed({kind:'job',id:journey.role.id}))
function openWhatIf(){goApp('Finance',()=>fin.data?.records&&fin.whatifOpen?fin.whatifOpen():null)}
function openWeigh(){
 income.view='Compare';if(income.tabs)drawIncome();loadWeigh()
 goApp('Income experiments',()=>{const h=weigh.views&&compareBox.querySelector('h3');if(h)h.tabIndex=-1;return h||null})
}
// The posting's own button. Only its pay as listed is shown in Finance, and nothing of Finance comes back.
function tryPay(o,p){
 const b=jobButton('Try its pay in Finance',()=>{if(journey.role?.id!==hunt.open)for(const k of ['amount','each','first','every','keep'])delete fin.whatif?.[k]
  journey.role={id:hunt.open,title:o.title,company:o.company,pay:p.pay};journey.trying=true
  const draft=fin.whatif??={};draft.income='pay';openWhatIf()},'try pay')
 return b
}
// One earning, in place of any before it, so that a second press does not count it twice.
function previewCash(s){
 const when=new Date();when.setDate(when.getDate()+Math.max(1,s.preview.days))
 journey.earn={slot:s.slot,name:s.name,cents:s.preview.cents};Object.assign(fin.whatif??={},{extra:(s.preview.cents/100).toFixed(2),from:localDay(when.getTime()),often:'once',last:''});openWhatIf()
}
// A place that is blocked or corrected after its preview takes its earlier figure out of the what-if.
function dropStale(d){
 const e=journey.earn,s=e&&d.slots.find(s=>s.slot===e.slot);if(!e||s?.preview?.cents===e.cents)return
 for(const k of ['extra','from','often','last'])delete fin.whatif?.[k]
 journey.earn=null;fin.whatifOpen?.()
}
// What the what-if card says about where its figures came from, only while they are in it.
function journeyMarks(){
 const r=journey.role,e=journey.earn,held=fin.whatif||{},out=[]
 if(r&&journey.trying&&held.income==='pay')out.push(el('p','Trying pay for '+flat(r.title)+' at '+flat(r.company)+'. Pay listed: '+flat(r.pay||'not given')+'. Type what you would take home and your first payday.'))
 if(e&&held.extra)out.push(el('p','Temporary earnings started from “'+flat(e.name)+'” on paper, '+dollarsOf(e.cents)+' before tax. Lower them for tax, and leave them out if that money is already in your balance or saved income.'))
 return out
}
const journeyLinks=()=>jobRowOf(jobButton('Compare ways to earn meanwhile',openWeigh),...(journey.role?[backToRole()]:[]))
function forgetWeigh(){weigh.asked++;Object.assign(weigh,{data:null,lost:'',read:'',views:null});Object.assign(journey,{role:null,trying:false,earn:null});fin.whatifOpen=null;compareBox.replaceChildren()}
