// Applying for one job (JOB-14): which resume, answers to copy, and after it was sent the follow-up and the posting as it read.
// job_apply.py works it out. Atlas sends nothing. What is typed stays until it is saved or the owner signs out.
const applying={}
// What the owner chose and typed for each job.
const applyOwn=()=>{const all=applying.own??=new Map();if(!all.has(applying.id))all.set(applying.id,{});return all.get(applying.id)}
// The older app has applications without the day they were sent.
const applySentOff=n=>!!n&&(!!n.applied_at&&!['shortlisted','ready_to_apply'].includes(n.status)||['applied','recruiter_screen','interview','offer','rejected','withdrawn','closed'].includes(n.status))
const resumeName=k=>k.charAt(0).toUpperCase()+k.slice(1).replaceAll('_',' ')
const listOf=l=>l.length<2?l.join(''):l.slice(0,-1).join(', ')+' and '+l.at(-1)
function applyBox(){if(!applying.box){applying.box=el('div','');applying.box.className='jobapply'}return applying.box}
async function openApply(id){
 const from=jobs.view==='apply'?applying.from:jobs.view
 if(applying.id!==id)Object.assign(applying,{id,data:null,seen:'',open:false})
 applying.from=from;talking.money=null;applying.seen='';if(jobs.view==='all')applying.back=jobs.from
 applyBox();if(!applying.data)applying.box.replaceChildren(applyBack(),jobTitle('Reading the posting…'));turnJobs('apply');jobFocus()
}
const applyBack=()=>jobButton('Back',()=>{if(applying.from==='all')showJob(applying.id);else{turnJobs(applying.from||'today');jobFocus()}},'apply back')
// Whether it was read. null: a newer reading took its place.
async function loadApply(){
 const current=session,mine=applying.asked=(applying.asked||0)+1,id=applying.id,old=()=>current!==session||mine!==applying.asked||jobs.view!=='apply'      // on another page nothing is drawn, as the form may stand there
 try{
  const d=await api('job-search/apply/postings/'+encodeURIComponent(id),undefined,false,15);if(old())return null
  if(applySentOff(d.decision)){d.talk=await talkRead(id);if(old())return null}
  if(jobs.told.unread)applySay('')
  const seen=JSON.stringify([today(),d.talk?.talks.map(talkOver),d]);if(seen===applying.seen)return true
  applying.data=d;applying.seen=seen;drawApply();return true
 }catch(e){
  if(old())return null
  if(applying.data)applySay('Not read again. '+e.message,true)
  else applying.box.replaceChildren(applyBack(),jobTitle('This job could not be opened'),el('p',e.message),jobButton('Try again',loadApply))
  return false
 }
}
// The words stand at the top of the window, wherever the button was.
// A press that can still be undone keeps its words and its Undo in front. unread: gone with the next reading that gets through.
function applySay(t,unread){const {undo,retry,base,text}=jobs.told,first=undo||retry?base||text:'';jobs.told={text:[first,t].filter(Boolean).join(' '),base:first,undo,retry,unread};drawJobs()}
// When the browser does not let Atlas copy, the text is marked, so that the owner can.
async function applyCopy(text,where,name){
 try{await navigator.clipboard.writeText(text);applySay(name+' is copied.')}
 catch{if(where.select){where.focus();where.select()}else getSelection().selectAllChildren(where);applySay('The browser did not let Atlas copy it. The text is marked, so you can copy it yourself.')}
}
const applyPart=(title,...n)=>{const s=el('section','');s.className='day-card';s.append(el('h4',title),...n);return s}
function drawApply(){
 if(!applying.data)return
 const d=applying.data,on=document.activeElement,held=applying.box.contains(on)&&on.key,mark=on?.selectionStart!=null?[on.selectionStart,on.selectionEnd]:null
 const sent=applySentOff(d.decision),two=el('div',''),place=el('p',jobMeta(d));two.className='applytwo'
 two.append(...(sent?applySent(d):applySteps(d)),applyAnswers(d))
 applying.box.replaceChildren(applyBack(),jobTitle((sent?'Your application: ':'Apply: ')+d.title),place,two)
 if(held||applying.form?.box.contains(on)||talkHeld()?.box.contains(on)){const to=on.isConnected&&applying.box.contains(on)?on:[...applying.box.querySelectorAll('button,input,select,textarea,summary,h3')].find(n=>n.key===held)||applying.box.querySelector('.jobtitle');to.focus({preventScroll:true});if(mark&&to.setSelectionRange)to.setSelectionRange(...mark)}
}
const UNNAMED='\u0000other'
function applySteps(d){
 const own=applyOwn(),made=d.versions||[],names=[...new Set([...made.map(v=>v.name),...d.resumes.map(r=>r.name),...d.used])],pick=el('select',''),label=el('label','Resume to send'),why=el('div',''),free=el('label','Its name'),name=el('input',''),chosen=()=>pick.value===UNNAMED?name.value.trim():pick.value
 pick.className=name.className='field';pick.key='resume';name.key='resume name';name.maxLength=200;name.autocomplete='off';name.value=own.other||''
 // Without a comparison nothing is chosen for the owner.
 if(!d.resumes.length&&!made.length)pick.append(option('','Not chosen'))
 pick.append(...names.map(n=>option(n,resumeName(n))),(()=>option(UNNAMED,'Another one'))())
 pick.value=own.resume??d.decision?.resume_variant??(d.closest||!d.resumes.length?made[0]?.name:d.resumes[0].name)??''
 label.append(pick);free.append(name)
 const tell=()=>{
  const r=d.resumes.find(r=>r.name===pick.value),first=d.resumes[0],near=d.resumes.filter(o=>o.near&&o!==r).map(o=>resumeName(o.name)),out=[];free.hidden=pick.value!==UNNAMED
  if(!d.resumes.length)out.push('Atlas cannot compare this posting with a resume, because it has no text, shares no words with them, or none of your resumes is known.')
  else if(!r)out.push('Atlas does not know what is in this one. The closest it knows is '+resumeName(first.name)+'.')
  else{
   out.push(r===first?'The closest of your '+d.resumes.length+(near.length?'. '+listOf(near)+(near.length===1?' is':' are')+' about as close.':'.'):r.near?'About as close as '+resumeName(first.name)+'.':'Less close than '+resumeName(first.name)+'.')
   if(r.has.length)out.push('The posting asks for '+listOf(r.has)+', and this resume has '+(r.has.length===1?'it.':'them.'))
   if(r.elsewhere.length)out.push('It also asks for '+listOf(r.elsewhere.map(e=>e.skill+' (on '+resumeName(e.on)+')'))+', which this one does not say.')
  }
  // A version of the record has files of its own (JOB-31).
  const v=made.find(v=>v.name===pick.value),files=[]
  if(v){out.splice(0,out.length,(d.closest&&v===made[0]?'The version closest to this posting. ':'')+'Made from your record. Atlas keeps what you download here with this application.');const said=el('p','');said.role='status';files.push(jobRowOf(...fileButtons(v.id,d.id,t=>{said.textContent=t})),said)}
  why.replaceChildren(...out.map(t=>el('p',t)),...files)
 }
 pick.onchange=()=>{own.resume=pick.value;draftStale();tell();if(pick.value===UNNAMED)name.focus()};name.oninput=()=>{own.other=name.value;draftStale()};tell()
 const went=jobButton('I sent it',async()=>{
  const n=chosen(),day=inWeek();await doJob(d,{status:'applied',resume_variant:n,next_action:'Follow up',next_action_at:day},'“'+clipped(d.title)+'” is marked as applied. Your next step is to follow up on '+dayOf(day+'T12:00')+'.')},'sent');went.className='solid'
 return [applyPart('1. The resume',label,free,why,el('p','Atlas compares only words. Read the posting before you choose.')),
  draftBox(),
  applyPart('2. Send it yourself',el('p','Atlas never applies for you. The answers to copy are on this page.'),original(d.url),jobRowOf(went,jobButton('Open everything about it',()=>showJob(d.id))))]
}
// The wording with its names filled in. Without the day it was sent, " on {day}" goes.
const filledNote=(wording,names,applied)=>{const fill={title:flat(names.title),company:flat(names.company),day:applied?dayOf(applied):''};return (applied?wording:wording.replace(/ on \{day\}/g,'')).replace(/\{(title|company|day)\}/g,(_,k)=>fill[k])}
function applySent(d){
 const n=d.decision,open=['applied','recruiter_screen','interview','offer'].includes(n.status),out=talkParts(d)
 if(open&&!d.talk?.offer&&!d.talk?.talks.some(t=>!talkOver(t))){
  const box=el('textarea',''),label=el('label','Follow-up note'),own=applyOwn()
  box.className='field';box.rows=9;box.key='note';box.value=own.note??filledNote(d.note,{title:d.copy?.title||d.title,company:d.copy?.company||d.company},n.applied_at);box.oninput=()=>{own.note=box.value};label.append(box)
  const went=jobButton('I sent the note',()=>{const day=inWeek();return doJob(d,{note:'Sent a follow-up.',day:today(),next_action:'Follow up',next_action_at:day},'Noted. The next follow-up is on '+dayOf(day+'T12:00')+'.',null,'note')},'note sent'),copy=jobButton('Copy the note',()=>applyCopy(box.value,box,'The note'),'copy note');copy.className='solid'
  out.push(applyPart('Follow up',el('p',n.next_action?'Your next step: '+n.next_action+(n.next_action_at?' on '+dayOf(n.next_action_at.slice(0,10)+'T12:00'):'')+'.':'No next step is set.'),label,el('p','Atlas sends nothing. Copy it into your own mail.'),jobRowOf(copy,went)))
 }
 const kept=el('details',''),s=el('summary','The posting as it read when you applied'),c=d.copy;s.key='kept';kept.open=applying.open;kept.ontoggle=()=>{applying.open=kept.open}
 if(c)kept.append(s,el('p',[c.title,c.company,c.location,c.salary_text||(c.salary_max||c.salary_min?[...new Set([c.salary_min,c.salary_max].filter(Boolean))].map(jobMoney).join(' to '):'')].filter(Boolean).map(flat).join(' · ')),c.text?el('pre',c.text):el('p','No text was saved for this posting.'),original(c.url))
 out.push(applyPart('What you sent',facts([['Status',STAGES[n.status]],['Applied',dayOf(n.applied_at)],['Resume',n.resume_variant?resumeName(n.resume_variant):'Not noted']]),...(c?[kept]:[el('p','The posting was not kept on the day you applied, so only what it says now is there.')]),...keptFiles(d),jobRowOf(jobButton('Change its stage or next step',()=>showJob(d.id)))))
 return out
}
// The resume files kept for this application (JOB-31).
function keptFiles(d){
 const s=d.sent;if(!s?.files)return []
 const other=d.decision?.resume_variant!==s.version,said=el('p',(other?'These are not of the resume noted above. ':'')+(s.downloaded?'These are the files of '+resumeName(s.version)+' that you downloaded for this job.':'Made from '+resumeName(s.version)+' on the day you marked it, as you had not downloaded it here.'));said.role='status'
 const get=kind=>jobButton(kind==='pdf'?'Download PDF':'Download Word',async()=>{const current=session;try{const got=await api('job-search/record/sent/'+encodeURIComponent(d.id),undefined,false,15);if(current===session)recordSave(got,kind)}catch(e){if(current===session)said.textContent='Not read. '+e.message}},'kept '+kind)
 return [said,jobRowOf(get('pdf'),get('docx'))]
}
function applyAnswers(d){
 // A form that Settings opened and nobody typed in makes way for the answers.
 if(applying.form?.first&&!applying.busy&&applying.form.read()===applying.form.first)applying.form=null
 if(applying.form)return applying.form.box
 const rows=d.answers.map((a,i)=>{const r=el('div',''),t=el('div',''),said=el('p',a.answer||'No answer yet');r.className='applyanswer';t.append(el('b',a.question),said);if(!a.answer)said.className='none';r.append(t);if(a.answer){const b=jobButton('Copy',()=>applyCopy(a.answer,said,'The answer to “'+clipped(a.question)+'”'),'copy '+i);b.ariaLabel='Copy the answer to: '+a.question;r.append(b)}return r})
 return applyPart('Answers they usually ask for',...(rows.length?rows:[el('p','You have no answers here.')]),jobRowOf(jobButton('Change answers and wording',()=>{applyForm(d);drawApply();applying.form.box.querySelector('input,textarea').focus()},'change')))
}
function applyForm(d){
 const list=el('div',''),said=el('p',''),note=el('textarea',''),label=el('label','Wording of the follow-up'),area=(l,t,v,most)=>{const b=el('label',l),n=el(t,'');n.className='field';n.maxLength=most;n.value=v;n.autocomplete='off';if(t==='textarea')n.rows=3;b.append(n);return [b,n]}
 const add=a=>{const r=el('div',''),[q,qn]=area('Question','input',a.question,200),[w,wn]=area('Answer','textarea',a.answer,4000),out=jobButton('Take it out',()=>{if(applying.busy)return;const next=r.nextSibling||r.previousSibling;r.remove();(next?.querySelector('input')||more).focus()});out.ariaLabel='Take out: '+(a.question||'the new question');r.className='applyedit';const share=draftTick('Drafts may use this answer',!!a.share,'share');r.read=()=>({question:qn.value,answer:wn.value,share:share.tick.checked});r.append(q,w,share,out);list.append(r);return qn}
 const more=jobButton('Add a question',()=>{if(applying.busy)return;if(list.children.length>=40){said.textContent='40 questions are the most.';return}add({question:'',answer:''}).focus()}),save=jobButton('Save',saveAnswers),off=jobButton('Leave as it was',()=>{if(applying.busy)return;applying.form=null;if(jobs.view==='settings'){openAnswers();return}drawApply();[...applying.box.querySelectorAll('button')].find(b=>b.key==='change')?.focus()})
 d.answers.forEach(add);note.className='field';note.rows=9;note.maxLength=4000;note.value=d.note;label.append(note);save.className='solid';said.role='status'
 applying.form={revision:d.revision,said,save,box:applyPart('Your answers and wording',list,jobRowOf(more),label,el('p','{title}, {company} and {day} are filled in for each job. Never put a password or an account number here.'),said,jobRowOf(save,off)),
  read:()=>JSON.stringify({answers:[...list.children].map(r=>r.read()).filter(a=>a.question.trim()||a.answer.trim()),note:note.value})}
}
async function saveAnswers(){
 const f=applying.form,current=session;if(!f||applying.busy)return
 const hold=on=>{for(const n of f.box.querySelectorAll('input,textarea'))n.type==='checkbox'?n.disabled=on:n.readOnly=on};applying.busy=true
 f.said.textContent='Saving…';let failed=null,now=null
 const given=JSON.parse(f.read());hold(true);const tidy=JSON.stringify({answers:given.answers.map(a=>({question:a.question.trim(),answer:a.answer.trim(),share:a.share})),note:given.note.trim()})
 try{await api('job-search/apply/answers',{revision:f.revision,answers:f.read()})}catch(e){failed=e}
 if(current===session&&failed?.status===409)now=await api('job-search/apply/answers',undefined,false,15).catch(()=>null)
 if(current!==session)return
 applying.busy=false;hold(false);draftStale()
 if(failed){
  const late=now&&f.sent===JSON.stringify({answers:now.answers,note:now.note})
  if(now){f.revision=now.revision;f.first=''}
  if(failed.lost)f.sent=tidy
  f.said.textContent=late?'Your earlier press was saved after all. What you changed since is not. Press Save to keep it too.':failed.lost?'Atlas did not answer. This may be saved or not. Press Save again, it counts once.':now?'Your answers were changed elsewhere, so these are not saved. Press Save to put these in their place, or Leave as it was to see the others.':'Not saved. '+failed.message;return
 }
 applying.form=null;applying.seen='';if(jobs.view==='settings'){await loadAnswers(true);if(current!==session)return;if(!applying.form||jobs.view!=='settings'||jobs.part!=='answers'){applySay('Your answers are saved.'+(applying.form||jobs.view!=='settings'||jobs.part!=='answers'?'':' They could not be read again yet.'));if(document.activeElement===document.body)jobFocus();return}applying.form.said.textContent='Your answers are saved.';if(document.activeElement===document.body)applying.form.save.focus({preventScroll:true});return}
 if(jobs.view!=='apply'){applySay('Your answers are saved.');return}
 await loadApply();if(current!==session||jobs.view!=='apply')return
 if(applying.seen)applySay('Your answers are saved.')
 else{drawApply();applySay('Your answers are saved. They could not be read again yet.')}
 ;[...applying.box.querySelectorAll('button')].find(b=>b.key==='change')?.focus({preventScroll:true})
}
function forgetApply(){const asked=(applying.asked||0)+1;applying.box?.replaceChildren();for(const k in applying)delete applying[k];applying.asked=asked}
