import {readFileSync} from "node:fs";
import vm from "node:vm";
import assert from "node:assert/strict";
import {test} from "node:test";

const html=readFileSync(new URL('dashboard.html',import.meta.url),'utf8');
const script=html.match(/<script id="core">([\s\S]*?)<\/script>/)[1];
const fixtures=html.match(/<script id="fixtures">([\s\S]*?)<\/script>/)[1];
const context=vm.createContext({module:{exports:{}}});
vm.runInContext(script,context);
vm.runInContext(fixtures+';globalThis.scenarioFixture=mk',context);
const M=context.module.exports;
const f=context.scenarioFixture;
const sample=f('fresh'),now=sample.now,r=sample.hosts[0];
const t=m=>new Date(Date.parse(now)-m*60000).toISOString();
const copy=x=>JSON.parse(JSON.stringify(x));
const patch=(record,fields)=>({...record,...fields});
test('healthy current source',()=>assert.equal(M.classify(r,now),'healthy'));
test('last success out of window stays stale despite reported success',()=>assert.equal(M.classify(patch(r,{last_success_at:t(20),last_attempt_at:t(20)}),now),'stale'));
test('last failure wins over recent prior success',()=>assert.equal(M.classify(patch(r,{last_attempt:'error'}),now),'error'));
test('paused is not healthy despite recent data',()=>assert.equal(M.classify(patch(r,{mode:'paused'}),now),'paused'));
test('missing/future/malformed clocks unknown',()=>{assert.equal(M.classify(patch(r,{last_success_at:null}),now),'unknown');assert.equal(M.classify(patch(r,{last_success_at:t(-20)}),now),'unknown');assert.equal(M.classify(patch(r,{max_age_minutes:0}),now),'unknown');});
test('running or unconfirmed observation unknown',()=>assert.equal(M.classify(patch(r,{last_attempt:'running'}),now),'unknown'));
test('fresh backup but restore unverified',()=>{const b=M.backup(r,now);assert.equal(b.status,'healthy');assert.equal(b.age_minutes,300);assert.equal(b.restore,'not verified');});
test('old backup does not pass merely because current host source is healthy',()=>{const b=M.backup(f('mixed').hosts[1],now);assert.equal(b.status,'stale');assert.equal(b.age_minutes,1800)});
test('failed source exposes last-known backup age only as failed',()=>assert.equal(M.backup(patch(r,{last_attempt:'error'}),now).status,'error'));
test('backup missing is unknown',()=>assert.equal(M.backup(patch(r,{payload:{}}),now).status,'unknown'));
const [grid,utility,nws]=f('fresh').local;
test('regional grid advisory separate from utility scope',()=>{assert.equal(M.localSignal(patch(grid,{payload:{complete:true,condition:'advisory'}}),now).summary,'Regional advisory');assert.match(M.localSignal(utility,now).summary,/No outage reported by sample provider/);});
test('utility incomplete/failure never all-clear',()=>{assert.equal(M.localSignal(patch(utility,{payload:{complete:false,condition:'no_reported_outage'}}),now).status,'unknown');assert.equal(M.localSignal(patch(utility,{last_attempt:'error'}),now).summary,'Current condition unverified');});
test('empty complete weather query can show no alerts',()=>assert.match(M.localSignal(nws,now).summary,/No active alerts in complete sample/));
test('dual geographic warnings deduped',()=>assert.equal(M.localSignal(f('outage').local[2],now).alerts.length,1));
test('expired weather warning not active',()=>{const rr=copy(f('outage').local[2]);rr.payload.alerts.forEach(a=>a.expires_at=t(1));assert.equal(M.localSignal(rr,now).alerts.length,0)});
test('partial, paused, stale and conflicting weather never all-clear',()=>{const rr=copy(f('outage').local[2]);rr.payload.complete=false;assert.equal(M.localSignal(rr,now).status,'unknown');assert.equal(M.localSignal(f('mixed').local[2],now).status,'stale');assert.equal(M.localSignal(patch(nws,{mode:'paused'}),now).status,'paused');rr.payload.complete=true;rr.payload.alerts[1].title='Conflict';assert.equal(M.localSignal(rr,now).status,'unknown');});
const [down,up]=f('recovery').timeline;
test('outage and recovery recorded only once from distinct observations',()=>{let state=M.advanceIncident(null,down,down.last_attempt_at);assert.equal(state.open,true);state=M.advanceIncident(state,down,down.last_attempt_at);assert.equal(state.events.length,1);state=M.advanceIncident(state,up,now);assert.equal(state.open,false);assert.equal(state.events.length,2);assert.equal(state.events[1].type,'recovery');state=M.advanceIncident(state,up,now);assert.equal(state.events.length,2);});
test('no spurious recovery on stale, error, pause, planned stop or out-of-order observation',()=>{const state=M.advanceIncident(null,down,down.last_attempt_at);
 for(const variant of [patch(up,{last_success_at:t(30),last_attempt_at:t(30)}),patch(up,{last_attempt:'error'}),patch(up,{mode:'paused'}),patch(up,{payload:{condition:'up',planned:true}}),patch(up,{last_success_at:t(11),last_attempt_at:t(11)})]){assert.equal(M.advanceIncident(state,variant,now).open,true);}
});
test('planned/unknown downtime excluded from uptime; unknown yields no percentage',()=>{assert.equal(M.uptime([{mode:'paused',freshness:'healthy',condition:'up'}]).percent,null);const a=M.uptime([{mode:'active',freshness:'healthy',condition:'up'},{mode:'active',freshness:'healthy',condition:'down'},{mode:'active',freshness:'healthy',condition:'down',planned:true},{mode:'paused',freshness:'healthy',condition:'up'}]);assert.equal(a.percent,50);assert.equal(a.eligible,2);assert.equal(M.uptime([{mode:'active',freshness:'stale',condition:'up'}]).percent,null);});
test('all fixtures exist and remain synthetic',()=>{for(const name of ['mixed','outage','recovery','paused','failed','fresh']){const a=f(name);assert.equal(a.local.length,3);assert.equal(a.hosts.length,2);assert.equal(a.watches.length,4)}assert.match(html,/Synthetic · no live watches/);assert.doesNotMatch(html,/\bfetch\s*\(|XMLHttpRequest|WebSocket|setInterval\s*\(/);});
test('render path smoke test across scenarios (minimal mock DOM)',()=>{
 class Node {
  constructor(tag){this.tag=tag;this.children=[];this.textContent='';this.className='';this.value='';this.listeners={};this.classList={toggle:(v)=>{this.className=this.className===v?'':v}}}
  appendChild(n){this.children.push(n);return n}
  replaceChildren(){this.children=[]}
  addEventListener(event,fn){this.listeners[event]=fn}
  get text(){return [this.textContent,...this.children.map(n=>n.text)].join(' ')}
 }
 const ids=Object.fromEntries(['scenario','asof','hosts','local','watches','events','theme'].map(id=>[id,new Node('element')]));
 const doc={getElementById:id=>ids[id],createElement:tag=>new Node(tag),documentElement:new Node('html')};
 const renderContext=vm.createContext({document:doc});
 vm.runInContext(script,renderContext);vm.runInContext(fixtures,renderContext);
 ids.scenario.value='mixed';const renderScript=[...html.matchAll(/<script(?:\s[^>]*)?>([\s\S]*?)<\/script>/g)].at(-1)[1];
 vm.runInContext(renderScript,renderContext);
 assert.equal(ids.hosts.children.length,2);assert.equal(ids.local.children.length,3);assert.equal(ids.watches.children.length,4);assert.match(ids.local.text,/Current condition unverified/);
 for(const scenario of ['fresh','outage','recovery','paused','failed']){
  ids.scenario.value=scenario;ids.scenario.listeners.change();assert.equal(ids.hosts.children.length,2);assert.equal(ids.local.children.length,3);
  if(scenario==='fresh')assert.match(ids.local.text,/No active alerts in complete sample/);
  if(scenario==='outage')assert.match(ids.hosts.text,/Host outage/);
  if(scenario==='recovery')assert.match(ids.events.text,/RECOVERY/);
  if(scenario==='paused'||scenario==='failed'){assert.doesNotMatch(ids.local.text,/No active alerts/);assert.match(ids.watches.text,/No current report/);}
 }
 ids.theme.listeners.click();assert.equal(doc.documentElement.className,'light');
});
