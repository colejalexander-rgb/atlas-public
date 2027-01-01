const statusBox=$('#status')
// Every number comes from the server's own freshness check. A missing one reads unknown, never zero.
const many=(n,one,more=one+'s')=>n+' '+(n===1?one:more)
const orUnknown=(v,unit='')=>v==null?'unknown':v+unit
const ago=t=>t==null?'never':new Date(t).toLocaleString()
const headline={ok:'All reporting and healthy',attention:'Needs attention',unknown:'Status unknown'}
// Scanner and DNS readings, in boxes of their own so a check can redraw them without touching anything being typed.
const radioBox=el('div',''),dnsBox=el('div','')
function showLive(data,why){
 const can=scope=>data.identity.scopes.includes(scope),lost=title=>[el('h2',title),el('p',why)]
 const held=[radioBox,dnsBox].some(b=>b.contains?.(document.activeElement))&&document.activeElement.textContent
 radioBox.replaceChildren(...data?(data.radio?radioView(data.radio,can('owner')):[]):lost('Radio scanner · receive only'))
 dnsBox.replaceChildren(...data?(data.dns?dnsReadings(data.dns,can('owner')):[]):lost('Home DNS'))
 if(held)refocus(held)
}
// What the desktop card shows as unknown. A plug that was never fitted is not missing.
function desktopUnknown(d){
 const {network,plug}=d.power.signals
 return [d.state==='unknown'&&'Windows',network.value==='unknown'&&'network',plug.fitted&&plug.value==='unknown'&&'smart plug'].filter(Boolean)
}
// Only a host whose copies need a sign-in that ends has this line.
const signInFact=b=>{
 if(b.status==='off'||!(b.sign_in_ended||b.sign_in_ends))return []
 const day=b.sign_in_ends?new Date(b.sign_in_ends).toLocaleString([],{weekday:'short',month:'short',day:'numeric',hour:'numeric',minute:'2-digit'}):''
 return [['Google sign-in',b.sign_in_ended?'ended, copies stopped':(new Date(b.sign_in_ends)<new Date()?'was due to end ':'ends ')+day]]
}
// Current readings that are a confirmed problem. An old one reads unknown instead.
const desktopProblems=d=>[d.state==='frozen'&&'Desktop Windows is frozen',d.power.signals.network.value==='down'&&'Desktop network is down'].filter(Boolean)
const shownDevice=d=>d.practice===false?null:d.device
function showStatus(s,problem,device){
 const seen=!problem&&device&&device.power,missing=seen?desktopUnknown(device):[],wrong=seen?desktopProblems(device):[]
 const box=el('article',''),known=s&&headline[s.overall]?s.overall:'unknown',state=wrong.length?'attention':known==='ok'&&missing.length?'unknown':known
 box.className=state
 box.append(el('h2',headline[state]))
 if(problem)box.append(el('p',problem))
 else if(!s||(!s.sources.length&&!s.alerts.length))box.append(el('p','No host has reported yet.'))
 else{
  if(bare&&!s.sources.length)box.append(el('p','No host has reported yet.'))
  for(const a of s.alerts)box.append(a.level==='problem'?el('p','Alert: '+a.text):el('p','Unknown: '+a.text))
 }
 for(const w of wrong)box.append(el('p','Alert: '+w))
 if(missing.length)box.append(el('p','Unknown: No current desktop reading for '+missing.join(', ')))
 const cards=problem||!s?[]:s.sources.map(h=>{
  const card=el('div',''),facts=el('dl','')
  card.className='host';facts.className='facts'
  const up=h.uptime_s==null?null:h.uptime_s<172800?many(Math.floor(h.uptime_s/3600),'hour'):many(Math.floor(h.uptime_s/86400),'day')
  for(const [k,v] of [['Host',h.feed==='paused'?'paused':h.planned?h.condition+' (planned)':h.condition],['Last contact',ago(h.last_contact)],
    ['Backup age',h.backup.status==='off'?'not set up':h.backup.age_hours==null?'unknown':many(h.backup.age_hours,'hour')+(h.backup.status==='healthy'?'':' ('+h.backup.status+')')],
    ['Restore test',h.backup.status==='off'?'not set up':h.backup.restore_verified?'passed'+(h.backup.restore_at?' '+new Date(h.backup.restore_at).toLocaleDateString():''):'not verified'],
    ...signInFact(h.backup),['CPU',orUnknown(h.cpu_pct,'%')],['Memory',orUnknown(h.memory_pct,'%')],['Disk',orUnknown(h.disk_pct,'%')],
    ['Temperature',orUnknown(h.temp_c,' °C')],['Uptime',orUnknown(up)],...h.services.map(x=>[x.name,x.state])]){
   const pair=el('div','');pair.append(el('dt',k),el('dd',v));facts.append(pair)
  }
  card.append(el('h2',h.id+(h.simulated?' · sample data':'')),facts)
  return card
 })
 if(!problem&&device&&device.power)cards.push(desktopCard(device))
 // An open app shows this as one word in its bar.
 const chip=$('#state-open');chip.className=state;$('#state-now').textContent=headline[state]==='All reporting and healthy'?'Healthy':headline[state];chip.title=[...box.children].map(n=>n.textContent).join('\n')
 // Screen readers are told of every change here, so it is only drawn again when it says something else.
 const said=JSON.stringify([state,...[...box.children].map(n=>n.textContent)])
 if(statusBox.said!==said){statusBox.said=said;statusBox.replaceChildren(box)}
 $('#hosts').replaceChildren(...cards)
}
const reading=r=>r.value+(r.stale?' (last reading too old)':'')+(r.observed_at&&!r.stale&&r.value!=='unknown'?' at '+new Date(r.observed_at).toLocaleTimeString():'')
function powerLine(p){
 if(p.active)return p.active.action+' in progress, gives up at '+new Date(p.active.deadline).toLocaleTimeString()
 const last=p.history[0]
 return last?last.action+' · '+last.status.replace('_',' '):'none'
}
function desktopCard(d){
 const card=el('div',''),p=d.power
 card.className='host'
 card.append(el('h2','Desktop · sample data'),facts([['Windows',d.state+(d.stale?' (last reading too old)':'')],
  ['Network',reading(p.signals.network)],['Smart plug',p.signals.plug.fitted?reading(p.signals.plug):'never read'],['Power action',powerLine(p)]]))
 return card
}
// When the last full reading was, why a newer one failed, and whether the work has moved on since. The bar says it in view of any scroll position.
let readAt='',failed='',moved=false
const workNow=d=>JSON.stringify([d.tasks,d.reviews,(d.attempts||[]).length,d.controls?.stopped,d.controls?.heavy,d.modes,d.pool?.slots,d.pool?.heavy,(d.pool?.leases||[]).map(l=>[l.task,l.worker,l.expired]),d.schedules,d.presence&&[d.presence.enabled,d.presence.seen,d.presence.holds,d.presence.returns_epoch]])
// told: something else has just been read out with the same words.
function drawOld(told){
 const box=$('#old'),said=!overview?'':failed?'Read at '+readAt+', so this may be old. '+failed:updateSeen!==updateFirst?'Atlas was updated after this page was opened. Load it again to get the new page, and sign in again.':moved&&tab==='Work'?'Work has changed since '+readAt+'.':''
 if(box.said===said)return
 box.said=said
 box.ariaLive=told?'off':null
 const held=box.contains?.(document.activeElement),fresh=overview&&!failed&&updateSeen!==updateFirst,b=el('button',fresh?'Load the new page':'Refresh');b.onclick=()=>fresh?location.reload():again(b)
 box.hidden=!said;box.replaceChildren(...(said?[el('p',said),b]:[]))
 if(held)said?b.focus():focusTab()
}
// A refresh by hand. If it fails, the page, the section and what is being typed stay as they are.
async function again(b){
 const current=session,held=document.activeElement===b;b.disabled=true
 try{await refresh();if(current===session)wm.textContent='Updated'}
 catch(e){if(current!==session)return;if(e.status===403){leave(e.message);return}checks++;notCurrent(e)}
 finally{b.disabled=false;if(held&&current===session&&(!document.activeElement||document.activeElement===document.body))b.isConnected&&b.offsetParent?b.focus({preventScroll:true}):focusTab()}
}
function notCurrent(e){
 const why=(e.refused?'Atlas refused to update this page, so nothing here is current. ':'Atlas cannot be reached, so nothing here is current. ')+e.message
 showStatus(null,why);showLive(null,why);showFuel(null,null,null,why);forgetFound()
 servicesBox.replaceChildren(el('h2','Services'),el('p',why));lostAgents(why);lostChanges(why);lostUpdates(why);lostSent(why);loseDock(why)
 wm.textContent='Not updated. '+e.message;failed=e.message;drawFeatures(true);drawOld();if(tab==='Today')drawToday()
}
// A page left open must not keep an old all-clear on screen.
let checks=0
async function checkStatus(){
 if(!credential||!overview||document.hidden)return
 const current=session,mine=++checks,old=()=>current!==session||mine!==checks
 try{const data=await api('overview',undefined,false,10);if(old())return;crew.tasks=data.tasks||[];daySeen(data);if(tab==='Development')loadFeatures();loadUpdates();loadSent();if(data.practice!==overview.practice){await refresh();return}if(offered(data)!==offered(overview)){Object.assign(overview,{practice:data.practice,sections:data.sections,apps:data.apps});layOut(overview);showTab(tab);offerApps?.();mendHead()}if(/^Not updated/.test(wm.textContent))wm.textContent='Atlas answers again';failed='';moved=workNow(data)!==workNow(overview);drawOld();showStatus(data.status,null,shownDevice(data));showControls(data);showNotices(data);showLive(data);if(data.fuel)showFuel(data.fuel,data.costs||[],data.identity.scopes.includes('owner'));if(tab!=='Services')servicesBox.replaceChildren();if(tab!=='Agents')lostAgents();if(tab==='Development'||tab==='Work')await loadChanges();else dropChanges();if(tab==='Today')await loadToday();if(tab==='Services')await loadServices();if(tab==='Agents')await loadAgents();if(dock.open)await loadDock()}
 catch(e){if(!old())notCurrent(e)}
}
// A worker's diff and log are untrusted, so they are only ever shown as text. A character that cannot be seen, or that turns the
// reading direction, is written out as its number. Otherwise the reviewer would read something else than what runs.
const seenAs=t=>String(t).replace(/(?![\n\t]|\r\n)[\p{Cc}\p{Cf}\p{Zl}\p{Zp}\p{DI}]/gu,c=>'⟨U+'+c.codePointAt(0).toString(16).toUpperCase().padStart(4,'0')+'⟩')
// A job that writes a design has this one file (LINE-02), as isolated.py says it. Its result is that file and is read as text, not as a change.
const designsOf=id=>['docs/ai/designs/'+id+'.md','process/designs/'+id+'.md']      // the second is where it lay until 31 December 2026
const isDesign=t=>!!t&&designsOf(t.id).includes(t.output)
// The whole text of a design, if the change is that one plain new file, or null where it is anything else or was cut.
function newFile(diff,path){
 const [head,body,more]=String(diff).split(/\n@@ -0,0 [^\n]*@@\n/)
 if(body==null||more!=null||(head.match(/^diff --git /gm)||[]).length!==1||!head.split('\n').includes('new file mode 100644')||!head.endsWith('\n+++ b/'+path))return null
 const lines=body.replace(/\n$/,'').split('\n').filter(l=>l[0]!=='\\');return lines.every(l=>l[0]==='+')?lines.map(l=>l.slice(1)).join('\n'):null
}
function resultView(a,design){
 const box=el('div',''),button=el('button',design?'Read the design of attempt '+a.number+': '+a.outcome:'Show attempt '+a.number+': '+a.outcome)
 button.style.margin='4px 8px 4px 0'
 button.onclick=async()=>{
  const current=session
  try{
   const r=await api('tasks/'+a.task+'/attempts/'+a.number+'/result')
   if(current!==session)return
   const pair=el('div',''),change=el('div',''),test=el('div','');pair.className='pair'
   const [diff,log,command,evidence]=[r.diff,r.log,r.command,a.evidence].map(t=>seenAs(t??'')),hid=diff+log+command+evidence!==[r.diff,r.log,r.command,a.evidence].join('')
   change.append(el('small','Change'),el('pre',diff||'No change'));test.append(el('small','Test exit '+r.exit_code+' · '+command),el('pre',log));pair.append(change,test)
   const text=design?designsOf(a.task).map(at=>newFile(diff,at)).find(t=>t!=null)??null:null
   if(text!=null){const n=el('pre',text),t=el('details','');n.className='design';t.append(el('summary','Its test'),el('pre',log));change.replaceChildren(n);pair.className='';test.replaceChildren(t)}else if(design)change.prepend(el('p','This is not its one new file, so it is shown as a change.'))
   box.replaceChildren(el('h3',(design?'Design, attempt ':'Attempt ')+a.number+' · '+a.outcome),el('p',evidence),...(hid?[el('p','Characters that cannot be seen or that turn the text around are shown by their number, such as ⟨U+202E⟩.')]:[]),pair,el('p','Commit '+r.commit.slice(0,12)+' on '+r.base.slice(0,12)))
  }catch(e){if(current===session)wm.textContent=e.message}
 }
 box.append(button)
 return box
}
const usd=c=>c==null?'unknown':new Intl.NumberFormat('en-US',{style:'currency',currency:'USD'}).format(c/100)
const day=t=>t==null?'unknown':new Date(t).toLocaleDateString()
function facts(rows){
 const list=el('dl','');list.className='facts'
 for(const [k,v] of rows){const pair=el('div','');pair.append(el('dt',k),el('dd',v));list.append(pair)}
 return list
}
function costView(costs,owner){
 const out=[el('h2','Subscriptions'),el('p','From readings typed in by hand. Atlas does not ask the providers.')]
 for(const c of costs){
  const card=el('div',''),h=c.blocked_seconds/3600;card.className='host'
  card.append(el('h3',c.provider),facts([['Last reading',c.reading_at?new Date(c.reading_at).toLocaleString():'none'],['Allowance left',orUnknown(c.allowance_left_pct,'%')],
   ['Resets',c.resets_at_epoch?new Date(c.resets_at_epoch*1000).toLocaleString():'unknown'],['Paused, last 30 days',h&&h<.1?'under 0.1 hours':h.toFixed(1)+' hours'],
   ['Cost',usd(c.cost_cents)+(c.period_start?' for '+day(c.period_start)+' to '+day(c.period_end):'')],['Accepted features',orUnknown(c.accepted_in_period)],
   ['Cost per accepted feature',usd(c.cost_per_feature_cents)],['Effort',Object.entries(c.efforts).map(([k,n])=>k+' × '+n).join(', ')||'no attempts']]))
  out.push(card)
 }
 // Made once, so another button on the page cannot empty it while it is half filled.
 if(owner){if(!readingBox.children.length)readingBox.append(readingForm(costs.map(c=>c.provider)));out.push(readingBox)}
 return out
}
function forgetStatus(){
 for(const b of [statusBox,$('#hosts'),radioBox,dnsBox])b.replaceChildren()
 statusBox.said=readAt=failed='';moved=false;drawOld()
}
