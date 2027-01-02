// The owner's limits on one page (JOB-13): pay, drive, years and titles. job_limits.py checks and keeps them.
// What is typed stays until it is saved, put back or the owner signs out, whatever the page reads in between.
const lim={}
const LIMITGROUPS=[
 ['Pay a year','A job that does not state its pay always stays.',[['pay_floor','Your lowest, $'],['pay_target','What you hope for, $']]],
 ['Drive, one way','In minutes, by the towns on your list. A remote job has none.',[['commute_ideal','Near, minutes'],['commute_acceptable','Fine, minutes'],['commute_max','Furthest, minutes']]],
 ['Years of experience','A job that does not state its years always stays.',[['years_stretch','A stretch above, years'],['years_max','The most asked, years'],['experience','You have, years']]]]
const LIMITLEFT={limit_pay:'pay',limit_years:'years',limit_drive:'drive',limit_title:'title'}
const limitWords=l=>[...l].map(w=>w.toLowerCase()).sort()
// The same limits read the same, in whatever order the words were added.
const limitKey=l=>JSON.stringify([LIMITGROUPS.flatMap(([,,f])=>f.map(([k])=>l[k]??null)),limitWords(l.leave_out),Object.entries(l.look_for).map(([k,v])=>[k,limitWords(v)])])
const limitDraft=l=>({...l,leave_out:[...l.leave_out],look_for:Object.fromEntries(Object.entries(l.look_for).map(([k,v])=>[k,[...v]]))})
// The numbers are read as they are typed, with or without a comma. A field that holds no number is named.
function limitTyped(){
 const out=limitDraft(lim.draft)
 for(const [k,{box,name}] of Object.entries(lim.fields)){const t=box.value.replace(/[$,\s]/g,'');if(!/^\d{1,7}$/.test(t))return {wrong:'“'+name+'” needs a whole number.',box};out[k]=Number(t)}
 return {limits:out}
}
// A word that was typed and not added yet is a change too.
const limitsChanged=()=>{if(!lim.draft)return false;if(lim.unsure)return true;if(lim.adds.some(a=>a.field.value.trim()))return true;const t=limitTyped();return !t.limits||limitKey(t.limits)!==limitKey(lim.data.limits)}
function limitBox(){
 if(!lim.box){lim.box=el('div','');lim.box.className='joblimits';lim.box.append(el('p','Reading your limits…'));loadLimits()}
 return lim.box
}
function jobTitle(text){const t=el('h3',text);t.className='jobtitle';t.tabIndex=-1;t.key='title';return t}
// Opened again, it shows what Atlas holds now, unless something is typed.
const readLimits=()=>{if(lim.data&&!limitsChanged()&&!lim.busy)loadLimits()}
// While a save is under way nothing can be typed that it would lose. The fields keep the focus, so that no key goes elsewhere.
function limitBusy(on){lim.busy=on;for(const n of lim.form.querySelectorAll('input'))n.readOnly=on}
// What Atlas holds now. A save can be taken back only while nothing else was saved after it.
function limitHeld(d){if(lim.before&&d.revision!==lim.before.revision)lim.before=null;lim.data=d;lim.unsure=null;lim.undoing=false}
async function loadLimits(){
 const current=session,mine=lim.asked=(lim.asked||0)+1
 try{const d=await api('job-search/limits',undefined,false,15);if(current!==session||mine!==lim.asked||lim.busy||limitsChanged())return
  // The same again is not drawn again: a second answer must not rebuild a field just as the owner types into it.
  if(lim.said&&JSON.stringify(d)===JSON.stringify(lim.data)){if(lim.said.textContent.startsWith('Not read again'))limitSay('');return}
  limitHeld(d);fillLimits()}
 catch(e){
  if(current!==session||mine!==lim.asked)return
  if(lim.data)limitSay('Not read again. '+e.message)
  else lim.box.replaceChildren(el('p','Your limits could not be read. '+e.message),jobButton('Try again',loadLimits))
  setSums()
 }
}
function fillLimits(){
 clearTimeout(lim.timer);lim.tried=(lim.tried||0)+1
 const d=lim.data,held=lim.box.contains(document.activeElement)&&(document.activeElement.key||'title')
 if(!d.limits)lim.box.replaceChildren(el('p',flat(d.problem)+'. They are saved once where Atlas runs, before this page can change them.'))
 else{
  lim.draft=limitDraft(d.limits);lim.fields={};lim.adds=[]
  const form=lim.form=el('div',''),said=lim.said=el('p',''),effect=lim.effect=el('p',''),bar=el('div',''),buttons=lim.buttons=el('div','')
  form.className='limitgroups';bar.className='limitbar';said.role='status';effect.role='status'
  for(const [name,note,fields] of LIMITGROUPS){
   const f=el('fieldset',''),row=el('div','');row.className='limitrow';f.append(el('legend',name),el('p',note),row)
   for(const [k,label] of fields){
    if(d.limits[k]==null)continue
    const l=el('label',label),n=el('input','');n.key='field '+k;n.className='field';n.inputMode='numeric';n.autocomplete='off';n.maxLength=12;n.value=d.limits[k].toLocaleString('en-US');n.oninput=limitTry;l.append(n);row.append(l);lim.fields[k]={box:n,name:label.split(',')[0]}
   }
   form.append(f)
  }
  const out=el('fieldset','');out.append(el('legend','Words that leave a title out'),el('p','A job with one of these in its title is left out, unless it is part of a title you look for. The exceptions in your settings still count, such as senior where a job asks for few years.'+(d.patterns?' '+many(d.patterns,'more rule')+' for titles '+(d.patterns===1?'is a pattern and stays as it is.':'are patterns and stay as they are.'):'')),limitList('Add a word',()=>lim.draft.leave_out))
  const look=el('fieldset','');look.append(el('legend','Titles you look for'),el('p','From the next fetch a new posting is kept when its title has one of these. One that a word above left out comes back at once.'))
  for(const k of Object.keys(lim.draft.look_for)){const box=el('details',''),s=el('summary',''),said=()=>s.textContent=k+', '+many(lim.draft.look_for[k].length,'title');said();box.append(s,limitList('Add a title to '+k,()=>lim.draft.look_for[k],said));look.append(box)}
  form.append(out,look);bar.append(effect,said,buttons)
  lim.box.replaceChildren(el('p','These decide what is picked for you, at once. New postings are judged by them from the next fetch, and the ratings of fetched ones are worked out again then. What is left out stays under All jobs.'),form,bar)
  limitEffect(d.effect);limitButtons();roleWanted()
 }
 setSums()
 if(held)([...lim.box.querySelectorAll('.limitbar button,input')].find(b=>b.key===held)||jobTop())?.focus({preventScroll:true})
}
// A list of words, each of which one press takes away, and a field to add to it.
// page: whose list this is, when it is not the limits' own (JOB-26).
function limitList(name,words,after,page={busy:()=>lim.busy,adds:lim.adds,tried:limitTry,typed:limitButtons}){
 const box=el('div',''),chips=el('div',''),row=el('div',''),l=el('label',name),n=el('input','')
 n.key='field '+name
 chips.className='chips';row.className='limitadd';n.className='field';n.maxLength=80;n.autocomplete='off';l.append(n)
 const draw=()=>{after?.();chips.replaceChildren(...words().map((w,i)=>{const b=jobButton(w,()=>{if(page.busy())return;words().splice(i,1);draw();(chips.children[Math.min(i,chips.children.length-1)]||n).focus();page.tried()}),x=el('span','×');x.ariaHidden='true';b.append(x);b.ariaLabel='Take away '+w;return b}))}
 const add=()=>{
  if(page.busy())return false
  const given=(page.whole?[n.value]:n.value.split(',')).map(w=>w.trim().replace(/\s+/g,' ')).filter(Boolean);n.value='';if(!given.length)return false
  for(const w of given)if(!words().some(h=>h.toLowerCase()===w.toLowerCase()))words().push(w)
  draw();page.tried();return true}
 n.onkeydown=e=>{if(e.key==='Enter'&&!e.isComposing){e.preventDefault();add()}}
 add.field=n;n.oninput=page.typed;page.adds.push(add);row.append(l,jobButton('Add',()=>{add();n.focus()}));row.lastChild.ariaLabel=name;box.append(chips,row);draw();return box
}
const limitSay=text=>{if(lim.said)lim.said.textContent=text||''}
function limitEffect(e,wrong){
 const out=e?Object.entries(e.left):[],all=e?out.reduce((n,[,v])=>n+v,e.stay+e.answers):0
 lim.effect.className=wrong?'warn':'';lim.effect.textContent=wrong||(!all?'No job is worth a look right now, so nothing changes for the picks.':e.stay+' of '+many(all,'job')+' worth a look '+(e.stay===1?'stays':'stay')+'.'+(all>e.stay?' Left out: '+[...out.map(([k,n])=>n+' by '+LIMITLEFT[k]),...(e.answers?[e.answers+' by your earlier answers']:[])].join(', ')+'.':''))
}
function limitButtons(){
 const changed=limitsChanged(),save=jobButton('Save',saveLimits,'save'),key=lim.buttons.contains(document.activeElement)&&document.activeElement.key;save.className='solid';save.ariaDisabled=String(!!lim.busy||!changed)
 // An Undo whose answer was lost can be pressed again.
 const undo=lim.before&&(!changed||lim.undoing)?[jobButton('Undo',()=>saveLimits(lim.before.limits),'undo')]:[]
 lim.buttons.replaceChildren(save,...undo,...(changed?[jobButton('Put back',putBack,'put')]:[]))
 if(key)([...lim.buttons.children].find(b=>b.key===key)||save).focus({preventScroll:true})
}
// After a press whose answer was lost, only Atlas knows what it holds.
async function putBack(){
 if(lim.busy)return
 if(lim.unsure){
  const current=session;limitBusy(true);limitSay('Asking what Atlas holds…');limitButtons()
  const d=await api('job-search/limits',undefined,false,15).catch(()=>null);if(current!==session)return
  limitBusy(false);if(!d){limitButtons();limitSay('Atlas did not answer, so it is not known which limits it holds. Press Put back again.');return}
  limitHeld(d);fillLimits();limitSay('This is what Atlas holds.');return
 }
 fillLimits();limitSay('')
}
// Every change is tried, so that the owner sees what it does before it is saved.
function limitTry(){
 limitSay('');limitButtons();clearTimeout(lim.timer);const mine=lim.tried=(lim.tried||0)+1,current=session,old=()=>current!==session||mine!==lim.tried
 lim.timer=setTimeout(async()=>{
  const t=limitTyped();if(!t.limits)return limitEffect(null,t.wrong)
  try{const e=await api('job-search/limits/try',{limits:JSON.stringify(t.limits)},true,15);if(!old())limitEffect(e)}
  catch(e){if(!old())limitEffect(null,e.lost?'What this changes is not known, because Atlas did not answer.':e.message)}
 },400)
}
// back is the limits before the last save, when that is taken back.
async function saveLimits(back){
 if(lim.busy)return
 back=back?.leave_out?back:null
 if(!back)for(const add of lim.adds)add()
 clearTimeout(lim.timer)
 const t=back?{limits:back}:limitTyped(),current=session;if(!t.limits){limitEffect(null,t.wrong);t.box.focus();return}
 if(!lim.unsure&&limitKey(t.limits)===limitKey(lim.data.limits)){limitSay('Nothing has changed.');return}
 const before={limits:{...lim.data.limits,title_rules:lim.data.title_rules}},earlier=lim.unsure,{title_rules,...plain}=t.limits;lim.asked++;limitBusy(true);limitButtons();limitSay('Saving…');let failed=null,now=null,read=null
 try{const r=await api('job-search/limits',{revision:lim.data.revision,limits:JSON.stringify(t.limits)});before.revision=r.revision;settingsMoved(lim.data.revision,r.revision,lim);now={...lim.data,revision:r.revision,limits:plain,title_rules:title_rules||null}}catch(e){failed=e}
 if(current!==session)return
 if(!failed||failed.status===409){read=await api('job-search/limits',undefined,false,15).catch(()=>null);if(current!==session)return;now=read||now}
 limitBusy(false)
 if(failed){
  // What was typed stays. The next press sends the same request again, or stands on what Atlas holds now.
  const late=failed.status===409&&now?.limits&&limitKey(now.limits)===earlier
  if(now?.limits)limitHeld(now)
  if(failed.lost){lim.unsure=limitKey(t.limits);lim.undoing=!!back}
  limitButtons();limitSay(late?'Your earlier press was saved after all. What you changed since is not. Press Save to keep it too, or Put back to see what Atlas holds.':failed.lost?'Atlas did not answer. Your limits may be saved or not. Press '+(back?'Undo':'Save')+' again, it counts once.':failed.status===409&&now?.limits?'The limits were changed elsewhere, so yours are not saved. Press Save to put yours in their place, or Put back to see what Atlas holds.':'Not saved. '+failed.message);if(!failed.lost)roleWanted();return
 }
 const want=roles.want;roles.want=null      // a title pressed during the save goes in after the save is said, so that “Saved” never seems to cover it
 lim.before=back||!before.limits.title_rules?null:before;limitHeld(now);fillLimits();if(!read)limitTry();limitSay(back?'Undone. Your limits are as they were before.':'Saved. The picks follow these limits now.');roles.want=want;roleWanted();loadJobs()
}
function forgetLimits(){clearTimeout(lim.timer);const asked=(lim.asked||0)+1,tried=(lim.tried||0)+1;lim.box?.replaceChildren();for(const k in lim)delete lim[k];Object.assign(lim,{asked,tried})}
