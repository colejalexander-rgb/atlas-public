// Read only counters. Never send a session identifier, path or ledger row to Atlas.
function usagePreview(text,ledger){
 const rows=ledger?text.split(/\r?\n/).filter(s=>s.trim()).map(s=>JSON.parse(s)):JSON.parse(text).session
 if(!Array.isArray(rows)||!rows.length)throw Error()
 const groups=new Map(),seen=new Set(),other=new Map()
 function tokens(n){
  if(n==null)return null
  if(!Number.isSafeInteger(n)||n<0)throw Error()
  return n
 }
 for(const row of rows){
  const name=ledger?row.engine:row.agent
  if(typeof name!=='string'||!name.trim()||!('inputTokens' in row||'outputTokens' in row))throw Error()
  if(!ledger){
   if(typeof row.period!=='string'||!row.period)throw Error()
   const id=JSON.stringify([name,row.period])
   if(seen.has(id))throw Error()
   seen.add(id)
  }
  if(ledger&&'freshInput' in row&&typeof row.freshInput!=='boolean')throw Error()
  if(!['claude','codex'].includes(name)&&!other.has(name)){
   if(other.size>=100)throw Error()
   other.set(name,'Other assistant '+(other.size+1))
  }
  const key=other.get(name)||name
  const totals=groups.get(key)||[0,0,0,0,0]
  let input=tokens(row.inputTokens)
  const read=tokens(row.cacheReadTokens),write=tokens(ledger?row.cacheWriteTokens:row.cacheCreationTokens)
  // Harness usage-report.normalize: older Codex rows included cache hits in input.
  if(ledger&&key==='codex'&&row.freshInput!==true)
   input=input==null||read==null?null:tokens(input-read)
  const counts=[1,input,read,write,tokens(row.outputTokens)]
  groups.set(key,counts.map((n,i)=>n==null||totals[i]==null?null:tokens(n+totals[i])))
 }
 return [...groups]
}
function fileUsage(){
 const box=el('details',''),label=el('label','Choose a local report '),file=el('input',''),result=el('div','')
 file.type='file';file.className='field'
 file.accept='.json,.jsonl'
 label.append(file)
 result.setAttribute?.('aria-live','polite')
 box.append(el('summary','Compare local CLI usage'),el('p','Choose a ccusage session JSON or Harness ledger.jsonl up to 5 MiB. Only totals appear here. Nothing uploads or changes your allowance. Open one source at a time because records can overlap.'),label,result)
 const clear=el('button','Clear preview')
 let version=0
 clear.type='button'
 clear.onclick=()=>{version++;result.replaceChildren();file.value=''}
 file.onchange=async()=>{
  const current=++version,chosen=file.files[0]
  result.replaceChildren()
  if(!chosen)return
  try{
   if(chosen.size>5*1024*1024)throw Error()
   const ledger=/\.jsonl$/i.test(chosen.name),rows=usagePreview(await chosen.text(),ledger)
   if(current!==version)return
   const show=n=>n==null?'unknown':n.toLocaleString()
   result.append(el('p',(ledger?'Harness':'ccusage')+' · entire file · token counts only'),
    ...rows.map(([name,[n,input,read,write,output]])=>item(name,many(n,ledger?'turn':'session'),
     'Input '+show(input)+' · Cache reads '+show(read)+' · Cache writes '+show(write)+' · Output '+show(output))),clear)
  }catch{
   if(current===version)result.append(el('p','Cannot read this report. Use a complete session JSON or ledger.jsonl under 5 MiB.'),clear)
  }finally{if(current===version)file.value=''}
 }
 return box
}
function usageView(u,owner){
 const out=[el('h2','Usage by task'),el('p','Two separate counts: what you typed in from real sessions, and what agents did here. Missing figures read unknown.')]
 const line=(g,source)=>item(g.task+' · '+g.provider+(g.model?' · '+g.model:''),source,
  many(g.attempts,'attempt')+' · '+g.passed+' passed · '+g.failed+' failed · '+(g.accepted==null?'acceptance unknown':g.accepted?'accepted':'not accepted'),
  'Input '+count(g.fresh_tokens)+' · Cached '+count(g.cached_tokens)+' · Output '+count(g.output_tokens)+' · Minutes '+(g.duration_ms==null?'unknown':(g.duration_ms/60000).toFixed(1)))
 out.push(...u.typed.map(g=>line(g,'typed in')),...u.ledger.map(g=>line(g,g.simulated?'not a real AI':'real AI')))
 if(overview.older_tasks)out.push(el('p','The count by task leaves out '+many(overview.older_tasks,'older job')+'. The totals by provider hold every one.'))
 if(!u.typed.length&&!u.ledger.length)out.push(el('p','Nothing logged yet.'))
 for(const e of u.entries.slice(0,10)){
  out.push(item(e.task+' · '+e.provider,new Date(e.observed_at).toLocaleString(),'Result '+(e.outcome||'unknown')+' · effort '+(e.effort||'unknown')))
  if(owner)out.push(action('Remove entry '+e.id,()=>api('usage/'+e.id+'/remove',{})))
 }
 // Made once, so Refresh cannot empty what is half filled.
 if(owner){if(!usageForms.children.length)usageForms.append(usageForm(),fileUsage());out.push(usageForms)}
 return out
}
const usageForms=el('div',''),domainBox=el('div','')
function usageForm(){
 const box=el('details',''),form=el('div',''),fields={}
 box.append(el('summary','Add usage from a real session'),form)
 const field=(key,label,type,options)=>{const l=el('label',label),n=el(type==='select'?'select':'input','');if(type!=='select')n.type=type;else n.append(...options.map(o=>el('option',o)));n.className='field';l.append(n);form.append(l);return fields[key]=n}
 field('task','Task ID','text');field('provider','Assistant used','select',['claude','codex']);field('model','Model','text')
 field('outcome','Result','select',['unknown','passed','failed']);field('when','When','datetime-local')
 field('fresh','Fresh input tokens','number');field('cached','Cached input tokens','number');field('output','Output tokens','number');field('minutes','Minutes it ran','number')
 // One time per entry, from its first press on, so a retry after a lost answer is the same entry and not a second one. A refused one was not stored.
 let made=''
 const send=async()=>{
  made||=new Date().toISOString();for(const n of Object.values(fields))n.disabled=true
  try{await save()}catch(e){if(e.status<500)made='';throw e}finally{for(const n of Object.values(fields))n.disabled=false}
  made='';box.open=false;for(const [k,n] of Object.entries(fields))if(k!=='provider')n.value=k==='outcome'?'unknown':''
 }
 const number=v=>!v?null:Math.round(+v),text=v=>v?v.trim()||null:null
 const save=()=>api('usage',{task_id:fields.task.value,provider:fields.provider.value||'claude',model:text(fields.model.value),
  outcome:['passed','failed'].includes(fields.outcome.value)?fields.outcome.value:null,observed_at:fields.when.value?new Date(fields.when.value).toISOString():made,
  fresh_tokens:number(fields.fresh.value),cached_tokens:number(fields.cached.value),output_tokens:number(fields.output.value),duration_ms:fields.minutes.value?Math.round(fields.minutes.value*60000):null})
 form.append(el('p','Leave a box empty if you do not know it. An empty time means now.'),action('Save usage entry',send))
 return box
}
function historyView(hosts){
 const out=[el('h2','Host history'),el('p','Hourly readings by UTC day. Hours in a planned shutdown are left out.')]
 const figures=p=>'CPU '+(p.cpu_avg==null?'unavailable':p.cpu_avg+'%')+' · Memory '+(p.memory_avg==null?'unavailable':p.memory_avg+'%')+' · Disk peak '+(p.disk_max==null?'unavailable':p.disk_max+'%')+
  ' · Backup '+(p.backup_failed==null?'unavailable':p.backup_failed?'failed at least once':'no failures')
 const up=p=>p.up_pct==null?'unavailable':'reported up '+p.up_pct+'% of hours'
 for(const h of hosts){
  const name=h.source+(h.simulated?' · includes sample data':''),seen=p=>p.hours_seen+' of '+p.hours_expected+' hours reported'
  out.push(item(name+' · last 7 days',up(h.this_week),seen(h.this_week),figures(h.this_week)),item(name+' · 7 days before',up(h.last_week),seen(h.last_week),figures(h.last_week)))
  for(const d of h.daily.slice(0,3))out.push(item(h.source+' · '+d.date,up(d),d.hours_seen+' of '+d.hours_expected+' hours reported',figures(d)))
 }
 return out
}
function radioView(r,owner){
 const out=[el('h2','Radio scanner · receive only'),el('p','Decoded public alert headers. No audio is kept. A missing signal does not mean no alert was issued.')]
 for(const x of r.receivers)out.push(item(x.name+(x.simulated?' · sample data':''),x.state,'Last heard from '+new Date(x.heard_at).toLocaleString()))
 if(!r.receivers.length)out.push(el('p','No receiver has reported.'))
 if(owner)for(const x of r.receivers)out.push(action('Forget '+x.name,()=>api('radio/forget',{receiver:x.name},true)))
 for(const e of r.events)out.push(item(e.event+' · '+e.source+(e.simulated?' · sample data':''),e.active?'in effect':'ended','Areas '+e.areas.join(', ')+' · heard '+new Date(e.heard_at).toLocaleString()+' · '+e.times+'×','Ends '+new Date(e.ends_at).toLocaleString()))
 if(owner&&r.events.length)out.push(action('Clear alert history',()=>api('radio/clear',{},true)))
 return out
}
function compareView(x){
 const c=x.combined,out=[el('h2','This month, side by side'),el('p','Month '+x.month+'. Cost is what you typed in. The API figure is an estimate and is not money spent.')]
 for(const p of x.providers)out.push(item(p.provider,usd(p.subscription_cents),
  many(p.attempts,'attempt')+' · '+p.failed+' failed · '+many(p.retries,'retry','retries')+' · '+p.rework+' reworked · '+p.accepted_alone+' accepted on its own',
  'API equivalent '+usd(p.api_equivalent_cents)+' from '+many(p.typed_entries,'typed entry','typed entries')))
 out.push(item('Combined',usd(c.subscription_cents),many(c.accepted,'accepted feature')+', '+c.mixed+' of them shared between providers','Cost per accepted feature '+usd(c.cost_per_feature_cents)))
 return out
}
// The box is redrawn at every check, so which older days are open is remembered here.
const dnsOpen=new Set(),nextdns=r=>r.kind==='nextdns'
function dnsHistory(r){
 const n=v=>v==null?'unknown':v.toLocaleString(),older=el('details','')
 // NextDNS's reader only counts. It does not know whether DNS answered or how many devices asked.
 const line=x=>item(x.date,x.checks?nextdns(r)?many(x.checks,'reading'):'answered '+x.answered_pct+'% of '+many(x.checks,'check'):'no reading',...(x.checks?[(nextdns(r)?'Lookups ':'Queries ')+n(x.queries_total)+' · blocked '+n(x.queries_blocked)+(x.blocked_pct==null?'':' ('+x.blocked_pct+'%)')+(nextdns(r)?'':' · devices '+n(x.clients_active))]:[]))
 const out=[el('h3',r.name+', day by day (UTC)'),el('p','Counts cover the 24 hours before the last reading of each day, so they cannot be added up.'),...r.days.slice(0,7).map(line)]
 if(r.days.length>7){
  older.open=dnsOpen.has(r.name);older.ontoggle=()=>{if(older.open)dnsOpen.add(r.name);else dnsOpen.delete(r.name)}
  older.append(el('summary','Older days of '+r.name),...r.days.slice(7).map(line));out.push(older)
 }
 return out
}
function dnsReadings(d,owner){
 const kinds=[d.resolvers.some(r=>!nextdns(r))&&'Pi-hole',d.resolvers.some(nextdns)&&'NextDNS'].filter(Boolean)
 const out=[el('h2',['Home DNS',kinds.join(' and ')].filter(Boolean).join(' · ')),
  el('p',(kinds.join()==='NextDNS'?'How much was looked up and blocked.':'Whether it answers, and what it blocked.')+(bare?'':' Changes here are simulated: nothing is sent to a Pi-hole.'))]
 const n=v=>v==null?'unknown':v.toLocaleString()
 for(const r of d.resolvers)out.push(nextdns(r)?item(r.name+(r.simulated?' · sample data':''),!r.fresh?'unknown (stale)':r.api==='ok'?'counts are current':'counts could not be read',
  ...(r.days?['Last 24 hours: '+n(r.queries_total)+' lookups · blocked '+n(r.queries_blocked)+(r.blocked_pct==null?'':' ('+r.blocked_pct+'%)'),
   'This month: '+n(r.queries_month)+' lookups in this profile. The free plan covers 300,000 a month for the whole account, then stops blocking']:['Totals are shown only to the owner']),
  'Last heard from '+new Date(r.heard_at).toLocaleString()):item(r.name+(r.simulated?' · sample data':''),r.fresh?r.state:'unknown (stale)',
  'Blocking '+r.blocking+(r.timer_seconds==null?'':', back in '+many(Math.ceil(r.timer_seconds/60),'minute')),
  !r.days?'Totals are shown only to the owner':'Queries '+n(r.queries_total)+' · blocked '+n(r.queries_blocked)+(r.blocked_pct==null?'':' ('+r.blocked_pct+'%)')+' · on blocklists '+n(r.domains_blocked)+' · devices '+n(r.clients_active),
  'Last heard from '+new Date(r.heard_at).toLocaleString()))
 for(const r of d.resolvers)if(r.days?.length)out.push(...dnsHistory(r))
 if(!d.resolvers.length)out.push(el('p','No resolver has reported.'))
 if(owner)for(const r of d.resolvers)out.push(action('Forget '+r.name,()=>api('dns/forget',{resolver:r.name},true)))
 return out
}
// Made once, like the forms in Usage.
function domainForm(){
 const l=el('label','Domain'),input=el('input','');input.type='text';input.className='field';l.append(input)
 const change=(label,what)=>action(label,async()=>{
  const typed=input.value;await api('dns/change',{revision:overview.dns.simulated_changes.revision,action:what,domain:String(typed).trim().toLowerCase()})
  if(input.value===typed)input.value=''
 })
 return [l,change('Add to allow list','allow'),change('Add to block list','deny'),change('Take off both lists','remove')]
}
function dnsChanges(d,home,owner,approvals){
 const out=[],s=d.simulated_changes,send=(label,body)=>action(label,()=>api('dns/change',{revision:s.revision,...body}))
 out.push(el('h2','Changes, simulated'),el('p',s.paused_until?'A pause was recorded until '+new Date(s.paused_until).toLocaleTimeString()+'.':'No pause recorded.'))
 for(const x of s.rules)out.push(item(x.domain,x.list==='allow'?'allowed':'blocked','Added by '+x.by))
 if(owner){
  if(!domainBox.children.length)domainBox.append(...domainForm())
  out.push(send('Pause blocking for 5 minutes',{action:'pause',minutes:5}),domainBox)
 }
 if(home&&!owner){
  out.push(action('Ask to pause blocking for 5 minutes',()=>api('dns/ask',{revision:s.revision,action:'pause',minutes:5},true)))
  for(const a of approvals)if(a.status==='approved'&&a.action==='dns-pause'&&a.revision===s.revision)out.push(send('Pause once, '+a.target,{action:'pause',minutes:parseInt(a.target,10),approval:a.id}))
 }
 if(home&&s.paused_until)out.push(send('Turn blocking back on',{action:'resume'}))
 return out
}
function alertView(a,sources,owner){
 const rings=a.delivery==='phone',out=[el('h2','Notices'),el('p',rings?'Problems ring on your phone. What is over arrives there without a sound.':'Shown here only. Nothing is sent to a phone or by email.')]
 for(const n of a.notices.slice(0,5))out.push(item({recovery:'Recovered',unchecked:'No longer checked'}[n.kind]||'Problem',new Date(n.at).toLocaleString(),...n.lines,n.phones?'Sent to '+many(n.phones,'phone'):rings&&'Shown here only'))
 if(!a.notices.length)out.push(el('p','No notices yet.'))
 for(const s of sources){
  const plan=a.planned.find(p=>p.source===s.id)
  if(plan)out.push(el('p',s.id+' is planned to be off until '+new Date(plan.until).toLocaleString()+'. Its silence is not reported.'))
  if(owner)out.push(plan?action('End planned shutdown of '+s.id,()=>api('alerts/planned',{source:s.id,until:null})):
   action('Plan 8 hours off for '+s.id,()=>api('alerts/planned',{source:s.id,until:new Date(Date.now()+8*3600e3).toISOString()})))
 }
 return out
}
function forgetUsage(){usageForms.replaceChildren();domainBox.replaceChildren();dnsOpen.clear()}
