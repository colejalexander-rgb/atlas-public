// Drafts for one application, from the owner's own facts (JOB-24), and the weekly look at where the hunt is going (JOB-25).
// job_drafts.py decides what may be sent and marks what the facts do not say. Atlas never sends an application.
const drafts={asked:0,typed:new Map(),open:new Set()}
const DRAFTMARKS={number:w=>'the number '+w,name:w=>'the name '+w,paper:w=>w+', a degree or licence',more:w=>'“'+w+'”, which claims more',soft:w=>'“'+w+'” was left out',source:w=>w?'a line that is not there':'it names no line of yours'}
const draftZone=()=>Intl.DateTimeFormat().resolvedOptions().timeZone
const draftTick=(text,on,key)=>{const l=el('label',''),n=el('input','');n.type='checkbox';n.checked=on;n.key=key;l.className='tick';l.append(n,el('span',text));l.tick=n;return l}
const draftField=(text,kind,key,most,value='',rows=4)=>{const l=el('label',text),n=el(kind,'');n.className='field';n.key=key;n.autocomplete='off';if(most)n.maxLength=most;if(kind==='textarea')n.rows=rows;n.value=value;l.append(n);l.field=n;return l}
// What was shown is no longer what would be sent.
const draftStale=()=>{const b=drafts.box;if(b){b.shown.replaceChildren();b.looked=null;b.look=false;draftGo(b)}}
const draftGo=b=>{b.go.disabled=!!b.data?.why||!!b.look}
const UNREAD='Saved, but it could not be read again. Refresh to see it.',GAP='[left out]'
const draftText=(text,name)=>{const n=el('pre',text);n.tabIndex=0;n.role='region';n.ariaLabel=name;return n}
// One press at a time. What went wrong is said where the press was.
async function draftDo(said,words,work){
 if(drafts.busy){said.textContent='The last press is not done yet. Try again in a moment.';return}
 const current=session;drafts.busy=true;said.textContent=words
 try{const done=await work();if(current===session)said.textContent=done||''}
 catch(e){if(current===session)said.textContent=e.lost?e.message:'Not done. '+e.message}
 finally{if(current===session)drafts.busy=false}
}

// ─── On the page for applying ────────────────────────────────────────────────
function draftBox(){
 const id=applying.id,held=drafts.box?.job===id&&drafts.box
 if(held)return held
 const box=drafts.box=applyPart('Draft it from your own facts');box.job=id;box.said=el('p','');box.said.role='status';box.state=el('div','');box.form=el('div','');box.shown=el('div','');box.made=el('div','');for(const n of [box.state,box.form,box.shown,box.made])n.className='draftpart'
 const typed=drafts.typed.get(id)||{questions:'',letter:true};drafts.typed.set(id,typed)
 const ask=draftField('Questions on the form, one on each line','textarea','draft questions',20000,typed.questions),letter=draftTick('Also a cover letter',typed.letter,'draft letter');ask.field.oninput=()=>{typed.questions=ask.field.value;draftStale()};letter.tick.onchange=()=>{typed.letter=letter.tick.checked;draftStale()}
 // Its own list of resumes, as only those with their text here can be used. It starts with the one chosen above.
 const pick=draftField('Resume to draft from','select','draft resume');box.pick=pick;pick.field.ariaLabel='Resume to draft from';pick.field.onchange=()=>{typed.resume=pick.field.value;draftStale()}
 const given=()=>{const r=[...applying.box.querySelectorAll('select')].find(n=>n.key==='resume'),above=r?.value===UNNAMED?(applyOwn().other||'').trim():r?.value,name=typed.resume||(box.over.texts.includes(above)?above:'');return {questions:typed.questions,letter:typed.letter,...(name&&{resume:name})}},path='job-search/drafts/postings/'+encodeURIComponent(id)
 box.go=jobButton('Ask for a draft',()=>draftDo(box.said,'Asking…',async()=>{try{await api(path,{...given(),...(box.looked&&{looked:box.looked})})}// After a refusal of what was shown, the owner looks again before asking.
  catch(e){if(e.status===409&&box.looked){draftStale();box.look=true;draftGo(box)}throw e}draftStale();return await loadDraft()===false?'Asked for. It could not be read again yet.':'Asked for. It appears here once it is written.'}),'draft ask');box.go.className='solid'
 const show=jobButton('Show what would be sent',()=>draftDo(box.said,'Reading…',async()=>{const asked=JSON.stringify(given()),d=await api(path+'/preview',given(),true,15),held=d.form.filter(q=>!q.sent&&!q.shared),along=d.form.filter(q=>q.shared),names=l=>l.map(q=>'“'+clipped(q.question)+'”').join(', ');if(drafts.box!==box)return
  if(JSON.stringify(given())!==asked)return 'You changed something meanwhile. Press it again.'
  box.looked=d.looked;box.look=false;draftGo(box);box.shown.replaceChildren(el('h5','The exact text, made from the resume '+resumeName(d.resume)),...(held.length?[el('p','Not sent: '+held.map(q=>'“'+clipped(q.question)+'” ('+(q.saved?'your saved answer is used':'yours alone to answer')+')').join(', ')+'.')]:[]),...(along.length?[el('p','Your saved answer to '+names(along)+' is used, and goes along as a fact, as you allowed.')]:[]),draftText(d.about+'\n\n'+d.text,'The exact text'));return 'This was only shown. Nothing was sent.'}),'draft show')
 box.form.append(el('p','Paste the questions of the form. Those about pay, permission to work or you as a person stay with you.'),pick,ask,letter,jobRowOf(box.go,show))
 box.state.append(el('p','Reading…'));box.append(box.state,box.form,box.said,box.shown,box.made);box.form.hidden=true
 return box
}
async function loadDraft(){
 const current=session,mine=++drafts.asked,id=applying.id,old=()=>current!==session||mine!==drafts.asked||jobs.view!=='apply'||applying.id!==id;let d,s
 try{[s,d]=await Promise.all([api('job-search/drafts',undefined,false,15),api('job-search/drafts/postings/'+encodeURIComponent(id),undefined,false,15)])}
 catch(e){if(!old()){const b=draftBox();if(!b.drawn)b.state.replaceChildren(el('p','Your drafts could not be read. '+e.message),jobRowOf(jobButton('Try again',loadDraft,'draft again')))}return false}
 if(old())return
 const now=JSON.stringify([s,d]),box=draftBox();if(now===box.drawn)return
 box.drawn=now;box.data=d;box.over=s;if(box.waits&&d.drafts[0]?.state==='done')box.said.textContent='The draft is here. Read every part.'
 box.waits=['waiting','asking'].includes(d.drafts[0]?.state);drawDraft()
}
function drawDraft(){
 const box=drafts.box,{data:d,over:s}=box,on=document.activeElement,held=box.contains(on)&&on.key,ready=s.agreed_epoch&&s.texts.length,typed=drafts.typed.get(box.job),under=d.drafts.some(x=>['waiting','asking'].includes(x.state))
 box.state.replaceChildren(...(!ready?[el('p','Atlas can draft changes to your resume, answers and a cover letter from what you wrote about yourself. '+(s.texts.length?'You have not said yes to what is sent.':'It does not have the text of a resume yet.')),jobRowOf(jobButton('Set up drafting',()=>openJobSettings('drafting'),'draft setup'))]:
  [el('p',d.why?dotted(d.why):many(d.left.today,'draft')+' left today, '+d.left.week+' this week.')]))
 // Before the yes the exact text can be read, and not asked for.
 box.form.hidden=!s.texts.length||under;if(typed.resume&&!s.texts.includes(typed.resume))typed.resume=''
 box.pick.hidden=s.texts.length<2;box.pick.field.replaceChildren(option('','The one chosen above, or else the closest'),...s.texts.map(n=>option(n,resumeName(n))));box.pick.field.value=typed.resume||''
 draftGo(box)
 const [first,...rest]=d.drafts,older=el('details',''),h=el('summary','Earlier drafts ('+rest.length+')');h.key='draft older';older.open=drafts.open.has('older');older.ontoggle=()=>older.open?drafts.open.add('older'):drafts.open.delete('older');older.append(h,...rest.flatMap(draftShown))
 box.made.replaceChildren(...(first?draftShown(first):[]),...(rest.length?[older]:[]))
 if(held&&(!box.contains(document.activeElement)||!document.activeElement.checkVisibility())){const h=box.querySelector('h4'),all=[...box.querySelectorAll('button,textarea,summary')].filter(n=>n.checkVisibility()&&!n.disabled),part=/^(?:words|save|leave|keep|back|copy|change) (\d+ \d+)$/.exec(held)?.[1];h.tabIndex=-1;(all.find(n=>n.key===held)||part&&(all.find(n=>n.key==='copy '+part)||all.find(n=>n.key==='change '+part))||h).focus({preventScroll:true})}
}
const draftFinal=p=>p.mine??p.text
// The exact text of one draft, read when the owner asks for it.
function draftSent(x){
 const seen=drafts.sent?.get(x.draft),waits=x.state==='waiting',b=jobButton(seen?'Hide the text':waits?'Show what will be sent':'Show what was sent',()=>draftDo(drafts.box.said,'Reading…',async()=>{
  const all=drafts.sent??=new Map();if(seen)all.delete(x.draft);else{const d=await api('job-search/drafts/runs/'+x.draft,undefined,false,15);all.set(x.draft,d.about+'\n\n'+d.text)}
  drawDraft()}),'sent '+x.draft)
 return [jobRowOf(b),...(seen?[draftText(seen,'The exact text of this draft')]:[])]
}
function draftShown(x){
 const said=drafts.box.said,when=moment(x.at_epoch)
 if(x.state==='waiting')return [el('p','A draft was asked for '+when+' and waits for the agents’ loop.'+(x.why?' '+dotted(x.why):'')),jobRowOf(jobButton('Withdraw it',()=>draftDo(said,'Withdrawing…',async()=>{await api('job-search/drafts/runs/'+x.draft+'/withdraw',{},true);return await loadDraft()===false?'Withdrawn. It does not count. The page could not be read again yet.':'Withdrawn. It does not count.'}),'withdraw '+x.draft)),...draftSent(x)]
 if(x.state==='asking')return [el('p','Claude is writing this draft now.'),...draftSent(x)]
 const by=el('p',(x.simulated?'Written by the pretend AI, only to try this out. Do not send it.':'Written by '+(x.answered_by||'Claude')+'.')+' From the resume '+resumeName(x.resume)+', '+when+'.'+(x.older?' You changed your facts since.':''))
 if(x.simulated)by.className='draftwarn'
 if(x.state!=='done')return [el('p','The draft of '+when+' '+(x.state==='failed'?'could not be used. ':'did not come back for sure. ')+(x.why?dotted(x.why):'')),...draftSent(x)]
 const of=k=>x.parts.filter(p=>p.kind===k),letter=of('letter'),name=drafts.box.data.name,out=[by]
 if(x.parts.some(p=>!p.ready))out.push(el('p','A part with a mark says something your facts do not. You can copy it once you changed or confirmed it.'))
 for(const [title,parts] of [['Changes to your resume',of('change')],['Answers',of('answer')],['Cover letter',letter]])if(parts.length)out.push(el('h5',title),...parts.map(p=>draftPiece(x,p)))
 if(letter.length>0){const all=letter.filter(p=>draftFinal(p)||!p.settled),ok=all.length&&all.every(p=>p.ready),whole=el('pre','Hello,\n\n'+all.map(draftFinal).join('\n\n')+'\n\nThank you\n'+name),b=jobButton('Copy the whole letter',()=>{whole.hidden=false;return applyCopy(whole.textContent,whole,'The letter')},'copy letter '+x.draft);whole.hidden=true;b.disabled=!ok;out.push(jobRowOf(b));if(ok)out.push(whole);if(!ok)out.push(el('p','The whole letter can be copied once each part is settled.'))}
 if(x.lacks.length){const u=el('ul','');u.append(...x.lacks.map(t=>el('li',t)));out.push(el('h5','The job asks for this, and your facts do not say it'),u)}
 out.push(...draftSent(x));return out
}
function draftPiece(x,p){
 const row=el('div',''),said=drafts.box.said,key=x.draft+' '+p.n,text=el('p',draftFinal(p)||(p.yours?'Yours alone to answer. Nothing was drafted.':'Nothing was drafted.')),go=[];row.className='draftpiece'
 const settle=(t,words)=>draftDo(said,'Saving…',async()=>{let done
  try{done=await api('job-search/drafts/runs/'+x.draft+'/settle',{revision:x.revision,n:p.n,text:t})}
  catch(e){if(e.status!==409)throw e;const read=await loadDraft();throw Error('This draft was changed elsewhere. '+(read===false?'It could not be read again yet.':'It is shown as it is now.')+' What you typed is kept.')}
  // Shown at once, so that a reading that fails cannot bring the older words back. Words typed meanwhile stay.
  // A reading during the save may have replaced both.
  x=drafts.box.data.drafts.find(o=>o.draft===x.draft)||x;p=x.parts.find(o=>o.n===p.n)||p;x.revision=Math.max(x.revision,done.revision);Object.assign(p,{mine:t,settled:t!==null,ready:!!draftFinal({...p,mine:t})&&!draftFinal({...p,mine:t}).includes(GAP)&&(t!==null||!p.marks.length)})
  const more=t!==null&&drafts.typed.has(key)&&drafts.typed.get(key)!==t;if(!more)drafts.typed.delete(key)
  drafts.box.drawn='';drawDraft();const read=await loadDraft();return read===false?UNREAD:more?'Saved. What you typed meanwhile is not saved yet.':words})
 text.className=draftFinal(p)?'drafttext':'none'
 if(p.question)row.append(el('b',p.question))
 if(p.kind==='change'){const was=el('p',p.was);was.className='draftwas';row.append(el('small','Your line'),was,el('small','Instead'))}
 row.append(text)
 if(p.saved&&p.mine===null)row.append(el('small','Your saved answer, word for word. '+(p.shared?'It was sent with your facts, as you allowed.':'It was not sent.')))
 if(p.why)row.append(el('small',p.why))
 if(p.added?.length&&!p.settled)row.append(el('small','New words: '+p.added.join(', ')+'.'))
 const blank=draftFinal(p).includes(GAP),missing=p.marks.filter(m=>m[0]==='missing').map(m=>m[1]),marks=p.marks.filter(m=>DRAFTMARKS[m[0]]).map(([k,w])=>DRAFTMARKS[k](w))
 if(marks.length&&!p.settled){const m=el('p','Not in the lines it names: '+marks.join('; ')+'.');m.className='draftwarn';row.append(m)}
 if(blank)row.append(el('p','Write in yourself what stands as [left out]. Atlas took it out before sending. Until then this cannot be copied.'))
 if(missing.length&&!p.settled)row.append(el('p','Add yourself: '+missing.join(' ')))
 if(p.settled&&!blank)row.append(el('small',p.mine===p.text?'You confirmed it.':'In your words.'))
 if(p.sources.length){const d=el('details',''),s=el('summary','Your lines behind it'),u=el('ul',''),k='lines '+key;s.key=k;d.open=drafts.open.has(k);d.ontoggle=()=>d.open?drafts.open.add(k):drafts.open.delete(k);u.append(...p.sources.map(([n,t])=>el('li',t)));d.append(s,u);row.append(d)}
 if(drafts.typed.has(key)){
  const area=draftField('Your words','textarea','words '+key,4000,drafts.typed.get(key),5);area.field.oninput=()=>drafts.typed.set(key,area.field.value)
  row.append(area,jobRowOf(jobButton('Save my words',()=>settle(area.field.value,'Saved.'),'save '+key),jobButton('Leave it',()=>{drafts.typed.delete(key);drawDraft()},'leave '+key)));return row
 }
 if(p.ready){const b=jobButton('Copy',()=>applyCopy(draftFinal(p),text,p.kind==='change'?'The new line':p.kind==='letter'?'This part':'The answer'),'copy '+key);b.ariaLabel='Copy: '+clipped(p.question||draftFinal(p));go.push(b)}
 else if(p.text&&!p.settled&&!blank)go.push(jobButton('It is true, keep it',()=>settle(p.text,'Confirmed. You can copy it now.'),'keep '+key))
 go.push(jobButton(draftFinal(p)?'Change it':'Write it',()=>{drafts.typed.set(key,draftFinal(p));drawDraft();[...drafts.box.querySelectorAll('textarea')].find(n=>n.key==='words '+key)?.focus()},'change '+key))
 if(p.settled)go.push(jobButton('Back to the draft',()=>settle(null,'It is as it was drafted.'),'back '+key))
 row.append(jobRowOf(...go));return row
}

// ─── In the settings ─────────────────────────────────────────────────────────
function draftSettings(){if(!drafts.settings){drafts.settings=el('div','');drafts.settings.className='jobapply';drafts.settings.append(el('p','Reading…'))}return drafts.settings}
async function loadDraftSettings(){
 const current=session,box=draftSettings(),mine=drafts.reads=(drafts.reads||0)+1;let me,s
 try{[me,s]=await Promise.all([api('job-search/drafts/me',undefined,false,15),api('job-search/drafts',undefined,false,15)])}
 catch(e){if(current===session&&mine===drafts.reads&&!drafts.me)box.replaceChildren(el('p','Drafting could not be read. '+e.message),jobRowOf(jobButton('Try again',loadDraftSettings,'drafting again')));return false}
 if(current!==session||mine!==drafts.reads)return
 const f=drafts.me;if(!f||f.read()===f.first&&f.revision!==me.revision)drafts.me=draftFacts(me)
 // A field that is about to be typed in stays, unless what is saved is something else now.
 const limits=drafts.limits,saved=JSON.stringify([s.per_day,s.per_week,s.again,s.model].map(String))
 if(!limits||limits.read()===limits.first&&limits.first!==saved)drafts.limits=draftLimits(s);else if(limits.first===saved)limits.revision=s.revision
 drawDraftSettings(s)
}
function drawDraftSettings(s){
 const box=draftSettings(),at=box.contains(document.activeElement)&&document.activeElement,key=at&&at.key,intro=drafts.intro??=el('p','');intro.textContent=s.why?dotted(s.why):'Drafting is on. You ask for each draft while you apply, and nothing is sent to an employer.'
 box.replaceChildren(intro,drafts.me.box,draftSends(s),drafts.limits.box)
 if(at&&!at.isConnected)([...box.querySelectorAll('button')].find(b=>b.key===key)||setting.title).focus({preventScroll:true});else if(at)at.focus({preventScroll:true})
}
function draftFacts(me){
 const said=el('p',''),list=el('div',''),facts=draftField('More that is true about you, one thing on each line','textarea','me facts',20000,me.facts,6);said.role='status'
 const add=(n,t)=>{const r=el('div',''),a=draftField('Name of the resume','input','me resume',100,n),b=draftField('Its text','textarea','me text',30000,t,8),out=jobButton('Take it out',()=>{r.remove();more.focus()},'me out');r.className='applyedit';out.ariaLabel='Take out the resume '+(n||'without a name');r.read=()=>({name:a.field.value.trim(),text:b.field.value.trim()});r.append(a,b,out);list.append(r);return a.field}
 const more=jobButton('Add a resume',()=>{if(list.children.length<10)add('','').focus();else said.textContent='Ten are the most.'},'me more');for(const r of me.resumes)add(r.name,r.text);for(const n of me.known)if(!me.resumes.some(r=>r.name===n))add(n,'')
 // The name and contact details are changed under Resumes. What is saved there goes along as it is.
 let own={name:me.name,contact:me.contact}
 const read=()=>JSON.stringify({...own,resumes:[...list.children].map(r=>r.read()).filter(r=>r.name||r.text),facts:facts.field.value.trim()})
 const save=jobButton('Save',()=>draftDo(said,'Saving…',async()=>{const now=await api('job-search/drafts/me',undefined,false,15);own={name:now.name,contact:now.contact};const given=f.read();try{f.revision=(await api('job-search/drafts/me',{revision:f.revision,me:given})).revision}catch(e){if(e.status===409){const now=await api('job-search/drafts/me',undefined,false,15);f.revision=now.revision;throw Error('Your facts were changed elsewhere. Press Save to put these in their place.')}throw e}f.first=given;draftStale();return await loadDraftSettings()===false?UNREAD:'Saved on this Atlas. Nothing was sent.'}),'me save');save.className='solid'
 const f={revision:me.revision,read,box:applyPart('What drafts are made from',el('p','Paste the text of each resume. Your name and contact details are taken out before anything is sent. Atlas makes no draft until your name is filled in, under Resumes. A street address is taken out only when you list it under contact details. Never put a password or an account number here.'),jobRowOf(jobButton('Name and contact details, under Resumes',()=>turnJobs('resumes'),'to resumes')),list,jobRowOf(more),facts,said,jobRowOf(save))}
 f.first=read();return f
}
function draftSends(s){
 const said=el('p',''),list=el('div',''),yes=!!s.agreed_epoch;said.role='status';list.className='sends'
 for(const p of s.sends){const u=el('ul','');u.append(...p.fields.map(x=>el('li',x)));list.append(el('h5',p.part),u)}
 const never=el('ul','');never.append(...s.never.map(x=>el('li',x)))
 const b=jobButton(yes?'Take back my yes':'Yes, send this to Claude when I ask',()=>draftDo(said,'Saving…',async()=>{let done
  try{done=await api('job-search/drafts/agree',{revision:s.revision,agree:!yes,mark:s.mark,zone:draftZone()})}catch(e){if(e.status===409){await loadDraftSettings();throw Error('Drafting was changed elsewhere. It is shown as it is now.')}throw e}
  // The yes is shown from the answer, so that a reading that fails cannot deny it.
  if(drafts.limits.revision===s.revision)drafts.limits.revision=done.revision
  if(await loadDraftSettings()===false){drawDraftSettings({...s,revision:done.revision,agreed_epoch:yes?null:Date.now()/1000,why:'Saved. The rest could not be read again yet'})}}),'draft agree');if(!yes)b.className='solid'
 return applyPart('What is sent',el('p',yes?'You said yes to this list '+moment(s.agreed_epoch)+'.':'You have not said yes to this list, so nothing is sent.'),el('p','It goes to Claude under your own plan, only when you ask for a draft. A new kind of thing on the list needs a new yes. To read the exact text for a job first, press Get ready to apply on it, then Show what would be sent.'),list,el('h5','Never sent'),never,said,jobRowOf(b))
}
function draftLimits(s){
 const said=el('p',''),row=el('div',''),number=(t,k,v)=>{const l=draftField(t,'input','draft '+k,2,String(v));l.field.inputMode='numeric';return l},day=number('A day','day',s.per_day),week=number('A week','week',s.per_week),again=number('More for one job','again',s.again),model=draftField('Model','select','draft model');said.role='status';row.className='limitrow'
 for(const [v,t] of [['sonnet','Claude Sonnet'],['opus','Claude Opus, uses more']])model.field.append(option(v,t));model.field.value=s.model;row.append(day,week,again,model)
 const read=()=>JSON.stringify([day,week,again,model].map(l=>l.field.value.trim())),save=jobButton('Save',()=>draftDo(said,'Saving…',async()=>{const v=[day,week,again].map(l=>l.field.value.trim());if(!v.every(x=>/^\d+$/.test(x)))throw Error('Write whole numbers.');try{f.revision=(await api('job-search/drafts/settings',{revision:f.revision,per_day:+v[0],per_week:+v[1],again:+v[2],model:model.field.value})).revision}
  catch(e){if(e.status===409){f.revision=(await api('job-search/drafts',undefined,false,15)).revision;throw Error('Drafting was changed elsewhere. Press Save to use these numbers.')}throw e}
  f.first=JSON.stringify([...v,model.field.value]);if(await loadDraftSettings()===false)return UNREAD;drafts.limits.said.textContent='Saved.';return 'Saved.'}),'draft limits')
 const f={revision:s.revision,said,read,box:applyPart('How many drafts',row,el('p','Atlas asks for none unless more than half of your weekly allowance is left.'),said,jobRowOf(save))};f.first=read();return f
}
function forgetDrafts(){const asked=drafts.asked+1,reads=(drafts.reads||0)+1;drafts.box?.replaceChildren();drafts.settings?.replaceChildren();for(const k in drafts)delete drafts[k];Object.assign(drafts,{asked,reads,typed:new Map(),open:new Set()})}

// ─── The weekly look at the direction ────────────────────────────────────────
const CAREERWAYS={role:['limits','Open your limits'],search:['searches','Open your searches'],skill:['drafting','Open your resume texts']}
function careerBox(){
 const o=owning.data?.owner,c=o?.career,box=el('div','');box.className='day-card careerbox'
 if(!o)return null
 const go=jobButton(c.agreed_epoch?'About this look':'Look at what it sends',()=>{owning.open.add('career');openJobSettings('owner');drawOwner(true)},'career about'),h=el('h3','Where your search is going'),r=c.review
 if(!r){box.append(h,el('p',c.agreed_epoch?dotted(c.why||c.not_due||'The first weekly look comes when the agents’ loop comes by'):'Once a week Claude can read how your applications went and suggest what to try or drop. It is off.'),jobRowOf(go));return box}
 const odd=x=>{const p=el('p','Not in what Atlas counted: '+x.join(', ')+'.');p.className='draftwarn';return p}
 box.append(h,el('p',runLine(r)+(r.simulated?'. Only a try, not advice.':'.')),ownerText(r.review.note),...(r.review.strange.length?[odd(r.review.strange)]:[]))
 for(const s of r.review.suggestions){const d=el('div',''),[part,name]=CAREERWAYS[s.kind];d.className='draftpiece';d.append(el('b',s.say),el('p','Because: '+s.because),...(s.strange.length?[odd(s.strange)]:[]),jobRowOf(jobButton(name,()=>openJobSettings(part),'career '+s.kind+' '+s.say)));box.append(d)}
 if(!r.review.suggestions.length)box.append(el('p','It suggests nothing this time.'))
 if(r.why)box.append(el('p',dotted(r.why)))
 if(c.newest&&c.newest.run!==r.run&&c.newest.state!=='done')box.append(el('p',c.newest.state==='asking'?'A new look is under way.':'The latest try brought nothing. '+(c.newest.why?dotted(c.newest.why):'')))
 if(c.why)box.append(el('p','No new look comes for now. '+dotted(c.why)))
 box.append(jobRowOf(go));return box
}
