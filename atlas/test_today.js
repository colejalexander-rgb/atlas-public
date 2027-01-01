// What Today says. ORBIT-01, ORB-4 to ORB-6. Run with node test_today.js
const assert=require('node:assert/strict'),{today,greeting,group}=require('./today.js')
const now=1e12,s=now/1000
const task=(id,status,more)=>({id,title:'Task '+id,status,agent:null,...more})
const state=t=>t.status==='review'?['waits for you',true,'Accept it or cancel it']:t.held?['on hold, needs you',true,t.held]:t.status==='failed'?['last try failed',false,'']:[t.status,false,'']
const agent=(id,more)=>({id,name:'Agent '+id,enabled:true,may_start:true,why:'',...more})
const lease=(id,more)=>({task:id,worker:'w-'+id,attempt:1,started_epoch:s-60,expires_epoch:s+60,expired:false,...more})
const feature=(id,stage,more)=>({id,title:'Feature '+id,stage,tasks:[],criteria:[{id:'A',counts:true,result:{status:'passed'}},{id:'B',counts:false,result:null}],blockers:[],next:'Implementer: B has no result yet',history:[{at:s-500,kind:'work'}],review:null,owner:null,commit:'c1',pr:null,simulated:false,...more})
const change=(number,need,more)=>({repo:'a/b',number,url:'https://github.com/a/b/pull/'+number,title:'Change '+number,need,task:null,simulated:false,...more})
const empty={tasks:[],attempts:[],reviews:[],crew:[],approvals:[],schedules:[],pool:{leases:[]}}
const run=(o,more)=>today({o:{...empty,...o},features:[],changes:[],due:[],state,now,...more})
const tests={
 'the greeting fits the hour'(){assert.deepEqual([0,4,5,11,12,17,18,23].map(greeting),['evening','evening','morning','morning','afternoon','afternoon','evening','evening'])},
 'ORB-5 a running try is no outcome, and what needs a look is not told again below'(){
  const t=run({tasks:[task('x','review'),task('y','running'),task('z','ready')],attempts:['x','y','z'].map(id=>({task:id,number:1,outcome:id==='y'?'running':'passed',recorded_at:s}))});assert.deepEqual(t.outcomes.map(x=>x.key),['task:z'])},
 'ORB-5 what needs the owner comes before failures, and a late follow-up between them'(){
  const t=run({tasks:[task('x','failed'),task('y','review')],approvals:[{id:1,status:'waiting',action:'restart',target:'desktop',actor:'phone'}]},{features:[feature('F','waiting for the owner')],changes:[change(1,'failed'),change(2,'ready'),change(3,'waiting')],due:[{id:'j',days:-2,title:'Clerk',company:'Lamps',next_action:'Call'},{id:'k',days:3}]})
  assert.deepEqual(t.needs.map(n=>n.key),['approval:1','feature:F','task:y','change:a/b#2','job:j','task:x','change:a/b#1'])
  assert.equal(t.needs[4].state,'2 days late');assert.equal(t.waiting,7);assert.deepEqual(t.soon.map(d=>d.id),['k'])},
 'TALK-3 an interview that is over is not late'(){
  const t=run({},{due:[{id:'j',days:-1,after:true,title:'Clerk',company:'Lamps',next_action:'Say how your interview went'},{id:'k',days:-3,after:true,title:'Clerk',company:'Ferns'}]})
  assert.deepEqual(t.needs.map(n=>[n.state,n.late]),[['Yesterday',false],['3 days ago',false]])},
 'ORB-5 a change is told once, with its task or its feature'(){
  const t=run({tasks:[task('x','review')]},{features:[feature('F','waiting for the owner',{pr:'https://github.com/a/b/pull/2'})],changes:[change(1,'failed',{task:{id:'x'}}),change(2,'ready')]})
  assert.deepEqual(t.needs.map(n=>n.key),['feature:F','task:x'])},
 'ORB-4 only a lease that still runs is work, and each agent counts once'(){
  const t=run({tasks:[task('x','running',{agent:'a'}),task('y','running',{agent:'b'}),task('z','running')],crew:[agent('a'),agent('b'),agent('c',{enabled:false})],pool:{leases:[lease('x'),lease('y',{expires_epoch:s-1}),lease('z')]}},{features:[feature('F','in progress',{tasks:['x']})]})
  assert.equal(t.working,2);assert.deepEqual(t.agents.map(a=>[a.name,a.state]),[['Agent b','silent'],['Agent a','working'],['w-z','working'],['Agent c','off']])
  assert.equal(t.agents[1].job.feature,'Feature F');assert.deepEqual(t.features[0].agents,['Agent a'])},
 'ORB-4 every worker without an agent counts, not only the first'(){
  const t=run({tasks:['x','y'].map(id=>task(id,'running')),crew:[agent('a')],pool:{leases:[lease('x'),lease('y')]}})
  assert.equal(t.working,2);assert.deepEqual(t.agents.map(a=>a.name),['w-x','w-y','Agent a'])},
 'ORB-6 after a failed refresh nothing works and no count is known'(){
  const t=run({tasks:[task('x','running',{agent:'a'})],crew:[agent('a')],pool:{leases:[lease('x')]}},{features:[feature('F','in progress',{tasks:['x']})],lost:true})
  assert.equal(t.working,null);assert.equal(t.blocked,null);assert.equal(t.sure,false);assert.equal(t.agents[0].state,'unknown');assert.deepEqual(t.features[0].agents,[])},
 'ORB-6 a part that was not read is unknown, not zero'(){
  const t=run({pool:null},{features:null,changes:null,due:null});assert.equal(t.working,null);assert.equal(t.blocked,null);assert.equal(t.features,null);assert.equal(t.changes,null);assert.equal(t.soon,null);assert.equal(t.sure,false)
  assert.equal(run({},{changes:null}).sure,false);assert.equal(run({},{changes:null,due:null,owner:false}).sure,true)},
 'ORB-4 a feature is blocked by a failure or by someone it waits for, not by work still to do'(){
  const failed=[{id:'A',counts:false,result:{status:'failed',commit:'c1'}}]
  const t=run({},{features:[feature('V','in progress',{criteria:[{id:'A',counts:false,result:{status:'failed',commit:'c0'}}]}),feature('P','in progress'),feature('Q','in progress',{criteria:failed}),feature('R','waiting for review'),feature('S','complete'),feature('T','in progress',{review:{by:'r',approved:false,commit:'c1'}}),feature('U','in progress',{review:{by:'r',approved:false,commit:'c0'}})]})
  assert.equal(t.blocked,3);assert.deepEqual(t.features.map(f=>f.id).sort(),['P','Q','R','T','U','V']);assert.equal(t.features.find(f=>f.id==='Q').blocked,'A failed')
  assert.deepEqual(t.needs.map(n=>n.id),['Q','T']);assert.deepEqual([t.features.find(f=>f.id==='P').proven,t.features.find(f=>f.id==='P').total],[1,2])},
 'ORB-5 when nothing waits, the last proven outcome has a time, and a mere pass is not proof'(){
  const o={tasks:[task('x','accepted'),task('y','ready')],attempts:[{task:'x',number:1,outcome:'passed',recorded_at:s-90},{task:'y',number:1,outcome:'passed',recorded_at:s-10}],reviews:[{task:'x',number:1,reviewer:'ann',verdict:'approved',at:s-80}]}
  const t=run(o);assert.equal(t.waiting,0);assert.equal(t.proven.key,'task:x');assert.equal(t.proven.at,s-80);assert.deepEqual(t.outcomes.map(x=>x.key),['task:y','task:x'])
  assert.equal(run({}).proven,null)},
 'ORB-5 an acceptance of an older commit is no proof'(){
  const f=counts=>feature('F','in progress',{history:[{at:s-9,kind:'owner'}],owner:{decision:'accepted',counts}})
  assert.equal(run({},{features:[f(false)]}).proven,null);assert.equal(run({},{features:[f(true)]}).proven.key,'feature:F')},
 'PAGE-01 an installed Atlas leaves practice work and samples out'(){
  const t=run({tasks:[task('x','review')],schedules:[{id:1,title:'Nightly',overdue:true}],approvals:[{id:1,status:'waiting',action:'restart',target:'desktop',actor:'phone'}],attempts:[{task:'x',number:1,outcome:'passed',recorded_at:s}]},{bare:true,features:[feature('F','waiting for the owner',{simulated:true})],changes:[change(1,'ready',{simulated:true}),change(2,'ready')]})
  assert.deepEqual(t.needs.map(n=>n.key),['change:a/b#2']);assert.deepEqual(t.features,[]);assert.deepEqual(t.outcomes,[])},
 'PAGE-01 an agent of an installed Atlas still brings its work to the owner'(){
  const t=run({tasks:[task('x','review',{agent:'a'}),task('y','accepted',{agent:'a'}),task('z','review')],crew:[agent('a')],attempts:['y','z'].map(id=>({task:id,number:1,outcome:'passed',recorded_at:s}))},{bare:true})
  assert.deepEqual(t.needs.map(n=>[n.key,n.agent]),[['task:x','a']]);assert.equal(t.agents[0].state,'needs you');assert.deepEqual(t.outcomes.map(x=>x.key),['task:y'])},
 'ORB-6 a project that was not read lately leaves the count open'(){
  const p=more=>({repo:'a/b',open:0,stale:false,more:false,simulated:false,...more}),sure=(...projects)=>run({},{projects}).sure
  assert.equal(sure(p()),true);for(const more of [{open:null},{stale:true},{more:true}])assert.equal(sure(p(),p(more)),false)
  assert.deepEqual(run({},{projects:[p({open:null})]}).changes.unread,['a/b']);assert.equal(run({},{bare:true,projects:[p({open:null,simulated:true})]}).sure,true)},
 'ORB-4 an agent named only when the job was taken is the one at work'(){
  const t=run({tasks:[task('x','running')],crew:[agent('a')],pool:{leases:[lease('x')]},attempts:[{task:'x',number:1,outcome:'running',agent:'a',recorded_at:s}]})
  assert.deepEqual(t.agents.map(a=>[a.name,a.state]),[['Agent a','working']])
  const u=run({tasks:[task('x','review')],crew:[agent('a')],attempts:[{task:'x',number:1,outcome:'passed',agent:'a',recorded_at:s}]},{bare:true});assert.deepEqual(u.needs.map(n=>[n.key,n.agent]),[['task:x','a']]);assert.equal(u.agents[0].state,'needs you')},
 'ORB-9 each agent says what comes next, what stops it and who can change that'(){
  const t=run({tasks:[task('x','running',{agent:'a'}),task('y','review',{agent:'b'}),task('z','ready',{agent:'c'}),task('v','ready',{agent:'e',waits:'The graphics memory of G is not confirmed free',waits_who:'owner'})],crew:[agent('a',{topic:'finance'}),agent('b'),agent('c',{may_start:false,why:'claude: 3% left',who:'time',until_epoch:s+9}),agent('d',{enabled:false}),agent('e')],pool:{leases:[lease('x')]},attempts:[{task:'y',number:1,agent:'b',outcome:'passed',recorded_at:s-50,duration_ms:10000}]},{features:[feature('F','in progress',{tasks:['x']})]})
  const a=id=>t.agents.find(x=>x.id===id)
  assert.deepEqual([a('a').next,a('a').blocker,a('a').feature,a('a').event.text],['Hand in “Task x”',null,'Feature F','Took “Task x”']);assert.equal(a('b').decision.who,'decision');assert.equal(a('b').blocker,null);assert.deepEqual(a('b').event,{at:s-40,text:'Try 1 of “Task y” passed'})
  assert.deepEqual(a('c').blocker,{text:'claude: 3% left',who:'time',until:s+9});assert.equal(a('c').next,'Start “Task z” when it may');assert.equal(a('d').blocker.who,'owner');assert.equal(a('e').next,'Go on with “Task v”');assert.deepEqual([a('e').blocker.text,a('e').blocker.who],['“Task v”: The graphics memory of G is not confirmed free','owner'])
  const u=run({tasks:[task('x','running',{agent:'a'})],crew:[agent('a')],pool:{leases:[lease('x')]}},{lost:true}).agents[0];assert.deepEqual([u.state,u.next,u.blocker],['unknown','Unknown',null])},
 'ORB-5 a try is over when its worker handed it in, not when it began'(){
  const t=run({tasks:[task('x','ready',{agent:'a'}),task('y','ready'),task('z','ready')],crew:[agent('a')],attempts:[{task:'x',number:1,agent:'a',outcome:'passed',recorded_at:s-900,duration_ms:600000},{task:'y',number:1,outcome:'passed',command:'adapter isolated',recorded_at:s-800,duration_ms:100000},{task:'z',number:1,outcome:'passed',command:'python -m unittest',recorded_at:s-600,duration_ms:500000}]})
  assert.deepEqual(t.outcomes.map(x=>[x.id,s-x.at]),[['x',300],['z',600],['y',700]]);assert.equal(t.agents[0].last.ended,s-300)},
 'ORB-8 every topic has a place, and a name decides nothing'(){
  const topics=[{id:'finance',name:'Finance'},{id:'recipes',name:'Recipes'}],agents=run({tasks:[task('x','ready',{agent:'b'})],crew:[agent('finance'),agent('b',{topic:'finance'})]}).agents,say=(...f)=>group(agents,topics,...f).map(g=>[g.name,g.configured,g.agents.map(a=>a.id)])
  assert.deepEqual(say(),[['Finance',true,['b']],['Recipes',false,[]],['Unassigned',true,['finance']]]);assert.deepEqual(say({text:'TASK x'}),[['Finance',true,['b']]]);assert.deepEqual(say({state:'off'}),[]);assert.deepEqual(say({topic:'recipes'}),[['Recipes',false,[]]])},
 'ORB-9 a check is work, a review has a time, and a decision stops only its own job'(){
  const o={tasks:[task('x','review',{agent:'a'}),task('y','ready',{agent:'a'}),task('z','review',{agent:'b'})],crew:[agent('a'),agent('b',{enabled:false}),agent('c')],attempts:[{task:'x',number:1,agent:'a',outcome:'passed',recorded_at:s-90}],reviews:[{task:'x',number:1,reviewer:'loop',agent:'c',verdict:'approved',at:new Date((s-30)*1000).toISOString()}]}
  const t=run({...o,modes:{checking:[{task:'z',agent:'c'}]}}),a=id=>t.agents.find(x=>x.id===id)
  assert.deepEqual([a('a').state,a('a').next,a('a').decision.text,a('a').blocker],['needs you','Start “Task y”','“Task x”: Accept it or cancel it',null]);assert.deepEqual(a('a').event,{at:s-30,text:'“Task x” approved by loop'})
  assert.deepEqual([a('c').state,a('c').job.title,a('c').next,a('c').event.text],['working','Check “Task z”','Give its verdict on “Task z”','Approved “Task x”']);assert.equal(t.working,1)
  const over=run({...o,tasks:[task('x','accepted',{agent:'a'})]});assert.deepEqual([over.proven?.key,over.proven?.at,over.outcomes[0].line],['task:x',s-30,'Approved by loop'])
  const gone=run({tasks:[task('x','running',{agent:'a'})],crew:[agent('a',{enabled:false})],pool:{leases:[lease('x',{expires_epoch:s-1})]}}).agents[0];assert.deepEqual([gone.state,gone.next,gone.blocker.who],['silent','Take “Task x” up again when it may','owner'])
  const spent=run({tasks:[task('x','running',{agent:'a',attempts:1,max_attempts:1})],crew:[agent('a')],pool:{leases:[lease('x',{expires_epoch:s-1})]}}).agents[0];assert.deepEqual([spent.next,spent.blocker.who],['Nothing until “Task x” is allowed another try or cancelled','owner'])
  // The last try says whose job it is, and a job in two features is found by either.
  const two=run({tasks:[task('x','review')],crew:[agent('a')],attempts:[{task:'x',number:1,agent:'a',outcome:'failed',recorded_at:1},{task:'x',number:2,agent:null,outcome:'passed',recorded_at:2}]}).agents[0];assert.equal(two.state,'idle')
  const f=run({tasks:[task('x','ready',{agent:'a'})],crew:[agent('a')]},{features:[{...feature('F1','working'),tasks:['x']},{...feature('F2','working'),tasks:['x']}]}).agents[0];assert.ok(f.words.includes('f1')&&f.words.includes('f2'))
  const later=run({tasks:[task('x','failed',{agent:'a',retry_at:s+60})],crew:[agent('a')]}).agents[0];assert.deepEqual([later.blocker.who,later.blocker.until],['time',s+60])},
}
for(const [name,run] of Object.entries(tests)){try{run()}catch(e){console.error('FAILED '+name);throw e}}
console.log(Object.keys(tests).length+' passed')
