// A list that cannot be read is replaced, never left standing as if it were current. An open history keeps its place.
async function loadServices(){
 const current=session,owner=overview.identity.scopes.includes('owner')
 const mine=++listed,old=()=>current!==session||mine!==listed
 let d
 if(!servicesBox.children.length)servicesBox.replaceChildren(el('p','Loading services…'))
 try{d=await api('services',undefined,false,10)}catch(e){if(!old())servicesBox.replaceChildren(el('h2','Services'),el('p','The list is unavailable. '+e.message));return}
 if(old())return
 const all=[...d.services,...d.retired],sample=all.some(s=>s.simulated),key=all.map(s=>s.id+' '+s.revision).join()
 for(const id of histories.keys())if(!all.some(s=>s.id===id))histories.delete(id)
 // Rebuilt only when the list changed, so a check cannot wipe what is being typed.
 if(owner&&(key!==formFor||!serviceFormBox.children.length)){formFor=key;serviceFormBox.replaceChildren(serviceForm(all))}
 // Where the keyboard is now, not when the check began: someone may have moved on to type.
 const at=document.activeElement,inside=servicesBox.contains?.(at),card=inside&&at.closest('.service')
 const control=card&&(at===card.firstChild?'summary':at.matches('a.service-open')?'a.service-open':'')
 const row=control&&card.service,held=inside&&!row&&at.textContent
 servicesBox.replaceChildren(el('h2','Services'),el('p','Atlas only listens. It does not start, stop or call a service.'),...serviceList(d.services,owner),
  ...(d.services.length?[]:[el('p','No service is listed yet.')]),
  ...(d.retired.length?[el('h2','Retired'),...d.retired.flatMap(s=>[item(s.name+(bare&&s.simulated?' · sample data':''),'since '+day(s.retired)),historyOf(s),...(owner?[action('Bring back '+s.name,()=>api('services/'+s.id+'/retire',{revision:s.revision,retired:false}))]:[])])]:[]),
  ...(owner&&(sample||!bare)?[sample?action('Remove sample services',()=>api('services/sample/clear',{},true)):action('Add sample services',()=>api('services/sample',{},true))]:[]))
 if(row){
  const restored=[...servicesBox.children].find(n=>n.service===row)?.querySelector(control)
  if(restored)restored.focus({preventScroll:true});else focusTab()
 }else if(held)refocus(held)
}
const checked=p=>p.up_pct==null?'not checked':'up '+p.up_pct+'% of checks',covered=p=>p.hours_seen+' of '+p.hours_expected+' hours checked'
const used=p=>'Opened '+(p.opens==null?'unknown':many(p.opens,'time'))+' · errors '+count(p.errors)+' · memory '+orUnknown(p.memory_mb,' MB')+' · storage '+orUnknown(p.storage_mb,' MB')
// What needs a look comes first in each group.
const trouble=['stopped','unhealthy','unknown','running']
function serviceList(all,owner){
 if(!all.length)return []
 const of=x=>all.filter(s=>s.state===x).length,rows=[el('p',trouble.filter(of).map(x=>of(x)+' '+x).join(' · ')),el('p','Last 24 hours in half hours, oldest first. A taller bar means more opens, a hollow bar means opens are unknown, a red block at the top means down or unhealthy, and a thin line means no reading.')]
 rows[1].className='key'
 for(const g of new Set(['Apps','House','Agents','Experiments',...all.map(s=>s.group)])){
  const mine=all.filter(s=>s.group===g).sort((a,b)=>trouble.indexOf(a.state)-trouble.indexOf(b.state))
  if(mine.length)rows.push(el('h2',g),...mine.map(s=>serviceView(s,owner)))
 }
 return rows
}
function dayStrip(slots){
 const box=el('span',''),of=x=>slots.filter(s=>s.state===x).length,known=slots.filter(s=>s.opens!=null),blind=slots.filter(s=>s.state==='up'&&s.opens==null).length,most=Math.max(1,...known.filter(s=>s.state==='up').map(s=>s.opens))
 box.className='day';box.role='img'
 box.ariaLabel='Last 24 hours: up in '+of('up')+' half hours, down or unhealthy in '+of('down')+', no reading in '+of('none')+'. '+(known.length?'Opened '+many(known.reduce((n,s)=>n+s.opens,0),'time')+(blind?', unknown in '+many(blind,'half hour'):''):'Opens unknown')+'.'
 box.append(...slots.map(s=>{const n=el('i','');n.className=s.state==='up'&&s.opens==null?'blind':s.state;if(s.state==='up'&&s.opens)n.style.height=Math.round(8+18*s.opens/most)+'px';return n}))
 return box
}
function serviceView(s,owner){
 const card=el('details',''),top=el('summary',''),w=s.this_week,state=el('span',s.state+(s.stale?' (was '+s.last_state+')':s.heard_at?'':' (never reported)')),week=el('span',['7 days: '+checked(w),...(w.up_pct==null?[]:[...(w.hours_seen<w.hours_expected?[covered(w)]:[]),w.opens==null?'opens unknown':many(w.opens,'open')])].join(' · ')),key='service '+s.id
 card.className='host service';card.service=s.id;card.open=opened.has(key);card.ontoggle=()=>{if(!card.isConnected)return;card.open?opened.add(key):opened.delete(key)}
 state.className='state '+s.state;week.className='week'
 top.append(el('h3',s.name+(s.simulated?' · sample data':'')),state,dayStrip(s.last_day),week)
 card.append(top,facts([['Now',s.state+(s.stale?' (was '+s.last_state+')':'')],['Since',s.state_since?ago(s.state_since):'unknown'],...(s.reason?[['Reason',s.reason]]:[]),['Group',s.group],['Last heard from',ago(s.heard_at)],['Runs on',s.host||'not recorded']]),
  item('Last 7 days',checked(s.this_week),covered(s.this_week),used(s.this_week)),item('7 days before',checked(s.last_week),covered(s.last_week),used(s.last_week)))
 if(/^https?:\/\//.test(s.address||'')){const p=el('p',''),a=el('a','Open '+s.name);a.href=s.address;a.className='service-open';a.target='_blank';a.rel='noopener noreferrer';p.append(a);card.append(p)}
 card.append(historyOf(s))
 if(owner)card.append(action('Retire '+s.name,()=>api('services/'+s.id+'/retire',{revision:s.revision,retired:true})))
 return card
}
function historyOf(s){
 if(histories.has(s.id))return histories.get(s.id)
 const box=el('div',''),out=el('div',''),button=el('button','History of '+s.name);button.style.margin='4px 8px 4px 0'
 button.onclick=async()=>{
  const current=session
  try{
   const h=await api('services/'+s.id+'/history')
   if(current!==session)return
   const line=d=>item(d.date,checked(d),covered(d),used(d)),older=el('details','')
   out.replaceChildren(item('Up to a year',checked(h.year),covered(h.year),used(h.year)),el('h3','What changed'),...h.changes.slice(0,10).map(x=>item(x.state,new Date(x.at).toLocaleString())),
    ...(h.changes.length?[]:[el('p','Nothing recorded yet.')]),el('h3','Day by day (UTC)'),...h.days.slice(0,7).map(line),...(h.days.length?[]:[el('p','Nothing recorded yet.')]))
   if(h.days.length>7){older.append(el('summary','Older days'),...h.days.slice(7).map(line));out.append(older)}
  }catch(e){if(current===session)out.replaceChildren(el('p','The history is unavailable. '+e.message))}
 }
 box.append(button,out);histories.set(s.id,box)
 return box
}
function serviceForm(known){
 const box=el('details',''),fields={},none='A new service'
 box.append(el('summary','Add or change a service'),el('p','This only adds it to the list. Its state and history start when something reports on it.'))
 const field=(key,label,n)=>{const l=el('label',label);n.className='field';l.append(n);box.append(l);return fields[key]=n}
 const pick=field('pick','Which',el('select',''));pick.append(el('option',none),...known.map(s=>el('option',s.name+' ('+s.id+')')))
 field('group','Group',el('select','')).append(...['Apps','House','Agents','Experiments'].map(g=>el('option',g)))
 for(const [key,label] of [['name','Service name'],['address','Address, starting with http'],['host','Runs on']])field(key,label,el('input','')).type='text'
 const chosen=()=>known.find(s=>s.name+' ('+s.id+')'===pick.value)
 pick.onchange=()=>{const s=chosen();for(const k of ['name','address','host'])fields[k].value=s?.[k]||'';fields.group.value=s?.group||'Apps'}
 box.append(action('Save service',()=>{
  const s=chosen(),name=String(fields.name.value).trim(),body={name,group:fields.group.value||'Apps',address:String(fields.address.value).trim()||null,host:String(fields.host.value).trim()||null}
  if(!name)throw Error('Give the service a name.')
  if(s)return api('services/'+s.id+'/change',{revision:s.revision,...body})
  const id=name.toLowerCase().replace(/[^a-z0-9]+/g,'-').replace(/^-+|-+$/g,'').slice(0,64)
  if(!id)throw Error('Use at least one plain letter or digit in the name.')
  return api('services',{id,...body})
 }))
 return box
}
function forgetServices(){listed++;formFor='';servicesBox.replaceChildren();serviceFormBox.replaceChildren();histories.clear()}
