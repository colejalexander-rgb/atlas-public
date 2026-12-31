// In a box of their own, so that the check every 30 seconds brings a new one.
const noticesBox=el('div','')
function showNotices(data){
 const sources=data.status?.sources||[],owner=data.identity.scopes.includes('owner'),said=JSON.stringify([data.alerts,sources.map(s=>s.id),owner])
 if(noticesBox.said===said)return
 const held=noticesBox.contains?.(document.activeElement)&&document.activeElement.textContent
 noticesBox.said=said;noticesBox.replaceChildren(...(data.alerts?alertView(data.alerts,sources,owner):[]))
 if(held)refocus(held)
}
// Alerts on the iPhone (ALERT-01). Safari shows them by itself, so there is no script to install on the phone. It allows them only
// for a page that is on the Home Screen, and only after a press. The phone's id is worked out from its secret address, which never comes back.
const pushBox=el('div',''),pushSaid=el('p','');pushBox.id='push'
let pushBusy=false,pushAsks=0,pushDrawn='',pushState='',pushNew
const apple=()=>/iPhone|iPad|iPod/.test(navigator.userAgent)||navigator.platform==='MacIntel'&&navigator.maxTouchPoints>1
const atHome=()=>navigator.standalone===true||matchMedia('(display-mode: standalone)').matches
async function pushId(sub){return [...new Uint8Array(await crypto.subtle.digest('SHA-256',new TextEncoder().encode(sub.endpoint)))].slice(0,8).map(b=>b.toString(16).padStart(2,'0')).join('')}
function forgetPush(){pushBox.replaceChildren();pushSaid.textContent=pushDrawn=pushState='';pushNew=undefined}
function forgetAlerts(){noticesBox.said='';noticesBox.replaceChildren();forgetPush()}
const ownerIn=()=>!!credential&&!!overview&&overview.identity.scopes.includes('owner')
async function showPush(said){
 // Two questions can overlap. Only the newest one draws, or an old answer would call a phone off that is on.
 if(said!==undefined)pushNew=said      // whichever question draws says it
 const current=session,mineNow=++pushAsks,old=()=>current!==session||mineNow!==pushAsks||pushBusy
 let data,phone,sub,id
 try{data=await api('push');phone=data.ready&&apple()&&atHome()&&!!window.pushManager;sub=phone?await window.pushManager.getSubscription():null;id=sub&&await pushId(sub)}
 catch(e){if(old())return;pushDrawn=pushState='';pushSaid.textContent=pushNew||'';pushNew=undefined;pushBox.replaceChildren(el('h2',apple()?'Alerts on this phone':'Alerts on your iPhone'),el('p','Whether alerts are on is unknown. '+e.message),pushSaid);return}
 if(old())return
 if(!data.ready)return forgetPush()
 pushSaid.setAttribute('role','status')
 const mine=data.devices.find(d=>d.id===id),others=data.devices.filter(d=>d!==mine),refused=phone&&Notification.permission==='denied',out=[el('h2',apple()?'Alerts on this phone':'Alerts on your iPhone')]
 let now=id+' '+data.devices.map(d=>d.id)
 const state=(kind,text)=>{const n=el('p',text);n.className='state '+kind;out.push(n);now+=text}
 const button=(text,work,main)=>{const n=el('button',text);n.style.margin='4px 8px 4px 0';if(main)n.className='primary'
  n.onclick=async()=>{if(pushBusy)return;pushBusy=true;pushDrawn='';for(const b of pushBox.querySelectorAll('button'))b.disabled=true;let words
   try{words=await work()}catch(e){words=e.name==='NotAllowedError'?'The iPhone did not allow it.':e.message}
   pushBusy=false;if(current!==session)return void(ownerIn()&&showPush())      // signed in again meanwhile
   pushSaid.textContent=pushNew=words;await refresh().catch(()=>{})      // the notices above say whether they ring too
   if(current!==session)return
   await showPush(words);refocus(text)}
  out.push(n)}
 // The press must lead straight to the phone's question, so nothing is asked of Atlas before it.
 const turnOn=async()=>{
  if(sub)await sub.unsubscribe()      // an address Apple has given up does not come back to life
  const made=(await window.pushManager.subscribe({userVisibleOnly:true,applicationServerKey:fromText(data.key)})).toJSON()
  await api('push/devices',{endpoint:made.endpoint,p256dh:made.keys.p256dh,auth:made.keys.auth,instead:id},true)
  return 'Alerts are on. Send a test alert to see one.'
 }
 const turnOff=async()=>{await api('push/devices/'+id+'/remove',{},true);await sub.unsubscribe().catch(()=>{});return 'Alerts are off on this phone.'}
 const test=async()=>{const r=await api('push/test',{id},true);return r.sent?'Apple has the test alert. It should arrive in a few seconds.':'The test alert was not sent.'}
 if(!apple())out.push(el('p',data.devices.length?'Atlas rings when something breaks. To change more than this, open Atlas on the phone.':'Atlas can ring on an iPhone. Open it there to turn that on. No phone gets alerts yet.'))
 else if(!atHome()){
  const steps=el('ol','');steps.append(el('li','In Safari press Share, then Add to Home Screen. Share may be behind the three dots. If it shows Open as Web App, leave that on.'),el('li','Open Atlas from its new icon and sign in there. That sign-in is separate from Safari\'s.'),el('li','Come back to Settings and press Turn on alerts.'))
  state('off','Not possible yet: Atlas is not opened from the Home Screen');out.push(steps)
 }
 else if(!phone){state('unknown','This iPhone is too old for alerts');out.push(el('p','Alerts need iOS 18.4 or later. Look under Settings, General, Software Update.'))}
 else if(refused){state('stopped','Refused in this iPhone\'s settings');out.push(el('p','Open Settings, Notifications, Atlas and switch on Allow Notifications. Then come back here.'))
  if(mine)button('Turn off',turnOff)}
 else if(mine){
  const bad=mine.trouble
  state(bad?'unhealthy':'running',bad?'On, but the last alert did not arrive':'On')
  if(bad)out.push(el('p',bad.why+'. Since '+ago(bad.since)+'. '+(mine.waiting?'Atlas tries again by itself.':'Send a test alert to see whether it works again.')))
  out.push(el('p','Turned on '+ago(mine.added)+' · '+(mine.last_good?'last sent '+ago(mine.last_good):'nothing sent yet')))
  button('Send a test alert',test);button('Turn off',turnOff)
 }
 else if(sub){state('stopped','Stopped working');out.push(el('p',(data.gone.some(g=>g.id===id)?'Apple no longer knows this phone':'Atlas no longer sends to this phone')+'. Press Turn on again.'));button('Turn on again',turnOn,true)}
 else{state('off','Off');out.push(el('p','Atlas rings here when something breaks, such as the backup or the bank sync. A lock screen shows the name of what broke, never an amount.'));button('Turn on alerts',turnOn,true)}
 out.push(pushSaid)
 const lost=data.gone.filter(g=>g.id!==id)
 if(lost.length)out.push(el('p','A phone was taken off '+ago(lost.at(-1).at)+', because Apple no longer knows it. Open Atlas on that phone and turn alerts on again.'))
 for(const d of others){
  out.push(item(phone?'Another phone':'iPhone',d.trouble?'not arriving':'on','Turned on '+ago(d.added)+' · '+(d.last_good?'last sent '+ago(d.last_good):'nothing sent yet'),d.trouble&&d.trouble.why+'.'))
  button('Turn off'+(others.length>1||mine?' the one from '+ago(d.added):''),async()=>{await api('push/devices/'+d.id+'/remove',{},true);return 'Alerts are off on that phone.'})
 }
 // What a press led to is said until the state is another one. Then it would contradict it.
 if(pushNew!==undefined)pushSaid.textContent=pushNew;else if(now!==pushState)pushSaid.textContent=''
 pushState=now;pushNew=undefined
 const drawn=data.key+now+out.map(n=>n.textContent).join('\n');if(drawn===pushDrawn)return      // nothing is new, so the keyboard keeps its place
 pushDrawn=drawn
 const held=pushBox.contains(document.activeElement)&&document.activeElement.textContent
 pushBox.replaceChildren(...out);if(held)refocus(held)
}
const lookAgain=()=>{if(!document.hidden&&ownerIn()&&pushBox.children.length)showPush()}
document.addEventListener('visibilitychange',lookAgain);setInterval(lookAgain,30000)
