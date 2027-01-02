// Job Search by the day (JOB-12): a few picks, one job at a time, and where each application stands. job_day.py works it out.
// The list with every posting is one of the views. Whatever a posting says goes in as text.
const jobDay=el('div',''),allJobs=el('div',''),jobs={data:null,lost:'',read:'',asked:0,view:'today',size:25,more:false,end:null,spot:null,later:[],shown:'',fresh:0,why:'',told:{},busy:false,settle:null,drawn:'',from:'',texts:new Map(),compared:{},day:'',sort:'best',role:0,industry:0,aside:false,asideTop:false,only:'',asking:0}
jobDay.id='jobday';allJobs.append(huntBox)
const JOBVIEWS={today:'Jobs',applied:'Applied',resumes:'Resumes',settings:'Settings'}
// The two lists under Jobs: the picks, and every posting (issue 219).
const JOBLISTS={today:'Picked',all:'All jobs',saved:'Saved'}
// The tab that a view belongs to. A pick, a job that is added and an application belong to the tab they were opened from.
const jobListOf=(v=jobs.view)=>v==='decide'?'today':v==='add'?jobListOf(adding.from||'today'):v==='apply'?jobListOf(applying.from||'today'):v
const jobTab=v=>jobListOf(v)==='all'?'today':jobListOf(v)
const jobMoney=v=>'$'+Math.round(v).toLocaleString('en-US')
const daysAgo=t=>{const d=new Date(t),now=new Date();d.setHours(0,0,0,0);now.setHours(0,0,0,0);return Math.round((now-d)/864e5)}
const inWeek=()=>{const d=new Date();d.setDate(d.getDate()+7);return d.getFullYear()+'-'+String(d.getMonth()+1).padStart(2,'0')+'-'+String(d.getDate()).padStart(2,'0')}
const jobButton=(name,go,key=name)=>{const b=el('button',name);b.type='button';b.key=key;b.onclick=go;return b}
// The job on the screen stays there while it is a pick, whatever a new reading brings. Later puts a pick behind the others.
const jobQueue=()=>{const p=jobs.data?.picks||[],at=x=>x.id===jobs.shown?-2:jobs.later.indexOf(x.id);return [...p].sort((a,b)=>at(a)-at(b))}
// The address of a part of the one list of picks (JOB-27).
const jobPart=(start,size)=>{const began=new Date();began.setHours(0,0,0,0);return 'job-search/day?day='+jobs.day+'&since='+encodeURIComponent(began.toISOString().slice(0,19)+'+00:00')+'&start='+start+'&size='+size+'&sort='+jobs.sort+'&role='+jobs.role+'&industry='+jobs.industry}
// More of the list, as its end comes near. When the list has changed meanwhile, all of it is read again.
// What is there stays as it is, so that an open text, the keyboard and the place do not move.
async function moreJobs(){
 const d=jobs.data,n=d?.picks.length;if(!n||n>=d.waiting||jobs.busy||jobs.more)return
 if(jobs.day!==today())return loadJobs()
 const current=session,mine=jobs.asked;jobs.more=true;jobEnd();let got=null,lost=''
 try{got=await api(jobPart(n,25),undefined,false,15)}catch(e){lost=e.message}
 if(current!==session)return
 jobs.more=false
 if(mine!==jobs.asked||jobs.data!==d){jobEnd();return}      // read again, or decided about, meanwhile
 if(!got){jobEnd(lost);return}
 if(!listFits(d,got,'waiting')){jobs.size=n+25;return loadJobs()}
 const more=got.picks;jobs.data={...d,mark:got.mark,picks:[...d.picks,...more]};jobs.size=jobs.data.picks.length
 if(jobs.end?.parentNode&&['today','decide'].includes(jobs.view)){jobs.end.before(...more.map(jobPickRow));jobs.drawn=jobsNow();jobEnd()}else drawJobs()
}
const jobEnd=lost=>{const d=jobs.data;if(d)jobs.end?.tell(d.picks.length,d.waiting,jobs.more,lost)}
// What the page is drawn from.
const jobsNow=()=>JSON.stringify([jobs.data,jobs.lost,jobs.view,!!hunt.saved,jobs.part,jobs.later,jobs.shown,jobs.why,jobs.told,jobs.busy,jobs.aside,jobs.asideTop,jobs.only,jobNarrow(),globalThis.matchMedia?.('(min-width:900px)').matches,seek.data?.on,jobFetched()?.textContent,owning.data?.owner?.waiting,owning.data?.owner?.career])
// The job after this one in the list that was not put off. When it is not read yet, jobs.at keeps what was there, and the next reading shows the first that was not, unless the owner opened another meanwhile.
function jobAfter(id){
 const l=jobs.data?.picks||[],i=l.findIndex(p=>p.id===id),on=p=>!jobs.later.includes(p.id),next=l.slice(i+1).find(on);jobs.at=null
 if(!next&&i>=0&&l.length<jobs.data.waiting){jobs.at={id,there:new Set(l.map(p=>p.id))};return id}
 return (next||l.slice(0,Math.max(0,i)).find(on))?.id||''
}
// own is the reading that a press waits for. It ends the press, and any other reading leaves it alone.
async function loadJobs(own){
 if(jobs.busy&&!own)return
 const current=session,mine=++jobs.asked,old=()=>current!==session||mine!==jobs.asked
 if(jobs.day!==today()){jobs.day=today();jobs.size=25;jobs.later=[];jobs.shown=''}
 try{
  if(jobs.settle)await settleJob()
  if(old())return
  const d=await listParts((start,size)=>api(jobPart(start,size),undefined,false,15),jobs.size,'picks','waiting')
  if(old())return
  if(!Array.isArray(d.picks))throw Error('Atlas sent nothing to show.')
  // The first postings came in while the list was open. It stays open.
  if(jobs.data&&!jobs.data.held&&d.held&&!['settings','add','apply','resumes'].includes(jobs.view))jobs.view='all'
  if(jobs.at){const a=jobs.at,next=jobs.shown===a.id&&d.picks.find(p=>!a.there.has(p.id)&&!jobs.later.includes(p.id));jobs.at=null;if(next)jobShows(next.id)}
  jobs.data=d;jobs.lost='';jobs.read=new Date().toLocaleTimeString()}
 catch(e){if(old())return;jobs.lost=e.message}
 if(own)jobs.busy=false
 drawJobs();loadLooks();if(jobs.view==='apply'){loadApply();loadDraft()}if(jobs.view==='applied')loadResults();if(jobs.view==='resumes')loadRecord()
 if(jobs.moved){jobs.moved=false;if(pickSeen()&&hunt.shown&&tab==='Apps')jobNext()}
}
// Drawn again only when it says something new, so that the keyboard and an open text stay where they are.
function drawJobs(fresh){
 const d=jobs.data,empty=d&&!d.held
 if(empty&&!['settings','add','apply','resumes'].includes(jobs.view))jobs.view='all'
 allJobs.hidden=jobs.view!=='all'
 // A reading of the list that waited. A caller that reads it itself does so first, and then there is nothing left to do here.
 if(jobs.view==='all'&&hunt.stale&&hunt.shown)Promise.resolve().then(()=>{if(hunt.stale&&jobs.view==='all')loadHunt()})
 showTag()
 if(['today','decide'].includes(jobs.view)){const p=jobQueue()[0];if(p){if(jobs.at&&jobs.at.id===jobs.shown)jobs.at.id=p.id;jobShows(p.id)}}
 if(jobs.view!=='settings')setting.part=setting.group=''      // opened again, its part reads again
 const now=jobsNow();if(now===jobs.drawn&&!fresh)return;jobs.drawn=now
 const held=jobDay.contains?.(document.activeElement)&&document.activeElement,key=held&&held.key
 // These parts stay, so that a screen reader hears what is said in the second.
 if(!jobDay.children.length){const q=jobs.parts={row:el('div',''),lists:el('div',''),tolds:el('div',''),told:el('div',''),said:el('p',''),undo:el('span',''),body:el('div','')};q.row.className='jobviews apptabs';q.row.role='group';q.row.ariaLabel='Job Search';q.said.role='status';q.lists.className='jobswitch';q.lists.role='group';q.lists.ariaLabel='Which jobs';q.told.append(q.said,q.undo);q.body.className='jobbody';q.tolds.className='jobtolds';q.tolds.append(q.told);jobDay.append(q.row,q.lists,q.tolds,q.body)}
 const {row,said}=jobs.parts,views=[],body=[]
 // Without records there is only the list, which says what to do, and the settings.
 for(const [k,name] of Object.entries(JOBVIEWS)){
  if(empty&&k==='applied')continue
  const n=k==='today'?d?.unfiltered:k==='applied'?d?.applications.filter(a=>a.open).length:0,b=jobButton(name,()=>{jobs.only='';jobs.asideTop=false;k==='settings'?openJobSettings():turnJobs(k)},'view '+k);b.ariaCurrent=String(k===jobTab());if(n)b.append(el('small',String(n)));views.push(b)
 }
 // Which of the two lists. Without records there is only one, and beside a narrow page's open pick there is no room for it.
 const listed=jobListOf()==='all'&&hunt.saved?'saved':jobListOf(),lists=jobs.parts.lists;lists.hidden=!!empty||!JOBLISTS[listed]||jobs.view==='decide'&&jobNarrow()
 lists.replaceChildren(...(lists.hidden?[]:Object.entries(JOBLISTS).map(([k,name])=>{const b=jobButton(k==='saved'&&d?.saved?name+' · '+d.saved:name,()=>{jobs.only='';jobs.asideTop=false;k==='saved'?openSaved():k==='all'&&hunt.saved?leaveSaved():turnJobs(k)},'list '+k);b.ariaCurrent=String(k===listed);return b})))
 const words=jobs.view==='all'?'':jobs.told.text||'';if(said.textContent!==words)said.textContent=words
 jobs.parts.told.className='jobtold'+(words?'':' quiet')
 const own={settings:settingBox,apply:applyBox,add:addBox,resumes:recordBox}[jobs.view]      // these keep their fields while the rest is drawn again
 if(own)body.push(own())
 else if(jobs.view!=='all'){
  if(jobs.lost)body.push(el('p',(d?'Not updated. This was read at '+jobs.read+'. ':'Your jobs for today could not be read. ')+jobs.lost),jobButton('Try again',()=>loadJobs()))
  if(d)body.push(...jobAge(d),...(jobs.view==='applied'?jobApplied:jobToday)(d))
  else if(!jobs.lost)body.push(el('p','Looking for today’s jobs…'))
 }
 else if(d?.held)body.push(lookBox())
 row.replaceChildren(...views);jobs.parts.undo.replaceChildren(...(words&&jobs.told.undo?[jobButton('Undo',undoJob,'undo')]:[]),...(words&&jobs.told.retry?[jobButton('Retry change',()=>sendJob(jobs.told.retry),'retry change')]:[]));if(!own||jobs.parts.body.firstChild!==body[0])jobs.parts.body.replaceChildren(...body)      // a field that is being typed in is left alone
 if(held&&document.activeElement!==held){const to=[...jobDay.querySelectorAll('button,summary,h3')].find(n=>key&&n.key===key)||jobTop();to?.focus({preventScroll:true})}
}
// back is the posting that was open, when this is the way back from it.
function turnJobs(view,back){
 // A press in the switch keeps the keyboard there.
 const from=jobDay.contains?.(document.activeElement)&&String(document.activeElement.key).startsWith('list ')&&document.activeElement.key
 look.want='';if(!back){jobs.from='';jobs.told={}}
 if(jobs.view==='all'&&!hunt.saved)hunt.listY=scrollY
 if(hunt.open)closeQuietly()
 jobs.view=view;jobs.why='';drawJobs();if(view!=='all')loadJobs();else loadLooks()
 const b=[...jobDay.querySelectorAll?.('.jobviews button,.jobswitch button')||[]].find(b=>b.key===(from||'view '+jobTab(view))),row=back&&([...jobDay.querySelectorAll('button')].find(n=>['job '+back,'step '+back,'pick '+back].includes(n.key)&&jobSeen(n))||jobTop());(row||b)?.focus({preventScroll:true})
 if(row)jobSpot(row,back)
}
// The place in the list that a job was opened from. Coming back from that job leads there, and from another one to its own row.
const leaveSpot=id=>{jobs.spot={id,view:jobs.view,y:globalThis.scrollY}}
function jobSpot(row,id){
 const s=jobs.spot;jobs.spot=null;if(s?.id===id&&s.view===jobs.view)globalThis.scrollTo?.(0,s.y)
 const r=row.getBoundingClientRect?.();if(r&&(r.top<60||r.bottom>innerHeight-80))row.scrollIntoView({block:row===jobTop()?'start':'center'})
}
function closeQuietly(){const from=jobs.from;jobs.from='';closePosting();jobs.from=from}
// Opens a posting with everything about it. Back leads to where it was opened.
async function showJob(id){
 // A later press, or going to another view while the list is read, takes this one back.
 const mine=++jobs.asking,view=jobs.view
 if(view!=='all')leaveSpot(id)
 if(!hunt.parts){
  const current=session;jobs.told={text:'Opening…'};drawJobs();await loadHunt(false,false,true);if(current!==session||mine!==jobs.asking||jobs.view!==view)return
  if(!hunt.parts){jobs.told={text:'The posting cannot be opened, because the list of jobs could not be read. '+hunt.lost+' Press it again to try once more.'};drawJobs();return}
 }
 // From the page for applying the way back is the one from there, so that the two never lead to each other for ever.
 const from=view==='all'?'':view!=='apply'?view:applying.from==='all'?applying.back:applying.from;jobs.told={};jobs.view='all';drawJobs();jobs.from=from;openPosting(id)
}
const jobMeta=p=>[p.company,p.location||'place unknown'].map(flat).join(' · ')
function jobStepRow(s){
 const n=s.days,state=s.kind==='after'?(n===-1?'yesterday':many(-n,'day')+' ago'):s.kind==='late'?many(-n,'day')+' late':s.kind==='offer'?'offer open':s.kind==='today'?'today':s.kind==='quiet'?'quiet for '+many(s.silent,'day'):n===1?'tomorrow':'in '+many(n,'day')
 return dayRow({key:'step '+s.id,title:s.kind==='after'?'Say how your interview went':s.next_action||(s.kind==='offer'?'Answer the offer':s.kind==='quiet'?'Ask how it stands':'Next step'),line:flat(s.title)+' at '+flat(s.company),state,tone:['late','quiet','after'].includes(s.kind)?'hot':s.kind==='offer'?'on':'',go:()=>s.kind==='quiet'||s.status!=='none'?openApply(s.id):showJob(s.id)})
}
// A follow-up that is due has its note ready to copy (JOB-32). The wording and fill-ins are those of the application's page. Nothing is sent.
function jobStep(s){
 const row=jobStepRow(s);if(!s.fill||s.fill.talks?.some(t=>!talkOver(t)))return row
 const box=el('div',''),b=jobButton('Copy the note',()=>copyNote(s),'copy note '+s.id);box.className='jobfollow';b.ariaLabel='Copy the note for '+flat(s.title);box.append(row,b);return box
}
async function copyNote(s){
 const note=applying.own?.get(s.id)?.note??filledNote(jobs.data.note,s.fill,s.fill.applied_at)      // what was typed there stays
 try{await navigator.clipboard.writeText(note);applySay('The note is copied. Atlas sends nothing.')}
 catch{applySay('The browser did not let Atlas copy it. Open the application and copy it there.')}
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
// The rating as a ring that fills up, with the number in it.
function jobRing(rank,fresh,name='Score'){
 const i=el('i',String(Math.round(rank))),g=drawing('svg',{viewBox:'0 0 40 40'}),c=(cls,more={})=>drawing('circle',{cx:20,cy:20,r:17,class:cls,...more});i.className='jobring'+(fresh?' new':'')
 g.setAttribute('aria-hidden','true');g.append(c('all'),c('part',{pathLength:100,'stroke-dasharray':Math.max(0,Math.min(100,rank))+' 100'}));i.append(g);i.title=name+' '+Math.round(rank)+' of 100';return i
}
function pickJob(id){if(jobs.view==='today')leaveSpot(id);jobs.at=null;jobs.later=jobs.later.filter(i=>i!==id);jobShows(id);jobs.told={};turnJobs('decide');jobs.fresh=Date.now();jobNext()}
const jobSeen=n=>n&&n.offsetParent!==null?n:null
// The pick on the screen: beside the list where there is room, and in its place on a narrow page.
const pickSeen=()=>jobSeen(jobDay.querySelector?.('.jobpick'))
const jobTop=()=>jobs.view==='decide'&&jobSeen(jobDay.querySelector('.picktitle'))||jobs.view==='settings'&&jobs.part&&jobSeen(setting.title)||[...jobDay.querySelectorAll('.jobtitle')].find(jobSeen)
const jobFocus=()=>jobTop()?.focus({preventScroll:true})
// How many jobs came how far, when Atlas looked last, and adding a job.
// Each count is a button that opens the jobs it counts (JOB-32).
function jobStrip(d,compact=false){
 const box=el('div',''),way=el('div',''),looked=jobFetched();box.className='jobstrip';way.className='jobway';way.role='group';way.ariaLabel='How far your jobs came'
 for(const [k,name] of [['found','held'],['worth','worth a look'],['applied','applied'],['answered','answered'],['offers',d.way.offers===1?'offer':'offers']]){const b=jobButton('',()=>openCount(k),'count '+k);b.append(el('small',name),el('b',d.way[k].toLocaleString('en-US')));way.append(b)}
 const controls=jobRowOf(...(looked?[looked]:[]),jobButton('Add a job',openAdd,'add'))
 if(compact){
  const more=el('details','');more.className='job-search-rules';more.open=!!jobs.rulesOpen
  more.ontoggle=()=>{if(more.isConnected)jobs.rulesOpen=more.open}
  more.append(el('summary','Search rules and results'),way,lookBox())
  box.classList.add('compact');box.append(controls,more)
 }else box.append(way,controls)
 return box
}
async function openCount(k){
 if(k==='found'){      // every job held, weak ones too, with nothing filtered out
  if(hunt.saved){hunt.size=hunt.saved.size;hunt.saved=null}
  turnJobs('all');hunt.weak=true;hunt.size=25;const q=hunt.parts;if(q){q.words.value='';q.status.value='';q.role.value='0';q.industry.value='0'}
  await loadHunt(true);return
 }
 if(k==='worth'){
  const again=jobs.role||jobs.industry;jobs.role=jobs.industry=0;jobs.aside=jobs.asideTop=true;jobs.view==='today'?drawJobs():turnJobs('today');if(again)loadJobs()
  const t=jobDay.querySelector('.jobaside summary')||jobDay.querySelector('.joblist .jobtitle');t?.focus({preventScroll:true});t?.scrollIntoView({block:'center'});return
 }
 jobs.only={answered:'answered',offers:'offer'}[k]||'';turnJobs('applied');jobTop()?.focus({preventScroll:true})
}
// Worth a look, and left out of the list of Today by a limit or an earlier answer.
const ASIDEWHY={limit_pay:'under your lowest pay',limit_years:'asks more years than your limit',limit_drive:'further than your drive limit',limit_title:'a title word you leave out',pay:'like one you refused for its pay',too_senior:'senior, which you refused before',location:'in a place you refused',work:'a kind of work you refused'}
function jobAside(d){
 const n=Object.values(d.left_out||{}).reduce((a,b)=>a+b,0);if(!n)return []
 const box=el('details',''),s=el('summary',many(n,'job')+' left out by your limits or earlier answers');s.key='aside';box.className='jobaside';box.open=jobs.aside;box.ontoggle=()=>{jobs.aside=box.open;if(!box.open)jobs.asideTop=false}
 box.append(s,...d.aside.map(a=>{const b=jobButton('',()=>showJob(a.id),'job '+a.id);b.className='post';b.append(el('b',a.title),el('small',flat(a.company)+' · '+(ASIDEWHY[a.why]||'left out')));return b}),...(n>d.aside.length?[el('p',(n-d.aside.length)+' more are under All jobs.')]:[]));return [box]
}
// One line on the last fetch, which leads to the rest of it.
function jobFetched(){
 const d=seek.data;if(!d)return null
 const bad=d.on&&!d.problem&&!d.running&&d.last?(d.last.sources||[]).filter(s=>s.asked!==false&&!s.ok).length:0
 const b=jobButton(!d.on?'Fetching is off':d.problem?'Fetching is not ready':d.running?'Fetching now…':!d.last?'Not fetched yet':'Looked '+bankWhen(d.last.at)+', '+d.last.added.toLocaleString('en-US')+' new'+(bad?', '+bad+' failed':''),()=>openJobSettings('fetching'),'fetched');b.className='jobfetched'+(d.on&&(bad||d.problem)?' warn':'');return b
}
function jobPickRow(p){
 const b=jobButton('',()=>pickJob(p.id),'pick '+p.id),words=el('span',''),money=el('small',payDrive(p));b.className='jobline-pick';b.ariaCurrent=String(p.id===jobs.shown);money.className='money'
 words.append(el('b',p.title),el('small',jobMeta(p)),money);b.append(jobRing(p.rank,p.new,scoreName(p)),words);const tag=p.new?'new':jobs.later.includes(p.id)?'later':'';if(tag){const t=el('em',tag);t.className=p.new?'on':'';b.append(t)}return b
}
const jobNarrow=()=>{const w=jobs.parts?.body.clientWidth;return w>0&&w<700}
globalThis.addEventListener?.('resize',()=>{if(jobs.data&&jobs.parts)drawJobs()})
// All that is due. More than a few scroll in a box of their own, so that the list of jobs stays near.
function jobSteps(d){
 // What has a day stays in sight, three at most. A reminder that a posting went quiet waits with the rest.
 const dated=d.steps.filter(s=>s.kind!=='quiet').slice(0,3),head=dated.length?dated:d.steps.slice(0,1),due=d.steps.find(s=>s.fill&&s.kind!=='quiet'&&!s.fill.talks?.some(t=>!talkOver(t)))
 // A follow-up that is due stays in sight (JOB-32), in place of the last of the three if need be.
 if(due&&!head.includes(due))head[head.length-1]=due
 // On a narrow page one step stays in sight, so that the first job does too: the due follow-up, or else the first.
 const wide=[...head];if(jobNarrow())head.splice(0,head.length,due||head[0])
 const rest=[...wide,...d.steps.filter(s=>!wide.includes(s))].filter(s=>!head.includes(s)),b=el('div','');b.className='jobsteps';b.append(...head.map(jobStep))
 if(rest.length){const more=el('details','');more.open=!!jobs.stepsOpen;more.ontoggle=()=>{jobs.stepsOpen=more.open}
  const urgent=rest.filter(s=>['offer','late','after','today'].includes(s.kind)).length
  more.append(el('summary',many(rest.length,'more next step')+(urgent?' · '+urgent+' urgent':'')),...rest.map(jobStep));b.append(more)}
 return b
}
async function openSaved(){
 const current=session
 if(!hunt.saved)hunt.saved={size:hunt.size,y:(jobs.view==='all'?globalThis.scrollY:hunt.listY)||0}
 const saved=hunt.saved;hunt.size=25;turnJobs('all');await loadHunt(true)
 if(current===session&&hunt.saved===saved&&jobs.view==='all')hunt.parts?.count.focus({preventScroll:true})
}
async function leaveSaved(){
 const saved=hunt.saved,current=session;if(!saved)return
 hunt.saved=null;hunt.size=saved.size;turnJobs('all');await loadHunt()
 if(current===session&&!hunt.saved&&jobs.view==='all'){hunt.parts?.words.focus({preventScroll:true});scrollTo(0,saved.y)}
}

// The picks, and beside them the one that is open. On a narrow page one of the two shows.
// The order of the list and the type of role (JOB-30). They stay until signing out.
const JOBSORTS=[['best','Best chance'],['pay','Pay'],['drive','Drive'],['newest','Newest']]
const roleOptions=(roles,n)=>[['0','All types'],...roles.map((name,i)=>[String(i+1),name])].map(([v,name])=>option(v,name))
const NOTED='Noted earlier by the older app’s AI, not counted in the score'
// The guess is by fixed words, so it is said as one.
const industryGuess=p=>p.industry&&p.industry!=='Unknown'?'Industry, as a guess: '+p.industry:'Industry unknown'
const industryOptions=(names,n)=>[option('0','All industries'),...names.map((name,i)=>option(String(i+1),name))]
function jobSift(d){
 const box=el('div','');box.className='jobsift'
 const put=(label,options,value,take)=>{const l=el('label',label),s=el('select','');s.className='field';s.ariaLabel=label;s.append(...options);s.value=value;s.key='sift '+label;s.onchange=()=>{take(s.value);jobs.size=25;jobs.shown='';loadJobs()};l.append(s);box.append(l)}
 put('Sort by',JOBSORTS.map(([v,n])=>option(v,n)),jobs.sort,v=>jobs.sort=v);put('Type of role',roleOptions(d.roles||[]),String(jobs.role),v=>jobs.role=+v);put('Industry',industryOptions(d.industries||[]),String(jobs.industry),v=>jobs.industry=+v)
 return box
}
function jobToday(d){
 const n=d.waiting,p=jobQueue()[0],desk=el('div',''),side=el('div',''),list=el('div',''),title=el('h3',n?many(n,'job')+' worth your time':jobs.industry?'No job of this industry is waiting':jobs.role?'No job of this type is waiting':d.decided?'You have decided about every job':'No new job is worth your time today')
 desk.className='jobdesk'+(p?jobs.view==='decide'?' one':'':' bare');side.className='jobside';list.className='day-card joblist';title.className='jobtitle';title.tabIndex=-1;title.key='title'
 const aside=jobAside(d)      // opened from its count it stands above the picks, whose list has no end to scroll past
 list.append(title,jobSift(d),...(jobs.asideTop?aside:[]),...(n?d.decided?[el('p',d.decided+' decided today')]:[]:[el('p',jobs.role||jobs.industry?'Other jobs may be waiting. Choose all types and all industries to see them.':d.decided?'That was '+many(d.decided,'job')+' today. Nothing else is worth a look right now.':jobNone(d))]),...d.picks.map(jobPickRow),jobs.end||=endless(moreJobs),...(jobs.asideTop?[]:aside));jobEnd()
 const waits=owning.data?.owner?.waiting,next=jobCard('What to do next',...(waits?[jobRowOf(jobButton(many(waits,'ticket waits','tickets wait')+' for you',()=>openOwner(),'owner tickets'))]:[]),...(d.steps.length?[jobSteps(d)]:[el('p',d.applications.some(a=>a.open)?'Nothing is due in the next seven days.':'Nothing yet. After you apply, the follow-ups show here.')]))
 side.append(next,list);desk.append(side,...(p?[jobDecide(d,p)]:[]))
 return [...(d.problem?[jobRowOf(el('p',flat(d.problem)+'. So the picks do not know your lowest pay or your years.'),jobButton('Open Job Search settings',()=>openJobSettings(),'fix settings'))]:[]),jobStrip(d,true),desk]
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
// Where the pay, the drive and the years come from (JOB-32). job_search.py works it out, and says nothing it is not sure of.
const PAYFROM={site:'the job site’s own pay field',text:'the posting’s text',ai:'the posting’s text, as the older app’s AI read it',yours:'the job as you added it'}
function sourceLines(o){
 const w=o.sources||{},out=[PAYFROM[w.pay]&&'Pay is from '+PAYFROM[w.pay]+'.',w.drive&&'The drive is to '+w.drive+', from your list of towns.',w.years&&'The years were read from “'+w.years+'”'].filter(Boolean)
 return out.map(t=>el('p',t))
}
// On a narrow page: the pay, and one requirement of each kind. The whole comparison is a press away.
function jobGlance(p,d){
 const box=el('dl',''),years=p.years==null||d.your_years==null?null:p.years>d.your_years?'short':'met',asked=years&&many(p.years,'year')+' asked, you have '+d.your_years;box.className='jobglance'
 const add=(name,value)=>box.append(el('dt',name),el('dd',value))
 add('Pay',payOf(p))
 add('Matching',p.have[0]||(years==='met'?asked:p.compared?'None found':'Not compared with a resume'))
 add('Missing',p.missing[0]||p.gaps[0]||(years==='short'?asked:p.compared&&p.have.length?'None found':'Not known'))
 return box
}
const jobPoints=(title,words,tone)=>{if(!words.length)return [];const box=el('div',''),u=el('ul','');box.className=tone;u.append(...words.map(w=>el('li',w)));box.append(el('h4',title),u);return [box]}
function jobText(p,from){
 const box=el('div',''),part=el('div',''),fill=o=>{
  from?.replaceChildren(...sourceLines(o))
  const more=el('details',''),s=el('summary','Read the whole posting');s.key='whole';more.append(s,o.posting.text?el('pre',o.posting.text):el('p','No text was saved for this posting.'));more.open=o.open??=jobs.parts.body.clientWidth>=900;more.ontoggle=()=>{o.open=more.open}
  part.replaceChildren(original(o.posting.url),more)}
 box.className='jobtext';box.append(part)
 const had=jobs.texts.get(p.id);if(had){fill(had);return box}
 const current=session,read=()=>{part.replaceChildren(el('p','Loading the posting…'));postingOf(p.id).then(o=>{if(current!==session)return;if(!o.posting)throw Error('Atlas sent nothing to show.');jobs.texts.set(p.id,o);fill(o)}).catch(e=>{if(current===session)part.replaceChildren(el('p','The posting could not be read. '+e.message),jobButton('Try again',read))})}
 read();return box
}
function jobDecide(d,p){
 const title=el('h3',p.title),card=el('div',''),top=el('div',''),head=el('div',''),left=el('div',''),right=el('div',''),bar=el('div',''),back=jobButton('All picks',()=>{jobs.told={};turnJobs('today',p.id)},'picks')
 title.className='picktitle';title.tabIndex=-1;title.key='pick title';card.className='day-card jobpick';top.className='jobhead';left.className='jobleft';right.className='jobright';bar.className='jobbar';back.className='jobback'
 const about=el('p',jobMeta(p));about.className='jobmeta'
 const press=(name,k,go)=>{const b=jobButton(name,go,'do '+k);if(hasKeys()){const x=el('kbd',k);x.setAttribute('aria-hidden','true');b.append(x);b.setAttribute('aria-keyshortcuts',k)}b.ariaDisabled=String(jobs.busy);return b}
 const ready=jobButton('Get ready to apply',()=>openApply(p.id),'ready');ready.className='solid'
 bar.append(ready,...jobPresses(p).map(p=>press(...p)))
 const guess=el('p',industryGuess(p));guess.className='jobmeta'
 const more=el('details',''),ask=el('summary','Compare requirements'),both=el('div',''),caveat=el('p','Fixed rules read this posting, and they can miss what it asks. Read it before you apply.')
 // Open where there is room. What the owner last chose for this job stays.
 more.className='jobcompare';caveat.className='jobcaveat';ask.key='compare';more.open=jobs.compared[p.id]??jobs.parts.body.clientWidth>=700;ask.onclick=()=>{jobs.compared[p.id]=!more.open}
 both.append(left,right);more.append(ask,both)
 head.append(title,about,guess,el('p',(p.local?'Local fit, ':p.old?'Old score, ':p.verdict?CHANCE[p.verdict]+', ':'')+(p.new?'found today':'found '+dayOf(p.first_seen))+(p.again?', listed again, first found '+dayOf(p.again):'')));const [ring,sums]=jobScore(p);top.append(ring,head)
 const from=el('div','');from.className='jobsources'
 left.append(el('h4','Against what you want'),jobFacts(p,d),from)
 right.append(...jobPoints('For',[...(p.summary?[p.summary]:[]),...p.why],'for'),...jobPoints('Against',p.why_not,'against'),...jobPoints('Missing',p.gaps,'against'),...jobPoints(NOTED,p.noted||[],''),...jobPoints('Remarks',p.flags,''))
 const why=el('fieldset','');why.className='jobwhy';why.hidden=jobs.why!==p.id;why.append(el('legend','Why not?'),...Object.entries(REFUSED).map(([k,name])=>jobButton(name+(k==='company'?', hide it':''),()=>jobNo(p,[k]),'why '+k)),jobButton('No reason',()=>jobNo(p,[]),'why none'))
 const text=jobText(p,from);text.append(jobRowOf(jobButton('Open everything about it',()=>showJob(p.id),'everything')))
 card.append(back,top,jobGlance(p,d),sums,bar,why,more,caveat,text);return card
}
const hasKeys=()=>single&&(globalThis.matchMedia?.('(pointer:fine)').matches??false)
const jobPresses=p=>[['Save','S',()=>doJob(p,{status:'shortlisted'},'“'+clipped(p.title)+'” is saved.')],
 ['I applied','A',()=>doJob(p,{status:'applied',next_action:'Follow up',next_action_at:inWeek()},'“'+clipped(p.title)+'” is marked as applied. Your next step is to follow up on '+dayOf(inWeek()+'T12:00')+'.')],
 ['Not interested','X',()=>{if(jobEarly())return;jobs.why=jobs.why?'':p.id;drawJobs();[...jobDay.querySelectorAll('button')].find(b=>b.key===(jobs.why?'why experience':'do X'))?.focus({preventScroll:true});if(jobs.why)jobDay.querySelector('.jobwhy').scrollIntoView({block:'nearest'})}],
 ['Later','L',()=>{if(jobEarly())return;jobs.later=[...jobs.later.filter(i=>i!==p.id),p.id];const next=jobAfter(p.id);jobShows(next);if(jobs.at){jobs.size=jobs.data.picks.length+25;jobs.moved=true;loadJobs()}jobs.view='decide';jobs.why='';jobs.told={text:jobs.data.waiting>1?'“'+clipped(p.title)+'” comes back after the others.':'This is the only pick that is left.'};drawJobs();jobNext()}]]
const jobNo=(p,reasons)=>doJob(p,{status:'passed',reasons,day:today()},'“'+clipped(p.title)+'” is out.'+(reasons.length?' Reason: '+REFUSED[reasons[0]]+'.':''))
const jobNext=()=>{(jobs.view==='today'&&pickSeen()?jobDay.querySelector('.picktitle'):jobTop())?.focus({preventScroll:true})
 const row=jobSeen([...jobDay.querySelectorAll('.jobline-pick')].find(b=>b.ariaCurrent==='true'));jobAhead()
 // Beside the list the page stays where the list is. Alone on the page the job begins at the top.
 if(row)row.scrollIntoView({block:'nearest'});else if(jobDay.getBoundingClientRect?.().top<0)jobDay.scrollIntoView({block:'start'})}
// On a narrow page the list is away while jobs are decided about. It goes on loading before the last one is reached.
function jobAhead(){const l=jobs.data?.picks||[],i=l.findIndex(p=>p.id===jobs.shown);if(l.length-i<=5)moreJobs()}
// A second press on the same spot must not decide about the job that has just come up there.
function jobShows(id){if(jobs.shown!==id){jobs.shown=id;jobs.fresh=Date.now()}}
const jobEarly=()=>jobs.busy||Date.now()-jobs.fresh<600
// The write result binds Undo to the revision this request actually made.
function doJob(p,change,done,undo,draft){
 if(undo?jobs.busy:jobEarly())return
 return sendJob({id:p.id,title:p.title,version:p.version,change,done,undo,draft})
}
async function sendJob(press){
 if(jobs.busy)return
 const current=session,{id,title,version,change,undo}=press,name='“'+clipped(title)+'”'
 jobs.busy=true;jobs.asked++;jobs.told={text:'Saving…'};drawJobs()
 let result,error
 try{result=await api('job-search/'+(undo?'undo':'decide'),{posting:id,version,...(undo?{}:{change:JSON.stringify(change)})})}
 catch(e){error=e}
 if(current!==session)return
 jobs.settle={...press,result,error,name}
 await loadJobs(true)
 if(current===session){jobs.fresh=Date.now();loadHunt()}
}
async function settleJob(){
 const s=jobs.settle,current=session,d=await postingOf(s.id).catch(()=>null)
 if(current!==session||jobs.settle!==s)return
 jobs.settle=null
 const c=d?.change,r=s.result,e=s.error
 if(e?.lost){
  jobs.told={text:'Couldn’t confirm this change. '+(c?'The page shows what Atlas holds now.':'The posting could not be read again.'),retry:{id:s.id,title:s.title,version:s.version,change:s.change,done:s.done,undo:s.undo,draft:s.draft}}
  return
 }
 if(e){jobs.told={text:s.name+': '+e.message+(e.status===409?'. The page shows what Atlas holds now.':'')};return}
 if(!r?.changed){jobs.told={text:'Nothing was changed.'};return}
 if(!r.version){jobs.told={text:'Couldn’t confirm this change from the server response.'};return}
 const still=c?.version===r.version
 jobs.told={text:still||!c?s.done:'Atlas saved this change earlier. The page shows the newer edit.',
  undo:still&&!s.undo&&c.undo&&!c.undo.later?{id:s.id,title:s.title,version:r.version}:null}
 if(s.draft)delete applying.own?.get(s.id)?.[s.draft]
 jobs.why='';jobs.later=jobs.later.filter(i=>i!==s.id)
 if(!still)return
 if(s.undo)jobShows(s.id)
 else{if(jobs.shown===s.id)jobShows(jobAfter(s.id));if(jobs.data)jobs.data={...jobs.data,picks:jobs.data.picks.filter(p=>p.id!==s.id)}}
 jobs.moved=true
}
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
 const b=jobButton('',()=>showJob(a.id),'job '+a.id),who=el('span',''),state=el('em',''),n=a.accepted&&a.days<0?null:a.days,over=a.talk&&n<0      // an interview that is over is not late, and after the first day nothing is left to do (JOB-18)
 b.className='jobapp'+(a.quiet?' hot':a.status==='offer'||a.status==='interview'?' on':'')
 state.textContent=!a.open?STAGES[a.status]:over?'Say how it went':n!=null?(a.next_action||'Next step')+(n<0?', '+many(-n,'day')+' late':n===0?' today':n===1?' tomorrow':' on '+dayOf(a.next_day+'T12:00')):a.quiet?'Quiet for '+many(a.silent,'day'):STAGES[a.status];if(a.open&&n<0)b.className='jobapp hot'
 who.append(el('b',a.title),el('small',flat(a.company)));b.append(who,jobLine(a),state,el('small',a.events.map(eventText).join(' · ')));b.lastChild.className='when';return b
}
function jobApplied(d){
 const shown=jobs.only?d.applications.filter(a=>a[jobs.only]):d.applications,open=shown.filter(a=>a.open),over=shown.filter(a=>!a.open),title=el('h3',jobs.only?many(shown.length,'application')+(jobs.only==='offer'?' had an offer':shown.length===1?' was answered':' were answered'):open.length?many(open.length,'application is','applications are')+' open':'No application is open'),card=el('div','');title.className='jobtitle';title.tabIndex=-1;title.key='title';card.className='day-card'
 card.append(title,el('p',d.applications.length?'Each line runs from the day you applied to today, over the last four weeks. Open one to change its stage or next step.':'When you apply, press I applied. Then its line starts here.'))
 if(jobs.only)card.append(jobRowOf(jobButton('Show all applications',()=>{jobs.only='';drawJobs();jobTop()?.focus()},'all applications')))
 if(open.length){const ends=el('div','');ends.className='jobends';ends.setAttribute('aria-hidden','true');ends.append(el('span','4 weeks ago'),el('span','2 weeks'),el('span','today'));card.append(ends,...open.map(jobRow))}
 if(over.length){const box=el('details',''),s=el('summary',many(over.length,'application')+' ended');s.key='ended';box.open=!!jobs.ended||!!jobs.only;box.ontoggle=()=>{jobs.ended=box.open};box.append(s,...over.map(jobRow));card.append(box)}
 const two=el('div','');two.className='jobtwo';const side=el('div',''),way=careerBox();side.className='jobresulted';side.append(...(way?[way]:[]),resultBox());two.append(card,side);return [jobStrip(d),two]
}
document.addEventListener('keydown',e=>{
 if(!hunt.shown||tab!=='Apps'||!['today','decide'].includes(jobs.view)||!pickSeen()||jobs.busy||!single||find.open||e.ctrlKey||e.metaKey||e.altKey||e.repeat||e.isComposing||e.target.closest?.('input,select,textarea,[contenteditable],dialog,.jobline-pick:not([aria-current=true]),.joblooks'))return      // on the row of another job a letter would decide about the open one
 const p=jobQueue()[0],go=p&&jobPresses(p).find(([,k])=>k===e.key.toUpperCase());if(!go)return
 e.preventDefault();go[2]()
})
function forgetJobs(){forgetLimits();forgetApply();forgetDrafts();forgetTalk();forgetResults();forgetAdd();forgetPlaces();forgetSettings();forgetRecord();forgetOptions();forgetLooks();forgetRoles();jobs.asked++;jobDay.replaceChildren();allJobs.hidden=false;jobs.texts.clear();Object.assign(jobs,{compared:{},parts:null,shown:'',settle:null,moved:false,more:false,spot:null,at:null,data:null,lost:'',read:'',view:'today',size:25,later:[],why:'',told:{},busy:false,drawn:'',from:'',day:'',ended:false,stepsOpen:false,rulesOpen:false,sort:'best',role:0,industry:0,aside:false,asideTop:false,only:''})}
