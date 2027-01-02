// How an agent works, in the owner's words. A saved version never changes, so a correction starts from it and becomes a new one.
function waysForm(){
 const box=el('details',''),note=el('p',''),who=el('select',''),how=el('textarea',''),effort=el('select',''),what=el('input',''),model=el('input',''),EFFORT={Low:'low',Medium:'medium',High:'high'}
 let known=[],from=null,sent=null
 box.className='ways';note.role='status';how.rows=8;how.maxLength=4000;what.type='text';what.maxLength=200;model.type='text';model.maxLength=80;model.autocapitalize='none';model.spellcheck=false
 box.append(el('summary','Write how an agent works'),el('p','These words go before every job of this agent, once the version is in use. Atlas keeps each version, and you try it on a job first. The agent that checks results is tried by a second opinion instead, which decides nothing. A Product Owner is tried on its own area. The pretend AI only repeats these words.'))
 for(const [label,n] of [['Agent to write for',who],['How it works, in your words',how],['Effort',effort],['Model (optional, such as sonnet or opus)',model],['What is new in this version (optional)',what]]){const l=el('label',label);n.className='field';l.append(n);box.append(l)}
 effort.append(...Object.keys(EFFORT).map(t=>el('option',t)))
 const clear=()=>{how.value=what.value=model.value='';effort.value='Medium';from=null;note.textContent=''},typed=()=>from?how.value!==from.instructions||EFFORT[effort.value]!==from.effort||model.value.trim()!==(from.model||'')||!!what.value:!!(how.value.trim()||what.value||model.value.trim())
 clear();how.oninput=what.oninput=model.oninput=()=>{note.textContent=''}
 box.renew=all=>{
  const id=who.value
  if(JSON.stringify(all.map(a=>[a.id,a.name]))!==JSON.stringify(known.map(a=>[a.id,a.name]))){who.replaceChildren(...all.map(a=>option(a.id,a.name+' ('+a.id+')')));if(all.some(a=>a.id===id))who.value=id}
  known=all
 }
 box.open_for=(a,v)=>{
  if(typed()){if(v||who.value!==a.id)note.textContent='You have unsaved text here. Save it or clear it first.'}
  else{clear();who.value=a.id;if(v){from=v;how.value=v.instructions;effort.value=Object.keys(EFFORT).find(k=>EFFORT[k]===v.effort);model.value=v.model||'';note.textContent='Starts from version '+v.number+'.'}}
  box.open=true;how.focus();box.scrollIntoView({block:'center'})
 }
 box.append(action('Save version',async()=>{
  const a=known.find(a=>a.id===who.value),all=[who,how,effort,model,what];note.textContent='';for(const n of all)n.disabled=true
  try{
   if(!how.value.trim())throw Error('Say how this agent works.')
   // Without an answer Atlas may have saved it. The same words then go out as the same request, also when a check brought a new revision.
   const path='crew/'+a.id+'/versions',words={instructions:how.value,effort:EFFORT[effort.value],note:what.value.trim()||null,...(model.value.trim()&&{model:model.value.trim()})},again=sent&&pendingWrites.has(sent)&&sent.startsWith(path+' ')?JSON.parse(sent.slice(path.length+1)):null
   const body={revision:again&&again.model===words.model&&Object.keys(words).every(k=>words[k]===again[k])?again.revision:a.revision,...words}
   sent=path+' '+JSON.stringify(body);await api(path,body)
   clear();box.open=false;crew.pick=a.id;crew.talk=null;crew.asked++;crew.drawn='';crew.back='ways'
  }catch(e){note.textContent=e.message;throw e}finally{for(const n of all)n.disabled=false}
 }))
 const undo=el('button','Clear this text');undo.onclick=()=>{clear();how.focus()};box.append(undo,note)
 return box
}
// One state in words for each version. Atlas says whether it was tried, at the kind of work this agent does.
// By the ID the loop is started for: checker by hand (loop.py), code-reviewer where it is installed (agents_home.py).
const isChecker=a=>['checker','code-reviewer'].includes(a.id),proven=(a,v)=>a.looks_after?v.tried:isChecker(a)?v.opinions.some(o=>['approved','changes'].includes(o.state)):v.worked
function wayState(a,v){
 if(a.looks_after)return v.in_use?'in use':v.tried?'tried, ready to use':'not tried yet'
 if(isChecker(a)){const last=v.opinions[v.opinions.length-1];return v.in_use?'in use':last?.state==='waiting'?'second opinion asked':proven(a,v)?'tried, ready to use':last?'gave no answer':'not tried yet'}
 const open=openJobs(crew.pick).filter(t=>t.trial===v.number).pop()
 return v.in_use?'in use':v.worked?'tried, ready to use':open?'trial '+jobState(open)[0]:v.trials.length?'not proven yet':'not tried yet'
}
function opinion(o){
 const said={approved:'It would approve it',changes:'It would ask for changes'},stands=o.stands==='approved'?'to approve it':'to ask for changes'
 return 'Second opinion on "'+o.title+'"'+(said[o.state]?o.real?' by a real AI':' by the pretend AI':'')+': '+(said[o.state]?said[o.state]+'. '+(o.state===o.stands?'The verdict that stands is the same.':'The verdict that stands is '+stands+'.')+' Reason: '+o.evidence:o.state==='waiting'?'asked, no answer yet.'+(o.stuck?' Nobody has begun it for a while. Asking again takes another result.':''):'no answer came.')
}
function waysList(a){
 const own=overview.identity.scopes.includes('owner'),press=(text,key,run)=>{const b=el('button',text);b.key=key;b.onclick=run;b.style.margin='4px 8px 4px 0';return b}
 if(crew.ways?.id!==a.id){crew.ways={id:a.id,asked:0};crew.read.clear();crew.older=false;loadWays()}
 const all=crew.ways.versions,send=(n,key,text,path='use',body={version:n})=>{const said=el('p',''),b=action(text,async()=>{said.textContent='';try{await api('crew/'+a.id+'/'+path,{revision:a.revision,...body})}catch(e){said.textContent=e.message;throw e}crew.back='ways'});b.key=key;said.role='status';return [b,said]}
 const head=el('h3','How it works');head.tabIndex=-1;head.key='ways'
 const out=[head,el('p',a.version?'By version '+a.version+'.':'By the fixed words every agent starts with.')]
 if(crew.ways.error)out.push(el('p',(all?'This list may be old. It could not be renewed. ':'The versions are unavailable. ')+crew.ways.error))
 else if(!all)out.push(el('p','Loading versions…'))
 const now=(all||[]).map(v=>({...v,in_use:v.number===a.version})),older=now.slice(5).filter(v=>!v.in_use)
 for(const v of now.filter(v=>crew.older||!older.includes(v))){
  const n=v.number,open=crew.read.has(n),row=item('Version '+n,wayState(a,v),(v.note?v.note+' · ':'')+(v.model?v.model+' · ':'')+v.effort+' effort · '+moment(v.at_epoch),open&&v.instructions,...v.opinions.map(o=>opinion(o)))
  row.append(press((open?'Hide':'Read')+' version '+n,'read '+n,()=>{open?crew.read.delete(n):crew.read.add(n);drawTalk()}))
  if(own){
   if(!isChecker(a)&&!a.looks_after&&!v.worked)row.append(press('Try version '+n,'try '+n,()=>giveBox.children[0].open_for(a,n)))
   row.append(press('New from '+n,'from '+n,()=>waysBox.children[0].open_for(a,v)))
   if(isChecker(a)&&(o=>o?.state!=='waiting'||o.stuck)(v.opinions[v.opinions.length-1]))row.append(...send(n,'ask '+n,'Ask version '+n+(v.opinions.length?' again':' for a second opinion'),'versions/'+n+'/opinion',{}))
   if(a.looks_after&&!v.tried)row.append(el('p','To try it, enter this number under Settings of the Product Owner on its app’s page.'))
   if(proven(a,v)&&!v.in_use)row.append(...send(n,'use '+n,'Use version '+n))
  }
  out.push(row)
 }
 if(older.length)out.push(press((crew.older?'Hide':'Show')+' older versions ('+older.length+')','older',()=>{crew.older=!crew.older;drawTalk()}))
 if(own){out.push(press('Write how '+a.name+' works','write',()=>waysBox.children[0].open_for(a)));if(a.version)out.push(...send(null,'fixed','Go back to the fixed words'))}
 return out
}
// Read again at every check, because an answer to a second opinion changes nothing else. It is only drawn when it is new.
async function loadWays(){
 const current=session,ways=crew.ways,id=ways.id,mine=++ways.asked,old=()=>current!==session||crew.ways!==ways||mine!==ways.asked,was=JSON.stringify([ways.versions,ways.error])
 try{
  const d=await api('crew/'+id+'/versions',undefined,false,10);if(old())return
  ways.versions=d.versions;ways.error=null
  // What was asked shows in the list now, so asking again is a new request.
  for(const k of [...pendingWrites.keys()])if(k.startsWith('crew/'+id+'/versions/')&&k.includes('/opinion '))pendingWrites.delete(k)
 }catch(e){if(old())return;ways.error=e.message}
 if(crew.pick===id&&JSON.stringify([ways.versions,ways.error])!==was)drawTalk()
}
// The overview of the last check. overview itself is only renewed by a full refresh.
const asRead=()=>daily.data||overview
// Said beside agents until a provider's own program has run here (TEAM-02).
const aiNote=()=>(asRead()?.providers||[]).some(p=>p.real_runs)?'':' Only the pretend AI has run so far.'
const openJobs=id=>crew.tasks.filter(t=>(t.agent||asRead().attempts.findLast(a=>a.task===t.id)?.agent)===id&&!['accepted','cancelled'].includes(t.status))
// In words: [state, whether the owner must act, why]. Those that need the owner go first, then the newest.
const MODES={normal:'Normal',gaming:'Gaming',idle:'Idle',maintenance:'Maintenance'}
const held=m=>m.held.reduce((n,h)=>n+h.tasks.length,0)
function modeLine(m){
 return [m.mode==='normal'?'':MODES[m.mode]+' is on since '+moment(m.since_epoch),held(m)&&many(held(m),'job is','jobs are')+' held back',m.draining.length&&many(m.draining.length,'heavy job is','heavy jobs are')+' still running',
  m.ending?.length&&many(m.ending.length,'job was','jobs were')+' cut off and may still run for a moment',m.checking?.length&&many(m.checking.length,'check is','checks are')+' running',
  m.not_free.length&&'graphics memory is not confirmed free',m.quiet&&'no heavy job is running'].filter(Boolean).join(' · ')
}
function modeView(m,pool,owner,auto){
 const out=[el('h2','Computer use · '+MODES[m.mode]),el('p',{normal:auto?.holds?'Heavy jobs wait because of the automatic hold below. Light ones may start.':'Any job may start when a slot is free.',gaming:'Heavy jobs wait and light ones still run. Heavy jobs already running are asked to stop. Nothing is ended by force.',idle:(auto?.holds?'Heavy jobs wait because of the automatic hold below. Light ones may start.':'Heavy jobs start one a minute, up to the free slots.')+' Late backups are shown above.',maintenance:'Only maintenance starts. What already runs goes on.'}[m.mode])]
 if(owner)out.push(...Object.keys(MODES).filter(k=>k!==m.mode).map(k=>action('Switch to '+MODES[k],()=>api('modes',{revision:m.revision,mode:k}))))
 if(auto){
  out.push(item('Automatic hold for games',!auto.enabled?'off':auto.holds?'holding':'watching',
   !auto.enabled?'When on, a sensor on the computer can hold heavy jobs back while a game runs. It never says which game.':auto.holds?auto.holds+(auto.returns_epoch?'. The first may start after '+moment(auto.returns_epoch):''):'No game is running, so this holds nothing back.',
   auto.enabled?(auto.sensors.map(s=>s.name+(s.signed_out?' is signed out':' last reported '+moment(s.last_report_epoch))).join(' · ')||'No report yet')+(auto.seen==='unknown'?'. To go on without the sensor, turn this off and use the modes above.':''):''))
  if(owner)out.push(action(auto.enabled?'Turn the automatic hold off':'Turn the automatic hold on',()=>api('presence',{revision:auto.revision,enabled:!auto.enabled})))
 }
 const stopping=new Map(m.draining.map(d=>[d.task,d]))
 for(const l of pool?.leases||[]){
  const d=stopping.get(l.task)
  out.push(item(l.task,l.expired?'lost its worker':d?(d.can_yield?'stopping':'still running'):'running',{light:'Light',heavy:'Heavy',gpu:'Heavy, uses the graphics card'}[l.load]+' · by '+l.worker,
   d&&(d.can_yield?(d.asked_epoch?'Asked to stop '+moment(d.asked_epoch):'It is asked at its next sign of life')+(d.saved_step?'. Saved up to step '+d.saved_step:'. Nothing saved yet'):(d.can_yield===false?'It cannot stop early':'It is not known whether it can stop early')+'. It ends by '+moment(d.ends_by_epoch)+' at the latest')))
 }
 if(!pool?.leases?.length)out.push(el('p','No job is running.'))
 for(const h of m.held)out.push(item(many(h.tasks.length,'job'),'held back',h.why,h.tasks.slice(0,5).join(', ')+(h.tasks.length>5?' and '+(h.tasks.length-5)+' more':'')))
 for(const f of m.not_free){
  out.push(item('Graphics memory of '+f.task,f.state==='no'?'still in use':'unknown',f.state==='no'?'Its worker said that the memory is not free.':'The job ended, but nobody confirmed that the memory is free.','Other jobs for the graphics card wait until it is.'))
  if(owner)out.push(action('I checked, '+f.task+' freed it',()=>api('modes/free/'+f.lease_id,{})))
 }
 return out
}
function scheduleView(all){
 const every=s=>s%86400===0?many(s/86400,'day'):s%3600===0?many(s/3600,'hour'):many(Math.round(s/60),'minute')
 return [el('h2','Scheduled work'),el('p','A schedule only adds a job. After a gap one job covers the latest time, and the others count as missed.'),
  ...[...all].sort((a,b)=>b.overdue-a.overdue).map(s=>item(s.title,!s.enabled?'off':s.overdue?(s.backup?'backup late':'late'):s.waiting_since_epoch?'due':'on time',
   s.owed_when_off?'It was switched off while one was owed. That one should have passed by '+moment(s.should_have_passed_by_epoch)+'.':s.overdue?(s.passed_epoch==null?'None has passed yet':'The last one that passed was for '+moment(s.passed_epoch))+'. The next should have passed by '+moment(s.should_have_passed_by_epoch)+'.':'',
   'Every '+every(s.every)+(s.next_epoch?' · next '+moment(s.next_epoch):'')+(s.missed?' · '+many(s.missed,'time')+' missed':''),s.last?'Last job: '+s.last.task+', '+s.last.status:'No job yet',s.backup?'On time only means that the job passed. It does not prove that the backup can be restored.':''))]
}
// The long text of a job, read when it is asked for. It stays open while the list is drawn again.
const jobTexts=new Map()
function detailsOf(t){
 if(!t.has_details)return []
 const text=jobTexts.get(t.id),b=el('button',(text==null?'Read':'Hide')+' the details'),p=el('p',text||''),current=session;b.key='details '+t.id;p.role='status';p.style.whiteSpace='pre-wrap'
 b.onclick=async()=>{
  if(text!=null){jobTexts.delete(t.id);return drawTalk()}
  try{const d=await api('tasks/'+t.id+'/details',undefined,false,10);if(current!==session)return;jobTexts.set(t.id,d.details);drawTalk()}catch(e){p.textContent=e.message}
 }
 return [p,b]
}
// The model that a try was to use, where another one answered.
function asked(x){const m=crew.ways?.id===x.agent&&crew.ways.versions?.find(v=>v.number===x.version)?.model;return m&&x.model&&!x.model.includes(m)?m:''}
function jobState(t){
 const me=overview.identity.scopes.includes('owner')?'you':'the owner',gone=(t.blocked_by||[]).filter(id=>crew.tasks.find(x=>x.id===id)?.status==='cancelled')
 if(t.held)return ['on hold, needs '+me,true,t.held]
 if(t.status==='review')return t.needs_review&&t.review!=='approved'?['waits for a check',false,'The last try passed. Someone else has to check it before it can be accepted']:['waits for '+me,true,'The last try passed. Accept it, send it back or cancel it']
 if(t.status==='running')return ['running',false]
 if(t.waits)return ['held back',false,t.waits]
 if(gone.length)return ['cannot start, needs '+me,true,'It waits for '+gone[0]+', which was cancelled']
 if(t.max_attempts!=null&&t.attempts>=t.max_attempts)return ['out of tries, needs '+me,true,many(t.attempts,'try','tries')+' used. Allow one more or cancel it']
 if(t.missing?.length)return ['cannot start there, needs '+me,true,t.missing.map(m=>'On the computer of '+m.worker+': '+m.why).join('. ')]
 if(t.blocked_by?.length)return ['waits for another job',false,'It waits for '+t.blocked_by.join(', ')]
 if(t.status==='failed')return [t.sent_back?'sent back by '+me:t.review==='changes'?'sent back by the checker':'last try failed',false,'It can be tried again'+(t.retry_at*1000>Date.now()?' after '+moment(t.retry_at):'')+(t.max_attempts==null?'':'. '+many(t.max_attempts-t.attempts,'try','tries')+' left')]
 return [t.status==='ready'?'not started':t.status,false]
}
// The tasks in Work: what needs the owner first, then what is still open, then the closed ones. The newest comes first in each.
function byNeed(tasks){
 const rank=t=>['accepted','cancelled'].includes(t.status)?2:jobState(t)[1]?0:1
 return [...tasks].reverse().sort((a,b)=>rank(a)-rank(b))
}
function taskRow(t,from=overview){
 const [state,,why]=jobState(t),last=from.attempts.filter(a=>a.task===t.id).at(-1)
 return item(t.title,state,why&&why+'.',last?'Last try '+(last.recorded_at?moment(last.recorded_at):'at an unknown time')+': '+last.evidence:'Not tried yet.',t.id+' · revision '+t.revision)
}
// The owner's own words on a result, which the next try is told (LINE-02). One form for each try and place, so that what is typed
// outlives a check and never goes on about another try.
const backForms=new Map(),ownerWords=a=>{const p=el('p',(overview.identity.scopes.includes('owner')?'You':'The owner')+' sent attempt '+a.number+' back: '+seenAs(a.sent_back));p.className='owner-words';return p}
function sendBack(t,place){
 const key=place+' '+t.id+' '+t.attempts,held=backForms.get(key);if(held){held.t=t;held.tell();return held.box}
 const box=el('details',''),head=el('summary','Send '+t.id+' back'),label=el('label','What should be different'),words=el('textarea',''),about=el('p',''),f={t,box,tell(){about.textContent='The next try is told your words and sees what was made. It uses one of the tries that are left.'+(f.t.status==='accepted'?' Work that was built on this has to be done again too.':'')}};f.tell()
 head.key='send back '+t.id;words.className='field';words.rows=3;words.maxLength=1000;words.key='words '+t.id;label.append(words)
 const go=action('Send it back with these words',async()=>{if(!words.value.trim())throw Error('Say what should be different.');await api('tasks/'+t.id+'/send-back',{revision:f.t.revision,words:words.value});backForms.delete(key)});go.key=t.id+' send back'
 box.className='sendback';box.append(head,about,label,go)
 backForms.set(key,f);return box
}
// What the owner can decide about a job that waits for them. Used where Work is hidden, so the decision is never out of reach.
function deciding(t){
 if(!overview.identity.scopes.includes('owner')||overview.controls?.stopped)return []
 if(!jobState(t)[1])return t.status==='review'?[sendBack(t,'agents')]:[]      // its check is still to come, and the owner may be first
 const post=(path,more)=>()=>api('tasks/'+t.id+'/'+path,{revision:t.revision,...more}),press=(text,work)=>{const n=action(text,work);n.key=t.id+' '+text;return n},stop=press('Cancel task',post('cancel'));stop.className=''
 return [...(t.status==='review'?[sentNote(t),press('Accept reviewed result',post('accept')),sendBack(t,'agents')]:[]),...(t.held&&t.status==='failed'?[press('Let it continue',post('continue'))]:[]),
  ...(['ready','failed'].includes(t.status)&&t.max_attempts!=null&&t.attempts>=t.max_attempts&&t.max_attempts<20?[press('Allow one more attempt',post('limits',{max_attempts:t.max_attempts+1}))]:[]),stop]
}
// What is known of a provider's limit. Without a reading it stays unknown.
function limitOf(name){const g=(asRead().fuel||[]).find(g=>g.provider===name);return !g||!g.enabled?'not watched':g.usable_pct==null?'unknown':(+g.usable_pct.toFixed(1))+'% may be used'+(g.resets_at_epoch?', resets '+when(g.resets_at_epoch):'')}
// Every try of an agent, the newest first: what it was made from, what came out and on which provider it ran.
function runList(a){
 const at=x=>x.recorded_at??(Date.parse(x.at)/1000||0),mine=[...(asRead().attempts||[]),...asRead().reviews||[]].filter(x=>x.agent===a.id).sort((x,y)=>at(y)-at(x)),box=el('details',''),key='runs '+a.id
 const top=el('summary',(overview.older_tasks?'Newest runs, ':'Runs, ')+mine.length);top.key=key;box.append(top,...mine.slice(0,20).map(x=>{
  const t=crew.tasks.find(t=>t.id===x.task)
  if(x.verdict)return item('Check of '+(t?.title||x.task)+' · try '+x.number,x.verdict==='approved'?'approved':'sent back',x.evidence,(at(x)?moment(at(x)):'at an unknown time')+(x.real?' · real AI':' · pretend AI'))
  const from=t?.inputs?.length&&(asRead().attempts||[]).findLast(y=>y.task===x.task)===x?'Made from '+t.inputs.map(i=>i.task+' attempt '+i.attempt+(i.current?'':', out of date')).join(', '):''
  const n=item((t?.title||x.task)+' · try '+x.number,x.outcome,x.evidence,(x.recorded_at?moment(x.recorded_at):'at an unknown time')+' · ran on '+(x.provider||'unknown')+(x.verdict?'':x.simulated===0?' · real AI':' · pretend AI')+(x.provider&&x.provider!==a.provider&&x.provider!=='script'?', it prefers '+a.provider:'')+' · model '+(x.model||'unknown')+(asked(x)?', asked for '+asked(x):'')+' · effort '+(x.effort||'unknown')+(x.commit?' · commit '+short(x.commit):''),from)
  if(x.sent_back)n.append(ownerWords(x));if(x.has_result)n.append(resultView(x,isDesign(t)));return n}),...(mine.length>20||overview.older_tasks&&mine.length?[el('p',overview.older_tasks?'Older ones are not listed here.':'And '+(mine.length-20)+' older.')]:mine.length?[]:[el('p','None yet.')]))
 box.open=opened.has(key);box.ontoggle=()=>{if(box.isConnected)box.open?opened.add(key):opened.delete(key)}
 return box
}
function jobList(id){
 const here=!tabs.includes('Work')
 const mine=openJobs(id).reverse().map(t=>[t,...jobState(t)]),rows=[...mine.filter(r=>r[2]),...mine.filter(r=>!r[2])],can=s=>overview.identity.scopes.includes(s)
 return [el('h3','Open jobs'),...rows.slice(0,10).map(([t,state,,why])=>{const box=item(t.title,state,t.id+(t.trial?' · trial of version '+t.trial:'')+(t.priority<5?' · before other jobs':t.priority>5?' · after other jobs':'')+(t.project?' · project '+t.project+', test '+t.test:''),why&&why+'.');box.append(...detailsOf(t));if(here)box.append(...deciding(t));return box}),
  el('p',!rows.length?'None.':(rows.length>10?'And '+(rows.length-10)+' more. ':'')+(here?'':can('owner')?'Accept or cancel them in Work.':can('task')?'Cancel them in Work.':'Work lists every job.'))]
}
async function loadTalk(more=0){
 const current=session,mine=++crew.asked,key=crew.pick,[one,other]=key.split(' '),old=()=>current!==session||mine!==crew.asked
 const l=crew.data.links.find(isPick),mark=l?l.messages+' '+l.last_at_epoch:'none',want=(crew.talk?.items?.length||100)+more,items=[]
 try{
  let d
  do{d=await api('crew/messages?one='+encodeURIComponent(one)+'&other='+encodeURIComponent(other)+'&days='+days()+'&skip='+items.length,undefined,false,10);if(old())return;items.push(...d.messages)}while(d.more&&items.length<want)
  crew.talk={items,mark,total:d.total,more:d.more}
 }catch(e){if(old())return;crew.talk={error:e.message}}
 drawTalk()
}
function lostAgents(why){lostAdvisors(why&&'The advisors are not current either.');jobTexts.clear();crew.data=crew.talk=crew.ways=null;crew.read.clear();crew.drawn='';crew.asked++;crew.listed++;agentsBox.replaceChildren(...(why?[el('h2','Agents'),el('p',why)]:[]))}
async function loadAgents(){
 await Promise.all([askAgents(),loadAdvisors(),loadNotes(),loadOwner()])
 // A press rebuilds the section. The keyboard goes to the switch, which has another name by now, or to the agent just saved.
 if(!crew.back||!crew.data)return
 const back=crew.back;crew.back=''
 if(!document.activeElement||document.activeElement===document.body){const n=[...agentsBox.querySelectorAll('button,h3')].find(n=>n.key===back);n?.focus({preventScroll:true});if(back!=='switch')n?.scrollIntoView({block:'center'})}
}
async function askAgents(){
 const current=session,mine=++crew.listed,old=()=>current!==session||mine!==crew.listed
 let d
 readDay(['features'],drawTopics)
 if(!crew.data)agentsBox.replaceChildren(el('p','Loading agents…'))
 try{d=await api('crew/map?days='+days(),undefined,false,10)}catch(e){if(!old())lostAgents('The agents are unavailable. '+e.message);return}
 if(old())return
 if(crew.ways&&crew.ways.id===crew.pick)loadWays()
 const agents=d.nodes.filter(n=>n.agent).map(n=>n.agent),now=JSON.stringify([d,agents.map(a=>openJobs(a.id)),(asRead().attempts||[]).filter(x=>x.agent).map(x=>[x.task,x.number,x.outcome]),asRead().fuel,dayModel(undefined,agents).agents.map(a=>a.id+a.state)]),fresh=!crew.data
 if(overview.identity.scopes.includes('owner')){if(!crewFormBox.children.length)crewFormBox.replaceChildren(agentForm());crew.topics=d.topics||[];crewFormBox.children[0].renew(agents)
  if(agents.length){if(!waysBox.children.length)waysBox.replaceChildren(waysForm());waysBox.children[0].renew(agents)}}
 if(overview.identity.scopes.includes('task')&&agents.length){if(!giveBox.children.length)giveBox.replaceChildren(jobForm());giveBox.children[0].renew(agents)}
 if(now===crew.drawn&&!fresh&&!crew.talk?.error){drawTopics();return}
 crew.data=d;crew.drawn=now;crew.wait=false
 if(fresh){const both=el('div','');both.className='crew';both.append(topicBox,crewMap,talkBox);agentsBox.replaceChildren(el('h2','Agents'),crewNote,crewViews,findBar,findNote,both)}
 drawCrew()
 if(crew.pick?.includes(' ')){
  const l=d.links.find(isPick),mark=l?l.messages+' '+l.last_at_epoch:'none'
  if(crew.talk?.mark!==mark)return drawTalk(),loadTalk()
 }
 drawTalk()
}
