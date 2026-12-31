// Applying for one job (JOB-14): which resume, answers to copy, and after it was sent the follow-up and the posting as it read.
// job_apply.py works it out. Atlas sends nothing. What is typed stays until it is saved or the owner signs out.
const applying={}
const resumeName=k=>k.charAt(0).toUpperCase()+k.slice(1).replaceAll('_',' ')
const listOf=l=>l.length<2?l.join(''):l.slice(0,-1).join(', ')+' and '+l.at(-1)
function applyBox(){if(!applying.box){applying.box=el('div','');applying.box.className='jobapply'}return applying.box}
async function openApply(id){
 const from=jobs.view==='apply'?applying.from:jobs.view
 if(applying.id!==id)Object.assign(applying,{id,data:null,seen:'',resume:null,other:'',note:null,open:false})
 applying.from=from;applyBox();if(!applying.data)applying.box.replaceChildren(applyBack(),jobTitle('Reading the posting…'));turnJobs('apply');jobFocus()
}
const applyBack=()=>jobButton('Back',()=>{if(applying.from==='all')showJob(applying.id);else{turnJobs(applying.from||'today');jobFocus()}},'apply back')
async function loadApply(){
 const current=session,mine=applying.asked=(applying.asked||0)+1,id=applying.id,old=()=>current!==session||mine!==applying.asked
 try{
  const d=await api('job-search/apply/postings/'+encodeURIComponent(id),undefined,false,15);if(old())return
  const seen=JSON.stringify(d);if(seen===applying.seen)return
  applySay('');applying.data=d;applying.seen=seen;drawApply()
 }catch(e){
  if(old())return
  if(applying.data)applySay('Not read again. '+e.message)
  else applying.box.replaceChildren(applyBack(),jobTitle('This job could not be opened'),el('p',e.message),jobButton('Try again',loadApply))
 }
}
const applySay=t=>{if(applying.said)applying.said.textContent=t||''}
// When the browser does not let Atlas copy, the text is marked, so that the owner can.
async function applyCopy(text,where,name){
 try{await navigator.clipboard.writeText(text);applySay(name+' is copied.')}
 catch{if(where.select){where.focus();where.select()}else getSelection().selectAllChildren(where);applySay('The browser did not let Atlas copy it. The text is marked, so you can copy it yourself.')}
}
const applyPart=(title,...n)=>{const s=el('section','');s.className='day-card';s.append(el('h4',title),...n);return s}
function drawApply(){
 const d=applying.data,on=document.activeElement,held=applying.box.contains(on)&&on.key,mark=on?.selectionStart!=null?[on.selectionStart,on.selectionEnd]:null
 const sent=d.decision?.applied_at,said=applying.said??=el('p',''),two=el('div',''),place=el('p',jobMeta(d));said.role='status';said.className='applysaid';two.className='applytwo'
 two.append(...(sent?applySent(d):applySteps(d)),applyAnswers(d))
 applying.box.replaceChildren(applyBack(),jobTitle((sent?'Your application: ':'Apply: ')+d.title),place,said,two)
 if(held||applying.form?.box.contains(on)){const to=on.isConnected&&applying.box.contains(on)?on:[...applying.box.querySelectorAll('button,input,select,textarea,summary,h3')].find(n=>n.key===held)||applying.box.querySelector('.jobtitle');to.focus({preventScroll:true});if(mark&&to.setSelectionRange)to.setSelectionRange(...mark)}
}
const UNNAMED='\u0000other'
function applySteps(d){
 const names=[...new Set([...d.resumes.map(r=>r.name),...d.used])],pick=el('select',''),label=el('label','Resume to send'),why=el('div',''),free=el('label','Its name'),name=el('input',''),chosen=()=>pick.value===UNNAMED?name.value.trim():pick.value
 pick.className=name.className='field';pick.key='resume';name.key='resume name';name.maxLength=200;name.autocomplete='off';name.value=applying.other
 pick.append(...names.map(n=>{const o=el('option',resumeName(n));o.value=n;return o}),(()=>{const o=el('option','Another one');o.value=UNNAMED;return o})())
 pick.value=applying.resume??d.decision?.resume_variant??names[0]??UNNAMED;if(!pick.value)pick.value=UNNAMED
 label.append(pick);free.append(name)
 const tell=()=>{
  const r=d.resumes.find(r=>r.name===pick.value),first=d.resumes[0],near=d.resumes.filter(o=>o.near&&o!==r).map(o=>resumeName(o.name)),out=[];free.hidden=pick.value!==UNNAMED
  if(!d.resumes.length)out.push('Atlas cannot compare this posting with a resume, because it has no text or none of your resumes is known.')
  else if(!r)out.push('Atlas does not know what is in this one. The closest it knows is '+resumeName(first.name)+'.')
  else{
   out.push(r===first?'The closest of your '+d.resumes.length+(near.length?'. '+listOf(near)+(near.length===1?' is':' are')+' about as close.':'.'):r.near?'About as close as '+resumeName(first.name)+'.':'Less close than '+resumeName(first.name)+'.')
   if(r.has.length)out.push('The posting asks for '+listOf(r.has)+', and this resume has '+(r.has.length===1?'it.':'them.'))
   if(r.elsewhere.length)out.push('It also asks for '+listOf(r.elsewhere.map(e=>e.skill+' (on '+resumeName(e.on)+')'))+', which this one does not say.')
  }
  why.replaceChildren(...out.map(t=>el('p',t)))
 }
 pick.onchange=()=>{applying.resume=pick.value;tell();if(pick.value===UNNAMED)name.focus()};name.oninput=()=>{applying.other=name.value};tell()
 const went=jobButton('I sent it',async()=>{
  const n=chosen(),day=inWeek();await doJob(d,{status:'applied',...(n?{resume_variant:n}:{}),next_action:'Follow up',next_action_at:day},'“'+clipped(d.title)+'” is marked as applied. Your next step is to follow up on '+dayOf(day+'T12:00')+'.')},'sent');went.className='solid'
 return [applyPart('1. The resume',label,free,why,el('p','Atlas compares only the words of each resume. Read the posting before you choose.')),
  applyPart('2. Send it yourself',el('p','Atlas never applies for you. The answers to copy are on this page.'),original(d.url),jobRowOf(went,jobButton('Open everything about it',()=>showJob(d.id))))]
}
function applySent(d){
 const n=d.decision,open=['applied','recruiter_screen','interview','offer'].includes(n.status),out=[]
 if(open){
  const box=el('textarea',''),label=el('label','Follow-up note'),fill={title:flat(d.copy?.title||d.title),company:flat(d.copy?.company||d.company),day:dayOf(n.applied_at)}
  box.className='field';box.rows=9;box.key='note';box.value=applying.note??d.note.replace(/\{(title|company|day)\}/g,(_,k)=>fill[k]);box.oninput=()=>{applying.note=box.value};label.append(box)
  const went=jobButton('I sent the note',()=>{const day=inWeek();return doJob(d,{status:n.status,note:'Sent a follow-up.',day:today(),next_action:'Follow up',next_action_at:day},'Noted. The next follow-up is on '+dayOf(day+'T12:00')+'.')},'note sent'),copy=jobButton('Copy the note',()=>applyCopy(box.value,box,'The note'),'copy note');copy.className='solid'
  out.push(applyPart('Follow up',el('p',n.next_action?'Your next step: '+n.next_action+(n.next_action_at?' on '+dayOf(n.next_action_at.slice(0,10)+'T12:00'):'')+'.':'No next step is set.'),label,el('p','Atlas sends nothing. Copy it into your own mail.'),jobRowOf(copy,went)))
 }
 const kept=el('details',''),s=el('summary','The posting as it read when you applied'),c=d.copy;s.key='kept';kept.open=applying.open;kept.ontoggle=()=>{applying.open=kept.open}
 if(c)kept.append(s,el('p',[c.title,c.company,c.location,c.salary_text].filter(Boolean).map(flat).join(' · ')),c.text?el('pre',c.text):el('p','No text was saved for this posting.'))
 out.push(applyPart('What you sent',facts([['Status',STAGES[n.status]],['Applied',dayOf(n.applied_at)],['Resume',n.resume_variant?resumeName(n.resume_variant):'Not noted']]),...(c?[kept]:[el('p','The posting was not kept on the day you applied, so only what it says now is there.')]),jobRowOf(jobButton('Change its stage or next step',()=>showJob(d.id)))))
 return out
}
function applyAnswers(d){
 if(applying.form)return applying.form.box
 const rows=d.answers.map((a,i)=>{const r=el('div',''),t=el('div',''),said=el('p',a.answer||'No answer yet');r.className='applyanswer';t.append(el('b',a.question),said);if(!a.answer)said.className='none';r.append(t);if(a.answer){const b=jobButton('Copy',()=>applyCopy(a.answer,said,'The answer'),'copy '+i);b.ariaLabel='Copy the answer to: '+a.question;r.append(b)}return r})
 return applyPart('Answers they usually ask for',...(rows.length?rows:[el('p','You have no answers here.')]),jobRowOf(jobButton('Change answers and wording',()=>{applyForm(d);drawApply();applying.form.box.querySelector('input,textarea').focus()},'change')))
}
function applyForm(d){
 const list=el('div',''),said=el('p',''),note=el('textarea',''),label=el('label','Wording of the follow-up'),area=(l,t,v,most)=>{const b=el('label',l),n=el(t,'');n.className='field';n.maxLength=most;n.value=v;n.autocomplete='off';if(t==='textarea')n.rows=3;b.append(n);return [b,n]}
 const add=a=>{const r=el('div',''),[q,qn]=area('Question','input',a.question,200),[w,wn]=area('Answer','textarea',a.answer,4000),out=jobButton('Take it out',()=>{const next=r.nextSibling||r.previousSibling;r.remove();(next?.querySelector('input')||more).focus()});out.ariaLabel='Take out: '+(a.question||'the new question');r.className='applyedit';r.read=()=>({question:qn.value,answer:wn.value});r.append(q,w,out);list.append(r);return qn}
 const more=jobButton('Add a question',()=>{if(list.children.length>=40){said.textContent='40 questions are the most.';return}add({question:'',answer:''}).focus()}),save=jobButton('Save',saveAnswers),off=jobButton('Leave as it was',()=>{if(applying.busy)return;applying.form=null;drawApply();[...applying.box.querySelectorAll('button')].find(b=>b.key==='change')?.focus()})
 d.answers.forEach(add);note.className='field';note.rows=9;note.maxLength=4000;note.value=d.note;label.append(note);save.className='solid';said.role='status'
 applying.form={revision:d.revision,said,box:applyPart('Your answers and wording',list,jobRowOf(more),label,el('p','{title}, {company} and {day} are filled in for each job. Never put a password or an account number here.'),said,jobRowOf(save,off)),
  read:()=>JSON.stringify({answers:[...list.children].map(r=>r.read()).filter(a=>a.question.trim()||a.answer.trim()),note:note.value})}
}
async function saveAnswers(){
 const f=applying.form,current=session;if(!f||applying.busy)return
 applying.busy=true;for(const n of f.box.querySelectorAll('input,textarea'))n.readOnly=true
 f.said.textContent='Saving…';let failed=null,now=null
 try{await api('job-search/apply/answers',{revision:f.revision,answers:f.read()})}catch(e){failed=e}
 if(current===session&&failed?.status===409)now=await api('job-search/apply/answers',undefined,false,15).catch(()=>null)
 if(current!==session)return
 applying.busy=false;for(const n of f.box.querySelectorAll('input,textarea'))n.readOnly=false
 if(failed){
  if(now)f.revision=now.revision
  f.said.textContent=failed.lost?'Atlas did not answer. This may be saved or not. Press Save again, it counts once.':now?'Your answers were changed elsewhere, so these are not saved. Press Save to put these in their place, or Leave as it was to see the others.':'Not saved. '+failed.message;return
 }
 applying.form=null;applying.note=null;applying.seen='';await loadApply();if(current!==session)return
 if(applying.seen)applySay('Your answers are saved.')
 else{drawApply();applySay('Your answers are saved. They could not be read again yet.')}
 ;[...applying.box.querySelectorAll('button')].find(b=>b.key==='change')?.focus({preventScroll:true})
}
function forgetApply(){const asked=(applying.asked||0)+1;applying.box?.replaceChildren();for(const k in applying)delete applying[k];applying.asked=asked}
