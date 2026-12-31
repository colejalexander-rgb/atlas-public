// Drafts for one application, from the owner's own facts (JOB-24), and the weekly look at where the hunt is going (JOB-25).
// job_drafts.py decides what may be sent and marks what the facts do not say. Atlas never sends an application.
const drafts={asked:0,typed:new Map(),open:new Set()}
const DRAFTMARKS={number:w=>'the number '+w,name:w=>'the name '+w,paper:w=>w+', a degree or licence',more:w=>'“'+w+'”, which claims more',soft:w=>'“'+w+'” was left out',source:w=>w?'a line that is not there':'it names no line of yours'}
const draftZone=()=>Intl.DateTimeFormat().resolvedOptions().timeZone
const draftTick=(text,on,key)=>{const l=el('label',''),n=el('input','');n.type='checkbox';n.checked=on;n.key=key;l.className='tick';l.append(n,el('span',text));l.tick=n;return l}
const draftField=(text,kind,key,most,value='',rows=4)=>{const l=el('label',text),n=el(kind,'');n.className='field';n.key=key;n.autocomplete='off';if(most)n.maxLength=most;if(kind==='textarea')n.rows=rows;n.value=value;l.append(n);l.field=n;return l}
// One press at a time. What went wrong is said where the press was.
async function draftDo(said,words,work){
 if(drafts.busy)return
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
 const ask=draftField('Questions on the form, one on each line','textarea','draft questions',20000,typed.questions),letter=draftTick('Also a cover letter',typed.letter,'draft letter');ask.field.oninput=()=>{typed.questions=ask.field.value;box.shown.replaceChildren()};letter.tick.onchange=()=>{typed.letter=letter.tick.checked;box.shown.replaceChildren()}
 const given=()=>{const r=applying.box.querySelector('select'),name=r?.key==='resume'&&r.value!==UNNAMED?r.value:'';return {questions:typed.questions,letter:typed.letter,...(name&&{resume:name})}},path='job-search/drafts/postings/'+encodeURIComponent(id)
 box.go=jobButton('Ask for a draft',()=>draftDo(box.said,'Asking…',async()=>{await api(path,given());box.shown.replaceChildren();await loadDraft();return 'Asked for. It appears here once it is written.'}),'draft ask');box.go.className='solid'
 const show=jobButton('Show what would be sent',()=>draftDo(box.said,'Reading…',async()=>{const d=await api(path+'/preview',given(),true),held=d.form.filter(q=>!q.sent);if(drafts.box!==box)return
  const pre=el('pre',d.about+'\n\n'+d.text);pre.tabIndex=0;pre.role='region';pre.ariaLabel='The exact text';box.shown.replaceChildren(el('h5','The exact text, made from the resume '+resumeName(d.resume)),...(held.length?[el('p','Not sent: '+held.map(q=>'“'+clipped(q.question)+'” ('+(q.saved?'your saved answer is used':'yours alone to answer')+')').join(', ')+'.')]:[]),pre);return 'This was only shown. Nothing was sent.'}),'draft show')
 box.form.append(el('p','Paste the questions of the form. Those about pay, permission to work or you as a person stay with you.'),ask,letter,jobRowOf(box.go,show))
 box.state.append(el('p','Reading…'));box.append(box.state,box.form,box.said,box.shown,box.made);box.form.hidden=true
 return box
}
async function loadDraft(){
 const current=session,mine=++drafts.asked,id=applying.id,old=()=>current!==session||mine!==drafts.asked||jobs.view!=='apply'||applying.id!==id;let d,s
 try{[s,d]=await Promise.all([api('job-search/drafts',undefined,false,15),api('job-search/drafts/postings/'+encodeURIComponent(id),undefined,false,15)])}
 catch(e){if(!old()){const b=draftBox();if(!b.drawn)b.state.replaceChildren(el('p','Your drafts could not be read. '+e.message),jobRowOf(jobButton('Try again',loadDraft,'draft again')))}return}
 if(old())return
 const now=JSON.stringify([s,d]),box=draftBox();if(now===box.drawn)return
 box.drawn=now;box.data=d;box.over=s;if(box.waits&&d.drafts[0]?.state==='done')box.said.textContent='The draft is here. Read every part.'
 box.waits=['waiting','asking'].includes(d.drafts[0]?.state);drawDraft()
}
function drawDraft(){
 const box=drafts.box,{data:d,over:s}=box,on=document.activeElement,held=box.contains(on)&&on.key,ready=s.agreed_epoch&&s.texts.length,under=d.drafts.some(x=>['waiting','asking'].includes(x.state))
 box.state.replaceChildren(...(!ready?[el('p','Atlas can draft changes to your resume, answers and a cover letter from what you wrote about yourself. '+(s.texts.length?'You have not said yes to what is sent.':'It does not have the text of a resume yet.')),jobRowOf(jobButton('Set up drafting',()=>openJobSettings('drafting'),'draft setup'))]:
  [el('p',d.why?dotted(d.why):many(d.left.today,'draft')+' left today, '+d.left.week+' this week.')]))
 box.form.hidden=!ready||under;box.go.disabled=!!d.why
 const [first,...rest]=d.drafts,older=el('details',''),h=el('summary','Earlier drafts ('+rest.length+')');h.key='draft older';older.open=drafts.open.has('older');older.ontoggle=()=>older.open?drafts.open.add('older'):drafts.open.delete('older');older.append(h,...rest.flatMap(draftShown))
 box.made.replaceChildren(...(first?draftShown(first):[]),...(rest.length?[older]:[]))
 if(held&&!box.contains(document.activeElement))([...box.querySelectorAll('button,textarea,summary')].find(n=>n.key===held)||box.querySelector('h4')).focus?.({preventScroll:true})
}
const draftFinal=p=>p.mine??p.text
function draftShown(x){
 const said=drafts.box.said,when=moment(x.at_epoch)
 if(x.state==='waiting')return [el('p','A draft was asked for '+when+' and waits for the agents’ loop.'+(x.why?' '+dotted(x.why):'')),jobRowOf(jobButton('Withdraw it',()=>draftDo(said,'Withdrawing…',async()=>{await api('job-search/drafts/runs/'+x.draft+'/withdraw',{},true);await loadDraft();return 'Withdrawn. It does not count.'}),'withdraw '+x.draft))]
 if(x.state==='asking')return [el('p','Claude is writing this draft now.')]
 const by=el('p',(x.simulated?'Written by the pretend AI, only to try this out. Do not send it.':'Written by '+(x.answered_by||'Claude')+'.')+' From the resume '+resumeName(x.resume)+', '+when+'.'+(x.older?' You changed your facts since.':''))
 if(x.simulated)by.className='draftwarn'
 if(x.state!=='done')return [el('p','The draft of '+when+' '+(x.state==='failed'?'could not be used. ':'did not come back for sure. ')+(x.why?dotted(x.why):''))]
 const of=k=>x.parts.filter(p=>p.kind===k),letter=of('letter'),name=drafts.box.data.name,out=[by]
 if(x.parts.some(p=>!p.ready))out.push(el('p','A part with a mark says something your facts do not. You can copy it once you changed or confirmed it.'))
 for(const [title,parts] of [['Changes to your resume',of('change')],['Answers',of('answer')],['Cover letter',letter]])if(parts.length)out.push(el('h5',title),...parts.map(p=>draftPiece(x,p)))
 if(letter.length>0){const all=letter.filter(p=>draftFinal(p)||!p.settled),ok=all.length&&all.every(p=>p.ready),b=jobButton('Copy the whole letter',()=>applyCopy('Hello,\n\n'+all.map(draftFinal).join('\n\n')+'\n\nThank you\n'+name,out.at(-1),'The letter'),'copy letter '+x.draft);b.disabled=!ok;out.push(jobRowOf(b));if(!ok)out.push(el('p','The whole letter can be copied once each part is settled.'))}
 if(x.lacks.length){const u=el('ul','');u.append(...x.lacks.map(t=>el('li',t)));out.push(el('h5','The job asks for this, and your facts do not say it'),u)}
 return out
}
function draftPiece(x,p){
 const row=el('div',''),said=drafts.box.said,key=x.draft+' '+p.n,text=el('p',draftFinal(p)||(p.yours?'Yours alone to answer. Nothing was drafted.':'Nothing was drafted.')),go=[];row.className='draftpiece'
 const settle=(t,words)=>draftDo(said,'Saving…',async()=>{await api('job-search/drafts/runs/'+x.draft+'/settle',{revision:x.revision,n:p.n,text:t});drafts.typed.delete(key);await loadDraft();return words})
 text.className=draftFinal(p)?'drafttext':'none'
 if(p.question)row.append(el('b',p.question))
 if(p.kind==='change'){const was=el('p',p.was);was.className='draftwas';row.append(el('small','Your line'),was,el('small','Instead'))}
 row.append(text)
 if(p.saved)row.append(el('small','Your saved answer, word for word. It was not sent.'))
 if(p.why)row.append(el('small',p.why))
 const blank=p.marks.some(m=>m[0]==='left')&&draftFinal(p).includes('[left out]'),missing=p.marks.filter(m=>m[0]==='missing').map(m=>m[1]),marks=p.marks.filter(m=>DRAFTMARKS[m[0]]).map(([k,w])=>DRAFTMARKS[k](w))
 if(marks.length&&!p.settled){const m=el('p','Not in the lines it names: '+marks.join('; ')+'.');m.className='draftwarn';row.append(m)}
 if(blank)row.append(el('p','Write in yourself what stands as [left out]. Atlas took it out before sending.'))
 if(missing.length&&!p.settled)row.append(el('p','Add yourself: '+missing.join(' ')))
 if(p.settled)row.append(el('small',p.mine===p.text?'You confirmed it.':'In your words.'))
 if(p.sources.length){const d=el('details',''),s=el('summary','Your lines behind it'),u=el('ul',''),k='lines '+key;s.key=k;d.open=drafts.open.has(k);d.ontoggle=()=>d.open?drafts.open.add(k):drafts.open.delete(k);u.append(...p.sources.map(([n,t])=>el('li',t)));d.append(s,u);row.append(d)}
 if(drafts.typed.has(key)){
  const area=draftField('Your words','textarea','words '+key,4000,drafts.typed.get(key),5);area.field.oninput=()=>drafts.typed.set(key,area.field.value);text.hidden=true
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
 catch(e){if(current===session&&mine===drafts.reads&&!drafts.me)box.replaceChildren(el('p','Drafting could not be read. '+e.message),jobRowOf(jobButton('Try again',loadDraftSettings,'drafting again')));return}
 if(current!==session||mine!==drafts.reads)return
 const f=drafts.me;if(!f||f.read()===f.first&&f.revision!==me.revision)drafts.me=draftFacts(me)
 const limits=drafts.limits;if(!limits||limits.read()===limits.first)drafts.limits=draftLimits(s)
 const at=box.contains(document.activeElement)&&document.activeElement,key=at&&at.key,intro=drafts.intro??=el('p','');intro.textContent=s.why?dotted(s.why):'Drafting is on. You ask for each draft while you apply, and nothing is sent to an employer.'
 box.replaceChildren(intro,drafts.me.box,draftSends(s),drafts.limits.box)
 if(at&&!at.isConnected)([...box.querySelectorAll('button')].find(b=>b.key===key)||setting.title).focus({preventScroll:true});else if(at)at.focus({preventScroll:true})
}
function draftFacts(me){
 const said=el('p',''),list=el('div',''),name=draftField('Your name','input','me name',200,me.name),contact=draftField('Contact details, one on each line','textarea','me contact',6000,me.contact.join('\n'),3),facts=draftField('More that is true about you, one thing on each line','textarea','me facts',20000,me.facts,6);said.role='status'
 const add=(n,t)=>{const r=el('div',''),a=draftField('Name of the resume','input','me resume',100,n),b=draftField('Its text','textarea','me text',30000,t,8),out=jobButton('Take it out',()=>{r.remove();more.focus()},'me out');r.className='applyedit';out.ariaLabel='Take out the resume '+(n||'without a name');r.read=()=>({name:a.field.value.trim(),text:b.field.value.trim()});r.append(a,b,out);list.append(r);return a.field}
 const more=jobButton('Add a resume',()=>{if(list.children.length<10)add('','').focus();else said.textContent='Ten are the most.'},'me more');for(const r of me.resumes)add(r.name,r.text);for(const n of me.known)if(!me.resumes.some(r=>r.name===n))add(n,'')
 const read=()=>JSON.stringify({name:name.field.value.trim(),contact:contact.field.value.split('\n').map(x=>x.trim()).filter(Boolean),resumes:[...list.children].map(r=>r.read()).filter(r=>r.name||r.text),facts:facts.field.value.trim()})
 const save=jobButton('Save',()=>draftDo(said,'Saving…',async()=>{const given=f.read();try{f.revision=(await api('job-search/drafts/me',{revision:f.revision,me:given})).revision}catch(e){if(e.status===409){const now=await api('job-search/drafts/me',undefined,false,15);f.revision=now.revision;throw Error('Your facts were changed elsewhere. Press Save to put these in their place.')}throw e}f.first=given;await loadDraftSettings();return 'Saved on this Atlas. Nothing was sent.'}),'me save');save.className='solid'
 const f={revision:me.revision,read,box:applyPart('What drafts are made from',el('p','Paste the text of each resume. Your name and contact details are taken out before anything is sent. Never put a password or an account number here.'),name,contact,list,jobRowOf(more),facts,said,jobRowOf(save))}
 f.first=read();return f
}
function draftSends(s){
 const said=el('p',''),list=el('div',''),yes=!!s.agreed_epoch;said.role='status';list.className='sends'
 for(const p of s.sends){const u=el('ul','');u.append(...p.fields.map(x=>el('li',x)));list.append(el('h5',p.part),u)}
 const never=el('ul','');never.append(...s.never.map(x=>el('li',x)))
 const b=jobButton(yes?'Take back my yes':'Yes, send this to Claude when I ask',()=>draftDo(said,'Saving…',async()=>{await api('job-search/drafts/agree',{revision:s.revision,agree:!yes,mark:s.mark,zone:draftZone()});await loadDraftSettings()}),'draft agree');if(!yes)b.className='solid'
 return applyPart('What is sent',el('p',yes?'You said yes to this list '+moment(s.agreed_epoch)+'.':'You have not said yes to this list, so nothing is sent.'),el('p','It goes to Claude under your own plan, only when you ask for a draft. A new kind of thing on the list needs a new yes.'),list,el('h5','Never sent'),never,said,jobRowOf(b))
}
function draftLimits(s){
 const said=el('p',''),row=el('div',''),number=(t,k,v)=>{const l=draftField(t,'input','draft '+k,2,String(v));l.field.inputMode='numeric';return l},day=number('A day','day',s.per_day),week=number('A week','week',s.per_week),again=number('More for one job','again',s.again),model=draftField('Model','select','draft model');said.role='status';row.className='limitrow'
 for(const [v,t] of [['sonnet','Claude Sonnet'],['opus','Claude Opus, uses more']])model.field.append(option(v,t));model.field.value=s.model;row.append(day,week,again,model)
 const read=()=>JSON.stringify([day,week,again,model].map(l=>l.field.value.trim())),save=jobButton('Save',()=>draftDo(said,'Saving…',async()=>{const v=[day,week,again].map(l=>l.field.value.trim());if(!v.every(x=>/^\d+$/.test(x)))throw Error('Write whole numbers.');await api('job-search/drafts/settings',{revision:f.revision,per_day:+v[0],per_week:+v[1],again:+v[2],model:model.field.value});drafts.limits=null;await loadDraftSettings()}),'draft limits')
 const f={revision:s.revision,read,box:applyPart('How many drafts',row,el('p','Atlas asks for none unless more than half of your weekly allowance is left.'),said,jobRowOf(save))};f.first=read();return f
}
function forgetDrafts(){const asked=drafts.asked+1,reads=(drafts.reads||0)+1;drafts.box?.replaceChildren();drafts.settings?.replaceChildren();for(const k in drafts)delete drafts[k];Object.assign(drafts,{asked,reads,typed:new Map(),open:new Set()})}

// ─── The weekly look at the direction ────────────────────────────────────────
const CAREERWAYS={role:['limits','Open your limits'],search:['searches','Open your searches'],skill:['drafting','Add it to your resume text']}
function careerBox(){
 const o=owning.data?.owner,c=o?.career,box=el('div','');box.className='day-card careerbox'
 if(!o)return null
 const go=jobButton(c.agreed_epoch?'About this look':'Look at what it sends',()=>{owning.open.add('career');openJobSettings('owner')},'career about'),h=el('h3','Where your search is going'),r=c.review
 if(!r){box.append(h,el('p',c.agreed_epoch?dotted(c.why||c.not_due||'The first weekly look comes when the agents’ loop comes by'):'Once a week Claude can read how your applications went and suggest what to try or drop. It is off.'),jobRowOf(go));return box}
 const odd=x=>{const p=el('p','Not in what Atlas counted: '+x.join(', ')+'.');p.className='draftwarn';return p}
 box.append(h,el('p',runLine(r)+(r.simulated?'. Only a try, not advice.':'.')),ownerText(r.review.note),...(r.review.strange.length?[odd(r.review.strange)]:[]))
 for(const s of r.review.suggestions){const d=el('div',''),[part,name]=CAREERWAYS[s.kind];d.className='draftpiece';d.append(el('b',s.say),el('p','Because: '+s.because),...(s.strange.length?[odd(s.strange)]:[]),jobRowOf(jobButton(name,()=>openJobSettings(part),'career '+s.kind+' '+s.say)));box.append(d)}
 if(!r.review.suggestions.length)box.append(el('p','It suggests nothing this time.'))
 if(r.why)box.append(el('p',dotted(r.why)))
 box.append(jobRowOf(go));return box
}
