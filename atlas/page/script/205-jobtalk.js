// Interviews and an offer on the page of an application (JOB-18). job_talks.py keeps them and moves the stage and the next step.
// What goes out each month is worked out here from the owner's finance records, and it is neither sent nor stored.
const talking={}
const TALKKIND={phone:'Phone screen',video:'Video call',onsite:'At their place',other:'Another way'}
const talkClock=t=>{const [h,m]=t.split(':').map(Number);return (h%12||12)+':'+String(m).padStart(2,'0')+(h>11?' PM':' AM')}
const talkIn=day=>{const n=-daysAgo(day+'T12:00');return n===0?'today':n===1?'tomorrow':n===-1?'yesterday':n>0?'in '+many(n,'day'):many(-n,'day')+' ago'}
const talkWhen=t=>dayOf(t.day+'T12:00')+(t.time?' at '+talkClock(t.time):'')+', '+talkIn(t.day)
const talkFill=(text,d,day)=>{const fill={title:flat(d.copy?.title||d.title),company:flat(d.copy?.company||d.company),day:day?dayOf(day+'T12:00'):''};return (day?text:text.replace(/ on \{day\}/g,'')).replace(/\{(title|company|day)\}/g,(_,k)=>fill[k])}
const talkOf=t=>({talks:t.talks,offer:t.offer})
const talkNow=()=>{const d=new Date();return String(d.getHours()).padStart(2,'0')+':'+String(d.getMinutes()).padStart(2,'0')}
// An interview without a time is over the next day, and one without a length takes an hour.
const talkOver=t=>t.time?new Date(t.day+'T'+t.time).getTime()+(t.minutes||60)*6e4<Date.now():t.day<today()
// One form for each application. It stays, with what was typed, until it is saved or left.
const talkHeld=(id=applying.id)=>talking.forms?.get(id)||null
const talkDrop=id=>talking.forms?.delete(id)
// The parts for this application, the most pressing first.
function talkParts(d){
 const out=talkList(d),f=talkHeld()
 // What the form belongs to can be gone, when another tab took it out or ended the application. What was typed is not.
 if(f&&!out.some(n=>n.contains(f.box)))out.unshift(f.box.className.includes('day-card')?f.box:applyPart('An interview that is not saved',f.box))
 return out
}
function talkList(d){
 const t=d.talk,open=['applied','recruiter_screen','interview','offer'].includes(d.decision.status);if(!t||!open&&!t.talks.length&&!t.offer)return []
 const ahead=t.talks.filter(x=>!talkOver(x)),past=t.talks.filter(talkOver),f=talkHeld(),at=k=>f?.key===k?[f.box]:null,mine=f?.was?talkFind(t.talks,f.was):-1
 const add=(name,k,go)=>jobButton(name,()=>talkOpen(d,k,go),k),out=[]
 if(open&&!t.talks.length&&!t.offer&&!f)return [applyPart('Did they answer?',el('p','Add the interview or the offer here. The stage and your next step follow.'),jobRowOf(add('Add an interview','add talk',()=>talkForm(d,null)),add('Add an offer','add offer',()=>talkOffer(d))))]
 if(t.offer||f?.key==='add offer'){const part=at('add offer')||at('offer')||[talkDeal(d,open)];out.push(...part)}
 const rows=x=>t.talks.indexOf(x),row=x=>{const i=rows(x),k='talk '+i;if(i===mine)return f.box
  const r=el('div','');r.className='talkrow';r.append(el('b',TALKKIND[x.kind]+' · '+talkWhen(x)),...[[x.minutes&&many(x.minutes,'minute'),x.who&&'with '+x.who].filter(Boolean).join(', '),x.where,x.notes].filter(Boolean).map(w=>el('p',w)))
  const b=add(talkOver(x)?'Note how it went':'Change',k,()=>talkForm(d,i));b.ariaLabel=b.textContent+': '+TALKKIND[x.kind]+' on '+dayOf(x.day+'T12:00');r.append(b);return r}
 if(t.talks.length||f?.key==='add talk')out.push(applyPart('Interviews',...ahead.map(row),...past.reverse().map(row),...(at('add talk')||(open&&t.talks.length<12?[jobRowOf(add('Add an interview','add talk',()=>talkForm(d,null)))]:[]))))
 const last=t.talks.filter(x=>talkOver(x)||x.day===today()&&!x.time).at(-1)
 if(open&&last&&daysAgo(last.day+'T12:00')<=7&&!t.offer)out.push(talkNote(d,'thanks','Say thank you',talkFill(t.ready.thanks,d,last.day),'Sent a thank-you.','The thank-you note'))
 if(open&&(ahead.length||f?.key==='ready'))out.push(...(at('ready')||[talkPrepare(d,add)]))
 if(open&&!t.offer&&f?.key!=='add offer')out.push(applyPart('Did they make an offer?',jobRowOf(add('Add an offer','add offer',()=>talkOffer(d)))))
 return out
}
function talkOpen(d,key,make){
 const had=talkHeld();if(had?.busy)return
 if(had?.touched&&had.key!==key){applySay('Save or leave the form that is open first.');had.box.querySelector('input,textarea,select').focus();return}
 const f={id:d.id,key,now:d.talk,said:el('p','')};f.said.role='status';(talking.forms??=new Map()).set(d.id,f);f.box=make();f.box.addEventListener('input',()=>{if(!f.busy){f.touched=true;f.said.textContent=''}})
 drawApply();f.box.querySelector('input,textarea,select').focus()
}
function talkField(label,tag,value,more={}){
 const l=el('label',label),n=el(tag,'');n.className='field'
 if(tag==='select')n.append(...Object.entries(more.of).map(([k,name])=>{const o=el('option',name);o.value=k;return o}))
 const {of,...rest}=more;n.autocomplete='off';Object.assign(n,rest);n.value=value??'';l.append(n);return [l,n]
}
const talkTwo=(...n)=>{const r=el('div','');r.className='limitrow';r.append(...n);return r}
function talkButtons(save,...more){
 const f=talkHeld(),go=jobButton('Save',save,'talk save'),off=jobButton('Leave as it was',async()=>{if(f.busy)return;const k=f.key;talkDrop(f.id);applying.seen='';drawApply();talkBack(k);await loadApply()},'talk leave');go.className='solid';return [f.said,jobRowOf(go,off,...more)]
}
const talkBack=k=>([...applying.box.querySelectorAll('button')].find(b=>b.key===k)||applying.box.querySelector('.jobtitle')).focus({preventScroll:true})
function talkForm(d,at){
 const f=talkHeld(),was=at==null?null:d.talk.talks[at],[day,dayN]=talkField('Day','input',was?.day,{type:'date'}),[time,timeN]=talkField('Time, on your clock','input',was?.time,{type:'time'}),[kind,kindN]=talkField('How it is held','select',was?.kind||'video',{of:TALKKIND}),[mins,minsN]=talkField('How many minutes','input',was?.minutes,{inputMode:'numeric',maxLength:4}),[who,whoN]=talkField('With whom','input',was?.who,{maxLength:300}),[where,whereN]=talkField('Where, or the link','input',was?.where,{maxLength:1000}),[notes,notesN]=talkField('Your notes','textarea',was?.notes,{maxLength:4000,rows:4})
 const save=()=>{
  if(!dayN.value){f.said.textContent='Put in the day first.';dayN.focus();return}
  const typed=minsN.value.trim(),minutes=typed?Number(typed):null;if(typed&&!(Number.isInteger(minutes)&&minutes>0&&minutes<=1440)){f.said.textContent='Minutes are a whole number, up to 1440.';minsN.focus();return}
  const now={day:dayN.value,time:timeN.value.slice(0,5),kind:kindN.value,minutes,who:whoN.value.trim(),where:whereN.value.trim(),notes:notesN.value.trim()}
  // Its place is found by what it said, because another tab can have added or taken out one.
  talkSave(f,t=>{const i=talkFind(t.talks,f.was);return {...t,talks:i<0?[...t.talks,now]:t.talks.map((x,j)=>j===i?now:x)}},'The interview is saved.',now)
 }
 const out=was&&jobButton('Take it out',()=>talkSave(f,t=>{const i=talkFind(t.talks,f.was);return {...t,talks:t.talks.filter((x,j)=>j!==i)}},'The interview is taken out.',null,true),'talk out')
 f.was=was;const box=el('div','');box.className='talkform';box.append(talkTwo(day,time,kind,mins),who,where,notes,el('p','Leave a passcode in the invitation. Atlas refuses what looks like a password.'),...talkButtons(save,...(out?[out]:[])));return box
}
function talkReady(d){
 const f=talkHeld(),r=d.talk.ready,list=el('div',''),add=s=>{const b=el('div',''),[q,qn]=talkField('What happened, in a few words','input',s.title,{maxLength:200}),[w,wn]=talkField('How you tell it','textarea',s.text,{maxLength:4000,rows:4}),out=jobButton('Take it out',()=>{if(f.busy)return;f.touched=true;const next=b.nextSibling||b.previousSibling;b.remove();(next?.querySelector('input')||more).focus()});out.ariaLabel='Take out: '+(s.title||'the new story');b.className='applyedit';b.read=()=>({title:qn.value.trim(),text:wn.value.trim()});b.append(q,w,out);list.append(b);return qn}
 const more=jobButton('Add a story',()=>{if(f.busy)return;if(list.children.length>=30){f.said.textContent='30 stories are the most.';return}add({title:'',text:''}).focus()}),[ask,askN]=talkField('What you ask them, one on each line','textarea',r.questions.join('\n'),{rows:6,maxLength:9500}),[thanks,thanksN]=talkField('Wording of the thank-you','textarea',r.thanks,{rows:8,maxLength:4000}),[wait,waitN]=talkField('Wording that asks for more time','textarea',r.more_time,{rows:8,maxLength:4000})
 r.stories.forEach(add)
 const save=()=>talkSend(f,'job-search/talks/ready',()=>({revision:f.now.ready.revision,ready:JSON.stringify(f.sending={stories:[...list.children].map(b=>b.read()).filter(s=>s.title||s.text),questions:askN.value.split('\n').map(t=>t.trim()).filter(Boolean),thanks:thanksN.value.trim(),more_time:waitN.value.trim()})}),t=>({stories:t.ready.stories,questions:t.ready.questions,thanks:t.ready.thanks,more_time:t.ready.more_time}),()=>'Your stories and wording are saved.')
 return applyPart('Your stories, questions and wording',list,jobRowOf(more),ask,thanks,wait,el('p','{title}, {company} and {day} are filled in for each job.'),...talkButtons(save))
}
const talkFind=(talks,was)=>was?talks.findIndex(t=>talkSame(t,was)):-1
// edit makes this one change to what Atlas holds, so that what another tab saved beside it stays. item is the interview it saves.
const talkSave=(f,edit,done,item,out)=>{f.item=item;f.out=out;return talkSend(f,'job-search/talks/save',()=>({posting:f.id,version:f.now.version,revision:f.now.revision,day:today(),time:talkNow(),told:JSON.stringify(f.sending=edit(talkOf(f.now)))}),talkOf,r=>done+(r?.kept_step?' Your own next step stays as you typed it.':r?.moved?' The stage and your next step follow.':''))}
// Sends one form. What was typed stays until Atlas has said that it is kept.
async function talkSend(f,path,body,heldIn,done){
 if(f.busy)return
 const current=session;f.busy=true;f.said.textContent='Saving…';talkLock(f,true)
 let failed=null,now=null,got=null
 try{got=await api(path,body())}catch(e){failed=e}
 if(current===session&&failed?.status===409)now=await talkRead(f.id).catch(()=>null)
 if(current!==session)return
 f.busy=false;talkLock(f,false)
 if(failed){
  const late=now&&(f.lost&&talkSame(heldIn(now),f.lost)||!!f.lostItem&&talkFind(now.talks,f.lostItem)>=0)
  if(failed.lost){f.lost=f.sending;f.lostItem=f.item}
  // It is out already, whoever took it out.
  if(now&&f.out&&f.was&&talkFind(now.talks,f.was)<0){talkDrop(f.id);applying.seen='';if(applying.id===f.id){await loadApply();if(current!==session)return;applySay('The interview is not there any more.');talkBack('add talk')}loadJobs();return}
  // An earlier press whose answer was lost was kept after all, and nothing was changed since.
  if(!late||!(f.lostItem?f.item&&talkSame(f.lostItem,f.item):talkSame(f.lost,f.sending))){
   const before=f.was;if(now){f.now=now;if(late&&f.lostItem)f.was=f.lostItem}
   const gone=now&&!late&&before&&talkFind(now.talks,before)<0
   f.said.textContent=failed.lost?'Atlas did not answer. This may be saved or not. Press Save again, it counts once.':late?'Your earlier press was saved after all. What you changed since is not. Press Save to keep it too.':gone?'This interview was changed or taken out elsewhere, so yours is not saved. Press Save to put yours beside what is there now, or Leave as it was to see it.':now?'Something was changed elsewhere, so this is not saved yet. Press Save to '+(f.item||f.key.startsWith('talk ')?'save it beside that':'put yours in its place')+', or Leave as it was to see the other.':'Not saved. '+failed.message.replace(/^Nothing was saved\. /,'');return
  }
 }
 const k=f.key;talkDrop(f.id)
 const here=()=>current===session&&applying.id===f.id&&jobs.view==='apply'
 let read=null;if(here()){applying.seen='';read=await loadApply()}
 if(current!==session)return
 if(here()){if(read===false)drawApply();applySay(done(got)+(read!==false?'':' It could not be read again yet, so the page still shows what was there before.'));talkBack(k)}
 loadJobs();loadHunt()
}
const talkLock=(f,on)=>{for(const n of f.box.querySelectorAll('input,textarea'))n.readOnly=on;for(const n of f.box.querySelectorAll('select'))n.disabled=on}
// Atlas keeps the interviews by their day. The order in which they were sent is no difference.
const talkSame=(a,b)=>{const at=t=>t.day+(t.time||'24'),plain=o=>Array.isArray(o)?o.map(plain):o&&typeof o==='object'?Object.fromEntries(Object.keys(o).sort().map(k=>[k,k==='talks'?[...o[k]].sort((x,y)=>at(x)<at(y)?-1:at(x)>at(y)?1:0).map(plain):plain(o[k])])):o;return JSON.stringify(plain(a))===JSON.stringify(plain(b))}
const talkRead=id=>api('job-search/talks/postings/'+encodeURIComponent(id)+'?day='+today(),undefined,false,15)
function talkPrepare(d,add){
 const t=d.talk,list=el('ul',''),told=t.ready.stories.filter(s=>s.text),box=applyPart('Get ready',el('p',t.asked.length?'The posting names these. Have a story for each.':t.knows?'The posting names no skill that Atlas knows. Read it once more below.':'Atlas does not know your skills yet, so it cannot say what they will ask about.'))
 list.className='talkasks';list.append(...t.asked.map(a=>{const l=el('li',''),b=el('b',a.skill);l.append(b,el('span',(a.has===true?'On the resume you sent. ':a.has===false?'Not on the resume you sent. ':'')+(a.stories.length?'Tell: '+listOf(a.stories)+'.':'No story yet.')));l.className=a.stories.length||a.has!==false?'':'warn';return l}))
 if(t.asked.length)box.append(list)
 if(told.length){const all=el('details',''),s=el('summary',many(told.length,'story','stories')+' of yours');s.key='stories';all.open=!!talking.stories;all.ontoggle=()=>{talking.stories=all.open};all.append(s,...told.flatMap(x=>{const p=el('p',x.text);p.className='talkstory';return [el('h5',x.title),p]}));box.append(all)}
 if(t.ready.questions.length){const u=el('ul','');u.append(...t.ready.questions.map(q=>el('li',q)));box.append(el('h5','Ask them'),u)}
 const pay=[t.pay?'The posting pays up to '+jobMoney(t.pay)+' a year.':'The posting names no pay.',t.floor!=null?'Your lowest is '+jobMoney(t.floor)+'.':''].filter(Boolean).join(' ')
 box.append(el('h5','If they ask about pay'),el('p',pay),jobRowOf(add('Change stories and questions','ready',()=>talkReady(d))));return box
}
// A note to copy. What was changed in it stays for this job until it is sent.
function talkNote(d,k,title,text,line,name){
 const own=applyOwn(),[label,box]=talkField(name,'textarea',own[k]??text,{rows:8});box.key='note '+k;box.oninput=()=>{own[k]=box.value}
 const copy=jobButton('Copy it',()=>applyCopy(box.value,box,name),'copy '+k),went=line&&jobButton('I sent it',()=>doJob(d,{note:line,day:today()},'Noted.',null,k),'sent '+k);copy.ariaLabel='Copy '+name.charAt(0).toLowerCase()+name.slice(1)
 return applyPart(title,label,el('p','Atlas sends nothing. Copy it into your own mail.'),jobRowOf(copy,...(went?[went]:[])))
}
const TALKPER={year:'a year',hour:'an hour'}
function talkOffer(d){
 const f=talkHeld(),o=d.talk.offer,money=(name,v,more)=>talkField(name,'input',v,{inputMode:'decimal',maxLength:14,...more}),[pay,payN]=money('Pay, $',o?.pay),[per,perN]=talkField('For','select',o?.per||'year',{of:TALKPER}),[hours,hoursN]=money('Hours a week, for pay by the hour',o?.hours??40),[extra,extraN]=money('Extra in a year, $',o?.extra||''),[costs,costsN]=money('You pay for insurance each month, $',o?.costs||''),[share,shareN]=money('Share left after tax, before insurance, %',o?.share??75),[start,startN]=talkField('First day','input',o?.start,{type:'date'}),[by,byN]=talkField('Answer by','input',o?.answer_by,{type:'date'}),[notes,notesN]=talkField('Your notes','textarea',o?.notes,{maxLength:4000,rows:3})
 const show=()=>{hours.hidden=perN.value!=='hour'};perN.onchange=show;show()
 const save=()=>{
  const read=(n,name,none)=>{const t=n.value.replace(/[$,%\s]/g,'');if(!t&&none!=null)return none;const v=Number(t);if(!t||!Number.isFinite(v)||v<0){f.said.textContent=name+' is not a number.';n.focus();throw null}return v}
  let offer;try{offer={pay:read(payN,'Pay'),per:perN.value,hours:perN.value==='hour'?read(hoursN,'Hours a week',40):o?.hours??40,extra:read(extraN,'The extra',0),costs:read(costsN,'What you pay for insurance',0),share:read(shareN,'The share after tax',75),start:startN.value,answer_by:byN.value,notes:notesN.value.trim()}}catch(e){if(e)throw e;return}
  talkSave(f,t=>({...t,offer:{...offer,accepted:!!t.offer?.accepted}}),'The offer is saved.')
 }
 return applyPart('The offer',talkTwo(pay,per,hours,extra),talkTwo(costs,share),talkTwo(by,start),el('p','The share after tax is your own estimate. 75% is only a place to begin. Your last pay slip helps, but leave the insurance out of it, because it has its own field.'),notes,...talkButtons(save,...(o?[jobButton('Take it out',()=>talkSave(f,t=>({...t,offer:null}),'The offer is taken out. The stage stays as it is.'),'offer out')]:[])))
}
function talkDeal(d,open){
 const t=d.talk,o=t.offer,[year,month]=t.worth,box=el('dl',''),add=(name,value,more='',tone='')=>{const r=el('div',''),h=el('dd',more);h.className=tone;r.append(el('dt',name),el('dd',value),h);box.append(r)},m=talking.money
 box.className='jobfacts';talkMoney()
 add('Pay',jobMoney(year)+' a year',t.floor==null?'Your lowest is not known':year<t.floor?jobMoney(t.floor-year)+' below your lowest':year>t.floor?jobMoney(year-t.floor)+' above your lowest':'At your lowest',t.floor==null?'':year<t.floor?'warn':'ok')
 add('In your account each month','about '+jobMoney(Math.max(0,month)),o.share+'% of the pay'+(o.costs?', less '+jobMoney(o.costs)+' for insurance':'')+'. Rough')
 if(!m)add('Goes out each month','Reading Finance…')
 else if(m.goes==null)add('Goes out each month','Not known',m.why)
 else{const left=month-Math.round(m.goes);add('Goes out each month',jobMoney(m.goes),m.doubts?'As Finance has it, with '+many(m.doubts,'doubt'):'As Finance has it');add('Left each month',left<0?'about '+jobMoney(-left)+' short':'about '+jobMoney(left),left<0?'This pay does not cover it':'',left<0?'warn':'ok')}
 add('Where',(d.location||'Place unknown')+(t.mode&&t.mode!=='unknown'?', '+t.mode:''),t.mode==='remote'?'No commute':t.drive==null?'Commute not known':many(t.drive,'minute')+' away')
 add('Answer by',o.answer_by?dayOf(o.answer_by+'T12:00'):'Not said',o.accepted?'You accepted':o.answer_by?talkIn(o.answer_by):'',o.accepted?'ok':o.answer_by&&o.answer_by<=today()?'warn':'');add('First day',o.start?dayOf(o.start+'T12:00'):'Not said')
 const part=applyPart('The offer',box,...(o.notes?[el('p',o.notes)]:[])),rivals=t.others.filter(x=>x.offer),talks=t.others.filter(x=>x.talk)
 if(rivals.length)part.append(el('h5','Your other '+(rivals.length===1?'offer':'offers')),...rivals.map(x=>{const n=x.offer.yearly-year,b=jobButton('',()=>openApply(x.id),'other '+x.id);b.className='talkother';b.append(el('b',x.title+' at '+x.company),el('small',jobMoney(x.offer.yearly)+' a year, '+(n?jobMoney(Math.abs(n))+(n<0?' less':' more'):'the same')+'. About '+jobMoney(Math.max(0,x.offer.monthly))+' in your account each month.'+(x.offer.answer_by?' Answer by '+dayOf(x.offer.answer_by+'T12:00')+'.':'')));return b}))
 if(talks.length)part.append(el('p','You also have '+listOf(talks.map(x=>'an interview at '+flat(x.company)+' '+talkIn(x.talk.day)))+'.'))
 if(!open)return part
 const change=jobButton('Change the offer',()=>talkOpen(d,'offer',()=>talkOffer(d)),'offer'),mark=(name,accepted,done,key)=>jobButton(name,()=>talkMark(d,accepted,done),key)
 if(o.accepted){part.append(jobRowOf(change,mark('I have not accepted it',false,'It is an open offer again.','not accepted')));return part}
 const more=el('details',''),s=el('summary','Ask for more time');s.key='more time';more.open=!!talking.wait;more.ontoggle=()=>{talking.wait=more.open};more.append(s,...talkNote(d,'more_time','',talkFill(t.ready.more_time,d,''),'Asked for more time.','The note that asks for time').childNodes)
 more.querySelector('h4')?.remove()
 part.append(more,jobRowOf(mark('I accepted',true,'You accepted “'+clipped(d.title)+'”.','accepted'),jobButton('I said no',()=>doJob(d,{status:'withdrawn',note:'Said no to the offer.',day:today(),next_action:'',next_action_at:''},'“'+clipped(d.title)+'” is withdrawn.'),'declined'),change))
 return part
}
// Marks the offer as accepted or not. It is one press, and what became of it stands at the top.
async function talkMark(d,accepted,done){
 if(talking.marking)return
 const current=session;talking.marking=true;applySay('Saving…')
 try{const r=await api('job-search/talks/save',{posting:d.id,version:d.talk.version,revision:d.talk.revision,day:today(),time:talkNow(),told:JSON.stringify({...talkOf(d.talk),offer:{...d.talk.offer,accepted}})});if(current!==session)return;done+=r.kept_step?' Your own next step stays as you typed it.':accepted&&d.talk.offer.start?' Your next step is the first day.':''}
 catch(e){if(current!==session)return;done=e.lost?'Atlas did not answer. This may be saved or not. The page shows it once Atlas answers.':'Not saved. '+e.message}
 talking.marking=false
 if(applying.id===d.id){applying.seen='';const read=await loadApply();if(current!==session)return;if(read===false)drawApply();jobs.told={text:done};drawJobs();talkBack('offer')}
 loadJobs()
}
// What goes out each month, as the card How long the cash lasts has it. Read again each time an application is opened.
async function talkMoney(){
 if(talking.money||talking.asking)return
 const current=session;talking.asking=true;let found
 try{
  const d=await api('ledger/screen',undefined,false,60);if(current!==session)return
  if(!d.records)found={why:'Finance holds no records yet'}
  else{
   const files=JSON.parse(d.records),p=FinancePlan.plan(files,d.settings?JSON.parse(d.settings):null,{now:new Date()}),newest=Object.values(files['finance-data'].transactions).reduce((m,r)=>r.status==='posted'&&/^\d{4}-\d\d-\d\d$/.test(r.date)&&r.date<=p.today&&r.date>m?r.date:m,'')
   if(!newest||daysOld(newest)>FinanceFigures.parts.RECORDS_OLD_DAYS)found={why:'The records in Finance are too old'}
   else if(!p.runway.value){const why=p.runway.unknown.find(t=>!finSettingName(t));found={why:why?'Finance cannot say. '+finPlain(why):p.runway.unknown.every(t=>t.startsWith('plan.'))?'Finance cannot say until you answer its question on How long the cash lasts':'Finance cannot say, because private settings are missing'}}
   else found={goes:p.runway.value.spending,doubts:p.runway.doubts.length+(p.runway.value.attention||[]).filter(a=>['charged_after_cancel','payment_not_seen','card_gap'].includes(a.kind)).length}
  }
 }catch(e){found={why:'Finance could not be read. '+finPlain(e.message)}}
 if(current!==session)return
 talking.asking=false;talking.money=found;if(jobs.view==='apply')drawApply()
}
function forgetTalk(){for(const k in talking)delete talking[k]}
