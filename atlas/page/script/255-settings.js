// Settings (FRAME-01). Atlas's own are here, and each app keeps its own under its last tab. Both lead to the other, and nothing is set in two places.
const settingsBox=el('div',''),setApps=el('div',''),setLook=el('div',''),setPeople=el('div',''),setElse=el('div',''),setModel=el('div',''),setCount=el('p',''),setLog=el('div','')
settingsBox.id='settings'
// What opens the Settings tab of an app. An app that is not drawn yet draws it once its records are there.
const APPSET={'Job Search':()=>{if(hunt.shown)openJobSettings();else{jobs.part='';jobs.view='settings'}},'GigCheck':()=>{gig.view='Settings';if(gig.shown)drawGig()},'Finance':()=>goFin('Settings'),'Burble':()=>{bur.view='Settings';if(bur.shown)drawBur()},Food:()=>{eat.view='Settings';if(eat.shown)goFood('Settings')},Shopping:()=>{buy.view='Settings';if(buy.shown)goBuy('Settings')},'Income experiments':()=>{income.view='Settings';if(income.shown)goIncome('Settings')}}
function goAppSettings(name){APPSET[name]?.();leadTo(name,()=>{APPSET[name]?.();return [...document.querySelectorAll('.apptabs [aria-current=true]')].find(n=>n.getClientRects().length)})}
// Stands first under an app's Settings tab.
function atlasSettingsLink(name,line='These are only for '+name+'. Devices, alerts and the look are Atlas’s own.'){
 const box=el('div',''),b=el('button','Atlas settings');box.className='row set-link';b.type='button';b.prepend?.(icon('Settings'));b.onclick=()=>goTo('Settings')
 box.append(el('p',line),b);return box
}
function setCard(title,...nodes){const box=el('div','');box.className='host';box.append(el('h3',title),...nodes);return box}
function setRow(name,line,text,run,label){const b=el('button',text),box=el('div',''),words=el('div','');b.type='button';if(label)b.ariaLabel=label;b.onclick=run;box.className='row set-row';words.append(el('b',name),...(line?[el('small',line)]:[]));box.append(words,b);return box}
const APPLINE={'Job Search':'Limits, employers, search words and places','GigCheck':'Goals and driving costs','Finance':'Bank connection, limits, income and travel','Burble':'Home position and drop zones',Food:'Names on receipts and hidden recipes',Shopping:'How the figures are worked out','Income experiments':'Usual costs and what auctions to look for'}
// Settings that work on what a section shows are set there, beside what they change.
const ELSEWHERE=[['Automatic updates','Development','Whether Atlas installs new versions by itself'],['Backups and computers','Status','When the last copy was made and what reports'],['Agents and their limits','Agents','Who may start, with what and how much'],['Work, quiet hours and providers','Work','When agents may work and which AI is on'],['Subscriptions and allowance','Usage','Readings of what is left']]
function lookSet(){
 const l=el('label','Colors'),n=el('select',''),k=el('label',''),tick=el('input','')
 n.className='field';n.append(option('','Like the system'),option('dark','Dark'),option('light','Light'));n.value=chosen||'';n.onchange=()=>n.value?theme(n.value==='light'):themeOfSystem();l.append(n)
 k.className='tick';tick.type='checkbox';tick.checked=single;tick.onchange=()=>keySingle(tick.checked);k.append(tick,'Use the single keys: / ? and 0 to 9')
 setLook.replaceChildren(l,k)
}
// The model on the owner's desktop, LOCAL-01. Shown only once the installed copy has its address and key.
async function drawModelSet(){
 const current=session
 let m;try{m=await api('local')}catch{return}
 if(current!==session)return
 const said=JSON.stringify(m);if(setModel.said===said)return
 setModel.said=said;setModel.className=m.configured?'host':''
 if(!m.configured)return setModel.replaceChildren()
 const states={ready:'Ready in the chat',starting:'Starting',off:'Off',game:'Waiting for a game to end',away:'Not reachable',trouble:'Not working'}
 setModel.replaceChildren(el('h3','My PC’s model'),setRow(states[m.state],m.why||m.model||'',m.enabled?'Switch off':'Switch on',
  async()=>{try{await api('local',{revision:m.revision,enabled:!m.enabled},true)}catch(e){wm.textContent=e.message}setModel.said='';await drawModelSet()},(m.enabled?'Switch off':'Switch on')+' the model on my PC'))
}
function drawSettings(){
 if(!overview?.identity.scopes.includes('owner'))return
 if(!settingsBox.children.length){
  const split=el('div',''),left=el('div',''),right=el('div','');split.className='split'
  left.append(setCard('Each app',setApps),setCard('Look',setLook),setCard('What’s new',newsPast),setCard('Set beside what it changes',setElse),setModel);right.append(pushBox,setPeople,activityCard());split.append(left,right);settingsBox.append(el('h2','Settings'),split)
  setPeople.className='host';setPeople.replaceChildren(el('h3','Who can sign in'),...signInsView(),devicesBox)
 }
 const apps=(overview.apps||[]).join(),places=tabs.join()
 if(setApps.said!==apps){setApps.said=apps;setApps.replaceChildren(...(overview.apps||[]).map(a=>setRow(a,APPLINE[a],'Open',()=>goAppSettings(a),'Open the settings of '+a)))}
 if(setElse.said!==places){setElse.said=places;setElse.replaceChildren(...ELSEWHERE.filter(([,t])=>tabs.includes(t)).map(([name,t,line])=>setRow(name,line,t,()=>goTo(t),'Open '+t+' for: '+name)))}
 if(!setLook.contains?.(document.activeElement))lookSet()
 const events=many(overview.audit_count,'recorded event')+'.'
 if(setCount.textContent!==events){setCount.textContent=events;setLog.replaceChildren()}      // an opened list would be old beside a new count
 drawModelSet()
 return setPeople.again?.()
}
// What was done and what was refused. Folded, and only the owner has this page.
function activityCard(){
 const current=session,box=el('details',''),show=(text,kind)=>{const n=el('button',text);n.type='button';n.style.margin='4px 8px 4px 0';n.onclick=async()=>{
   try{const rows=await api('audit?kind='+kind);if(current===session)setLog.replaceChildren(...eventList(rows,kind))}
   catch(e){if(current===session)setLog.replaceChildren(el('p','The events are unavailable. '+e.message))}
  };return n}
 box.className='host';box.append(el('summary','Activity'),setCount,show('View recent events (owner)','events'),show('View denied requests (owner)','denied'),setLog)
 return box
}
function signInsView(){
 const current=session
 const people=el('div',''),list=el('button','List identities')
 list.style.margin='4px 8px 4px 0'
 let asked=0,said=''
 const read=async()=>{
  const mine=++asked
  try{
   const rows=await api('identities'),now=JSON.stringify(rows)
   if(current!==session||mine!==asked||said===now)return
   said=now
   people.replaceChildren(...rows.flatMap(r=>[el('p',r.name+' · '+r.scopes.join(', ')+(r.revoked?' · revoked':'')),
    ...(r.revoked?[]:[action('Revoke '+r.name,()=>api('identities/'+r.name+'/revoke',{}))])]))
   if(!rows.length)people.textContent='No identities issued.'
  }catch(e){if(current===session)wm.textContent=e.message}
 }
 list.onclick=()=>{said='';return read()}
 // Once shown, the list is read again at every refresh, so that a revoked sign-in never looks active.
 setPeople.again=()=>said?read():null
 if(!signInBox.children.length)signInBox.append(...signInForm())
 return [list,people,signInBox]
}
function forgetAtlasSettings(){for(const b of [settingsBox,setApps,setLook,setPeople,setElse,setLog,setCount,setModel])b.replaceChildren();setApps.said=setElse.said=setModel.said='';setPeople.again=null}
