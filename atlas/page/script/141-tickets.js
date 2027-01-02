// What waits on the owner, and the tickets of Atlas's public project with one state each (TICK-01), as Atlas last read them. A title is only ever text.
const TICKET_TROUBLE={unreachable:'GitHub cannot be reached',limit:'GitHub’s hourly limit is used up',refused:'GitHub refused the question',broken:'GitHub’s answer made no sense'}
let ticketsAsked=0,ticketsShown='',needsShown=''
const ticketLink=(text,url)=>{const a=el('a',text);a.href=url;a.target='_blank';a.rel='noopener noreferrer';return a}
const TICKET_STATE={asked:'Asked',planned:'Planned',building:'Building','in review':'In review',merged:'Merged, not installed',installed:'Installed, still open',live:'Live',unknown:'Unknown'}
function ticketLine(t){
 // A note says that what runs here is not known, so nothing is said about installing.
 const li=el('li',''),state=el('strong',t.state==='merged'&&t.note?'Merged':TICKET_STATE[t.state])
 li.append(state,' · ',ticketLink('#'+t.number+' '+t.title,t.url))
 for(const c of t.changes||[])li.append(' · ',ticketLink('change #'+c.number,c.url))
 if(t.opened_at)li.append(el('small',' · '+age(t.opened_at)))
 if(t.note)li.append(el('small',' · '+t.note))
 return li
}
const ticketList=some=>{const list=el('ul','');list.className='tickets';list.append(...some.map(ticketLine));return list}
// What waits on the owner. It never says that nothing waits while a part of it is not known.
function needsView(n){
 const list=el('ul','');list.className='tickets'
 list.append(...n.waiting.map(w=>{const li=el('li','');li.append(w.url?ticketLink(w.title,w.url):el('strong',w.title),' · '+w.line);return li}))
 const unknown=[...(n.github==='current'?[]:['Whether a change at GitHub waits for you is unknown.']),...(n.unread.length?['Some of Atlas’s records could not be read: '+n.unread.join(', ')+'.']:[])]
 const ring=el('p','')
 ring.append(el('span',n.notify.on?'Your phone is told when something starts waiting. ':'Your phone is not told when something starts waiting. '),
  action(n.notify.on?'Stop telling my phone':'Tell my phone',()=>api('needs-me/notify',{on:!n.notify.on})))
 if(n.notify.on&&!n.notify.phones)ring.append(el('span',' No phone gets alerts yet. Turn them on in Settings.'))
 return [...(n.waiting.length?[list]:[el('p',unknown.length?'Nothing else is known to wait for you.':'No approval, task, proposal, feature, update or change at GitHub waits for you.')]),
  ...unknown.map(t=>el('p',t)),item('Your to-do list','unknown',n.todo.why),ring]
}
// What is not current says so before any ticket, and an old list never reads as "nothing open".
function ticketsView(d){
 const from=d.read_at?'The list below was read '+ago(d.read_at)+' and may have changed.':'Nothing is known about the open tickets.'
 const head=d.state==='current'?[el('p','Read from GitHub '+age(d.read_at)+' ago.')]
  :d.state==='off'?[item('Tickets','unknown','Live readings are switched off, so GitHub is not asked.',...(d.read_at?[from]:[]))]
  :[item('Tickets','unknown',(TICKET_TROUBLE[d.trouble]||'They could not be read')+'.'+(d.tried_at?' Last tried '+ago(d.tried_at)+'.':''),from)]
 const groups=d.areas.flatMap(area=>{
  const some=d.tickets.filter(t=>t.area===area);if(!some.length)return []
  return [foldUp('tickets '+area,area+' · '+some.length,ticketList(some))]
 })
 const done=[...(d.done?.length?[foldUp('tickets done','Closed as done, last 14 days · '+d.done.length,ticketList(d.done))]:[]),...(d.done_since?[el('p','Closed tickets older than '+ago(d.done_since)+' may be missing here.')]:[])]
 const all=el('a','All issues at GitHub'),more=el('p','');all.href=d.url;all.className='service-open';all.target='_blank';all.rel='noopener noreferrer';more.append(all)
 return [...head,...(d.missing||[]).map(t=>el('p',t)),...(d.state==='current'&&!d.tickets.length?[el('p',d.more?'No ticket is among those that were read.':'No ticket is open.')]:[]),...groups,...done,
  ...(d.more?[el('p','There are more than could be read here.')]:[]),
  ...(d.others?[el('p',many(d.others,'open issue from another account is not a ticket.','open issues from other accounts are not tickets.'))]:[]),more]
}
// Drawn only when something else is to be said, so that a check every half minute leaves the keyboard alone.
function drawTickets(key,make){
 ticketsBox.className=''
 if(key===ticketsShown)return
 const at=document.activeElement,held=ticketsBox.contains?.(at)&&(at.href||at.key)
 ticketsShown=key;ticketsBox.replaceChildren(el('h2','Tickets'),...make())
 if(held){const a=[...ticketsBox.querySelectorAll?.('a,summary')||[]].find(a=>(a.href||a.key)===held);a?a.focus({preventScroll:true}):focusTab()}
}
function drawNeeds(key,make){
 if(key===needsShown)return
 needsShown=key;needsBox.replaceChildren(el('h2','Needs me'),...make())
}
const clearNeeds=()=>{needsShown='';needsBox.replaceChildren()}
function lostTickets(why){ticketsAsked++;if(needsBox.children.length||tab==='Development'&&overview?.identity.scopes.includes('owner'))drawNeeds('lost '+why,()=>[el('p','What waits for you is unknown. '+why)]);if(ticketsBox.children.length)drawTickets('lost '+why,()=>[el('p','Nothing is known about the open tickets. '+why)])}
function forgetTickets(){ticketsAsked++;clearNeeds();ticketsShown='';ticketsBox.className='';ticketsBox.replaceChildren()}
// Back after a while: like the open changes, the list keeps its room and cannot be read until the next answer.
function hideTickets(){ticketsAsked++;if(needsBox.children.length)drawNeeds('asking',()=>[el('p','Reading what waits for you…')]);if(tab==='Development'&&ticketsBox.children.length)ticketsBox.className='tickets-box asking'}
async function loadTickets(){
 const current=session,mine=++ticketsAsked,old=()=>current!==session||mine!==ticketsAsked
 if(!overview.identity.scopes.includes('owner')){ticketsShown='';ticketsBox.replaceChildren();clearNeeds();return}
 if(!needsBox.children.length)drawNeeds('asking',()=>[el('p','Reading what waits for you…')])
 if(!ticketsBox.children.length){ticketsShown='';ticketsBox.replaceChildren(el('h2','Tickets'),el('p','Loading tickets…'))}
 try{const d=await api('repo-tickets',undefined,false,10);if(old())return;const{needs,...list}=d;if(needs)drawNeeds(JSON.stringify(needs),()=>needsView(needs));drawTickets(JSON.stringify(list),()=>ticketsView(list))}
 catch(e){if(!old())lostTickets(e.message)}
}
