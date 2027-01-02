// The Product Owner of Job Search (OWNER-01): its daily note, its tickets, what it sends and its own notes. Whatever it wrote goes in as text,
// and only a press of the owner's makes work of a ticket.
const ownerBox=el('details',''),owning={data:null,tickets:null,lost:'',asked:0,drawn:'',back:'',open:new Set(),forms:new Map(),runs:null,older:null,sent:new Map(),preview:null,parts:null,said:''}
// The control used last, so that drawing again never leaves the keyboard nowhere, and never on one the owner has left.
for(const kind of ['focusin','pointerdown'])document.addEventListener?.(kind,e=>{const n=ownerBox.contains?.(e.target)&&e.target.closest('button,summary,pre,.field');owning.back=n&&n.key||''})
ownerBox.id='jobowner';ownerBox.className='host';ownerBox.hidden=true
const ownerHost=el('div','');ownerHost.append(ownerBox)      // the sections of the page are shown and hidden as a whole
// Opens it on the Agents page, and one of its parts.
function openOwner(part){
 if(part)owning.open.add(part)
 ownerBox.open=true;goTo('Agents',()=>owning.parts&&([...ownerBox.querySelectorAll('summary')].find(s=>s.key===(part?'part '+part:'owner'))));drawOwner(true);loadOwner()
}
const RUNWORDS={asking:'Reading',done:'Done',failed:'Failed',unclear:'Unclear'}
const byWhom=r=>r.simulated?'the pretend AI':r.answered_by||'a real AI'
const runLine=r=>(r.kind==='career'?'Look at your direction':r.kind==='week'?'Weekly look':'Daily look')+' on '+dayOf(r.day+'T12:00')+' by '+byWhom(r)
async function loadOwner(){
 if(!overview?.identity.scopes.includes('owner'))return
 const current=session,mine=++owning.asked,old=()=>current!==session||mine!==owning.asked
 try{
  const d=await api('owners',undefined,false,10),o=d.owners.find(o=>o.area==='job-search')||null
  const [t,runs,older]=o&&ownerBox.open?await Promise.all([api('tickets?agent='+o.agent,undefined,false,10),owning.open.has('runs')?api('owners/'+o.agent+'/runs',undefined,false,10):null,owning.open.has('notes')?api('owners/'+o.agent+'/notes',undefined,false,10):null]):[null,null,null]
  if(old())return
  owning.data={owner:o};owning.tickets=t;owning.runs=runs?.runs||null;owning.older=older?.notes||null;owning.lost=''
 }catch(e){if(old())return;owning.lost=e.message}
 drawOwner()
}
// A part that opens and closes. It stays as it was when the rest is drawn again.
function ownerPart(key,title,...inside){
 const box=el('details','');box.className='ownerpart';box.open=owning.open.has(key);const head=el('summary',title);head.key='part '+key;box.append(head,...inside)
 box.ontoggle=()=>{if(!box.isConnected||box.open===owning.open.has(key))return;box.open?owning.open.add(key):owning.open.delete(key);if(box.open)loadOwner()}
 return box
}
const ownerText=text=>{const n=el('p',text);n.className='said';return n}
const ownerExact=(title,text,key)=>{const pre=el('pre',text);pre.tabIndex=0;pre.key=key;pre.role='region';pre.ariaLabel=title;return [el('h4',title),pre]}
const ownerDo=(path,body,o)=>api('owners/'+o.agent+'/'+path,{revision:o.revision,...body})
// Its own button words, so that a press on one ticket can never be taken for another.
const ownerPress=(text,key,work,plain)=>{const b=action(text,work);b.key=key;if(plain)b.className='';return b}
const ownerField=(label,n,value='')=>{const l=el('label',label);n.className='field';n.ariaLabel=label;n.value=value;n.key??=label;l.append(n);return l}
const ownerArea=(rows,most)=>{const n=el('textarea','');n.rows=rows;n.maxLength=most;return n}
function ticketForms(t){
 const key=t.ticket+' '+t.revision,held=owning.forms.get(key);if(held)return held
 const before=[...owning.forms.values()].find(f=>f.ticket===t.ticket&&f.typed),note=el('p','');note.role='status'
 const change=el('details',''),title=ownerArea(1,150),notice=ownerArea(3,1000),now=ownerArea(3,1000),checks=ownerArea(4,2600),stays=ownerArea(2,1000),size=el('select','')
 size.append(...['small','large'].map(x=>el('option',x)))
 change.append(el('summary','Change ticket '+t.ticket),ownerField('Title',title,t.title),ownerField('What you will notice',notice,t.notice),ownerField('What happens today',now,t.today),ownerField('How we know it is done, one check a line, two to five',checks,t.checks.join('\n')),ownerField('What stays unchanged',stays,t.unchanged),ownerField('Size',size,t.size),
  ownerPress('Save ticket '+t.ticket,'save '+key,async()=>{await api('tickets/'+t.ticket+'/change',{revision:t.revision,title:title.value,notice:notice.value,today:now.value,checks:checks.value.split('\n').map(x=>x.trim()).filter(Boolean),unchanged:stays.value,size:size.value});f.typed=false}))
 const approve=el('details',''),who=el('select',''),project=el('input',''),test=el('input',''),first=el('input',''),architect=el('select',''),plan=el('input',''),tick=el('label',''),drawn=el('div',''),told=el('p',''),before1st=el('input',''),tester=el('select',''),runs=el('input',''),tick2=el('label',''),written=el('div','')
 first.type='checkbox';first.checked=t.size==='large';first.key='design first '+t.ticket;tick.className='tick';tick.append(first,el('span','Have a design written first. Best for a large ticket'))
 before1st.type='checkbox';before1st.checked=t.size==='large';before1st.key='tests first '+t.ticket;tick2.className='tick';tick2.append(before1st,el('span','Have another agent write the tests first. The one that does the work cannot change them'))
 const fit=()=>{
  const plan=first.checked,tests=before1st.checked;drawn.hidden=!plan;written.hidden=!tests
  told.textContent=['This makes '+(plan&&tests?'three jobs':plan||tests?'two jobs':'one job')+'.',plan&&'One writes a design for you to read. Nothing else starts until you accepted it.',tests&&'One writes the tests. They go on to the work as soon as their review approves them, without asking you. You can send them back at any time.',(plan||tests?'The finished work':'Its result')+' needs a review and then your yes. Everything in the ticket may end up in public code.'].filter(Boolean).join(' ')
 }
 first.onchange=before1st.onchange=fit;fit();written.append(ownerField('Agent that writes the tests',tester),ownerField('What runs those tests, by its name there',runs,'ticket'));drawn.append(ownerField('Agent that writes the design',architect),ownerField('Test of the design, by its name there',plan,'design'))
 for(const n of [project,test,plan,runs]){n.type='text';n.maxLength=40;n.autocapitalize='none';n.spellcheck=false}
 approve.append(el('summary','Approve ticket '+t.ticket),told,tick,drawn,tick2,written,ownerField('Agent that does it',who),ownerField('Project, by its name on the agents’ computer',project),ownerField('Its test, by its name there',test),
  ownerPress('Make a job of ticket '+t.ticket,'approve '+key,()=>{if(!who.value||!project.value.trim()||!test.value.trim())throw Error('Choose an agent, and name the project and its test.');if(first.checked&&(!architect.value||!plan.value.trim()))throw Error('Choose the agent that writes the design, and name its test.');if(before1st.checked&&(!tester.value||!runs.value.trim()))throw Error('Choose the agent that writes the tests, and name what runs them.');return api('tickets/'+t.ticket+'/approve',{revision:t.revision,agent:who.value,project:project.value.trim(),test:test.value.trim(),...(first.checked&&{architect:architect.value,design_test:plan.value.trim()}),...(before1st.checked&&{tester:tester.value,tests_test:runs.value.trim()})})}))
 const down=el('details',''),why=ownerArea(2,400)
 down.append(el('summary','Turn down ticket '+t.ticket),ownerField('Why (optional, only for you)',why),ownerPress('Turn down ticket '+t.ticket+' for good','down '+key,()=>api('tickets/'+t.ticket+'/turn-down',{revision:t.revision,...(why.value.trim()&&{why:why.value})}),true))
 const f={change,approve,down,who:[who,architect,tester],ticket:t.ticket,typed:false,all:[title,notice,now,checks,stays,size]}
 for(const n of [...f.all,who,project,test,architect,plan,tester,runs,why])n.key=n.ariaLabel+' '+t.ticket      // the same field of another ticket is not it
 for(const n of f.all)n.oninput=()=>{f.typed=true}
 change.append(note)
 if(before&&before.all.some((n,i)=>n.value!==f.all[i].value)){f.all.forEach((n,i)=>{n.value=before.all[i].value});f.typed=true;change.open=true;note.textContent='This ticket was changed elsewhere meanwhile. Saving keeps what is typed here.'}
 owning.forms.set(key,f);return f
}
function ticketRow(t){
 const row=el('div',''),list=el('ol',''),waits=t.state==='proposed';row.className='ticket';list.append(...t.checks.map(x=>el('li',x)))
 row.append(el('h4',t.title),el('p','Ticket '+t.ticket+' · '+t.size+' · '+moment(t.at_epoch)))
 for(const [name,text] of [['What you will notice',t.notice],['What happens today',t.today]])row.append(el('h5',name),ownerText(text))
 row.append(el('h5','How we know it is done'),list,el('h5','What stays unchanged'),ownerText(t.unchanged))
 if(waits){
  const f=ticketForms(t),able=(overview.crew||[]).filter(a=>a.id!==owning.data.owner.agent)
  for(const n of f.who)if(n.children.length!==able.length+1){const chosen=n.value;n.replaceChildren(...[['','Choose an agent'],...able.map(a=>[a.id,a.name+' ('+a.id+')'])].map(([v,x])=>{const o=el('option',x);o.value=v;return o}));n.value=able.some(a=>a.id===chosen)?chosen:''}
  if(t.stopped){const p=el('p','It cannot be approved yet. '+dotted(t.stopped));p.className='stop';row.append(p,f.change,f.down)}else row.append(f.approve,f.change,f.down)
 }
 return row
}
// career: the list and the yes of the weekly look at the direction, which has its own (JOB-25).
function ownerSends(o,career){
 const s=career?o.career:o
 const list=el('div','');list.className='sends'
 for(const p of s.sends){const ul=el('ul','');ul.append(...p.fields.map(f=>el('li',f)));list.append(el('h4',p.part),ul)}
 const kinds=career?[['career','the exact text']]:[['day','the exact text'],['week','the weekly text']],shown=kinds.some(([k])=>k===owning.preview?.kind)&&owning.preview,show=kinds.map(([kind,name])=>{const on=shown?.kind===kind;return ownerPress((on?'Hide ':'Show ')+name,'preview '+kind,async()=>{const d=on?null:await api('owners/'+o.agent+'/preview?kind='+kind+'&zone='+encodeURIComponent(Intl.DateTimeFormat().resolvedOptions().timeZone),undefined,false,10);if(d)d.read=new Date().toLocaleTimeString();owning.preview=d},true)})
 const say=agree=>ownerDo('agree',{agree,mark:s.mark,zone:Intl.DateTimeFormat().resolvedOptions().timeZone,...(career&&{what:'career'})},o)
 return [...(career?[el('p','Once a week it reads how your applications went and suggests what to try or drop. It changes nothing. '+dotted(s.why||s.not_due||'It may run now'))]:[]),el('p',s.agreed_epoch?'You said yes to this list '+moment(s.agreed_epoch)+'.':'You have not said yes to this list, so nothing is sent.'),el('p','While you say yes, this goes to Claude, '+(career?'until one look a week is done, with at most one try a day':'at most once a day')+'. Your resume itself, your reasons and the pay you want are not in it. The fields are fixed. A new one needs a new yes.'),
  list,...show,...(shown?[el('p',(s.agreed_epoch?'This would have been sent at ':'With your yes this would have been sent at ')+shown.read+'. Showing it sends nothing.'),...ownerExact('Instructions',shown.about,'about now'),...ownerExact('Text',shown.text,'text now')]:[]),
  s.agreed_epoch?ownerPress('Take back my yes',career?'agree career':'agree',()=>say(false),true):ownerPress('Yes, send this to Claude',career?'agree career':'agree',()=>say(true))]
}
function ownerRuns(o){
 const all=owning.runs;if(!all)return [el('p','Loading…')]
 return all.length?all.map(r=>{
  const n=r.run,held=owning.sent.get(n),row=item(runLine(r),RUNWORDS[r.state]||r.state,moment(r.began_epoch),r.why&&dotted(r.why))
  row.append(ownerPress((held?'Hide':'Read')+' run '+n,'run '+n,async()=>{held?owning.sent.delete(n):owning.sent.set(n,await api('owners/runs/'+n,undefined,false,10))},true))
  if(held)row.append(...(held.note||held.review?[el('h4','Its note'),ownerText(held.note||held.review.note)]:[]),...ownerExact(r.state==='done'?'What was sent: instructions':'The full text: instructions',held.about,'about '+n),...ownerExact(r.state==='done'?'What was sent: text':'The full text: text',held.text,'text '+n))
  return row
 }):[el('p','It has not run yet.')]
}
function ownerNotes(o){
 const out=[el('p','What it keeps for the next time. Nothing else reads it.'),o.notes.number?ownerText(o.notes.text||'It kept nothing.'):el('p','It has no notes yet.')]
 for(const n of (owning.older||[]).filter(n=>n.number!==o.notes.number)){const box=ownerPart('note '+n.number,'Version '+n.number+', '+moment(n.at_epoch),ownerText(n.text||'It kept nothing.'),ownerPress('Bring back version '+n.number,'back '+n.number,()=>ownerDo('notes',{number:n.number},o),true));out.push(box)}
 return out
}
function ownerSettings(o){
 let f=owning.settings;const key=o.hour+' '+o.trial
 if(!f||f.key!==key){
  const hour=el('select',''),trial=el('input','');hour.append(...Array.from({length:24},(_,h)=>{const n=el('option',String(h).padStart(2,'0')+':00');n.value=h;return n}));trial.type='number';trial.min=1
  f=owning.settings={key,hour,trial,labels:[ownerField('Not before',hour,String(o.hour)),ownerField('Version of its words to try next (optional)',trial,o.trial||'')]}
 }
 return [...f.labels,ownerPress('Save its settings','settings',()=>{const v=f.trial.value.trim();if(v&&!/^[1-9]\d*$/.test(v))throw Error('Write the number of a version, or leave it empty.');return ownerDo('settings',{hour:+f.hour.value,trial:v?+v:null},owning.data.owner)}),
  el('p','Its words are written on the Agents page, under '+o.name+'. It works by '+(o.version?'version '+o.version:'the fixed words')+' now. A new version is in use once it wrote a good note and you chose it there.')]
}
function drawOwner(fresh){
 const o=owning.data?.owner,p=owning.parts||=(()=>{const q={head:el('summary',''),body:el('div','')};q.head.key='owner';q.body.className='ownerbody';ownerBox.replaceChildren(q.head,q.body);ownerBox.hidden=false;ownerBox.ontoggle=()=>{if(ownerBox.open)loadOwner()};return q})()
 if(!owning.data&&!owning.lost){p.head.textContent='Job Search Product Owner';return}
 drawJobs()
 const now=JSON.stringify([owning.data,owning.tickets,owning.lost,owning.runs,owning.older,owning.preview,[...owning.sent.keys()],(overview.crew||[]).map(a=>a.id)]);if(now===owning.drawn&&!fresh)return ownerFocus();owning.drawn=now
 const waits=o?.waiting,note=o?.note
 p.head.textContent='Job Search Product Owner'+(!o?owning.lost?': unavailable':': not set up':(o.enabled&&o.agreed_epoch?'':': off')+(note?' · note of '+dayOf(note.day+'T12:00'):'')+(waits?' · '+many(waits,'ticket waits','tickets wait')+' for you':''))
 const body=[],at=document.activeElement
 if(owning.lost)body.push(el('p',(owning.data?'Not updated. ':'The Product Owner is unavailable. ')+owning.lost))
 if(owning.data&&!o)body.push(el('p','It reads what changed in Job Search once a day, tells you what to look at first and proposes improvements as tickets. It cannot open a page, apply, send or change anything. It arrives switched off.'),ownerPress('Set up the Product Owner','add',()=>api('owners',{area:'job-search'})))
 if(o){
  const state=el('p',o.why?dotted(o.why):o.due?'It may run now, when the agents’ loop comes by.':dotted(o.not_due));if(o.why)state.className='stop'
  body.push(state)
  if(note)body.push(el('h3','Its note'),el('p',runLine(note)),ownerText(note.note))
  if(o.newest&&o.newest.state!=='done'&&(!note||o.newest.run!==note.run)){const l=el('p','The latest run: '+(RUNWORDS[o.newest.state]||o.newest.state).toLowerCase()+'. '+(o.newest.why?dotted(o.newest.why):''));if(o.newest.state!=='asking')l.className='stop';body.push(l)}
  const t=owning.tickets
  body.push(el('h3','Tickets'),...(!t?[el('p','Loading…')]:t.waiting.length?t.waiting.map(ticketRow):[el('p','No ticket waits for you. It proposes at most two a week.')]))
  if(t?.decided.length)body.push(ownerPart('decided','Decided tickets ('+t.decided.length+')',...t.decided.map(x=>{const r=ticketRow(x);r.append(el('p',(x.state==='approved'?'You approved it '+moment(x.decided_epoch)+'. The job is '+x.task+'.'+(isDesign({id:x.task+'-design',output:(overview.tasks||[]).find(j=>j.id===x.task+'-design')?.output})?' Its design comes first, as '+x.task+'-design.':'')+((overview.tasks||[]).some(j=>j.id===x.task+'-tests'&&j.passes_on)?' Its tests come before the work, as '+x.task+'-tests.':''):'You turned it down '+moment(x.decided_epoch)+'.'+(x.why?' '+x.why:''))));return r})))
  if(t){const live=new Set(t.waiting.map(x=>x.ticket+' '+x.revision));for(const k of owning.forms.keys())if(!live.has(k))owning.forms.delete(k)}
  body.push(ownerPart('sends','What it sends',...ownerSends(o)),ownerPart('career','The weekly look at your direction',...ownerSends(o,true)),ownerPart('notes','Its own notes',...ownerNotes(o)),ownerPart('runs','Its runs',...ownerRuns(o)),ownerPart('settings','Settings',...ownerSettings(o)),
   ownerPress(o.enabled?'Switch off the Product Owner':'Switch on the Product Owner','switch',()=>api('crew/'+o.agent+'/switch',{revision:o.crew_revision,enabled:!o.enabled}),o.enabled))
 }
 p.body.replaceChildren(...body)
 if(at&&p.body.contains?.(at))at.focus({preventScroll:true})
 ownerFocus()
}
function ownerFocus(){
 const key=owning.back,p=owning.parts
 if(!key||!ownerBox.open||document.activeElement&&document.activeElement!==document.body)return
 (([...p.body.querySelectorAll('button,summary,pre,.field')].find(x=>x.key===key&&!x.disabled&&x.checkVisibility?.())||p.head)).focus({preventScroll:true})
}
// Signing out leaves nothing behind.
function forgetOwner(){owning.asked++;Object.assign(owning,{data:null,tickets:null,lost:'',drawn:'',back:'',runs:null,older:null,preview:null,parts:null,settings:null});owning.open.clear();owning.forms.clear();owning.sent.clear();ownerBox.open=false;ownerBox.hidden=true;ownerBox.ontoggle=null;ownerBox.replaceChildren()}
