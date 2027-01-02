// A follow-up with what is needed to act on it: how late, for whom, how far it got and what is still open.
function followUp(when,d){
 return item(when+d.title,d.date,(d.days_late>0?many(d.days_late,'day')+' late · ':'')+d.company+' · '+(d.stage==='found'?'not applied yet':d.stage),d.open?.length?'Settle first: '+d.open.join(', '):'')
}
// The goal the made-up shifts are held against, in cents an hour. What the pay was short of it, with the driving cost and tolls of that shift.
const GOAL=2500
const shortOf=s=>Math.ceil(GOAL*s.minutes100/6000)+s.vehicleCents+s.tollCents-s.payCents
function shiftRow(s){
 const short=shortOf(s),slow=s.payCents*6000<GOAL*s.minutes100,costs='driving cost '+usd(s.vehicleCents)+(s.tollCents?' and tolls '+usd(s.tollCents):'')
 const row=item(s.date+' · '+s.app,usd(s.spendableCents),'Paid '+usd(s.payCents)+' · '+many(s.miles100/100,'mile')+' · '+many(s.minutes100/100,'minute')+' · '+usd(s.hourlyCents)+' an hour',
  short>0?usd(short)+' short of '+usd(GOAL)+' an hour. '+(slow?'The pay was too low for the time, before '+costs+'.':'The pay covered the time. Then '+costs+' took it below.'):'Met '+usd(GOAL)+' an hour.')
 const sum=el('details','');sum.append(el('summary','How it adds up'),el('p',usd(s.payCents)+' paid, less '+costs+', leaves '+usd(s.preTaxCents)+' for '+many(s.minutes100/100,'minute')+'. That is '+usd(s.hourlyCents)+' an hour. After setting money aside for tax, '+usd(s.spendableCents)+' is left to spend.'))
 row.append(sum)
 return row
}
const BILLS=['missing','differs','upcoming','paid']
const keepApp=name=>{try{localStorage.atlasApp=name}catch{}}
async function loadApps(){
 const current=session
 appsBox.replaceChildren(el('p','Loading the app pages…'))
 let a
 try{a=await api('apps')}catch(e){if(current===session)appsBox.replaceChildren(el('p','The app pages are unavailable. '+e.message));return}
 if(current!==session||appsLoaded)return
 appsLoaded=true
 const owner=overview.identity.scopes.includes('owner'),j=a.jobs,g=a.gigcheck,f=a.finance,r=f.reconciliation,late=(f.bills||[]).filter(b=>['missing','differs'].includes(b.status)),pages={
  'Job Search':owner?[jobDay,allJobs]:[facts([['Tracked',j.tracked],['Applied',j.applied],['Overdue on '+j.as_of,j.overdue.length],['Due today',j.due_today.length]]),
   ...j.overdue.map(d=>followUp('Overdue: ',d)),...j.due_today.map(d=>followUp('Due today: ',d)),...(j.due.length?[]:[el('p','No follow-ups are due by '+j.as_of+'.')]),
   ...j.list.map(x=>item(x.title,x.score==null?x.lane:x.lane+' · '+x.score,x.company+' · '+x.stage+' · '+(x.salary_max==null?'pay unknown':usd(x.salary_min*100)+' to '+usd(x.salary_max*100)),x.profiles?.length?'Fits: '+x.profiles.join(', '):'Fits no saved profile',[...x.reasons,...x.warnings].join(', '))),
   ...(j.weeks||[]).map(w=>item('Week of '+w.week_of,w.rate_pct+'% answered',w.answered+' of '+many(w.applications,'application')))],
  'GigCheck':owner?[gigBox]:[facts([['Spendable',usd(g.totals.spendableCents)],['Before reserve',usd(g.totals.preTaxCents)],['Reserved',usd(g.totals.reserveCents)],['Per hour, before reserve',usd(g.totals.hourlyCents)],['Shifts below '+usd(GOAL)+' an hour',g.shifts.filter(s=>shortOf(s)>0).length+' of '+g.shifts.length]]),
   el('h3','Finished shifts'),...g.shifts.map(shiftRow),forecastForm()],
  // What needs a look comes first: a bill with a problem, then whether the cash lasts. The entries behind it come last.
  'Finance':owner?[finTabs,bankLine,finBox,finSet]:[...(r.difference?[el('p','The bank reports '+usd(r.reported_ending)+', which is '+usd(Math.abs(r.difference))+(r.difference>0?' less':' more')+' than the entries add up to.')]:[]),...(f.bills?.length?[el('h3','Bills on '+f.as_of),el('p',late.length?many(late.length,'bill needs','bills need')+' a look: '+late.map(b=>b.name).join(', ')+'.':'No bill needs a look.'),
    ...[...f.bills].sort((a,b)=>BILLS.indexOf(a.status)-BILLS.indexOf(b.status)).map(b=>item(b.name+' · due '+b.due,b.status,usd(b.cents)+(b.paid_cents!=null?' · paid '+usd(b.paid_cents)+' on '+b.paid_on:b.status==='missing'?' · no payment found in the bank entries':'')))]:[]),
   ...(f.runway?[el('h3','Will the cash last'),item('Cash runway',f.runway.runway_days==null?'over '+f.runway.horizon_days+' days':many(f.runway.runway_days,'day'),'Lowest balance '+usd(f.runway.lowest_cents)+(f.runway.first_shortfall?' · short on '+f.runway.first_shortfall.date+' for '+f.runway.first_shortfall.bill:'')),
    item('Gig profit against the monthly target',f.gig.pct+'%',usd(f.gig.actual_cents)+' of '+usd(f.gig.target_cents))]:[]),
   item('Sample loan',f.loan.months+' months',usd(f.loan.interest)+' interest. With $100 extra a month: '+f.loan_extra.months+' months and '+usd(f.loan_extra.interest)+' interest.'),
   el('h3','Bank entries'),facts([['Calculated balance',usd(r.calculated_ending)],['Reported balance',usd(r.reported_ending)],['Difference',usd(r.difference)]]),...f.transactions.map(t=>item(t.description,usd(t.amount),t.date))]}
 if(owner)pages.Burble=[burBox]
 if(owner)pages.Food=[foodBox]
 if(owner)pages.Shopping=[buyBox]
 if(owner)pages['Income experiments']=[incomeBox]
 const row=el('div',''),page=el('div','')
 row.id='apps';row.className='tabs';row.role='group';row.ariaLabel='Apps'
 const show=name=>{appOpen=name;showFrame();if(dock.open)turnDock();been();for(const b of row.children)b.ariaCurrent=String(b.textContent===name);const own=owner&&name;gig.shown=own==='GigCheck';hunt.shown=own==='Job Search';fin.shown=own==='Finance';bur.shown=own==='Burble';income.shown=own==='Income experiments';eat.shown=own==='Food';buy.shown=own==='Shopping';samples.hidden=owner;page.replaceChildren(appHead(name),...(own?[]:[el('p','Sample data. Only the owner’s sign-in shows the real records.')]),...pages[name]);if(fin.shown){drawFinTabs();loadBank();return loadFin()}if(bur.shown)return loadBur();if(eat.shown){drawFood();return loadFood()}if(buy.shown){drawBuy();return loadBuy()}if(income.shown){drawIncome();return loadIncome()}if(hunt.shown){drawHunt();drawJobs();drawOwner();loadFetch();return Promise.all([loadHunt(),loadJobs(),loadOwner()])}if(gig.shown){if(!gig.data)drawGig();return loadGig()}}
 // GigCheck joins the row once it holds a shift, and leaves the others where they are.
 offerApps=()=>{
  const names=Object.keys(pages).filter(n=>!overview.apps||overview.apps.includes(n)),had=[...row.children],chosen=had.find(b=>b.ariaCurrent==='true')?.textContent
  if(names.join()===had.map(b=>b.textContent).join())return
  row.replaceChildren(...names.map(name=>{const b=withIcon(el('button',name));b.ariaCurrent=String(name===chosen);b.onclick=()=>{const held=row.contains?.(document.activeElement);trail.app=null;showFlap('');keepApp(name);show(name);if(held)$('#apps-open').focus({preventScroll:true})};return b}))
  // The app that is being gone to, else the one used last, so that no other app is read first. The browser keeps that one name.
  if(names.includes(chosen)||!names.length)return
  const going=trail.app?.name,wanted=names.includes(going)
  let last='';try{last=localStorage.atlasApp}catch{}
  if(wanted)keepApp(going)
  show(wanted?going:names.includes(last)?last:names[0])
 }
 appsBox.replaceChildren(row,page)
 offerApps()
}
// The agents of the open app, in place (ORB-14). The app under or beside them is not drawn again, so it keeps its place and what is typed.
const dock=$('#dock'),wideDock=globalThis.matchMedia?.('(min-width:1150px)'),side={topic:'',data:null,why:'',said:'',asked:0},dockList=el('div',''),dockTopic=el('select',''),dockNote=el('p','')
dockNote.role='status'
// The bar names the app. The page keeps a heading for a screen reader.
function appHead(name){const h=el('h2',name);h.className='app-name';return h}
const topicOf=name=>side.data?.topics?.find(t=>t.name===name)?.id??''
function openDock(){
 if(dock.open||tab!=='Apps'||!tabs.includes('Agents'))return
 showFlap('')
 const h=el('h2','Agents'),x=el('button','Close'),head=el('div',''),l=el('label','Topic'),all=el('button','Open all agents');h.id='dock-title';h.tabIndex=-1;head.className='row';x.type=all.type='button';x.onclick=shutDock;all.onclick=()=>goTo('Agents')
 head.append(h,x);dockTopic.className='field';dockTopic.onchange=()=>{side.topic=dockTopic.value;drawDock()};l.append(dockTopic)
 dock.replaceChildren(head,l,dockNote,dockList,all);side.topic=null;side.said='';dockList.replaceChildren(el('p','Loading agents…'))
 layDock();been();if(side.data)turnDock();return loadDock()
}
// Making room moves the lines of the app. What was at the top of the screen stays there.
function layDock(){
 const top=[...appsBox.querySelectorAll('.host,.item,.row,h3,p')].find(n=>{const b=n.getBoundingClientRect();return b.height&&b.top>=0}),was=top?.getBoundingClientRect().top,moved=scrollY>0
 document.body.classList.toggle('docked',true);wideDock?.matches?dock.show():dock.showModal();markDock()
 if(top&&moved&&wideDock?.matches)scrollBy(0,top.getBoundingClientRect().top-was)
}
// The Agents section can come or go while an app is open.
function mendHead(){if(dock.open&&!tabs.includes('Agents'))shutDock();showFrame();if(tab==='Apps'&&document.activeElement===document.body)focusTab()}
function markDock(){$('#dock-open').ariaExpanded=String(!!dock.open)}
function hideDock(){
 side.asked++;if(dock.open)dock.close();document.body.classList.toggle('docked',false);markDock()
}
function shutDock(){if(!dock.open)return;const y=scrollY,top=[...appsBox.querySelectorAll('.host,.item,.row,h3,p')].find(n=>{const b=n.getBoundingClientRect();return b.height&&b.top>=0}),was=top?.getBoundingClientRect().top;hideDock();if(top&&y>0&&wideDock?.matches)scrollBy(0,top.getBoundingClientRect().top-was);been();if(document.activeElement===document.body||document.activeElement?.closest('#tabs'))$('#dock-open')?.focus({preventScroll:true})}
dock.onclose=()=>{if(!dock.open&&document.body.classList.contains('docked'))hideDock();been()}
dock.onclick=e=>{const b=dock.getBoundingClientRect();if(e.target===dock&&!wideDock?.matches&&(e.clientX<b.left||e.clientY<b.top))shutDock()}
// The same panel changes from beside to over when the window does.
wideDock?.addEventListener?.('change',()=>{if(!dock.open)return;const held=dock.contains(document.activeElement)&&document.activeElement;trail.quiet++;dock.close();layDock();if(find.open){const from=words.selectionStart,to=words.selectionEnd;find.close();find.showModal();words.focus();words.setSelectionRange(from,to)}else if(held)held.focus({preventScroll:true});trail.quiet--})
function turnDock(){side.topic=topicOf(appOpen);drawDock()}
async function loadDock(){
 const current=session,mine=++side.asked,old=()=>current!==session||mine!==side.asked||!dock.open
 readDay(['features'],()=>dock.open&&drawDock())
 try{const d=await api('crew/map?days=1',undefined,false,10);if(old())return;side.data=d;side.why='';if(side.topic===null)side.topic=topicOf(appOpen)}
 catch(e){if(old())return;side.data=null;side.why=e.message}
 drawDock()
}
function drawDock(){
 if(!dock.open||!overview)return
 if(!side.data){side.said='';dockNote.textContent='';if(side.why){const again=el('button','Try again');again.type='button';again.onclick=()=>{dock.querySelector('h2').focus({preventScroll:true});loadDock()};const held=dockList.contains(document.activeElement);dockList.replaceChildren(el('p','The agents are unavailable. '+side.why),again);if(held)dock.querySelector('h2').focus({preventScroll:true})}return}
 const agents=dayModel(new Date(),side.data.nodes.filter(n=>n.agent).map(n=>n.agent)).agents.filter(a=>a.id),topics=[...(side.data.topics||[]).map(t=>[t.id,t.name]),['none','Unassigned']]
 if(!topics.some(([id])=>id===side.topic))topics.unshift([side.topic||'',appOpen])
 const g=AtlasToday.group(agents,side.data.topics||[],{topic:side.topic||'?'})[0],mine=g?.agents||[],name=topics.find(([id])=>id===side.topic)?.[1]||appOpen,said=JSON.stringify([topics,side.topic,name,mine])
 if(said===side.said)return
 side.said=said;const held=dockList.contains(document.activeElement)&&document.activeElement.key
 dockTopic.replaceChildren(...topics.map(([id,t])=>option(id,t)));dockTopic.value=side.topic||''
 dockNote.textContent=mine.length?many(mine.length,'agent')+'.'+aiNote():''
 dockList.replaceChildren(...(mine.length?mine.map(a=>{const card=agentCard(a),b=card.children[0].children[0];card.className=card.className.replace(' here','');b.ariaPressed=null;b.onclick=()=>goAgent(a.id);b.ariaLabel=a.name+', open in Agents';return card}):[el('h3',side.topic==='none'?'None':'Not configured'),el('p',side.topic==='none'?'Every agent has a topic.':'No agent works on '+name+'. Nothing is set up or started by itself.')]))
 if(held)([...dockList.querySelectorAll('button')].find(n=>n.key===held)||dock.querySelector('h2')).focus({preventScroll:true})
}
function forgetApps(){appsLoaded=false;offerApps=null;for(const b of [appsBox,sampleBox,samples])b.replaceChildren()}
function forgetDock(){
 hideDock();Object.assign(side,{topic:'',data:null,why:'',said:''});dockNote.textContent=''
 for(const b of [dock,dockList,dockTopic])b.replaceChildren()
}
