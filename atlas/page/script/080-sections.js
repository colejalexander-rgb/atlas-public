// One section shows at a time. Status, the stop switch and approvals stay above all of them.
const tabs=['Today','Apps','Development','Agents','Status','Work','Usage','Home','Network','Settings'],EVERY=[...tabs]
// The ones a phone keeps along the bottom. The rest wait behind More.
const main=['Today','Apps','Development','Agents']
const offered=d=>JSON.stringify([d.practice,d.sections,d.apps])
// Atlas says which sections this sign-in gets. An answer without the list draws them all, as before.
function layOut(d){
 bare=d.practice===false
 document.body.classList.toggle('bare',bare)
 if(bare)plainSignIn()
 tabs.splice(0,tabs.length,...(d.sections||EVERY))
 main.splice(0,main.length,...['Today','Apps','Development','Agents','Status'].filter(t=>tabs.includes(t)).slice(0,4))
 offerChat()
 $('#keys-ten').hidden=tabs.length<10;$('#keys-shown').hidden=tabs.length>9
 if(!tabs.includes(tab))tab=tabs[0]
}
let tab='Today',appsLoaded=false
const ticketsBox=el('div',''),needsBox=el('div',''),featuresBox=el('div',''),changesBox=el('div',''),changeFormBox=el('div',''),changesOf=new Map()
const appsBox=el('div',''),sampleBox=el('div',''),samples=el('div','')
const servicesBox=el('div',''),serviceFormBox=el('div',''),histories=new Map()
let formFor='',listed=0
function openMore(open){
 const was=$('#tabs').className==='tabs open';$('#tabs').className=open?'tabs open':'tabs'
 for(const n of $('#tabs').children)if(n.textContent==='More')n.ariaExpanded=String(open)
 if(was!==!!open)been()
}
document.addEventListener('click',e=>{if(!e.target.closest('#tabs'))openMore(false)})
// Escape closes what is on top, one thing at a time. The search and a sheet close themselves, and a form that is open in the page comes before the agents beside it.
document.addEventListener('keydown',e=>{
 if(e.key!=='Escape'||e.defaultPrevented||e.isComposing||find.open||dock.open&&!wideDock?.matches)return
 if($('#tabs').className!=='tabs'){openMore(false);$('#tabs .more').focus()}
 else if(flap){const b=$(FLAPS[flap][0]);showFlap('');b.focus({preventScroll:true})}
 else if(dock.open&&!(e.target.type==='search'&&e.target.value))shutDock()
})
// The chosen section can be behind More on a phone, or in a hidden menu on a desktop. Then the button that opens it takes the focus.
const focusTab=()=>[...document.querySelectorAll?.('#tabs [aria-current=true],#tabs .here')||[]].concat($('#apps-open'),$('#menu')).find(n=>n?.getClientRects?.().length)?.focus()
function showTab(name){
 // A refresh redraws the same section. It must not close More or take the focus.
 const held=[...$('#tabs').children].find(n=>n===document.activeElement)?.textContent,open=name===tab&&$('#tabs').className!=='tabs',at=name===tab?$('#tabs').scrollTop:-1
 if(tab==='Agents'&&name!==tab)lostAgents()
 if(name!=='Apps')hideDock()
 const back=name==='Today'&&name!==tab;if(back)daily.all=false
 // Work and Development share one list. Coming from elsewhere, what is left of it is old.
 if(name!==tab&&!['Work','Development'].includes(tab))dropChanges()
 // Tickets are read only while Development shows, so what is left of an earlier visit is old.
 if(name==='Development'&&name!==tab)forgetTickets()
 tab=name
 const more=withIcon(el('button','More'))
 more.className=main.includes(tab)?'more':'more here';more.onclick=()=>openMore($('#tabs').className==='tabs')
 $('#tabs').replaceChildren(...tabs.map(t=>{const n=withIcon(el('button',t));n.ariaCurrent=String(t===tab);if(!main.includes(t))n.className='extra';n.onclick=()=>{openMore(false);showFlap('');showTab(t);focusTab();globalThis.scrollTo?.(0,0)};return n}),more)
 openMore(open);drawOld();showFrame()
 const list=$('#tabs'),mark=[...list.children].find(n=>n.ariaCurrent==='true');if(at>=0)list.scrollTop=at;else if(mark&&list.scrollHeight>list.clientHeight)list.scrollTop=mark.offsetTop-(list.clientHeight-mark.offsetHeight)/2
 if(held)[...$('#tabs').children].find(n=>n.textContent===held)?.focus?.({preventScroll:true})
 $('#hosts').hidden=tab!=='Status';liveNow(tab);$('#chat').hidden=tab!=='Chat'
 for(const n of ws.children)n.hidden=n.section!==tab
 if(bare&&overview)showTag()
 if(tab==='Today')turnMesh()
 been()
 return tab==='Today'?back&&daily.data?(drawToday(),checkStatus()):loadToday():tab==='Apps'?!appsLoaded?loadApps():gig.shown?loadGig():eat.shown?loadFood():buy.shown?loadBuy():income.shown?loadIncome():hunt.shown?Promise.all([loadFetch(),loadHunt(),loadJobs(),loadOwner()]):fin.shown?againFin():bur.shown?loadBur(true):null:tab==='Development'?Promise.all([loadChanges(),loadTickets(),loadFeatures()]):tab==='Work'?loadChanges():tab==='Status'?Promise.all([loadServices(),loadMonitor()]):tab==='Agents'?loadAgents():tab==='Chat'?loadChat():tab==='Settings'?drawSettings():null
}
// Where the owner is. An open app has one bar above it and the rest of the window to itself (FRAME-01).
// What the bar leaves out is one press away and lies over the app: Atlas's sections, the other apps, and the lines behind the state. One at a time.
let appOpen='',inApp=false,flap=''
const FLAPS={side:['#menu','#tabs,#theme,#workspace>.row'],apps:['#apps-open','#apps'],state:['#state-open','#status']}
function showFlap(name){
 if(flap===name)return
 flap=name;for(const [k,[b]] of Object.entries(FLAPS)){document.body.classList.toggle('flap-'+k,k===name);if(k!=='side'||inApp)$(b).ariaExpanded=String(k===name)}
 been()
}
function turnFlap(name){
 if(flap===name)return showFlap('')
 openMore(false);showFlap(name)
 if(name!=='state')document.querySelector(FLAPS[name][1].split(',')[0]+' [aria-current=true]')?.focus({preventScroll:true})
}
// A press or the keyboard somewhere else puts it away. The surface of the menu belongs to the page's body, so a press between its buttons is told by its place.
const inFlap=e=>e.target.closest(FLAPS[flap].join())||flap==='side'&&e.type==='click'&&e.target===document.body&&e.clientX<$('#tabs').getBoundingClientRect().right+12
for(const kind of ['click','focusin'])document.addEventListener(kind,e=>{if(flap&&e.target.closest&&!inFlap(e))showFlap('')})
// The parts of the menu stand apart in the page. The Tab key goes through them in the order they are seen.
document.addEventListener('keydown',e=>{
 if(flap!=='side'||e.key!=='Tab'||e.ctrlKey||e.altKey||e.metaKey)return
 const all=[$('#menu'),...$('#tabs').children,$('#theme'),$('#connect'),$('#disconnect')].filter(n=>n.getClientRects().length),to=all[all.indexOf(document.activeElement)+(e.shiftKey?-1:1)]
 if(to&&all.includes(document.activeElement)){e.preventDefault();to.focus()}
})
// On a phone the sections are along the bottom, so the menu goes when the window gets that narrow.
globalThis.matchMedia?.('(max-width:699px)').addEventListener('change',e=>{if(e.matches&&flap==='side')showFlap('')})
function showFrame(){
 if(inApp!==(tab==='Apps')){showFlap('');inApp=tab==='Apps'}
 menu()
 $('#app-now').textContent=appOpen||'Apps';$('#apps-open').title='Change the app';$('#dock-open').hidden=!inApp||!tabs.includes('Agents');$('#dock-open').ariaLabel='Agents for '+(appOpen||'this app');$('#dock-open').title='Agents'
 const where=el('b',inApp&&appOpen||tab);const root=el('span','Atlas');root.className='root';$('#crumb').replaceChildren(root,' / ',where)
 document.body.classList.toggle('inapp',inApp)
}
function item(title,value,...lines){
 const box=el('div',''),row=el('div','');box.className='item';row.className='row'
 row.append(el('span',title),el('b',value));box.append(row,...lines.filter(Boolean).map(t=>el('p',t)))
 return box
}
function forgetSections(){
 ws.replaceChildren();$('#tabs').replaceChildren();openMore(false);$('#crumb').replaceChildren()
 showFlap('');$('#app-now').textContent=$('#state-now').textContent=$('#state-open').title='';$('#dock-open').hidden=true;tab='Today';appOpen='';inApp=false;document.body.classList.toggle('inapp',false)
}
