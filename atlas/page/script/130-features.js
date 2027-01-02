// What was agreed, what is proven and what still blocks it. The server works all of this out; the page only shows it.
const short=h=>h?h.slice(0,12):'none',said=e=>e||'none recorded',opened=new Set()
// What is fine, and what only explains, stays folded. It stays open once opened.
function foldUp(key,title,...nodes){
 const d=el('details',''),top=el('summary',title);d.className='fold';top.key=key;d.append(top,...nodes);d.open=opened.has(key)
 d.ontoggle=()=>{if(!d.isConnected)return;d.open?opened.add(key):opened.delete(key)};return d
}
const aboutFold=(key,...nodes)=>{const d=foldUp('about '+key,'About',...nodes);d.className='fold about';return d}
const guideLink=(text,path)=>{const a=el('a',text);a.className='away';a.href='https://github.com/colejalexander-rgb/atlas-public/blob/main/'+path;a.target='_blank';a.rel='noopener noreferrer';return a}
function proof(where,label='Open evidence'){
 let u=null;try{u=new URL(where)}catch{}
 if(!u||!/^https:\/\//.test(where))return el('span',said(where))
 const a=el('a',label+' at '+u.host);a.className='away';a.href=where;a.target='_blank';a.rel='noopener noreferrer';return a
}
function criterion(x,f){
 const r=x.result,box=item(x.id,!r?'missing':x.counts?'passed':r.commit!==f.commit?'out of date':r.status==='pass'?'not counted':r.status,'Expected: '+x.expected,'Actual: '+(r?r.actual:'nothing recorded'),
  r?(r.environment==='live'?'Live check':'Simulated')+' · commit '+short(r.commit)+' · '+new Date(r.at*1000).toLocaleString()+' · by '+r.by:'')
 if(r){const p=el('p','Evidence: ');p.append(proof(r.evidence));box.append(p)}
 return box
}
// One stage in the list: who, how often, what came out, what it was made from and what follows. It says all that the drawing shows.
const stageKey=(f,id)=>'stage '+f.id+' '+id,INPUT=x=>x.current===null?'':x.current?', the accepted one':', opened again or replaced since'
function showStage(f,id){
 opened.add(stageKey(f,id));const box=[...featuresBox.querySelectorAll('.stages details')].find(n=>n.key===stageKey(f,id));if(!box)return
 box.open=true;box.firstChild.focus({preventScroll:true});box.scrollIntoView({block:'nearest'})
}
function stageView(f,s,n){
 const li=el('li',''),box=el('details',''),top=el('summary',''),state=el('em',s.state),key=stageKey(f,s.id),go=(label,x)=>{const b=el('button',label+x.title+(x.attempt?', try '+x.attempt:'')+INPUT(x));b.type='button';b.className='wrap';b.key=key+' '+x.id;b.onclick=()=>showStage(f,x.id);return b}
 box.key=key;top.key=key+' top';box.className='stage '+(s.outdated?'hot':s.tone);box.open=opened.has(key);box.ontoggle=()=>{if(!box.isConnected)return;box.open?opened.add(key):opened.delete(key)}
 top.append(el('span',n+'. '+s.title),state);if(s.outdated)top.append(el('strong','Made from an outdated result'))
 box.append(top,facts([['Who',s.actor],...(s.kind==='job'?[['Tries',s.tries+(s.max?' of '+s.max:'')]]:[['Does',s.duty]]),...(s.since?[['Started',when(s.since)]]:[]),['Last update',s.at?when(s.at):s.since?'none since it started':'none yet'],['Outcome',s.outcome],['Next',s.next]]))
 if(s.why&&s.next!==s.why)box.append(el('p',s.why+(s.why.endsWith('.')?'':'.')))
 if(s.evidence){const p=el('p','Evidence: ');p.append(proof(s.evidence));box.append(p)}
 for(const r of s.rows){const line=item(r.id+' · '+r.text,r.state,r.actual?'Actual: '+r.actual:'');if(r.evidence){const p=el('p','Evidence: ');p.append(proof(r.evidence));line.append(p)}box.append(line)}
 if(s.back.length)box.append(el('h4','What went back'),...s.back.map(b=>item(b.text,b.at?when(b.at):'at an unknown time',b.evidence)))
 const links=el('div','');links.className='stage-links';links.append(...s.from.map(x=>go('Made from: ',x)),...s.to.map(id=>go('Goes to: ',{id,title:s.names[id],current:null})));if(links.children.length)box.append(links)
 for(const x of s.outside)box.append(el('p','Made from “'+x.title+'”, which belongs to another feature'+INPUT(x)+'.'))
 if(s.task&&tabs.includes('Work')){const b=el('button','Go to this job');b.type='button';b.key=key+' job';b.onclick=()=>goNeed({kind:'task',id:s.task});box.append(b)}
 li.append(box);return li
}
// The same as a drawing, for a wide screen. Lines are measured from the boxes, so they follow any width and text size.
function chainDrawing(f,c){
 const box=el('div',''),lines=drawing('svg',{'aria-hidden':'true'}),at=new Map();box.className='chain';box.style.gridTemplateColumns='repeat('+c.columns.length+',minmax(96px,1fr))'
 box.append(lines,...c.columns.map(list=>{const col=el('div','');col.append(...list.map(s=>{const b=el('button','');b.type='button';b.className='node '+(s.outdated?'hot':s.tone);b.key=stageKey(f,s.id)+' node';b.append(el('b',s.title),el('small',s.outdated?'outdated':s.state));b.ariaLabel=s.title+', '+s.state+(s.outdated?', made from an outdated result':'')+'. Show it in the list';b.onclick=()=>showStage(f,s.id);at.set(s.id,b);return b}));return col}))
 const draw=()=>{
  if(!box.offsetWidth)return
  const o=box.getBoundingClientRect(),spot=id=>{const r=at.get(id).getBoundingClientRect(),dx=box.scrollLeft-o.left,dy=box.scrollTop-o.top;return {l:r.left+dx,r:r.right+dx,m:(r.top+r.bottom)/2+dy,b:r.bottom+dy,x:(r.left+r.right)/2+dx}},out=[]
  lines.setAttribute('width',box.scrollWidth);lines.setAttribute('height',box.scrollHeight)
  for(const s of c.stages)for(const x of s.from){const a=spot(x.id),b=spot(s.id),w=Math.max(12,(b.l-a.r)/2),old=x.current===false||s.outdated&&c.outdated.includes(x.id);out.push(drawing('path',{d:`M${a.r} ${a.m}C${a.r+w} ${a.m} ${b.l-w} ${b.m} ${b.l} ${b.m}M${b.l-6} ${b.m-4}L${b.l} ${b.m}L${b.l-6} ${b.m+4}`,class:old?'old':''}))}
  for(const x of c.returns){const a=spot(x.from),b=spot(x.to),y=Math.max(a.b,b.b)+22;out.push(drawing('path',{d:`M${a.x} ${a.b}C${a.x} ${y} ${b.x} ${y} ${b.x} ${b.b}M${b.x-4} ${b.b+6}L${b.x} ${b.b}L${b.x+4} ${b.b+6}`,class:'back'}))}
  lines.replaceChildren(...out)
 }
 if(typeof ResizeObserver==='function')new ResizeObserver(draw).observe(box)
 return box
}
const chainOf=f=>{const o=asRead(),mine=f.jobs||{tasks:[],attempts:[]},here=new Set((o.tasks||[]).map(t=>t.id));return AtlasChain.chain(f,{tasks:[...o.tasks||[],...mine.tasks.filter(t=>!here.has(t.id))],attempts:[...o.attempts||[],...mine.attempts.filter(a=>!here.has(a.task))],leases:o.pool?.leases||[],state:jobState,name:id=>(o.crew||[]).find(a=>a.id===id)?.name||id,lost:!!failed,now:Date.now()})}
function featureView(f,owner,c){
 const box=el('details',''),top=el('summary',''),state=el('span',f.stage),more=el('details',''),v=f.review,o=f.owner,u=f.usage,n=count,good=f.criteria.filter(x=>x.counts).length,stuck=AtlasToday.blocked(f),news=AtlasChain.changed(f)
 box.className='host service feature';box.feature=f.id;box.open=opened.has(f.id);box.ontoggle=()=>{if(!box.isConnected)return;box.open?opened.add(f.id):opened.delete(f.id)}
 state.className='state'+(stuck?' stopped':'');top.key=f.id;const line=t=>{const s=el('span',t);s.className='week';return s},dot=t=>t+(t.endsWith('.')?'':'.')
 // One line while closed. What is blocked or not known stays on it.
 top.append(el('h3',f.id+' · '+f.title),state,line([stuck&&'Blocked: '+stuck,!c.working.length&&(failed||c.unknown)&&'who works on it now is unknown',news&&'changed '+age(news.at*1000)+' ago',f.simulated&&'sample data'].filter(Boolean).join(' · ')))
 box.append(top,el('p',dot([f.outdated.length?'0 of '+many(f.criteria.length,'criterion','criteria')+' proven now, '+good+' before a job behind it changed':good+' of '+many(f.criteria.length,'criterion','criteria')+' proven',c.working.length?c.working.join(', ')+' working now':failed||c.unknown?'who works on it now is unknown':'nobody is working on it now',news&&news.text+' '+when(news.at)].filter(Boolean).join(' · '))),el('p',dot('Next: '+f.next)),el('p',f.scope))
 if(f.blockers.length)box.append(el('h3','What blocks completion'),...f.blockers.map(b=>item(b.text,b.who)))
 const list=el('ol','');list.className='stages';for(const s of c.stages)s.names=Object.fromEntries(c.stages.map(x=>[x.id,x.title]));list.append(...c.stages.map((s,i)=>stageView(f,s,i+1)))
 const legend=el('p','A dashed line is work that went back, or a result that is outdated. Choose a box to read it in the list.');legend.className='chain-note'
 box.append(el('h3','How it hangs together'),chainDrawing(f,c),legend,list)
 // Atlas checks every one of these again. A button is only left out when it would be refused.
 // While one is under way nothing is drawn anew, so that it stays pressed and keeps the keyboard.
 const press=(label,work)=>{const b=action(label,async()=>{const current=session;growth.busy++;try{await work()}finally{if(current===session)growth.busy--}});b.key=f.id+' '+label;return b}
 const act=(label,path,more)=>press(label,()=>api('features/'+f.id+'/'+path,{revision:f.revision,commit:f.commit,...more}))
 if(owner&&f.commit){
  for(const d of f.deviations)if(d.owner_accepted_commit!==f.commit)box.append(act('Accept deviation '+d.number,'settle',{number:d.number}))
  if(f.stage==='waiting for the owner'&&f.blockers.every(b=>b.name==='owner decision'))box.append(act('Accept this commit','decide',{decision:'accepted',source:'Atlas page'}))
  if(!['accepted','complete'].includes(f.stage)&&!(o&&o.decision==='rejected'&&o.commit===f.commit))box.append(act('Reject this commit','decide',{decision:'rejected',source:'Atlas page'}))
  if(f.stage==='accepted')box.append(press('Mark complete',()=>{opened.add('finished features');return api('features/'+f.id+'/complete',{revision:f.revision,commit:f.commit})}));
 }
 // The made-up workers of the walkthrough take one step at a press. The decision stays the owner's.
 const step=f.id!=='recipe-filters'||!owner||bare||o||f.outdated.length?'':f.criteria.some(x=>x.result?.status==='failed'&&x.result.commit===f.commit)?['correct','correct what failed']:f.stage==='waiting for review'?['approve','have it reviewed']:''
 if(step)box.append(press('Next made-up step: '+step[1],()=>api('features/walkthrough',{step:step[0]})))
 const key='all '+f.id;more.open=opened.has(key);more.ontoggle=()=>{if(!more.isConnected)return;more.open?opened.add(key):opened.delete(key)};const head=el('summary','Everything recorded');head.key=key;more.append(head);box.append(more)
 more.append(el('h3','Agreed'),el('p',f.scope),el('p','Not included: '+f.exclusions),facts([['Request',f.request],['Spec',f.spec+', version '+f.version],['Spec commit',f.baseline],['Branch',said(f.branch)],
  ['Author',f.author||'nobody yet'],['Current commit',short(f.commit)],['Reviewer',v.by||'nobody yet'],['Reviewed commit',short(v.commit)]]))
 if(f.pr){const p=el('p','Pull request: ');p.append(proof(f.pr,f.pr.replace(/^.*\/pull\//,'number ')));more.append(p)}
 more.append(el('h3','Checks'),...f.criteria.map(x=>criterion(x,f)))
 for(const d of f.deviations)more.append(item('Deviation '+d.number+': '+d.reason,d.owner_accepted_commit===f.commit?'accepted by the owner':'open','Evidence: '+d.evidence))
 more.append(el('h3','Decisions'),item('Independent review',!v.by?'missing':v.commit!==f.commit?'out of date':v.approved?'approved':'changes requested',v.evidence?'Evidence: '+v.evidence:''),
  item('Owner decision',!o?'missing':o.counts?'accepted':o.decision==='rejected'?'rejected':'out of date',o?'For commit '+short(o.commit)+' on '+new Date(o.at*1000).toLocaleString():''),
  item('Deployment',f.deployment?'recorded':'unknown',f.deployment?'Commit '+short(f.deployment.commit):f.simulated===false?'Acceptance is not a release.':'Acceptance on sample data is not a release.'),
  item('Rollback',f.rollback?'recorded':'not tried live','Plan: '+f.rollback_plan))
 more.append(el('h3','Demonstration and handoff'),el('p','Demonstration: '+said(f.demo)),el('p','Handoff: '+said(f.handoff)))
 more.append(el('h3','Attempts'),...f.attempts.map(a=>item(a.task+' · attempt '+a.number,a.outcome,a.evidence,(a.provider||'unknown')+(a.simulated?' · pretend AI':' · real AI')+' · model '+(a.model||'unknown')+' · effort '+(a.effort||'unknown')+' · commit '+short(a.commit))))
 if(!f.attempts.length)more.append(el('p','No attempts are linked.'))
 more.append(el('h3','Usage and cost'),facts([['Attempts by a real AI',u.real_attempts],['Attempts by the pretend AI',u.simulated_attempts],['Typed-in entries',u.typed_entries],[(u.real_attempts?'Real':'Pretend')+' fresh tokens',n(u.fresh_tokens)],[(u.real_attempts?'Real':'Pretend')+' output tokens',n(u.output_tokens)],
  ['Estimated cost',u.estimate_cents==null?'unknown':usd(u.estimate_cents)],['Observed cost',u.observed_cost_cents==null?'unknown':usd(u.observed_cost_cents)]]),el('p','Subscriptions are not split by feature, so cost here stays unknown.'))
 more.append(el('h3','History, '+many(f.history.length,'entry','entries')),...f.history.map(e=>item(e.seq+' · '+AtlasChain.told(e),e.actor,e.actual||'','Spec version '+e.version+' · commit '+short(e.commit)+' · '+new Date(e.at*1000).toLocaleString())))
 return box
}
const growth={data:null,cards:new Map(),here:new Map(),asked:0,busy:0}
function drawFeatures(always){
 if(!growth.data||!overview||growth.busy&&!always)return
 const owner=overview.identity.scopes.includes('owner'),held=featuresBox.contains?.(document.activeElement)?document.activeElement.key:null,cards=new Map()
 for(const f of growth.data){
  const c=chainOf(f),key=stageKey(f,c.here)
  // The stage where it stands is open from the start, and again when it moves on.
  if(growth.here.get(f.id)!==key){growth.here.set(f.id,key);opened.add(key)}
  const now=JSON.stringify([f,c,owner,bare,!!failed,tabs.includes('Work')]),was=growth.cards.get(f.id);cards.set(f.id,was?.said===now?was:{said:now,node:featureView(f,owner,c)})
 }
 const list=JSON.stringify([owner,bare,...[...cards].map(([id,c])=>[id,c.said])]);growth.cards=cards
 if(growth.drawn===list&&featuresBox.children.length>1)return
 growth.drawn=list;const has=id=>growth.data.some(f=>f.id===id),done=f=>f.stage==='complete',finished=growth.data.filter(done)
 featuresBox.replaceChildren(el('h2','Features'),...growth.data.filter(f=>!done(f)).map(f=>cards.get(f.id).node),
  ...(finished.length?[foldUp('finished features','Finished · '+finished.length,...finished.map(f=>cards.get(f.id).node))]:[]),aboutFold('features',el('p','Nothing here merges or deploys. Atlas refuses completion until every check, the review and your decision are in.')),
  ...(growth.data.length?[]:[el('p','No feature is recorded yet.')]),...(owner&&!bare?[...(has('JOB-02')?[]:[action('Add the JOB-02 sample',()=>api('features/sample',{}))]),...(has('recipe-filters')?[]:[action('Add a made-up feature to follow',()=>api('features/walkthrough',{step:'start'}))])]:[]))
 if(held)[...featuresBox.querySelectorAll('button,summary')].find(n=>n.key===held)?.focus({preventScroll:true})
 tellFeatures()
}
function dropFeatures(){sayTile('features');growth.data=null;growth.drawn='';growth.asked++;growth.cards.clear();growth.here.clear();featuresBox.replaceChildren()}
function forgetFeatures(){dropFeatures();growth.busy=0;opened.clear();backForms.clear()}
async function loadFeatures(){
 const current=session,mine=++growth.asked,old=()=>current!==session||mine!==growth.asked
 let d
 if(!featuresBox.children.length)featuresBox.replaceChildren(el('p','Loading features…'))
 try{d=await api('features',undefined,false,10)}catch(e){if(!old()){dropFeatures();featuresBox.replaceChildren(el('p','Features are unavailable. '+e.message));sayTile('features','unknown','They could not be read','warn')}return}
 if(old())return
 growth.data=d.features;drawFeatures()
}
