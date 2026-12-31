// Search. It only moves around the page: nothing it lists changes, starts or stops anything on the server.
const find=$('#find'),words=$('#find-text'),about={Today:'needs attention decisions agents working blocked briefing',Status:'machines notices backup',Services:'uptime history',Work:'tasks attempts providers',Agents:'map messages crew staff experiments give job',Development:'pull from main updates update newest version features pull requests changes github projects checks review',Usage:'cost allowance subscriptions fuel gauge forecast',Apps:'',Home:'desktop light plug',Network:'dns pi-hole blocked',Records:'memory sign-ins projects',Chat:'chatgpt claude conversation message ask'}
let things=[],hits=[],picked=0,asking=0,going=0,shutAt=-1e9,outside=false,single=true
try{single=(localStorage.atlasSingleKeys??localStorage.relaySingleKeys)!=='off'}catch{}
// The second press of a double tap, or a held Enter, must not reach what was under the search. That could be the stop switch.
function shut(){shutAt=performance.now();find.close();been()}
document.addEventListener('click',e=>{if(e.isTrusted&&performance.now()-shutAt<500){e.preventDefault();e.stopImmediatePropagation()}},true)
document.addEventListener('keydown',e=>{if(e.repeat&&e.key==='Enter'&&e.target.closest?.('button,summary,a'))e.preventDefault()},true)
// Go to a section, wait for its list, then put the keyboard on the thing itself.
async function goTo(section,which){
 const mine=++going,current=session,moved=()=>{const a=document.activeElement;return mine!==going||current!==session||tab!==section||find.open||a&&a!==document.body&&!a.closest('#tabs,#menu')}
 openMore(false);const ready=showTab(section);focusTab();globalThis.scrollTo?.(0,0)
 if(!which)return
 await ready
 // The check every 30 seconds can take over the loading. Someone who has moved on in the meantime is left alone.
 let n;for(let i=0;i<40&&!moved()&&!(n=which());i++)await new Promise(r=>setTimeout(r,250))
 if(n&&!moved()){n.focus({preventScroll:true});n.scrollIntoView({block:'center'})}
}
// The agent is chosen first, so that the section draws it. Its name takes the keyboard once it is there.
function goAgent(id){
 crew.pick=id;crew.talk=null;crew.asked++;crew.drawn=''
 if(crew.data)drawTalk()
 goTo('Agents',()=>crew.data&&crew.pick===id?talkBox.querySelector('h3'):null)
}
function fixedThings(){
 const row=(name,kind,run,extra='')=>({name,kind,run,extra})
 return [...tabs.map((t,i)=>row(t,'section '+(i+1),()=>goTo(t),about[t])),
  ...(overview.apps||['Job Search','GigCheck','Finance',...(overview.identity.scopes.includes('owner')?['Burble','Resale test']:[])]).map(a=>row(a,overview.identity.scopes.includes('owner')?'app · your own data':'app · sample data',()=>goApp(a))),
  row(document.body.classList.contains('light')?'Dark mode':'Light mode','display',()=>{does.theme();$('#theme').focus()},'theme'),
  ...($('#menu').getClientRects().length?[row($('#menu').textContent,'display',()=>{does.menu();$('#menu').focus()},'sidebar')]:[]),
  ...[...controlBox.children].filter(b=>/^(Stop all|Resume) work$/.test(b.textContent)).map(b=>row('Go to '+b.textContent,'button',()=>[...controlBox.children].find(x=>x.textContent===b.textContent)?.focus(),'emergency'))]
}
// keep holds on to the chosen result when the list grows, and is left out when the words change.
function listFound(keep){
 const typed=words.value.toLowerCase().split(/\s+/).filter(Boolean),name=x=>x.name.toLowerCase()
 const rank=x=>typed.length?(name(x).startsWith(typed[0])?0:name(x).split(/[^a-z0-9]+/).some(w=>w.startsWith(typed[0]))?1:2):/^(service|change|feature|agent) /.test(x.kind)?x.trouble?1:2:0
 const all=things.filter(x=>typed.every(w=>(name(x)+' '+x.kind+' '+x.extra).toLowerCase().includes(w))).sort((a,b)=>rank(a)-rank(b))
 const held=hits[picked]
 hits=all.slice(0,40);picked=keep===true?Math.max(0,hits.indexOf(held)):0
 $('#found').replaceChildren(...hits.map((x,i)=>{const n=el('div','');n.className='hit';n.id='hit-'+i;n.role='option';n.append(el('span',x.name),el('small',x.kind));n.onclick=()=>choose(i);return n}))
 $('#found').hidden=!hits.length;words.ariaExpanded=String(!!hits.length)
 $('#find-note').textContent=[hits.length?all.length>hits.length?'Showing '+hits.length+' of '+all.length+'. Type more to narrow it.':'':find.loading?'':'Nothing matches.',find.loading?'Loading services, changes, features and agents…':find.missing||''].filter(Boolean).join(' ')
 mark()
}
function mark(){
 ;[...$('#found').children].forEach((n,i)=>{n.ariaSelected=String(i===picked);if(i===picked)n.scrollIntoView({block:'nearest'})})
 if(hits.length)words.setAttribute('aria-activedescendant','hit-'+picked);else words.removeAttribute('aria-activedescendant')
}
function choose(i){const x=hits[i];if(!x)return;shut();x.run()}
async function openFind(keys){
 if(!document.body.classList.contains('signed')||find.open)return
 const current=session,mine=++asking
 openMore(false);things=fixedThings();find.missing='';find.loading=true;hits=[];words.value='';$('#keys').open=!!keys;$('#single').checked=single
 find.showModal();been();words.focus();listFound()
 // Services, features and agents are asked for each time, so an old state is never listed as current.
 const mayAsk=overview.identity.scopes.includes('owner'),has=name=>tabs.includes(name),[s,f,m,g]=await Promise.allSettled([has('Services')?api('services',undefined,false,10):{services:[]},api('features',undefined,false,10),has('Agents')?api('crew/map?days=1',undefined,false,10):{nodes:[]},mayAsk?api('changes',undefined,false,10):{changes:[]}])
 if(current!==session||mine!==asking||!find.open)return
 find.loading=false
 if(s.value)things.push(...s.value.services.map(x=>({name:x.name,kind:'service · '+x.state+(x.simulated?' · sample data':''),extra:x.group,trouble:x.state!=='running',run:()=>{opened.add('service '+x.id);goTo('Services',()=>[...servicesBox.children].find(n=>n.service===x.id)?.firstChild)}})))
 if(f.value)things.push(...f.value.features.map(x=>({name:x.id+' · '+x.title,kind:'feature · '+x.stage+(bare&&x.simulated?' · sample data':''),extra:'',run:()=>goFeature(x.id)})))
 if(g.value)things.push(...g.value.changes.map(x=>({name:x.title,kind:'change · '+changeState(x)+(x.mine?'':' · from someone else')+(x.simulated?' · sample data':''),extra:x.repo+' '+x.number+' '+(x.task?.id||''),trouble:x.need==='failed'||x.need==='ready',run:()=>goChange(x)})))
 if(m.value)things.push(...m.value.nodes.filter(n=>n.agent).map(n=>({name:n.name,kind:'agent · '+stand(n.agent)[1],extra:n.id+' '+n.agent.duty,trouble:stand(n.agent)[1]==='waiting',run:()=>goAgent(n.id)})))
 const lost=[s.value?'':'services',g.value?'':'open changes',f.value?'':'features',m.value?'':'agents'].filter(Boolean)
 if(lost.length)find.missing='The '+lost.join(', ').replace(/, ([^,]*)$/,' and $1')+' could not be loaded, so they are not listed.'
 listFound(true)
}
// Once Atlas stops answering, the states in an open search are old too.
function forgetFound(){
 if(!find.open)return
 asking++;find.loading=false;things=things.filter(x=>!/^(service|change|feature|agent) /.test(x.kind));find.missing='Atlas could not be checked just now, so services, changes, features and agents are not listed.';listFound(true)
}
words.oninput=()=>listFound()
words.onkeydown=e=>{
 if(e.isComposing)return
 const step={ArrowDown:1,ArrowUp:-1}[e.key]
 if(step&&hits.length){e.preventDefault();picked=(picked+step+hits.length)%hits.length;mark()}
 if(e.key==='Enter'){e.preventDefault();choose(picked)}
}
$('#find-close').onclick=shut
// A closed search keeps nothing on the page.
find.onclose=()=>{if(!find.open){been();things=[];hits=[];$('#found').replaceChildren();$('#find-note').textContent=''}}
const beyond=e=>{const r=find.getBoundingClientRect();return e.clientX<r.left||e.clientX>r.right||e.clientY<r.top||e.clientY>r.bottom}
find.onpointerdown=e=>{outside=beyond(e)}
find.onclick=e=>{if(outside&&e.target===find&&beyond(e))shut()}
$('#single').onchange=()=>{single=$('#single').checked;try{localStorage.atlasSingleKeys=single?'on':'off'}catch{}}
document.addEventListener('keydown',e=>{
 if(!document.body.classList.contains('signed'))return
 if((e.ctrlKey||e.metaKey)&&!e.altKey&&!e.shiftKey&&e.key.toLowerCase()==='k'){e.preventDefault();if(!e.repeat)find.open?find.close():openFind();return}
 // Single keys stay out of the way of typing, of other shortcuts and of the open search.
 if(!single||find.open||e.ctrlKey||e.metaKey||e.altKey||e.repeat||e.target.closest?.('input,select,textarea,[contenteditable]'))return
 if(e.key==='/'||e.key==='?'){e.preventDefault();openFind(e.key==='?')}
 else if(/^[0-9]$/.test(e.key)&&tabs[(+e.key||10)-1]){e.preventDefault();goTo(tabs[(+e.key||10)-1])}
})
const practice=['nav','#view','#demo-row','#msg']
function signedIn(yes){
 $('#signin').hidden=$('#show-token').hidden=yes;showToken(false)
 document.body.classList.toggle('signed',!!yes);$('#home').disabled=!yes
 for(const p of practice)$(p).hidden=yes||privateMode||demoGone
 if(yes)return
 trail.quiet++;clearChat();find.close?.();if(dock.open)dock.close();document.body.classList.toggle('docked',false);dock.replaceChildren();dockList.replaceChildren();dockTopic.replaceChildren();Object.assign(side,{topic:'',data:null,why:'',said:''});side.asked++;trail.left.clear();trail.app=null;trail.s=0;trail.quiet--;try{hist?.replaceState?.({atlas:{s:0,n:trail.n}},'')}catch{}things=[];hits=[];words.value='';$('#found').replaceChildren();$('#find-note').textContent=''
 $('.tag').textContent=bare?LIVE_ONLY:SAMPLE;offerApps=null;ws.replaceChildren();statusBox.replaceChildren();controlBox.replaceChildren();$('#hosts').replaceChildren();$('#tabs').replaceChildren();openMore(false);appOpen='';inApp=false;document.body.classList.toggle('inapp',false);$('#crumb').replaceChildren();appsBox.replaceChildren();forgetGig();forgetHunt();forgetFin();forgetBur();forgetResale();forgetToday();forgetFeatures();growth.busy=0;featuresBox.replaceChildren();updateBox.replaceChildren();updateShown=updateFirst=updateSeen=updateNext='';updateDue=false;updateLost=0;updateAsked++;changesBox.replaceChildren();changeFormBox.replaceChildren();changesOf.clear();servicesBox.replaceChildren();lostAgents();failed='';moved=false;drawOld();crew.pick=null;crew.topics=[];crew.model=null;crew.view='topics';crew.find={text:'',state:'',topic:''};for(const n of Object.values(sieve))n.value='';topicBox.replaceChildren();crewMap.replaceChildren();talkBox.replaceChildren();crewFormBox.replaceChildren();giveBox.replaceChildren();waysBox.replaceChildren();crew.tasks=[];fuelBox.replaceChildren();readingBox.replaceChildren();fuelCards.clear();period.value='Last 7 days';serviceFormBox.replaceChildren();histories.clear();issued.replaceChildren();opened.clear();appsLoaded=false;tab='Today'
}
function showToken(on){$('#token').type=on?'text':'password';const b=$('#show-token');b.textContent=on?'Hide':'Show';b.ariaLabel=b.textContent+' sign-in'}
$('#show-token').onclick=()=>showToken($('#token').type==='password')
// Copying on a phone can add space around a sign-in. Space inside stays, because an owner's own one may have it.
$('#connect').onclick=async()=>{const typed=$('#token').value.replace(/[\r\n\t]+/g,'').trim();if(overview&&!typed)return again($('#connect'));if(typed&&typed!==credential){pendingWrites.clear();if(overview){overview=null;signedIn(false)}}const current=++session;ws.replaceChildren();credential=typed||credential;$('#token').value='';try{await refresh();if(current===session){signedIn(true);wm.textContent="Signed in to Atlas"}}catch(e){if(current!==session)return;wm.textContent=e.message+(typed&&/revoked identity/.test(e.message)?'. You entered '+typed.length+' characters'+(/\s/.test(typed)?', with a space inside':'')+'. A sign-in made by Atlas has 43 and no spaces.':'');overview=null;signedIn(false)}}
function leave(why){session++;pendingWrites.clear();credential='';endPasskey(passkeys.token);passkeys.token='';devicesBox.replaceChildren();deviceName.value='';deviceSaid.textContent='';forgetPush();overview=null;$('#token').value='';signedIn(false);wm.textContent=why}
$('#disconnect').onclick=()=>leave('Disconnected')
// An installed Atlas marks the page it serves (PAGE-01): no demo, and nothing called sample data before anyone signs in.
if(document.documentElement?.dataset?.bare!==undefined){bare=true;noDemo();plainSignIn();$('.tag').textContent=LIVE_ONLY;document.body.classList.toggle('bare',true)}
