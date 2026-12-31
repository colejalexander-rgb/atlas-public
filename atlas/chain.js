// How one feature hangs together: its stages and jobs, what each was made from and what follows. ORBIT-01, ORB-10 to ORB-12. It reads nothing itself and draws nothing.
// Only what was recorded links two stages. A message between two agents, or a name, never does.
const AtlasChain=(()=>{
 const last=list=>list[list.length-1],WORDS={agreed:'Plan agreed',work:'New commit',check:'Check',review:'Review',owner:'Owner’s decision',deviation:'Deviation','deviation-accepted':'Deviation accepted',demo:'Demonstration',handoff:'Handoff',completed:'Completed',deployment:'Deployment',rollback:'Rollback'}
 // The commits in the order they came, so that people can say revision 2 instead of twelve letters.
 const jobId=id=>'job '+id,revisions=f=>[...new Set(f.history.filter(e=>e.kind==='work').map(e=>e.commit))]
 const spoken=(f,commit)=>{const n=revisions(f).indexOf(commit);return n<0?'an unknown revision':'revision '+(n+1)}
 const told=e=>WORDS[e.kind]+(e.about&&e.kind!=='review'?' '+e.about:'')+(e.kind==='check'?' '+(e.status==='pass'?'passed':e.status||'recorded'):e.kind==='review'&&'approved' in e?e.approved?': approved':': changes asked for':'')
 /* f: a feature as Atlas serves it. tasks, attempts, leases: from the overview. state(task): [words, whether the owner is needed, why].
    name(agent): how an agent is called. lost: the last refresh failed. now: milliseconds. */
 function chain(f,{tasks=[],attempts=[],leases=[],state=t=>[t.status,false,''],name=id=>id,lost=false,now}){
  const byId=new Map(tasks.map(t=>[t.id,t])),mine=[...new Set(f.tasks)],stale=f.outdated||[],tries=new Map(mine.map(id=>[id,attempts.filter(a=>a.task===id).sort((a,b)=>a.number-b.number)]))
  const rev=c=>spoken(f,c),stages=[],at=new Map(),add=s=>{const x={from:[],to:[],rows:[],back:[],outside:[],tries:null,max:null,evidence:'',outcome:'',at:null,since:null,actor:'',task:null,outdated:false,tone:'',next:'',...s};stages.push(x);at.set(x.id,x);return x}
  const join=(a,b,more)=>{at.get(b).from.push({id:a,title:at.get(a).title,...more});at.get(a).to.push(b)}
  const agreed=last(f.history.filter(e=>e.kind==='agreed'))
  add({id:'agreed',kind:'agreed',title:'Agreed plan',depth:0,actor:agreed?.actor||'unknown',duty:'Says what is wanted and how it is proven',state:'version '+f.version,tone:'on',at:agreed?.at??null,outcome:f.scope,evidence:f.spec})
  // Each job stands after everything it needs. A loop cannot be recorded, but a wrong answer must not hang the page either.
  const depth=new Map(),deep=(id,seen=new Set())=>{if(depth.has(id))return depth.get(id);if(seen.has(id))return 1;seen.add(id);const n=1+Math.max(0,...(byId.get(id)?.needs||[]).filter(x=>mine.includes(x)).map(x=>deep(x,seen)));depth.set(id,n);return n}
  mine.forEach(id=>deep(id))
  for(const id of [...mine].sort((a,b)=>depth.get(a)-depth.get(b))){
   const t=byId.get(id),all=tries.get(id),x=last(all),lease=leases.find(l=>l.task===id),live=lease&&!lease.expired&&lease.expires_epoch*1000>now
   const who=x?.agent||t?.agent,said=t?state(t):['unknown',false,'Atlas has no job with this name'],running=t?.status==='running'
   // A job may be called review or checks too, so its place in the chain has a name of its own.
   const s=add({id:jobId(id),kind:'job',title:t?.title||id,depth:depth.get(id),task:t?id:null,actor:who?name(who):x?.recorder||lease?.worker||'nobody yet',duty:'Job',tries:t?.attempts??all.length,max:t?.max_attempts??null,
    state:!t?'unknown':running?lost||!lease?'unknown':live?'working':'no answer':said[0],why:said[2]||'',
    since:lease?.started_epoch??null,at:x&&x.outcome!=='running'&&x.recorded_at!=null?x.recorded_at+(x.duration_ms||0)/1000:null,
    outcome:!x?'Not tried yet':x.outcome==='running'?'Try '+x.number+' runs':'Try '+x.number+' '+x.outcome+(x.commit&&revisions(f).includes(x.commit)?', '+rev(x.commit):''),evidence:x&&x.outcome!=='running'?x.evidence:'',
    // What failed stays, with why, beside what came after it.
    back:all.filter(a=>a!==x&&a.outcome!=='passed'&&a.outcome!=='running').map(a=>({text:'Try '+a.number+' '+a.outcome+(a.commit&&revisions(f).includes(a.commit)?' for '+rev(a.commit):''),evidence:a.evidence,at:a.recorded_at??null}))})
   s.tone=s.state==='working'||t?.status==='accepted'?'on':['no answer','unknown'].includes(s.state)||said[1]||t?.status==='failed'?'hot':''
   const inputs=t?.inputs||[],needs=t?.needs||[]
   for(const n of needs){const i=inputs.find(i=>i.task===n),more=i?{attempt:i.attempt,digest:i.digest,current:i.current}:{attempt:null,digest:null,current:null};if(mine.includes(n)&&at.has(jobId(n)))join(jobId(n),jobId(id),more);else s.outside.push({id:n,title:byId.get(n)?.title||n,...more})}
   if(!needs.some(n=>mine.includes(n)))join('agreed',jobId(id),{attempt:null,digest:null,current:null})
   // Only a result can be outdated. A cancelled job, or one that never delivered, is not. Whether the commit still stands is Atlas’s own answer.
   const again=stale.includes(id)&&x?.outcome==='passed'&&['ready','failed'].includes(t?.status),given=t?.status!=='cancelled'&&['passed','failed'].includes(x?.outcome)
   s.outdated=given&&(again||inputs.some(i=>!i.current))
   s.why=!s.outdated?s.why:inputs.some(i=>!i.current)?'It was made from a result that was opened again or replaced since':'It was opened again or sent back after this result'
  }
  const total=f.criteria.length,good=f.criteria.filter(x=>x.counts).length,failed=f.criteria.filter(x=>x.result?.status==='failed'&&x.result.commit===f.commit),builder=f.author||'the implementer'
  const depthOf=()=>Math.max(...stages.map(s=>s.depth))+1
  const checked=last(f.history.filter(e=>e.kind==='check'&&e.commit===f.commit)),seen=new Map(f.history.filter(e=>e.kind==='check').map(e=>[e.about,e])),old=f.history.filter(e=>e.kind==='check'&&e.status==='failed'&&!(seen.get(e.about)===e&&e.commit===f.commit))
  const checks=add({id:'checks',kind:'checks',title:'Checks',depth:depthOf(),actor:f.author||'nobody yet',duty:'Proves each thing that was agreed',state:good+' of '+total+' proven',tone:failed.length?'hot':good===total&&total?'on':'',at:checked?.at??null,
   outcome:!f.commit?'No commit is recorded yet':failed.length?failed.map(x=>x.id).join(', ')+' failed for '+rev(f.commit):'For '+rev(f.commit),
   rows:f.criteria.map(x=>({id:x.id,text:x.expected,state:!x.result?'no result yet':x.counts?'proven':x.result.commit!==f.commit?'only for '+(x.result.commit?rev(x.result.commit):'an earlier start'):x.result.status==='failed'?'failed':x.result.status==='skipped'?'skipped':'not counted',actual:x.result?.actual||'',evidence:x.result?.evidence||''})),
   back:old.map(e=>({text:e.about+' failed for '+rev(e.commit)+' and went back to '+e.actor,evidence:e.actual||'',at:e.at}))})
  // The checks prove one commit, so they follow the jobs that made it. Any other end stays open. Without a recorded maker, every end may be it.
  const ends=mine.filter(id=>!at.get(jobId(id)).to.length),made=f.commit?mine.filter(id=>tries.get(id).some(a=>a.commit===f.commit)):[]
  for(const id of made.length?made:ends)join(jobId(id),'checks',{attempt:last(tries.get(id).filter(a=>!f.commit||!made.length||a.commit===f.commit))?.number??null,digest:null,current:null})
  if(!checks.from.length)join('agreed','checks',{attempt:null,digest:null,current:null})
  const v=f.review||{},reviewed=v.by&&v.commit===f.commit,again=f.history.filter(e=>e.kind==='review'&&e.approved===false&&!(reviewed&&!v.approved&&e.commit===f.commit))
  add({id:'review',kind:'review',title:'Independent review',depth:depthOf(),actor:v.by||'nobody yet',duty:'Somebody else reads the whole change',state:!v.by?good<total||!total?'waits for the checks':'waits for a reviewer':!reviewed?'only for an older commit':v.approved?'approved':'changes asked for',tone:reviewed?v.approved?'on':'hot':'',
   at:v.at??null,outcome:v.by?(v.approved?'Approved ':'Changes asked for on ')+(v.commit?rev(v.commit):'an earlier start'):'No review yet',evidence:v.evidence||'',back:again.map(e=>({text:'Sent back for '+rev(e.commit)+' by '+e.actor,evidence:e.evidence||'',at:e.at}))});join('checks','review',{attempt:null,digest:null,current:null})
  const o=f.owner,ready=f.stage==='waiting for the owner'
  add({id:'owner',kind:'owner',title:'Owner’s decision',depth:depthOf(),actor:'owner',duty:'Accepts or rejects this commit',state:!o?ready?'waits for the decision':'not yet':o.counts?'accepted':o.commit!==f.commit?'only for an older commit':o.decision,tone:o?.counts?'on':ready||o?.decision==='rejected'&&o.commit===f.commit?'hot':'',at:o?.at??null,
   outcome:o?(o.decision==='accepted'?'Accepted ':'Rejected ')+(o.commit?rev(o.commit):'an earlier start'):'No decision yet'});join('review','owner',{attempt:null,digest:null,current:null})
  // Accepting is not releasing. Without its own evidence a deployment is unknown, never missing and never done.
  const d=f.deployment
  add({id:'release',kind:'release',title:'Deployment',depth:depthOf(),actor:'unknown',duty:'Shows that it runs where it is used',state:d?'recorded':'unknown',outcome:d?'Recorded for '+rev(d.commit):'Nothing recorded says whether it was deployed',evidence:d?.live_evidence||''});join('owner','release',{attempt:null,digest:null,current:null})
  // The proof, the review and the decision are for one commit. When what it was made of changed, none of them is current.
  if(stale.length)for(const s of stages)if(s.kind==='checks'?f.criteria.some(x=>x.result):s.kind==='review'?v.by:s.kind==='owner'?o:s.kind==='release'&&d)s.outdated=true
  for(const s of stages)if(s.outdated){if(s.tone==='on')s.tone='hot';if(s.kind!=='job')s.state='outdated, was '+s.state;for(const r of s.rows)if(r.state==='proven')r.state='proven before the change'}
  // What comes next, and by whom, as far as it is known.
  const list=ids=>ids.map(id=>'“'+at.get(id).title+'”').join(' and ')
  for(const s of stages)s.next=s.kind==='job'?s.state==='unknown'?'Unknown':s.outdated?s.actor+' has to make it again':s.state==='working'?s.actor+' hands in a result'+(s.to.length?', then '+list(s.to):''):byId.get(s.task).status==='cancelled'?'It was cancelled':byId.get(s.task).status==='accepted'||s.tone==='on'?s.to.length?'Its result goes to '+list(s.to):'Nothing in this feature builds on it yet':s.state==='no answer'?'Another worker can take it over':s.why||(s.to.length?'Then '+list(s.to):'Nothing in this feature builds on it yet')
   :s.kind==='agreed'?'The jobs start from it':s.outdated?'It has to be given again':s.kind==='checks'?failed.length?builder+' corrects '+failed.map(x=>x.id).join(', ')+', and every check starts again for the new commit':good===total&&total?'Goes to the independent review':builder+' gives the results that are missing'
   :s.kind==='review'?reviewed?v.approved?good<total?'It holds for this commit, but not every check is proven':'Goes to the owner':builder+' corrects it':good<total?'Starts when every check is proven':'A reviewer who did not build it reads it':s.kind==='owner'?o?.counts?'Can be marked complete':ready?'The owner accepts or rejects it':'First: '+((f.blockers||[]).filter(b=>b.name!=='owner decision').map(b=>b.text).join('. ')||'the review'):d?'':'Somebody has to verify it where it runs'
  return {stages,columns:[...new Set(stages.map(s=>s.depth))].sort((a,b)=>a-b).map(n=>stages.filter(s=>s.depth===n)),outdated:stages.filter(s=>s.outdated).map(s=>s.id),
   // Work that went back, from who found it to who corrects it.
   returns:[['checks',old.length||failed.length],['review',again.length||reviewed&&!v.approved]].filter(x=>x[1]).flatMap(([id])=>checks.from.filter(x=>x.id!=='agreed').map(x=>({from:id,to:x.id}))),
   // Where the feature stands, so that the page can open that stage first.
   here:(stale.length&&(stages.find(s=>s.kind==='job'&&s.outdated)||checks)||(failed.length?checks:null)||(good<total&&stages.find(s=>s.kind==='job'&&s.tone==='hot'&&s.state!=='unknown'))||(good<total?checks:null)||(!reviewed||!v.approved?at.get('review'):!o?.counts?at.get('owner'):at.get('release'))).id,
   working:stages.filter(s=>s.state==='working').map(s=>s.actor),unknown:stages.some(s=>s.kind==='job'&&s.state==='unknown')}
 }
 // The newest thing that was recorded, in words.
 const changed=f=>{const e=f.history.reduce((m,x)=>!m||x.at>=m.at?x:m,null);return e&&{text:told(e)+' by '+e.actor,at:e.at}}
 return {chain,changed,told,spoken}
})()
if(typeof module!=='undefined')module.exports=AtlasChain
