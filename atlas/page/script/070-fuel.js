// The Usage page (FUEL-02 v2). One card for each provider, one line of cost, then two folds: what agents did, and what
// the owner adds or changes. The fuel gauge measures and decides in Atlas; the page only words it. A card and its
// settings are made once and only their figures are renewed, so "now" stays true and nothing being typed is lost.
const fuelBox=el('div',''),cardBox=el('div',''),costBox=el('div',''),fuelCards=new Map(),gauges=new Map()
const fold=(title,...inside)=>{const box=el('details',''),body=el('div','');box.append(el('summary',title),body,...inside);return {box,body}}
const workFold=fold('Agent work'),costFold=fold('How the cost adds up'),readingBox=el('div',''),gaugeBox=el('div',''),entryBox=el('div','')
const addFold=fold('Add or change',readingBox,usageForms,gaugeBox,entryBox)
cardBox.className='cards';workFold.box.className=addFold.box.className='fold'
const pct=v=>v==null?'unknown':(Math.round(v*10)/10)+'%',soon=t=>new Date(t*1000).toLocaleString([],{weekday:'short',month:'short',day:'numeric',hour:'numeric',minute:'2-digit'})
const readAgo=t=>{const m=Math.max(0,Math.floor((Date.now()-new Date(t))/60000));return m<1?'just now':m<60?many(m,'minute')+' ago':m<2880?many(Math.floor(m/60),'hour')+' ago':many(Math.floor(m/1440),'day')+' ago'}
function showFuel(data,why){
 if(why){for(const c of fuelCards.values()){c.figures.replaceChildren(el('p',why));c.more.body.replaceChildren()};return}
 if(!fuelBox.children.length)fuelBox.append(el('h2','Allowance left'),cardBox)
 const owner=data.identity.scopes.includes('owner')
 for(const g of data.fuel){
  let c=fuelCards.get(g.provider)
  if(!c){c=fuelCard(g.provider);fuelCards.set(g.provider,c);cardBox.append(c.card)}
  fuelFigures(c,g,(data.costs||[]).find(x=>x.provider===g.provider)||{},data)
  if(!owner)continue
  let k=gauges.get(g.provider)
  if(!k){k=gaugeSettings(g.provider);gauges.set(g.provider,k);gaugeBox.append(k.box)}
  k.renew(g)
 }
}
function fuelCard(name){
 const card=el('div',''),figures=el('div',''),more=fold('Details of the gauge');card.className='fuel';card.append(el('h3',name),figures,more.box)
 return {card,figures,more}
}
// Whether it lasts, in one sentence. Only what Atlas worked out is said.
function lasts(g,left){
 if(left===0)return 'Used up until the reset.'
 if(g.pace_pct_per_day==null)return 'Not enough readings yet to say if it lasts.'
 const t=g.runs_out_at_epoch
 if(t)return (t*1000<Date.now()?'Should have run out ':'Runs out ')+soon(t)+' at this week\'s pace.'
 return g.kept_pct!=null?'Lasts until the reset at this week\'s pace.':'A new reading is needed to say if it lasts.'
}
// Everything that holds agents back from this provider now: the stop switch, its own switch and pause, paused heavy jobs and
// the modes (AI jobs are heavy), the automatic hold and the gauge.
function holds(g,data){
 const p=(data.providers||[]).find(x=>x.name===g.provider),out=[]
 if(data.controls?.stopped)out.push('All work is stopped.')
 if(p?.paused)out.push('Paused: '+p.detail+(p.resets_at_epoch?'. Resets '+soon(p.resets_at_epoch):'')+'. '+(data.identity.scopes.includes('owner')?'You have':'The owner has')+' to resume it under Work, Providers.')
 if(p&&!p.enabled)out.push('Switched off under Work, Providers.')
 if(data.controls?.heavy?.paused)out.push('Heavy jobs are paused under Work, and AI jobs are heavy.')
 if(data.modes?.mode==='gaming')out.push('Heavy jobs wait while Gaming is on.')
 if(data.modes?.mode==='maintenance')out.push('Only maintenance starts now.')
 if(data.presence?.enabled&&data.presence.holds)out.push('Automatic hold: '+data.presence.holds+(data.presence.returns_epoch?'. Until '+soon(data.presence.returns_epoch)+' at the earliest':'')+'.')
 // The card already says in large figures what is left, and the reason goes on from there.
 if(g.enabled&&!g.may_start)out.push(g.why.replace(/^[\d.]+% of the week is left\. /,'')+'. '+(g.opens_at_epoch?'The gauge opens '+soon(g.opens_at_epoch)+' at the earliest, with a reading less than an hour old.':'The gauge opens after a new reading.'))
 return out
}
function fuelFigures(c,g,cost,data){
 const left=cost.allowance_left_pct,reset=cost.resets_at_epoch||g.resets_at_epoch,blocked=holds(g,data),held=g.enabled&&g.kept_pct!=null
 const big=el('p',left==null?'Left: unknown':pct(left)+' left'),out=[big];big.className='left'
 // Right under the figure, so both cards answer it on a phone's first screen.
 const when=el('p',(reset?'Resets '+soon(reset)+'. ':'Reset time unknown. ')+(left==null?'':lasts(g,left)))
 if(left!=null){
  const bar=el('div',''),part=(name,size)=>{const n=el('i','');n.className=name;n.style.width=Math.max(0,Math.min(100,size))+'%';bar.append(n)}
  bar.className='week-bar';bar.role='img';bar.ariaLabel=pct(left)+' of the week was left at the last reading.'+(held?' '+pct(g.kept_pct)+' is kept for you, and agents may use '+pct(g.usable_pct)+'.':'')
  out.push(when,bar)
  if(held){const key=el('p','Solid: kept for you. Striped: agents may use it.');key.className='key';part('kept',Math.min(g.kept_pct,left));part('usable',g.usable_pct);out.push(key)}
  else part('rest',left)
 }
 const read=cost.allowance_read_at,old=read&&Date.now()-new Date(read)>36e5
 if(left==null)out.push(when)
 const state=el('p',blocked.length?'Agents may not start':'Agents may start');state.className='state '+(blocked.length?'unhealthy':'running')
 const gauge=!g.enabled?'The gauge is off and holds nothing back.':!g.may_start?'':blocked.length?'The gauge itself does not hold them back.':g.why+'.'
 const since=g.enabled&&g.may_start&&g.jobs_since_reading?many(g.jobs_since_reading,'job')+' since the reading '+(g.jobs_since_reading===1?'counts':'count')+' as '+pct(g.jobs_since_reading*g.job_counts_as_pct)+' of the week.':''
 out.push(state,...[...blocked,gauge,data.modes?.mode==='idle'&&!blocked.length?'In Idle, AI jobs start one a minute.':'',since].filter(Boolean).map(t=>el('p',t)),
  el('p',!read?'No reading of what is left yet.':left==null?'The week has reset since the last reading, '+readAgo(read)+'.':'Read '+readAgo(read)+(old?', so it may be out of date.':'.')))
 c.figures.replaceChildren(...out)
 // A figure that was never measured is left out.
 const told=g.enabled&&!g.may_start&&g.why.includes(' is kept for the owner')      // then the reason holds this figure
 c.more.body.replaceChildren(facts([...(held&&!told?[['Kept for you now',pct(g.kept_pct)]]:[]),...(held&&g.may_start&&blocked.length?[['The gauge lets agents use',pct(g.usable_pct)]]:[]),
  ...(g.job_counts_as_pct==null?[]:[['A job counts as',pct(g.job_counts_as_pct)+(g.job_pct!=null?'. Measured '+pct(g.job_pct)+' over '+many(g.jobs_measured,'job')+', plus a margin':', a guess until 5 are measured')]]),
  ...(g.owner_pct_per_day==null?[]:[['You use in a day',pct(g.owner_pct_per_day)]]),...(g.left_at_reset_pct==null?[]:[['Left at the reset, without agents',pct(g.left_at_reset_pct)]])]))
}
function gaugeSettings(name){
 const box=el('div',''),KEPT={keep_early:'More than 3 days before the reset, %',keep_middle:'3 days to 1 day before, %',keep_last:'The last day, %'},fields={},form=el('details',''),refused=el('p',''),note=el('p','')
 let g=null,typed=false
 const send=more=>api('fuel/'+name,{revision:g.revision,enabled:g.enabled,...Object.fromEntries(Object.keys(KEPT).map(k=>[k,g[k]])),...more})
 // Said beside the button too, because the usual place is at the top of the page.
 const said=(where,work)=>async()=>{where.textContent='';try{await work()}catch(e){where.textContent=e.message;throw e}}
 const turn=action('Switch the gauge',said(refused,()=>send({enabled:!g.enabled}))),fill=()=>{for(const k in KEPT)fields[k].value=g[k];typed=false;note.textContent=''}
 box.className='gauge';form.className='kept';refused.role=note.role='status';form.append(el('summary','What is kept for you on '+name));form.oninput=()=>{typed=true}
 for(const k in KEPT){const l=el('label',KEPT[k]),n=el('input','');n.type='number';n.min=0;n.max=100;n.step='any';n.className='field';l.append(n);form.append(l);fields[k]=n}
 form.append(action('Save for '+name,said(note,async()=>{
  const kept=Object.fromEntries(Object.entries(fields).map(([k,n])=>[k,String(n.value).trim()]))
  if(Object.values(kept).some(v=>v===''||!(+v>=0&&+v<=100)))throw Error('Each amount must be a number from 0 to 100.')
  for(const n of Object.values(fields))n.disabled=true
  try{await send(Object.fromEntries(Object.entries(kept).map(([k,v])=>[k,+v])));typed=false}finally{for(const n of Object.values(fields))n.disabled=false}
 })),note)
 box.append(turn,refused,form)
 return {box,renew:now=>{
  const other=g&&Object.keys(KEPT).some(k=>g[k]!==now[k]);if(g&&g.revision!==now.revision)refused.textContent='';g=now
  turn.textContent=(g.enabled?'Switch off':'Switch on')+' the gauge for '+name
  if(!typed)fill();else if(other)note.textContent='These amounts were changed elsewhere meanwhile. Saving keeps what is typed here.'
 }}
}
// One line of cost for the month across providers, and what came of it. How it adds up is folded.
function showCost(data){
 const x=data.compare;costBox.replaceChildren();if(!x)return
 const c=x.combined,month=new Date(x.month+'-15T12:00:00').toLocaleString([],{month:'long'}),whole=c.subscription_cents!=null
 const line=el('p','Subscriptions in '+month+': '+(whole?usd(c.subscription_cents):x.providers.map(p=>p.provider+' '+usd(p.subscription_cents)).join(' · ')));line.className='cost'
 costBox.append(line,el('p',many(c.accepted,'accepted feature')+' this month'+(c.mixed?', '+c.mixed+' of them shared between providers':'')+(c.cost_per_feature_cents==null?'':', '+usd(c.cost_per_feature_cents)+' each')+'.'),costFold.box)
 costFold.body.replaceChildren(el('p','From costs typed in by hand. A payment is spread evenly over the days it covers.'),...x.providers.map(p=>{
  const s=(data.costs||[]).find(y=>y.provider===p.provider)||{}
  return item(p.provider,whole?usd(p.subscription_cents):'',
   s.cost_cents==null?'No cost typed in.':'Last payment typed in: '+usd(s.cost_cents)+' for '+day(s.period_start)+' to '+day(s.period_end),
   s.cost_per_feature_cents==null?'':'In that time: '+many(s.accepted_in_period,'accepted feature')+', '+usd(s.cost_per_feature_cents)+' each',
   p.api_equivalent_cents==null?'':'The same work paid by use would be about '+usd(p.api_equivalent_cents)+' ('+many(p.typed_entries,'typed entry','typed entries')+'). An estimate, not money spent.')
 }))
}
function showWork(data,owner){
 const out=[],u=data.usage_log,x=data.compare
 out.push(...(data.usage.length?usageTotals(data.usage):[el('p','No attempts recorded.')]))
 if(x){
  out.push(el('h3','This month'))
  for(const p of x.providers){
   const s=(data.costs||[]).find(y=>y.provider===p.provider)||{},efforts=Object.entries(s.efforts||{}).map(([k,n])=>k+' × '+n).join(', '),h=(s.blocked_seconds||0)/3600
   out.push(item(p.provider,many(p.attempts,'attempt'),p.failed+' failed · '+many(p.retries,'retry','retries')+' · '+p.rework+' reworked · '+p.accepted_alone+' accepted on its own',
    h?'Paused '+(h<.1?'under 0.1':h.toFixed(1))+' hours in the last 30 days':'',efforts&&'Effort of all attempts: '+efforts))
  }
 }
 if(u)out.push(...usageByTask(u))
 workFold.body.replaceChildren(...out,...(u&&!owner?usageEntries(u):[]))
}
function usagePage(data){
 const owner=data.identity.scopes.includes('owner'),out=[]
 if(data.fuel){showFuel(data);out.push(fuelBox)}
 showCost(data);showWork(data,owner);out.push(costBox,workFold.box)
 if(!owner)return out
 // Made once, so Refresh cannot empty what is half filled.
 if(!readingBox.children.length)readingBox.append(readingForm((data.costs||[]).map(c=>c.provider)))
 if(!usageForms.children.length)usageForms.append(usageForm(),fileUsage())
 entryBox.replaceChildren(...(data.usage_log?usageEntries(data.usage_log,true):[]))
 return [...out,addFold.box]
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
function forgetFuel(){for(const b of [fuelBox,cardBox,costBox,readingBox,gaugeBox,entryBox,workFold.body,costFold.body])b.replaceChildren();workFold.box.open=addFold.box.open=costFold.box.open=false;fuelCards.clear();gauges.clear()}
