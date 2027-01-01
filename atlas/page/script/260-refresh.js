let asks=0,drawn=0
// first: this one signs in, and says so.
async function refresh(first){
 const current=session,asked=++asks,data=await api("overview",undefined,false,10)
 // Two refreshes can overlap. Only the newest one draws, or a list would appear twice.
 if(current!==session||asked<drawn)return
 drawn=asked
 for(const p of document.querySelectorAll?.('.wrong')||[])p.remove()
 const old=()=>current!==session||drawn!==asked
 checks++   // a check still waiting is older than this
 overview=data;crew.tasks=data.tasks||[];readAt=new Date().toLocaleTimeString();failed='';moved=false
 const can=scope=>overview.identity.scopes.includes(scope)
 layOut(data);offerApps?.()
 showStatus(data.status,null,shownDevice(data))
 showControls(data)
 ws.replaceChildren()
 daySeen(data);daily.money=null;ws.append(newsSlot,todayBox)
 // Everything added since the last call belongs to this section.
 const placed=new Set(),place=name=>{for(const n of ws.children)if(!placed.has(n)&&n.className!=='wrong'){placed.add(n);n.section=name;n.hidden=name!==tab}}
 place('Today')
 showNotices(data);ws.append(noticesBox)
 if(overview.history?.length)ws.append(...historyView(overview.history))
 if(can('owner')&&!bare)ws.append(action('Send sample readings',sampleReadings))
 place('Status')
 ws.append(servicesBox)
 if(can('owner'))ws.append(serviceFormBox)
 place('Services')
 const waits=overview.tasks.filter(t=>!['accepted','cancelled'].includes(t.status)&&jobState(t)[1]).length
 ws.append(el('h2','Tasks'),el('p',(waits?many(waits,'task needs','tasks need')+' '+(can('owner')?'you':'the owner'):'No task needs '+(can('owner')?'you':'the owner'))+' · read at '+readAt),el('p',many(overview.accepted,'accepted task')+' · '+(n=>[...(n.real?[many(n.real,'attempt')+' by a real AI']:[]),many(n.all-n.real,'simulated attempt')].join(' · '))({all:overview.attempt_count??overview.attempts.length,real:(overview.usage||[]).reduce((n,u)=>n+(u.simulated===false?u.attempts:0),0)})+' · $0 paid provider spend'))
 if(overview.presence?.enabled&&overview.presence.holds)ws.append(el('p','Automatic hold: '+overview.presence.holds+(overview.presence.returns_epoch?'. The first may start after '+moment(overview.presence.returns_epoch):'')))
 const late=(overview.schedules||[]).filter(s=>s.overdue)
 if(late.length)ws.append(el('p',late.map(s=>(s.backup?'Backup late: ':'Late: ')+s.title+', should have passed by '+moment(s.should_have_passed_by_epoch)).join(' · ')))
 if(overview.modes&&(overview.modes.mode!=='normal'||overview.modes.not_free.length))ws.append(el('p',modeLine(overview.modes)),...(can('owner')&&overview.modes.mode!=='normal'?[action('Back to Normal',()=>api('modes',{revision:overview.modes.revision,mode:'normal'}))]:[]))
 place('Work')
 ws.append(agentsBox)
 if(can('task'))ws.append(giveBox)
 if(can('owner'))ws.append(waysBox,crewFormBox,advisorBox,notesBox)
 place('Agents')
 ws.append(updateBox,sentBox,changesBox)
 if(can('owner'))ws.append(changeFormBox)
 ws.append(featuresBox,...codeView(overview.usage_log?.code))
 place('Development')
 ws.append(el('h2','AI usage by agents'))
 if(!overview.usage.length)ws.append(el('p','No attempts recorded.'))
 for(const u of overview.usage){
  ws.append(el('strong',u.provider+' · '+(u.simulated===false?'real AI':'pretend AI')+' · '+u.passed+' of '+u.attempts+' passed'),
   el('p','Input '+count(u.fresh_tokens)+' · Cached '+count(u.cached_tokens)+' · Output '+count(u.output_tokens)+' · Milliseconds '+count(u.duration_ms)))
 }
 if(overview.fuel){showFuel(overview.fuel,overview.costs||[],can('owner'));ws.append(fuelBox)}
 if(overview.costs)ws.append(...costView(overview.costs,can('owner')))
 if(overview.usage_log)ws.append(...usageView(overview.usage_log,can('owner')))
 if(overview.compare)ws.append(...compareView(overview.compare))
 place('Usage')
 const panel=el('section','')
 const button=el('button','Check sample workflows')
 button.className='primary'
 button.onclick=async()=>{
  button.disabled=true
  try{
   const r=await api('samples')
   panel.replaceChildren(el('h2','GigCheck → Finance'),el('p',many(r.shifts,'sample shift')+' · '+r.replay_added+' added on replay · '+many(r.bank_entries,'bank entry','bank entries')),
    el('strong',usd(r.totals.spendableCents)+' spendable after reserve'),
    el('p',usd(r.totals.preTaxCents)+' before reserve · '+usd(r.totals.reserveCents)+' reserved'),
    el('h2','Job Search · '+r.job.outcome),el('p',r.job.evidence))
  }catch(e){panel.textContent='Sample check unavailable. '+e.message}
  finally{button.disabled=false}
 }
 samples.replaceChildren(...(bare?[]:[button,panel]));sampleBox.replaceChildren(samples);ws.append(appsBox,sampleBox)
 place('Apps')
 // The stop switch refuses these, for the owner too, so they are not offered.
 const moving=can('task')&&!overview.controls?.stopped
 if(can('task')&&!moving)ws.append(el('p','Task buttons are hidden while all work is stopped.'))
 // Before the tasks, or a long list pushes them out of reach on a phone.
 const newest=overview.tasks.filter(t=>t.status!=='cancelled').at(-1)
 if(moving)ws.append(action('Create sample task',()=>api('tasks',{title:'One follow-up per request'})),...(newest?[action('Create task that waits for the last one',()=>api('tasks',{title:'Follow-on work',needs:[newest.id],...(newest.workflow?{workflow:newest.workflow}:{})}))]:[]))
 const drawJob=(to,t,from)=>{
  const waiting=t.blocked_by||[],spent=t.max_attempts!=null&&t.attempts>=t.max_attempts,press=(text,work)=>{const n=action(text,work);n.key=t.id+' '+text;return n}
  const back=el('div','');back.task=t.id;to.append(taskRow(t,from),back)
  if(t.max_attempts!=null)to.append(el('p',t.attempts+' of '+t.max_attempts+' attempts used · up to '+many(t.max_seconds,'second')+' each'+(waiting.length?' · Waiting for '+waiting.join(', '):'')))
  if(t.workflow||t.inputs?.length)to.append(el('p',[t.workflow&&'Part of '+t.workflow,t.inputs?.length&&'Last try made from '+t.inputs.map(i=>i.task+' attempt '+i.attempt+(i.current?'':', which is out of date')).join(', ')].filter(Boolean).join(' · ')))
  if(t.needs_review)to.append(el('p','Independent review: '+({approved:'approved',changes:'changes requested',waiting:'waiting'}[t.review]||'not yet possible')+(t.failures?' · '+many(t.failures,'failure')+' in a row':'')))
  for(const r of from.reviews||[])if(r.task===t.id)to.append(el('p','Attempt '+r.number+' · '+(r.verdict==='approved'?'approved':'changes requested')+' by '+r.reviewer+': '+r.evidence))
  if(t.ended_reason)to.append(el('p','Cancelled: '+t.ended_reason))
  for(const a of from.attempts)if(a.task===t.id&&a.sent_back)to.append(ownerWords(a))
  if(isDesign(t)&&t.status==='review')to.append(el('p','This is a design. What waits for it starts only after '+(can('owner')?'you accept':'the owner accepts')+' it.'))
  if(t.passes_on&&t.status!=='cancelled')to.append(el('p','These are tests that are written before the work. Once their review approves them they go on to it without asking, as '+(can('owner')?'you':'the owner')+' allowed at the ticket.'))
  for(const a of from.attempts)if(a.task===t.id&&a.has_result)to.append(resultView(a,isDesign(t)))
  if(moving&&!['accepted','cancelled'].includes(t.status)){
   const stop=press('Cancel task',()=>api('tasks/'+t.id+'/cancel',{revision:t.revision}))
   stop.className=''
   to.append(stop)
  }
  if(can('owner')&&!overview.controls?.stopped&&t.status==='accepted'){
   const box=el('details','');box.append(el('summary','Open '+t.id+' again'),el('p','Takes back your acceptance, so it can be tried again. Jobs that were built on it have to be done again too. Other jobs stay as they are.'),
    press('Take back and open again',()=>api('tasks/'+t.id+'/reopen',{revision:t.revision})))
   to.append(box)
  }
  if(can('owner')&&spent&&['ready','failed'].includes(t.status)&&t.max_attempts<20)to.append(press('Allow one more attempt',()=>api('tasks/'+t.id+'/limits',{revision:t.revision,max_attempts:t.max_attempts+1})))
  if(moving&&['ready','failed'].includes(t.status)&&!waiting.length&&!spent&&!t.held&&!t.waits){
   const attempt=(provider,outcome)=>api('tasks/'+t.id+'/attempt',{revision:t.revision,provider,outcome,evidence:'Scripted '+outcome+' sample',command:'sample button'})
   to.append(press('Record sample failure',()=>attempt('codex','failed')),press('Record sample pass',()=>attempt('claude','passed')))
  }
  if(can('owner')&&t.held&&t.status==='failed')to.append(press('Let it continue',()=>api('tasks/'+t.id+'/continue',{revision:t.revision})))
  if(can('owner'))to.append(sentNote(t))
  if(can('owner')&&t.status==='review'&&(!t.needs_review||t.review==='approved'))to.append(press('Accept reviewed result',()=>api('tasks/'+t.id+'/accept',{revision:t.revision})))
  if(can('owner')&&(t.status==='review'||t.passes_on&&t.status==='accepted'&&!overview.controls?.stopped))to.append(sendBack(t,'work'))
 }
 for(const t of byNeed(overview.tasks))drawJob(ws,t,overview)
 if(overview.older_tasks){
  // Closed long ago. Each press shows the next 50, so years of them do not hold up everything else.
  // The answers hold every closed task, also those above. A task that was drawn is passed over, and what was read beyond 50 waits for the next press.
  const more=el('div',''),n=el('button','Show older closed tasks'),said=el('p',many(overview.older_tasks,'older closed task')+(overview.older_tasks===1?' is':' are')+' not listed.'),shown=new Set(overview.tasks.map(t=>t.id));let before=null,ended=false,held=[]
  said.setAttribute('role','status');said.tabIndex=-1;more.older=true;more.append(said,n)
  n.onclick=async()=>{const at=document.activeElement===n;n.disabled=true
   try{
    while(held.length<=50&&!ended){
     const page=await api('tasks'+(before?'?before='+before:''),undefined,false,10);if(old())return
     for(const t of page.tasks)if(!shown.has(t.id)){shown.add(t.id);held.push([t,page])}
     before=page.before;ended=!before
    }
    const box=el('div','');for(const [t,page] of held.splice(0,50))drawJob(box,t,page)
    for(const c of [...box.children]){c.section='Work';c.hidden=tab!=='Work';ws.insertBefore(c,more)}
    if(wm.textContent.includes(' is not listed yet. '))wm.textContent=''      // it asked for this press
    linkTasks();n.hidden=!held.length;said.textContent=held.length?'More are not listed yet.':'Every closed task is listed.'
   }catch(e){if(!old())said.textContent='The older tasks could not be read. '+e.message}
   finally{n.disabled=false;if(at&&!old()&&document.activeElement===document.body)(n.hidden?said:n).focus({preventScroll:true})}}
  ws.append(more)
 }
 if(overview.schedules?.length)ws.append(...scheduleView(overview.schedules))
 if(overview.modes)ws.append(...modeView(overview.modes,overview.pool,can('owner'),overview.presence))
 const heavy=overview.controls?.heavy
 if(heavy){
  ws.append(el('h2','Heavy jobs'))
  ws.append(el('p',heavy.paused?'Heavy jobs are paused. Light sample jobs still run.':'Heavy jobs may run.'))
  if(can('owner'))ws.append(action(heavy.paused?'Allow heavy jobs':'Pause heavy jobs',()=>api('controls/heavy',{revision:heavy.revision,paused:!heavy.paused})))
 }
 if(overview.providers)ws.append(el('h2','Providers'))
 for(const p of overview.providers||[]){
  ws.append(el('p',p.name+' · '+(p.paused?'Paused: '+p.detail+(p.resets_at_epoch?'. Resets '+new Date(p.resets_at_epoch*1000).toLocaleString():''):p.enabled?'on':'off')+' · '+(p.real_runs?many(p.real_runs,'real run')+', the last one '+moment(p.last_real_epoch):'only the pretend AI has run')))
  if(!can('owner'))continue
  ws.append(action((p.enabled?'Switch off ':'Switch on ')+p.name,()=>api('providers/'+p.name+'/switch',{revision:p.revision,enabled:!p.enabled})))
  if(p.paused)ws.append(action('Resume '+p.name,()=>api('providers/'+p.name+'/resume',{revision:p.revision})))
 }
 const raw=el('details','')
 raw.append(el('summary',overview.older_tasks?'The attempts of these tasks as data':'All attempts as data'),el('pre',JSON.stringify(overview.attempts,null,2)))
 ws.append(raw)
 place('Work')
 // Without practice parts the pretend home is left out, and Home holds what is real: the way to the desktop and the radio.
 if(!bare){
 const d=overview.device
 ws.append(el('h2','Simulated home'),el('p','Desktop: '+d.state+(d.stale?' (last reading is too old)':'')+' · Light: '+(d.light?'on':'off')+' · No physical command'),
  el('p',d.observed_at?'Desktop reading from '+new Date(d.observed_at).toLocaleString():'No desktop reading recorded.'))
 if(d.power)ws.append(el('p','Network: '+reading(d.power.signals.network)+' · Smart plug: '+(d.power.signals.plug.fitted?reading(d.power.signals.plug):'never read')+' · Power action: '+powerLine(d.power)))
 // The server checks every action again. A button is only drawn where the readings allow it. Otherwise its place says why not.
 const act=(label,a,more)=>action(label,()=>api('home',{action:a,revision:d.revision,...more})),halted=overview.controls?.stopped,mine=can('home')&&!halted
 if(can('home')&&halted)ws.append(el('p','Home buttons are hidden while all work is stopped.'))
 if(mine)ws.append(act(d.light?'Turn the light off':'Turn the light on',d.light?'light-off':'light-on'))
 if(d.power){
  const names={start:'Start',restart:'Restart',shutdown:'Shut down',sleep:'Sleep','off-wait-on':'Off, wait, on'},ownerOnly=a=>['shutdown','sleep','off-wait-on'].includes(a)
  ws.append(el('h2','Desktop power'))
  if(mine&&can('owner')&&d.power.active)ws.append(act('Stop waiting for '+(names[d.power.active.action]||'it').toLowerCase(),'give-up'))
  for(const [a,name] of Object.entries(names).sort(([a],[b])=>!!d.power.refused[a]-!!d.power.refused[b])){
   const why=d.power.refused[a],line=item(name,why?'blocked':'allowed',why?why+'.':!can('owner')&&ownerOnly(a)?'Only the owner can do this.':'')
   if(!why&&mine){
    if(can('owner')||a==='start')line.append(act(name+' the desktop',a))
    else if(a==='restart')line.append(action('Ask to restart',()=>api('approvals',{action:'restart',revision:d.revision},true)))
   }
   ws.append(line)
  }
 }
 if(mine&&can('owner')){
  // Practice only. It stays open while several readings are set one after another.
  const box=el('details',''),key='practice readings'
  box.open=opened.has(key);box.ontoggle=()=>{if(!box.isConnected)return;box.open?opened.add(key):opened.delete(key)}
  box.append(el('summary','Practice: pretend to be the sensors'),el('p','Sets a made-up reading. It counts for two minutes.'))
  for(const [label,a] of [['Windows is running','observe-running'],['Windows is off','observe-off'],['Windows is asleep','observe-asleep'],['Windows is frozen','observe-frozen'],['No Windows reading','observe-unknown'],
   ['Network is up','network-up'],['Network is down','network-down'],['Plug is on','plug-on'],['Plug is off','plug-off']])box.append(act(label,a))
  ws.append(box)
 }
 if(d.power){
  if(d.power.history.length)ws.append(el('h2','Power history'),...d.power.history.map(h=>item(h.action+' · '+h.status.replace('_',' '),new Date(h.started_at).toLocaleString(),'By '+h.actor)))
  // Kept apart from the routine buttons, and closed until opened.
  if(can('owner')){
   const danger=el('details',''),no=d.power.refused['emergency-cycle'],go=no||halted?el('p','Blocked. '+(no||'All work is stopped')+'.'):act('Emergency off and on','emergency-cycle',{confirm:'data-loss'})
   if(!no&&!halted)go.className='primary danger'
   danger.append(el('summary','Emergency: frozen desktop'),el('p','Cuts power to a confirmed freeze. Unsaved work is lost. Never use it during updates or firmware work. It runs once and is not retried.'),go)
   ws.append(danger)
  }
 }
 }
 const remote=el('a','Open Chrome Remote Desktop')
 remote.className='away';remote.href='https://remotedesktop.google.com/access';remote.target='_blank';remote.rel='noopener noreferrer'
 const remoteLine=el('p','');remoteLine.append(remote)
 ws.append(remoteLine)
 showLive(data)
 ws.append(radioBox)
 place('Home')
 ws.append(dnsBox)
 if(overview.dns&&!bare)ws.append(...dnsChanges(overview.dns,can('home'),can('owner'),data.approvals||[]))
 place('Network')
 ws.append(...recordsView(can('owner')))
 place('Records')
 if(can('owner')){ws.append(settingsBox);showPush()}
 place('Settings')
 // The page is whole, so the sign-in goes now. A section can wait up to a minute for an answer of its own.
 const ready=showTab(tab)
 signedIn(true);if(first)wm.textContent='Signed in to Atlas'
 if(can('owner')&&passkeys.on)showDevices().catch(e=>devicesBox.replaceChildren(el('p','The devices are unavailable. '+e.message)))
 await Promise.all([loadUpdates(),loadNews(),loadSent(),ready])
 if(old())return
 if(can('worker'))try{
  const w=await api('workers/status')
  if(old())return
  ws.append(el('h2','Scripted worker'),el('p',w.active?many(w.running,'worker')+' running, in '+many(w.slots,'slot')+'.':'No worker is running.'),
   ...(w.leases||[]).map(l=>item(l.task,l.actor,'Attempt '+l.attempt+' with '+l.adapter+', since '+new Date(l.started_epoch*1000).toLocaleTimeString(),
    l.expired?'Its lease ran out or its worker lost access. The next claim or the button below ends it.':'')))
  if(can('owner'))ws.append(action('Recover expired or revoked lease',()=>api('workers/sweep',{},true)))
 }catch{}
 if(old())return
 place('Work')
}
function recordsView(owner){
 const current=session,out=[]
 if(overview.projects?.length){
  out.push(el('h2','Project index'),...overview.projects.map(p=>item(p.project,'revision '+p.revision,'Source: '+p.source,'Verified: '+p.verified,p.blocker?'Blocked by: '+p.blocker:'','Next: '+p.next,'Updated '+new Date(p.at).toLocaleString())))
 }
 out.push(el('h2','Shared notes'),...overview.memory.map(m=>{const n=item(m.project,'revision '+m.revision,m.note);n.classList?.add('note');return n}),...(overview.memory.length?[]:[el('p','No shared note is stored.')]),
  el('h2','What was done'),el('p',many(overview.audit_count,'recorded event')+(owner?'':'. Only the owner can read them')+'.'))
 if(!owner)return out
 const log=el('div',''),show=(text,kind)=>{const n=el('button',text);n.style.margin='4px 8px 4px 0';n.onclick=async()=>{
   try{const rows=await api('audit?kind='+kind);if(current===session)log.replaceChildren(...eventList(rows,kind))}
   catch(e){if(current===session)log.replaceChildren(el('p','The events are unavailable. '+e.message))}
 };return n}
 out.push(show('View recent events (owner)','events'),show('View denied requests (owner)','denied'),log)
 return out
}
