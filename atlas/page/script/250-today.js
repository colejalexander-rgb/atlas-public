const controlBox=$('#controls'),SAMPLE='Sandbox · Sample data',LIVE='Live readings · Controls simulated',LIVE_ONLY='Live data'
// How a card says that it holds sample data. Only what can be seen counts.
const MARKED=/· (includes )?sample data/
const marked=()=>[statusBox,$('#hosts'),...ws.children].some(n=>!n.hidden&&MARKED.test(n.textContent))
// GigCheck, Job Search, Finance and Burble hold the owner's own records. The header must not call those sample data either.
function showTag(live=overview?.live){if(bare){$('.tag').textContent=LIVE_ONLY+(marked()?' · some samples':'');return}const d=gig.data,own=[d&&(d.count||d.removed.length||d.settings.revision>1)&&'GigCheck',(hunt.data?.held||jobs.data?.held||daily.parts.due?.held)&&'Job Search',(fin.data?.records||daily.parts.money?.held)&&'Finance',bur.data?.places.length&&'Burble',foodHolds()&&'Food',incomeHolds()&&'Income experiments',overview?.real_changes&&'pull requests'].filter(Boolean).join(', ').replace(/, ([^,]*)$/,' and $1');$('.tag').textContent=(live?LIVE:SAMPLE)+(own?(live?' · Your own ':', except ')+own:'')+(tabs.includes('Chat')?' · Chat is real':'')}
function showControls(data){
 // Sample cards say so themselves. The header must not call a real reading sample data.
 showTag(data.live)
 const can=scope=>data.identity.scopes.includes(scope),rows=[],s=data.controls,said=JSON.stringify([s,data.approvals,data.identity.scopes,bare])
 // A check without news leaves these alone. One with news puts the keyboard back on the same button of the same request, never on another one's.
 if(controlBox.said===said)return
 const held=controlBox.contains?.(document.activeElement)&&document.activeElement.key,button=(id,text,work)=>{const n=action(text,work);n.key=id+' '+text;return n}
 if(s&&s.stopped)rows.push(el('h2','All work is stopped'),el('p','Stopped '+ago(s.at)+'. New work and every scoped identity are refused. Status readings still arrive.'))
 if(s&&can('owner')){
  // Always a new request. Replaying an old stop would change nothing.
  const stop=button('all','Stop all work',()=>api('controls/stop',{},true))
  stop.className='primary danger';stop.title='Stop all work'
  rows.push(s.stopped?button('all','Resume work',()=>api('controls/resume',{revision:s.revision})):stop)
 }
 for(const a of data.approvals||[]){
  // A restart of the pretend desktop and a pause of the pretend resolver are practice too.
  if(!['waiting','approved'].includes(a.status)||bare&&['restart','dns-pause'].includes(a.action))continue
  rows.push(el('p',(a.status==='waiting'?'Waiting for approval: ':'Approved until '+new Date(a.expires_epoch*1000).toLocaleTimeString()+', once: ')+a.action+' '+a.target+', asked by '+a.actor))
  if(can('owner')&&a.status==='waiting')rows.push(button(a.id,'Approve for 10 minutes',()=>api('approvals/'+a.id+'/approve',{minutes:10})),button(a.id,'Deny',()=>api('approvals/'+a.id+'/deny',{})))
  if(!can('owner')&&a.status==='approved'&&a.action==='restart')rows.push(button(a.id,'Restart once',()=>api('home',{action:'restart',revision:a.revision,approval:a.id})))
 }
 controlBox.said=said;controlBox.replaceChildren(...rows)
 if(held){const n=rows.find(n=>n.key===held);n?n.focus({preventScroll:true}):focusTab()}
}
function forgetControls(){controlBox.said='';controlBox.replaceChildren();$('.tag').textContent=bare?LIVE_ONLY:SAMPLE}
if(globalThis.MutationObserver)new MutationObserver(()=>{if(bare&&overview)showTag()}).observe($('#workspace'),{childList:true,subtree:true,characterData:true,attributes:true,attributeFilter:['hidden']})
setInterval(()=>(newDay(),checkStatus()),30000)
document.addEventListener('visibilitychange',()=>{checkStatus();if(!document.hidden&&gig.shown&&tab==='Apps'&&credential&&overview)loadGig()})
// After midnight the week may be a new one, so an open page reads it again.
function newDay(){if(!document.hidden&&gig.shown&&tab==='Apps'&&credential&&overview&&gig.data&&gig.data.today!==today())loadGig();if(!document.hidden&&hunt.shown&&tab==='Apps'&&credential&&overview&&jobs.data&&jobs.day!==today())loadJobs()}
async function sampleReadings(){
 const t=new Date().toISOString(),old=new Date(Date.now()-5*3600000).toISOString()
 const base={kind:'host',simulated:true,mode:'active',last_attempt:'success',last_attempt_at:t,last_success_at:t,max_age_minutes:5}
 await api('status/report',{reading:{...base,id:'sample-computer',payload:{condition:'up',cpu_pct:16,memory_pct:44,disk_pct:72,uptime_s:400000,services:[{name:'atlas',state:'running'}],
  backup:{result:'success',completed_at:old,target_hours:48,restore_verified:true,restore_at:old}}}})
}
// Today (ORBIT-01). today.js works out what is said. This reads the parts, draws them and leads to what is named.
const todayBox=el('div',''),dayBox=el('div',''),hero=el('section',''),heroSaid=el('div',''),mesh=el('canvas',''),pause=el('button','')
const daily={data:null,read:'',parts:{},why:{},asked:0,drawn:'',all:false,money:null}
todayBox.id='today';hero.className='hero';dayBox.className='day-cards';mesh.setAttribute('aria-hidden','true');pause.type='button';pause.className='motion'
hero.append(mesh,heroSaid,pause);todayBox.append(hero,dayBox)
const clock=t=>new Date(t*1000).toLocaleTimeString([],{hour:'2-digit',minute:'2-digit'}),sameDay=t=>new Date(t*1000).toDateString()===new Date().toDateString(),when=t=>t==null?'at an unknown time':sameDay(t)?'at '+clock(t):moment(t)
const lastOf=id=>[...ws.children].find(n=>n.task===id)?.previousElementSibling
// The app that was open before is passed on the way and is no place the owner went to. Back knows the wanted one from the start, also while it loads.
// An app named by Today or by the search opens on its records, also when its settings were open last.
const APPVIEW={'Job Search':()=>{if(jobs.view==='settings')jobs.view='today'},'Finance':()=>fin.view==='Settings'&&goFin('Overview'),'GigCheck':()=>{if(gig.view==='Settings'){gig.view='Offer';if(gig.data)drawGig()}},'Burble':()=>{if(bur.view==='Settings'){bur.view='Drop zones';if(bur.data)drawBur()}},Food:()=>{if(eat.view==='Settings'){eat.view='Cook';if(eat.data)drawFood()}},'Income experiments':()=>{if(income.view==='Settings'){income.view='Experiments';if(income.tabs)drawIncome()}}}
function goApp(name,then){APPVIEW[name]?.();leadTo(name,then)}
function leadTo(name,then){
 const mine=trail.app={name}
 goTo('Apps',()=>{const b=[...document.querySelectorAll('#apps button')].find(b=>b.textContent===name);if(b&&b.ariaCurrent!=='true')b.click();return b&&then?then():b}).finally(()=>{if(trail.app===mine)trail.app=null,been()})
}
function goFeature(id){opened.add(id);goTo('Development',()=>{const n=[...featuresBox.querySelectorAll?.('.feature')||[]].find(n=>n.feature===id);if(n){n.open=true;if(n.parentElement!==featuresBox)n.parentElement.open=true}return n?.firstChild})}
// Each row leads to the thing itself, where its buttons are. Today decides nothing.
function goNeed(n){
 if(n.kind==='feature')return goFeature(n.id)
 if(n.kind==='change')return goChange(n.change)
 if(n.kind==='task'&&!tabs.includes('Work'))return n.agent&&tabs.includes('Agents')?goAgent(n.agent):null
 if(n.kind==='task')return goTo('Work',()=>{const r=lastOf(n.id);if(r)r.tabIndex=-1;return r})
 if(n.kind==='job'){let opening;return goApp('Job Search',()=>{if(!opening){if(!jobs.data&&!jobs.lost)return null;opening=showJob(n.id)}return hunt.open===n.id?hunt.parts.posting.querySelector('button'):null})}
 if(n.kind==='approval'){const p=[...controlBox.children].find(p=>p.textContent.includes(n.title.replace(/^Allow /,'')));(p?.nextElementSibling||controlBox.firstChild)?.focus();return}
 goTo('Work')
}
// Not every sign-in has the section a row would lead to. Then the row only says it.
const leads=n=>!['task','schedule'].includes(n.kind)||tabs.includes('Work')||!!n.agent&&tabs.includes('Agents'),way=n=>leads(n)?()=>goNeed(n):null
const NEEDICON={approval:'Agents',feature:'Development',change:'Development',task:'Work',job:'Job Search',schedule:'Late'}
// One row that leads somewhere: a symbol, what it is, one line about it and its state.
function dayRow({key,symbol,title,line,state,tone='',go,more}){
 const b=el(go?'button':'div',''),words=el('span',''),s=el('em',state);if(go)b.type='button';b.className='day-row '+tone;b.key=key;b.onclick=go
 words.append(el('b',title),...[line,more].filter(Boolean).map(t=>el('small',t)))
 if(symbol){const i=el('i','');i.append(icon(symbol));b.append(i)}
 b.append(words,s);return b
}
function dayCard(title,count,link,...rows){
 const box=el('div',''),top=el('div',''),h=el('h2',title);box.className='day-card';top.className='row'
 if(count!=null){h.append(' ');const n=el('span',String(count));n.className='much';h.append(n)}
 top.append(h);if(link){const b=el('button',link[0]);b.type='button';b.key='all '+title;b.onclick=link[1];top.append(b)}
 box.append(top,...rows);return box
}
const plainRow=t=>{const p=el('p',t);p.className='none';return p}
const AGENT={working:'Working',silent:'No answer','needs you':'Needs you',waiting:'Waiting',idle:'Idle',off:'Off',unknown:'Unknown'}
function agentLine(a){
 if(a.job)return (a.job.title)+(a.state==='working'?a.job.since?' · since '+clock(a.job.since):'':a.state==='silent'?' · its time ran out at '+clock(a.job.until):' · was running at '+daily.read)
 return a.why||(a.last?'Last: '+(a.last.outcome==='passed'?'passed ':a.last.outcome+' ')+when(a.last.ended):a.state==='off'?'Switched off':'No job yet')
}
// Made-up work says so in its row. Without the practice parts nothing else on the page would.
const sample=n=>n.simulated||n.kind==='task'&&bare?'Simulated · ':''
// What Today and Agents both say, from the same reading.
function dayModel(now=new Date(),agents){
 const p=daily.parts,o=asRead()
 return AtlasToday.today({o:agents?{...o,crew:agents}:o,features:p.features??null,changes:p.changes?.changes??null,projects:p.changes?.projects,due:p.due?.due??null,state:jobState,lost:!!failed,now:+now,bare,owner:overview.identity.scopes.includes('owner')})
}
function drawToday(){
 if(!overview)return
 const owner=overview.identity.scopes.includes('owner'),p=daily.parts,now=new Date(),lost=!!failed
 // Not read yet and could not be read are both unknown. Only the words differ.
 const wait=k=>!(k in p)&&!lost
 const t=dayModel(now)
 const reading=wait('features')||owner&&(wait('changes')||wait('due')),greet=AtlasToday.greeting(now.getHours())
 const said=JSON.stringify([t,p.due,p.money,daily.why,lost&&failed,daily.read,daily.all,greet,now.toDateString(),reading,wait('money')])
 if(said===daily.drawn&&dayBox.children.length)return
 daily.drawn=said
 const held=todayBox.contains?.(document.activeElement)&&document.activeElement.key
 // The briefing: how old this is, what needs a look, and the way to the first of it.
 const date=el('small',now.toLocaleDateString('en-US',{weekday:'long',month:'long',day:'numeric'})+' · '+(lost?'last read '+daily.read:'read '+daily.read)),h1=el('h1','Good '),i=el('i',greet+'.'),counts=el('div','');h1.append(i);counts.className='counts'
 const count=(text,key,go,tone)=>{const b=el('button',text);b.type='button';b.key=key;b.className=tone||'';b.onclick=go;counts.append(b)}
 const some=t.waiting>4&&!daily.all,list=()=>{daily.all=true;drawToday();const n=dayBox.firstChild?.querySelector?.('.day-row,p');if(n){if(n.tagName!=='BUTTON')n.tabIndex=-1;n.focus({preventScroll:true});n.scrollIntoView({block:'center'})}}
 count(t.waiting?(t.sure||reading?'':'At least ')+t.waiting+(t.waiting===1?' needs a look':' need a look'):reading?'Reading…':t.sure?'Nothing needs a look':'Unknown what needs a look','count needs',list,t.waiting?'hot':'')
 count(t.working==null?'Agents unknown':many(t.working,'agent')+' working','count agents',()=>goTo(tabs.includes('Agents')?'Agents':'Development'),t.working?'on':'')
 count(t.blocked==null?(wait('features')?'Development…':'Development unknown'):t.blocked?many(t.blocked,'feature')+' blocked':'No feature blocked','count blocked',()=>{const n=[...dayBox.querySelectorAll?.('.day-row')||[]].find(n=>n.key==='progress '+t.features?.[0]?.id);t.blocked&&n?(n.focus({preventScroll:true}),n.scrollIntoView({block:'center'})):goTo('Development')},t.blocked?'hot':'')
 const briefing=lost?'Atlas could not be read again. '+failed:t.needs.length?'':reading?'Reading what is new.':!t.sure?'A part is not known, so this may not be all.':t.proven?'Last proven: '+t.proven.title+'. '+t.proven.line+' '+when(t.proven.at)+'.':'Nothing waits for you. No proven outcome is recorded yet.'
 heroSaid.replaceChildren(date,h1,counts,...(briefing?[Object.assign(el('p',briefing),{className:lost?'read-failed':''})]:[]))
 // What needs a look, the most pressing first.
 const needs=dayCard('Needs attention',t.waiting||null,null,...t.needs.slice(0,some?3:undefined).map(n=>dayRow({key:n.key,symbol:NEEDICON[n.kind],title:n.title,line:sample(n)+n.line,state:n.state,tone:n.rank===2||n.late?'hot':'',go:way(n)})),
  ...(some?[Object.assign(el('button','Show all '+t.waiting),{type:'button',key:'all needs',onclick:list})]:[]),
  ...(t.waiting?[]:[plainRow(reading?'Reading…':t.sure?'Nothing waits for you.':'Unknown.')]),
  ...(t.sure||reading?[]:[plainRow([lost&&'This is from '+daily.read+'.',...[['features','Features'],['changes','Open changes'],['due','Follow-ups']].map(([k,name])=>daily.why[k]&&name+' could not be read. '+daily.why[k]),t.changes?.unread?.length&&'What is open now is not known for '+t.changes.unread.join(', ')+'.'].filter(Boolean).join(' ')||'A part could not be read.')]))
 needs.classList?.add('wide')
 const share=f=>{const box=el('span',''),bar=el('span','');box.className='share';for(let i=0;i<Math.min(f.total,24);i++)bar.append(Object.assign(el('i',''),{className:i<Math.round(f.proven/f.total*Math.min(f.total,24))?'got':''}));bar.setAttribute('aria-hidden','true');box.append(bar,el('small',f.proven+' of '+many(f.total,'check')+' proven'));return box}
 const featureRow=f=>{const b=dayRow({key:'progress '+f.id,title:f.title,line:(f.blocked?'Blocked: '+f.blocked+'. ':'')+f.next+(f.next.endsWith('.')?'':'.'),state:sentence(f.stage),tone:f.blocked?'hot':'',go:()=>goFeature(f.id),more:[f.simulated&&'Sample',f.agents.length&&f.agents.join(', ')+' at work',f.changed&&'changed '+when(f.changed)].filter(Boolean).join(' · ')});if(f.total)b.children[0].append(share(f));return b}
 // Every blocked feature is listed, because the count above leads here.
 const shownF=Math.max(4,t.blocked||0)
 const c=t.changes,named2=new Set(t.needs.map(n=>n.key)),rest=(c?.list||[]).filter(x=>!named2.has('change:'+x.repo+'#'+x.number))
 const development=dayCard('Development',null,['All development',()=>goTo('Development')],
  ...(t.features?t.features.slice(0,shownF).map(featureRow):[plainRow(wait('features')?'Reading the features…':'The features could not be read. '+(daily.why.features||''))]),...(t.features?.length>shownF?[plainRow('And '+many(t.features.length-shownF,'more feature','more features')+'.')]:[]),
  ...(c?.open?[...(t.features?.length?[]:rest.slice(0,4).map(x=>dayRow({key:'open '+x.repo+x.number,title:x.title,line:sample(x)+x.repo+' #'+x.number,state:changeState(x),go:()=>goChange(x)}))),plainRow(many(c.open,'open change')+': '+[c.failed&&c.failed+' failed',c.ready&&c.ready+' ready for you',(c.open-c.failed-c.ready)&&(c.open-c.failed-c.ready)+' waiting or in draft'].filter(Boolean).join(', ')+'.')]:c&&!c.unread.length&&t.features?.length===0?[plainRow('No feature is under way and no change is open.')]:t.features?.length===0?[plainRow(owner&&!c&&!wait('changes')?'No feature is under way. The open changes could not be read.':'No feature is under way.')]:[]))
 const crewCard=dayCard('Agents',null,tabs.includes('Agents')?['All agents',()=>goTo('Agents')]:null,...t.agents.slice(0,5).map(a=>dayRow({key:'agent '+(a.id||a.name),title:a.name,line:agentLine(a),state:AGENT[a.state],tone:{working:'on','needs you':'hot',silent:'hot'}[a.state]||'',more:a.job?.feature&&'For '+a.job.feature,go:a.id&&tabs.includes('Agents')?()=>goAgent(a.id):tabs.includes('Work')?()=>goTo('Work'):null})),
  ...(t.agents.length>5?[plainRow('And '+(t.agents.length-5)+' more.')]:t.agents.length?[]:[plainRow('No agent is added yet.')]),...(lost?[plainRow('Whether one works now is unknown.')]:[]),...(t.agents.length&&aiNote()?[plainRow(aiNote().trim())]:[]))
 const cards=[needs]
 if(owner){
  const d=p.due,m=p.money
  cards.push(dayCard('Coming up',null,['Job Search',()=>goApp('Job Search')],...(!d?[plainRow(wait('due')?'Reading the follow-ups…':'The follow-ups could not be read. '+(daily.why.due||''))]:!d.held?[plainRow('Job Search holds no records yet.')]:t.soon.length?t.soon.slice(0,4).map(x=>dayRow({key:'job:'+x.id,symbol:'Job Search',title:x.next_action||'Follow up',line:x.title+' at '+x.company,state:dayText(x.day).replace(/, \d{4}$/,''),go:()=>goNeed({kind:'job',id:x.id})})):[plainRow('No next step is due in the coming week.')])),
   dayCard('How long the cash lasts',null,['Finance',()=>goApp('Finance',finRunwayTarget)],...(!m?[plainRow(wait('money')?'Working out the figures…':'Finance could not be read. '+(daily.why.money||''))]:!m.held?[plainRow('Finance holds no records yet.')]:[...(daily.why.money?[plainRow('Finance could not be read again. '+daily.why.money)]:[]),...cashReviewRows(m.end),el('h3','Cash less cards'),Object.assign(el('strong',m.value==null?'Not known':dollars(m.value)),{className:'sum'}),plainRow(m.newest?'From records up to '+dayText(m.newest)+', '+oldText(m.newest)+'.':'No posted transaction is in these records.'),...m.look.map(x=>plainRow(flat(x)))])))
 }
 cards.push(development,crewCard)
 cards.push(dayCard('Recent outcomes',null,null,...(t.outcomes.length?t.outcomes.map(x=>dayRow({key:'done '+x.key,title:x.title,line:sample(x)+x.line+' '+when(x.at),state:x.proven?'Proven':x.good?'Passed':'Not passed',tone:x.good?'on':'hot',go:way(x)})):[plainRow(wait('features')?'Reading…':t.sure||p.features?'None is recorded yet.':'Unknown.')])))
 cards.at(-1).classList?.add('wide')
 dayBox.replaceChildren(...cards)
 if(held){const n=[...todayBox.querySelectorAll('button')].find(n=>n.key===held);n?n.focus({preventScroll:true}):focusTab()}
 drawMesh()
}
// The day the cash runs out, whether it can be trusted and what moved it (FIN-17). apps/finance/endday.js works it out.
const LATER='more than 24 months away',endText=t=>flat(finPlain(t)).replace(/\b\d{4}-\d\d-\d\d\b/g,dayText)
function moveText(from,to,days){return days?many(Math.abs(days),'day')+(days>0?' later':' sooner'):to?'from '+LATER+' to '+dayText(to):'from '+dayText(from)+' to '+LATER}
const MOVED={
 payments:s=>[['waits','Due, but not booked yet: '],['early','Paid before its day: '],['late','Booked after its day: ']].map(([how,t])=>[t,s.payments.filter(x=>x.how===how).map(x=>x.name).join(', ')]).filter(x=>x[1]).map(x=>x.join('')).join('. '),
 balance:s=>'The balance is '+dollars(Math.abs(s.actual-s.expected))+(s.actual<s.expected?' lower':' higher')+' than planned',
 income:s=>'Monthly income went from '+dollars(s.was)+' to '+dollars(s.now),
 commitments:s=>s.was===s.now?'Your bills and loans were changed':'Bills and loans went from '+dollars(s.was)+' to '+dollars(s.now)+' a month',
 everyday:s=>'Everyday spending went from '+dollars(s.was)+' to '+dollars(s.now)+' a month',
 undated:()=>'A bill has no next date, so Atlas guesses its month. Enter one in Finance'}
// What else can be behind a balance that is off.
function offText(s){return s.typed?'You typed a balance or changed an account since, so part of this can be a correction.':s.other?dollars(Math.abs(s.other))+' of the change since then is not in the payments Atlas knows. An account may be new or gone, or payments may be missing.':''}
function endRows(e){
 const big=t=>Object.assign(el('strong',t),{className:'sum'}),v=e.value
 if(!v){const why=e.unknown.find(t=>!finSettingName(t));return [big('Not known'),plainRow(why?endText(why):e.unknown.every(t=>t.startsWith('plan.'))?'Finance has a question for you on How long the cash lasts.':'Some private settings are missing. Finance says what cannot be worked out.')]}
 const out=[big(finPlanSpan(v))],m=v.moved
 if(v.distrust.length){
  const box=el('div','');box.className='doubt';box.append(el('b','Don’t count on this date yet'),...v.distrust.map(t=>el('p',endText(t))),el('p','You can put this right in Finance, on the card with the same name.'));out.push(box)
 }
 if(!m)out.push(plainRow('What moved it is not known. '+endText(v.unmoved)))
 else{
  out.push(Object.assign(el('p',!m.from&&!m.to?'On '+dayText(m.since)+' it was '+LATER+' too.':m.from===m.to?(m.steps.length?'The same day as on '+dayText(m.since)+', but not for the same reasons:':'The same day as on '+dayText(m.since)+'.'):sentence(moveText(m.from,m.to,m.days))+(m.days?' than on ':' since ')+dayText(m.since)+(m.steps.length>1?'. What moved it:':', because:')),{className:'moved'}))
  for(const s of m.steps)out.push(dayRow({key:'moved '+s.kind,title:MOVED[s.kind](s),line:s.kind==='balance'?offText(s):'',state:moveText(s.from,s.to,s.days),tone:!s.to||s.from&&s.to>s.from?'on':'hot'}))
  if(m.uneven&&m.steps.some(s=>s.kind==='balance'))out.push(plainRow('Income is counted evenly by day, so a payday moves the date too.'))
 }
 if(v.others)out.push(plainRow(many(v.others,'other thing')+' could make it wrong. Finance lists '+(v.others===1?'it':'them')+'.'))
 return out
}
function cashReviewRows(end){
 const v=end.value,first=v?.distrust[0]
 if(!first)return endRows(end)
 const note=plainRow('Runway unconfirmed · '+endText(first)),details=el('details','')
 details.append(el('summary','Runway details'+(v.distrust.length>1?' · '+many(v.distrust.length-1,'more warning','more warnings'):'')),...endRows(end))
 return [note,details]
}
// The figures take a moment to work out, so they are kept for ten minutes and for the day.
async function readMoney(){
 const current=session,kept=daily.money;if(kept&&kept.day===today()&&Date.now()-kept.at<6e5)return kept.said
 const d=await api('ledger/screen',undefined,false,60);if(!d.records)return {held:false}
 const files=JSON.parse(d.records),own=d.settings?JSON.parse(d.settings):null,now=new Date();let f
 try{f=FinanceFigures.figures(files,own,{now})}catch(e){if(!own)throw e;f=FinanceFigures.figures(files,null,{now})}
 // What a week ago looked like is an extra. Without it the day itself still stands.
 let week,end;try{const w=await api('ledger/edit/week?today='+today()+'&zone='+encodeURIComponent(Intl.DateTimeFormat().resolvedOptions().timeZone),undefined,false,30);if(w.version===d.edit?.version)week=w.week}catch{}
 await new Promise(r=>setTimeout(r,0))
 try{end=FinanceEndDay.endDay(files,own,{now,week})}catch(e){end={value:null,unknown:['It could not be worked out. '+finPlain(e.message)]}}
 const newest=f.transactions.reduce((m,r)=>r.status==='posted'&&/^\d{4}-\d\d-\d\d$/.test(r.date)&&r.date<=f.today&&r.date>m?r.date:m,'')
 const said={held:true,value:f.accounts.value?.position??null,newest,end,look:f.attention.items.slice(0,2).map(i=>i.text)}
 if(current===session)daily.money={said,day:today(),at:Date.now()};return said
}
// The overview and when it was read belong together, whichever section is open.
function daySeen(data){daily.data=data;daily.read=clock(Date.now()/1000)}
const PARTS={features:async()=>(await api('features',undefined,false,10)).features,changes:()=>api('changes',undefined,false,10),due:()=>api('job-search/due?day='+today(),undefined,false,10),money:readMoney}
// The money card keeps the last figures when a later read fails, and says so beside them.
async function readDay(names,draw){
 const current=session,mine=++daily.asked,old=()=>current!==session||mine!==daily.asked
 await Promise.all(names.map(async name=>{try{const v=await PARTS[name]();if(old())return;daily.parts[name]=v;delete daily.why[name]}catch(e){if(old())return;if(name!=='money')daily.parts[name]=null;daily.why[name]=e.message}draw();if(name==='due'||name==='money')showTag()}))
}
function loadToday(){
 drawToday()
 return readDay(overview.identity.scopes.includes('owner')?Object.keys(PARTS):['features'],drawToday)
}
function forgetToday(){daily.asked++;Object.assign(daily,{data:null,read:'',parts:{},why:{},drawn:'',all:false,money:null});heroSaid.replaceChildren();dayBox.replaceChildren()}
// The drawing is only decoration. It rests out of sight, when paused and when the system asks for less motion, and says nothing about activity.
const calm=globalThis.matchMedia?.('(prefers-reduced-motion:reduce)'),spin={on:true,seen:false,at:0,last:0,frame:0}
try{spin.on=localStorage.atlasMotion!=='off'}catch{}
const moves=()=>spin.on&&spin.seen&&!calm?.matches&&!document.hidden&&tab==='Today'
function showPause(){pause.hidden=!!calm?.matches;pause.textContent=spin.on?'Pause the drawing':'Move the drawing';pause.title=pause.textContent;const box=icon(spin.on?'Pause':'Play');pause.prepend?.(box)}
pause.onclick=()=>{spin.on=!spin.on;try{localStorage.atlasMotion=spin.on?'on':'off'}catch{}showPause();turnMesh()}
function drawMesh(){
 const w=mesh.clientWidth,h=mesh.clientHeight,g=mesh.getContext?.('2d');if(!w||!g)return
 const d=Math.min(2,devicePixelRatio||1),t=spin.at,{sin,cos,PI}=Math;let seed=7;const random=()=>(seed=(seed*16807)%2147483647)/2147483647
 if(mesh.width!==Math.round(w*d)||mesh.height!==Math.round(h*d)){mesh.width=Math.round(w*d);mesh.height=Math.round(h*d)}
 g.setTransform(d,0,0,d,0,0);g.clearRect(0,0,w,h)
 const s=Math.min(w*.245,h*.83);g.translate(w*(w<560?.857:.773),h*.5);g.rotate(-.34)
 for(let i=0;i<190;i++){const x=(random()-.5)*w*1.1,y=(random()-.5)*h*1.6;g.fillStyle='rgba(208,217,255,'+Math.max(0,random()*.5+.12*sin(t+i))+')';g.fillRect(x,y,1.3,1.3)}
 g.globalCompositeOperation='lighter'
 for(let j=0;j<80;j++){
  const v=j/79*PI*2,strong=j%8===0;g.beginPath()
  for(let i=0;i<=144;i++){const a=i/144*2*PI,k=a*3+v+t*.45,r=.74+.155*cos(k)+.075*sin(a*2+t*.33);g.lineTo(s*(r*cos(a)+.055*sin(k)),s*(.64*r*sin(a)+.21*sin(k)+.12*cos(a*2+t*.4)))}
  g.strokeStyle='rgba('+Math.round(115+65*cos(v))+','+Math.round(120+92*sin(v))+',244,'+(strong?.61:.24)+')';g.lineWidth=strong?.94:.66;g.stroke()
 }
 for(let i=0;i<3;i++){
  const rx=s*(1.13+i*.14),ry=s*(.38+i*.103),q=t*(.25-.04*i)+[.5,2.76,4.6][i],x=rx*cos(q),y=ry*sin(q)
  g.save();g.rotate(i*.36-.18);g.beginPath();g.ellipse(0,0,rx,ry,0,0,7);g.lineWidth=.72;g.strokeStyle='#b1cfff59';g.stroke()
  const glow=g.createRadialGradient(x,y,0,x,y,18);glow.addColorStop(0,'#a6bfffaa');glow.addColorStop(1,'#869aff00');g.fillStyle=glow;g.fillRect(x-18,y-18,36,36)
  g.beginPath();g.arc(x,y,i?2.7:3.8,0,7);g.fillStyle='#eef9ff';g.fill();g.restore()
 }
 g.globalCompositeOperation='source-over'
}
function turnMesh(){
 if(spin.frame||!moves())return
 spin.last=0
 const step=now=>{if(!moves()){spin.frame=0;return}if(now-spin.last>32){if(spin.last)spin.at+=Math.min(60,now-spin.last)/1000;spin.last=now;drawMesh()}spin.frame=requestAnimationFrame(step)}
 spin.frame=requestAnimationFrame(step)
}
if(globalThis.IntersectionObserver)new IntersectionObserver(all=>{spin.seen=all.at(-1).isIntersecting;turnMesh()}).observe(hero)
if(globalThis.ResizeObserver)new ResizeObserver(drawMesh).observe(mesh)
calm?.addEventListener('change',()=>{showPause();turnMesh()});document.addEventListener('visibilitychange',turnMesh)
showPause()
