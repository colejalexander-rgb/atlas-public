const assert=require('node:assert/strict'),vm=require('node:vm')
const {html,libraries,code}=require('./page_parts.cjs')
for(const match of html.matchAll(/<script>([\s\S]*?)<\/script>/g)) new vm.Script(match[1])
assert.doesNotMatch(html,/\son[a-z]+=/i,'Inline handlers would need a weaker content policy')
function node(){return {style:{},children:[],focus(){},setAttribute(k,v){this[k]=v},append(...items){this.children.push(...items)},replaceChildren(...items){this.children=items}}}
const nodes={}, $=id=>nodes[id]??=node()
const data={overview:{identity:{name:'owner',scopes:['read','task','memory','home','worker','owner']},usage:[{provider:'script',passed:1,attempts:1}],tasks:[],attempts:[],accepted:0,device:{state:'unknown'},memory:[]},
 'whats-new/look':{entries:[]},
 samples:{shifts:4,replay_added:0,bank_entries:0,totals:{spendableCents:9271,preTaxCents:13037,reserveCents:3766},job:{outcome:'passed',evidence:'test'}}}
const asked=[]
let tick
const limits=[]   // Each time limit set on a request. fire() stands in for the seconds passing.
const timeLimit={timeout(ms){const s={ms,aborted:false,stop(){},fire(){s.aborted=true;s.stop()}};limits.push(s);return s}}
const ctx={$,menu(){},chosen:'',themeOfSystem(){},theme(){},AbortSignal:timeLimit,setTimeout,clearTimeout,setInterval:f=>{tick=f},document:{createElement:node,createElementNS:node,addEventListener(){},body:{classList:{toggle(){}}}},fetch:async path=>{asked.push(path);return {ok:true,json:()=>data[path.slice(4)]||{}}}}
vm.runInNewContext(libraries.join('\n')+'\n'+code,ctx)
async function test(){
 // With Gaming on by hand, the automatic hold must not say that heavy jobs may start.
 const allClear=JSON.stringify(ctx.modeView({mode:'gaming',held:[],draining:[],not_free:[]},{leases:[]},false,{enabled:true,holds:null,seen:'clear',returns_epoch:null,sensors:[{name:'desk',seen:'clear',last_report_epoch:1798459200,signed_out:false}]}))
 assert.match(allClear,/No game is running/); assert.match(allClear,/desk last reported/); assert.doesNotMatch(allClear,/may start\./)
 $('#token').value='sample'
 await $('#connect').onclick()
 const panel=$('#ws-content')
 assert.match(JSON.stringify(panel),/Input unknown/)
 await (function all(n){return [n,...(n.children||[]).flatMap(all)]})(panel).find(n=>n.textContent==='Check sample workflows').onclick()
 assert.match(JSON.stringify(panel),/92.71 spendable/)
 assert.match(JSON.stringify(panel),/Job Search · passed/)
 assert.ok(asked.includes('/v1/workers/status'))
 // An open page rechecks status. A failed check replaces the last all-clear.
 const statusText=()=>JSON.stringify([$('#status'),$('#hosts')])
 assert.match(statusText(),/Status unknown/)
 data.overview.alerts={delivery:'page',open:[],planned:[{source:'h',until:'2026-12-28T12:00:00Z'}],notices:[{at:'2026-12-28T04:00:00Z',kind:'problem',lines:['h: web is stopped']}]}
 data.overview.status={overall:'ok',alerts:[],sources:[{id:'h',feed:'healthy',condition:'up',services:[],backup:{status:'healthy',age_hours:5}}]}
 await tick()
 assert.match(statusText(),/All reporting and healthy/)
 assert.match(statusText(),/unknown/,'A missing metric must read unknown')
 assert.doesNotMatch(statusText(),/undefined|NaN|null%/)
 // The all-clear covers the desktop too. Whatever its card shows as unknown is named in the banner.
 const banner=()=>JSON.stringify($('#status')),bare=data.overview.device
 const desktop=(state,network,plug,fitted)=>({state,stale:false,power:{active:null,history:[],refused:{},signals:{network:{value:network},plug:{value:plug,fitted}}}})
 for(const [device,names] of [[desktop('unknown','unknown','unknown',false),'Windows, network'],[desktop('running','unknown','unknown',false),'network'],
  [desktop('unknown','up','on',true),'Windows'],[desktop('running','up','unknown',true),'smart plug']]){
  data.overview.device=device
  await tick()
  assert.match(banner(),/Status unknown/)
  assert.doesNotMatch(banner(),/healthy/)
  assert.ok(banner().includes('No current desktop reading for '+names+'"'),names)
 }
 data.overview.device=desktop('running','up','unknown',false)
 await tick()
 assert.match(banner(),/All reporting and healthy/,'A plug that was never fitted is not missing')
 assert.doesNotMatch(banner(),/No current desktop reading/)
 // A confirmed problem keeps its headline, and the unknown is still named.
 const fine=data.overview.status
 data.overview.status={...fine,overall:'attention',alerts:[{level:'problem',text:'h is down'}]}
 data.overview.device=desktop('unknown','up','on',true)
 await tick()
 assert.match(banner(),/Needs attention.*h is down.*No current desktop reading for Windows/)
 // A frozen desktop or a network read as down is a confirmed problem, whatever the hosts say.
 for(const status of [fine,{overall:'unknown',alerts:[],sources:[]}])for(const [device,text] of [[desktop('frozen','up','on',true),/Desktop Windows is frozen/],[desktop('running','down','on',true),/Desktop network is down/]]){
  data.overview.status=status;data.overview.device=device
  await tick()
  assert.match(banner(),/Needs attention/)
  assert.match(banner(),text)
  assert.doesNotMatch(banner(),/healthy|Status unknown/)
 }
 data.overview.status=fine
 data.overview.device=desktop('frozen','down','unknown',true)
 await tick()
 assert.match(banner(),/Needs attention.*frozen.*network is down.*No current desktop reading for smart plug/)
 for(const state of ['off','asleep','starting','stopping']){
  data.overview.device=desktop(state,'up','on',true)
  await tick()
  assert.match(banner(),/All reporting and healthy/,state)
 }
 data.overview.device=bare
 await tick()
 // The sections: only the chosen one shows, and signing out leaves nothing behind.
 const press=t=>$('#tabs').children.find(n=>n.textContent===t).onclick()
 for(const t of ['Work','Usage','Status']){
  press(t)
  assert.ok(panel.children.length&&panel.children.every(n=>n.section&&n.hidden===(n.section!==t)),t)
  assert.equal($('#hosts').hidden,t!=='Status')
 }
 const online=ctx.fetch
 ctx.fetch=async()=>{throw Error('offline')}
 await tick()
 assert.match(statusText(),/nothing here is current/)
 assert.doesNotMatch(statusText(),/healthy/)
 // Refused is not the same as unreachable, and every live box says which it was.
 const liveText=()=>[statusText(),...panel.children.filter(n=>/Radio scanner|Home DNS/.test(JSON.stringify(n.children))).map(n=>JSON.stringify(n))]
 assert.equal(liveText().length,3)
 for(const t of liveText())assert.match(t,/cannot be reached, so nothing here is current/)
 ctx.fetch=async()=>({ok:false,status:503,json:()=>({detail:'Atlas is busy'})})
 await tick()
 for(const t of liveText()){assert.match(t,/refused to update this page, so nothing here is current\. Atlas is busy/);assert.doesNotMatch(t,/cannot be reached/)}
 // A connection that hangs is given up after ten seconds.
 ctx.fetch=online
 await tick()
 assert.match(statusText(),/All reporting and healthy/)
 limits.length=0
 const hang=(p,o)=>new Promise((_,no)=>{if(o.signal)o.signal.stop=()=>no(Error('aborted'))})
 ctx.fetch=hang
 const slow=tick()
 assert.deepEqual(limits.map(l=>l.ms),[10000])
 limits[0].fire()
 await slow
 for(const t of liveText()){assert.match(t,/did not answer within 10 seconds/);assert.doesNotMatch(t,/healthy/)}
 // The limit also covers an answer that starts and never finishes.
 ctx.fetch=async(p,o)=>({ok:true,status:200,json:()=>hang(p,o)})
 const half=tick()
 await new Promise(setImmediate)
 limits.at(-1).fire()
 await half
 assert.match(statusText(),/did not answer within 10 seconds/)
 // A check that gives up late must not replace what a newer check showed.
 ctx.fetch=hang
 const old=tick(),oldLimit=limits.at(-1)
 ctx.fetch=online
 await tick()
 oldLimit.fire()
 await old
 assert.match(statusText(),/All reporting and healthy/)
 // Nor what a full refresh showed, as after a button press.
 ctx.fetch=hang
 const earlier=tick(),earlierLimit=limits.at(-1)
 ctx.fetch=online
 await vm.runInNewContext('refresh()',ctx)
 earlierLimit.fire()
 await earlier
 assert.match(statusText(),/All reporting and healthy/)
 ctx.fetch=online
 await $('#connect').onclick()
 assert.match(JSON.stringify(panel),/h: web is stopped/)
 assert.match(JSON.stringify(panel),/Nothing is sent/)
 assert.match(JSON.stringify(panel),/End planned shutdown of h/)
 // The stop switch must act on every tap, and only the owner sees it.
 const stops=[]
 const controls=()=>$('#controls').children||[]
 data.overview.controls={stopped:false,revision:1}
 await $('#connect').onclick()
 ctx.fetch=async(p,o)=>{if(p!=='/v1/controls/stop')return online(p,o);stops.push(JSON.parse(o.body).request_id);if(stops.length===1)throw Error('Lost');return {ok:true,json:()=>({})}}
 ctx.crypto=require('node:crypto')
 for(let i=0;i<2;i++)await controls().find(n=>n.textContent==='Stop all work').onclick()
 ctx.fetch=online
 assert.equal(stops.length,2)
 assert.notEqual(stops[0],stops[1],'Stop replayed an old request')
 const everyone=data.overview.identity
 data.overview.identity={name:'phone',scopes:['read','task']}
 await $('#connect').onclick()
 assert.ok(!controls().some(n=>/Stop|Resume|Approve/.test(n.textContent)))
 data.overview.identity=everyone
 await $('#connect').onclick()
 // An identity without the worker scope must not ask for worker status on every refresh.
 const owner=data.overview.identity
 data.overview.identity={name:'phone',scopes:['read','task']}
 asked.length=0
 await $('#connect').onclick()
 assert.deepEqual(asked,['/v1/overview','/v1/services'])      // Status is open, and its services are a read
 // Each identity is offered only what it can use.
 const below=n=>typeof n==='string'?[]:[n.textContent,...(n.children||[]).flatMap(below)],labels=()=>panel.children.flatMap(below)
 const home=['Turn the light on','Start the desktop'], ownerOnly=['No Windows reading','Windows is off','Windows is running','Restart the desktop','Shut down the desktop','Recover expired or revoked lease','View recent events (owner)','View denied requests (owner)','Accept reviewed result','List identities']
 data.overview.tasks=[{id:'t',title:'x',revision:3,status:'review'},{id:'u',title:'x',revision:1,status:'ready'}]
 data.overview.device=desktop('running','up','on',true)
 const offered=async scopes=>{data.overview.identity={name:'x',scopes};await $('#connect').onclick();return labels()}
 let seen=await offered(['read','task'])
 for(const l of [...home,...ownerOnly])assert.ok(!seen.includes(l),l+' offered to read and task')
 assert.ok(seen.includes('Create sample task')&&seen.includes('Record sample pass'))
 seen=await offered(['read'])
 for(const l of ['Create sample task','Record sample pass','Turn the light on','Start the desktop'])assert.ok(!seen.includes(l),l+' offered to read')
 seen=await offered(['read','home'])
 for(const l of home)assert.ok(seen.includes(l),l+' missing for home')
 for(const l of ownerOnly)assert.ok(!seen.includes(l),l+' offered to home')
 seen=await offered(owner.scopes)
 // Who can sign in is under Settings, which is drawn when it is opened (FRAME-01).
 $('#tabs').children.find(n=>n.textContent==='Settings').onclick();seen=labels()
 for(const l of [...home,...ownerOnly])assert.ok(seen.includes(l),l+' missing for owner')
 // A blocked action has its reason in place of the button. While all work is stopped nothing in Home is offered.
 data.overview.device.power.refused={start:'The desktop already answers'}
 seen=await offered(owner.scopes)
 assert.ok(!seen.includes('Start the desktop')&&seen.includes('The desktop already answers.')&&seen.includes('Restart the desktop'))
 data.overview.controls={stopped:true,revision:2}
 seen=await offered(owner.scopes)
 assert.ok(!seen.some(l=>/ the desktop$|^Turn the light|^Windows is|^Emergency off/.test(l)),'Home is offered while stopped')
 data.overview.controls={stopped:false,revision:3}
 const task=(o)=>({id:'t',title:'x',revision:1,status:'failed',attempts:1,max_attempts:5,max_seconds:600,blocked_by:[],...o})
 for(const [t,shown,hidden] of [[task({}),['Record sample pass','Cancel task'],['Allow one more attempt']],[task({blocked_by:['a']}),['Cancel task'],['Record sample pass']],
   [task({attempts:5}),['Allow one more attempt'],['Record sample pass']],[task({status:'cancelled'}),[],['Record sample pass','Cancel task']]]){
  data.overview.tasks=[t]
  seen=await offered(owner.scopes)
  for(const l of shown)assert.ok(seen.includes(l),l)
  for(const l of hidden)assert.ok(!seen.includes(l),l)
 }
 // While work is stopped, no task button that the server would refuse is offered. Accepting still works.
 data.overview.tasks=[task({status:'ready'}),task({id:'r',status:'review'})];data.overview.controls={stopped:true,revision:2,at:null}
 seen=await offered(owner.scopes)
 for(const l of ['Create sample task','Record sample pass','Cancel task'])assert.ok(!seen.includes(l),l+' offered while stopped')
 assert.ok(seen.includes('Accept reviewed result')&&seen.includes('Task buttons are hidden while all work is stopped.'))
 delete data.overview.controls
 // "The last one" is the newest task still going, and one of a thing is not called several.
 data.overview.tasks=[task({id:'old',status:'ready'}),task({id:'new',status:'ready'}),task({id:'gone',status:'cancelled'})]
 data.overview.accepted=1
 seen=await offered(owner.scopes)
 assert.ok(seen.includes('1 accepted task · '+data.overview.attempts.length+(data.overview.attempts.length===1?' simulated attempt':' simulated attempts')+' · $0 paid provider spend'),seen.join('|'))
 const many=vm.runInNewContext('many',ctx)
 assert.deepEqual([many(0,'attempt'),many(1,'attempt'),many(2,'attempt'),many(1,'retry','retries'),many(2,'retry','retries')],['0 attempts','1 attempt','2 attempts','1 retry','2 retries'])
 let posted
 const quiet=ctx.fetch
 ctx.crypto=require('node:crypto')
 ctx.fetch=async(path,opts)=>{if(opts.method==='POST'){posted=JSON.parse(opts.body);return {ok:true,json:()=>({name:'phone-2',token:'made-up-credential',scopes:['read']})}}return quiet(path,opts)}
 await panel.children.find(n=>n.textContent==='Create task that waits for the last one').onclick()
 assert.deepEqual(posted.needs,['new'])
 // A limited sign-in shows its credential once, and leaving removes it.
 const [form2,shown]=vm.runInNewContext('signInForm()',ctx),all=n=>[n,...(n.children||[]).flatMap(c=>typeof c==='object'?all(c):[])]
 const go=all(form2).find(n=>n.textContent==='Create sign-in'),name=all(form2).find(n=>n.type==='text'),ticks=all(form2).filter(n=>n.type==='checkbox')
 posted=null;await go.onclick()
 assert.equal(posted,null)
 assert.match(shown.children[0].textContent,/Give it a name/)
 name.value=' phone-2 ';ticks[0].checked=true
 await go.onclick()
 assert.deepEqual([posted.name,posted.scopes],['phone-2',['read']])
 assert.ok(all(shown).some(n=>n.textContent==='made-up-credential'))
 $('#disconnect').onclick()
 assert.equal(shown.children.length,0)
 ctx.fetch=quiet
 data.overview.tasks=[]
 data.overview.accepted=0
 data.overview.identity=owner
 await $('#connect').onclick()
 // GIG-03: the offer check reads what is typed on the page and asks Atlas, which knows the saved goal and costs.
 vm.runInNewContext(require('node:fs').readFileSync('../apps/gigcheck/core.js','utf8'),ctx)
 const deep=n=>typeof n==='string'?[]:[n,...(n.children||[]).flatMap(deep)]
 const offer=vm.runInNewContext('offerForm()',ctx),[form,answer]=offer.children,inputs=deep(form).filter(n=>n.className==='field')
 assert.deepEqual(inputs.map(n=>n.said),['Pay offered','Miles to drop off','Miles back','Total minutes with waiting','Tolls','Bonus','Trips done','Trips needed','Chance if taken','Chance if skipped'])
 const sent=[],plain=ctx.fetch
 let reply={miles100:1280,cost_cents:573,net_cents:677,budget:16,hourly_cents:1069,minimum_cents:2157,meets:false}
 ctx.fetch=async(path,opts)=>{sent.push([path,JSON.parse(opts.body)]);return {ok:true,json:()=>reply}}
 ;['12.50','6.4','6.4','38','1.25'].forEach((v,i)=>inputs[i].value=v)
 await form.onsubmit()
 const {request_id,...body}=sent[0][1]
 assert.deepEqual([sent[0][0],body],['/v1/gig/offer',{pay_cents:1250,miles100:640,back100:640,minutes:38,tolls_cents:125}])
 assert.match(deep(answer).map(n=>n.textContent).join(' '),/Below your goal 16 minutes .*\$6\.77.*\$10\.69.*\$21\.57/)
 inputs[4].value='';inputs[3].value='';inputs[2].value='';await form.onsubmit()
 assert.deepEqual([sent[1][1].back100,sent[1][1].minutes,sent[1][1].tolls_cents],[null,null,0],'What is left empty is not sent as zero miles or minutes')
 // What cannot be read is named and never sent.
 for(const [i,bad,want] of [[0,'0','Pay offered: enter a number above zero'],[0,'1.234','Pay offered'],[1,'','Miles to drop off'],[0,'500.01','Pay offered: enter a number above zero, with at most two decimals, up to 500.'],[3,'1.5','Total minutes with waiting: enter a whole number above zero']]){
  const kept=inputs[i].value;inputs[i].value=bad;await form.onsubmit();inputs[i].value=kept
  assert.ok(form.children.at(-1).textContent.startsWith(want),form.children.at(-1).textContent)
 }
 assert.equal(sent.length,2)
 ctx.fetch=plain
 const before=asked.length
 burbleChecks()
 fuelChecks()
 finPlanChecks()
 // GIG-01: the forecast comparison also runs on the page alone.
 const shift=vm.runInNewContext('forecastForm()',ctx),labels6=shift.children.find(n=>n.className==='fields').children,typed=labels6.map(n=>n.children[0])
 assert.deepEqual(labels6.map(n=>n.textContent),['Forecast pay, $','Forecast miles','Forecast minutes','Actual pay, $','Actual miles','Actual minutes'])
 assert.ok(typed.every(n=>n.type==='number'&&n.inputMode==='decimal'&&n.className==='field'))
 const compared=(...values)=>{values.forEach((v,i)=>typed[i].value=v);shift.children.find(n=>n.textContent==='Compare').onclick();return shift.children.at(-1).textContent}
 const planned=['30.50','28','60'],done=['28','34.5','75']
 assert.equal(compared(...planned,...done),'Pay: $2.50 less than forecast ($28.00 against $30.50). Miles: 6.5 more than forecast (34.5 against 28). Minutes: 15 more than forecast (75 against 60).')
 assert.equal(compared(...done,...planned),'Pay: $2.50 more than forecast ($30.50 against $28.00). Miles: 6.5 fewer than forecast (28 against 34.5). Minutes: 15 fewer than forecast (60 against 75).')
 assert.equal(compared(...planned,...planned),'Pay: same as forecast ($30.50 against $30.50). Miles: same as forecast (28 against 28). Minutes: same as forecast (60 against 60).')
 assert.match(compared('0','0','1','0','0','1'),/^Pay: same as forecast \(\$0\.00 against \$0\.00\)/)
 for(const [i,name] of ['Forecast pay','Forecast miles','Forecast minutes','Actual pay','Actual miles','Actual minutes'].entries()){
  const minutes=i%3===2,want=name+': enter '+(minutes?'a number above zero':'zero or a higher number')+', with at most two decimals.'
  for(const bad of ['',undefined,'-1','1.234','1e3',...(minutes?['0']:[])]){
   const values=[...planned,...done];values[i]=bad
   assert.equal(compared(...values),want)
  }
 }
 assert.equal(asked.length,before)
 const requests=[]
 ctx.crypto=require('node:crypto')
 const fetch=ctx.fetch
 ctx.fetch=async(path,opts)=>{
   if(path==='/v1/tasks'){
     assert.ok(!opts.signal,'A write must never be given up on a timer')
     requests.push(opts.body)
     if(requests.length===1)throw Error('Lost response')
   }
   return fetch(path,opts)
 }
 const create=panel.children.find(n=>n.textContent==='Create sample task')
 await create.onclick()
 await create.onclick()
 assert.equal(requests.length,2)
 assert.equal(requests[0],requests[1])
 assert.match(JSON.parse(requests[0]).id,/^job-/,'A real job must not be called a demo')
 // What a worker's change or log hides from the eye is written out for the reviewer. Line ends, tabs and other scripts stay as they are.
 const hidden='+ok\tb\r\n+if (admin\u202e\u2066) \u200b{}\rfine\ufeff\u{e0041}\u00ad\u2028\u001b[2K שלום é',shownAs='+ok\tb\r\n+if (admin⟨U+202E⟩⟨U+2066⟩) ⟨U+200B⟩{}⟨U+000D⟩fine⟨U+FEFF⟩⟨U+E0041⟩⟨U+00AD⟩⟨U+2028⟩⟨U+001B⟩[2K שלום é'
 ctx.fetch=async()=>({ok:true,json:()=>({diff:hidden,log:hidden,command:'run\u200d it',exit_code:0,commit:'a'.repeat(40),base:'b'.repeat(40)})})
 const attempt=ctx.resultView({task:'t',number:1,outcome:'passed',evidence:'fine\u202e'});await attempt.children[0].onclick();ctx.fetch=fetch
 const flatten=n=>[n,...(n.children||[]).flatMap(flatten)],texts=flatten(attempt).map(n=>n.textContent||'')
 assert.deepEqual(flatten(attempt).filter(n=>texts.length&&n.textContent===shownAs).length,2,JSON.stringify(texts))
 assert.ok(texts.some(t=>t.includes('run⟨U+200D⟩ it'))&&texts.some(t=>t==='fine⟨U+202E⟩')&&texts.some(t=>t.startsWith('Characters that cannot be seen')))
 assert.ok(!/[\u202e\u2066\u200b\ufeff\u200d]/.test(texts.join('')),'Something hidden reaches the page')
 // A refresh while a save is in flight: the answer still settles that request.
 const button=text=>panel.children.find(n=>n.textContent===text)
 async function refreshDuring(name,path,reply=()=>({ok:true,json:()=>({})})){
  const bodies=[]
  let release
  ctx.fetch=async(p,opts)=>{
   if(p!==path)return fetch(p,opts)
   bodies.push(opts.body)
   if(bodies.length===1)await new Promise(done=>release=done)
   return reply(bodies.length)
  }
  const saving=button(name).onclick()
  await $('#connect').onclick()
  release()
  await saving
  await button(name).onclick()
  ctx.fetch=fetch
  return bodies.map(b=>JSON.parse(b).request_id)
 }
 let ids=await refreshDuring('Create sample task','/v1/tasks')
 assert.equal(ids.length,2)
 assert.notEqual(ids[0],ids[1],'The next deliberate create reused a settled request')
 ids=await refreshDuring('Create sample task','/v1/tasks',n=>n===1?{ok:false,status:409,json:()=>({detail:'x'})}:{ok:true,json:()=>({})})
 assert.notEqual(ids[0],ids[1],'A refused request was kept')
 ids=await refreshDuring('Create sample task','/v1/tasks',n=>n===1?{ok:false,status:503,json:()=>({detail:'x'})}:{ok:true,json:()=>({})})
 assert.equal(ids[0],ids[1],'An unsettled request must be retried unchanged')
 // A sweep must act every time, even if an earlier answer was lost.
 const sweeps=[]
 ctx.fetch=async(p,opts)=>{
  if(p!=='/v1/workers/sweep')return fetch(p,opts)
  sweeps.push(JSON.parse(opts.body).request_id)
  if(sweeps.length===1)throw Error('Lost response')
  return {ok:true,json:()=>({reclaimed:true})}
 }
 await button('Recover expired or revoked lease').onclick()
 await button('Recover expired or revoked lease').onclick()
 ctx.fetch=fetch
 assert.notEqual(sweeps[0],sweeps[1],'Recover lease replayed an old answer')
 const pending=$('#connect').onclick()
 $('#disconnect').onclick()
 await pending
 assert.equal(panel.children.length,0)
 for(const id of ['#tabs','#hosts','#status','#controls'])assert.equal($(id).children.length,0,id)
 assert.equal($('#ws-message').textContent,'Disconnected')
}
test().catch(e=>{console.error(e);process.exitCode=1})

// LOC-01: a dated line, and separate denominators for share and retention.
const credits=vm.runInNewContext('codeView',ctx)
assert.equal(credits(null).length,0)
assert.equal(credits({revision:'old',trend:[10,8],rows:[]}).length,0,'An undated count from an earlier version is left out')
// Closed, it is one line with the figure, and nothing is drawn. The rest is read with it open.
const closed=JSON.stringify(credits({revision:'sample',at:172800,read:172800,trend:[[0,10],[172800,12]],days:[],rows:[]}))
assert.match(closed,/Lines of code.+12 lines/)
assert.doesNotMatch(closed,/Revision|Options|M46 /)
vm.runInContext('codePick.open=true',ctx)
const sampleCredits=JSON.stringify(credits({revision:'sample',at:172800,read:172800,trend:[[0,10],[86400,12],[172800,8]],days:[['1970-01-01',10],['1970-01-02',12],['1970-01-03',8]],rows:[['Example',10,2,4],['Unknown',4,4,4]]}))
assert.match(sampleCredits,/8 lines/)
assert.match(sampleCredits,/50.0%/)
assert.match(sampleCredits,/40.0% retained/)
assert.match(sampleCredits,/−4 that day/)
assert.match(sampleCredits,/when this copy of Atlas was built/)
assert.match(sampleCredits,/M46 /,'The line starts at the left edge of the plot')
assert.doesNotMatch(sampleCredits,/NaN|private archive|recorded on/)
const followed=(checked,built)=>JSON.stringify(credits({revision:'sample',at:172800,read:172800,checked,built,trend:[[0,10],[172800,12]],days:[],rows:[]}))
const now=Math.floor(Date.now()/1000)
assert.match(followed(now,'abc'),/Follows main on GitHub, last checked .+ This copy of Atlas runs revision abc\./)
assert.doesNotMatch(followed(now,null),/when this copy of Atlas was built|runs revision|has not been checked/)
assert.match(followed(now-3601,'abc'),/GitHub has not been checked since /)
const where=JSON.stringify(credits({revision:'sample',at:172800,read:172800,trend:[[0,10],[172800,12]],days:[],rows:[],areas:['Tests','Documentation','Finance','Burble'],split:[[4,7,6,0],[9,20,3,0]]}))
// The legend lists each area, the largest first. Documentation starts hidden, so the shares are of the code.
const row=name=>where.indexOf('"row'+name+'"')
assert.ok(row('Documentation')>0&&row('Documentation')<row('Tests')&&row('Tests')<row('Finance'),'The largest area comes first')
assert.match(where,/"20".{0,120}"hidden"/)
assert.match(where,/75\.0%/)
assert.match(where,/25\.0%/)
assert.match(where,/12 lines/)
assert.doesNotMatch(where,/Burble|NaN/)
assert.match(sampleCredits,/All code/,'A count without areas shows one line for all of it')
const recorded=JSON.stringify(credits(require('./loc-baseline.json')))
assert.match(recorded,/Initial imports/)
assert.match(recorded,/recorded on/)
assert.match(recorded,/private archive/)

const zoomed=(...given)=>JSON.parse(vm.runInContext('codePick.win=null;codePick.range="7 days";codeZoom('+given+');JSON.stringify([codePick.win,codePick.range,codePick.was])',ctx))
assert.deepEqual(zoomed(20000,30000,0,100000,3600),[[20000,30000],'','7 days'])
assert.deepEqual(zoomed(-5000,5000,0,100000,3600),[[0,10000],'','7 days'],'A stretch stays inside the history')
assert.deepEqual(zoomed(99000,99100,0,100000,3600),[[96400,100000],'','7 days'],'Never narrower than an hour')
assert.deepEqual(zoomed(-1,200000,0,100000,3600).slice(0,2),[null,'All'])
assert.equal(vm.runInContext('codeAtAlong([0,10,50],codeAlong([0,10,50],30))',ctx),30)
vm.runInContext('codePick.win=null;codePick.range="All"',ctx)

// AG5a. Reports never contribute to the typed or simulated ledger.
const preview=vm.runInNewContext('usagePreview',ctx)
const legacy={engine:'codex',inputTokens:100,cacheReadTokens:60,outputTokens:0,conversationId:'private'}
const report=JSON.stringify([legacy,{...legacy,freshInput:true}])
const lines=JSON.parse(report).map(x=>JSON.stringify(x)).join('\n')
assert.equal(JSON.stringify(preview(lines,true)),'[["codex",[2,140,120,null,0]]]')
const entry={period:'private',agent:'claude',inputTokens:7,cacheReadTokens:3,cacheCreationTokens:0,outputTokens:4}
const sessions=(...session)=>JSON.stringify({session})
assert.equal(JSON.stringify(preview(sessions(entry),false)),'[["claude",[1,7,3,0,4]]]')
assert.throws(()=>preview(sessions(entry,entry),false))
assert.throws(()=>preview(sessions({...entry,outputTokens:-2}),false))
assert.throws(()=>preview(lines+'\n{',true))
assert.throws(()=>preview('{"daily":[]}',false))
async function localReportCheck(){
 const widget=vm.runInNewContext('fileUsage()',ctx)
 const input=widget.children[2].children[0],result=widget.children[3]
 input.files=[{name:'sample.json',size:500,text:async()=>sessions(entry)}]
 await input.onchange()
 assert.match(JSON.stringify(result),/Cache reads 3/)
 assert.doesNotMatch(JSON.stringify(result),/private/)
 result.children.at(-1).onclick()
 assert.equal(result.children.length,0)
 input.files=[{name:'large.json',size:6*1024*1024,text:async()=>sessions(entry)}]
 await input.onchange()
 assert.match(JSON.stringify(result),/Cannot read/)
}
// FIN-04: what Apps > Finance says about bills, the budget and how long the cash lasts. Every record is made up, and so is the time.
function finPlanChecks(){
 for(const f of ['figures','plan'])vm.runInNewContext(require('node:fs').readFileSync('../apps/finance/'+f+'.js','utf8'),ctx)
 const owner=JSON.parse(require('node:fs').readFileSync('../apps/finance/owner.sample.json','utf8')),lender=owner.words.lenders[0]
 const row=(id,amount,description,date)=>[id,{id,accountId:'a',amount,date,description,counterparty:description,category:'uncategorized',status:'posted'}]
 const rows=['06','07','08','09','10','11','12'].flatMap(m=>[row('r'+m,'300.00','Paper room','2026-'+m+'-05'),...['01','09','16','23',m==='12'?'29':'30'].map(d=>row('s'+m+d,'1.00','Paper shop','2026-'+m+'-'+d))])
 rows.push(row('g','64.20',owner.words.categories.groceries[0],'2026-12-28'),row('d','23.50',owner.words.categories.dining[0],'2026-12-29'))
 const item=(id,name,amount,match,decision='keep')=>({id,name,amount,kind:'bill',everyMonths:1,dueDay:5,decision,match})
 const files=({extra=[],items=[item('c','Room',300,'paper room'),item('k','Club',100,'paper club','cancel')],budget={monthlySpendLimit:1000,categoryBudgets:{groceries:100,dining:10}}}={})=>({
  'finance-data':{accounts:{a:{id:'a',name:'Everyday',institution:'Example Bank',type:'depository',subtype:'checking',currency:'USD',ledger:'1000.00',available:'1000.00',balanceDate:'2026-12-30',source:'feed'}},transactions:Object.fromEntries([...rows,...extra]),lastSync:'2026-12-30T12:00:00.000Z'},
  'analysis-settings':{runway:{monthlyIncome:0,everydayMonthly:36.5,items},manualBills:[{id:'m',name:'Parcel box',amount:12.5,dueDay:31}]},'budget-settings':budget})
 const words=n=>typeof n==='string'?n:[n.textContent||'',...(n.children||[]).map(words)].filter(Boolean).join('\n')
 const draw=(records,settings=owner,day=[2026,11,30])=>{
  const Real=Date,at=new Real(...day,12).getTime();ctx.Date=class extends Real{constructor(...a){super(...(a.length?a:[at]))}static now(){return at}}
  try{vm.runInNewContext("fin.data={records:given.records,settings:given.settings,imported:''};drawFin()",Object.assign(ctx,{given:{records:records&&JSON.stringify(records),settings:settings&&JSON.stringify(settings)}}))}finally{ctx.Date=Real}
  const box=vm.runInNewContext('finBox',ctx),all=deep(box),cards={}
  for(const n of all)if(n.className==='host'&&n.children?.[0]?.textContent)cards[n.children[0].textContent]=words(n)
  return {text:words(box),cards}
 }
 const deep=n=>typeof n==='string'?[]:[n,...(n.children||[]).flatMap(deep)]
 const has=(text,...wants)=>{for(const w of wants)assert.ok(text.includes(w),'missing: '+w+'\n---\n'+text)}
 const worked=card=>card.split(/\nMonthly income and commitments|\nAdd a bill/)[0]   // below it is what the owner entered, to change it
 // A normal owner. 1,000.00 of cash, 400.00 a month with the club that is to be cancelled, and 1.20 a day.
 let {cards,text}=draw(files())
 assert.doesNotMatch(text,/undefined|NaN|\[object|null/)
 has(cards['How long the cash lasts'],'Mar 5, 2027 · 2.1 months','After planned cancellations\nMar 24, 2027 · 2.8 months','Bills and loans only\nApr 5, 2027 · 3.2 months','could make this wrong','Club was never seen in the records.','From records up to Dec 29, 2026 · 1 day old.','Starts from $1,000.00 of cash less cards')
 has(cards['Bills due'],'$312.50 due','All bills come to $','Parcel box\n$12.50\nDec 31, 2026 · in 1 day','Paper room\n$300.00\nJan 4, 2027 · in 5 days','From records up to')
 has(cards.Budget,'left this month','Free to spend this week','Categories with a limit','$13.50 over','$35.80 left')
 assert.ok(cards.Budget.indexOf('$13.50 over')<cards.Budget.indexOf('$35.80 left'),'the worst category comes first')
 assert.equal(cards['Missed payments'],undefined,'no card without a missed payment')
 const order=['Daily review','How long the cash lasts','Spending'].map(t=>Object.keys(cards).indexOf(t))
 assert.ok(order[0]>=0&&order[0]<order[1]&&order[1]<order[2],'the daily review leads, then the cash, then the history: '+order)
 // A missed payment is counted here and named once, under Needs attention.
 ;({cards,text}=draw(files({extra:['2026-09-20','2026-10-20','2026-11-20'].map((d,i)=>row('p'+i,'200.00',lender,d))})))
 has(cards['Missed payments'],'1 payment looks missed','listed under Needs attention');has(cards['Needs attention'],'payment seen since 2026-11-20')
 assert.equal(text.split('payment seen since').length,2,'a missed payment is listed twice')
 // The runway's own warnings stand with its doubts: a charge after cancelling, a loan not seen, and purchases a card's feed left out.
 const warn=files({items:[item('c','Room',300,'paper room'),{...item('x','Shop',1,'paper shop','cancelled'),cancelledOn:'2026-12-01'},{...item('l','Boat',40,'kite boat'),kind:'loan'}],extra:[row('b','40.00','Kite boat','2026-10-01'),row('q','30.00','Paper kite','2026-12-02')].map(([id,r])=>[id,id==='q'?{...r,accountId:'k'}:r])})
 warn['finance-data'].accounts.k={...warn['finance-data'].accounts.a,id:'k',name:'Gap card',type:'credit',subtype:'credit_card',institution:'Made-up Card ('+owner.plan.unlistedCards[0].replace(/\*/g,'')+')',ledger:'-500.00',available:'-500.00'}
 warn['finance-data'].cardBalanceSnapshots=[{accountId:'k',providerBalanceDate:'2026-10-31',rawBalance:'-200.00'}]
 ;({cards}=draw(warn))
 has(cards['How long the cash lasts'],'after you marked it cancelled on 2026-12-01','No Boat payment in your records since 2026-10-01','are in its balance, but the bank feed never listed the purchases')
 // What is missing says why, and what would make it known. The other figures stay.
 ;({cards}=draw(files({items:[],budget:{}})))
 has(cards['How long the cash lasts'],'Not known','Not known: No commitments are entered.','To know it: add or change it under Monthly income and commitments','Add a commitment');has(cards.Budget,'Not known: No monthly limit is set.','To know it: set it with Set the limits','Set the limits');has(cards['Bills due'],'due','Add a bill','All bills')
 assert.doesNotMatch(cards.Budget+worked(cards['How long the cash lasts']),/\$|No gaps/)   // a saved income of zero reads $0.00 in the list below
 ;({cards}=draw(files(),{...owner,plan:{billWords:[]}}))
 has(cards['How long the cash lasts'],'Not known: Atlas needs your answer to two questions on this card','Do any of your cards leave purchases out');assert.doesNotMatch(cards['How long the cash lasts'],/plan\.|ledger_settings/);has(cards.Budget,'left this month')
 ;({cards}=draw(files(),null))
 for(const title of ['How long the cash lasts','Bills due','Budget']){has(cards[title],'Not known','private settings that Atlas sorts your transactions with are missing');assert.doesNotMatch(worked(cards[title]),/\$/)}
 // Old records never look current, and a month they do not reach has no budget left to show.
 const paid=files({extra:['2026-09-20','2026-10-20','2026-11-20'].map((d,i)=>row('p'+i,'200.00',lender,d))})
 ;({cards}=draw(paid,owner,[2027,0,5]))   // 7 days after the newest row
 has(cards['How long the cash lasts'],'months','7 days old','could make this wrong');has(cards['Bills due'],'due','7 days old');has(cards['Missed payments'],'1 payment looks missed')
 for(const [day,age] of [[[2027,0,6],'8 days old'],[[2027,1,27],'60 days old']]){
  ;({cards}=draw(paid,owner,day))
  for(const title of ['How long the cash lasts','Bills due',...(day[1]?[]:['Missed payments'])]){has(cards[title],'Not known','Not known: The records end on Dec 29, 2026.','To know it: bring newer finance records into Atlas',age);assert.doesNotMatch(worked(cards[title]),/\$|months|None found|looks missed|ledger_import/)}   // by February the arithmetic no longer counts one as missed
 }
 ;({cards}=draw(files(),owner,[2027,0,20]))
 has(cards.Budget,'Not known: The records end before January 2027.','bring newer finance records','22 days old');assert.doesNotMatch(cards.Budget,/\$/)
 assert.equal(cards['Missed payments'],undefined)
 // Without records there is nothing to work out.
 ;({cards,text}=draw(null));has(text,'No finance records are in Atlas yet');assert.deepEqual(Object.keys(cards),[])
 vm.runInNewContext('forgetFin()',ctx)
}
// FUEL-10: an old reading still knows the reset, but not whether the week lasts until then.
function fuelChecks(){
 const g={provider:'claude',enabled:true,may_start:false,why:'The last allowance reading is more than an hour old',kept_pct:null,usable_pct:null,job_counts_as_pct:5,job_pct:null,owner_pct_per_day:3,pace_pct_per_day:3,left_at_reset_pct:null,runs_out_at_epoch:null,opens_at_epoch:null,resets_at_epoch:2e9}
 const said=more=>{const c={figures:node(),more:{body:node()}};vm.runInNewContext('fuelFigures(c,given,{allowance_left_pct:70},{identity:{scopes:[]}})',Object.assign(ctx,{c,given:{...g,...more}}));return c.figures.children.map(x=>x.textContent).join('|')}
 const reset='Resets '+vm.runInNewContext('soon(2e9)',ctx)+'. '
 assert.ok(said().includes(reset+'A new reading is needed to say if it lasts.'),said());assert.ok(said({kept_pct:40,usable_pct:20}).includes(reset+'Lasts until the reset at this week\'s pace.'))
}
// BURBLE-03: which drop zones are listed, in what order and in what words. The weather is made up and nothing is asked.
function burbleChecks(){
 vm.runInNewContext(require('node:fs').readFileSync('../apps/burble/weather.js','utf8'),ctx)
 const now=Date.UTC(2030,5,10,15),day='2030-06-11',plain=x=>JSON.parse(JSON.stringify(x)),run=(code,given)=>plain(vm.runInNewContext(code,Object.assign(ctx,{given})))   // one name, so that nothing of the page stands in its way
 const hours=Array.from({length:96},(_,n)=>new Date(Date.UTC(2030,5,9,n)).toISOString().slice(0,16)),units={time:'iso8601',cloud_cover_low:'%',cloud_cover_mid:'%',cloud_cover_high:'%',precipitation_probability:'%',precipitation:'mm',wind_speed_10m:'kn',wind_gusts_10m:'kn',visibility:'m'}
 const forecast=(p,change={})=>({latitude:p.lat,longitude:p.lon,utc_offset_seconds:-7200,hourly_units:units,hourly:{time:hours,...Object.fromEntries(Object.entries({cloud_cover_low:5,cloud_cover_mid:5,cloud_cover_high:0,precipitation_probability:5,precipitation:0,wind_speed_10m:6,wind_gusts_10m:8,visibility:16000,...change}).map(([k,v])=>[k,hours.map(()=>v)]))}})
 const places=[{name:'Calm',dzId:1,lat:12.5,lon:-30.2},{name:'Windy',dzId:2,lat:12,lon:-30.5},{name:'Breeze',dzId:3,lat:11.6,lon:-30.1},{name:'Silent',dzId:4,lat:11.3,lon:-30.6},{name:'Far',dzId:5,lat:40,lon:-60},{name:'Doubtful',dzId:6,lat:12.1,lon:-30.2,geoConfidence:'low'},{name:'Unplaced',dzId:7},{name:'Hidden',dzId:8,lat:12.2,lon:-30.3}]
 const d={places,settings:{homeLat:12.3,homeLon:-30.4,maxDistanceMi:175,preferences:{minimumCeilingFt:8000,maximumWindKt:18,maximumPrecipChance:30,minimumVisibilitySm:5},boards:[],hiddenDzIds:[8],dzOverrides:{}}}
 const services=(a='ok',b='ok')=>[{name:'Open-Meteo',state:a,asked:1,failed:a==='ok'?0:1,why:'timed out'},{name:'Aviation Weather Center',state:b,asked:1,failed:b==='ok'?0:1,why:'timed out'}]
 const w={fetching:true,stations_left_out:2,services:services(),got:{forecasts:{1:forecast(places[0]),2:forecast(places[1],{wind_speed_10m:30}),3:forecast(places[2],{wind_speed_10m:25})},grids:{},metars:[],fetchedAt:{1:now,2:now,3:now},stationsMissing:[]}}
 const list=(more={})=>{const x=run('burList(given.d,given.w,given.day,given.now)',{d,w,day,now,...more});return {...x,sorted:order=>run('burSort(given.rows,given.order)',{rows:x.rows,order}).map(r=>r.name+' '+r.word+' '+(r.score===null?'-':'#'))}}
 const live=list()
 assert.deepEqual(live.sorted('first').map(t=>t.replace(/(Good|Excellent|Marginal)/,'word')),['Windy No-Go -','Silent Not known -','Breeze word #','Calm word #'])
 assert.equal(live.sorted('best')[0],'Calm Excellent #');assert.equal(live.sorted('best').at(-1),'Windy No-Go -');assert.equal(live.sorted('near')[0].split(' ')[0],'Calm')
 assert.deepEqual(live.aside,[['Farther than 175 miles',['Far']],['Hidden by you',['Hidden']],['Position not trusted',['Doubtful']],['Position not known',['Unplaced']]])
 assert.deepEqual(live.rows.find(r=>r.name==='Windy').why,['Effective wind at or above 28 kt.']);assert.deepEqual(live.rows.find(r=>r.name==='Silent').why,['No forecast came for this place.'])
 // Nothing but a row that weather.js itself scores may have a score or a good word.
 const none=(x,why)=>{assert.equal(x.rows.length,4);for(const r of x.rows){assert.ok(['Not known','No-Go'].includes(r.word),r.word);assert.equal(r.score,null);if(why&&r.word==='Not known')assert.ok(r.why.some(t=>t.includes(why)),r.why.join())}}
 none(list({now:now+20*60000}));assert.ok(list({now:now+20*60000}).rows.find(r=>r.name==='Calm').why.some(t=>t.includes('20 minutes old or more')))
 const empty={forecasts:{},grids:{},metars:[],fetchedAt:{},stationsMissing:[1,2,3,4]},off={fetching:false,stations_left_out:null,services:services('off','off'),got:empty},dead={...w,stations_left_out:null,services:services('failed','failed'),got:empty}
 none(list({w:off}),'switched off');none(list({w:null}),'has not come yet');none(list({w:dead}),'Open-Meteo gave no forecast: timed out')
 const unseen={w:{...w,got:{...w.got,stationsMissing:[1,2,3,4]}}},blind=list({...unseen,day:'2030-06-10'});none(blind);assert.equal(list(unseen).rows.find(r=>r.name==='Calm').word,'Excellent');   // a station counts for today only
 assert.match(blind.rows.find(r=>r.name==='Calm').why.join(),/low cloud could go unseen/)
 const nowhere=list({d:{...d,settings:{...d.settings,homeLat:null,homeLon:null}},w:null});assert.equal(nowhere.rows.length,7);assert.ok(nowhere.rows.every(r=>r.word==='Not known'&&r.score===null))
 const state=(more,at=now)=>run('burState(given.d,given.w,given.now,given.more)',{d,w,now:at,more:{},...more}),title=(more,at)=>state(more,at).title
 assert.match(title({}),/^Weather from/);assert.match(state({}).lines.join(),/2 stations gave no position and are left out/)
 assert.deepEqual([title({},now+20*60000),title({w:off}),title({w:dead}),title({w:{...w,services:services('ok','failed')}}),title({w:{...dead,services:services('failed','ok')}}),title({w:null,more:{asking:true}}),title({w:null,more:{missed:'No answer'}}),title({d:{...d,settings:{...d.settings,homeLat:null}},w:null})],
  ['This weather is old','Weather fetching is switched off','Neither weather service answered','Part of the weather is missing','No forecast came','Asking for the weather','Atlas did not give the weather','No home position is set'])
 assert.deepEqual(state({w:dead}).figures.at(-1),['Stations left out','not known'])
 // The owner's own wishes are what the scores are for.
 const wishes=more=>list({d:{...d,settings:{...d.settings,preferences:{...d.settings.preferences,...more}}}}).rows,score=(rows,name)=>rows.find(r=>r.name===name)
 const calm=score(live.rows,'Calm'),breeze=score(live.rows,'Breeze')
 assert.equal(calm.score,100);assert.ok(score(wishes({maximumWindKt:8}),'Breeze').score<breeze.score);assert.ok(score(wishes({maximumWindKt:27}),'Breeze').score>breeze.score)
 for(const [wish,part,value] of [['minimumCeilingFt','ceiling',9000],['maximumWindKt','wind',12],['maximumPrecipChance','precip',45],['minimumVisibilitySm','visibility',8]])assert.equal(score(wishes({[wish]:value}),'Calm').scoreBreakdown[part].target,value,wish)
 assert.match(score(wishes({maximumWindKt:12}),'Breeze').why[0],/25 kt, and you like up to 12 kt/)
 // A wish stands as it was typed. Only what the weather gave is rounded.
 assert.match(score(wishes({minimumCeilingFt:14000,maximumWindKt:27}),'Breeze').why[0],/Meets all four/)
 const low=list({d:{...d,settings:{...d.settings,preferences:{...d.settings.preferences,minimumCeilingFt:14000,minimumVisibilitySm:4}}},w:{...w,got:{...w.got,forecasts:{1:forecast(places[0],{cloud_cover_low:30})}}}})
 assert.match(score(low.rows,'Calm').why[0],/6,000 ft, and you like at least 14,000 ft\./);assert.match(score(wishes({maximumWindKt:18.5}),'Breeze').why[0],/you like up to 18\.5 kt\./)
 // What the forecast lacks reads not known, and never the harmless value that the older score puts in its place.
 const without=(...keys)=>score(list({w:{...w,got:{...w.got,forecasts:{1:forecast(places[0],Object.fromEntries(keys.map(k=>[k,null])))}}}}).rows,'Calm'),figure=(r,name)=>{const all=n=>[n,...(n.children||[]).flatMap(all)],row=vm.runInNewContext('burRow(given,"")',Object.assign(ctx,{given:r})),pair=all(row).find(n=>n.children?.[0]?.textContent===name&&n.children.length===2);return pair.children[1].textContent}
 const bare=without('cloud_cover_low','wind_speed_10m','wind_gusts_10m','precipitation_probability','visibility')
 assert.equal(bare.word,'Not known');for(const name of ['Ceiling','Wind','Strongest gust','Rain chance','Visibility'])assert.match(figure(bare,name),/^not known/,name)
 assert.match(figure(without('visibility'),'Wind'),/^6 kt/);assert.match(figure(without('cloud_cover_mid'),'Ceiling'),/^not known/);assert.deepEqual(calm.gaps,[])
 // A drop zone farther east can be a day ahead. Its forecast then begins after the day that was asked for.
 assert.deepEqual(score(list({day:'2030-06-08'}).rows,'Calm').why,['This day is over there.']);assert.deepEqual(score(list({day:'2030-06-20'}).rows,'Calm').why,['The forecast does not reach this day.'])
 // Forecasts of different ages: the top holds for every row, whichever of them is hidden.
 const at=now+21*60000,mixed={...w,got:{...w.got,fetchedAt:{1:now,2:at-60000,3:at-60000}}},half=list({w:mixed,now:at}),top=state({w:mixed},at)
 assert.deepEqual(half.rows.filter(r=>r.score!==null).map(r=>r.name),['Breeze']);assert.equal(top.title,'Part of this weather is old');assert.doesNotMatch(top.lines.join(),/nothing/);assert.match(top.figures[0][1],/ to .*, the oldest 21 minutes old/)
 assert.match(state({w:{...mixed,got:{...mixed.got,fetchedAt:{8:now,3:at-60000}}}},at).title,/^Weather from/)
 // A day whose hours are over says so in a sentence.
 const evening=Date.UTC(2030,5,11,19),late=list({now:evening,w:{...w,got:{...w.got,fetchedAt:{1:evening,2:evening,3:evening}}}})
 assert.deepEqual(score(late.rows,'Calm').why,['The hours that count, 10:00 to 16:00, are over there.'])
 // The report time belongs to the row, so that a newer one is drawn.
 const report=time=>({icaoId:'ZZZA',lat:12.5,lon:-30.2,obsTime:time/1000,clouds:[{cover:'CLR',base:null}],vertVis:null}),times=[now-600000,now-300000].map(t=>score(list({w:{...w,got:{...w.got,metars:[report(t)]}}}).rows,'Calm').reported*1000)
 assert.deepEqual(times,[now-600000,now-300000])
 // The age grows by whichever clock went further: one can be set back, the other can stand still while the device sleeps.
 const clock=ctx.performance;ctx.performance={now:()=>70000}
 assert.equal(run('burNow(given)',{now:5,at:Date.now()+36e5,tick:10000}),60005);assert.ok(run('burNow(given)',{now:0,at:Date.now()-9e5,tick:70000})>=9e5)
 ctx.performance=clock
}
localReportCheck().catch(e=>{console.error(e);process.exitCode=1})
assert.throws(()=>preview(JSON.stringify({...legacy,freshInput:'true'}),true))
const others=preview(sessions({...entry,agent:'private-a'},{...entry,agent:'private-b'}),false)
assert.equal(others.length,2)
assert.notEqual(others[0][0],others[1][0])
assert.doesNotMatch(JSON.stringify(others),/private/)
