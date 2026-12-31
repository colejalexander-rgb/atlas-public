// The settings of Job Search in one place (JOB-23): everything about it that the owner can change on a page.
// Each part keeps its own fields and checks. This file only says which part shows.
const setting={}
const SETPARTS={
 limits:['Your limits','Pay, drive, years and titles',()=>limitBox(),()=>readLimits()],
 towns:['Drive to each town','Minutes, and towns that are missing',()=>optBox('towns'),()=>loadOptions('towns')],
 local:['Local jobs','Pay by the hour, and kinds of work',()=>optBox('local'),()=>loadOptions('local')],
 employers:['Employers','Whose jobs pages Atlas reads',()=>placesOf('employers'),()=>{loadPlaces();loadKnown()}],
 hidden:['Hidden employers','Whose jobs are never picked',()=>hiddenBox(),()=>loadHidden()],
 searches:['Searches','Words for LinkedIn, Indeed and remote boards',()=>placesOf('searches'),()=>loadPlaces()],
 fetching:['Fetching','When Atlas looked, and what failed',()=>fetchBox,()=>loadFetch()],
 answers:['Answers for applying','What forms ask, and the follow-up note',()=>answerBox(),()=>loadAnswers()],
 drafting:['Drafting','What Claude may write drafts from',()=>draftSettings(),()=>loadDraftSettings()],
 owner:['Product Owner','Its notes and the tickets that wait for you',()=>{ownerBox.open=true;return ownerBox},()=>loadOwner()]}
function placesOf(part){const b=placeBox();b.dataset.show=part;return b}
// part: open it there. Without one, a narrow page shows the list of parts and a wide one the first part beside it.
function openJobSettings(part=''){jobs.part=part;turnJobs('settings');jobFocus()}
function settingBox(){
 const part=jobs.part||'limits',[name,,box,read]=SETPARTS[part]
 if(!setting.box){
  const q=setting,back=jobButton('All settings',()=>{jobs.part='';drawJobs();jobFocus()},'all settings');q.box=el('div','');q.nav=el('div','');q.pane=el('div','');q.title=jobTitle('');q.hold=el('div','')
  q.box.className='jobset';q.nav.className='jobsetnav';q.nav.role='group';q.nav.ariaLabel='Settings of Job Search';q.pane.className='jobsetpane';back.className='jobback';q.head=jobTitle('Settings');q.head.key='settings'
  q.nav.append(q.head,...Object.entries(SETPARTS).map(([k,[n,about]])=>{const b=jobButton('',()=>{jobs.part=k;drawJobs();jobFocus()},'set '+k);b.goes=k;b.append(el('b',n),el('small',about));return b}),...(typeof atlasSettingsLink==='function'?[atlasSettingsLink('Job Search')]:[]))
  q.pane.append(back,q.title,q.hold);q.box.append(q.nav,q.pane)
 }
 setting.box.classList.toggle('index',!jobs.part);setting.title.textContent=name
 for(const b of setting.nav.querySelectorAll('button'))b.ariaCurrent=String(b.goes===part)
 const show=box();if(setting.hold.firstChild!==show)setting.hold.replaceChildren(show)
 if(setting.part!==part){setting.part=part;read()}
 return setting.box
}
function answerBox(){if(!setting.answers){setting.answers=el('div','');setting.answers.className='jobapply';setting.answers.append(el('p','Reading your answers…'))}return setting.answers}
// The same form as on the page for applying, with what was typed there. An answer never takes the place of what was typed while Atlas was asked.
async function loadAnswers(){
 let held=answerBox().contains(document.activeElement)
 const current=session,mine=setting.asked=(setting.asked||0)+1,f=applying.form,box=answerBox(),show=()=>{const n=applying.form;if(box.firstChild!==n.box||box.children.length>1)box.replaceChildren(n.box)},typed=()=>{const n=applying.form;return n&&(applying.busy||!n.first||n.read()!==n.first)}
 if(typed()){show();return}
 if(f)show();else box.replaceChildren(el('p','Reading your answers…'))
 let d=null,lost='';try{d=await api('job-search/apply/answers',undefined,false,15)}catch(e){lost=e.message}
 // On another page the form belongs to that page. This part reads again once it is opened.
 if(current!==session||mine!==setting.asked||jobs.view!=='settings')return
 if(typed()){show();return}
 if(!d){box.replaceChildren(el('p','Your answers could not be read. '+lost),jobRowOf(jobButton('Try again',loadAnswers,'answers again')));return}
 if(applying.form?.revision!==d.revision){applyForm(d);applying.form.first=applying.form.read()}
 held||=box.contains(document.activeElement);show();if(held&&document.activeElement===document.body)jobFocus()
}
async function openAnswers(){await loadAnswers();jobFocus()}
function forgetSettings(){const asked=(setting.asked||0)+1;setting.box?.replaceChildren();setting.answers?.replaceChildren();for(const k in setting)delete setting[k];setting.asked=asked;jobs.part=''}
