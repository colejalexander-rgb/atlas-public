// The fuel gauge. Atlas measures and decides; the page only words it. A card is made once and only its figures are
// renewed, at every check, so "now" stays true and nothing that is being typed is lost.
const fuelBox=el('div',''),readingBox=el('div',''),fuelCards=new Map()
const pct=v=>v==null?'unknown':(Math.round(v*10)/10)+'%',at=t=>t==null?'unknown':new Date(t*1000).toLocaleString()
function showFuel(fuel,costs,owner,why){
 if(why){for(const c of fuelCards.values())c.figures.replaceChildren(el('p',why));return}
 if(!fuelBox.children.length)fuelBox.append(el('h2','Fuel gauge'),el('p','How much of each week agents may use, so it lasts until the reset. Simulated: only a pretend AI can run.'))
 for(const g of fuel){
  let c=fuelCards.get(g.provider)
  if(!c){c=fuelCard(g.provider,owner);fuelCards.set(g.provider,c);fuelBox.append(c.card)}
  c.figures.replaceChildren(...fuelFigures(g,costs.find(c=>c.provider===g.provider)?.allowance_left_pct));c.renew?.(g)
 }
}
function fuelFigures(g,left){
 const state=el('p',!g.enabled?'Off. It holds nothing back':g.may_start?'The gauge lets agents start':'The gauge holds agents back'),out=[state],held=g.enabled&&g.kept_pct!=null,out_at=g.runs_out_at_epoch
 state.className='state '+(!g.enabled?'off':g.may_start?'running':'unhealthy')
 if(g.enabled)out.push(el('p',g.why+'.'))
 if(held&&left!=null){
  const bar=el('div',''),key=el('p','Solid: kept for you. Striped: agents may use it. Empty: used, set aside for jobs since the reading, or too little for a job.'),part=(name,size)=>{const n=el('i','');n.className=name;n.style.width=Math.max(0,Math.min(100,size))+'%';bar.append(n)}
  bar.className='week-bar';bar.role='img';bar.ariaLabel=pct(left)+' of the week was left at the last reading. '+pct(g.kept_pct)+' is kept for you, and agents may use '+pct(g.usable_pct)+'.'
  key.className='key';part('kept',Math.min(g.kept_pct,left));part('usable',g.usable_pct);out.push(bar,key)
 }
 out.push(facts([['Left at the last reading',pct(left)],...(held?[['Kept for you now',pct(g.kept_pct)],['Agents may use now',pct(g.usable_pct)]]:[]),['Week resets',at(g.resets_at_epoch)],
  ['A job counts as',pct(g.job_counts_as_pct)+(g.job_pct!=null?'. Measured '+pct(g.job_pct)+' over '+many(g.jobs_measured,'job')+', plus a margin':', a guess until 5 are measured')],
  ['You use in a day',g.owner_pct_per_day==null?'not measured yet':pct(g.owner_pct_per_day)],['Forecast at the reset, without agents',g.left_at_reset_pct==null?'not measured yet':pct(g.left_at_reset_pct)+' left'],
  ["At this week's pace",left===0?'used up':g.pace_pct_per_day==null?'not measured yet':out_at?(out_at*1000<Date.now()?'should have run out ':'runs out ')+at(out_at):g.resets_at_epoch?'lasts until the reset':'unknown'],
  ...(g.enabled&&!g.may_start?[['Agents may start again',g.opens_at_epoch?at(g.opens_at_epoch)+' at the earliest. It needs a reading less than an hour old by then':'after a new reading']]:[])]))
 return out
}
function fuelCard(name,owner){
 const card=el('div',''),figures=el('div','');card.className='fuel';card.append(el('h3',name),figures)
 if(!owner)return {card,figures}
 const KEPT={keep_early:'More than 3 days before the reset, %',keep_middle:'3 days to 1 day before, %',keep_last:'The last day, %'},fields={},form=el('details',''),refused=el('p',''),note=el('p','')
 let g=null,typed=false
 const send=more=>api('fuel/'+name,{revision:g.revision,enabled:g.enabled,...Object.fromEntries(Object.keys(KEPT).map(k=>[k,g[k]])),...more})
 // Said beside the button too, because the usual place is at the top of the page.
 const said=(where,work)=>async()=>{where.textContent='';try{await work()}catch(e){where.textContent=e.message;throw e}}
 const turn=action('Switch the gauge',said(refused,()=>send({enabled:!g.enabled}))),fill=()=>{for(const k in KEPT)fields[k].value=g[k];typed=false;note.textContent=''}
 form.className='kept';refused.role=note.role='status';form.append(el('summary','What is kept for you on '+name));form.oninput=()=>{typed=true}
 for(const k in KEPT){const l=el('label',KEPT[k]),n=el('input','');n.type='number';n.min=0;n.max=100;n.step='any';n.className='field';l.append(n);form.append(l);fields[k]=n}
 form.append(action('Save for '+name,said(note,async()=>{
  const kept=Object.fromEntries(Object.entries(fields).map(([k,n])=>[k,String(n.value).trim()]))
  if(Object.values(kept).some(v=>v===''||!(+v>=0&&+v<=100)))throw Error('Each amount must be a number from 0 to 100.')
  for(const n of Object.values(fields))n.disabled=true
  try{await send(Object.fromEntries(Object.entries(kept).map(([k,v])=>[k,+v])));typed=false}finally{for(const n of Object.values(fields))n.disabled=false}
 })),note)
 card.append(turn,refused,form)
 return {card,figures,renew:now=>{
  const other=g&&Object.keys(KEPT).some(k=>g[k]!==now[k]);if(g&&g.revision!==now.revision)refused.textContent='';g=now
  turn.textContent=(g.enabled?'Switch off':'Switch on')+' the gauge for '+name
  if(!typed)fill();else if(other)note.textContent='These amounts were changed elsewhere meanwhile. Saving keeps what is typed here.'
 }}
}
function readingForm(names){
 const box=el('details',''),form=el('div',''),fields={}
 box.append(el('summary','Add a reading'),form)
 const field=(key,label,type)=>{const l=el('label',label),n=el(type==='select'?'select':'input','');if(type!=='select')n.type=type;n.className='field';l.append(n);form.append(l);return fields[key]=n}
 field('provider','Provider','select').append(...names.map(n=>el('option',n)))
 field('left','Allowance left, %','number');field('resets','Resets at','datetime-local');field('short','Five-hour limit left, %','number');field('shortResets','Five-hour limit resets at','datetime-local');field('cost','Subscription cost, $','number');field('from','Paid from','date');field('to','Paid until','date')
 const when=v=>v?new Date(v).toISOString():null,amount=v=>v===''?null:+v
 form.append(el('p','Leave a box empty if you do not know. The reading is dated now.'),action('Save reading',async()=>{await api('costs/reading',{provider:fields.provider.value,observed_at:new Date().toISOString(),
  allowance_left_pct:amount(fields.left.value),resets_at:when(fields.resets.value),short_left_pct:amount(fields.short.value),short_resets_at:when(fields.shortResets.value),cost_cents:fields.cost.value===''?null:Math.round(+fields.cost.value*100),
  period_start:when(fields.from.value&&fields.from.value+'T00:00'),period_end:when(fields.to.value&&fields.to.value+'T00:00')},true);for(const k in fields)if(k!=='provider')fields[k].value='';box.open=false}))
 return box
}
function forgetFuel(){fuelBox.replaceChildren();readingBox.replaceChildren();fuelCards.clear()}
