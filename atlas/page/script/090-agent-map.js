// The agent map. Agents never talk directly: Atlas works the messages out from the jobs, results and reviews it keeps.
const agentsBox=el('div',''),giveBox=el('div',''),crewMap=el('div',''),talkBox=el('div',''),crewFormBox=el('div',''),waysBox=el('div',''),crewNote=el('p',''),period=el('select','')
const crew={view:'topics',find:{text:'',state:'',topic:''},topics:[],tasks:[],data:null,pick:null,ways:null,read:new Set(),talk:null,asked:0,listed:0,drawn:''},beside=globalThis.matchMedia?.('(min-width:1100px)')
const SPANS={'Last 7 days':7,'Last 30 days':30,'Last year':366},KINDS={job:'Job given',result:'Result',failed:'Failed',paused:'Paused',interrupted:'Interrupted',changes:'Asked for changes',approved:'Approved',accepted:'Accepted'}
crewMap.className='map';talkBox.className='talk';talkBox.role='region';talkBox.ariaLabel='What you chose on the map';period.className='field period';period.ariaLabel='Period'
period.append(...Object.keys(SPANS).map(t=>el('option',t)));period.onchange=()=>{crew.talk=null;crew.asked++;if(crew.data){crew.data.links=[];crew.wait=true;crew.drawn='';drawCrew();drawTalk()}loadAgents()}
const days=()=>SPANS[period.value]||7,moment=t=>new Date(t*1000).toLocaleString(),called=id=>crew.data.nodes.find(n=>n.id===id)?.name||id
const pairKey=l=>[...l.between].sort().join(' '),isPick=l=>crew.pick===pairKey(l),links=id=>crew.data.links.filter(l=>l.between.includes(id))
const stand=a=>!a.enabled?['off','off']:a.may_start?['running','ready · '+a.runs_on]:['unhealthy','waiting']
new (globalThis.ResizeObserver||class{observe(){}})(()=>{if(crew.data&&crew.view==='map'&&crewMap.clientWidth&&crewMap.clientWidth!==crew.wide)drawMap()}).observe(crewMap)
// Cole at the top, Atlas at the bottom and the agents down both sides, on a curve. Lines start at the inner side of a name, so none runs behind a third one.
function spots(nodes,wide){
 const chip=Math.min(170,Math.floor((wide-90)/2)),at={},ends={},least=chip/2+8,most=wide/2-chip/2-8,mid=nodes.filter(n=>n.kind!=='owner'&&n.kind!=='atlas').sort((a,b)=>(a.agent?.part!=='staff')-(b.agent?.part!=='staff')),rows=Math.ceil(mid.length/2),high=Math.max(280,76+(rows+1)*98)
 at['@cole']=[wide/2,39];at['@atlas']=[wide/2,high-39];ends['@cole']=[wide/2,70];ends['@atlas']=[wide/2,high-70]
 mid.forEach((n,i)=>{const y=39+(Math.floor(i/2)+1)*(high-78)/(rows+1),off=.7*Math.abs(y-high/2)/(high/2),x=least+(most-least)*(1-off**2)**.5,side=i%2?1:-1;at[n.id]=[wide/2+side*x,y];ends[n.id]=[wide/2+side*(x-chip/2),y]})
 return {at,ends,chip,high}
}
// A number is only drawn where it covers neither a name nor another number.
function numberSpot([x1,y1],[x2,y2],taken,at,chip){
 for(let i=0;i<=20;i++){
  const t=.5+(i%2?1:-1)*Math.ceil(i/2)*.04,x=x1+(x2-x1)*t,y=y1+(y2-y1)*t
  if(!taken.some(([a,b])=>Math.abs(a-x)<44&&Math.abs(b-y)<44)&&!Object.values(at).some(([a,b])=>Math.abs(a-x)<chip/2+15&&Math.abs(b-y)<44))return [x,y]
 }
}
// A redraw puts the keyboard back on the same thing.
function redraw(box,parts){
 const held=box.contains?.(document.activeElement)&&document.activeElement.key
 box.replaceChildren(...parts)
 if(held)([...box.querySelectorAll('button,h3,summary')].find(n=>n.key===held)||(held==='Show older messages'&&[...box.querySelectorAll('button')].find(n=>n.key.startsWith('about ')))||talkBox.firstChild||$('#tabs')).focus({preventScroll:true})
}
// The map's answer is the newest word on the agents themselves.
// Typing in the search uses the last answer, which is a second old at most.
function crewModel(){
 const m=crew.model,now=Date.now();if(m&&m.o===asRead()&&m.d===crew.data&&m.f===daily.parts.features&&now-m.at<1000)return m.agents
 const agents=dayModel(new Date(now),crew.data.nodes.filter(n=>n.agent).map(n=>n.agent)).agents.filter(a=>a.id);crew.model={o:asRead(),d:crew.data,f:daily.parts.features,at:now,agents};return agents
}
// The list by topic. Each card says what the agent does now, what comes next and what stops it, without being opened.
const topicBox=el('div',''),crewViews=el('div',''),findBar=el('div',''),sieve={},findNote=el('p','')
topicBox.className='topics';crewViews.className='views';crewViews.role='group';crewViews.ariaLabel='Show the agents';findBar.className='agent-find'
for(const [view,label] of [['topics','By topic'],['map','Map of messages']]){const b=el('button',label);b.type='button';b.key=view;b.onclick=()=>{crew.view=view;drawCrew();if(crew.data)drawTalk()};crewViews.append(b)}
for(const [key,label,n] of [['text','Agent, feature or task',el('input','')],['state','State',el('select','')],['topic','Topic',el('select','')]]){const l=el('label',label);n.className='field';n.ariaLabel=label;l.append(n);findBar.append(l);sieve[key]=n;n.oninput=()=>{crew.find[key]=n.value;drawTopics()}}
sieve.text.type='search';sieve.text.maxLength=80
{const l=el('label','Messages from');l.append(period);findBar.append(l)}
const WHOCAN={reviewer:'A reviewer decides',other:'Another job has to end first',atlas:'Atlas lets the next worker take it',game:'It can go on five quiet minutes after the game ends',sensor:'It needs a report that no game runs, or the automatic hold turned off'}
function whoCan(b){
 const owner=overview.identity.scopes.includes('owner')
 if(b.who==='time')return b.until?'It can go on by itself '+when(b.until):'It goes on by itself'
 if(b.who==='reading')return b.until?'It opens '+when(b.until)+', and then needs a new reading from '+(owner?'you':'the owner'):(owner?'You enter':'The owner enters')+' a new reading of the allowance'
 if(b.who==='decision')return owner?'You decide':'The owner decides'
 return b.who==='owner'?(owner?'You':'The owner')+' can change this'+(b.until?'. The limit resets '+when(b.until):''):WHOCAN[b.who]
}
const agentFacts=a=>[['Now',a.job?a.job.title+(a.state==='working'?a.job.since?', since '+clock(a.job.since):'':a.state==='silent'?', its time ran out at '+clock(a.job.until):', as last read at '+daily.read):a.state==='unknown'?'Unknown':'Not working'],...(a.feature?[['For',a.feature]]:[]),['Last',a.event?a.event.text+' '+when(a.event.at):'Nothing yet'],['Next',a.next],...(a.decision?[['Waits for '+(overview.identity.scopes.includes('owner')?'you':'the owner'),a.decision.text]]:[]),...(a.blocker?[['Stopped by',a.blocker.text+(/[.?!]$/.test(a.blocker.text)?' ':'. ')+whoCan(a.blocker)+'.']]:[])]
const TONE={working:'on','needs you':'hot',silent:'hot',waiting:'hot'}
function agentCard(a){
 const box=el('div',''),head=el('div',''),b=el('button',a.name),s=el('em',AGENT[a.state]);box.className='agent-card '+(TONE[a.state]||'')+(crew.pick===a.id?' here':'');head.className='row';b.type='button';b.key=a.id;b.ariaPressed=String(crew.pick===a.id);b.onclick=()=>pickOn(a.id)
 head.append(b,s);box.append(head,el('p',a.duty),facts(agentFacts(a)));return box
}
function drawTopics(){
 if(!crew.data||crew.view!=='topics'||!overview)return
 const agents=crewModel(),groups=AtlasToday.group(agents,crew.data.topics||[],crew.find),said=JSON.stringify([groups,crew.pick,crew.find,daily.why.features])
 findNote.textContent=daily.why.features?'The features could not be read, so no card names one. '+daily.why.features:'';findNote.hidden=!findNote.textContent
 crewNote.textContent=agents.length?many(agents.length,'agent')+' · '+['working','needs you','waiting'].map(s=>[s,agents.filter(a=>a.state===s).length]).filter(([s,n])=>n||s==='working').map(([s,n])=>n+' '+(s==='needs you'?n===1?'needs you':'need you':s)).join(' · ')+'. Simulated: only a pretend AI can run.':'No agent is set up yet. '+(overview.identity.scopes.includes('owner')?'You add one below.':'The owner adds one.')
 if(said===crew.said&&topicBox.children.length)return
 crew.said=said
 const options=(n,all)=>{const now=JSON.stringify(all);if(n.said===now)return;n.said=now;const v=n.value;n.replaceChildren(...all.map(([v,t])=>{const o=el('option',t);o.value=v;return o}));n.value=all.some(o=>o[0]===v)?v:''}
 options(sieve.state,[['','Any state'],...Object.entries(AGENT)]);options(sieve.topic,[['','Every topic'],...(crew.data.topics||[]).map(t=>[t.id,t.name]),['none','Unassigned']])
 const parts=groups.map(g=>{const box=el('section',''),h=el('h3',g.name);box.className='topic'+(g.agents.length?'':' none');if(g.agents.length){h.append(' ');const n=el('span',String(g.agents.length));n.className='much';h.append(n)}box.append(h,...(g.agents.length?g.agents.map(agentCard):[el('p',g.configured?'No agent fits.':g.id==='none'?'Every agent has a topic.':'Not configured')]));return box})
 const some=parts.filter((p,i)=>groups[i].agents.length),none=el('div','');none.className='topics-none';none.append(...parts.filter((p,i)=>!groups[i].agents.length))
 redraw(topicBox,parts.length?[...some,...(none.children.length?[none]:[])]:[el('p','No agent fits what you chose.')])
}
function drawCrew(){
 if(!crew.data)return
 const map=crew.view==='map';for(const b of crewViews.children)b.ariaPressed=String(b.key===crew.view)
 topicBox.hidden=map;crewMap.hidden=!map;for(const l of [...findBar.children].slice(0,3))l.hidden=map
 if(map)drawMap();else{crew.said='';drawTopics()}
}
function drawMap(){
 const {nodes,links:all}=crew.data,wide=crewMap.clientWidth||600,{at,ends,chip,high}=spots(nodes,wide),parts=[],taken=[],near=l=>!crew.pick||isPick(l)||l.between.includes(crew.pick)
 crew.wide=wide;crewMap.style.height=high+'px'
 const place=(n,[x,y])=>{n.style.left=x+'px';n.style.top=y+'px';return n}
 for(const l of all){
  const [a,b]=l.between.map(id=>ends[id]),n=place(el('div',''),[a[0],a[1]-10]);n.className='line'+(near(l)?crew.pick?' on':'':' dim')
  n.style.width=Math.hypot(b[0]-a[0],b[1]-a[1])+'px';n.style.transform='rotate('+Math.atan2(b[1]-a[1],b[0]-a[0])+'rad)';n.onclick=()=>pickOn(pairKey(l));parts.push(n)
 }
 for(const n of nodes){
  const a=n.agent,b=place(el('button',''),at[n.id]),[mark,word]=a?stand(a):['',n.kind==='owner'?'decides':n.kind==='atlas'?'hands out the jobs':'checked by hand'],state=el('small',word)
  b.className='who'+(a?.part==='experiment'?' experiment':'');b.style.width=chip+'px';b.key=n.id;b.title=n.name;b.ariaPressed=String(crew.pick===n.id);b.onclick=()=>pickOn(n.id)
  if(mark)state.className='state '+mark
  b.append(el('b',n.name),state);parts.push(b)
 }
 let left=0
 // The chosen ones first, then the shortest lines, which have the fewest places for a number.
 const long=l=>{const [a,b]=l.between.map(id=>ends[id]);return Math.hypot(a[0]-b[0],a[1]-b[1])}
 for(const l of [...all].sort((a,b)=>isPick(b)-isPick(a)||near(b)-near(a)||long(a)-long(b))){
  const [a,b]=l.between.map(id=>ends[id]),spot=numberSpot(a,b,taken,at,chip)
  if(!spot){left++;continue}
  taken.push(spot)
  const n=place(el('button',''),spot),k=pairKey(l);n.className='count'+(near(l)?'':' dim');n.key=k;n.ariaPressed=String(isPick(l));n.ariaLabel=l.between.map(called).join(' and ')+', '+many(l.messages,'message');n.onclick=()=>pickOn(k)
  n.append(el('span',l.messages>999?'999+':l.messages));parts.push(n)
 }
 redraw(crewMap,parts)
 const agents=nodes.filter(n=>n.agent).map(n=>n.agent),ready=agents.filter(a=>a.may_start).length
 crewNote.textContent=crew.wait?'Loading the messages of this period…':many(agents.length,'agent')+' · '+ready+' may work now · '+many(all.reduce((n,l)=>n+l.messages,0),'message')+'. Simulated: only a pretend AI can run.'+(left?' The map is too full for '+many(left,'number')+'. Choose an agent to see its own.':'')
}
function pickOn(key){
 crew.pick=key;crew.talk=null;crew.asked++;drawCrew();drawTalk()
 if(key.includes(' '))loadTalk()
 // Beside the map on a wide screen. Below it on a phone, so go there.
 if(!beside?.matches){const h=talkBox.querySelector('h3');h.focus({preventScroll:true});talkBox.scrollIntoView({block:'start'})}
}
function backToMap(){const n=crew.view==='map'?[...crewMap.children].find(n=>n.key===crew.pick)||crewMap.querySelector('.who'):[...topicBox.querySelectorAll('button')].find(n=>n.key===crew.pick)||topicBox.querySelector('button')||crewViews.firstChild;n.focus({preventScroll:true});n.scrollIntoView({block:'center'})}
function drawTalk(){
 const key=crew.pick,head=el('h3',''),out=[head],press=(text,run,k)=>{const b=el('button',text);b.key=k||text;b.onclick=run;b.style.margin='4px 8px 4px 0';return b},back=press(crew.view==='map'?'Back to the map':'Back to the list',backToMap);back.className='back'
 head.tabIndex=-1;head.key='head'
 if(!key||!crew.data){redraw(talkBox,[el('p',crew.view==='map'?'Choose an agent to see what it is doing, or a line to read its messages.':'Choose an agent to see its runs, limits and messages.')]);return}
 if(key.includes(' ')){
  const two=key.split(' '),t=crew.talk
  head.textContent=two.map(called).join(' and ')
  if(!t)out.push(el('p','Loading messages…'))
  else if(t.error)out.push(el('p','The messages are unavailable. '+t.error))
  else out.push(el('p',(t.total?many(t.total,'message'):'No messages')+' · '+(period.value||'Last 7 days').toLowerCase()+' · newest first'),
   ...t.items.map(m=>item(called(m.sender)+' → '+called(m.receiver),KINDS[m.kind]||m.kind,moment(m.at_epoch)+' · '+m.task+' · try '+m.attempt+(m.provider?' · on '+m.provider:''),m.text)),
   ...(t.more?[press('Show older messages',()=>loadTalk(100))]:[]))
  out.push(...two.map(id=>press('About '+called(id),()=>pickOn(id),'about '+id)))
 }else{
  const n=crew.data.nodes.find(n=>n.id===key),a=n?.agent
  head.textContent=n?.name||key
  if(a){
   const now=crewModel().find(x=>x.id===a.id)
   const [mark,ways]=stand(a),word=now&&crew.view!=='map'?AGENT[now.state]+(a.may_start?' · next on '+a.runs_on:''):ways,state=el('p',word);state.className='state '+mark
   out.push(state,el('p',a.why+'.'),el('p',a.duty),...(now&&crew.view==='map'?[facts(agentFacts(now))]:[]),facts([['Provider',a.provider],['Second choice',a.fallback||'none, it waits'],['Group',a.part==='staff'?'main staff':'experiment'],['Share of the week',a.part==='staff'?a.share_pct+'%, about '+(+(a.used_pct||0).toFixed(1))+'% used':'spare only'],['Topic',(crew.data.topics||[]).find(t=>t.id===a.topic)?.name||'Unassigned'],['Limit',limitOf(a.provider)],
    ['Jobs so far',Object.entries(a.jobs).map(([p,n])=>p+' × '+n).join(', ')||'none']]))
   if(overview.identity.scopes.includes('owner')){const n=action((a.enabled?'Switch off ':'Switch on ')+a.name,async()=>{await api('crew/'+a.id+'/switch',{revision:a.revision,enabled:!a.enabled});crew.back='switch'});n.key='switch';out.push(n,press('Change '+a.name,()=>crewFormBox.children[0].open_for(a),'change'))}
   if(overview.identity.scopes.includes('task'))out.push(press('Give '+a.name+' a job',()=>giveBox.children[0].open_for(a),'give'))
   out.push(...jobList(a.id),runList(a),...waysList(a))
  }else if(n)out.push(el('p',n.kind==='owner'?'You. You accept finished work.':n.kind==='atlas'?'The program on the server. It hands out the jobs and keeps every record. It uses no AI.':'Checks that name no agent, such as one made by hand.'))
  const mine=n?links(key):[]
  out.push(el('h3','Talks with'),...mine.map(l=>press(called(l.between.find(x=>x!==key))+' · '+many(l.messages,'message')+' · last '+moment(l.last_at_epoch),()=>pickOn(pairKey(l)),pairKey(l))),...(mine.length?[]:[el('p',crew.wait?'Loading…':'Nobody in this period.')]))
 }
 out.splice(1,0,back);redraw(talkBox,out)
}
function forgetAgents(){
 lostAgents();Object.assign(crew,{pick:null,topics:[],tasks:[],model:null,view:'topics',find:{text:'',state:'',topic:''},said:'',back:'',wait:false})
 for(const n of Object.values(sieve)){n.value=n.said='';if(n!==sieve.text)n.replaceChildren()}
 period.value='Last 7 days';crewNote.textContent=findNote.textContent=''
 for(const b of [topicBox,crewMap,talkBox,crewFormBox,giveBox,waysBox])b.replaceChildren()
}
