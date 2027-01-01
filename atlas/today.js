// What Today says, worked out from what Atlas already serves. ORBIT-01, ORB-4 to ORB-6. It reads nothing itself and draws nothing.
// A part that was not read is null, never empty or zero. One thing is listed once, under its own ID.
const AtlasToday=(()=>{
 const CLOSED=['accepted','complete'],ENDED=['accepted','cancelled']
 const last=list=>list[list.length-1]
 // A feature is blocked when whoever builds it cannot go on alone: a check failed, the reviewer asked for changes, or it waits for a review or the owner.
 // What merely has no result yet is work in progress. The stage and whose turn it is come from Atlas and are not worked out here.
 function blocked(f){
  if(CLOSED.includes(f.stage))return ''
  if(f.stage.startsWith('waiting for'))return f.stage
  if(f.outdated?.length)return 'a job behind it was opened or tried again'
  // A result for an older commit says nothing about this one.
  const failed=f.criteria.filter(x=>x.result?.status==='failed'&&x.result.commit===f.commit).map(x=>x.id)
  if(failed.length)return failed.join(', ')+' failed'
  return f.review&&f.review.commit===f.commit&&!f.review.approved?'the reviewer asked for changes':''
 }
 const proven=f=>f.outdated?.length?0:f.criteria.filter(x=>x.counts).length
 /* o: the overview. features, changes, due: lists, or null when they could not be read. projects: whose changes are read, and how.
    state(task): [words, whether the owner is needed, why]. lost: the last refresh failed. now: milliseconds. bare: the practice parts are left out. */
 function today({o,features=null,changes=null,projects=[],due=null,state,lost=false,now,bare=false,owner=true}){
  const tasksAll=o?.tasks||[],triesAll=o?.attempts||[],reviewsAll=o?.reviews||[],seen=!lost&&!!o?.pool,byId=new Map(tasksAll.map(t=>[t.id,t]))
  // Each list is walked once, because this runs at every check.
  const put=(m,k,x)=>{if(k!=null)m.has(k)?m.get(k).push(x):m.set(k,[x])},tryOf=new Map(),lastTry=new Map(),triesOf=new Map(),tasksOf=new Map(),toldOf=new Map()
  for(const x of triesAll){tryOf.set(x.task+'\n'+x.number,x);if(!(lastTry.get(x.task)?.number>x.number))lastTry.set(x.task,x);if(x.outcome!=='running'&&x.recorded_at!=null)put(triesOf,x.agent,x)}
  // Whose work it is. A worker may name its agent only when it takes the job.
  const agentOf=(task,number)=>byId.get(task)?.agent||(number?tryOf.get(task+'\n'+number):lastTry.get(task))?.agent||null
  for(const t of tasksAll)put(tasksOf,agentOf(t.id),t)
  // Some times are a number of seconds and some are words.
  const epoch=t=>typeof t==='string'?(Date.parse(t)/1000||null):t??null
  // A try taken by a worker is dated when it began. One recorded by hand is dated when it was over. Whole seconds, as a review has.
  const over=x=>x.recorded_at==null?null:Math.floor(x.recorded_at+(x.agent||/^adapter /.test(x.command||'')?(x.duration_ms||0)/1000:0))
  for(const r of reviewsAll){const x=tryOf.get(r.task+'\n'+r.number);put(toldOf,x?.agent,r);if(r.agent&&r.agent!==x?.agent)put(toldOf,r.agent,r)}
  // Without the practice parts there is no Work section, but what an agent did still needs its owner.
  const shown=t=>!!t&&(!bare||!!agentOf(t.id)),tasks=tasksAll.filter(shown)
  const real=x=>!(bare&&x.simulated),fs=features?.filter(real)??null,cs=changes?.filter(real)??null
  // A project never read, read too long ago or only in part may hold a change that needs someone.
  const unread=cs&&projects.filter(real).filter(p=>p.open===null||p.stale||p.more).map(p=>p.repo)
  const homes=new Map();for(const f of fs||[])for(const id of f.tasks)put(homes,id,f)
  const featureOf=id=>homes.get(id)?.[0],say=id=>'“'+(byId.get(id)?.title||id)+'”'
  // Who works now. A lease that ran out is not work, and after a failed refresh nothing is known to work.
  const leases=(o?.pool?.leases||[]).map(l=>({...l,live:!l.expired&&l.expires_epoch*1000>now,agent:agentOf(l.task,l.attempt)}))
  const doing=l=>({task:l.task,title:byId.get(l.task)?.title||l.task,feature:featureOf(l.task)?.title||'',since:l.started_epoch,until:l.expires_epoch,attempt:l.attempt})
  const agents=(o?.crew||[]).map(a=>{
   const mineAll=tasksOf.get(a.id)||[],mine=mineAll.filter(t=>!ENDED.includes(t.status)),said=new Map(mine.map(t=>[t,state(t)]))
   // A check of somebody's result is work too. It holds no lease, so Atlas lists it apart.
   const l=leases.find(l=>l.agent===a.id&&l.live)||leases.find(l=>l.agent===a.id),check=(o.modes?.checking||[]).find(k=>k.agent===a.id),busy=l?.live||!!check
   const stuck=mine.find(t=>said.get(t)[1]),tries=triesOf.get(a.id)||[]
   const s=(l||check)&&!seen?'unknown':busy?'working':l?'silent':!a.enabled?'off':stuck?'needs you':!a.may_start?'waiting':'idle'
   const later=t=>t.retry_at*1000>now,open=t=>['ready','failed'].includes(t.status)&&!said.get(t)[1]&&!t.waits&&!t.blocked_by?.length
   const ready=mine.find(t=>open(t)&&!later(t)),held=mine.find(t=>open(t)||t.status==='review'&&!said.get(t)[1]||t.waits||t.blocked_by?.length&&!said.get(t)[1])
   // What stops it and who can change that. A decision that waits stops only its own job, so it stands apart.
   const stop=!a.enabled?{text:'It is switched off',who:'owner'}:!a.may_start?{text:a.why,who:a.who||'owner',until:a.until_epoch??null}:null
   const lost=s==='silent'&&byId.get(l.task),spent=!!lost&&lost.max_attempts!=null&&lost.attempts>=lost.max_attempts
   const blocker=s==='unknown'||busy?null:stop||(s==='silent'?{text:'Its worker gave no sign of life in time'+(spent?', and no try is left':''),who:spent?'owner':'atlas'}:!ready&&held?{text:'“'+held.title+'”: '+(held.waits||said.get(held)[0]),
    who:held.status==='review'?'reviewer':held.waits?held.waits_who||'owner':held.blocked_by?.length?'other':'time',until:later(held)&&!held.waits&&!held.blocked_by?.length?held.retry_at:null}:null)
   const decision=stuck&&s!=='unknown'?{text:'“'+stuck.title+'”: '+(said.get(stuck)[2]||said.get(stuck)[0]),who:'decision'}:null
   // next is only what Atlas knows will come, never a promise.
   const go=stop?' when it may':'',next=s==='unknown'?'Unknown':l?.live?'Hand in '+say(l.task):check?'Give its verdict on '+say(check.task):s==='silent'?spent?'Nothing until '+say(l.task)+' is allowed another try or cancelled':stop?'Take '+say(l.task)+' up again when it may':'Another worker can take the job over':s==='off'?mine.length?'Its open jobs wait until it is on':'Nothing until it is on'
    :ready?'Start '+say(ready.id)+go:held?'Go on with '+say(held.id):stuck?'Go on once you have decided':'No job waits for it'
   // The newest thing that happened to its work, with its time.
   const did=[...tries.map(x=>({at:over(x),text:'Try '+x.number+' of '+say(x.task)+' '+x.outcome})),...(toldOf.get(a.id)||[]).map(r=>({at:epoch(r.at),text:(r.agent===a.id?r.verdict==='approved'?'Approved ':'Sent back ':'')+say(r.task)+(r.agent===a.id?'':r.verdict==='approved'?' approved by '+r.reviewer:' sent back by '+r.reviewer)})),...(l?[{at:l.started_epoch,text:'Took '+say(l.task)}]:[])].filter(x=>x.at!=null).reduce((m,x)=>!m||x.at>=m.at?x:m,null)
   const at=featureOf(l?l.task:check?check.task:(ready||stuck||held)?.id)
   const newestTry=tries.reduce((m,x)=>!m||x.recorded_at>=m.recorded_at?x:m,null)
   return {id:a.id,name:a.name,topic:a.topic||null,duty:a.duty||'',next,blocker,decision,event:did,feature:at?.title||'',words:[a.name,a.id,...mineAll.map(t=>t.title+' '+t.id),...new Set(mineAll.flatMap(t=>homes.get(t.id)||[]).map(f=>f.title+' '+f.id))].join('\n').toLowerCase(),
    state:s,job:l&&(l.live||!check)?doing(l):check?{task:check.task,title:'Check '+say(check.task),feature:at?.title||'',since:null,until:null}:null,why:s==='needs you'?stuck.title+': '+said.get(stuck)[0]:s==='waiting'?a.why:'',last:newestTry&&{...newestTry,ended:over(newestTry)},open:mine.length}
  })
  // A worker without an agent works too, so it is counted, under its own name.
  const listed=new Set(agents.map(a=>a.id))
  for(const l of leases)if(!listed.has(l.agent))agents.push({id:null,name:l.worker,topic:null,duty:'',next:'',blocker:null,decision:null,event:null,feature:'',words:l.worker.toLowerCase(),state:!seen?'unknown':l.live?'working':'silent',job:doing(l),why:'',last:null,open:1})
  const order=['needs you','silent','working','unknown','waiting','idle','off'];agents.sort((a,b)=>order.indexOf(a.state)-order.indexOf(b.state))

  // What waits for the owner, then what failed. A change that belongs to a listed task or feature is told there.
  const needs=[],add=(rank,x)=>{if(!needs.some(n=>n.key===x.key))needs.push({rank,...x})}
  for(const a of o?.approvals||[])if(a.status==='waiting'&&!(bare&&['restart','dns-pause'].includes(a.action)))add(0,{key:'approval:'+a.id,kind:'approval',id:a.id,title:'Allow '+a.action+' '+a.target,line:'Asked by '+a.actor,state:'Decide'})
  for(const f of fs||[]){
   if(f.stage==='waiting for the owner')add(0,{key:'feature:'+f.id,kind:'feature',id:f.id,simulated:f.simulated,title:f.title,line:last(f.blockers.filter(b=>b.who==='owner'))?.text||f.next,state:'Decide'})
   else if(blocked(f)&&!f.stage.startsWith('waiting for'))add(2,{key:'feature:'+f.id,kind:'feature',id:f.id,simulated:f.simulated,title:f.title,line:f.next,state:'Failed'})
  }
  for(const t of tasks){
   if(ENDED.includes(t.status))continue
   const [words,mine,why]=state(t)
   if(mine)add(0,{key:'task:'+t.id,kind:'task',id:t.id,agent:agentOf(t.id),title:t.title,line:why||words,state:t.status==='review'?'Decide':'Stuck'})
   else if(t.status==='failed')add(2,{key:'task:'+t.id,kind:'task',id:t.id,agent:agentOf(t.id),title:t.title,line:why||words,state:'Failed'})
  }
  const told=c=>needs.some(n=>n.key==='task:'+c.task?.id||n.kind==='feature'&&fs.find(f=>f.id===n.id)?.pr===c.url)
  for(const c of cs||[])if(['ready','failed'].includes(c.need)&&!told(c))add(c.need==='ready'?0:2,{key:'change:'+c.repo+'#'+c.number,kind:'change',change:c,simulated:c.simulated,title:c.title,line:c.repo+' #'+c.number,state:c.need==='ready'?'Decide':'Failed'})
  for(const d of due||[])if(d.days<=0)add(1,{key:'job:'+d.id,kind:'job',id:d.id,title:d.next_action||'Follow up',line:d.title+' at '+d.company,state:d.after?(d.days===-1?'Yesterday':-d.days+' days ago'):d.days<0?-d.days+(d.days===-1?' day late':' days late'):'Today',late:d.days<0&&!d.after})
  for(const s of bare?[]:o?.schedules||[])if(s.overdue)add(2,{key:'schedule:'+s.id,kind:'schedule',id:s.id,title:s.title,line:s.backup?'The backup is late':'The scheduled work is late',state:'Late'})
  needs.sort((a,b)=>a.rank-b.rank)

  const open=fs?.filter(f=>!CLOSED.includes(f.stage)).map(f=>({id:f.id,title:f.title,stage:f.stage,blocked:blocked(f),next:f.next,proven:proven(f),total:f.criteria.length,changed:last(f.history)?.at??null,
   agents:leases.filter(l=>l.live&&seen&&f.tasks.includes(l.task)).map(l=>agents.find(a=>a.id&&a.id===l.agent)?.name||l.worker),simulated:f.simulated}))??null
  open?.sort((a,b)=>!!b.blocked-!!a.blocked||(b.changed||0)-(a.changed||0))

  // The newest thing about each task and feature that has ended. What needs a look is told above. proven: an independent review or the owner stands behind it.
  const newest=new Map(),note=(key,y)=>{const x={...y,at:epoch(y.at)},was=newest.get(key);if(x.at!=null&&(!was||x.at>=was.at))newest.set(key,{key,...x})}
  for(const a of o?.attempts||[])if(a.outcome!=='running'&&(!bare||shown(byId.get(a.task))))note('task:'+a.task,{title:byId.get(a.task)?.title||a.task,line:'Try '+a.number+' '+a.outcome,at:over(a),good:a.outcome==='passed',kind:'task',id:a.task,agent:agentOf(a.task)})
  for(const r of o?.reviews||[])if(!bare||shown(byId.get(r.task)))note('task:'+r.task,{title:byId.get(r.task)?.title||r.task,line:(r.verdict==='approved'?'Approved by ':'Sent back by ')+r.reviewer,at:r.at,good:r.verdict==='approved',proven:r.verdict==='approved',kind:'task',id:r.task,agent:agentOf(r.task)})
  for(const f of fs||[]){
   const about={review:f.review&&(f.review.approved?'Approved by '+f.review.by:'Sent back by '+f.review.by),owner:f.owner&&(f.owner.decision==='accepted'?'Accepted by the owner':'Rejected by the owner'),completed:'Completed',deployment:'A deployment was recorded'}
   const e=last(f.history.filter(e=>about[e.kind]));if(e)note('feature:'+f.id,{title:f.title,line:about[e.kind],at:e.at,good:!/^(Sent|Rejected)/.test(about[e.kind]),proven:e.kind==='completed'||e.kind==='owner'&&!!f.owner.counts||e.kind==='review'&&f.review.approved&&f.review.commit===f.commit,kind:'feature',id:f.id,simulated:f.simulated})
  }
  const outcomes=[...newest.values()].filter(x=>!needs.some(n=>n.key===x.key)).sort((a,b)=>b.at-a.at)
  return {
   agents,needs,features:open,outcomes:outcomes.slice(0,5),proven:outcomes.find(x=>x.proven)||null,
   soon:due?.filter(d=>d.days>0)??null,changes:cs&&{open:cs.length,failed:cs.filter(c=>c.need==='failed').length,ready:cs.filter(c=>c.need==='ready').length,list:cs,unread},
   // null is unknown. A count of decisions is only complete when every part it is made from was read.
   working:seen?agents.filter(a=>a.state==='working').length:null,
   blocked:lost||!open?null:open.filter(f=>f.blocked).length,
   waiting:needs.length,sure:!lost&&!!o&&fs!==null&&(!owner||cs!==null&&!unread.length&&due!==null)}
 }
 // Every topic has a place, also without an agent. An agent without one is Unassigned: its name decides nothing.
 function group(agents,topics,{text='',state='',topic=''}={}){
  const said=text.trim().toLowerCase(),fits=a=>(!state||a.state===state)&&said.split(/\s+/).every(w=>a.words.includes(w))
  const all=[...topics.map(t=>({...t,agents:agents.filter(a=>a.id&&a.topic===t.id)})),{id:'none',name:'Unassigned',agents:agents.filter(a=>a.id&&!topics.some(t=>t.id===a.topic))}].filter(g=>(!topic||g.id===topic)&&(g.id!=='none'||g.agents.length||topic))
  return all.map(g=>({...g,configured:g.agents.length>0,agents:g.agents.filter(fits)})).filter(g=>g.agents.length||!said&&!state)
 }
 const greeting=hour=>hour<5||hour>=18?'evening':hour<12?'morning':'afternoon'
 return {today,blocked,greeting,group}
})()
if(typeof module!=='undefined')module.exports=AtlasToday
