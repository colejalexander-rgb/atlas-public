// The bank connection (FIN-06). Atlas does the asking outside; this card says what it last got.
// The card is made once for a sign-in and only its words change, so the keyboard and a half typed token stay where they are.
const bankBox=el('div',''),bank={data:null,ui:null,asked:0,timer:0,later:0,busy:false,armed:false,lost:'',said:''}
bankBox.id='bank';bankBox.hidden=true
const bankWhen=t=>{const d=new Date(t),day=localDay(t),time=d.toLocaleTimeString('en-US',{hour:'numeric',minute:'2-digit'}),n=daysOld(day);return n===0?time+' today':n===1?time+' yesterday':time+' on '+dayText(day)}
function makeBank(){
 const box=el('div',''),title=el('h3','Bank connection'),now=el('p',''),age=el('p',''),old=el('p',''),did=el('p',''),left=el('div',''),warnings=el('ul',''),tries=el('details',''),form=el('form',''),steps=el('ol',''),first=el('li',''),link=el('a','Open SimpleFIN Bridge')
 const label=el('label','Setup token'),token=el('input',''),go=el('button','Connect'),buttons=el('div',''),sync=el('button','Sync now'),off=el('button','Disconnect'),note=el('p',''),said=el('p','')
 box.className='host';title.tabIndex=-1;now.role='status';said.role='status';old.style.color='var(--warn)';old.style.fontWeight='600';box.style.overflowWrap='anywhere'
 link.href='https://bridge.simplefin.org';link.target='_blank';link.rel='noopener noreferrer';link.style.cssText='display:inline-flex;align-items:center;min-height:44px'
 first.append(link,' and sign in.');steps.append(first,el('li','Add your banks there.'),el('li','Make a setup token for a new app, copy it and paste it here. It works once.'))
 // Marked as a one-time code, so that no browser offers to save it or fill it in.
 token.type='password';token.autocomplete='one-time-code';token.spellcheck=false;token.autocapitalize='off';token.className='field';token.style.minHeight='44px';label.append(token)
 go.type='submit';go.className=sync.className='primary';sync.type=off.type='button';buttons.style.cssText='display:flex;flex-wrap:wrap;gap:8px;margin-top:8px'
 form.className='settings';form.noValidate=true;form.append(steps,label,go);form.onsubmit=e=>{e.preventDefault();connectBank()}
 sync.onclick=()=>{if(sync.ariaDisabled!=='true')sendBank('sync',{})}
 off.onclick=()=>{if(bank.busy)return;if(bank.armed){bank.armed=false;sendBank('disconnect',{})}else{bank.armed=true;drawBank()}}
 off.onblur=()=>{if(bank.armed){bank.armed=false;drawBank()}}
 buttons.append(sync,off);box.append(title,now,old,age,did,left,warnings,tries,form,buttons,note,said);bankBox.replaceChildren(box)
 return {title,now,age,old,did,left,warnings,tries,form,token,go,buttons,sync,off,note,said}
}
function drawBank(){
 const d=bank.data,u=bank.ui;if(!d||!u)return
 const put=(n,t)=>{if(n.textContent!==t)n.textContent=t;n.hidden=!t},held=document.activeElement
 const failed=d.connected&&!d.running&&d.last_try&&!d.last_try.ok,from=d.last_good?'Bank data from '+bankWhen(d.last_good):'No bank data yet',s=d.summary,wait=Date.parse(d.sync_from)-Date.now()
 put(u.now,!d.connected?'Atlas reads your accounts through SimpleFIN Bridge. It cannot move money.':d.running?'Getting your bank data…':failed?'The last sync did not work. '+flat(d.last_try.why):from)
 put(u.old,d.connected&&d.last_good&&Date.now()-Date.parse(d.last_good)>864e5?'Out of date: the last good sync is more than 24 hours old.':'')
 put(u.age,d.connected&&(d.running||failed)?from+(d.last_good?'':'.'):'')
 put(u.did,d.connected&&s&&!d.running&&!failed?'Last sync: '+[many(s.accounts,'account'),s.added+' new',s.changed+' changed',s.removed+' removed',s.missing&&many(s.missing,'account')+' missing',s.unsupported&&s.unsupported+' not supported'].filter(Boolean).join(', ')+'.':'')
 const warn=d.connected&&s?.warnings||[];u.warnings.replaceChildren(...warn.map(t=>el('li','Warning: '+flat(t))));u.warnings.hidden=!warn.length
 // What a sync did not add, one list for each account. Made again only when it differs, so that an open one stays open.
 const left=d.connected&&s?.left||[],lists=JSON.stringify(left)
 if(u.lists!==lists){u.lists=lists;u.left.replaceChildren(...left.map(x=>{const box=el('details',''),rows=el('ul','');rows.append(...x.rows.map(r=>el('li',r)));box.append(el('summary',flat(x.say)),rows);return box}))}
 // The last syncs, once one of them failed. Made again only when they differ, so that an open list stays open.
 const tries=d.connected&&(d.tries||[]).some(t=>!t.ok)?d.tries:[],tried=JSON.stringify([tries,today()])
 if(u.tried!==tried){u.tried=tried;const rows=el('ul','');rows.append(...tries.map(t=>el('li',bankWhen(t.at)+': '+(t.ok?'worked':flat(t.why))+', after '+many(t.took,'second'))));u.tries.replaceChildren(...(tries.length?[el('summary',tries.length===1?'The last sync':'The last '+tries.length+' syncs'),rows]:[]))}
 u.tries.hidden=!tries.length
 u.form.hidden=d.connected;u.buttons.hidden=!d.connected;u.go.ariaDisabled=String(bank.busy);u.token.readOnly=bank.busy
 u.sync.textContent=failed?'Try again':'Sync now';u.sync.ariaDisabled=String(bank.busy||d.running||wait>0)
 u.off.textContent=bank.armed?'Press again to disconnect':'Disconnect'
 put(u.note,!d.connected?'':bank.armed?'Atlas forgets the bank access. Your records stay.':!d.running&&wait>0?'Sync can be used again at '+new Date(d.sync_from).toLocaleTimeString('en-US',{hour:'numeric',minute:'2-digit'})+'.':'')
 put(u.said,bank.lost||bank.said)
 clearTimeout(bank.later);if(wait>0&&wait<864e5)bank.later=setTimeout(drawBank,wait+500)
 drawBankLine()
 // A button that went away hands the keyboard to the one that took its place.
 if(held&&(d.connected?held===u.token||held===u.go:held===u.sync||held===u.off))(d.connected?u.sync:u.token).focus({preventScroll:true})
}
// On the overview: how old the bank data is, the sync, and the way to the connection. Only its words change.
function drawBankLine(){
 const d=bank.data,u=bank.ui;bankLine.hidden=fin.view!=='Overview'||!d||!u;if(bankLine.hidden)return
 if(!bankLine.children.length){const said=el('p',''),sync=el('button',''),open=el('button','');said.role='status';sync.type=open.type='button';sync.onclick=()=>{if(sync.ariaDisabled!=='true')sendBank('sync',{})};open.onclick=()=>{goFin('Settings');u.title.focus({preventScroll:true})};bankLine.append(said,sync,open)}
 const [said,sync,open]=bankLine.children,put=(n,t)=>{if(n.textContent!==t)n.textContent=t}
 put(said,[d.connected?u.now.textContent:'Atlas is not connected to your bank.',u.old.textContent,(d.summary?.warnings||[]).length&&d.connected?many(d.summary.warnings.length,'warning')+' under Bank connection.':'',bank.lost||bank.said].filter(Boolean).join(' '))
 said.className=d.connected&&(u.old.textContent||bank.lost||bank.said||d.last_try&&!d.last_try.ok&&!d.running)?'late':'';sync.hidden=!d.connected;put(sync,u.sync.textContent);sync.ariaDisabled=u.sync.ariaDisabled;put(open,d.connected?'Bank connection':'Connect your bank')
}
function takeBank(d){
 // An answer without this is not the bank's status, and the page stays as it was without the card.
 if(typeof d?.connected!=='boolean')return
 const before=bank.data;bank.data=d;bank.lost='';bank.ui??=makeBank();bankBox.hidden=false
 clearTimeout(bank.timer);if(d.running&&fin.shown)bank.timer=setTimeout(pollBank,2000)
 drawBank();finCopy()
 // A sync that ended since the last look may have brought records.
 if(before&&!d.running&&(before.running||before.last_good!==d.last_good)){fin.keep=true;loadFin()}
}
async function loadBank(){
 const current=session,mine=++bank.asked,old=()=>current!==session||mine!==bank.asked
 clearTimeout(bank.timer)
 try{const d=await api('bank',undefined,false,10);if(!old())takeBank(d)}
 catch(e){if(old()||!bank.data)return;bank.lost='The bank connection could not be read again. '+e.message;drawBank();if(bank.data.running&&fin.shown)bank.timer=setTimeout(pollBank,2000)}
}
// Nothing is asked while the card is out of sight.
function pollBank(){if(!fin.shown)return;if(!bankBox.offsetParent&&!bankLine.offsetParent){bank.timer=setTimeout(pollBank,2000);return}loadBank()}
async function sendBank(what,body){
 const current=session,key='bank/'+what+' '+JSON.stringify(body)
 bank.busy=true;bank.asked++;clearTimeout(bank.timer);bank.said=what==='connect'?'Connecting…':'';bank.lost='';drawBank()
 try{const d=await api('bank/'+what,body,true);if(current!==session)return;bank.asked++;bank.busy=false;bank.said=what==='disconnect'?'Disconnected. Your records stay.':'';takeBank(d)}
 catch(e){
  if(current!==session)return
  bank.busy=false
  bank.said=what==='connect'&&e.lost?'Atlas did not answer. A setup token works once: if this does not show as connected, make a new one.':body.token?e.message.split(body.token).join('the token'):e.message
  drawBank();loadBank()
 }
 // A token is not kept for a second try.
 finally{if(what==='connect')pendingWrites.delete(key)}
}
function connectBank(){
 const u=bank.ui,token=u.token.value.trim();if(bank.busy)return
 if(!token){bank.said='Paste the setup token first.';drawBank();u.token.focus();return}
 u.token.value=''
 sendBank('connect',{token,zone:Intl.DateTimeFormat().resolvedOptions().timeZone})
}
function forgetBank(){
 bank.asked++;clearTimeout(bank.timer);clearTimeout(bank.later);if(bank.ui)bank.ui.token.value=''
 bankBox.replaceChildren();bankLine.replaceChildren();bankBox.hidden=bankLine.hidden=true;Object.assign(bank,{data:null,ui:null,busy:false,armed:false,lost:'',said:''})
}
