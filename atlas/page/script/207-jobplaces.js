// Where Atlas looks for jobs (JOB-20): the employers, and the words that LinkedIn, Indeed and Himalayas are asked. job_places.py checks and keeps them.
// The forms stay as they are while the lists are drawn again, so that nothing typed is lost.
const seekin={}
function placeField(label,key,most,more={}){const l=el('label',label),n=el(more.kind||'input','');n.className='field';n.autocomplete='off';if(most)n.maxLength=most;n.key='place '+key;if(more.mode)n.inputMode=more.mode;if(more.hint)n.placeholder=more.hint;if(more.enter)n.onkeydown=e=>{if(e.key==='Enter'&&!e.isComposing){e.preventDefault();more.enter()}};l.append(n);seekin.fields[key]=n;return l}
function placeBox(){
 if(seekin.box)return seekin.box
 const box=seekin.box=el('div',''),q=seekin.parts={};seekin.fields={};seekin.backs=[];box.className='jobplaces'
 for(const k of ['state','said','undo','employers','searches','words','boards','told','found','asked','asks'])q[k]=el(['said','told','asked','asks'].includes(k)?'p':'div','')
 q.said.role=q.told.role=q.asked.role=q.asks.role='status';q.found.className='placefound';q.found.hidden=true;q.state.className='placestate'
 const f=seekin.fields,said=el('div','');said.className='jobtold quiet';said.append(q.said,q.undo);q.saidrow=said
 const add=applyPart('Add an employer',knownBox(),placeField('Link to the employer’s jobs page','link',1000,{mode:'url',hint:'https://',enter:lookPlace}),jobRowOf(jobButton('Look it up',lookPlace,'look')),q.told,q.found)
 const name=placeField('Employer','name',200),words=placeField('Titles to search for there, with commas between','titles',600),town=placeField('Town and state, if its jobs name no state','town',100),save=jobButton('Add to my list',addPlace,'add place');save.className='solid';seekin.titles=words
 q.found.append(name,words,town,jobRowOf(save,jobButton('Leave it',()=>{if(placeWaits())return;emptyPlace();placeSay('told','');f.link.focus()},'leave')))
 const where=placeField('Where','where',0,{kind:'select'}),near=placeField('Town and state','near',100,{enter:addSearch}),miles=placeField('Miles around it','miles',3,{mode:'numeric',enter:addSearch});f.miles.value='40'
 f.where.append(...[['near','Near a place'],['remote','Remote']].map(([v,t])=>{const o=el('option',t);o.value=v;return o}));f.where.onchange=()=>{near.hidden=miles.hidden=f.where.value==='remote'}
 const row=el('div','');row.className='placerow';row.append(placeField('Words to search for','term',100,{enter:addSearch}),where,near,miles)
 q.list=applyPart('LinkedIn and Indeed',q.searches,row,jobRowOf(jobButton('Add this search',addSearch,'add search')),q.asked)
 q.himalayas=applyPart('Himalayas, remote jobs',q.words,placeField('Words to search for at Himalayas','word',100,{enter:addWord}),jobRowOf(jobButton('Add these words',addWord,'add word')),q.asks)
 for(const [k,l] of [['employers',[add,q.employers]],['searches',[q.list,q.himalayas,q.boards]]])for(const n of l)n.dataset.part=k
 box.append(q.state,said,add,q.employers,q.list,q.himalayas,q.boards);seekin.body=[said,add,q.employers,q.list,q.himalayas,q.boards]
 q.state.append(el('p','Reading your lists…'));for(const n of seekin.body)n.hidden=true
 return box
}
// The public list of employers to pick from (JOB-21). job_known.py gets and searches it.
function knownBox(){
 const k=seekin.known={box:el('div',''),said:el('p',''),list:el('div',''),by:el('div',''),asked:0,data:null};k.box.className='placeknown';k.said.role='status';k.list.className='placelist'
 k.label=placeField('Find an employer by name','known',200);seekin.fields.known.type='search';seekin.fields.known.oninput=()=>{clearTimeout(k.timer);k.timer=setTimeout(findKnown,300)};seekin.fields.known.onkeydown=e=>{if(e.key==='Enter'){e.preventDefault();clearTimeout(k.timer);findKnown()}}
 k.label.hidden=true;k.box.append(k.label,k.said,k.list,k.by);return k.box
}
async function loadKnown(){
 const current=session,k=seekin.known,mine=k.asks=(k.asks||0)+1;let d=null,lost='';clearTimeout(k.poll);try{d=await api('job-search/known',undefined,false,15)}catch(e){lost=e.message}
 // What a later reading already showed is newer.
 if(current!==session||seekin.known!==k||mine!==k.asks)return
 const old=k.data,waits=!k.getting&&(k.lost||old?.getting),again=()=>{if(jobs.view==='settings'&&jobs.part==='employers')k.poll=setTimeout(loadKnown,5000)}
 if(!d){
  if(old){if(waits)again();return}
  const held=k.by.contains(document.activeElement);k.by.replaceChildren(el('p','The list of employers to pick from could not be read. '+lost),jobRowOf(jobButton('Try again',loadKnown,'known again')));if(held)k.by.querySelector('button').focus({preventScroll:true});return
 }
 if(waits&&!d.getting&&!seekin.fields.known.value.trim())k.said.textContent=d.day!==old.day||d.employers!==old.employers?'The list is here. Type a part of a name.':d.day?'The list did not change.':'No list came. You can try again.'
 k.lost=false;k.data=d;if(JSON.stringify(old)!==JSON.stringify(d)||k.drawn!==k.getting)drawKnown();if(d.getting&&!k.getting)again()      // it was begun elsewhere, or its answer was lost
}
function drawKnown(){
 const k=seekin.known,d=k.data,busy=k.getting||d.getting,held=[...k.by.querySelectorAll('a,button')].indexOf(document.activeElement),onButton=document.activeElement?.tagName==='BUTTON',a=el('a','Open the employer registry of career-ops'),b=el('a','Read the license'),p=el('p',''),from=el('p','')
 a.href='https://github.com/career-ops-hq/career-ops';a.target='_blank';a.rel='noopener noreferrer';a.referrerPolicy='no-referrer';a.className=b.className='away';b.href='https://creativecommons.org/licenses/by/4.0/';b.target='_blank';b.rel='noopener noreferrer';b.referrerPolicy='no-referrer';from.append(a,' ',b);k.label.hidden=!d.day
 const get=jobButton(busy?'Getting the list…':d.day?'Get it again':'Get the list',getKnown,'get known');get.ariaDisabled=String(!!busy)
 if(d.day)p.append(many(d.employers,'employer').replace(/^\d+/,d.employers.toLocaleString('en-US'))+' from the employer registry by the career-ops contributors, under CC BY 4.0. Atlas keeps the names and links it can read. Got on '+dayText(d.day)+'.')
 else p.append('To find employers by name, Atlas can get a public list of about 36,000: the employer registry by the career-ops contributors, under CC BY 4.0. It is about 35 MB from GitHub, and nothing about you is sent.')
 k.by.replaceChildren(p,from,...(d.fetching?[jobRowOf(get)]:d.day?[]:[el('p','Fetching is switched off on the PC, so Atlas gets nothing from outside.')]));k.drawn=k.getting
 if(held>=0)(onButton?k.by.querySelector('button'):k.by.querySelectorAll('a,button')[held])?.focus({preventScroll:true})
}
async function getKnown(){
 const k=seekin.known,current=session;if(k.getting||k.data.getting)return
 k.getting=true;k.said.textContent='Getting the list. This can take some minutes.';drawKnown();let d=null,failed=''
 try{d=await api('job-search/known/get',{},true)}catch(e){k.lost=!!e.lost;failed=e.lost?'Atlas did not answer. It may still be getting the list. This page looks again by itself.':e.message}
 if(current!==session||seekin.known!==k)return
 k.getting=false;k.said.textContent=failed||'The list is here. Type a part of a name.';await loadKnown();if(d&&seekin.known===k&&(document.activeElement===document.body||k.by.contains(document.activeElement)))seekin.fields.known.focus()
}
async function findKnown(){
 const k=seekin.known,current=session,words=seekin.fields.known.value.trim(),mine=++k.asked;if(!words){k.list.replaceChildren();k.said.textContent='';return}
 let d=null,failed='';try{d=await api('job-search/known/find',{words},true,15)}catch(e){failed=e.message}
 if(current!==session||seekin.known!==k||mine!==k.asked)return
 k.said.textContent=failed||(!d.total?'No employer on the list has this in its name. You can still paste the link of its jobs page below.':d.total>d.rows.length?'The first '+d.rows.length+' of '+d.total.toLocaleString('en-US')+'. Type more of the name to see fewer.':many(d.total,'employer')+'.')
 k.list.replaceChildren(...(d?.rows||[]).map((r,n)=>{const b=jobButton('',()=>pickKnown(r),'known '+n);b.className='placepick';b.append(el('b',flat(r.name)),el('small',r.site+(r.held?' · on your list':'')));return b}))
}
function pickKnown(r){
 const f=seekin.fields,k=seekin.known;if(placeWaits())return
 clearTimeout(k.timer);k.asked++;f.link.focus();seekin.known.list.replaceChildren();seekin.known.said.textContent='';f.known.value='';f.link.value=r.link;f.titles.value='';f.town.value='';f.name.value=flat(r.name);seekin.looked=r.link;lookPlace()
}
function placeSay(k,text){const n=seekin.parts?.[k];if(!n)return;n.textContent=text||'';if(k==='said')seekin.parts.saidrow.className='jobtold'+(text?'':' quiet')}
async function loadPlaces(){
 placeBox();const current=session,mine=seekin.asked=(seekin.asked||0)+1;let d,lost=''
 try{d=await api('job-search/places',undefined,false,15)}catch(e){lost=e.message}
 if(current!==session||mine!==seekin.asked||seekin.busy)return
 if(lost){if(seekin.data)placeSay('said','Not read again. '+lost);else seekin.parts.state.replaceChildren(el('p','Your lists could not be read. '+lost),jobButton('Try again',loadPlaces,'again'));return}
 placeHeld(d)
}
// What Atlas holds now. Changes can be taken back one after another, the newest first, while nothing was changed elsewhere.
function placeHeld(d){if(d.revision!==seekin.rev)seekin.backs=[];seekin.rev=d.revision;seekin.data=d;drawPlaces()}
const WORKDAY_CHECKS='Workday checks for automated visitors, so Atlas leaves it alone'
// Behind Workday's check nothing is read, so what was read before is said with its day and not as if it still were so.
const placeShut=e=>e.on&&e.last?.later===WORKDAY_CHECKS
const placeWent=e=>!e.readable?'Atlas cannot read this site yet':!e.on?'Paused':placeShut(e)?'Not read: '+WORKDAY_CHECKS+(e.last.at&&e.last.ok?'. Last read '+bankWhen(e.last.at):''):!e.last?'Not read yet':e.last.later&&!e.last.at?'Not asked yet: '+flat(e.last.later):placeRead(e)+(e.last.at?', asked '+bankWhen(e.last.at):'')
const placeRead=e=>e.last.ok==null?'Read, but another employer has the same name, so not known how it went':!e.last.ok?'Not read last time: '+flat(e.last.why):many(e.last.found??0,'posting')+' listed'+(e.last.why?', only partly read: '+flat(e.last.why):'')
const placeBad=e=>!e.readable||placeShut(e)||e.on&&e.last?.ok===false
// Adzuna, a job search service, is asked about the Workday employers (JOB-28).
function serviceSays(v){
 if(!v.on)return 'Atlas can ask Adzuna, a job search service, about them. It charges after a few test calls, so it is left off.'
 const all=Object.entries(v.seen),none=all.filter(([,n])=>!n).map(([name])=>flat(name)).sort(),lost=v.last?.ok===false?' Not read last time: '+flat(v.last.why)+'.':''
 return (all.length?'Adzuna is asked about them once a day, and had postings of '+(all.length-none.length)+' of '+many(all.length,'employer')+' on '+bankWhen(v.at)+'.'+(none.length?' None of '+none.join(', ')+'.':''):'Adzuna is asked about them from the next fetch on.')+lost
}
const searchName=s=>flat(s.term)+', '+(s.remote?'remote':s.location?'within '+many(s.distance,'mile')+' of '+flat(s.location):'anywhere')
function drawPlaces(){
 const d=seekin.data,q=seekin.parts,held=seekin.box.contains(document.activeElement)&&document.activeElement,key=held&&held.key,open=!!q.employers.querySelector('details')?.open
 for(const n of seekin.body)n.hidden=!!d.problem
 if(d.problem){q.state.replaceChildren(el('p',flat(d.problem)+'. HOST.md, under New job postings, says how to save the lists again.'));return}
 q.state.replaceChildren(el('p','Atlas reads these from the next fetch on. After a change that fetch looks at every posting again, so it takes longer.'+(d.at?' Last fetched '+bankWhen(d.at)+'.':'')),...(d.fetching?[]:[el('p','Fetching is switched off on the PC, so nothing here is read. HOST.md says how to switch it on.')]))
 const list=d.employers.map((e,n)=>({...e,n})).sort((a,b)=>a.name.localeCompare(b.name)),bad=list.filter(placeBad),good=list.filter(e=>!placeBad(e)),paused=good.filter(e=>!e.on).length
 const all=el('details',''),s=el('summary',many(good.length,'employer')+(bad.length?' without trouble':'')+(paused?', '+paused+' paused':''));s.key='all employers';all.open=open||good.length<=12;all.append(s,...good.map(placeRow))
 q.employers.className='day-card';q.employers.replaceChildren(el('h4','Employers, '+list.length),...(list.length?[]:[el('p','None yet. Add one by the link of its jobs page.')]),...(bad.length?[el('p',bad.length===1?'One was not read:':bad.length+' were not read:'),...bad.map(placeRow)]:[]),...(good.length?[all]:[]),...(list.some(e=>e.site==='Workday')?[el('p',list.some(e=>e.last?.why===WORKDAY_CHECKS||e.last?.later===WORKDAY_CHECKS)?'Workday checks for automated visitors. Atlas does not try to get past that, so it leaves Workday alone and looks once a month whether the check is gone.':'Workday asks to be read slowly, so its employers are asked about once a day, some in each fetch, and postings there are looked at again when their turn comes.')]:[]),...(list.some(e=>e.site==='Workday')&&d.service?[el('p',serviceSays(d.service))]:[]),...(list.length?[el('p','A paused employer is not read. What was found there stays under All jobs as it was last seen.')]:[]))
 const chips=(kind,rows,name)=>{const c=el('div','');c.className='chips';c.append(...rows.map((r,n)=>{const b=jobButton(name(r),e=>placeOnce(e)&&changePlace({do:'take',kind,n},'Taken away: '+name(r)+'.',{do:'back',kind,n,entry:r.entry}),'take '+kind+' '+n),x=el('span','×');x.ariaHidden='true';b.append(x);b.ariaLabel='Take away '+name(r);return b}));return c}
 const sites=k=>{const a=d.asked[k];return a?k+': '+(a.ok?a.found==null?flat(a.why):many(a.found,'posting')+' found last time'+(a.why?', only partly read: '+flat(a.why):''):'not read last time: '+flat(a.why)):''},went=['LinkedIn','Indeed'].map(sites).filter(Boolean)
 q.searches.replaceChildren(el('p',d.asking&&d.fetching?'Each search is asked about once a day.':'Switched off on the PC, so these are not asked yet. HOST.md says how to switch it on.'),chips('searches',d.searches,searchName),...(went.length?[el('p',went.join('. ')+'.')]:[]))
 q.words.replaceChildren(chips('words',d.words,w=>flat(w.term)),...(sites('Himalayas')?[el('p',sites('Himalayas')+'.')]:[]))
 q.boards.hidden=!d.boards.length;q.boards.className='day-card';q.boards.replaceChildren(el('h4','Other remote boards'),...d.boards.map(b=>el('p',b.name+(b.groups.length?': '+b.groups.map(g=>g.replaceAll('-',' ')).join(', '):''))),el('p','These are changed on the PC, as HOST.md says.'))
 q.undo.replaceChildren(...(seekin.backs.length?[jobButton('Undo',v=>placeOnce(v)&&changePlace(seekin.backs.at(-1),'That is undone.',null),'undo')]:[]))
 if(held&&!held.isConnected)placeFocus(key)
}
// The focus goes to the same button. After one was taken away it goes to Undo, so that a second press takes nothing else away.
function placeFocus(key){
 const all=[...seekin.box.querySelectorAll('button,summary')].filter(n=>n.offsetParent!==null),undo=all.find(n=>n.key==='undo')
 ;(key?.startsWith('take ')&&undo||all.find(n=>key&&n.key===key)||undo||jobTop()).focus({preventScroll:true})
}
function placeRow(e){
 const r=el('div',''),t=el('div',''),name=flat(e.name),state=el('small',e.site+' · '+placeWent(e)+(e.words.length?' · searched for '+e.words.map(flat).join(', '):''));r.className='placeline';if(placeBad(e))state.className='warn';t.append(el('b',name),state)
 const turn=jobButton(e.on?'Pause':'Go on',v=>placeOnce(v)&&changePlace({do:'pause',n:e.n,on:!e.on},name+(e.on?' is paused.':' is read again.'),{do:'pause',n:e.n,on:e.on}),'pause employers '+e.n),take=jobButton('Take away',v=>placeOnce(v)&&changePlace({do:'take',kind:'employers',n:e.n},'Taken away: '+name+'.',{do:'back',kind:'employers',n:e.n,entry:e.entry}),'take employers '+e.n)
 turn.ariaLabel=(e.on?'Pause ':'Go on with ')+name;take.ariaLabel='Take away '+name;r.append(t,jobRowOf(turn,take));return r
}
// The second click of a double click meets the button that moved up, so it counts for nothing.
const placeWaits=()=>{if(seekin.busy)placeSay('said','Atlas is still busy with the last press. Nothing else was changed.');return !!seekin.busy}
const placeOnce=e=>!(e?.detail>1)
function placeBusy(on){seekin.busy=on;for(const n of Object.values(seekin.fields)){n.readOnly=on;if(n.tagName==='SELECT')n.disabled=on}}
// One change. back takes it back, and null means that this is the way back itself. say is where a refusal stands: beside the button that was pressed. It gives whether it was saved.
async function changePlace(change,done,back,say='said'){
 if(placeWaits())return false
 const current=session,before=seekin.data.revision;placeBusy(true);seekin.asked++;placeSay(say,'Saving…');let r=null,failed=null,d=null
 try{r=await api('job-search/places',{revision:before,change:JSON.stringify(change)})}catch(e){failed=e}
 if(current!==session)return false
 if(r||failed.status===409){d=await api('job-search/places',undefined,false,15).catch(()=>null);if(current!==session)return false}
 placeBusy(false);if(!seekin.box)return false
 if(r){if(say!=='said')placeSay(say,'');placeSay('said',done);if(back)seekin.backs.push(back);else if(back===null)seekin.backs.pop();else seekin.backs=[];seekin.rev=r.revision;if(d)placeHeld(d);else{      // the old rows keep their old revision, so that Atlas refuses a press on one that has moved
  seekin.backs=[];placeSay('said',done+' The lists below could not be read again.');loadPlaces()}return true}
 if(d)placeHeld(d)
 placeSay(say,failed.lost?failed.message:failed.status===409&&d&&!d.problem?'The lists were changed elsewhere, so this was not saved. The page shows what Atlas holds now. Press again if you still want it.':'Not saved. '+failed.message)
 return false
}
function emptyPlace(){const f=seekin.fields;for(const k of ['link','name','titles','town'])f[k].value='';seekin.parts.found.hidden=true;seekin.looked=''}
async function lookPlace(){
 const f=seekin.fields,q=seekin.parts,current=session,link=f.link.value.trim();if(placeWaits())return
 if(!link){placeSay('told','Put the link in first.');f.link.focus();return}
 placeBusy(true);placeSay('told','Looking at the jobs there. This can take a minute…');let d=null,failed=''
 try{d=await api('job-search/places/look',{link},true)}catch(e){failed=e.message}
 if(current!==session)return
 placeBusy(false);q.found.hidden=!d||!!d.held
 if(!d||d.held){placeSay('told',failed||'These jobs are on your list already, as “'+flat(d.held)+'”.');return}
 // A name the owner typed for this link stays.
 if(seekin.looked!==link){f.name.value=d.name;f.titles.value='';f.town.value=''}
 seekin.looked=link;seekin.titles.hidden=!d.words
 placeSay('told',d.found==null?d.why+'. You can add it all the same.':d.site+' lists '+(d.whole?many(d.found,'posting'):d.found+' postings or more')+' there.'+(d.found?'':' Check that it is the right page.')+(d.words?' Workday is read only in part, so name the titles you want.':'')+(f.name.value?' Check the name, then add it.':' Type the employer’s name, then add it.'))
 f.name.focus()
}
const wordsOf=t=>t.split(',').map(w=>w.trim().replace(/\s+/g,' ')).filter(Boolean)
async function addPlace(){
 const f=seekin.fields;if(placeWaits())return
 if(!f.name.value.trim()){placeSay('told','The employer’s name is missing.');f.name.focus();return}
 if(f.link.value.trim()!==seekin.looked){placeSay('told','The link was changed. Press Look it up first.');f.link.focus();return}
 const name=f.name.value.trim(),n=seekin.data.employers.length
 if(await changePlace({do:'employer',link:seekin.looked,name,words:seekin.titles.hidden?[]:wordsOf(f.titles.value),place:f.town.value.trim()},name+' is on your list. Atlas reads it at the next fetch.',n?{do:'take',kind:'employers',n}:undefined,'told')){emptyPlace();placeSay('told','');f.link.focus()}
}
async function addSearch(){
 const f=seekin.fields,remote=f.where.value==='remote',term=f.term.value.trim().replace(/\s+/g,' '),location=f.near.value.trim(),miles=f.miles.value.trim();if(placeWaits())return
 for(const [bad,what,n] of [[!term,'The words are missing.',f.term],[!remote&&!location,'The town is missing.',f.near],[!remote&&!/^\d{1,3}$/.test(miles),'The miles need a whole number.',f.miles]])if(bad){placeSay('asked',what);n.focus();return}
 const n=seekin.data.searches.length;if(await changePlace({do:'search',term,remote,location:remote?'':location,distance:remote?40:Number(miles)},'Added: '+term+'.',n?{do:'take',kind:'searches',n}:undefined,'asked')){f.term.value='';f.term.focus()}
}
async function addWord(){
 const f=seekin.fields,term=f.word.value.trim().replace(/\s+/g,' ');if(placeWaits())return
 if(!term){placeSay('asks','The words are missing.');f.word.focus();return}
 const n=seekin.data.words.length;if(await changePlace({do:'word',term},'Added: '+term+'.',n?{do:'take',kind:'words',n}:undefined,'asks')){f.word.value='';f.word.focus()}
}
function forgetPlaces(){clearTimeout(seekin.known?.timer);clearTimeout(seekin.known?.poll);const asked=(seekin.asked||0)+1;seekin.box?.replaceChildren();for(const k in seekin)delete seekin[k];seekin.asked=asked}
