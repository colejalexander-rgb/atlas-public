// The open tickets of Atlas's public project (TICK-01), as Atlas last read them from GitHub. A title is only ever text.
const TICKET_TROUBLE={unreachable:'GitHub cannot be reached',limit:'GitHub’s hourly limit is used up',refused:'GitHub refused the question',broken:'GitHub’s answer made no sense'}
let ticketsAsked=0,ticketsShown=''
function ticketLine(t){
 const li=el('li',''),a=el('a','#'+t.number+' '+t.title)
 a.href=t.url;a.target='_blank';a.rel='noopener noreferrer';li.append(a)
 if(t.opened_at)li.append(el('small',' · '+age(t.opened_at)))
 return li
}
// What is not current says so before any ticket, and an old list never reads as "nothing open".
function ticketsView(d){
 const from=d.read_at?'The list below was read '+ago(d.read_at)+' and may have changed.':'Nothing is known about the open tickets.'
 const head=d.state==='current'?[el('p','Read from GitHub '+age(d.read_at)+' ago.')]
  :d.state==='off'?[item('Tickets','unknown','Live readings are switched off, so GitHub is not asked.',...(d.read_at?[from]:[]))]
  :[item('Tickets','unknown',(TICKET_TROUBLE[d.trouble]||'They could not be read')+'.'+(d.tried_at?' Last tried '+ago(d.tried_at)+'.':''),from)]
 const groups=d.areas.flatMap(area=>{
  const some=d.tickets.filter(t=>t.area===area);if(!some.length)return []
  const list=el('ul','');list.className='tickets';list.append(...some.map(ticketLine))
  return [foldUp('tickets '+area,area+' · '+some.length,list)]
 })
 const all=el('a','All issues at GitHub'),more=el('p','');all.href=d.url;all.className='service-open';all.target='_blank';all.rel='noopener noreferrer';more.append(all)
 return [...head,...(d.state==='current'&&!d.tickets.length?[el('p',d.more?'No ticket is among those that were read.':'No ticket is open.')]:[]),...groups,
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
function lostTickets(why){ticketsAsked++;if(ticketsBox.children.length)drawTickets('lost '+why,()=>[el('p','Nothing is known about the open tickets. '+why)])}
function forgetTickets(){ticketsAsked++;ticketsShown='';ticketsBox.className='';ticketsBox.replaceChildren()}
// Back after a while: like the open changes, the list keeps its room and cannot be read until the next answer.
function hideTickets(){ticketsAsked++;if(tab==='Development'&&ticketsBox.children.length)ticketsBox.className='tickets-box asking'}
async function loadTickets(){
 const current=session,mine=++ticketsAsked,old=()=>current!==session||mine!==ticketsAsked
 if(!overview.identity.scopes.includes('owner')){ticketsShown='';ticketsBox.replaceChildren();return}
 if(!ticketsBox.children.length){ticketsShown='';ticketsBox.replaceChildren(el('h2','Tickets'),el('p','Loading tickets…'))}
 try{const d=await api('repo-tickets',undefined,false,10);if(!old())drawTickets(JSON.stringify(d),()=>ticketsView(d))}
 catch(e){if(!old())lostTickets(e.message)}
}
