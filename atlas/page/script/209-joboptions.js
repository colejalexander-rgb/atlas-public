// More settings of Job Search (JOB-26): the drive to each town, what counts as a local job, and the hidden employers. job_options.py checks and keeps them.
// What is typed stays until it is saved, put back or the owner signs out, whatever the page reads in between.
const opt={data:null,parts:{}},hid={}
const optPart=k=>{if(!opt.parts[k]){const p=opt.parts[k]={box:el('div',''),adds:[]};p.box.className='joblimits joboptions';p.box.append(el('p','Reading your settings…'))}return opt.parts[k]}
const optBox=k=>optPart(k).box
// Each kind of page: what Atlas holds of it, the draft that is typed in, the fields, and the value that is sent. The key reads the same in whatever order something was added.
const byName=(a,b)=>a.toLowerCase()<b.toLowerCase()?-1:1
const OPTIONS={
 towns:{
  held:d=>({towns:d.towns,unlisted_is_far:d.unlisted_is_far}),
  draft:v=>({far:v.unlisted_is_far,rows:Object.entries(v.towns).sort(([a],[b])=>byName(a,b)).map(([name,m])=>({name,minutes:String(m)}))}),
  key:v=>JSON.stringify([v.unlisted_is_far,Object.entries(v.towns).sort(([a],[b])=>byName(a,b))]),
  also:d=>d.missing,form:townForm,
  value(p){for(const r of p.draft.rows)if(!/^\d{1,4}$/.test(r.minutes.trim()))return {wrong:'“'+r.name+'” needs whole minutes.',box:r.box};return {value:{towns:Object.fromEntries(p.draft.rows.map(r=>[r.name,Number(r.minutes)])),unlisted_is_far:p.draft.far}}},
  intro:'How long you drive to each town, one way. Atlas asks no map, so you type the minutes. New postings are judged by them from the next fetch, and the jobs Atlas found before get their new drive then. A job that the older app brought keeps the drive that app gave it.',
  saved:'Saved. It counts from the next fetch.'},
 local:{
  held:d=>d.local,
  draft:v=>({numbers:{hourly_floor:v?.hourly_floor??'',hourly_good:v?.hourly_good??'',commute_max:v?.commute_max??opt.data.furthest},part_time:v?.part_time??true,kinds:Object.entries(v?.kinds||{}).map(([name,k])=>({name,titles:[...k.titles],on:k.on})),leave_out:[...(v?.leave_out||[])],companies:[...(v?.companies||[])]}),
  key:v=>v?JSON.stringify([v.hourly_floor,v.hourly_good,v.commute_max,v.part_time,Object.entries(v.kinds).sort(([a],[b])=>byName(a,b)).map(([k,x])=>[k,x.on,limitWords(x.titles)]),limitWords(v.leave_out),limitWords(v.companies)]):'',
  also:d=>[d.local_problem,d.patterns,d.furthest],form:localForm,
  value(p){
   const out={part_time:p.draft.part_time,kinds:Object.fromEntries(p.draft.kinds.map(k=>[k.name,{titles:k.titles,on:k.on}])),leave_out:p.draft.leave_out,companies:p.draft.companies}
   for(const [k,{box,name,cents}] of Object.entries(p.fields)){const t=box.value.replace(/[$,\s]/g,'');if(!(cents?/^\d{1,3}(\.\d{1,6})?$/:/^\d{1,4}$/).test(t))return {wrong:'“'+name+'” needs a '+(cents?'number, such as 17.50.':'whole number.'),box};out[k]=Number(t)}
   return {value:out}},
  intro:'Jobs near home that bring in money soon, but are not your own kind of work. They stand on a list of their own, behind the others, and All jobs can show only them. This counts from the next fetch.',
  saved:'Saved. It counts from the next fetch.'}}
// Something is typed when the fields say something else than Atlas holds, or cannot be read. A name that was typed and not added yet counts too.
function optTyped(k){
 const p=opt.parts[k];if(!p?.form)return false
 if(p.unsure||p.adds.some(a=>a.field.value.trim()))return true
 const o=OPTIONS[k],t=o.value(p),held=o.held(opt.data);return t.value&&held?o.key(t.value)!==o.key(held):p.first!==optRaw(p)
}
// The fields as they are, for what cannot be read as a value or is not held yet.
const optRaw=p=>JSON.stringify([Object.values(p.fields||{}).map(f=>f.box.value),{...p.draft,rows:p.draft.rows?.map(r=>[r.name,r.minutes])}])
// Another page of the settings saved something. Theirs did not change, so what is typed there can still be saved.
function settingsMoved(from,to,but){
 for(const s of [lim,opt]){if(s===but)continue;if(s.data?.revision===from)s.data.revision=to;for(const p of s===lim?[lim]:Object.values(opt.parts))if(p.before?.revision===from)p.before.revision=to}
}
const optPiece=(k,d)=>k==='towns'?{towns:d.towns,unlisted_is_far:d.unlisted_is_far}:{local:d.local}
// A page whose last press is not answered yet waits for its own next one.
// clash: what is typed there stands on something that was changed elsewhere since. The next press on Save says so first.
function optHeld(d){
 for(const [k,p] of Object.entries(opt.parts)){const o=OPTIONS[k];if(p.unsure)continue;if(p.before&&p.before.revision!==d.revision)p.before=null;if(p.form&&!d.problem&&o.key(o.held(d))!==o.key(o.held(opt.data)))p.clash=true}
 opt.data=d
}
async function loadOptions(k){
 const current=session,mine=opt.asked=(opt.asked||0)+1,p=optPart(k);let d=null,lost=''
 try{d=await api('job-search/options',undefined,false,15)}catch(e){lost=e.message}
 if(current!==session||mine!==opt.asked||Object.values(opt.parts).some(p=>p.busy))return
 if(!d){if(p.form)optSay(k,'Not read again. '+lost);else optAlone(p,el('p','These settings could not be read. '+lost),jobRowOf(jobButton('Try again',()=>loadOptions(k),'options again')));setSums();return}
 // A press whose answer was lost shows here as saved. What was typed after it stays.
 const late=[]
 for(const [j,q] of Object.entries(opt.parts)){
  const o=OPTIONS[j];if(!q.unsure||d.problem||o.key(o.held(d))!==q.unsure)continue
  const t=o.value(q),was=o.held(opt.data),back=q.undoing;if(back||t.value&&o.key(t.value)===q.unsure)late.push([j,!back&&was?{value:was,revision:d.revision}:null])
  else{q.unsure='';q.undoing=false;opt.data={...opt.data,...optPiece(j,d)};q.before=null;optSay(j,'Your earlier press was saved after all. What you changed since is not. Press Save to keep it too, or Put back to see what Atlas holds.')}
 }
 for(const [j,before] of late){const q=opt.parts[j];q.unsure='';q.undoing=false;q.before=before;opt.data={...opt.data,...optPiece(j,d)}}
 const typed=Object.keys(opt.parts).filter(j=>!late.some(([l])=>l===j)&&optTyped(j))
 optHeld(d);for(const k of Object.keys(opt.parts)){if(!typed.includes(k))fillOption(k,late.some(([l])=>l===k));else optButtons(k)}
 for(const [j,before] of late)optSay(j,before?'Your earlier press was saved after all.':'Your earlier press was kept after all.')
 setSums()
 lookWanted()
}
function optAlone(p,...n){const held=p.box.contains(document.activeElement);p.box.replaceChildren(...n);if(held&&document.activeElement===document.body)jobFocus()}
// Drawn again only when it says something new, so that the keyboard stays where it is.
function fillOption(k,again){
 const d=opt.data,p=optPart(k),o=OPTIONS[k],now=JSON.stringify([d.problem,o.held(d),o.also(d)]);if(p.drawn===now&&!again)return;p.drawn=now
 if(d.problem){p.form=null;optAlone(p,el('p',flat(d.problem)+'. They are saved once where Atlas runs, before this page can change them.'));return}
 const held=p.box.contains(document.activeElement)&&(document.activeElement.key||'title'),said=p.said=el('p',''),wrong=p.wrong=el('p',''),bar=el('div','');p.buttons=el('div','')
 p.draft=o.draft(o.held(d));p.fields={};p.adds=[];p.unsure='';p.undoing=p.clash=false;p.form=el('div','');p.form.className='limitgroups';bar.className='limitbar';said.role=wrong.role='status';wrong.className='warn';bar.append(wrong,said,p.buttons)
 o.form(p,d);p.box.replaceChildren(el('p',o.intro),p.form,bar);p.first=optRaw(p);optButtons(k)
 if(held)([...p.box.querySelectorAll('.limitbar button,input')].find(b=>b.key===held)||jobTop())?.focus({preventScroll:true})
}
const OPTCLASH='The settings were changed elsewhere, so yours are not saved. Press Save to put yours in their place, or Put back to see what Atlas holds.'
const optSay=(k,t)=>{const p=opt.parts[k];if(p?.said)p.said.textContent=t||''}
function optTouch(k){const p=opt.parts[k];optSay(k,'');p.wrong.textContent='';optButtons(k)}
function optButtons(k){
 const p=opt.parts[k],typed=optTyped(k),save=jobButton('Save',()=>saveOption(k),'save'),key=p.buttons.contains(document.activeElement)&&document.activeElement.key;save.className='solid';save.ariaDisabled=String(!!p.busy||!typed)
 p.buttons.replaceChildren(save,...(p.before&&(!typed||p.undoing)?[jobButton('Undo',()=>saveOption(k,p.before.value),'undo')]:[]),...(typed?[jobButton('Put back',()=>optBack(k),'put')]:[]))
 if(key)([...p.buttons.children].find(b=>b.key===key)||save).focus({preventScroll:true})
}
// A page that was opened meanwhile is read once this one is done.
function optBusy(p,on){
 if(!on)for(const [k,q] of Object.entries(opt.parts))if(!q.form)loadOptions(k)
 p.busy=on;for(const n of p.form.querySelectorAll('input'))n.type==='checkbox'?n.disabled=on:n.readOnly=on
}
async function optBack(k){
 const p=opt.parts[k],current=session;if(p.busy)return
 if(!p.unsure){fillOption(k,true);return}
 optBusy(p,true);optSay(k,'Asking what Atlas holds…');const d=await api('job-search/options',undefined,false,15).catch(()=>null);if(current!==session)return
 optBusy(p,false);if(!d){optSay(k,'Atlas did not answer, so it is not known what it holds. Press Put back again.');return}
 optHeld(d);fillOption(k,true);optSay(k,'This is what Atlas holds.')
}
// back is what was held before the last save, when that is taken back.
async function saveOption(k,back){
 const p=opt.parts[k],o=OPTIONS[k],current=session;if(p.busy)return
 if(!back)for(const add of p.adds)if(add.field.value.trim()&&!add())return
 const t=back?{value:back}:o.value(p);if(!t.value){p.wrong.textContent=t.wrong;t.box.focus();return}
 if(!back&&!optTyped(k)){optSay(k,'Nothing has changed.');return}
 if(p.clash&&!back){p.clash=false;optSay(k,OPTCLASH);return}
 const was=o.held(opt.data),from=opt.data.revision,sent=o.key(t.value),earlier=p.unsure;p.wrong.textContent='';opt.asked=(opt.asked||0)+1;optBusy(p,true);optButtons(k);optSay(k,'Saving…');let r=null,failed=null,d=null
 try{r=await api('job-search/options/'+k,{revision:from,value:JSON.stringify(t.value)})}catch(e){failed=e}
 if(current!==session)return
 if(r||failed.status===409){d=await api('job-search/options',undefined,false,15).catch(()=>null);if(current!==session)return}
 optBusy(p,false)
 if(failed){
  const late=earlier&&d&&!d.problem&&o.key(o.held(d))===earlier
  if(d&&!d.problem){optHeld(d);p.unsure='';p.undoing=p.clash=false}
  if(failed.lost){p.unsure=sent;p.undoing=!!back}
  if(late&&sent===earlier){p.before=null;fillOption(k,true);optSay(k,'Your earlier press was saved after all.');return}
  optButtons(k);optSay(k,late?'Your earlier press was saved after all. What you changed since is not. Press Save to keep it too, or Put back to see what Atlas holds.':failed.lost?'Atlas did not answer. This may be saved or not. Press '+(back?'Undo':'Save')+' again, it counts once.':failed.status===409&&d?OPTCLASH:'Not saved. '+failed.message);return
 }
 settingsMoved(from,r.revision,opt);const next=d&&!d.problem?d:{...opt.data,revision:r.revision,...(k==='towns'?t.value:{local:t.value})};
 for(const [j,q] of Object.entries(opt.parts))if(j!==k&&q.before?.revision===from)q.before.revision=r.revision
 optHeld(next)
 p.before=back||!was?null:{value:was,revision:r.revision};fillOption(k,true);setSums();optSay(k,back?'Undone. It is as it was before.':o.saved)
}
// A list of words as on the page of the limits, for one of these pages.
const optList=(k,p,name,words,after,whole)=>limitList(name,words,after,{whole,busy:()=>p.busy,adds:p.adds,tried:()=>optTouch(k),typed:()=>optButtons(k)})
const optSet=(title,...n)=>{const f=el('fieldset','');f.append(el('legend',title),...n);return f}
function optTick(text,on,go){const l=el('label',''),n=el('input','');n.type='checkbox';n.checked=on;n.key='tick '+text;n.onchange=()=>go(n.checked);l.className='tick';l.append(n,text);return l}
function townForm(p,d){
 const list=el('div',''),lack=el('div',''),name=el('input',''),minutes=el('input',''),row=el('div',''),n1=el('label','Town'),n2=el('label','Minutes, one way');list.className='townlist';row.className='townadd'
 const draw=()=>list.replaceChildren(...p.draft.rows.map(r=>{
  const line=el('div',''),l=el('label',''),n=r.box=el('input',''),off=jobButton('×',()=>{if(p.busy)return;const i=p.draft.rows.indexOf(r);p.draft.rows.splice(i,1);draw();((p.draft.rows[i]||p.draft.rows.at(-1))?.box||name).focus();optTouch('towns')},'away '+r.name)
  line.className='townline';n.className='field';n.inputMode='numeric';n.autocomplete='off';n.maxLength=4;n.value=r.minutes;n.key='town '+r.name;n.ariaLabel='Minutes to '+r.name;n.oninput=()=>{r.minutes=n.value;optTouch('towns')};off.ariaLabel='Take away '+r.name;l.append(el('span',r.name),n,el('small','min'));line.append(l,off);return line}))
 const add=()=>{
  if(p.busy)return false
  const t=name.value.trim().replace(/\s+/g,' '),m=minutes.value.trim(),there=p.draft.rows.find(r=>r.name.toLowerCase()===t.toLowerCase());if(!t){name.focus();return false}
  if(there&&!m){there.box.focus();p.wrong.textContent='“'+there.name+'” is on the list already.';return false}
  if(!/^\d{1,4}$/.test(m)){optTouch('towns');p.wrong.textContent='“'+t+'” needs whole minutes.';minutes.focus();return false}
  if(there)there.minutes=m;else{p.draft.rows.push({name:t,minutes:m});p.draft.rows.sort((a,b)=>byName(a.name,b.name))}
  name.value=minutes.value='';draw();optTouch('towns');return true}
 for(const n of [name,minutes]){n.className='field';n.autocomplete='off';n.oninput=()=>optButtons('towns');n.onkeydown=e=>{if(e.key==='Enter'&&!e.isComposing){e.preventDefault();if(add())name.focus()}}}
 name.maxLength=80;name.key='field town';minutes.maxLength=4;minutes.inputMode='numeric';minutes.key='field minutes';add.field=name;p.adds.push(add);n1.append(name);n2.append(minutes);row.append(n1,n2,jobButton('Add the town',()=>{if(add())name.focus()},'add town'))
 lack.className='chips';lack.append(...d.missing.map(m=>jobButton(flat(m.town)+', '+many(m.jobs,'job'),()=>{if(p.busy)return;name.value=flat(m.town);optButtons('towns');minutes.focus()},'lack '+m.town)))
 draw();p.form.append(optSet('Add a town',...(d.missing.length?[el('p','These towns are named by open jobs and are not on your list. Press one, then type its minutes.'),lack]:[]),row,optTick('A town that is not on the list counts as too far',p.draft.far,on=>{p.draft.far=on;optTouch('towns')})),
  optSet(many(p.draft.rows.length,'town')+' on your list',el('p','Your furthest drive is '+many(d.furthest,'minute')+', under Your limits. A town beyond it is left out.'),list))
}
function localForm(p,d){
 const kinds=el('div',''),row=el('div',''),more=el('div',''),name=el('input',''),l=el('label','Another kind of work'),open=new Set();kinds.className='kindlist';row.className='limitrow';more.className='limitadd'
 for(const [k,label,cents] of [['hourly_floor','Your lowest, $ an hour',true],['hourly_good','Good pay, $ an hour',true],['commute_max','Furthest drive, minutes',false]]){
  const l=el('label',label),n=el('input',''),v=p.draft.numbers[k];n.key='field '+k;n.className='field';n.inputMode=cents?'decimal':'numeric';n.autocomplete='off';n.maxLength=12;n.value=cents&&/^\d+\.\d$/.test(v)?v+'0':String(v);n.oninput=()=>optTouch('local');l.append(n);row.append(l);p.fields[k]={box:n,name:label.split(',')[0],cents}
 }
 const draw=()=>{const typed=new Map(p.adds.filter(a=>a.kind).map(a=>[a.kind,a.field.value]));p.adds.splice(0,p.adds.length,...p.adds.filter(a=>!a.kind));kinds.replaceChildren(...p.draft.kinds.map(k=>{
  const box=el('details',''),s=el('summary',''),said=()=>{s.textContent=k.name+', '+many(k.titles.length,'title')+(k.on?'':', switched off')},from=p.adds.length;s.key='kind '+k.name;box.open=open.has(k);box.ontoggle=()=>{box.open?open.add(k):open.delete(k)}
  box.append(s,optTick('Look for these',k.on,on=>{k.on=on;said();optTouch('local')}),optList('local',p,'Add a title to '+k.name,()=>k.titles,said),jobButton('Take this kind away',()=>{if(p.busy)return;p.draft.kinds.splice(p.draft.kinds.indexOf(k),1);draw();(kinds.querySelector('summary')||name).focus();optTouch('local')},'away '+k.name))
  for(const a of p.adds.slice(from)){a.kind=k;a.field.value=typed.get(k)||''}
  said();return box}))}
 const add=()=>{
  if(p.busy)return false
  const t=name.value.trim().replace(/\s+/g,' '),there=p.draft.kinds.find(k=>k.name.toLowerCase()===t.toLowerCase());if(!t)return false
  name.value='';if(!there)p.draft.kinds.push({name:t,titles:[],on:true});const k=there||p.draft.kinds.at(-1);open.add(k);draw();optTouch('local');[...kinds.querySelectorAll('input')].find(n=>n.key==='field Add a title to '+k.name)?.focus();return true}
 name.className='field';name.maxLength=80;name.autocomplete='off';name.key='field kind';name.oninput=()=>optButtons('local');name.onkeydown=e=>{if(e.key==='Enter'&&!e.isComposing){e.preventDefault();add()}};add.field=name;p.adds.push(add);l.append(name);more.append(l,jobButton('Add a kind',add,'add kind'));draw()
 const state=d.local_problem?flat(d.local_problem)+' Saving this page starts it anew.':d.local?'':'Atlas looks for no local jobs yet. Give the pay, the drive and one kind of work with its titles, and save.'
 p.form.append(...(state?[optSet('Not looked for yet',el('p',state))]:[]),optSet('Pay and drive',el('p','A job that does not state its pay stays. Your furthest drive under Your limits, '+many(d.furthest,'minute')+', counts here too.'),row,optTick('Part-time jobs count too',p.draft.part_time,on=>{p.draft.part_time=on;optTouch('local')})),
  optSet('Kinds of work',el('p','A job is kept when its title has one of these words. Switch every kind off to look for none.'),kinds,more),
  optSet('Words that leave a title out',...(d.patterns?[el('p',many(d.patterns,'more rule')+(d.patterns===1?' is a pattern and stays as it is.':' are patterns and stay as they are.'))]:[]),optList('local',p,'Add a word',()=>p.draft.leave_out)),
  optSet('Employers to leave out here',el('p','Only for local jobs. Hidden employers are left out everywhere.'),optList('local',p,'Add an employer',()=>p.draft.companies,null,true)))
}
// The employers whose jobs are never picked. Each stands on an answer, so showing one again can be undone by hiding it again.
function hiddenBox(){
 if(hid.box)return hid.box
 const q=hid,row=el('div',''),told=el('div',''),l=el('label','Employer to hide');q.box=el('div','');q.box.className='jobplaces hiddenlist';q.told=told;q.said=el('p','');q.said.role='status';q.undo=el('span','');q.list=el('div','');q.name=el('input','');told.className='jobtold quiet';told.append(q.said,q.undo)
 q.name.className='field';q.name.maxLength=200;q.name.autocomplete='off';q.name.key='field hide';const go=()=>{const n=q.name.value.trim();if(!n){q.name.focus();return}hideEmployer(n,true,true)};q.name.onkeydown=e=>{if(e.key==='Enter'&&!e.isComposing){e.preventDefault();go()}}
 l.append(q.name);row.className='limitadd';row.append(l,jobButton('Hide',go,'hide'));q.list.append(el('p','Reading the list…'))
 q.box.append(told,applyPart('Hidden employers',el('p','Their jobs are never picked for you. They stay under All jobs, marked as hidden.'),q.list),applyPart('Hide another one',row));return q.box
}
async function loadHidden(){
 const current=session,mine=hid.asked=(hid.asked||0)+1;let d=null,lost='';hiddenBox()
 try{d=await api('job-search/hidden',undefined,false,15)}catch(e){lost=e.message}
 if(current!==session||mine!==hid.asked)return false
 if(!d&&hid.data){hiddenSay('The list could not be read again. '+lost);return false}
 const now=JSON.stringify(d);if(d&&now===hid.drawn)return true
 hid.data=d;hid.drawn=now;const held=hid.list.contains(document.activeElement)&&document.activeElement,at=held?[...hid.list.querySelectorAll('button')].indexOf(held):-1
 hid.list.replaceChildren(...(!d?[el('p','The list could not be read. '+lost),jobRowOf(jobButton('Try again',loadHidden,'hidden again'))]:d.employers.length?d.employers.map(e=>{
  const r=el('div',''),t=el('div',''),b=jobButton('Show again',()=>hideEmployer(e.name,false),'show '+e.name);r.className='placeline';b.ariaLabel='Show '+flat(e.name)+' again';t.append(el('b',flat(e.name)),el('small','Hidden on '+dayOf(e.since)+' · '+(e.jobs?many(e.jobs,'job')+' of the list':'no job of the list now')));r.append(t,b);return r}):[el('p','No employer is hidden.')]))
 if(held){const all=[...hid.list.querySelectorAll('button')];(all[Math.min(at,all.length-1)]||hid.name).focus({preventScroll:true})}
 setSums()
 return !!d
}
function hiddenSay(text,undo){hid.said.textContent=text;hid.told.className='jobtold'+(text?'':' quiet');hid.undo.replaceChildren(...(undo?[jobButton('Undo',undo,'undo hidden')]:[]))}
// It says how things are to be and not what to change, so every press is a request of its own and none can count twice.
async function hideEmployer(name,hide,typed){
 if(hid.busy)return
 const current=session,n='“'+clipped(flat(name))+'”';hid.busy=true;hiddenSay('Saving…');let r=null,failed=null
 try{r=await api('job-search/hidden',{employer:name,hide},true)}catch(e){failed=e}
 if(current!==session)return
 const read=await loadHidden();if(current!==session)return
 hid.busy=false
 if(failed)hiddenSay(failed.lost?'Atlas did not answer. '+n+(read?' stands below as Atlas holds it now.':' may be changed or not. Press again, it counts once.'):'Not saved. '+failed.message)
 else{if(typed&&hid.name.value.trim()===name)hid.name.value='';hiddenSay(!r.changed?n+(hide?' was hidden already.':' was not hidden.'):n+(hide?' is hidden.':' is shown again.'),r.changed?()=>hideEmployer(name,!hide):null);loadJobs();loadHunt()}
 if(document.activeElement===document.body)(hid.undo.querySelector('button')||hid.name).focus({preventScroll:true})
}
function forgetOptions(){
 const asked=(opt.asked||0)+1,listed=(hid.asked||0)+1;for(const p of Object.values(opt.parts))p.box.replaceChildren();opt.data=null;opt.parts={};opt.asked=asked
 hid.box?.replaceChildren();for(const k in hid)delete hid[k];hid.asked=listed
}
