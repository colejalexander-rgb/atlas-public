// The browser keeps the page (SPEED-06). Back, and a tab brought back, can show the kept copy without asking Atlas, which may
// have a newer one. So they ask, and show nothing until answered. A page that the browser freezes whole to come back to signs out first, and holds nothing.
if(globalThis.performance?.getEntriesByType?.('navigation')[0]?.type==='back_forward'){document.documentElement.hidden=true;location.reload()}
addEventListener('pagehide',e=>{if(e.persisted&&credential)leave('')})
addEventListener('pageshow',e=>{if(e.persisted)location.reload()})
// The system's setting decides until the button is pressed. That choice is kept in this browser.
// The older relayTheme value was saved without anyone choosing it, so it is not read.
const systemLight=matchMedia('(prefers-color-scheme:light)')
// A choice saved while this page was called Relay still counts.
const kept=k=>{try{return localStorage['atlas'+k]??localStorage['relay'+k]}catch{}}
let chosen=kept('ThemeChoice')
function showTheme(){
 const light=chosen?chosen==='light':systemLight.matches
 document.body.classList.toggle('light',light)
 const n=document.getElementById('theme');n.title=n.lastElementChild.textContent=light?'Dark mode':'Light mode'
}
function theme(light){chosen=light?'light':'dark';try{localStorage.atlasThemeChoice=chosen}catch{};showTheme()}
// Back to what the system says.
function themeOfSystem(){chosen='';try{localStorage.atlasThemeChoice='';delete localStorage.relayThemeChoice}catch{};showTheme()}
systemLight.addEventListener('change',showTheme)
showTheme()
// The side folds to its symbols where there is little room and when the owner folds it, and that choice is kept. In an app it is away, and the button opens it over the app (FRAME-01).
const roomy=matchMedia('(min-width:1100px)')
let folded=kept('Menu')==='hidden'
function menu(){
 const rail=!inApp&&(!roomy.matches||folded),n=document.getElementById('menu')
 document.body.classList.toggle('rail',rail)
 n.title=n.lastElementChild.textContent=inApp?'Atlas menu':rail?'Unfold menu':'Fold menu';n.ariaExpanded=String(inApp?flap==='side':!rail)
}
roomy.addEventListener('change',menu)
const $=s=>document.querySelector(s), pages=['Overview','Task','Usage','Home'];let page=0,step=0;
let rev=0,busy=false
async function sync(action){
 if(busy)return
 busy=true
 try{
 const r=await fetch(action?'/event':'/state',action?{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({key:crypto.randomUUID(),revision:rev,action})}:{cache:'no-store'})
 if(r.status===404)return noDemo()
 if(!r.ok)throw Error()
 const state=await r.json()
 rev=state.revision;step=state.step
 if(action==='reset')go(0)
 render()
 }catch{$('#msg').textContent='State unavailable or changed. Refresh before continuing.'}finally{busy=false}
}
const stages=['Ready to test','Duplicate found','Ready for review','Accepted'], actions=['Run sample test','Retry with Claude','Accept change','View usage'], details=['Add one follow-up to a saved job, even if the request arrives twice.','Codex trial returned two reminders. Reuse the original request ID on retry.','Claude trial returned one reminder. Both checks passed. Review the sample change below.','One follow-up saved. Both attempts stay visible under the same task.'];
function go(n){location.hash=pages[n].toLowerCase()}
function route(){page=Math.max(0,pages.findIndex(p=>p.toLowerCase()===location.hash.slice(1)));render();scrollTo(0,0)}
addEventListener('hashchange',route)
page=Math.max(0,pages.findIndex(p=>p.toLowerCase()===location.hash.slice(1)))
function resetDemo(){sync('reset')}
function advance(){if(step===3)go(2);else sync('advance')}
const row=(a,b)=>'<div class=row><span>'+a+'</span><b>'+b+'</b></div>',tiles=(a,b,c,d)=>'<div class=grid><div class=tile><small>'+a+'</small><strong>'+b+'</strong></div><div class=tile><small>'+c+'</small><strong>'+d+'</strong></div></div>';
function render(){
$('nav').innerHTML=pages.map((p,i)=>'<button aria-current="'+(i===page)+'" data-do="go" data-page="'+i+'">'+p+'</button>').join('');
let count=Math.min(step,2),done=Number(step===3);
let brief='Atlas / JOB-01 / revision '+rev+'\nGoal: one reminder per request ID.\nStatus: '+stages[step]+'.\n'+details[step]+'\nNext: '+actions[step]+'.\nSandbox only. No live jobs or agents.';
$('#view').innerHTML='<small>Personal workspace &nbsp; / &nbsp; 0'+(page+1)+'</small><h1>'+['Your workspace','Job follow-up','AI usage','Home systems'][page]+'</h1>'+[
'<article><b>JOB-01 · '+stages[step]+'</b><h2>Job follow-up</h2><p>'+details[step]+'</p><button data-do="go" data-page="1">Open task &nbsp; →</button></article><section>'+row('Development','Demo')+'<hr>'+tiles('Attempts',count,'Accepted',done)+'<p>One task across two providers. Try the sample failure, retry and review.</p><button data-do="go" data-page="2">View usage →</button></section><section>'+row('Home systems','Offline')+'<p>No devices connected.</p><button data-do="go" data-page="3">Inspect controls →</button></section>',
'<section>'+row('JOB-01',stages[step])+'<hr><h2>Prevent duplicate reminders</h2><p>'+details[step]+'</p>'+(step>=2?'<pre>− Insert reminder on every request\n+ Find or create by request ID\n\n✓ First request creates one reminder\n✓ Replay keeps the count at one</pre>':'')+'<button class=primary data-do="advance">'+actions[step]+' →</button></section><section><h2>Project handoff</h2><pre>'+brief+'</pre><button data-do="copy">Copy handoff</button></section>',
tiles('Attempts',count,'Accepted',done)+'<section><h2>Sample run history</h2><p>JOB-01 · One shared task ID</p>'+(count?'<hr>'+row('Codex · attempt 1','Failed'):'<p>No attempts yet.</p>')+(count===2?'<hr>'+row('Claude · attempt 2','Passed'):'')+'<hr>'+row('Actual demo spend','$0.00')+'<p>Scripted example. No paid models were called.</p><button data-do="go" data-page="1">Review task →</button></section><section><h2>Live accounts</h2><p>Usage, reset times, tokens and subscription costs are unknown until connected.</p></section>',
'<section>'+row('Windows desktop','Unknown')+'<hr>'+row('Last backup','Unknown')+'<hr>'+row('Lights & Fire TV','Unlinked')+'</section><section><h2>Power controls locked</h2><p>A missing heartbeat can mean Wi-Fi dropped. Confirm shutdown independently before cycling power.</p><button disabled>Start desktop</button></section>'
][page];$('#msg').textContent='Local SQLite sandbox. No Drive sync, device commands or live agent calls.'}
async function copyBrief(){try{await navigator.clipboard.writeText($('#view section:last-child pre').textContent);$('#msg').textContent='Handoff copied.'}catch{$('#msg').textContent='Select the handoff text to copy it manually.'}}
const does={search:()=>openFind(),menu:()=>{if(inApp)return turnFlap('side');folded=!folded;try{localStorage.atlasMenu=folded?'hidden':'shown'}catch{}menu()},apps:()=>turnFlap('apps'),state:()=>turnFlap('state'),dock:()=>dock.open?shutDock():openDock(),home:()=>{if(overview)goTo(tabs[0])},theme:()=>theme(!document.body.classList.contains('light')),reset:resetDemo,advance,copy:copyBrief,go:n=>go(+n.dataset.page)}
document.addEventListener('click',e=>{const n=e.target.closest('[data-do]');if(n)does[n.dataset.do](n)})
if(location.hostname.endsWith('.ts.net')){
 $('#control').open=true
 $('nav').hidden=true
 $('#view').hidden=true
 $('#demo-row').hidden=true
}else if(document.documentElement.dataset.bare===undefined)sync()
