// One computer on Status: how it is now, its graphs, its uptime, its drive and its copies. MON-01.
const TIMES=[['10m','10 minutes','10 min'],['1h','1 hour','1 h'],['12h','12 hours','12 h'],['24h','24 hours','24 h'],['7d','7 days','7 d'],['30d','30 days','30 d'],['1y','1 year','1 y']]
const FINE=['10m','1h']      // made from what Atlas holds of its own readings, and drawn again every few seconds
const graphs=new Map(),graphAt=new Map()
let span='24h',graphAsks=0,hostsDrawn=null
const stamp=(t,short)=>new Date(t).toLocaleString([],short?{month:'short',day:'numeric'}:{month:'short',day:'numeric',hour:'numeric',minute:'2-digit'})
const lasted=s=>s<3600?many(Math.round(s/60),'min','min'):s<172800?many(Math.round(s/3600),'hour'):many(Math.round(s/86400),'day')
// A speed in the unit that fits it. The figures beside a graph have room for the letter alone.
function speed(v,short){
 const u=v>=1e9?3:v>=1e6?2:v>=1e3?1:0,n=v/1000**u
 return +n.toFixed(short?2:n<10?1:0)+(short?['','K','M','G'][u]:' '+['B','KB','MB','GB'][u]+'/s')
}
const figure=(v,unit)=>unit==='B/s'?speed(v):Math.round(v)+unit
// The figures at the foot and the head of a graph: round ones that hold what it shows, so that a small change can be seen.
// A share starts at nothing and shows at least a tenth. A temperature starts near its own lowest and shows at least ten degrees.
function plotScale(values,unit){
 const low=Math.min(...values),high=Math.max(...values)
 if(unit==='B/s')return [0,codeTop(Math.max(1e5,high))]      // at least 100 KB/s, so that a trickle does not look like a load
 if(unit==='%')return [0,Math.min(100,codeTop(Math.max(10,high)))]
 if(unit===' MB')return [0,codeTop(Math.max(10,high))]
 let from=Math.floor(low/5)*5,to=Math.ceil(high/5)*5
 if(to-from<10)to+=5
 if(to-from<10)from-=5
 return [from,to]
}
const plotY=(v,from,to)=>62-Math.min(1,Math.max(0,(v-from)/(to-from)))*58
// A graph between its figures and faint lines at the top and the middle, with the times under it. The figures are words beside
// the drawing, which is stretched to the tile's width and would stretch them with it.
function ruled(svg){
 const frame=el('div',''),side=el('div',''),axis=el('div',''),marks=[el('small',''),el('small',''),el('small','')]
 frame.className='plot-frame';side.className='plot-side';side.ariaHidden='true';side.append(...marks);axis.className='plot-axis'
 svg.append(drawing('line',{x1:0,x2:200,y1:4,y2:4,class:'plot-grid'}),drawing('line',{x1:0,x2:200,y1:33,y2:33,class:'plot-grid'}),drawing('line',{x1:0,x2:200,y1:62,y2:62,class:'plot-base'}))
 frame.append(side,svg)
 // Top, middle, foot. Written only when it differs, since the live graphs come here four times a second.
 const figures=(from,to,unit)=>[to,(from+to)/2,from].forEach((v,i)=>{const words=from==null?'':unit==='B/s'?speed(v,true):+v.toFixed(1)+(unit==='%'?'%':unit===' MB'?'':'°');if(marks[i].textContent!==words)marks[i].textContent=words})
 const times=words=>axis.replaceChildren(...words.map(w=>el('small',w)))
 return {frame,axis,figures,times}
}
// Clock times for hours, dates for days and months.
const axisTime=(t,of)=>new Date(t).toLocaleString([],of==='1y'?{month:'short',year:'numeric'}:of==='7d'||of==='30d'?{month:'short',day:'numeric'}:{hour:'numeric',minute:'2-digit'})
// A line over time. A stretch without readings is a break in it, never a zero. Pointing at it names the value there.
function graph(points,key,unit,note,of,missing){
 const W=200,H=64,seen=points.map((p,i)=>[i,p[key]]).filter(x=>x[1]!=null),box=el('div','')
 box.className='plot'
 if(!seen.length){box.append(el('small',missing));return box}
 const values=seen.map(s=>s[1]),[from,to]=plotScale(values,unit)
 const x=i=>(i/Math.max(1,points.length-1)*W).toFixed(1),y=v=>plotY(v,from,to).toFixed(1)
 const runs=[];seen.forEach(p=>{const run=runs[runs.length-1];if(run&&run[run.length-1][0]===p[0]-1)run.push(p);else runs.push([p])})
 const svg=drawing('svg',{viewBox:`0 0 ${W} ${H}`,preserveAspectRatio:'none',role:'img'})
 svg.ariaLabel=`${TIMES.find(s=>s[0]===of)[1]}: lowest ${figure(Math.min(...values),unit)}, highest ${figure(Math.max(...values),unit)}, drawn from ${figure(from,unit)} to ${figure(to,unit)}`
 const rule=ruled(svg);rule.figures(from,to,unit);rule.times([axisTime(points[0].at,of),axisTime(points[points.length>>1].at,of),'now'])
 for(const run of runs){
  const at=run.map(([i,v])=>x(i)+','+y(v)).join(' ')
  if(run.length===1)svg.append(drawing('line',{x1:x(run[0][0]),x2:x(run[0][0]),y1:y(run[0][1]),y2:y(run[0][1]),class:'plot-line plot-dot'}))
  else svg.append(drawing('polygon',{points:`${x(run[0][0])},${H-2} ${at} ${x(run[run.length-1][0])},${H-2}`,class:'plot-wash'}),drawing('polyline',{points:at,class:'plot-line'}))
 }
 const mark=drawing('line',{x1:-9,x2:-9,y1:0,y2:H,class:'plot-mark'});svg.append(mark)
 const said=note.textContent
 svg.onpointermove=svg.onpointerdown=e=>{
  const b=svg.getBoundingClientRect(),i=Math.round(Math.min(1,Math.max(0,(e.clientX-b.left)/b.width))*(points.length-1)),p=points[i]
  mark.setAttribute('x1',x(i));mark.setAttribute('x2',x(i));note.textContent=(FINE.includes(of)?new Date(p.at).toLocaleTimeString():stamp(p.at,of==='1y'))+': '+(p[key]==null?'no reading':figure(p[key],unit))
 }
 svg.onpointerleave=()=>{mark.setAttribute('x1',-9);mark.setAttribute('x2',-9);note.textContent=said}
 box.append(rule.frame,rule.axis)
 return box
}
function tile(name,now,history,key,unit){
 // Figures of another range than the chosen one are never drawn under its name.
 const of=span,right=history&&history.range===of,missing=history?.failed?'History unavailable':!right?'Loading…':history.elsewhere?'Only for the computer Atlas runs on':history.unsure?'Needs a current reading from this computer':FINE.includes(of)&&(key==='received'||key==='sent')?'Network program not installed or not running':FINE.includes(of)&&key==='disk'?'Changes too slowly. Pick 12 h or more':'No history yet'
 const box=el('div',''),points=right&&!(key==='disk'&&FINE.includes(of))&&history.points||[],peaks=points.map(p=>p[key+'_max']??p[key]).filter(v=>v!=null)
 // The scale follows the line, which is averages, or one busy moment would flatten the rest. A single reading above it is said so.
 const drawn=points.map(p=>p[key]).filter(v=>v!=null),peak=peaks.length?Math.max(...peaks):null
 const over=peak!=null&&drawn.length&&peak>plotScale(drawn,unit)[1]
 const note=el('small',peak!=null?'peak '+figure(peak,unit)+(over?', off scale':''):' '),big=el('strong',unit!=='B/s'?orUnknown(now,unit):now==null?'unknown':speed(now))
 box.className='tile';note.className='plot-note';box.append(el('small',name),big,note,graph(points,key,unit,note,of,missing))
 return box
}
// Thirty days as one strip. A day with no reading, a whole one and one with a gap differ in shade and height.
function uptimeBox(h){
 const box=el('div',''),head=el('div',''),strip=el('div','')
 box.className='panel';head.className='row';strip.className='uptime';strip.role='img'
 const kinds=h?.days||[]
 strip.ariaLabel=kinds.length?`Last 30 days: ${kinds.filter(k=>k==='up').length} days with readings throughout, ${kinds.filter(k=>k==='part').length} with gaps, ${kinds.filter(k=>k==='none').length} without any`:h?.failed?'History unavailable':'Loading'
 strip.append(...kinds.map(k=>{const i=el('i','');i.className=k;return i}))
 head.append(el('h3','Uptime, last 30 days'),el('small',h?.up_pct!=null?[h.up_pct+'% of hours up',many(h.restarts,'restart'),h.longest_gap_s?'longest gap '+lasted(h.longest_gap_s):'no gaps'].join(' · '):h?.failed?'History unavailable':'unknown'))
 box.append(head,strip)
 return box
}
const DRIVE_COUNTS=[['transfer_errors','Transfer errors'],['dropouts','Drive or USB trouble since start'],['reallocated','Replaced sectors'],['uncorrectable','Uncorrectable reads'],['timeouts','Timeouts']]
function lines(rows){
 const list=el('dl','');list.className='lines'
 for(const [k,v,bad] of rows){const pair=el('div',''),value=el('dd',v);if(bad)value.className='bad';pair.append(el('dt',k),value);list.append(pair)}
 return list
}
function monitorCard(h){
 const card=el('div',''),head=el('div',''),tiles=el('div',''),panels=el('div',''),g=graphs.get(h.id)||{},d=h.drive||{},rose=h.rose||[]
 card.className='host monitor';head.className='monitor-head';tiles.className='tiles';panels.className='panels'
 const up=h.uptime_s==null?null:lasted(h.uptime_s),condition=h.feed==='paused'?'paused':h.planned?h.condition+' (planned)':h.condition
 const title=el('h2',h.id+(h.simulated?' · sample data':''))
 head.append(title,el('p',[condition==='up'?'running':condition,'up '+orUnknown(up),'last contact '+ago(h.last_contact)].join(' · ')))
 tiles.append(tile('CPU',h.cpu_pct,g.now,'cpu','%'),tile('Memory',h.memory_pct,g.now,'memory','%'),tile('Temperature',h.temp_c,g.now,'temp',' °C'))
 // The last minutes show what the drives are doing in place of how full they are, which hardly moves in that time.
 // Only a figure of the last few steps is one of now.
 const newest=k=>g.now?.points?.slice(-3).findLast(p=>p[k]!=null)?.[k]
 if(FINE.includes(span)&&g.now?.range===span&&g.now.here)tiles.append(...[['Disk reads','read'],['Disk writes','write'],['Download','received'],['Upload','sent']].map(([name,key])=>tile(name,newest(key),g.now,key,'B/s')))
 else tiles.append(tile('Disk',h.disk_pct,g.now,'disk','%'))
 const drive=el('div',''),bar=el('div',''),fill=el('i',''),copies=el('div','')
 drive.className=copies.className='panel';bar.className='meter';fill.style.width=(h.disk_pct||0)+'%';bar.append(fill)
 drive.append(el('h3','Drive'),bar,lines([['Used',orUnknown(h.disk_pct,'%')],
  ...(h.drive?[['Drive temperature',orUnknown(d.temp_c,' °C'),d.temp_c>65],['Health',d.healthy==null?'unknown':d.healthy?'reports healthy':'reports failing',d.healthy===false],
   ...DRIVE_COUNTS.filter(([k])=>d[k]!=null).map(([k,name])=>[name,d[k]+(rose.includes(k)?' · risen today':''),rose.includes(k)])]:[['Health','not read']])]))
 const b=h.backup,off=b.status==='off'
 copies.append(el('h3','Copies and programs'),lines([
  ['Backup age',off?'not set up':b.age_hours==null?'unknown':many(b.age_hours,'hour')+(b.status==='healthy'?'':' ('+b.status+')'),!off&&b.status!=='healthy'],
  ['Restore test',off?'not set up':b.restore_verified?'passed'+(b.restore_at?' '+new Date(b.restore_at).toLocaleDateString():''):'not verified',!off&&!b.restore_verified],
  ...signInFact(h.backup),
  ...(h.power?[['Power',h.power==='battery'?'on battery':'on mains',h.power==='battery']]:[]),
  ...h.services.map(x=>[x.name,x.state,x.state!=='running'])]))
 panels.append(drive,copies)
 card.append(head,tiles,uptimeBox(g.month),panels)
 return card
}
// The range for every graph on the page. Made once, so a redraw keeps the keyboard on it.
const spanBar=el('div','')
spanBar.className='spans';spanBar.role='group';spanBar.ariaLabel='Time shown in the graphs'
spanBar.append(...TIMES.map(([key,name,short])=>{const b=el('button',short);b.ariaLabel=name;b.ariaPressed=String(key===span);b.onclick=()=>{span=key;for(const n of spanBar.children)n.ariaPressed=String(n===b);graphAt.clear();hostsDrawn?.draw();loadMonitor();loadHostUse()};return b}))
function drawHosts(cards){
 const held=[...spanBar.children].find(n=>n===document.activeElement)
 $('#hosts').replaceChildren(...(cards.some(c=>c.monitorId)?[spanBar]:[]),...cards)
 held?.focus?.({preventScroll:true})
}
// The graphs are asked for only while Status is open, and not more than twice a minute for the same range,
// or for the last minutes every few seconds. The month of the uptime strip is never asked for more than twice a minute.
async function loadMonitor(){
 if(tab!=='Status'||!hostsDrawn)return
 const current=session,mine=++graphAsks,of=span,fine=FINE.includes(of),want=hostsDrawn.sources.filter(h=>Date.now()-(graphAt.get(h.id)||0)>(fine?4000:25000))
 if(!want.length)return
 await Promise.all(want.map(async h=>{
  // No history is an answer. Anything else that went wrong is said to be so.
  const ask=r=>api('status/history?source='+encodeURIComponent(h.id)+'&range='+r,undefined,false,10).catch(e=>e.status===404?{range:r,points:[]}:{range:r,failed:true})
  const had=graphs.get(h.id),fresh=had&&!had.month?.failed&&Date.now()-had.monthAt<25000
  const [now,month]=await Promise.all([ask(of),of==='30d'||fresh?null:ask('30d')])
  if(current!==session||of!==span)return
  graphs.set(h.id,{now,month:of==='30d'?now:month||had.month,monthAt:month||of==='30d'?Date.now():had.monthAt});graphAt.set(h.id,Date.now())
 }))
 if(current===session&&mine===graphAsks)hostsDrawn.draw()
}
function forgetMonitor(){graphAsks++;graphs.clear();graphAt.clear();hostsDrawn=null;span='24h';for(const n of spanBar.children)n.ariaPressed=String(n.ariaLabel==='24 hours')}
// Not under a finger, a pointer on a graph or selected words, which a redraw would take away (LIVE-01).
const monitorHeld=()=>Date.now()-usedAt<1500||!!globalThis.getSelection?.()?.toString()||!!document.querySelector('#hosts .plot svg:hover')
setInterval(()=>{if(FINE.includes(span)&&credential&&!document.hidden&&!monitorHeld())loadMonitor()},5000)
