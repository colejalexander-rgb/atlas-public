// LINE-04. What became of accepted work on its way to GitHub. A small program opens the pull request. This page only shows it, and holds the switch.
const SENT={waiting:'waits to be sent',asked:'waits to be sent',sending:'being sent',opened:'pull request open',there:'was on main already',stopped:'not sent',older:'accepted before'}
const SENTTROUBLE={key:'GitHub does not take the key. Run Connect-GitHub.cmd with --key, as HOST.md, section 16, says.',right:'The key lacks a right it needs, or no longer reaches this project. HOST.md, section 16, says which.',limit:'GitHub’s limit is used up for now. It goes on by itself.',unreachable:'GitHub could not be reached. It tries again every five minutes.',repository:'GitHub did not take it as expected. It tries again every five minutes.'}
const sentBox=el('div','');sentBox.id='deliveries'
let sent=null,sentAsked=0,sentShown='',sentBack=false
const sentOwner=()=>!!overview?.identity.scopes.includes('owner')
function sentLink(x){const p=el('p',''),a=el('a','Open pull request '+x.pull+' at GitHub');a.href=x.url;a.className='service-open';a.target='_blank';a.rel='noopener noreferrer';p.append(a);return p}
function sentPress(x){const n=action(x.state==='stopped'?'Try to send it again':'Send it to GitHub',()=>api('deliveries/'+x.task+'/send',{digest:x.digest}));n.key='send '+x.task;return n}
function sentRow(x){
 const t=crew.tasks.find(t=>t.id===x.task),n=item(t?.title||x.task,SENT[x.state],x.why?x.why+'.':'',x.current===false?'You took this acceptance back since.'+(x.state==='opened'?' The pull request is still open, so close it at GitHub if you do not want it.':''):'',x.task+' · try '+x.number+(x.at_epoch?' · '+moment(x.at_epoch):''))
 if(x.url)n.append(sentLink(x));if(sent.enabled&&['stopped','older'].includes(x.state)&&x.current!==false)n.append(sentPress(x))
 return n
}
function sentView(){
 const d=sent,all=d.deliveries,busy=all.filter(x=>['waiting','asked','sending','stopped'].includes(x.state)),rest=all.filter(x=>!busy.includes(x)),old=rest.filter(x=>x.state!=='older'),before=rest.filter(x=>x.state==='older'),out=[]
 if(!d.enabled&&!d.listening&&d.seen_epoch==null)return [el('p','Work that you accept stays on your computer. HOST.md, section 16, says how Atlas can open a pull request for it.')]
 out.push(item('Accepted work goes to GitHub',d.enabled?'on':'off',d.enabled?'What you accept becomes a pull request at '+d.repository+' within about two minutes, where anyone can read it. Nothing is merged by it.':'What you accept stays on your computer.',!d.listening?'The program that sends it was last heard '+ago(d.seen_epoch*1000)+'. Nothing is sent until it runs again.':'',d.trouble?SENTTROUBLE[d.trouble]:'',d.words?'':'Your list of private words is missing, so nothing is sent. HOST.md, section 16, says how to give it.'))
 const flip=action(d.enabled?'Stop sending accepted work':'Send accepted work to GitHub',()=>{sentBack=true;return api('deliveries/switch',{revision:d.revision,enabled:!d.enabled})});flip.key='delivery switch';out.push(flip)
 out.push(...busy.map(sentRow),...old.slice(0,3).map(sentRow))
 for(const [title,list] of [['Earlier ones',old.slice(3)],['Accepted before it was switched on',before]])if(list.length){const key='sent '+title,box=el('details','');box.append(el('summary',title+', '+list.length),...list.slice(0,20).map(sentRow));box.open=opened.has(key);box.ontoggle=()=>{if(box.isConnected)box.open?opened.add(key):opened.delete(key)};out.push(box)}
 return out
}
// Beside a job, wherever it is drawn: what accepting it does, or what became of it. It is filled once the answer is there.
function sentNote(t){const n=el('div','');n.className='sent-note';n.sentTask=t;fillNote(n);return n}
function fillNote(n){
 const t=n.sentTask,x=sent?.deliveries.find(x=>x.task===t.id&&x.current!==false&&x.state!=='older')
 const goes=sent?.enabled&&t.status==='review'&&t.project===sent.project&&!isDesign(t)&&!t.passes_on
 n.replaceChildren(...(goes?[el('p','Accepting it opens a pull request at GitHub, where anyone can read it.'+(t.workflow?' The design and the tests that it was built on go along.':''))]:t.status==='accepted'&&x?[el('p','GitHub: '+SENT[x.state]+(x.why?'. '+x.why:'')+'.'),...(x.url?[sentLink(x)]:[])]:[]))
}
function drawSent(){
 const {seen_epoch,...said}=sent||{},key=JSON.stringify([said,Math.floor((seen_epoch||0)/300)])
 for(const n of document.querySelectorAll?.('.sent-note')||[])fillNote(n)
 if(key===sentShown)return
 const at=document.activeElement,held=sentBox.contains?.(at)&&at.key;sentShown=key;sentBox.replaceChildren(el('h2','Accepted work'),...sentView())
 if(held||sentBack){[...sentBox.querySelectorAll?.('button')||[]].find(b=>b.key===(held||'delivery switch'))?.focus({preventScroll:true});sentBack=false}
}
function forgetSent(){sentAsked++;sent=null;sentShown='';sentBox.replaceChildren()}
function lostSent(why){
 sentAsked++;if(!sentBox.children.length)return
 sent=null;sentShown='';sentBox.replaceChildren(el('h2','Accepted work'),el('p',why));for(const n of document.querySelectorAll?.('.sent-note')||[])fillNote(n)
}
async function loadSent(){
 const current=session,mine=++sentAsked,old=()=>current!==session||mine!==sentAsked
 if(!sentOwner()){forgetSent();return}
 try{const d=await api('deliveries',undefined,false,10);if(old())return;sent=d;drawSent()}
 catch(e){if(!old())lostSent('Nothing is known about what went to GitHub. '+e.message)}
}
