// Job Search by the day (JOB-12): a few picks, one job at a time, and where each application stands. job_day.py works it out.
// The list with every posting is one of the views. Whatever a posting says goes in as text.
const jobDay=el('div',''),allJobs=el('div',''),jobs={data:null,lost:'',read:'',asked:0,view:'today',goal:5,later:[],shown:'',fresh:0,why:'',told:{},busy:false,settle:null,drawn:'',from:'',texts:new Map(),day:''}
jobDay.id='jobday';allJobs.append(fetchBox,huntBox)
const JOBVIEWS={today:'Today',decide:'Decide',applied:'Applied',all:'All jobs'}
const LEFTOUT={pay:'pays no more than a job you refused for its pay',too_senior:'is marked senior',location:'is in a place you refused',work:'is a kind of work you refused three times',limit_pay:'pays less than your lowest',limit_years:'asks for more years than your limit',limit_drive:'is further away than your limit',limit_title:'has a title you leave out'}
const jobMoney=v=>'$'+Math.round(v).toLocaleString('en-US')
const daysAgo=t=>{const d=new Date(t),now=new Date();d.setHours(0,0,0,0);now.setHours(0,0,0,0);return Math.round((now-d)/864e5)}
const inWeek=()=>{const d=new Date();d.setDate(d.getDate()+7);return d.getFullYear()+'-'+String(d.getMonth()+1).padStart(2,'0')+'-'+String(d.getDate()).padStart(2,'0')}
const jobButton=(name,go,key=name)=>{const b=el('button',name);b.type='button';b.key=key;b.onclick=go;return b}
// The job on the screen stays there while it is a pick, whatever a new reading brings. Later puts a pick behind the others.
const jobQueue=()=>{const p=jobs.data?.picks||[],at=x=>x.id===jobs.shown?-2:jobs.later.indexOf(x.id);return [...p].sort((a,b)=>at(a)-at(b))}
// own is the reading that a press waits for. It ends the press, and any other reading leaves it alone.
async function loadJobs(own){
 if(jobs.busy&&!own)return
 const current=session,mine=++jobs.asked,old=()=>current!==session||mine!==jobs.asked
 if(jobs.day!==today()){jobs.day=today();jobs.goal=5;jobs.later=[];jobs.shown=''}
 const began=new Date();began.setHours(0,0,0,0)
 try{
  if(jobs.settle)await settleJob()
  if(old())return
  const d=await api('job-search/day?day='+jobs.day+'&since='+encodeURIComponent(began.toISOString().slice(0,19)+'+00:00')+'&goal='+jobs.goal,undefined,false,15)
  if(old())return
  if(!Array.isArray(d.picks))throw Error('Atlas sent nothing to show.')
  // The first postings came in while the list was open. It stays open.
  if(jobs.data&&!jobs.data.held&&d.held)jobs.view='all'
  jobs.data=d;jobs.lost='';jobs.read=new Date().toLocaleTimeString()}
 catch(e){if(old())return;jobs.lost=e.message}
 if(own)jobs.busy=false
 drawJobs();if(jobs.view==='apply')loadApply()
 if(jobs.moved){jobs.moved=false;if(jobs.view==='decide'&&hunt.shown&&tab==='Apps')jobNext()}
}
// Drawn again only when it says something new, so that the keyboard and an open text stay where they are.
function drawJobs(fresh){
 const d=jobs.data,empty=d&&!d.held
 allJobs.hidden=!(empty||jobs.view==='all')
 if(jobs.view==='decide'){const p=jobQueue()[0];if(p)jobShows(p.id)}
 const now=JSON.stringify([d,jobs.lost,jobs.view,jobs.later,jobs.shown,jobs.why,jobs.told,jobs.busy,jobs.all,seek.data?.on]);if(now===jobs.drawn&&!fresh)return;jobs.drawn=now
 // Without records the list below says what to do.
 if(empty){jobDay.replaceChildren();return}
 const held=jobDay.contains?.(document.activeElement)&&document.activeElement,key=held&&held.key
 // These parts stay, so that a screen reader hears what is said in the second.
 if(!jobDay.children.length){const q=jobs.parts={row:el('div',''),told:el('div',''),said:el('p',''),undo:el('span',''),body:el('div','')};q.row.className='jobviews';q.row.role='group';q.row.ariaLabel='Job Search';q.said.role='status';q.told.append(q.said,q.undo);q.body.className='jobbody';jobDay.append(q.row,q.told,q.body)}
 const {row,said}=jobs.parts,views=[],body=[]
 for(const [k,name] of Object.entries(JOBVIEWS)){
  const n=k==='decide'?d?.picks.length:k==='applied'?d?.applications.filter(a=>a.open).length:0,b=jobButton(name,()=>turnJobs(k),'view '+k);b.ariaCurrent=String(k===jobs.view);if(n)b.append(el('small',String(n)));views.push(b)
 }
 const words=jobs.view==='all'?'':jobs.told.text||'';if(said.textContent!==words)said.textContent=words
 jobs.parts.told.className='jobtold'+(words?'':' quiet')
 const own={limits:limitBox,apply:applyBox,add:addBox,results:resultBox}[jobs.view]      // these keep their fields while the rest is drawn again
 if(own)body.push(own())
 else if(jobs.view!=='all'){
  if(jobs.lost)body.push(el('p',(d?'Not updated. This was read at '+jobs.read+'. ':'Your jobs for today could not be read. ')+jobs.lost),jobButton('Try again',()=>loadJobs()))
  if(d)body.push(...jobAge(d),...{today:jobToday,decide:jobDecide,applied:jobApplied}[jobs.view](d))
  else if(!jobs.lost)body.push(el('p','Looking for today’s jobs…'))
 }
 else if(d)body.push(jobRowOf(jobButton('Add a job',openAdd,'add')))
 row.replaceChildren(...views);jobs.parts.undo.replaceChildren(...(words&&jobs.told.undo?[jobButton('Undo',undoJob,'undo')]:[]));if(!own||jobs.parts.body.firstChild!==body[0])jobs.parts.body.replaceChildren(...body)      // a field that is being typed in is left alone
 if(held&&document.activeElement!==held){const to=[...jobDay.querySelectorAll('button,summary,h3')].find(n=>key&&n.key===key)||jobDay.querySelector('.jobtitle');to?.focus({preventScroll:true})}
}
// back is the posting that was open, when this is the way back from it.
function turnJobs(view,back){
 if(!back){jobs.from='';jobs.told={}}
 if(hunt.open)closeQuietly()
 jobs.view=view;jobs.why='';drawJobs();if(view!=='all')loadJobs()
 const b=[...jobDay.querySelectorAll?.('.jobviews button')||[]].find(b=>b.key==='view '+view),row=back&&([...jobDay.querySelectorAll('button')].find(n=>['job '+back,'step '+back].includes(n.key))||jobDay.querySelector('.jobtitle'));(row||b)?.focus({preventScroll:!row})
}
function closeQuietly(){const from=jobs.from;jobs.from='';closePosting();jobs.from=from}
// Opens a posting with everything about it. Back leads to where it was opened.
async function showJob(id){
 if(!hunt.parts){
  const current=session;jobs.told={text:'Opening…'};drawJobs();await loadHunt();if(current!==session)return
  if(!hunt.parts){jobs.told={text:'The posting cannot be opened, because the list of jobs could not be read. '+hunt.lost+' Press it again to try once more.'};drawJobs();return}
 }
 // From the page for applying the way back is the one from there, so that the two never lead to each other for ever.
 const from=jobs.view==='all'?'':jobs.view!=='apply'?jobs.view:applying.from==='all'?applying.back:applying.from;jobs.told={};jobs.view='all';drawJobs();jobs.from=from;openPosting(id)
}
const jobMeta=p=>[p.company,p.location||'place unknown'].map(flat).join(' · ')
function jobStep(s){
 const n=s.days,state=s.kind==='after'?(n===-1?'yesterday':many(-n,'day')+' ago'):s.kind==='late'?many(-n,'day')+' late':s.kind==='offer'?'offer open':s.kind==='today'?'today':s.kind==='quiet'?'quiet for '+many(s.silent,'day'):n===1?'tomorrow':'in '+many(n,'day')
 return dayRow({key:'step '+s.id,title:s.kind==='after'?'Say how your interview went':s.next_action||(s.kind==='offer'?'Answer the offer':s.kind==='quiet'?'Ask how it stands':'Next step'),line:flat(s.title)+' at '+flat(s.company),state,tone:['late','quiet','after'].includes(s.kind)?'hot':s.kind==='offer'?'on':'',go:()=>s.kind==='quiet'||s.status!=='none'?openApply(s.id):showJob(s.id)})
}
const jobRowOf=(...n)=>{const r=el('div','');r.className='jobgo';r.append(...n);return r}
function jobCard(title,...lines){const c=el('div',''),h=el('h3',title);c.className='day-card';c.append(h,...lines);return c}
// Why nothing is picked, without saying more than is known.
const jobNone=d=>(d.way.worth?'The jobs that are worth a look are left out because of your limits or earlier answers.':'No job that waits for your decision has a rating that makes it worth a look. Weak matches and jobs without a rating are under All jobs.')+(seek.data?.on&&!seek.data.problem?' New ones come with the next fetch.':'')
// Old records say so on every view, because a job may be gone by now.
function jobAge(d){
 const out=[],old=t=>t&&daysAgo(t)>=3
 if(old(d.newest))out.push('The newest job here was found on '+dayOf(d.newest)+', '+many(daysAgo(d.newest),'day')+' ago, so some may be gone. Open the original before you spend time on one.')
 if(old(d.as_of))out.push('What the older app holds was last brought over on '+dayOf(d.as_of)+'.')
 return out.length?[el('p',out.join(' '))]:[]
}
function jobLeft(d){
 const out=Object.entries(d.left_out||{});if(!out.length)return []
 const box=el('details',''),s=el('summary',many(out.reduce((n,[,v])=>n+v,0),'job')+' left out because of '+(out.every(([k])=>k.startsWith('limit'))?'your limits':out.some(([k])=>k.startsWith('limit'))?'your limits and earlier answers':'your earlier answers')),u=el('ul','');s.key='left out'
 u.append(...out.map(([k,n])=>el('li',n+(n===1?' ':', each of which ')+LEFTOUT[k])));box.append(s,u,el('p',(out.every(([k])=>k.startsWith('limit'))?'':'An answer counts for 90 days, or until you take it back. ')+'These jobs are still under All jobs.'),jobButton('Change your limits',openLimits,'limits left'));return [box]
}
// Nearer to the middle is a better rating. The list beside it says the same, so the drawing is for the eye and the mouse only.
function jobMap(picks){
 const map=el('div',''),NS='http://www.w3.org/2000/svg',svg=document.createElementNS(NS,'svg'),me=el('span','You');map.className='jobmap';map.setAttribute('aria-hidden','true');svg.setAttribute('viewBox','0 0 100 100')
 for(const r of [18,31,44]){const c=document.createElementNS(NS,'ellipse');for(const [k,v] of [['cx',50],['cy',47],['rx',r],['ry',r]])c.setAttribute(k,v);svg.append(c)}
 me.className='me';map.append(svg,me)
 const best=Math.max(...picks.map(p=>p.rank)),worst=Math.min(...picks.map(p=>p.rank)),pays=picks.map(p=>p.yearly).filter(Boolean),most=Math.max(...pays),least=Math.min(...pays)
 picks.forEach((p,i)=>{
  const turn=[-40,215,38,142,270][i%5]*Math.PI/180,far=best===worst?30:24+18*(best-p.rank)/(best-worst),b=jobButton('',()=>pickJob(p.id),'map '+p.id),dot=el('i',''),name=el('span',p.title),size=p.yearly?(most===least?16:12+12*(p.yearly-least)/(most-least)):13
  b.className='star'+(p.new?' new':'')+(p.yearly?'':' unpaid');b.tabIndex=-1;b.style.left=50+far*Math.cos(turn)+'%';b.style.top=47+far*Math.sin(turn)+'%';dot.style.width=dot.style.height=size+'px';b.append(dot,name);map.append(b)
 })
 return map
}
function pickJob(id){jobs.later=jobs.later.filter(i=>i!==id);jobShows(id);jobs.told={};turnJobs('decide');jobFocus()}
const jobFocus=()=>jobDay.querySelector('.jobtitle')?.focus({preventScroll:true})
const jobMore=()=>{jobs.goal=jobs.data.decided+5;jobs.told={};jobs.view='decide';return loadJobs().then(jobFocus)}
function jobToday(d){
 const n=d.picks.length,top=el('div',''),words=el('div',''),title=el('h3',n?many(n,'job')+' worth your time today':d.decided?'Done for today':'No new job is worth your time today');top.className='jobtop';words.className='jobwords';title.className='jobtitle';title.tabIndex=-1;title.key='title'
 words.append(title,el('p',n?'Nearer to you is a better match, larger is better pay, hollow is pay unknown and green was found today.':d.decided?'You decided about '+many(d.decided,'job')+'. '+(d.waiting?many(d.waiting,'more is','more are')+' worth a look.':'Nothing else is worth a look right now.'):jobNone(d)))
 const go=n?jobButton(d.decided?'Go on deciding':'Start deciding',()=>{turnJobs('decide');jobFocus()},'start'):d.waiting?jobButton('Show five more',jobMore,'more'):null;if(go)go.className='solid';words.append(jobRowOf(...(go?[go]:[]),jobButton('Add a job',openAdd,'add'),jobButton('Your limits',openLimits,'limits')))
 top.append(words);if(n)top.append(jobMap(d.picks))
 const way=el('dl','');way.className='jobway'
 for(const [k,name] of [['found','held'],['worth','worth a look'],['applied','applied'],['answered','answered'],['offers',d.way.offers===1?'offer':'offers']]){const x=el('div',''),v=el('dd',d.way[k].toLocaleString('en-US'));x.append(el('dt',name),v);way.append(x)}
 const two=el('div','');two.className='jobtwo'
 const list=n?jobCard('Today’s picks',...d.picks.map(p=>dayRow({key:'pick '+p.id,title:p.title,line:jobMeta(p),more:payOf(p),state:Math.round(p.rank)+' of 100'+(p.new?' · new':''),tone:p.new?'on':'',go:()=>pickJob(p.id)})),...jobLeft(d)):null
 const next=jobCard('What to do next',...(d.steps.length?(jobs.all?d.steps:d.steps.slice(0,8)).map(jobStep):[el('p',d.applications.some(a=>a.open)?'Nothing is due in the next seven days.':'Nothing yet. After you apply, the follow-ups show here.')]),...(d.steps.length>8?[jobButton(jobs.all?'Show only the first eight':'Show '+(d.steps.length-8)+' more',()=>{jobs.all=!jobs.all;drawJobs()},'all steps')]:[]))
 two.append(...(list?[list]:jobLeft(d)),next)
 return [top,way,two,...(d.problem?[el('p',flat(d.problem)+'. So the picks do not know your lowest pay or your years. HOST.md, under New job postings, says how to save them.')]:[])]
}
// The posting beside what Atlas knows of the owner. Unknown says so.
function jobFacts(p,d){
 const box=el('dl','');box.className='jobfacts'
 const add=(name,ask,have,tone='')=>{const r=el('div',''),h=el('dd',have);h.className=tone;r.append(el('dt',name),el('dd',ask),h);box.append(r)}
 const floor=d.floor,years=d.your_years
 add('Pay',payOf(p),floor==null?'Your lowest is not known':!p.yearly?'Your lowest is '+jobMoney(floor):p.yearly<floor?'Below your lowest, '+jobMoney(floor):p.yearly>floor?'Up to '+jobMoney(p.yearly-floor)+' above your lowest':'At your lowest',floor==null||!p.yearly?'':p.yearly<floor?'warn':'ok')
 add('Experience',p.years==null?'Years not stated':many(p.years,'year')+' asked',years==null?'Yours is not known':'You have '+many(years,'year'),p.years==null||years==null?'':p.years>years?'warn':'ok')
 add('Skills named',p.have.length||p.missing.length?[...p.have,...p.missing].join(', '):'None that Atlas knows',!p.compared?'Not compared with a resume':p.missing.length?'Not on your resume: '+p.missing.join(', '):p.have.length?'All on your resume':'Nothing to compare',!p.compared?'':p.missing.length?'warn':p.have.length?'ok':'')
 add('Where',(p.location||'Place unknown')+(p.mode&&p.mode!=='unknown'?', '+p.mode:''),p.mode==='remote'?'No commute':p.commute==null?'Commute not known':many(p.commute,'minute')+' away')
 return box
}
const jobPoints=(title,words,tone)=>{if(!words.length)return [];const box=el('div',''),u=el('ul','');box.className=tone;u.append(...words.map(w=>el('li',w)));box.append(el('h4',title),u);return [box]}
function jobText(p){
 const box=el('div',''),fill=o=>{
  const more=el('details',''),s=el('summary','Read the whole posting');s.key='whole';more.append(s,o.posting.text?el('pre',o.posting.text):el('p','No text was saved for this posting.'));more.open=!!o.open;more.ontoggle=()=>{o.open=more.open}
  box.replaceChildren(original(o.posting.url),more)}
 box.className='jobtext'
 const had=jobs.texts.get(p.id);if(had){fill(had);return box}
 const current=session,read=()=>{box.replaceChildren(el('p','Loading the posting…'));postingOf(p.id).then(o=>{if(current!==session)return;if(!o.posting)throw Error('Atlas sent nothing to show.');jobs.texts.set(p.id,o);fill(o)}).catch(e=>{if(current===session)box.replaceChildren(el('p','The posting could not be read. '+e.message),jobButton('Try again',read))})}
 read();return box
}
function jobDecide(d){
 const queue=jobQueue(),p=queue[0],title=el('h3',p?p.title:d.decided?'That was today’s last pick':'No pick is waiting');title.className='jobtitle';title.tabIndex=-1;title.key='title'
 if(!p){const box=el('div','');box.className='day-card';box.append(title,el('p',d.decided?'You decided about '+many(d.decided,'job')+' today.':jobNone(d)),...(d.waiting?[el('p',many(d.waiting,'more job is','more jobs are')+' worth a look.'),jobButton('Show five more',jobMore,'more')]:[]),...jobLeft(d));return [box]}
 const card=el('div',''),left=el('div',''),right=el('div',''),bar=el('div',''),seen=el('p',many(queue.length,'pick')+' left'+(d.decided?', '+d.decided+' decided today':''));card.className='day-card jobpick';left.className='jobleft';right.className='jobright';bar.className='jobbar'
 const about=el('p',jobMeta(p));about.className='jobmeta'
 const press=(name,k,go)=>{const b=jobButton(name,go,'do '+k);if(hasKeys()){const x=el('kbd',k);x.setAttribute('aria-hidden','true');b.append(x);b.setAttribute('aria-keyshortcuts',k)}b.ariaDisabled=String(jobs.busy);return b}
 bar.append(...jobPresses(p).map(p=>press(...p)))
 left.append(seen,title,about,el('p',Math.round(p.rank)+' of 100'+(p.verdict?', “'+p.verdict+'”':'')+(p.new?' · found today':' · found '+dayOf(p.first_seen))+(p.again?' · listed again, first found '+dayOf(p.again):'')),jobFacts(p,d))
 right.append(...jobPoints('For',[...(p.summary?[p.summary]:[]),...p.why],'for'),...jobPoints('Against',p.why_not,'against'),...jobPoints('Missing',p.gaps,'against'),...jobPoints('Remarks',p.flags,''),jobText(p),el('p','Fixed rules read this posting, and they can miss what it asks. Read it before you apply.'),jobRowOf(jobButton('Get ready to apply',()=>openApply(p.id)),jobButton('Open everything about it',()=>showJob(p.id))))
 const why=el('fieldset','');why.className='jobwhy';why.hidden=jobs.why!==p.id;why.append(el('legend','Why not?'),...Object.entries(REFUSED).map(([k,name])=>jobButton(name+(k==='company'?', hide it':''),()=>jobNo(p,[k]),'why '+k)),jobButton('No reason',()=>jobNo(p,[]),'why none'))
 card.append(left,right,why,bar);return [card]
}
const hasKeys=()=>single&&(globalThis.matchMedia?.('(pointer:fine)').matches??false)
const jobPresses=p=>[['Save','S',()=>doJob(p,{status:'shortlisted'},'“'+clipped(p.title)+'” is saved.')],
 ['I applied','A',()=>doJob(p,{status:'applied',next_action:'Follow up',next_action_at:inWeek()},'“'+clipped(p.title)+'” is marked as applied. Your next step is to follow up on '+dayOf(inWeek()+'T12:00')+'.')],
 ['Not interested','X',()=>{if(jobEarly())return;jobs.why=jobs.why?'':p.id;drawJobs();[...jobDay.querySelectorAll('button')].find(b=>b.key===(jobs.why?'why experience':'do X'))?.focus({preventScroll:true});if(jobs.why)jobDay.querySelector('.jobwhy').scrollIntoView({block:'nearest'})}],
 ['Later','L',()=>{if(jobEarly())return;jobs.later=[...jobs.later.filter(i=>i!==p.id),p.id];jobs.shown='';jobs.why='';jobs.told={text:jobs.data.picks.length>1?'“'+clipped(p.title)+'” comes back after the others.':'This is the only pick that is left.'};drawJobs();jobNext()}]]
const jobNo=(p,reasons)=>doJob(p,{status:'passed',reasons,day:today()},'“'+clipped(p.title)+'” is out.'+(reasons.length?' Reason: '+REFUSED[reasons[0]]+'.':''))
const jobNext=()=>{jobFocus();if(jobDay.getBoundingClientRect?.().top<0)jobDay.scrollIntoView({block:'start'})}
// A second press on the same spot must not decide about the job that has just come up there.
function jobShows(id){if(jobs.shown!==id){jobs.shown=id;jobs.fresh=Date.now()}}
const jobEarly=()=>jobs.busy||Date.now()-jobs.fresh<600
// One press at a time. It ends when Atlas has said what it holds now.
async function doJob(p,change,done,undo,draft){
 if(undo?jobs.busy:jobEarly())return
 const current=session,name='“'+clipped(p.title)+'”';jobs.busy=true;jobs.asked++;jobs.told={text:'Saving…'};drawJobs()
 const press={id:p.id,title:p.title,name,version:p.version,change,done,undo,draft,notes:p.decision?.notes||''};let told=null
 try{await api('job-search/'+(undo?'undo':'decide'),{posting:p.id,version:p.version,...(undo?{}:{change:JSON.stringify(change)})});press.sure=true}
 catch(e){if(!e.lost){const clash=e.status===409;told={text:name+': '+e.message+(clash?'. The page shows what Atlas holds now.':''),undo:clash?null:undo}}}
 if(current!==session)return
 jobs.told=told||{text:'Atlas did not answer. '+(undo?'The undo of '+name+' may have gone through or not':name+' may be saved or not')+'. This says so once Atlas answers.'};jobs.settle=told?null:press
 await loadJobs(true);jobs.fresh=Date.now()      // the second press of a double click does nothing
 if(current===session)loadHunt()
}
// Whether a press was kept is asked and not guessed. A lost press is settled by the next reading that gets through.
async function settleJob(){
 const s=jobs.settle,current=session,d=await postingOf(s.id).catch(e=>{if(s.sure||!e.lost)return null;throw e})
 if(current!==session||jobs.settle!==s)return
 const c=d?.change,now=c?.decision;jobs.settle=null
 if(!s.sure&&!(s.undo?c&&c.version!==s.version:c&&c.version!==s.version&&now&&jobKept(now,s.change,s.notes))){jobs.told={text:s.undo?'The undo of '+s.name+' did not go through, so your decision stands. Press Undo again.':s.name+' was not saved. Press again.',undo:s.undo};return}
 jobs.told={text:s.done,undo:!s.undo&&c?.undo&&!c.undo.later?{id:s.id,title:s.title,version:c.version}:null}
 if(s.draft)delete applying.own?.get(s.id)?.[s.draft]      // the next note of this kind starts from the wording again
 jobs.why='';jobs.later=jobs.later.filter(i=>i!==s.id)
 if(s.undo)jobShows(s.id)
 else{jobs.shown='';if(jobs.data)jobs.data={...jobs.data,picks:jobs.data.picks.filter(p=>p.id!==s.id)}}
 jobs.moved=true
}
// Every part of the press has to be there: another change can have the same stage and the same next step.
const jobKept=(now,change,notes)=>['status','next_action','next_action_at','resume_variant'].every(k=>change[k]==null||(now[k]||'')===change[k])&&(!change.note||(now.notes||'').slice(notes.length).includes(change.note))
function undoJob(){const u=jobs.told.undo;if(u)doJob(u,null,'Undone. “'+clipped(u.title)+'” is as it was before.',u)}
// Four weeks up to today. What is older stands at the edge, and the words below hold every date.
const LINE=28
function jobLine(a){
 const box=el('div',''),at=t=>100*(1-Math.min(LINE,Math.max(0,daysAgo(t)))/LINE),from=at(a.events[0].at),to=a.open?100:at(a.events.at(-1).at),bar=el('i','');box.className='jobline';box.setAttribute('aria-hidden','true')
 bar.style.left=from+'%';bar.style.width=Math.max(0,to-from)+'%';box.append(bar)
 for(const e of a.events){const u=el('u','');u.className=(e.status==='applied'?'':['rejected','withdrawn','closed'].includes(e.status)?'end':'good')+(e.sure?'':' unsure');u.style.left=at(e.at)+'%';box.append(u)}
 return box
}
const eventText=e=>STAGES[e.status]+(e.sure?' ':' by ')+dayOf(e.at)+(e.sure?'':', as the older app last had it')
function jobRow(a){
 const b=jobButton('',()=>showJob(a.id),'job '+a.id),who=el('span',''),state=el('em',''),n=a.days
 b.className='jobapp'+(a.quiet?' hot':a.status==='offer'||a.status==='interview'?' on':'')
 state.textContent=!a.open?STAGES[a.status]:n!=null?(a.next_action||'Next step')+(n<0?', '+many(-n,'day')+' late':n===0?' today':n===1?' tomorrow':' on '+dayOf(a.next_day+'T12:00')):a.quiet?'Quiet for '+many(a.silent,'day'):STAGES[a.status];if(a.open&&n<0)b.className='jobapp hot'
 who.append(el('b',a.title),el('small',flat(a.company)));b.append(who,jobLine(a),state,el('small',a.events.map(eventText).join(' · ')));b.lastChild.className='when';return b
}
function jobApplied(d){
 const open=d.applications.filter(a=>a.open),over=d.applications.filter(a=>!a.open),title=el('h3',open.length?many(open.length,'application is','applications are')+' open':'No application is open'),card=el('div','');title.className='jobtitle';title.tabIndex=-1;title.key='title';card.className='day-card'
 card.append(title,el('p',d.applications.length?'Each line runs from the day you applied to today, over the last four weeks. Open one to change its stage or next step.':'When you apply, press I applied. Then its line starts here.'))
 if(open.length){const ends=el('div','');ends.className='jobends';ends.setAttribute('aria-hidden','true');ends.append(el('span','4 weeks ago'),el('span','2 weeks'),el('span','today'));card.append(ends,...open.map(jobRow))}
 if(over.length){const box=el('details',''),s=el('summary',many(over.length,'application')+' ended');s.key='ended';box.open=!!jobs.ended;box.ontoggle=()=>{jobs.ended=box.open};box.append(s,...over.map(jobRow));card.append(box)}
 card.append(jobRowOf(jobButton('What gets answers',openResults,'results')));return [card]
}
document.addEventListener('keydown',e=>{
 if(!hunt.shown||tab!=='Apps'||jobs.view!=='decide'||jobs.busy||!single||find.open||e.ctrlKey||e.metaKey||e.altKey||e.repeat||e.isComposing||e.target.closest?.('input,select,textarea,[contenteditable],dialog'))return
 const p=jobQueue()[0],go=p&&jobPresses(p).find(([,k])=>k===e.key.toUpperCase());if(!go)return
 e.preventDefault();go[2]()
})
function forgetJobs(){forgetLimits();forgetApply();forgetTalk();forgetResults();forgetAdd();jobs.asked++;jobDay.replaceChildren();allJobs.hidden=false;jobs.texts.clear();Object.assign(jobs,{parts:null,shown:'',settle:null,moved:false,all:false,data:null,lost:'',read:'',view:'today',goal:5,later:[],why:'',told:{},busy:false,drawn:'',from:'',day:'',ended:false})}
