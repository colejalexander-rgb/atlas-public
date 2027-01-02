// Job Search on the owner's own records, kept in Atlas (JOB-05). The postings are a copy. What the owner decides about them is changed here (JOB-06).
// Whatever a posting says goes in as text.
const huntBox=el('div',''),hunt={data:null,shown:false,stale:true,lost:'',asked:0,size:25,more:false,spot:null,parts:null,open:'',view:0,busy:false,told:{},forms:new Map(),body:null,past:false}
huntBox.id='hunt'
const STAGES={none:'No decision yet',shortlisted:'Saved',ready_to_apply:'Ready to apply',applied:'Applied',recruiter_screen:'Recruiter screen',interview:'Interview',offer:'Offer',rejected:'Rejected',withdrawn:'Withdrawn',closed:'Closed',passed:'Not interested',hidden:'Hidden employer'}
const REFUSED={experience:"Needs experience I don't have",too_senior:'Too senior for me',work:'Not the kind of work I want',pay:'Pay too low',schedule:'Hours, travel or on-call',location:'Location or commute',company:'Not this company',closed:'Posting is closed or filled',other:'Something else'}
const stage=p=>STAGES[p.status]+(p.decided_on?', on another copy of this posting':'')
const dayOf=t=>t?new Date(t).toLocaleDateString(undefined,{year:'numeric',month:'short',day:'numeric'}):'unknown'
const clipped=t=>t.length>120?t.slice(0,119)+'…':t,payOf=p=>p.pay+(p.pay.includes(', worked out from ')&&p.posted_pay?'. Posted as “'+clipped(p.posted_pay)+'”':'')
const ratedBy=p=>({ai:'the older app’s AI',rules:'the older app’s rules',local:'the older app’s list of local jobs'})[p.by]||'the older app'
const CHANCE={apply:'Strong chance',maybe:'Possible',skip:'Long shot'}
const ratingOf=p=>p.dropped?'Dropped by the older app':p.rank==null?'Not rated yet':(p.local?'Local fit, ':'')+Math.round(p.rank)+' of 100'+(p.old?', old score':p.verdict?', '+CHANCE[p.verdict]:'')+(p.by==='atlas'?', rated by Atlas':'')
// Pay and drive stand together, in the same place on every row.
const payDrive=p=>payOf(p)+' · '+(p.mode==='remote'?'Remote':p.drive==null?'Drive unknown':p.drive+' min drive')
const reasonOf=p=>p.dropped?p.flags[0]||'No reason was saved':p.summary||(p.verdict==='skip'?[...p.why_not,...p.gaps]:[...p.why,...p.why_not])[0]||p.flags[0]||'No reason was saved'
const gone=p=>['closed','broken'].includes(p.link_status)
const listing=p=>(p.again?'Listed again: an earlier posting of this job was first found on '+dayOf(p.again)+' and has closed. ':'')+(gone(p)?'The older app found its link '+p.link_status+'. It is probably gone.':p.yours?'You added this on '+dayOf(p.yours)+'.'+(p.active?' Atlas cannot see whether it is still listed.':' It is no longer listed.'):(p.active?'Last seen listed on ':'No longer listed. Last seen on ')+dayOf(p.last_seen)+(p.active?'. It may be gone by now.':'.')+(p.absent?' The older app no longer lists it since its copy of '+dayOf(p.absent)+': it closed or was screened out there.':''))+(p.open_at?' This job has another posting, which has not closed.':'')
// Only a plain http or https address becomes a link. It opens apart from Atlas and is not told where the visit came from.
function original(where){
 let u=null;try{u=new URL(where)}catch{}
 if(!u||!['http:','https:'].includes(u.protocol)||u.username||u.password)return el('p',where?'The original address is not a safe web link, so it is not opened from here: '+where:'No address was saved.')
 const p=el('p',''),a=el('a','Open the original at '+u.host);a.href=u.href;a.target='_blank';a.rel='noopener noreferrer';a.referrerPolicy='no-referrer';a.className='away';p.append(a);return p
}
// While Atlas fetches, the newest come first, as a fetched posting has no rating yet. A pick of the owner's stays until signing out.
const huntQuery=q=>hunt.saved?{words:'',status:'preparing',weak:true}:{words:(q?.words.value||'').trim(),status:q?.status.value||'',weak:!!hunt.weak,role:+(q?.role.value||0),industry:+(q?.industry.value||0)}
const huntOrder=()=>hunt.picked||(seek.data?.on?'newest':'best')
// The list is read only while All jobs is on the screen, or when the caller needs it (issue 236). Until then the reading waits, and drawJobs() does it.
async function loadHunt(focus,quiet,needed){
 hunt.stale=jobs.view!=='all'&&!needed
 if(hunt.stale)return
 const current=session,mine=++hunt.asked,old=()=>current!==session||mine!==hunt.asked,q=hunt.parts,order=huntOrder(),mode=!!hunt.saved,criteria=huntQuery(q)
 if(q){if(!quiet)q.count.textContent='Looking…';q.order.value=order}
 try{
  const d=await listParts((start,size)=>api('job-search/find',{...criteria,order,start,size},true,10),hunt.size,'rows','found')
  if(old())return
  hunt.data=d;hunt.dataMode=mode;hunt.lost='';hunt.read=new Date().toLocaleTimeString()
 }catch(e){if(old())return;hunt.lost=e.message}
 drawHunt()
 if(focus&&!hunt.lost&&hunt.parts)(hunt.parts.list.children[0]?.post||hunt.parts.count).focus()
}
// 25 more, as the end of the list comes near (JOB-27). It is asked and told like the picks: moreJobs() says how.
async function moreHunt(){
 const d=hunt.data,q=hunt.parts,n=d?.rows.length;if(!q||!n||hunt.dataMode!==!!hunt.saved||n>=d.found||hunt.more||hunt.busy)return
 const current=session,mine=hunt.asked;hunt.more=true;huntEnd();let got=null,lost=''
 try{got=await api('job-search/find',{...huntQuery(q),order:huntOrder(),start:n,size:25},true,10)}catch(e){lost=e.message}
 if(current!==session)return
 hunt.more=false
 if(mine!==hunt.asked||hunt.data!==d){huntEnd();return}
 if(!got){huntEnd(lost);return}
 if(!listFits(d,got,'found')){hunt.size=n+25;return loadHunt()}
 const more=got.rows;hunt.data={...d,mark:got.mark,rows:[...d.rows,...more]};hunt.size=hunt.data.rows.length;q.list.append(...more.map(postRow));huntEnd()
}
const huntEnd=lost=>{const d=hunt.data;if(d)hunt.parts?.end.tell(d.rows.length,d.found,hunt.more,lost)}
function huntParts(){
 const q={note:el('div',''),lost:el('div',''),sift:el('form',''),count:el('p',''),listed:el('div',''),list:el('div',''),end:endless(moreHunt),weak:el('div',''),posting:el('div',''),panes:el('div','')}
 q.sift.className='sift';q.tally=el('div','');q.tally.className='tally';q.listed.className='listed';q.panes.className='panes';q.posting.className='posting host';q.count.role='status';q.count.tabIndex=-1
 const put=(label,n)=>{const l=el('label',label);n.className='field';l.append(n);q.sift.append(l);return n}
 q.told=el('div','');q.told.className='told'
 q.words=put('Title, employer or place',el('input',''));q.words.type='search';q.words.autocomplete='off';q.words.spellcheck=false;q.words.maxLength=200;q.words.enterKeyHint='search'
 q.status=put('Your status',el('select',''));q.order=put('Order',el('select',''));q.role=put('Type of role',el('select',''));q.industry=put('Industry',el('select',''))
 for(const [value,name] of JOBSORTS)q.order.append(option(value,name))
 q.order.value=huntOrder()
 const again=()=>{clearTimeout(q.idle);hunt.size=25;loadHunt()}
 q.words.oninput=()=>{hunt.asked++;clearTimeout(q.idle);q.idle=setTimeout(again,350)};q.status.onchange=again;q.order.onchange=()=>{hunt.picked=q.order.value;again()};q.role.onchange=again;q.industry.onchange=again;q.sift.onsubmit=e=>{e?.preventDefault?.();again()}
 q.about=el('details','');q.about.append(el('summary','About this list'),q.note);q.saved=jobButton('Back to regular search',leaveSaved,'back search');q.tally.append(q.count,q.saved,q.weak,jobButton('Add a job',openAdd,'add'));q.listed.append(q.about,q.list,q.end);q.panes.append(q.listed,q.posting)
 return q
}
function postRow(p){
 const b=el('button','');b.type='button';b.className='post';b.posting=p.id;b.ariaCurrent=String(p.id===hunt.open)
 const money=el('span',payDrive(p)),rate=el('span',ratingOf(p)),state=el('small',stage(p)+' · found '+dayOf(p.first_seen)+(p.again?' · listed again':'')+(p.active?'':' · no longer listed')+(gone(p)?' · its link was '+p.link_status:'')+(p.absent?' · left the older app’s copy':''));money.className='money';rate.className='rate';state.className='stage'
 if(hunt.saved&&(!p.active||gone(p)||p.absent||p.yours))state.append(' · Check whether it is still listed')
 b.append(el('b',p.title),el('span',p.company+' · '+(p.location||'place unknown')),money,rate,el('small',reasonOf(p)),state)
 b.onclick=()=>openPosting(p.id)
 const row=el('div','');row.className='job-row';row.post=b;row.append(b);const go=quickBar(p,()=>openPosting(p.id,true));if(go)row.append(go);return row
}
function drawHunt(){
 const d=hunt.dataMode===!!hunt.saved?hunt.data:null
 if(!d){huntBox.replaceChildren(el('p',hunt.lost?'Your Job Search records could not be read. '+hunt.lost:'Loading your Job Search records…'),...(hunt.lost?[action('Try again',()=>loadHunt())]:[]));return}
 showTag()
 if(!d.held){hunt.parts=null;huntBox.replaceChildren(el('p',hunt.lost||'Atlas holds no Job Search records yet. Settings says where Atlas looks and fetches new postings.'),jobRowOf(jobButton('Open Settings',()=>openJobSettings('fetching'),'to settings'),jobButton('Add a job',openAdd,'add')));return}
 const q=hunt.parts||=huntParts()
 if(!q.sift.parentNode)huntBox.replaceChildren(q.lost,q.sift,q.tally,q.told,q.panes)
 q.note.replaceChildren(el('p',(d.as_of?'A copy of your records from '+dayOf(d.as_of)+'. '+(seek.data?.on&&!seek.data.problem?'Atlas also fetches new postings itself.':'It does not update by itself.'):'Atlas fetched these postings itself, or you added them.')+' The newest posting was found on '+dayOf(d.newest)+', so any of these may be gone by now.'),el('p','What you decide here stays in Atlas. The older app does not learn of it.'))
 q.lost.replaceChildren(...(d.differs?[el('p','The older app says something else about '+many(d.differs,'posting')+'. Atlas kept what you decided here. The filter “Differs from the older app” shows '+(d.differs===1?'it.':'them.'))]:[]),...(d.missing?[el('p','The older app’s newest copy lacks '+many(d.missing,'posting')+' that earlier ones had. That is unusually many, so the copy may be incomplete and '+(d.missing===1?'it stays':'they stay')+' in the list.')]:[]),...(hunt.lost?[el('p','Not updated. This was read at '+hunt.read+'. '+hunt.lost),action('Try again',()=>loadHunt())]:[]))
 q.sift.hidden=!!hunt.saved;q.saved.hidden=!hunt.saved;q.weak.hidden=!!hunt.saved
 const chosen=q.status.value||''
 q.status.replaceChildren(...[['','Any status ('+(d.held-(d.left||0))+')'],...Object.entries(STAGES).filter(([k])=>d.statuses[k]||k===chosen).map(([k,name])=>[k,name+' ('+(d.statuses[k]||0)+')']),...(d.differs||chosen==='differs'?[['differs','Differs from the older app ('+d.differs+')']]:[]),...(d.local||chosen==='local'?[['local','Local jobs ('+(d.local||0)+')']]:[]),...(d.left||chosen==='left'?[['left','Left the older app’s copy ('+(d.left||0)+')']]:[])].map(([value,name])=>option(value,name)))
 q.status.value=chosen
 const role=q.role.value||'0';q.role.replaceChildren(...roleOptions(d.roles||[]));q.role.value=role
 const industry=q.industry.value||'0';q.industry.replaceChildren(...industryOptions(d.industries||[]));q.industry.value=industry
 q.count.textContent=hunt.saved?(d.found?many(d.found,'saved posting'):'No saved postings yet.'):d.found?many(d.found,'posting'):d.weak?'Only weak matches are here, and they are hidden.':'No posting matches. Change the words or the status.'
 const n=document.activeElement,held=q.list.contains?.(n)&&(n.posting||n.of),name=n?.stage
 q.list.replaceChildren(...d.rows.map(postRow))
 // The same button again, or the posting when its button is gone.
 if(held){const row=[...q.list.children].find(r=>r.post.posting===held);([...(row?.querySelectorAll('.quick button')||[])].find(b=>name&&b.stage===name)||row?.post)?.focus({preventScroll:true})}
 if(d.weak||hunt.weak){const b=el('button',d.weak?'Show '+many(d.weak,'weak match','weak matches')+' too':'Hide weak matches');b.type='button';b.onclick=()=>{hunt.weak=!hunt.weak;hunt.size=25;loadHunt(true)};q.weak.replaceChildren(b)}else q.weak.replaceChildren()
 huntEnd()
}
// Opening and closing change how wide the list is, or whether it is there. The row that was pressed stays where it was on the screen.
function huntHold(id,change){
 const at=()=>{const b=[...hunt.parts.list.children].find(r=>r.post.posting===id)?.post;return b?.offsetParent?b.getBoundingClientRect().top:null},was=at();change();const now=at()
 if(was==null&&now!=null&&hunt.spot?.id===id)globalThis.scrollTo?.(0,hunt.spot.y)
 else if(was!=null&&now!=null)globalThis.scrollBy?.(0,now-was)
 const y=at();if(y!=null&&(y<60||y>innerHeight-80))[...hunt.parts.list.children].find(r=>r.post.posting===id).scrollIntoView({block:'center'})
}
function closePosting(){
 const id=hunt.open;hunt.open='';hunt.view++;tidyHunt();huntHold(id,()=>{huntBox.className='';hunt.body=null;hunt.parts.posting.replaceChildren()})
 for(const {post:b} of hunt.parts.list.children){b.ariaCurrent='false';if(b.posting===id)b.focus({preventScroll:true})}
 if(jobs.from){turnJobs(jobs.from,id);jobs.from='';return}
 if(document.activeElement===document.body)hunt.parts.words.focus()
}
// What is typed about a posting is kept while others are read. A form with nothing typed is let go.
function tidyHunt(){for(const [id,f] of hunt.forms)if(!f.mine().length)hunt.forms.delete(id)}
// pass: open it at the reasons for not being interested.
async function openPosting(id,pass){
 const current=session,mine=++hunt.view,q=hunt.parts,body=el('div',''),back=el('button',!jobs.from?'Back to the list':jobListOf(jobs.from)==='today'?'Back to your picks':'Back to '+JOBVIEWS[jobTab(jobs.from)]);back.type='button';back.onclick=closePosting
 tidyHunt();hunt.open=id;hunt.body=body;hunt.past=false;if(hunt.told.id!==id)tellHunt();if(huntBox.className!=='reading')hunt.spot={id,y:globalThis.scrollY};huntHold(id,()=>{huntBox.className='reading'});for(const {post:b} of q.list.children)b.ariaCurrent=String(b.posting===id)
 body.append(el('p','Loading the posting…'));q.posting.replaceChildren(back,body);q.posting.scrollTop=0;back.focus({preventScroll:true});back.scrollIntoView?.({block:'nearest'})
 try{const d=await api('job-search/postings/'+encodeURIComponent(id),undefined,false,10);if(current===session&&mine===hunt.view){drawPosting(body,d);if(pass)hunt.forms.get(id).pass()}}
 catch(e){if(current===session&&mine===hunt.view){const again=el('button','Try again');again.type='button';again.onclick=()=>openPosting(id,pass);body.replaceChildren(el('p','The posting could not be read. '+e.message),again)}}
}
function drawPosting(body,d){
 const {posting:o,shown:p,rating:r,local:l}=d,held=body.contains?.(document.activeElement)&&document.activeElement,part=(title,...lines)=>lines.length?[el('h3',title),...lines]:[],list=(title,words)=>{if(!words.length)return [];const u=el('ul','');u.append(...words.map(w=>el('li',w)));return [el('h3',title),u]},said=t=>{const x=el('pre',t);return x}
 const minutes=p.local?l?.commute_min:r?.commute_min,also=[...(p.open_at?[['Open the posting that has not closed',p.open_at]]:[]),...(p.decided_on?[['Open the copy you decided about',p.decided_on]]:[]),...d.repeats.map(i=>['Open a repeat of this posting',i]),...(o.duplicate_of?[['Open the posting this one repeats',o.duplicate_of]]:[])].filter(([,i],n,all)=>all.findIndex(x=>x[1]===i)===n)
 body.replaceChildren(el('h3',o.title),el('p',o.company+' · '+(o.location||'place unknown')),el('p',industryGuess(p)),original(o.url),el('p',listing(p)),
  facts([['Your status',stage(p)],['Pay',p.pay],...(p.posted_pay&&p.posted_pay!==p.pay?[['Pay as posted',p.posted_pay]]:[]),['Rating',ratingOf(p)],['Found',dayOf(o.first_seen)],['Posted',/^\d{4}-\d\d-\d\d/.exec(o.posted_at||'')?.[0]||o.posted_at||'unknown'],['Commute',minutes==null?'unknown':many(minutes,'minute')],['Years asked for',r?.yoe==null?'unknown':r.yoe]]),...sourceLines(d),
  ...also.map(([name,i])=>{const b=el('button',name);b.type='button';b.onclick=()=>openPosting(i);return b}),
  huntDecision(d),tryPay(o,p),
  ...part('Rating',el('p',d.fetched?'Not rated. Atlas fetched this posting. '+(seek.data?.unrated?flat(seek.data.unrated)+'.':'Atlas rates its own postings when it fetches.'):p.dropped?'The older app dropped this posting on '+dayOf(p.rated)+'. Atlas has not looked at it again.':p.rank==null?'The older app did not rate this posting.':p.by==='atlas'?ratingOf({...p,by:null})+'. Atlas rated it on '+dayOf(p.rated)+' by fixed rules, without AI.':ratingOf(p)+'. Made by '+ratedBy(p)+' on '+dayOf(p.rated)+'. Atlas has not rated it again.'),...(p.summary&&!p.dropped?[el('p',p.summary)]:[]),...(p.rank!=null&&!p.dropped?jobScore(p,'all'):[])),
  ...(p.dropped?list('Why it was dropped',p.flags):[...list('For',p.why),...list('Against',p.why_not),...list('Missing',p.gaps),...list(NOTED,p.noted||[]),...list('Remarks',p.flags)]),
  ...part('What the posting said',o.text?said(o.text):el('p',d.fetched||p.by==='atlas'?'Atlas got no text for this posting.':'The older app saved no text for this posting.')))
 if(held&&document.activeElement!==held)(held.isConnected&&held.offsetParent?held:[...body.querySelectorAll('button')].find(b=>b.textContent===held.textContent)||hunt.said).focus({preventScroll:true})
}
// Atlas asks job boards for new postings (JOB-07). The owner switches it on, and until then nothing is asked outside.
const fetchBox=el('div',''),seek={data:null,ui:null,asked:0,timer:0,later:0,busy:false,said:'',versus:null,unread:'',compared:0}
fetchBox.id='fetch';fetchBox.hidden=true
function makeFetch(){
 const box=el('div',''),title=el('h3','New postings'),now=el('p',''),failed=el('ul',''),about=el('p',''),unrated=el('p',''),go=el('button','Fetch now'),note=el('p',''),said=el('p','')
 box.className='host';box.style.overflowWrap='anywhere';now.role='status';said.role='status';go.type='button';go.className='primary'
 go.onclick=()=>{if(go.ariaDisabled!=='true')sendFetch()}
 const versus=el('div','');versus.className='host';versus.style.overflowWrap='anywhere';versus.hidden=true
 box.append(title,now,failed,about,unrated,go,note,said);fetchBox.replaceChildren(box,versus)
 return {now,failed,about,unrated,go,note,said,versus}
}
function drawFetch(){
 const d=seek.data,u=seek.ui;if(!d||!u)return
 const put=(n,t)=>{if(n.textContent!==t)n.textContent=t;n.hidden=!t},wait=Date.parse(d.fetch_from)-Date.now(),last=d.last,given=last?.sources||[],all=given.filter(s=>s.asked!==false||s.before).map(s=>s.before?{...s.before,name:s.name}:s),bad=all.filter(s=>!s.ok),left=all.reduce((n,s)=>n+(s.waiting||0),0),odd=all.reduce((n,s)=>n+(s.skipped||0),0),part=all.filter(s=>s.ok&&s.why&&s.found!=null),later={};for(const s of given)if(s.asked===false)later[s.why]=(later[s.why]||0)+1
 put(u.now,!d.on?'Off. Atlas asks no job board anything. The owner switches it on where Atlas runs.':d.running?'Fetching now. This can take some minutes.':d.problem?'Not ready. '+flat(d.problem)+'.':!last?'Not fetched yet.':'Last fetched '+bankWhen(last.at)+'. '+many(last.added,'new posting')+'.'+(bad.length?' '+many(bad.length,'source')+' failed and changed nothing:':''))
 u.failed.replaceChildren(...(d.on&&!d.running&&!d.problem?bad:[]).map(s=>el('li',flat(s.name)+': '+flat(s.why)+(s.at?', asked '+bankWhen(s.at):''))));u.failed.hidden=!u.failed.children.length
 const unread=Object.entries(d.lists?.unread||{}).map(([site,n])=>many(n,'employer')+' on '+site)
 put(u.about,!d.on||!d.lists?'':'Reads '+many(d.lists.employers,'employer')+' and '+many(d.lists.boards,'remote board')+'.'+(unread.length?' Not read by Atlas yet: '+unread.join(', ')+'.':'')+(part.length?' '+many(part.length,'source')+' only partly read: '+[...new Set(part.map(s=>flat(s.why)))].join(', ')+'.':'')+Object.entries(later).map(([why,n])=>' '+many(n,'Workday employer')+(why==='Workday checks for automated visitors, so Atlas leaves it alone'?' not read: ':' not asked this time: ')+flat(why)+'.').join('')+(left?' '+many(left,'posting')+' left for a later fetch.':'')+(odd?' '+many(odd,'posting')+' could not be read and '+(odd===1?'was':'were')+' left out.':''))
 put(u.unrated,d.on?[d.unrated&&flat(d.unrated)+'. Ratings made before stay.',d.no_local&&flat(d.no_local)+(/[.!?]$/.test(d.no_local)?'':'.')].filter(Boolean).join(' '):'')
 u.go.hidden=!d.on||!!d.problem;u.go.ariaDisabled=String(seek.busy||d.running||wait>0)
 put(u.note,d.on&&!d.running&&wait>0?'Fetch now can be used again at '+new Date(d.fetch_from).toLocaleTimeString('en-US',{hour:'numeric',minute:'2-digit'})+'.':'')
 put(u.said,seek.said)
 setSums()
 clearTimeout(seek.later);if(wait>0&&wait<864e5)seek.later=setTimeout(drawFetch,wait+500)
}
function takeFetch(d){
 // An answer without this is not about fetching, and the page stays as it was without the card.
 if(typeof d?.on!=='boolean')return
 const before=seek.data;seek.data=d;seek.ui??=makeFetch();fetchBox.hidden=false
 clearTimeout(seek.timer);if(d.running&&hunt.shown)seek.timer=setTimeout(pollFetch,3000)
 drawFetch()
 // A run that ended since the last look may have brought postings. The list's order and first lines depend on the switch.
 if(before&&before.running&&!d.running||!before&&d.on&&(hunt.shown||hunt.data)){loadHunt();if(before)loadJobs()}
 drawJobs()
 // While a run goes on the card keeps what it showed.
 if(d.on&&(!d.running||!seek.versus))loadCompare();else drawCompare()
}
async function loadFetch(){
 const current=session,mine=++seek.asked,old=()=>current!==session||mine!==seek.asked
 clearTimeout(seek.timer)
 try{const d=await api('job-search/fetch',undefined,false,10);if(!old()){seek.said='';takeFetch(d)}}
 catch(e){
  if(old())return
  if(!seek.data){fetchBox.replaceChildren(el('p','Whether Atlas fetches could not be read. '+e.message),jobButton('Try again',async()=>{await loadFetch();if(document.activeElement===document.body)jobFocus()}));fetchBox.hidden=false;setSums();return}
  seek.said='This could not be read again. '+e.message;drawFetch();if(seek.data.running&&hunt.shown)seek.timer=setTimeout(pollFetch,3000)}
}
// Compared with the older app (JOB-08). Only while fetching is on.
const WHY={site:['on a site Atlas does not read','On a site Atlas does not read'],employer:['at an employer not on your list','Employer not on your list'],local:['on the older app’s list of local jobs','On the older app’s list of local jobs'],board:['on your list, which Atlas did not bring','On your list, but Atlas did not bring it']}
async function loadCompare(){
 const current=session,mine=++seek.compared,old=()=>current!==session||mine!==seek.compared
 drawCompare()
 try{const d=await api('job-search/compare',undefined,false,10);if(old()||!Array.isArray(d?.missed))return;seek.versus=d;seek.unread=''}
 catch(e){if(old())return;seek.unread=e.message}
 drawCompare()
}
function drawCompare(){
 const box=seek.ui?.versus;if(!box)return
 const d=seek.versus,lost=seek.unread,stale=!!d?.copy_as_of&&Date.now()-Date.parse(d.copy_as_of)>48*36e5
 box.hidden=!seek.data?.on;if(box.hidden)return
 // Drawn only when it says something new, so that an open list and the keyboard stay where they are.
 const now=JSON.stringify([d,lost,stale]);if(box.drawn===now)return;box.drawn=now
 const head=el('h3','Compared with your older app'),again=()=>{const b=el('button','Try again');b.type='button';b.onclick=()=>{seek.unread='';loadCompare()};return b},say=t=>el('p',t),parts=[head]
 head.tabIndex=-1
 if(!d)parts.push(...(lost?[say('This comparison could not be read. '+lost),again()]:[say('Comparing…')]))
 else{
  if(lost)parts.push(say('Not updated. This could not be read again. '+lost),again())
  if(d.problem)parts.push(say(flat(d.problem)+'.'))
  if(stale)parts.push(say('The older app has sent nothing since '+dayOf(d.copy_as_of)+'.'))
  if(!d.copy_as_of)parts.push(say('The older app has sent no copy yet, so there is nothing to compare.'))
  else if(!d.since)parts.push(say('Too early to tell. Atlas has not finished a first fetch.'))
  else{
   const early=d.days<3,all=d.both+d.only_atlas+d.only_older+d.not_read
   parts.push(say(early?'Too early to tell. '+many(d.days,'day')+' covered so far, and it takes 3.':'Covers '+many(d.days,'day')+', from '+dayOf(d.since)+' to the older app’s last copy.'))
   if(!all){if(!early)parts.push(say('Neither app has found a new posting in that time.'))}
   else{
    parts.push(facts([['Found by both',d.both],['Only by Atlas',d.only_atlas],['Only by the older app',d.only_older]]))
    if(d.not_read)parts.push(say(d.not_read===1?'1 more is not compared: Atlas has not read its job board while the older app listed it.':d.not_read+' more are not compared: Atlas has not read their job boards while the older app listed them.'))
    if(!d.only_older){if(!early)parts.push(say(d.not_read?'Atlas missed nothing on the job boards it has read.':'Atlas missed nothing that the older app found.'))}
    else{
     const reasons=el('ul','');reasons.append(...Object.entries(WHY).filter(([k])=>d.why[k]).map(([k,[words]])=>el('li',d.why[k]+' '+words)))
     const more=el('details',''),list=d.missed.map(m=>{const b=el('button','');b.type='button';b.className='post';b.posting=m.id;b.append(el('b',flat(m.title)),el('span',flat(m.company)),el('small',WHY[m.why][1]));b.key='job '+m.id;b.onclick=()=>showJob(m.id);return b})
     more.open=!!box.more?.open;box.more=more
     more.append(el('summary','What only the older app found'+(d.only_older>d.missed.length?', newest '+d.missed.length+' of '+d.only_older:' ('+d.only_older+')')),...list)
     if(reasons.children.length)parts.push(say('Why Atlas did not find them:'),reasons)
     parts.push(more)
    }
   }
  }
 }
 const held=box.contains?.(document.activeElement)&&document.activeElement
 box.replaceChildren(...parts)
 // The keyboard stays on the same posting or the list, or on the heading when neither is there now.
 if(held&&!held.isConnected)([...box.querySelectorAll('.post')].find(b=>b.posting===held.posting)||(held.tagName==='SUMMARY'&&box.querySelector('summary'))||head).focus({preventScroll:true})
}
// Nothing is asked while neither the card, the line about it nor the list that new postings come into is on the page.
function pollFetch(){if(!hunt.shown)return;if(!fetchBox.offsetParent&&!allJobs.offsetParent&&!jobDay.querySelector('.jobfetched')?.offsetParent&&!jobDay.querySelector('.jobsetrow[data-part=fetching]')?.offsetParent){seek.timer=setTimeout(pollFetch,3000);return}loadFetch()}
async function sendFetch(){
 const current=session
 seek.busy=true;seek.asked++;clearTimeout(seek.timer);seek.said='';drawFetch()
 try{const d=await api('job-search/fetch',{},true);if(current!==session)return;seek.asked++;seek.busy=false;takeFetch(d)}
 catch(e){if(current!==session)return;seek.busy=false;seek.said=e.message;drawFetch();loadFetch().then(()=>{if(current===session&&!seek.data?.running){seek.said=e.message;drawFetch()}})}
}
function forgetFetch(){
 seek.asked++;seek.compared++;clearTimeout(seek.timer);clearTimeout(seek.later)
 fetchBox.replaceChildren();fetchBox.hidden=true;Object.assign(seek,{data:null,ui:null,busy:false,said:'',versus:null,unread:''})
}
// ---- Changing what was decided (JOB-06)
const QUICK=[['shortlisted','Save',['none','hidden']],['applied','Applied',['none','hidden','shortlisted','ready_to_apply']],['passed','Not interested',['none','hidden','shortlisted','ready_to_apply']]]
const ALSO={reasons:'reasons given',note:'a note added',next:'next step changed',resume:'resume changed',hide:'employer hidden',show:'employer shown again',back:'answer taken back'}
const changeOf=([from,to,...also])=>{const t=[...(from===to?[]:[(from?STAGES[from]:'No decision')+' to '+STAGES[to]]),...also.map(a=>ALSO[a])].join(', ');return t.charAt(0).toUpperCase()+t.slice(1)}
const postingOf=id=>api('job-search/postings/'+encodeURIComponent(id),undefined,false,10),oneLine=t=>t.trim().split(/\s+/).join(' ')
hunt.said=el('p','');hunt.said.role='status';hunt.said.tabIndex=-1;hunt.said.className='told'
// What became of a press on a row stands above the list, and of one in the posting beside its buttons.
function tellHunt(told={}){
 hunt.told=told;const q=hunt.parts,inside=told.id&&told.id===hunt.open;hunt.said.textContent=inside?told.text:'';if(!q)return
 const p=el('p',inside?'':told.text||'');p.role='status';q.told.replaceChildren(p)
 if(told.retry){const b=el('button','Retry change');b.type='button';b.onclick=told.retry;(inside?hunt.said:q.told).append(b)}
 if(!inside&&told.undo){const b=el('button','Undo');b.type='button';b.ariaLabel='Undo: '+told.text;b.onclick=()=>undoHunt(told.id,told.undo,told.title);q.told.append(b)}
}
// Retry a lost response with the same body and version, so api reuses its request ID.
async function huntDo({id,title,path,body,done}){
 if(hunt.busy)return
 const current=session,from=document.activeElement,inside=hunt.open===id;hunt.busy=true;tellHunt({id,text:'Saving…'})
 let text,receipt,error,retry,undo=''
 try{receipt=await api('job-search/'+path,{posting:id,...body})}catch(e){error=e}
 if(current!==session)return
 const d=await postingOf(id).catch(()=>null)
 if(current!==session)return
 hunt.busy=false
 const still=!!receipt?.version&&receipt.version===d?.change.version
 if(error?.lost){
  text='Couldn’t confirm this change. '+(d?'This shows what Atlas holds now.':'The posting could not be read again.')
  retry=()=>huntDo({id,title,path,body,done})
 }else if(error)text=error.message+(error.status===409&&d?'. This shows what Atlas holds now.':'')
 else if(!receipt?.changed)text='Nothing was changed.'
 else if(!receipt.version)text='Couldn’t confirm this change from the server response.'
 else text=still||!d?done:'Atlas saved this change earlier. This shows the newer edit.'
 if(still&&path==='decide'&&d.change.undo&&!d.change.undo.later)undo=receipt.version
 if(d&&hunt.open===id)drawPosting(hunt.body,d)
 else if(d&&hunt.open){const other=hunt.open,o=await postingOf(other).catch(()=>null);if(current!==session)return;if(o&&hunt.open===other)drawPosting(hunt.body,o)}
 tellHunt({id,text,undo,title,retry})
 if(d){loadJobs();await loadHunt()}
 if(current===session&&from!==document.body&&(!document.activeElement||document.activeElement===document.body))(inside?hunt.said:hunt.parts.told.querySelector('button')||hunt.parts.count).focus({preventScroll:true})
}
const setStage=(id,version,title,status)=>huntDo({id,title,path:'decide',body:{version,change:JSON.stringify({status})},done:'“'+clipped(title)+'” is now '+STAGES[status]+'.'})
const undoHunt=(id,version,title)=>huntDo({id,title,path:'undo',body:{version},done:'Undone. “'+clipped(title)+'” is as it was before.'})
// The presses that fit what was decided so far. Not interested asks for the reasons first.
function quickBar(p,pass){
 const box=el('div','');box.className='quick'
 for(const [status,name,when] of QUICK)if(when.includes(p.status)){const b=el('button',name);b.type='button';b.of=p.id;b.stage=status;b.ariaLabel=name+': '+p.title;b.onclick=()=>status==='passed'?pass():setStage(p.id,p.version,p.title,status);box.append(b)}
 return box.children.length?box:null
}
function huntForm(id){
 const retry=el('button','Retry previous save'),f=gigForm('Change what you decided','Save changes',()=>send()),l=el('label','Status'),status=el('select',''),why=el('fieldset',''),names=el('datalist','')
 status.className='field';l.append(status);f.fields.append(l);why.append(el('legend','Why not? Pick any, or none to only hide it'))
 const next=burText(f,'Next step'),due=gigField(f.fields,'Do it by','date'),sent=burText(f,'Resume you sent',200),note=burText(f,'Add a note',2000);note.parentNode?.style.setProperty('grid-column','1/-1')
 names.id='hunt-resumes';sent.setAttribute('list',names.id);f.fields.append(names)
 const ticks=Object.entries(REFUSED).map(([k,t])=>{const n=burTick(t);n.reason=k;why.append(n.row);return n}),into={fields:el('div','')},detail=burText(into,'Which experience?',200);detail.row=into.fields;into.fields.className='missing';why.children[1].after(into.fields)
 const hint=el('p','');why.append(hint);f.box.append(why);f.end();f.box.className='';f.box.children[0].hidden=true;f.box.ariaLabel='Change what you decided'
 const passed=()=>status.value==='passed',picked=()=>ticks.filter(n=>n.checked).map(n=>n.reason),looks=()=>{why.hidden=!passed();detail.row.hidden=!ticks[0].checked;hint.textContent=ticks.find(n=>n.reason==='company').checked?'Every posting of this employer will be hidden. You can show them again.':''}
 const field=(label,n,key)=>({label,inputs:[n],show:d=>{n.value=d.change.decision?.[key]??''},put:()=>({[key]:n.value.trim()}),has:n2=>(n2?.[key]||'').trim()===n.value.trim()||key==='next_action'&&!n.value.trim()&&n2?.next_action==='Follow up'})
 const units=[
  {label:'Status',inputs:[status],show:d=>{const at=d.change.decision?.status||'';status.replaceChildren(...[...(at?[]:[['','No decision yet']]),...Object.entries(STAGES).filter(([k])=>!['none','hidden'].includes(k))].map(([v,t])=>option(v,t)));status.value=at},put:()=>status.value?{status:status.value}:{},has:n=>(n?.status||'')===status.value},
  field('Next step',next,'next_action'),field('Do it by',due,'next_action_at'),field('Resume you sent',sent,'resume_variant'),
  {label:'The note',inputs:[note],show:()=>{note.value=''},put:()=>({note:oneLine(note.value)})},
  {label:'The reasons',inputs:[...ticks,detail],unused:()=>!passed(),show:()=>{for(const n of ticks)n.checked=false;detail.value=''},put:()=>({})}]
 burUnits(f,units);for(const u of units)u.mine=()=>f.mine().includes(u)
 f.box.oninput=()=>{f.said.textContent='';looks()}
 // Fresh from Atlas. What was typed stays, and the rest shows what Atlas holds now.
 f.take=d=>{
  if(!f.version||!f.mine().length){f.fill(d);f.version=d.change.version}else if(f.reviewed){f.rebase(d);f.version=d.change.version}
  f.reviewed=false;names.replaceChildren(...d.change.resumes.map(r=>option(r,'')));looks()}
 f.pass=()=>{f.more.open=true;status.value='passed';looks();ticks[0].focus({preventScroll:true});f.more.scrollIntoView?.({block:'nearest'})}
 let previous=false
 retry.type='submit';retry.hidden=true;f.go.after(retry)
 const submit=f.box.onsubmit;f.box.onsubmit=e=>{previous=e.submitter===retry;return submit(e)}
 const send=async()=>{
  const current=session,mine=f.mine(),redraw=d=>{if(hunt.open===id)drawPosting(hunt.body,d);loadHunt();loadJobs()}
  if(!mine.length&&!f.pending){const d=await postingOf(id);redraw(d);return 'Nothing was changed. This shows what Atlas holds now.'}
  const change=Object.assign({},...mine.map(u=>u.put()))
  if(passed()&&(units[0].mine()||units[5].mine()))Object.assign(change,{status:'passed',reasons:picked()},ticks[0].checked?{detail:oneLine(detail.value)}:{})
  if(change.note||change.reasons)change.day=today()
  const asked={posting:id,version:f.version,change:JSON.stringify(change)}
  if(f.pending&&!previous)throw Error('Retry the previous save before sending more edits.')
  const body=f.pending||asked
  let receipt,clash
  try{receipt=await api('job-search/decide',body);f.pending=null;retry.hidden=true}
  catch(e){
   if(e.lost){f.pending=body;retry.hidden=false;throw Error('Couldn’t confirm this change. Use Retry previous save to send the original request again.')}
   f.pending=null;retry.hidden=true
   if(e.status!==409)throw e
   clash=e
  }
  const d=await postingOf(id).catch(()=>null)
  if(current!==session)return ''
  tellHunt()
  if(clash){
   if(d){f.reviewed=true;redraw(d)}
   throw Error(clash.message+'. Your entries are still here. Review the current record before saving again.')
  }
  if(!receipt?.changed){if(d)redraw(d);return 'Nothing was changed.'}
  if(!receipt.version){if(d)redraw(d);return 'Couldn’t confirm this change from the server response.'}
  if(d){
   if(asked.change===body.change)f.fill(d);else{
    // What the earlier press sent is saved now, so it does not go a second time.
    const sent=JSON.parse(body.change)
    if(sent.note&&oneLine(note.value)===sent.note)note.value=''
    if(sent.reasons&&String(sent.reasons)===String(picked())){for(const n of ticks)n.checked=false;detail.value='';status.value=d.change.decision?.status||''}
    f.reviewed=true}
   redraw(d)
   if(asked.change!==body.change)return 'The previous save was confirmed. Review and save your current entries separately.'
   if(d.change.version!==receipt.version)return 'Atlas saved this change earlier. This shows the newer edit.'
  }
  return 'Saved.'

 }
 f.more=el('details','');f.more.append(el('summary','Change status, next step or notes'),f.box);return f
}
function huntDecision(d){
 const id=d.posting.id,c=d.change,n=c.decision,title=d.posting.title,box=el('div',''),said=t=>el('pre',t),state=n=>[['Status',STAGES[n.status]],['Changed',dayOf(n.updated_at)],...(n.applied_at?[['Applied',dayOf(n.applied_at)]]:[]),...(n.next_action||n.next_action_at?[['Next',[n.next_action,n.next_action_at].filter(Boolean).join(' · ')]]:[]),...(n.resume_variant?[['Resume sent',n.resume_variant]]:[])]
 let f=hunt.forms.get(id);if(!f)hunt.forms.set(id,f=huntForm(id));f.take(d)
 const press=(name,change,done)=>{const b=el('button',name);b.type='button';b.onclick=()=>huntDo({id,title,path:'decide',body:{version:c.version,change:JSON.stringify(change)},done});return b}
 const why=x=>(x.why||[]).map(w=>REFUSED[w]||w).join(', ')||(x.reasons&&x.reasons!=='[]'?x.reasons:'No reason given'),hides=new Set(c.hiding.map(h=>h.id)),quick=quickBar({...d.shown,version:c.version},()=>f.pass()),employer=clipped(d.posting.company)
 box.className='decision';box.append(el('h3','Your decision'),...(c.on===id?[]:[el('p','It is kept on another copy of this posting. What you change here goes there.')]),...(n?[facts(state(n)),...(n.notes?[said(n.notes)]:[])]:[el('p','No decision yet.')]))
 for(const x of c.answers){
  box.append(el('h4',x.active?'Why you were not interested':'“Not interested”, taken back'),el('p',why(x)+' · '+dayOf(x.created_at)),...[x.detail,x.note].filter(Boolean).map(said))
  if(x.active&&!hides.has(x.id))box.append(press('Take this answer back',{take_back:x.id},'The answer was taken back. The posting stays as it is until you give it another status.',d=>d.change.answers.some(a=>a.id===x.id&&!a.active)))
 }
 if(c.hiding.length)box.append(el('p','You hid every posting of this employer on '+dayOf(c.hiding[0].created_at)+'.'),press('Show this employer again',{employer:'show'},'Postings of '+employer+' are shown again.',d=>!d.change.hiding.length))
 for(const t of c.theirs){
  const other=el('div',''),r=t.row;other.className='notice';other.append(el('h4','The older app says something else'),el('p','Its copy of '+dayOf(t.as_of)+' differs. Atlas kept yours. Undo your changes here, down to the first, to take the older app’s.'),
   ...(t.kind==='decisions'?[facts(state(r)),...(r.notes&&r.notes!==n?.notes?[said(r.notes)]:[])]:[el('p',(r.active?'Not interested: ':'“Not interested”, taken back: ')+why({...r,why:[]})),...(r.note?[said(r.note)]:[])]));box.append(other)
 }
 if(quick)box.append(quick)
 box.append(jobButton(applySentOff(n)?'Your application':'Get ready to apply',()=>openApply(id)))
 box.append(hunt.said)
 if(c.undo?.later)box.append(el('p','Your last change here cannot be undone yet, because this employer was changed from another posting after it. Undo that one first.'))
 else if(c.undo){const b=el('button','Undo the last change');b.type='button';b.onclick=()=>undoHunt(id,c.version,title);box.append(el('p','Last change: '+changeOf(c.undo.what)+' · '+ago(c.undo.at)),b)}
 box.append(f.more)
 if(!c.hiding.length)f.hide=press('Hide this employer',{employer:'hide'},'Every posting of '+employer+' is hidden, except those you decided about.',d=>d.change.hiding.length>0);else f.hide=null
 f.more.replaceChildren(f.more.children[0],f.box,...(f.hide?[f.hide]:[]))
 if(c.history.length){const past=el('details','');past.open=hunt.past;past.ontoggle=()=>{hunt.past=past.open};past.append(el('summary','Changes made in Atlas ('+c.history.length+')'),...c.history.map(h=>el('p',ago(h.at)+' · '+changeOf(h.what)+(h.undone?' · undone '+ago(h.undone):''))));box.append(past)}
 return box
}
function forgetHunt(){forgetFetch();forgetJobs();forgetOwner();if(hunt.parts)clearTimeout(hunt.parts.idle);hunt.asked++;hunt.view++;huntBox.replaceChildren();huntBox.className='';hunt.forms.clear();hunt.said.textContent='';Object.assign(hunt,{stale:true,data:null,size:25,more:false,spot:null,read:'',shown:false,lost:'',parts:null,open:'',busy:false,told:{},body:null,past:false,picked:'',weak:false,saved:null,listY:0,dataMode:false})}
