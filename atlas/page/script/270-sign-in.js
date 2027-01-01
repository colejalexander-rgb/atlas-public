// The newest first, in words. The same rows as Atlas sent them stay one tap away.
function eventList(rows,kind){
 const denied=kind==='denied',raw=el('details','')
 if(!rows.length)return [el('p',denied?'No request was denied.':'Nothing is recorded yet.')]
 raw.append(el('summary','As data'),el('pre',JSON.stringify(rows,null,2)))
 return [el('h3',denied?'Denied requests, newest first':'Recent events, newest first'),...rows.map(r=>item(denied?r.route||'unknown request':r.action,new Date(r.at).toLocaleString(),
  'By '+r.actor+(denied?' · refused with status '+r.status:'')+(r.count>1?' · '+many(r.count,'time')+' since '+new Date(r.first).toLocaleString():''))),raw]
}
// The form is made once, so Refresh cannot empty what is half filled.
const issued=el('div',''),signInBox=el('div','')
// Passkeys. The device asks for a face, finger or PIN, and Atlas gives this page a key of its own that ends by itself.
const passkeys={on:false,token:''},devicesBox=el('div',''),deviceName=el('input',''),deviceSaid=el('p','')
const fromText=s=>Uint8Array.from(atob(s.replace(/-/g,'+').replace(/_/g,'/')),c=>c.charCodeAt(0))
const toText=b=>btoa(String.fromCharCode(...new Uint8Array(b))).replace(/\+/g,'-').replace(/\//g,'_').replace(/=+$/,'')
async function ask(path,body){
 let r,data
 try{r=await fetch('/v1/passkeys/'+path,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body||{}),cache:'no-store'});data=await r.json()}catch{throw Error('Atlas did not answer. Try again.')}
 if(!r.ok)throw Error(typeof data.detail==='string'?data.detail:'Check the code and the name. A name has letters, numbers, spaces and . _ - only.')
 return data
}
function whyNot(e){return e.name==='NotAllowedError'?'It was cancelled or took too long. Try again.':e.name==='InvalidStateError'?'This device is set up already. Sign in with it.':e.message}
async function addDevice(code,name){
 const o=await ask('add/start',{code,name})
 const made=await navigator.credentials.create({publicKey:{...o,challenge:fromText(o.challenge),user:{...o.user,id:fromText(o.user.id)},excludeCredentials:(o.excludeCredentials||[]).map(c=>({...c,id:fromText(c.id)}))}})
 return ask('add/finish',{code,name,credential:{id:made.id,rawId:toText(made.rawId),type:made.type,response:{clientDataJSON:toText(made.response.clientDataJSON),attestationObject:toText(made.response.attestationObject)}}})
}
async function enter(){
 const o=await ask('sign-in/start'),got=await navigator.credentials.get({publicKey:{...o,challenge:fromText(o.challenge),allowCredentials:[]}}),a=got.response
 return ask('sign-in/finish',{credential:{id:got.id,rawId:toText(got.rawId),type:got.type,response:{clientDataJSON:toText(a.clientDataJSON),authenticatorData:toText(a.authenticatorData),signature:toText(a.signature),userHandle:a.userHandle?toText(a.userHandle):null}}})
}
// One press at a time. What went wrong is said beside the button.
function press(button,work){button.onclick=async()=>{const current=session;button.disabled=true;wm.textContent='';try{await work(current)}catch(e){if(current===session)wm.textContent=whyNot(e)}finally{button.disabled=false}}}
press($('#passkey-in'),async current=>{
 const made=await enter()
 if(current!==session)return endPasskey(made.token)
 endPasskey(passkeys.token);passkeys.token=made.token      // a first load that failed may have left one
 $('#token').value=made.token;await $('#connect').onclick()
})
press($('#passkey-add'),async()=>{
 await addDevice($('#passkey-code').value,$('#passkey-name').value.trim())
 $('#passkey-code').value='';$('#passkey-new').open=false;wm.textContent='This device is added. Now press Sign in with Face ID or Windows Hello.'
})
// Ends at Atlas too, not only in this page. Every key the page was given is ended here once.
function endPasskey(token){
 if(token)fetch('/v1/passkeys/sign-out',{method:'POST',headers:{Authorization:'Bearer '+token},keepalive:true}).catch(()=>{})
}
async function showDevices(said){
 const current=session,rows=await api('passkeys')
 if(current!==session)return
 const name=deviceName,out=deviceSaid,label=el('label','Name for this device'),line=el('div',''),here=el('button','Add this device'),code=el('button','Make a code for another device')
 if(said!==undefined)out.textContent=said
 name.type='text';name.className='field';name.maxLength=40;name.autocomplete='off';label.append(name);line.append(label);out.setAttribute('role','status')
 for(const b of [here,code])b.style.margin='4px 8px 4px 0'
 const go=(button,work)=>button.onclick=async()=>{button.disabled=true;try{await work()}catch(e){if(current===session)out.textContent=whyNot(e)}finally{button.disabled=false}}
 go(here,async()=>{const made=await api('passkeys/code',{},true);await addDevice(made.code,name.value.trim());if(current!==session)return;name.value='';await showDevices('This device is added.')})
 go(code,async()=>{const made=await api('passkeys/code',{},true);if(current===session)out.textContent='Code: '+made.code+'. It works once, for '+made.minutes+' minutes. On the other device open this address and choose Add this device.'})
 devicesBox.replaceChildren(el('h2','Devices that can sign in'),...rows.flatMap(d=>{
  const off=el('button','Remove '+d.name);go(off,async()=>{await api('passkeys/'+d.id+'/remove',{});if(current===session)await showDevices(d.name+' is removed and signed out.')})
  return [el('p',d.name+' · added '+new Date(d.added*1000).toLocaleString()+(d.used?' · last used '+new Date(d.used*1000).toLocaleString():' · not used yet')),off]}),
  ...(rows.length?[]:[el('p','No device is added yet.')]),line,here,code,out)
}
// Asked once. Without the switch, HTTPS or a browser that can, nothing is shown.
if(globalThis.location?.protocol==='https:'&&globalThis.PublicKeyCredential)fetch('/v1/passkeys/ready',{cache:'no-store'}).then(r=>r.json()).then(r=>{passkeys.on=r.on===true;$('#passkey').hidden=!passkeys.on}).catch(()=>{})
const SCOPES={read:'see status and records',task:'manage tasks',memory:'write shared notes',home:'ask for home actions',worker:'run sample work',report:'send readings only',review:'review work',deliver:'send accepted work to GitHub, and nothing else'}
function signInForm(){
 const box=el('details',''),label=el('label','Name'),name=el('input',''),picks={}
 box.append(el('summary','Add a limited sign-in'),el('p','Tick only what it needs. It can never do what only the owner can.'))
 name.type='text';name.className='field';name.autocomplete='off';label.append(name);box.append(label)
 for(const [scope,what] of Object.entries(SCOPES)){
  const l=el('label',''),tick=el('input','');l.className='tick';tick.type='checkbox';picks[scope]=tick;l.append(tick,el('span',scope+': '+what));box.append(l)
 }
 const go=el('button','Create sign-in');go.className='primary'
 go.onclick=async()=>{
  const current=session,scopes=Object.keys(picks).filter(s=>picks[s].checked)
  if(!String(name.value).trim()||!scopes.length){issued.replaceChildren(el('p','Give it a name and tick at least one thing.'));return}
  go.disabled=true
  try{
   const made=await api('identities',{name:String(name.value).trim(),scopes})
   if(current!==session)return
   name.value='';for(const n of Object.values(picks))n.checked=false
   issued.replaceChildren(el('p','Credential for '+made.name+'. Copy it now: it is not shown again.'),el('pre',made.token),
    action('Hide it',async()=>issued.replaceChildren()))
  }catch(e){if(current===session)issued.replaceChildren(el('p',e.message))}finally{go.disabled=false}
 }
 box.append(go)
 return [box,issued]
}
function forgetSignIns(){issued.replaceChildren();signInBox.replaceChildren();devicesBox.replaceChildren();deviceName.value='';deviceSaid.textContent=''}
