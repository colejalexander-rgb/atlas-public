// How a feature hangs together. ORBIT-01, ORB-10 to ORB-12. Run with node test_chain.js
const assert=require('node:assert/strict'),{chain,changed,spoken}=require('./chain.js')
const now=1e12,s=now/1000,A='a'.repeat(40),B='b'.repeat(40)
const job=(id,status,more)=>({id,title:'Job '+id,status,needs:[],inputs:[],attempts:1,max_attempts:3,...more}),attempt=(task,number,outcome,more)=>({task,number,outcome,evidence:'Said '+outcome,recorder:'ann',recorded_at:s-100+number,commit:null,...more})
const event=(kind,more)=>({kind,actor:'ann',at:s-50,version:1,commit:null,about:null,...more}),result=(status,commit)=>({status,commit,actual:'Seen',evidence:'x.md'})
const input=(task,current=true)=>({task,attempt:1,digest:'d'.repeat(64),current})
const feature=more=>({id:'F',title:'Feature',version:1,scope:'What is wanted',spec:'SPEC.md#x',stage:'in progress',tasks:['plan','build'],criteria:[{id:'C1',expected:'One',result:null,counts:false},{id:'C2',expected:'Two',result:null,counts:false}],history:[event('agreed',{actor:'owner'})],review:{},owner:null,commit:null,author:null,deployment:null,...more})
const run=(f,o)=>chain(feature(f),{now,...o}),of=(c,id)=>c.stages.find(x=>x.id===id),ids=c=>c.columns.map(l=>l.map(x=>x.id).join('+')).join(' > ')
const tests={
 'ORB-11 stages follow what was recorded: work side by side, a join, and an open end'(){
  const tasks=[job('plan','accepted'),job('left','accepted',{needs:['plan'],inputs:[input('plan')]}),job('right','running',{needs:['plan'],inputs:[input('plan')]}),job('build','review',{needs:['left','plan'],inputs:[input('left'),input('plan')]})]
  const c=run({tasks:['build','right','left','plan'],commit:B,author:'ann',history:[event('work',{commit:A}),event('work',{commit:B})]},{tasks,attempts:[attempt('plan',1,'passed'),attempt('left',1,'passed'),attempt('build',1,'failed',{commit:A}),attempt('build',2,'passed',{commit:B})],leases:[{task:'right',worker:'photo',started_epoch:s-9,expires_epoch:s+9}]})
  assert.equal(ids(c),'agreed > plan > right+left > build > checks > review > owner > release');assert.deepEqual(of(c,'build').from.map(x=>x.id),['left','plan']);assert.deepEqual(of(c,'build').from[0],{id:'left',title:'Job left',attempt:1,digest:'d'.repeat(64),current:true})
  assert.deepEqual(of(c,'checks').from.map(x=>[x.id,x.attempt]),[['build',2]]);assert.deepEqual([of(c,'right').to,of(c,'right').state,of(c,'right').actor],[[],'working','photo']);assert.deepEqual(c.working,['photo']);assert.deepEqual(c.outdated,[])},
 'ORB-11 only a lease in time is work, and a failed refresh knows nothing'(){
  const tasks=[job('plan','accepted'),job('build','running',{needs:['plan'],inputs:[input('plan')]})],lease={task:'build',worker:'w',started_epoch:s-99,expires_epoch:s-1},see=(l,more)=>of(run({},{tasks,leases:l,...more}),'build').state
  assert.equal(see([lease]),'no answer');assert.equal(see([{...lease,expires_epoch:s+9}]),'working');assert.equal(see([{...lease,expires_epoch:s+9}],{lost:true}),'unknown');assert.equal(see([]),'unknown');assert.equal(of(run({},{tasks:[]}),'plan').state,'unknown')},
 'ORB-12 a failed check goes back, and proof for the first revision does not count for the second'(){
  const history=[event('work',{commit:A}),event('check',{commit:A,about:'C1',status:'pass'}),event('check',{commit:A,about:'C2',status:'failed',actual:'Empty'})],tasks=[job('plan','accepted'),job('build','failed',{needs:['plan'],inputs:[input('plan')]})]
  let c=run({commit:A,author:'ann',history,criteria:[{id:'C1',expected:'One',result:result('pass',A),counts:true},{id:'C2',expected:'Two',result:result('failed',A),counts:false}]},{tasks,attempts:[attempt('build',1,'failed',{commit:A})]})
  assert.deepEqual([of(c,'checks').state,of(c,'checks').outcome,of(c,'checks').next,c.here,of(c,'review').state],['1 of 2 proven','C2 failed for revision 1','ann corrects C2, and every check starts again for the new commit','checks','waits for the checks'])
  history.push(event('work',{commit:B}));c=run({commit:B,author:'ann',history,criteria:[{id:'C1',expected:'One',result:result('pass',A),counts:false},{id:'C2',expected:'Two',result:result('failed',A),counts:false}]},{tasks,attempts:[attempt('build',1,'failed',{commit:A}),attempt('build',2,'passed',{commit:B})]})
  assert.deepEqual(of(c,'checks').rows.map(r=>r.state),['only for revision 1','only for revision 1']);assert.equal(of(c,'checks').state,'0 of 2 proven');assert.deepEqual(of(c,'checks').back.map(b=>[b.text,b.evidence]),[['C2 failed for revision 1 and went back to ann','Empty']]);assert.deepEqual(of(c,'build').back.map(b=>b.text),['Try 1 failed for revision 1'])},
 'ORB-12 review, decision, and a deployment nobody verified'(){
  const criteria=['C1','C2'].map(id=>({id,expected:id,result:result('pass',A),counts:true})),base={commit:A,author:'ann',criteria,history:[event('work',{commit:A})]}
  assert.deepEqual([run(base).here,of(run(base),'review').state],['review','waits for a reviewer'])
  const review={by:'rev',commit:A,approved:true,evidence:'x.md',at:s},yes=run({...base,review,stage:'waiting for the owner'});assert.deepEqual([yes.here,of(yes,'owner').state,of(yes,'owner').tone],['owner','waits for the decision','hot'])
  const done=run({...base,review,owner:{decision:'accepted',commit:A,counts:true,at:s},stage:'accepted'});assert.deepEqual([done.here,of(done,'release').state,of(done,'release').outcome],['release','unknown','Nothing recorded says whether it was deployed'])
  const back=run({...base,review:{...review,approved:false}});assert.deepEqual([of(back,'review').state,of(back,'review').next],['changes asked for','ann corrects it']);assert.equal(of(run({...base,commit:B,review}),'review').state,'only for an older commit')},
 'ORB-11 what was made from an outdated result is marked, with all that rests on it'(){
  const criteria=['C1','C2'].map(id=>({id,expected:id,result:result('pass',A),counts:true})),tasks=[job('plan','ready'),job('build','ready',{needs:['plan'],inputs:[input('plan',false)]})]
  const c=run({commit:A,author:'ann',criteria,history:[event('work',{commit:A})],review:{by:'rev',commit:A,approved:true,at:s},owner:{decision:'accepted',commit:A,counts:true,at:s}},{tasks,attempts:[attempt('plan',1,'passed'),attempt('build',1,'passed',{commit:A})]})
  assert.deepEqual(c.outdated,['build','checks','review','owner']);assert.equal(c.here,'build');assert.deepEqual([of(c,'owner').tone,of(c,'owner').state,of(c,'checks').rows[0].state],['hot','outdated, was accepted','proven before the change']);assert.equal(of(c,'release').outdated,false);assert.equal(of(c,'build').from[0].current,false)},
 'ORB-11 a wrong answer never hangs the page, and a need from elsewhere is named'(){
  const c=run({tasks:['a','b']},{tasks:[job('a','ready',{needs:['b','far']}),job('b','ready',{needs:['a']}),job('far','accepted')]});assert.equal(c.stages.length,7);assert.deepEqual(of(c,'a').outside.map(x=>x.title),['Job far'])},
 'ORB-10 the last change in words'(){
  assert.deepEqual(changed(feature({history:[event('agreed'),event('check',{about:'C2',status:'pass',at:s,actor:'bob'})]})),{text:'Check C2 passed by bob',at:s});assert.equal(spoken(feature(),'zz'),'an unknown revision')},
}
for(const [name,run] of Object.entries(tests)){try{run()}catch(e){console.error('FAILED '+name);throw e}}
console.log(Object.keys(tests).length+' passed')
