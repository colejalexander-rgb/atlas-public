// Open pull requests, as a reader outside Atlas last saw them. Titles, branches and names can come from strangers, so they are only ever text.
const NEEDS=[['failed','Checks failed'],['ready','Ready for your decision'],['waiting','Waiting'],['draft','Drafts']]
const CHECKED={passed:'passed',failed:'failed',stopped:'stopped',running:'running',missing:'not there yet',skipped:'skipped',unknown:'unknown'}
const RESULTS={passed:'checks passed',failed:'checks failed',stopped:'a check was stopped',running:'checks running',missing:'a check is missing',skipped:'a check was skipped',none:'no required checks'}
const TROUBLES={unreachable:'GitHub cannot be reached',limit:'GitHub’s hourly limit is used up',budget:'the reader used up its own hourly limit',broken:'GitHub’s answer made no sense','not-public':'no public project has this name'}
const MARK={passed:'',failed:' stopped',stopped:' unhealthy',running:' off'}
let changeAsked=0,changeForm='',changeKept=null
const changeState=x=>x.state==='unknown'?'unknown'+(x.last_state&&x.last_state!=='unknown'?' (was: '+RESULTS[x.last_state]+')':''):RESULTS[x.state]
const named=x=>x.repo+' #'+x.number,keyOf=x=>'change '+named(x)
function age(t){const m=Math.max(0,Math.round((Date.now()-new Date(t))/6e4));return m<60?many(m,'minute'):m<2880?many(Math.round(m/60),'hour'):many(Math.round(m/1440),'day')}
const sentence=t=>t[0].toUpperCase()+t.slice(1)
function changeView(x){
 const card=el('details',''),top=el('summary',''),state=el('span',changeState(x)),key=keyOf(x),t=x.task,link=el('p',''),a=el('a','Open at GitHub')
 card.className='host service change';card.change=named(x);card.open=opened.has(key);card.ontoggle=()=>{if(!card.isConnected)return;card.open?opened.add(key):opened.delete(key)}
 state.className='state'+(MARK[x.state]??' unknown')
 const lines=el('span',[named(x),x.mine?'':'from someone else: '+x.author,x.required==null?'checks not read':x.passed==null||!x.required?'':x.passed+' of '+many(x.required,'required check')+' passed',t?(t.agent?'by '+t.agent_name+' for ':'for ')+t.title:''].filter(Boolean).join(' · '))
 // One line while closed. A stranger's name and sample data stay on it.
 const line=el('span',[!x.mine&&'from someone else: '+x.author,'opened '+age(x.created_at)+' ago',x.simulated&&'sample data'].filter(Boolean).join(' · '));line.className=lines.className='week'
 top.append(el('h3',x.title),state,line);card.append(top,lines)
 const why=x.stale?'The list is old, so nothing is known about its checks now.':x.checks==null?(x.left_out?'The hourly limit left no room to ask about its checks yet.':'Its required checks could not be read.')
  :x.state==='unknown'?(x.last_state==='unknown'?'At least one result could not be told.':'Its checks were last read too long ago.'+(x.left_out?' The hourly limit left no room to ask again.':''))
  :x.state==='none'?'GitHub requires no check here, so nothing shows whether it works.':!x.mine&&x.state==='passed'?'It comes from another account, so look at it closely before you decide anything.':''
 if(why)card.append(el('p',why))
 card.append(facts([['Opened from',x.mine?'your account, by you or an assistant':x.author+', someone else'],['Branch',x.branch],['Newest commit',short(x.commit)],['Opened',ago(x.created_at)],['Checks read',ago(x.checked_at)]]))
 if(x.checks?.length)card.append(el('h3','Required checks'+(x.state==='unknown'?', as last read':'')),...x.checks.map(k=>item(k.name,CHECKED[k.state])))
 if(t){const go=el('button','Go to task '+t.id);go.className='wrap';go.onclick=()=>goTask(t.id);card.append(item('Task: '+t.title,t.status,t.agent?'Agent: '+t.agent_name:'No agent is recorded for it.'),...(tabs.includes('Work')?[go]:[]))}
 a.href=x.url;a.className='service-open';a.target='_blank';a.rel='noopener noreferrer';link.append(a);card.append(link)
 return card
}
// What is not in order about a project comes before the changes. One that is fine only shares a line.
function projectLine(p){
 const from=p.read_at?'The list below is from '+ago(p.read_at)+'.':'There is no list yet.',name=p.repo+(p.simulated?' · sample data':'')
 // No report at all is another thing than a report that brought no list.
 if(p.silent)return item(name,'reader stopped','Nothing new arrives, so this list stands still.','Last report from the reader: '+ago(p.tried_at)+'.',from)
 if(p.trouble)return item(name,p.stale||!p.read_at?'unknown':'not updated',sentence(TROUBLES[p.trouble])+'. Last tried '+ago(p.tried_at)+'.',from)
 if(!p.read_at)return item(name,'not read yet','No reader has reported on it.')
 if(p.stale)return item(name,'old','No reader has reported on it lately.',from)
 return p.more?item(name,'more than 100 open','Only the newest 100 are listed.'):null
}
const groupTitle=t=>{const n=el('h3',t);n.className='group';return n}
function changesList(d){
 if(!d.projects.length)return [el('p','No project is listed yet.')]
 const real=d.projects.filter(p=>!p.simulated),asked=(real.length?real:d.projects).map(p=>['limit','budget'].includes(p.trouble)?p.read_at:p.tried_at).filter(Boolean).sort().at(-1),lines=d.projects.map(projectLine).filter(Boolean),fine=d.projects.filter(p=>p.read_at&&!p.stale&&!p.trouble),quiet=fine.filter(p=>!p.open)
 const of=n=>d.changes.filter(x=>x.need===n),dark=d.changes.some(x=>x.state==='unknown'&&!x.draft)
 const calm=fine.length===d.projects.length&&!dark&&!of('ready').length&&!d.projects.some(p=>p.more)&&d.changes.every(x=>x.state==='running'||x.draft&&x.state==='passed')
 return [el('p',asked?'GitHub was last asked '+age(asked)+' ago.':(real.length?real:d.projects).some(p=>p.tried_at)?'GitHub could not be asked lately.':'GitHub was never asked.'),
  ...(calm?[el('p','All is well. '+(d.changes.length?'Nothing here needs you.':'No change is open.'))]:[]),...lines,
  ...(quiet.length&&!(calm&&!d.changes.length)?[el('p','Nothing open in '+quiet.map(p=>p.repo).join(', ')+'.')]:[]),
  ...NEEDS.flatMap(([n,title])=>{
   const some=of(n),head=title+' · '+some.length
   // What waits on nobody here is folded.
   return !some.length?[]:['waiting','draft'].includes(n)?[foldUp('changes '+n,head,...some.map(changeView))]:[groupTitle(head),...some.map(changeView)]
  })]
}
// For the top of the page. A list that is not current never counts as "none".
function tellChanges(d){
 const of=n=>d.changes.filter(x=>x.need===n).length,ready=of('ready'),broke=of('failed'),sample=d.projects.some(p=>p.simulated)&&'sample data'
 const dark=d.projects.some(p=>p.silent||p.trouble||p.stale||!p.read_at)||d.changes.some(x=>x.state==='unknown'&&!x.draft)
 const count=[ready&&many(ready,'to decide','to decide'),broke&&many(broke,'check failed','checks failed')].filter(Boolean)
 if(!d.projects.length)return sayTile('changes','None listed','No project is listed')
 sayTile('changes',dark?'unknown':ready?ready+' to decide':broke?broke+' failed':'None waiting',[dark?count.length?count.join(', ')+', as last read':'The list is not current':ready&&broke?many(broke,'check failed','checks failed'):'',d.projects.some(p=>p.more)&&'more than are listed',sample].filter(Boolean).join(' · '),dark||ready||broke?'warn':'')
}
// Taken as GitHub shows it, also as a whole address. Empty when it is no name.
const projectName=t=>(String(t).trim().match(/^(?:https?:\/\/)?(?:www\.)?(?:github\.com\/)?([A-Za-z0-9][A-Za-z0-9-]*\/[A-Za-z0-9._-]+?)(?:\.git)?(?:[/?#].*)?$/)||[])[1]||''
function projectForm(d){
 const box=el('details',''),name=box.words=el('input',''),label=el('label','Account and name, such as my-account/my-project')
 name.type='text';name.className='field';label.append(name)
 box.append(el('summary','Choose the projects'),el('p','Only public projects of your own, at most '+d.max_projects+'. This tells the reader what to ask about and changes nothing at GitHub.'),label,
  action('Add project',()=>{const repo=projectName(name.value);if(!repo)throw Error('Give the account and the name as GitHub shows them, with a / between them, such as my-account/my-project.');return api('changes/projects',{repo})}),
  ...d.projects.filter(p=>!p.simulated).map(p=>{const b=action('Remove '+p.repo,()=>api('changes/projects/remove',{repo:p.repo,revision:p.revision}));b.className='wrap';return b}),
  ...(d.projects.some(p=>p.simulated)?[action('Remove sample changes',()=>api('changes/sample/clear',{},true))]:bare?[]:[action('Add sample changes',()=>api('changes/sample',{},true))]))
 return box
}
// A task in Work leads to the open changes that name it.
function linkTasks(){
 const at=document.activeElement,from=[...ws.children].find(n=>n.task&&n.contains?.(at)),text=from&&at.textContent.replace(/: .*/,'')
 for(const n of ws.children)if(n.task)n.replaceChildren(...(changesOf.get(n.task)||[]).map(x=>{const b=el('button','Open change '+named(x)+': '+changeState(x));b.className='wrap';b.onclick=()=>goChange(x);return b}))
 if(from&&!from.contains(document.activeElement)){const b=[...from.children].find(b=>b.textContent.startsWith(text+': '));if(b)b.focus({preventScroll:true});else if(from.isConnected)focusTab()}
}
async function goTask(id){
 const current=session,mine=going
 const row=()=>[...ws.children].find(n=>n.task===id),known=()=>overview.tasks.some(t=>t.id===id)
 // The task may be newer than this page.
 if(!known()&&!row()){try{await refresh()}catch(e){if(current===session)wm.textContent=e.message;return}if(current!==session||mine!==going||tab!=='Development')return}
 // Closed long ago, so Work does not list it yet. The button that lists the older ones is the nearest place.
 if(!known()&&!row())wm.textContent=overview.older_tasks?'Task '+id+' is not listed yet. If it was closed long ago, Show older closed tasks brings it.':'Task '+id+' is not in Atlas.'
 goTo('Work',()=>{const r=row()||(known()?null:[...ws.children].find(n=>n.older));return r?.querySelector('button')})
}
// What was read a while ago must not stand as if it were current while the next answer is on its way.
function dropChanges(){sayTile('changes');changeAsked++;changesOf.clear();changesBox.className='';changesBox.replaceChildren()}
const changeCards=()=>[...changesBox.querySelectorAll?.('.change')||[]]
function goChange(x){opened.add(keyOf(x));goTo('Development',()=>{const n=changeCards().find(n=>n.change===named(x));if(n?.parentElement!==changesBox&&n)n.parentElement.open=true;return n?.firstChild})}
function lostChanges(why){const held=changesBox.contains?.(document.activeElement);changeAsked++;changeKept=null;changesOf.clear();linkTasks();changesBox.className='';changesBox.replaceChildren(el('h2','Open changes'),el('p',why));sayTile('changes','unknown','They could not be read','warn');if(held)focusTab()}
function heldChange(){
 const at=document.activeElement,held=changesBox.contains?.(at),card=held&&at.closest('.change')
 if(held&&!card&&at.key)return {key:at.key}
 return card?{change:card.change,which:at===card.firstChild?'summary':at.matches('a')?'a':'button'}:null
}
// Back after a while: the list keeps its room, so the place on the page stays, but it cannot be read until the next answer.
function hideChanges(){
 changeKept=heldChange();sayTile('changes');changeAsked++;changesOf.clear();linkTasks()
 hideTickets()
 if(tab==='Development'&&changesBox.children.length)changesBox.className='asking'
}
async function loadChanges(){
 const current=session,mine=++changeAsked,old=()=>current!==session||mine!==changeAsked
 if(!overview.identity.scopes.includes('owner')){sayTile('changes','Owner only','Not shown to this sign-in');changesBox.replaceChildren(el('h2','Open changes'),el('p','Only the owner’s sign-in shows these.'));return}
 linkTasks()
 if(!changesBox.children.length)changesBox.replaceChildren(el('p','Loading open changes…'))
 let d,list
 try{d=await api('changes',undefined,false,10);list=changesList(d)}catch(e){if(!old())lostChanges('The list is unavailable, so nothing is known about open changes. '+e.message);return}
 if(old())return
 const key=JSON.stringify(d.projects.map(p=>[p.repo,p.revision]))
 if(key!==changeForm||!changeFormBox.children.length){
  // Typed words and the open form outlast a change of the list, unless that change is what was typed.
  const was=changeFormBox.children[0],held=was?.contains?.(document.activeElement),form=projectForm(d),typed=projectName(was?.words.value||'').toLowerCase()
  changeForm=key;changeFormBox.replaceChildren(form)
  if(was?.open){form.open=true;if(!d.projects.some(p=>typed===p.repo.toLowerCase()))form.words.value=was.words.value}
  if(held)(form.open?form.words:form.firstChild).focus({preventScroll:true})
 }
 changesOf.clear();for(const x of d.changes)if(x.task)changesOf.set(x.task.id,[...(changesOf.get(x.task.id)||[]),x])
 linkTasks()
 const place=heldChange()||(!document.activeElement||document.activeElement===document.body?changeKept:null);changeKept=null;changesBox.className=''
 changesBox.replaceChildren(el('h2','Open changes'),...list,aboutFold('changes',el('p','A reader outside Atlas asks GitHub. Nothing here merges, comments or decides.')));tellChanges(d)
 if(place){const n=place.key?[...changesBox.querySelectorAll?.('summary')||[]].find(n=>n.key===place.key):changeCards().find(n=>n.change===place.change)?.querySelector(place.which);n?n.focus({preventScroll:true}):focusTab()}
}
function forgetChanges(){dropChanges();changeKept=null;changeForm='';changeFormBox.replaceChildren()}
