// What each service and container uses of the computer, on Status. SERV-06.
const USE_FIGURES=[['cpu','Processor','%'],['memory','Memory',' MB'],['disk','Disk','B/s'],['net','Network','B/s']]
const useBox=el('div',''),useRows=new Map()
let useAsks=0,useBy='memory',useData=null
const useCpu=v=>v==null?'unknown':v>0&&v<.1?'<0.1%':+v.toFixed(1)+'%'
const useMemory=v=>v==null?'unknown':v>=1e9?+(v/1e9).toFixed(1)+' GB':Math.round(v/1e6)+' MB'
// Graphs of the last minutes are not kept per service, so the shortest here is 12 hours.
const useRate=v=>v==null?'unknown':speed(v)
const useWords=r=>[useCpu(r.cpu),useMemory(r.memory),useRate(r.disk),useRate(r.net)]
const useSpan=()=>FINE.includes(span)?'12h':span
// One row of the table. Made once for each service, so a new reading leaves it open and keeps the keyboard on it.
function useRow(source,r){
 const id=source+' '+r.unit
 let row=useRows.get(id)
 if(!row){
  const box=el('details',''),top=el('summary',''),name=el('span',''),cells=USE_FIGURES.map(()=>el('span','')),graphs=el('div','')
  box.className='use-row';graphs.className='tiles';top.key=id;top.append(name,...cells);box.append(top,graphs)
  row={box,name,cells,graphs,of:'',at:0,source,unit:r.unit}
  box.ontoggle=()=>{if(box.open)useHistory(row)}
  useRows.set(id,row)
 }
 const words=r.name+(r.count>1?' ('+r.count+')':'')
 const said=useWords(r)
 for(const [node,text] of [[row.name,words],...row.cells.map((c,i)=>[c,said[i]])])if(node.textContent!==text)node.textContent=text
 if(row.box.open)useHistory(row)
 return row.box
}
async function useHistory(row){
 const of=useSpan(),current=session
 if(row.of===of&&Date.now()-row.at<55000||row.graphs.contains(document.querySelector('#hosts-use .plot svg:hover')))return
 row.of=of;row.at=Date.now()
 let h
 try{h=await api('status/units/history?source='+encodeURIComponent(row.source)+'&unit='+encodeURIComponent(row.unit)+'&range='+of,undefined,false,10)}catch{h=null;row.at=0}
 if(current!==session||row.of!==of)return
 row.graphs.replaceChildren(...USE_FIGURES.map(([key,title,unit])=>{
  const tile=el('div',''),note=el('small',title+', '+TIMES.find(t=>t[0]===of)[1]);tile.className='tile';note.className='plot-note'
  tile.append(note,graph(h?.points||[],key,unit,note,of,h?'No history yet':'History unavailable'))
  return tile
 }))
}
const USE_WAITS={stale:'Unknown: no current reading from this computer.',unsent:'Unknown: the program that reports from this computer does not send these figures. Copy linux/reporter.py to it again.'}
function drawHostUse(){
 const at=document.activeElement,held=useBox.contains?.(at)&&at,sorter=held&&held.closest('.use-head')&&held.ariaLabel,out=[]
 for(const c of useData?.computers||[]){
  const box=el('div','');box.className='panel use'
  box.append(el('h3','What uses '+c.source+(c.simulated?' · sample data':'')))
  if(c.state!=='ok'){box.append(el('p',USE_WAITS[c.state]));out.push(box);continue}
  const head=el('div','');head.className='use-head';head.append(el('span','Service'))
  for(const [key,title] of USE_FIGURES){
   const b=el('button',title);b.ariaPressed=String(useBy===key);b.ariaLabel='Largest '+title.toLowerCase()+' first';b.onclick=()=>{useBy=key;drawHostUse()};head.append(b)
  }
  const sorted=[...c.rows].sort((a,b)=>(b[useBy]??-1)-(a[useBy]??-1)||a.name.localeCompare(b.name))
  const total=el('div','');total.className='use-total';total.append(el('span','Whole computer'),...useWords(c.total).map(t=>el('span',t)))
  box.append(head,...sorted.map(r=>useRow(c.source,r)),useRow(c.source,c.rest),total,
   el('small','Processor is the share since the reading before, about a minute. Memory leaves out the file cache. Disk and network count both directions. On the network only containers can be told apart. They also count what stays on this computer, so Everything else there can read low, and is unknown where they pass what the cards carried. It also holds what a row shows as unknown. Job Search, Finance and the other apps run inside Atlas and cannot be told apart here. Containers running the same program share a row. A graph averages only the times something ran.'))
  out.push(box)
 }
 useBox.replaceChildren(...out)
 const again=sorter?[...useBox.querySelectorAll('.use-head button')].find(b=>b.ariaLabel===sorter):held
 again?.focus?.({preventScroll:true})
}
async function loadHostUse(){
 if(tab!=='Status'||!overview?.identity.scopes.includes('owner'))return
 const current=session,mine=++useAsks
 let d
 try{d=await api('status/units',undefined,false,10)}catch(e){if(current===session&&mine===useAsks){useData=null;useBox.replaceChildren(el('p','What each service uses is unavailable. '+e.message))}return}
 if(current!==session||mine!==useAsks)return
 useData=d;drawHostUse()
}
// Atlas cannot be reached, so an old table never stands as the one of now.
function lostHostUse(why){useAsks++;useData=null;useBox.replaceChildren(...(overview?.identity.scopes.includes('owner')?[el('p',why)]:[]))}
function forgetHostUse(){useAsks++;useData=null;useRows.clear();useBox.replaceChildren();useBy='memory'}
useBox.id='hosts-use'
