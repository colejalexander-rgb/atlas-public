// The settings of Job Search (JOB-23): everything about it that the owner can change on a page, in three groups (issue 219).
// A group shows what each part holds now, and a part's fields only once it is opened. Each part keeps its own fields and checks.
const setting={}
const SETPARTS={
 limits:['Your limits',()=>limitBox(),()=>{limitBox();readLimits()},()=>lim.box],
 towns:['Drive to each town',()=>optBox('towns'),()=>loadOptions('towns'),()=>opt.parts.towns?.box],
 local:['Local jobs',()=>optBox('local'),()=>loadOptions('local'),()=>opt.parts.local?.box],
 hidden:['Hidden employers',()=>hiddenBox(),()=>loadHidden(),()=>hid.box],
 searches:['Searches',()=>placesOf('searches'),()=>loadPlaces(),()=>seekin.box],
 employers:['Employers',()=>placesOf('employers'),()=>{loadPlaces();loadKnown()},()=>seekin.box],
 fetching:['Fetching',()=>fetchBox,()=>loadFetch(),()=>fetchBox],
 answers:['Answers for applying',()=>answerBox(),()=>loadAnswers(),()=>setting.answers],
 drafting:['Drafting',()=>draftSettings(),()=>loadDraftSettings(),()=>drafts.settings]}
const SETGROUPS={
 want:['What you want','Pay, drive, local jobs, hidden employers',['limits','towns','local','hidden']],
 look:['Where to look','Searches, employers, what failed',['searches','employers','fetching']],
 apply:['Applying','Saved answers and drafting',['answers','drafting']]}
const groupOf=part=>SETGROUPS[part]?part:Object.keys(SETGROUPS).find(g=>SETGROUPS[g][2].includes(part))||'want'
function placesOf(part){const b=placeBox();b.dataset.show=part;return b}
const firstFew=l=>l.slice(0,3).join(', ')+(l.length>3?' and '+(l.length-3)+' more':'')
// What a part holds now, in a line. Nothing until it was read.
const SETSUMS={
 limits:()=>{const d=lim.data;if(!d)return null;const l=d.limits;if(!l)return flat(d.problem)+'.';return [l.pay_floor!=null&&'At least '+jobMoney(l.pay_floor)+' a year',l.commute_max!=null&&'up to '+l.commute_max+' min drive',l.years_max!=null&&'at most '+many(l.years_max,'year')+' asked',many(l.leave_out.length,'word leaves','words leave')+' a title out'].filter(Boolean).join(' · ')},
 towns:()=>{const d=opt.data;if(!d)return null;if(d.problem)return flat(d.problem)+'.';const n=Object.keys(d.towns).length;return many(n,'town')+' on your list · others '+(d.unlisted_is_far?'count as too far':'stay')+(d.missing.length?' · '+many(d.missing.length,'town')+' named by jobs missing':'')},
 local:()=>{const d=opt.data;if(!d)return null;if(d.problem||d.local_problem)return flat(d.problem||d.local_problem);const l=d.local;if(!l)return 'Not looked for yet';const on=Object.entries(l.kinds).filter(([,k])=>k.on).map(([k])=>k);return 'At least $'+l.hourly_floor+' an hour · '+(on.length?firstFew(on):'every kind switched off')},
 hidden:()=>{const d=hid.data;if(!d)return null;return d.employers.length?firstFew(d.employers.map(e=>flat(e.name))):'No employer is hidden'},
 searches:()=>{const d=seekin.data;if(!d)return null;if(d.problem)return flat(d.problem)+'.';const t=[...new Set([...d.searches,...d.words].map(s=>flat(s.term)))];return many(d.searches.length,'search','searches')+' on LinkedIn and Indeed, '+many(d.words.length,'set of words','sets of words')+' at Himalayas'+(t.length?': '+firstFew(t):'')},
 employers:()=>{const d=seekin.data;if(!d)return null;if(d.problem)return flat(d.problem)+'.';const bad=d.employers.filter(placeBad).length,paused=d.employers.filter(e=>!e.on).length;return many(d.employers.length,'employer')+(bad?' · '+bad+' not read':'')+(paused?' · '+paused+' paused':'')},
 fetching:()=>jobFetched()?.textContent||null,
 answers:()=>{const f=applying.form;if(!f)return null;const a=JSON.parse(f.first||f.read()).answers;return a.filter(x=>x.answer.trim()).length+' of '+many(a.length,'question')+' answered'},
 drafting:()=>{const s=drafts.sets;if(!s)return null;return (s.agreed_epoch?'You said yes to what is sent':'Off until your yes')+' · '+s.per_day+' a day, '+s.per_week+' a week'}}
function setSum(k){
 const t=SETSUMS[k](),box=SETPARTS[k][3]()
 if(t==null)return box&&[...box.querySelectorAll('button')].some(b=>b.textContent==='Try again')?'Could not be read. Open it to try again.':'Reading…'
 return t+(box&&/Not read again|Not updated/.test(box.textContent)?' · not updated':'')
}
// Every reading and saving of a part says its line anew.
function setSums(){for(const [k,c] of setting.cards||[]){const t=setSum(k);if(c.sum.textContent!==t)c.sum.textContent=t}}
// part: open it there, or a group. Without one, a narrow page shows the list of groups and a wide one the first beside it.
function openJobSettings(part=''){jobs.part=part;turnJobs('settings');jobFocus();if(SETPARTS[part])setting.cards?.get(part)?.card.scrollIntoView?.({block:'nearest'})}
function jobSetRow(k){
 const [name]=SETPARTS[k],card=el('section',''),row=el('div',''),words=el('div',''),head=el('h4',name),sum=el('small',''),body=el('div','')
 const b=jobButton('',()=>{jobs.part=jobs.part===k?groupOf(k):k;drawJobs();setting.cards.get(k).b.focus({preventScroll:true});card.scrollIntoView?.({block:'nearest'})},'set '+k)
 card.className='jobsetrow';card.dataset.part=k;row.className='jobsethead';body.className='jobsetbody';words.append(head,sum);row.append(words,b);card.append(row,body)
 return {card,head,sum,body,b}
}
function settingBox(){
 const part=SETPARTS[jobs.part]?jobs.part:'',group=groupOf(jobs.part),[name,,parts]=SETGROUPS[group]
 if(!setting.box){
  const q=setting,back=jobButton('All settings',()=>{jobs.part='';drawJobs();jobFocus()},'all settings');q.box=el('div','');q.nav=el('div','');q.pane=el('div','');q.top=jobTitle('');q.hold=el('div','');q.cards=new Map(Object.keys(SETPARTS).map(k=>[k,jobSetRow(k)]))
  q.box.className='jobset';q.nav.className='jobsetnav';q.nav.role='group';q.nav.ariaLabel='Settings of Job Search';q.pane.className='jobsetpane';q.hold.className='jobsetrows';back.className='jobback';q.head=jobTitle('Settings');q.head.key='settings'
  q.nav.append(q.head,...Object.entries(SETGROUPS).map(([k,[n,about]])=>{const b=jobButton('',()=>{jobs.part=k;drawJobs();jobFocus()},'group '+k);b.goes=k;b.append(el('b',n),el('small',about));return b}),...(typeof atlasSettingsLink==='function'?[atlasSettingsLink('Job Search')]:[]))
  q.pane.append(back,q.top,q.hold);q.box.append(q.nav,q.pane)
 }
 const q=setting;q.box.classList.toggle('index',!jobs.part);q.top.textContent=name
 for(const b of q.nav.querySelectorAll('button'))b.ariaCurrent=String(b.goes===group)
 if(q.held!==group){q.held=group;q.hold.replaceChildren(...parts.map(k=>q.cards.get(k).card))}
 for(const [k,c] of q.cards){
  const open=k===part,words=open?'Close':k==='fetching'?'Open':'Change'
  if(c.b.textContent!==words)c.b.textContent=words
  c.b.ariaLabel=words+': '+SETPARTS[k][0];c.b.ariaExpanded=String(open);c.card.classList.toggle('open',open);if(open)c.head.tabIndex=-1;else c.head.removeAttribute?.('tabindex');c.head.className=open?'jobtitle':'';c.head.key=open?'title':''
  if(open){const show=SETPARTS[k][1]();if(c.body.firstChild!==show)c.body.replaceChildren(show)}else if(c.body.firstChild)c.body.replaceChildren()
 }
 // The heading that the keyboard is taken to: of the open part, or else of the group.
 q.title=part?q.cards.get(part).head:q.top;q.top.className=part?'':'jobtitle'
 // A group that comes into sight reads all its parts, for their lines. A part that is opened reads again.
 // On a narrow page the list of groups shows no part, so nothing is read for it.
 const seen=jobs.part||globalThis.matchMedia?.('(min-width:900px)').matches?group:'',fresh=seen&&q.group!==seen,opened=q.part!==part;q.group=seen;q.part=part
 if(fresh)for(const k of parts)if(k!==part)SETPARTS[k][2]()
 if(part&&opened)SETPARTS[part][2]()
 setSums()
 return q.box
}
function answerBox(){if(!setting.answers){setting.answers=el('div','');setting.answers.className='jobapply';setting.answers.append(el('p','Reading your answers…'))}return setting.answers}
// The same form as on the page for applying, with what was typed there. An answer never takes the place of what was typed while Atlas was asked.
// A group that comes into sight and a press that opens this part share one read. A save or a press to try again asks
// anew (again), so that an answer from before it is dropped and cannot bring back what was there.
function loadAnswers(again){
 if(again||!setting.reading){const read=readAnswers().finally(()=>{if(setting.reading===read)setting.reading=null});setting.reading=read}
 return setting.reading
}
async function readAnswers(){
 let held=answerBox().contains(document.activeElement)
 const current=session,mine=setting.asked=(setting.asked||0)+1,f=applying.form,box=answerBox(),show=()=>{const n=applying.form;if(box.firstChild!==n.box||box.children.length>1)box.replaceChildren(n.box);setSums()},typed=()=>{const n=applying.form;return n&&(applying.busy||!n.first||n.read()!==n.first)}
 if(typed()){show();return}
 if(f)show();else box.replaceChildren(el('p','Reading your answers…'))
 let d=null,lost='';try{d=await api('job-search/apply/answers',undefined,false,15)}catch(e){lost=e.message}
 // On another page the form belongs to that page. This part reads again once it is opened.
 if(current!==session||mine!==setting.asked||jobs.view!=='settings')return
 if(typed()){show();return}
 if(!d){box.replaceChildren(el('p','Your answers could not be read. '+lost),jobRowOf(jobButton('Try again',()=>loadAnswers(true),'answers again')));setSums();return}
 if(applying.form?.revision!==d.revision){applyForm(d);applying.form.first=applying.form.read()}
 held||=box.contains(document.activeElement);show();if(held&&document.activeElement===document.body)jobFocus()
}
async function openAnswers(){await loadAnswers(true);jobFocus()}
function forgetSettings(){const asked=(setting.asked||0)+1;setting.box?.replaceChildren();setting.answers?.replaceChildren();for(const k in setting)delete setting[k];setting.asked=asked;jobs.part=''}
