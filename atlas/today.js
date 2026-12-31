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
  // A result for an older commit says nothing about this one.
  const failed=f.criteria.filter(x=>x.result?.status==='failed'&&x.result.commit===f.commit).map(x=>x.id)
  if(failed.length)return failed.join(', ')+' failed'
  return f.review&&f.review.commit===f.commit&&!f.review.approved?'the reviewer asked for changes':''
 }
 const proven=f=>f.criteria.filter(x=>x.counts).length
 /* o: the overview. features, changes, due: lists, or null when they could not be read. projects: whose changes are read, and how.
    state(task): [words, whether the owner is needed, why]. lost: the last refresh failed. now: milliseconds. bare: the practice parts are left out. */
 function today({o,features=null,changes=null,projects=[],due=null,state,lost=false,now,bare=false,owner=true}){
  const seen=!lost&&!!o?.pool,byId=new Map((o?.tasks||[]).map(t=>[t.id,t]))
  // Whose work it is. A worker may name its agent only when it takes the job.
  const agentOf=(task,number)=>byId.get(task)?.agent||o?.attempts?.findLast(x=>x.task===task&&(!number||x.number===number))?.agent||null
  // Without the practice parts there is no Work section, but what an agent did still needs its owner.
  const shown=t=>!!t&&(!bare||!!agentOf(t.id)),tasks=(o?.tasks||[]).filter(shown)
  const real=x=>!(bare&&x.simulated),fs=features?.filter(real)??null,cs=changes?.filter(real)??null
  // A project never read, read too long ago or only in part may hold a change that needs someone.
  const unread=cs&&projects.filter(real).filter(p=>p.open===null||p.stale||p.more).map(p=>p.repo)
  const featureOf=id=>fs?.find(f=>f.tasks.includes(id))
  // Who works now. A lease that ran out is not work, and after a failed refresh nothing is known to work.
  const leases=(o?.pool?.leases||[]).map(l=>({...l,live:!l.expired&&l.expires_epoch*1000>now,agent:agentOf(l.task,l.attempt)}))
  const doing=l=>({task:l.task,title:byId.get(l.task)?.title||l.task,feature:featureOf(l.task)?.title||'',since:l.started_epoch,until:l.expires_epoch,attempt:l.attempt})
  const agents=(o?.crew||[]).map(a=>{
   const l=leases.find(l=>l.agent===a.id),mine=(o.tasks||[]).filter(t=>agentOf(t.id)===a.id&&!ENDED.includes(t.status)),stuck=mine.find(t=>state(t)[1]),tries=(o.attempts||[]).filter(x=>x.agent===a.id&&x.outcome!=='running'&&x.recorded_at!=null).sort((x,y)=>x.recorded_at-y.recorded_at)
   const s=l&&!seen?'unknown':l?.live?'working':l?'silent':!a.enabled?'off':stuck?'needs you':!a.may_start?'waiting':'idle'
   return {id:a.id,name:a.name,state:s,job:l?doing(l):null,why:s==='needs you'?stuck.title+': '+state(stuck)[0]:s==='waiting'?a.why:'',last:last(tries)||null,open:mine.length}
  })
  // A worker without an agent works too, so it is counted, under its own name.
  for(const l of leases)if(!agents.some(a=>a.id===l.agent))agents.push({id:null,name:l.worker,state:!seen?'unknown':l.live?'working':'silent',job:doing(l),why:'',last:null,open:1})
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
  for(const d of due||[])if(d.days<=0)add(1,{key:'job:'+d.id,kind:'job',id:d.id,title:d.next_action||'Follow up',line:d.title+' at '+d.company,state:d.days<0?-d.days+(d.days===-1?' day late':' days late'):'Today',late:d.days<0})
  for(const s of bare?[]:o?.schedules||[])if(s.overdue)add(2,{key:'schedule:'+s.id,kind:'schedule',id:s.id,title:s.title,line:s.backup?'The backup is late':'The scheduled work is late',state:'Late'})
  needs.sort((a,b)=>a.rank-b.rank)

  const open=fs?.filter(f=>!CLOSED.includes(f.stage)).map(f=>({id:f.id,title:f.title,stage:f.stage,blocked:blocked(f),next:f.next,proven:proven(f),total:f.criteria.length,changed:last(f.history)?.at??null,
   agents:leases.filter(l=>l.live&&seen&&f.tasks.includes(l.task)).map(l=>agents.find(a=>a.id&&a.id===l.agent)?.name||l.worker),simulated:f.simulated}))??null
  open?.sort((a,b)=>!!b.blocked-!!a.blocked||(b.changed||0)-(a.changed||0))

  // The newest thing about each task and feature that has ended. What needs a look is told above. proven: an independent review or the owner stands behind it.
  const newest=new Map(),note=(key,x)=>{const was=newest.get(key);if(x.at!=null&&(!was||x.at>=was.at))newest.set(key,{key,...x})}
  for(const a of o?.attempts||[])if(a.outcome!=='running'&&(!bare||shown(byId.get(a.task))))note('task:'+a.task,{title:byId.get(a.task)?.title||a.task,line:'Try '+a.number+' '+a.outcome,at:a.recorded_at,good:a.outcome==='passed',kind:'task',id:a.task,agent:agentOf(a.task)})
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
 const greeting=hour=>hour<5||hour>=18?'evening':hour<12?'morning':'afternoon'
 return {today,blocked,greeting}
})()
if(typeof module!=='undefined')module.exports=AtlasToday
