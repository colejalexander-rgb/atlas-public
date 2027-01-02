let session=0, privateMode=globalThis.location?.hostname.endsWith('.ts.net')||false, credential='', overview=null
const el=(tag,text)=>{const n=document.createElement(tag);n.textContent=text;return n}
const option=(value,text)=>{const n=el('option',text);n.value=value;return n}
const drawing=(tag,set)=>{const n=document.createElementNS('http://www.w3.org/2000/svg',tag);for(const k in set)n.setAttribute(k,set[k]);return n}
// A form's way to add a field with its label. It keeps the field under its key.
const fieldsIn=(form,fields)=>(key,label,n)=>{const l=el('label',label);n.className='field';l.append(n);form.append(l);return fields[key]=n}
const count=v=>v==null?'unknown':v.toLocaleString()
const today=()=>{const d=new Date();return d.getFullYear()+'-'+String(d.getMonth()+1).padStart(2,'0')+'-'+String(d.getDate()).padStart(2,'0')}
const ws=$('#ws-content'), wm=$('#ws-message')
// One symbol for each section and app. The name always stands beside it or is its label.
const ICONS={Settings:'M4 7h9M17 7h3M4 17h3M11 17h9M17 7a2 2 0 1 1-4 0 2 2 0 1 1 4 0M11 17a2 2 0 1 1-4 0 2 2 0 1 1 4 0',Pause:'M9 5v14M15 5v14',Play:'M7 4l13 8-13 8z',Today:'M3 3h7v7H3zM14 3h7v7h-7zM3 14h7v7H3zM14 14h7v7h-7z',Status:'M2 12h5l3-8 4 16 3-8h5',Services:'M4 4h16v6H4zM4 14h16v6H4zM8 7h.01M8 17h.01',Work:'M4 6l2 2 3-4M4 16l2 2 3-4M13 6h7M13 17h7',
 Agents:'M8 5a3 3 0 1 1 0 .1M5 8v8m0 0a3 3 0 1 1-.1 0M8 19q11 0 11-10m-3-3a3 3 0 1 1 0 .1',Development:'M8 7l-5 5 5 5M16 7l5 5-5 5M14 4l-4 16',Usage:'M4 18a9 9 0 1 1 16 0M12 15l4-6',Late:'M21 12a9 9 0 1 1-18 0 9 9 0 1 1 18 0M12 7v5l3 2',Apps:'M3 3h7v7H3zM14 3h7v7h-7zM3 14h7v7H3zM17 14v7m-3.5-3.5h7',
 Home:'M3 11l9-7 9 7v9H3zM10 20v-6h4v6',Network:'M21 12a9 9 0 1 1-18 0 9 9 0 1 1 18 0M3 12h18M12 3q8 9 0 18M12 3q-8 9 0 18',Chat:'M3 4h18v13H10l-5 4v-4H3z',More:'M4 7h16M4 12h16M4 17h16',
 'Job Search':'M3 7h18v13H3zM9 7V4h6v3M3 12q9 4 18 0M12 13v3',Finance:'M3 19V5m0 14h18M6 14l5-5 4 3 6-7',GigCheck:'M2 15l3-8h14l3 8v4h-3v-2H5v2H2zM4 13h16M6 15h1m10 0h1',Burble:'M7 18a4 4 0 0 1 0-8 6 6 0 0 1 11 1 3.5 3.5 0 0 1 0 7z',Food:'M6 3v7a2.5 2.5 0 0 0 5 0V3M8.5 3v18M17 3c-3 2-3 8 0 10v8M17 3v10',Shopping:'M6 8h12l1 12H5zM9 8a3 3 0 0 1 6 0','Income experiments':'M3 3h9l9 9-9 9-9-9zM7.5 7.5h.01'}
function icon(name){const box=drawing('svg',{viewBox:'0 0 24 24',class:'icon','aria-hidden':'true'});box.append(drawing('path',{d:ICONS[name]}));return box}
// The name is the button's own text, so it can be found by it, and stays its label when the rail shows the symbol alone.
function withIcon(n){const t=n.textContent;if(ICONS[t]){n.title=t;n.prepend?.(icon(t))}return n}
// PAGE-01. bare: Atlas leaves the practice parts out, so nothing made up is offered and the header never calls a record sample data.
let bare=false,demoGone=false,offerApps=null
function noDemo(){
 demoGone=true
 for(const p of practice)$(p).hidden=true
 $('#control').open=true
}
// The sign-in of an installed Atlas says nothing about a sandbox or a pretend AI.
function plainSignIn(){$('#signin>p').textContent='The credential stays in page memory.';$('#signin>label').textContent='Credential'}
// When somebody last touched this page. One that only watches does not hold an update back (LIVE-01, follow.py).
let usedAt=0      // nothing signs in without a touch, so this starts as never
for(const kind of ['pointerdown','keydown','input','wheel','touchmove'])globalThis.document?.addEventListener?.(kind,()=>{usedAt=Date.now()},{capture:true,passive:true})
const watching=()=>Date.now()-usedAt>60000?{'X-Atlas-Watching':'1'}:{}
const pendingWrites=new Map()
// Repeatable actions are safe to run again, so each tap is a new request rather than a replay.
// Only a read may have a time limit: a write that is given up on may still have happened.
async function api(path,body,repeatable=false,seconds=0){
 const options={headers:{Authorization:'Bearer '+credential,...watching()},cache:'no-store'}
 const key=path+' '+JSON.stringify(body)
 const current=session
 if(body){
   if(repeatable || !pendingWrites.has(key)){
     const payload={...body,request_id:crypto.randomUUID()}
     if(path==='tasks')payload.id='job-'+payload.request_id.slice(0,12)
     pendingWrites.set(key,JSON.stringify(payload))
   }
   options.method='POST'
   options.headers['Content-Type']='application/json'
   options.body=pendingWrites.get(key)
 }
 // Only a request that keeps nothing may be given up on a timer.
 const keeps=body&&path!=='gig/offer'&&path!=='food/read'&&path!=='shops/read'&&path!=='burble/loads'&&path!=='job-search/find'&&path!=='job-search/limits/try'&&path!=='job-search/places/look'&&path!=='job-search/known/find'&&!/^job-search\/drafts\/postings\/[^/]+\/preview$/.test(path)
 if(seconds&&!keeps)options.signal=AbortSignal.timeout(seconds*1000)
 let r,data
 try{r=await fetch('/v1/'+path,options);data=await r.json()}
 catch{throw Object.assign(Error(keeps?'Atlas did not answer. Check the connection and try again. The same request is sent, so it cannot count twice.':'Atlas did not answer'+(options.signal?.aborted?' within '+seconds+' seconds.':'.')),{lost:true})}
 // Settle the request before looking at the session, so a refresh cannot leave it behind.
 // Leave a newer request with the same key alone.
 const settled=r.ok || (r.status>=400 && r.status<500 && ![408,429].includes(r.status))
 if(body && settled && pendingWrites.get(key)===options.body)pendingWrites.delete(key)
 if(current!==session)throw Error('Session ended')
 if(r.ok)return data
 const why=typeof data.detail==='string'?data.detail:data.detail?.[0]?.msg?'Not accepted. '+String(data.detail[0].loc?.at(-1)??'').replaceAll('_',' ')+': '+data.detail[0].msg:'Request rejected'
 // Access that was withdrawn must not leave private records on the screen. A 403 comes while all work is stopped and passes, so the check only says so.
 if(overview&&r.status===401)leave('This sign-in is no longer accepted. Everything it showed was removed. Sign in again.')
 throw Object.assign(Error(why),{refused:true,status:r.status})
}
// What went wrong stands beside the button too, because the usual line at the top is out of view in a long form.
// A form that has just said it itself is left alone. Only one of the places is read out.
function sayWrong(n,text){
 const own=[...n.parentElement?.children||[]].find(x=>x!==n&&x.textContent===text)
 if(own?.closest('[role=status],[aria-live]')){const seen=el('span',text);seen.setAttribute('aria-hidden','true');wm.replaceChildren(seen)}else wm.textContent=text
 if(own||!n.isConnected)return
 const p=n.wrong=el('p',text);p.className='wrong';p.section=n.section;p.hidden=!!n.hidden;n.after(p);p.scrollIntoView({block:'nearest'})
}
function action(text,work){
 const n=el('button',text);n.className='primary';n.style.margin='4px 8px 4px 0'
 n.onclick=async()=>{
  const current=session,held=document.activeElement===n;n.disabled=true;n.wrong?.remove();let done=false
  try{await work();if(current!==session)return;done=true;await refresh();if(current===session)wm.textContent='Updated'}
  catch(e){if(current===session){const said=done?'That went through. Only the page could not be refreshed. '+e.message:e.message;sayWrong(n,said);if(done||e.lost||e.status===409){failed=said;drawOld(true)}}}
  finally{n.disabled=false;if(held&&current===session){const shut=n.closest('details:not([open])'),to=shut?shut.querySelector('summary'):n;if(to.isConnected&&to.offsetParent&&(!document.activeElement||document.activeElement===document.body))to.focus({preventScroll:true});refocus(text,n.key)}}
 }
 return n
}
// A refresh rebuilds the buttons. Put keyboard focus back on the same one, or on the current section.
// A button with a key belongs to one request, task or feature. The same words on another one's button are not it, and a second Enter there would decide that too.
function refocus(text,key){
 if(document.activeElement&&document.activeElement!==document.body)return
 const all=[...document.querySelectorAll('#ws-content button,#ws-content summary,#controls button')].filter(b=>b.textContent===text&&(key===undefined||b.key===key)&&!b.closest('[hidden]'))
 if(all[0])all[0].focus({preventScroll:true});else focusTab()
}
