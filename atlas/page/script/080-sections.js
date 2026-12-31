// One section shows at a time. Status, the stop switch and approvals stay above all of them.
const tabs=['Today','Apps','Development','Agents','Status','Services','Work','Usage','Home','Network','Records'],EVERY=[...tabs]
// The ones a phone keeps along the bottom. The rest wait behind More.
const main=['Today','Apps','Development','Agents']
const offered=d=>JSON.stringify([d.practice,d.sections,d.apps])
// Atlas says which sections this sign-in gets. An answer without the list draws them all, as before.
function layOut(d){
 bare=d.practice===false
 document.body.classList.toggle('bare',bare)
 if(bare)plainSignIn()
 tabs.splice(0,tabs.length,...(d.sections||EVERY))
 main.splice(0,main.length,...['Today','Apps','Development','Agents','Status','Services'].filter(t=>tabs.includes(t)).slice(0,4))
 offerChat()
 $('#keys-ten').hidden=tabs.length<10;$('#keys-shown').hidden=tabs.length>9
 if(!tabs.includes(tab))tab=tabs[0]
}
let tab='Today',appsLoaded=false
const featuresBox=el('div',''),changesBox=el('div',''),changeFormBox=el('div',''),changesOf=new Map()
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
 else if(dock.open&&!(e.target.type==='search'&&e.target.value))shutDock()
})
// The chosen section can be behind More on a phone, or in a hidden menu on a desktop. Then the button that opens it takes the focus.
const focusTab=()=>[...document.querySelectorAll?.('#tabs [aria-current=true],#tabs .here')||[]].concat($('#menu')).find(n=>n?.getClientRects?.().length)?.focus()
function showTab(name){
 // A refresh redraws the same section. It must not close More or take the focus.
 const held=[...$('#tabs').children].find(n=>n===document.activeElement)?.textContent,open=name===tab&&$('#tabs').className!=='tabs',at=name===tab?$('#tabs').scrollTop:-1
 if(tab==='Agents'&&name!==tab)lostAgents()
 if(name!=='Apps')hideDock()
 const back=name==='Today'&&name!==tab;if(back)daily.all=false
 // Work and Development share one list. Coming from elsewhere, what is left of it is old.
 if(name!==tab&&!['Work','Development'].includes(tab))dropChanges()
 tab=name
 const more=withIcon(el('button','More'))
 more.className=main.includes(tab)?'more':'more here';more.onclick=()=>openMore($('#tabs').className==='tabs')
 $('#tabs').replaceChildren(...tabs.map(t=>{const n=withIcon(el('button',t));n.ariaCurrent=String(t===tab);if(!main.includes(t))n.className='extra';n.onclick=()=>{openMore(false);showTab(t);focusTab();globalThis.scrollTo?.(0,0)};return n}),more)
 openMore(open);drawOld();showFrame()
 const list=$('#tabs'),mark=[...list.children].find(n=>n.ariaCurrent==='true');if(at>=0)list.scrollTop=at;else if(mark&&list.scrollHeight>list.clientHeight)list.scrollTop=mark.offsetTop-(list.clientHeight-mark.offsetHeight)/2
 if(held)[...$('#tabs').children].find(n=>n.textContent===held)?.focus?.({preventScroll:true})
 $('#hosts').hidden=tab!=='Status';$('#chat').hidden=tab!=='Chat'
 for(const n of ws.children)n.hidden=n.section!==tab
 if(bare&&overview)showTag()
 if(tab==='Today')turnMesh()
 been()
 return tab==='Today'?back&&daily.data?(drawToday(),checkStatus()):loadToday():tab==='Apps'?!appsLoaded?loadApps():gig.shown?loadGig():resale.shown?loadResale():hunt.shown?Promise.all([loadFetch(),loadHunt()]):fin.shown?againFin():bur.shown?loadBur():null:tab==='Development'?Promise.all([loadChanges(),loadFeatures()]):tab==='Work'?loadChanges():tab==='Services'?loadServices():tab==='Agents'?loadAgents():tab==='Chat'?loadChat():null
}
// Where the owner is, above the page, and the side folded while an app is open.
let appOpen='',inApp=false,appMenu=false
function showFrame(){
 if(inApp!==(tab==='Apps')){inApp=tab==='Apps';appMenu=false}
 if(typeof menu==='function')menu()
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
 tab='Today';appOpen='';inApp=false;document.body.classList.toggle('inapp',false)
}
