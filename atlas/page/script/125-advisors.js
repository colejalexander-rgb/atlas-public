// The two advisors, ADV-8. Only the owner has them, and they are read from their own address when the section is read. Every word of a
// question, an answer and a reason is untrusted, so it is only ever shown as text.
const advisorBox=el('div',''),advisors={listed:0,data:null,open:new Map(),older:false,drawn:'',parts:null}
const ASKED={waiting:'Waiting',asking:'Asking',answered:'Answered',failed:'Failed',unclear:'Unclear'}
const dotted=t=>/[.?!]$/.test(t)?t:t+'.',ownsAdvisors=()=>!!overview?.identity.scopes.includes('owner')
const causeWords=q=>{const [kind,task]=q.cause.split(':');return kind==='owner'?'You asked':(kind==='failures'?'Asked after job '+task+' failed three times':kind==='design'?'Asked about the finished design in job '+task:'Job '+task+' asked')+' · kept by '+(q.asked_by==='owner'?'you':q.asked_by)}
// A week begins at midnight, so its day says enough.
const weekDay=t=>new Date(t*1000).toLocaleDateString([],{weekday:'short',month:'short',day:'numeric'})
// What keeps an advisor from being asked now. A reason of the whole advisor comes first, then the week, then why the oldest question waits.
const stops=(a,all)=>a.why||(a.left?all.filter(q=>q.advisor===a.name&&q.state==='waiting').pop()?.why:'This week’s questions are used. The next week begins '+weekDay(a.next_week_epoch))
// Made once, so news never wipes what is being typed.
function advisorCard(name,label){
 const box=el('div',''),head=el('div',''),title=el('h3',label),word=el('b',''),shown=el('div',''),stop=el('p',''),terms=el('div',''),more=el('details',''),note=el('p',''),said=el('p','')
 const count=el('input',''),pick=el('select',''),pickName=name==='astra'?'Model for Astra':'When Fable’s limit is reached'
 box.className='host';head.className='row';head.append(title,word);stop.className='stop';note.role=said.role='status';count.type='number';count.min=0;count.max=20;count.step=1;count.className=pick.className='field'
 let a=null,typed=false,listed=null,why='',asking=false,agreement=''
 const options=all=>{const keep=pick.value;pick.replaceChildren(...all.map(([v,t])=>{const o=el('option',t);o.value=v;return o}));pick.value=all.some(o=>o[0]===keep)?keep:''}
 const choices=()=>{
  if(name==='fable')return options([['wait','Wait for Fable'],['opus','Ask Opus instead']])
  const known=listed||[],more=a.model&&!known.some(m=>m.id===a.model)?[{id:a.model,name:a.model}]:[]
  options([['','Not chosen'],...more.concat(known).map(m=>[m.id,m.name])])
 }
 const fill=()=>{choices();count.value=a.per_week;pick.value=name==='astra'?a.model||'':a.stand_in;typed=false}
 // OpenAI is asked for its list only when the owner opens the settings.
 const models=async()=>{
  if(name!=='astra'||!more.open||listed||asking||!a)return
  const current=session;asking=true;why='';note.textContent='Reading the models…'
  try{const m=await api('chat/models',undefined,false,60);if(current!==session)return;listed=m.models;why=m.models.length?'':'OpenAI lists no model for this account.'}
  catch(e){if(current!==session)return;why='The models could not be read. '+(e.status===404?'The connection to ChatGPT is off.':dotted(e.message))}
  finally{asking=false}
  const chosen=pick.value;choices();pick.value=chosen;note.textContent=why
 }
 const turn=async enabled=>{said.textContent='';try{await api('advisors/'+name+'/switch',{revision:a.revision,enabled,...(enabled&&{zone:Intl.DateTimeFormat().resolvedOptions().timeZone,agree:name==='astra'})})}catch(e){said.textContent=e.message;throw e}}
 const flip=action('Switch on '+label,()=>turn(!a.enabled)),again=action('Agree again',()=>turn(true))
 const save=action('Save '+label+' settings',async()=>{
  note.textContent=''
  try{
   const n=String(count.value).trim();if(!/^\d+$/.test(n)||+n>20)throw Error('Choose a number from 0 to 20.')
   await api('advisors/'+name+'/settings',{revision:a.revision,per_week:+n,model:name==='astra'?pick.value||null:null,stand_in:name==='fable'?pick.value:'wait'})
   typed=false;more.open=false
  }catch(e){note.textContent=e.message;throw e}
 })
 count.oninput=pick.onchange=()=>{typed=true;note.textContent=''}
 more.append(el('summary',label+' settings'))
 for(const [text,n] of [['Questions a week for '+label,count],[pickName,pick]]){const l=el('label',text);n.ariaLabel=text;l.append(n);more.append(l)}
 more.append(save,note);more.ontoggle=models
 box.append(head,shown,stop,...(name==='fable'?[el('p','No worker asks Fable yet, so its questions wait.')]:[]),terms,flip,again,said,more)
 box.renew=(next,all,words)=>{
  const old=a;a=next;agreement=words
  word.textContent=a.enabled?'On':'Off'
  shown.replaceChildren(facts([['Questions left this week',a.left+' of '+a.per_week],['Number a week',String(a.per_week)],
   ...(name==='astra'?[['Model',a.model||'None chosen']]:[['At Fable’s limit',a.stand_in==='opus'?'Opus answers instead':'The question waits']]),['Next week begins',weekDay(a.next_week_epoch)]]))
  const why=stops(a,all);stop.textContent=why?dotted(why):'';stop.hidden=!why
  const given=name==='astra'&&a.agreed_epoch
  terms.replaceChildren(...(name!=='astra'?[]:given?[el('p','You agreed '+moment(a.agreed_epoch)+'. '+dotted(agreement))]:[el('p',dotted(agreement)),...(chat.on?[el('p','Sign in with ChatGPT under Chat first.')]:[])]))
  flip.textContent=a.enabled?'Switch off '+label:name==='astra'?'Agree and switch on Astra':'Switch on '+label
  again.hidden=!(name==='astra'&&a.enabled&&!given)
  if(!typed)fill()
  else if(old&&['per_week','model','stand_in'].some(k=>old[k]!==a[k]))note.textContent=label+' was changed elsewhere meanwhile. Saving keeps what is typed here.'
 }
 return box
}
function askForm(){
 const box=el('details',''),who=el('select',''),what=el('textarea',''),lean=el('textarea',''),hint=el('p',''),note=el('p','')
 box.className='ask';note.role='status';what.rows=4;what.maxLength=8000;lean.rows=2;lean.maxLength=2000
 who.append(...[['fable','Fable'],['astra','Astra']].map(([v,t])=>{const o=el('option',t);o.value=v;return o}));who.value='fable'
 box.append(el('summary','Ask an advisor'),el('p','Write one hard question. No note, record or file of yours goes with it.'))
 for(const [text,n] of [['Advisor to ask',who],['Your question',what],['What you would do (optional)',lean]]){const l=el('label',text);n.className='field';n.ariaLabel=text;l.append(n);box.append(l)}
 box.renew=()=>{const a=advisors.data?.advisors.find(a=>a.name===who.value),why=a&&stops(a,advisors.data.questions);hint.textContent=why?dotted(why):'';hint.hidden=!why}
 who.onchange=()=>{note.textContent='';box.renew()};what.oninput=lean.oninput=()=>{note.textContent=''}
 box.append(hint,action('Ask',async()=>{
  const all=[who,what,lean];note.textContent=''
  for(const n of all)n.disabled=true
  try{
   if(!what.value.trim())throw Error('Write a question first.')
   const r=await api('advisors/ask',{advisor:who.value,question:what.value,lean:lean.value.trim()?lean.value:null})
   what.value=lean.value='';note.textContent='Kept as question '+r.question+'. It is listed below.'
  }catch(e){note.textContent=e.message;throw e}finally{for(const n of all)n.disabled=false}
 }),note)
 return box
}
function advisorParts(){
 if(advisors.parts)return advisors.parts
 const p=advisors.parts={status:el('p',''),cards:el('div',''),form:askForm(),list:el('div',''),each:{}}
 p.status.role='status';p.cards.className='advisors';p.list.className='asked'
 for(const [name,label] of [['fable','Fable'],['astra','Astra']])p.cards.append(p.each[name]=advisorCard(name,label))
 advisorBox.replaceChildren(el('h2','Advisors'),el('p','Fable and Astra answer a few hard questions a week. An answer is advice, and nothing acts on it. Astra is real: it uses your ChatGPT plan.'),p.status,p.cards,p.form,p.list)
 return p
}
// Exactly as sent, in a box of its own that the keyboard can scroll.
function exact(title,text,key){const pre=el('pre',text);pre.tabIndex=0;pre.key=key;pre.role='region';pre.ariaLabel=title;return [el('h4',title),pre]}
function questionRow(q){
 const n=q.question,label=q.advisor==='fable'?'Fable':'Astra',held=advisors.open.get(n),d=held?.data
 const row=item('Question '+n+' to '+label,ASKED[q.state]||q.state,q.opening,causeWords(q)+' · '+moment(q.asked_epoch),q.why&&dotted(q.why),q.state==='answered'&&'Answered by '+q.answered_by+', '+moment(q.ended_epoch))
 row.className='item is-'+q.state
 const press=(text,key,run)=>{const b=el('button',text);b.key=key;b.onclick=run;b.style.margin='4px 8px 4px 0';return b}
 const read=press((held?'Hide':'Read')+' question '+n,'read '+n,()=>{held?advisors.open.delete(n):advisors.open.set(n,{});drawAdvisors();readOpen()});read.ariaExpanded=String(!!held)
 row.append(read)
 if(q.state==='waiting'){const b=action('Withdraw question '+n,async()=>{await api('advisors/'+n+'/withdraw',{});advisors.back='read '+n});b.className='';b.key='withdraw '+n;row.append(b)}
 if(held){
  if(q.state==='answered')row.append(...exact('Advice from '+q.answered_by+'. It decides nothing.',q.answer,'answer '+n))
  if(held.error)row.append(el('p','What was sent could not be read. '+held.error))
  else if(!d)row.append(el('p','Loading…'))
  else{
   // Only an answer proves that it left. The line above says what is known about the others.
   const title=q.state==='answered'?'What was sent':'The full text'
   row.append(...exact(title+': instructions',d.about,'about '+n),...exact(title+': question',d.text,'text '+n))
   if(d.tokens_in!=null||d.tokens_out!=null)row.append(el('p','Tokens in '+(d.tokens_in??'unknown')+', out '+(d.tokens_out??'unknown')))
  }
 }
 return row
}
function drawAdvisors(){
 const d=advisors.data;if(!d)return
 const p=advisorParts(),all=d.questions,now=JSON.stringify([d,[...advisors.open].map(([n,h])=>[n,!!h.data,h.error]),advisors.older])
 p.status.textContent='';p.cards.hidden=p.list.hidden=false
 for(const a of d.advisors)p.each[a.name]?.renew(a,all,d.agreement)
 p.form.renew()
 if(now!==advisors.drawn){
  advisors.drawn=now
  const held=p.list.contains?.(document.activeElement)&&document.activeElement.key,shown=advisors.older?all:all.filter((q,i)=>i<5||q.state==='waiting'||advisors.open.has(q.question))
  const older=el('button',advisors.older?'Show fewer questions':'Show older questions ('+(all.length-shown.length)+')');older.key='older';older.onclick=()=>{advisors.older=!advisors.older;drawAdvisors()}
  p.list.replaceChildren(el('h3','Questions'),...shown.map(questionRow),...(all.length?[]:[el('p','Nothing is asked yet.')]),...(advisors.older&&all.length>5||shown.length<all.length?[older]:[]))
  if(held){const n=[...p.list.querySelectorAll('button,pre')];(n.find(x=>x.key===held)||n.find(x=>x.key==='read '+held.split(' ')[1])||n[0])?.focus({preventScroll:true})}
 }
 // A press that took its own button away leaves the keyboard on the question it was about.
 if(advisors.back){const n=[...p.list.querySelectorAll('button')].find(n=>n.key===advisors.back);advisors.back='';if(n&&(!document.activeElement||document.activeElement===document.body))n.focus({preventScroll:true})}
}
// The text of an opened question is read once, and again when the question has moved on.
async function readOpen(){
 const current=session
 for(const [n,held] of [...advisors.open]){
  const q=advisors.data?.questions.find(q=>q.question===n),mark=q&&q.state+' '+q.sent_epoch+' '+q.ended_epoch
  if(!q||held.mark===mark&&!held.error)continue
  held.mark=mark
  try{const d=await api('advisors/'+n,undefined,false,10);if(current!==session||advisors.open.get(n)!==held)continue;held.data=d;held.error=''}
  catch(e){if(current!==session)return;held.error=e.message;held.data=null}
  drawAdvisors()
 }
}
async function loadAdvisors(){
 if(!ownsAdvisors())return
 const current=session,mine=++advisors.listed,old=()=>current!==session||mine!==advisors.listed,p=advisorParts()
 if(!advisors.data){p.status.textContent='Loading advisors…';p.cards.hidden=p.list.hidden=true}
 let d
 try{d=await api('advisors',undefined,false,10)}catch(e){if(!old())lostAdvisors('The advisors are unavailable. '+e.message);return}
 if(old())return
 advisors.data=d;drawAdvisors();await readOpen()
}
// What was read is dropped with the rest of the section. What is being typed stays.
function lostAdvisors(why){
 advisors.listed++;advisors.data=null;advisors.drawn=''
 for(const held of advisors.open.values()){held.data=null;held.mark=''}
 const p=advisors.parts;if(!p)return
 p.cards.hidden=p.list.hidden=true;p.list.replaceChildren();p.status.textContent=why||''
}
// Signing out leaves nothing behind.
function forgetAdvisors(){lostAdvisors();advisors.open.clear();advisors.older=false;advisors.back='';advisors.parts=null;advisorBox.replaceChildren()}
