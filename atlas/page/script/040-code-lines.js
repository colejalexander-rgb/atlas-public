// Lines of code over time (LOC-01). Counted when Atlas was built, or sent by the reader from main. Nothing here reads Git.
const codeFolds=new Set()
const codeDay=t=>new Date(t*1000).toLocaleDateString(undefined,{day:'numeric',month:'short',year:'numeric'})
const atTime=t=>new Date(t*1000).toLocaleString(undefined,{day:'numeric',month:'short',year:'numeric',hour:'numeric',minute:'2-digit'})
function codeFold(title,...nodes){const d=el('details','');d.append(el('summary',title),...nodes);d.open=codeFolds.has(title);d.ontoggle=()=>{d.open?codeFolds.add(title):codeFolds.delete(title)};return d}
// One line, stepping at each merge. Time runs across by date, and the count starts at zero.
function codeChart(trend){
 const W=600,H=150,first=trend[0][0],span=Math.max(1,trend.at(-1)[0]-first),peak=Math.max(1,...trend.map(p=>p[1]))
 const unit=10**Math.floor(Math.log10(peak)),top=Math.ceil(peak/unit)*unit
 const x=t=>(W*(t-first)/span).toFixed(1),y=n=>(H-H*n/top).toFixed(1)
 const line='M'+x(first)+' '+y(trend[0][1])+trend.slice(1).map(([t,n])=>'H'+x(t)+'V'+y(n)).join('')
 const plot=drawing('svg',{viewBox:'0 0 '+W+' '+H,preserveAspectRatio:'none',role:'img',tabindex:'0','aria-label':'Lines of code from '+codeDay(first)+' to '+codeDay(trend.at(-1)[0])+'. Arrow keys read each point.'})
 const cursor=drawing('line',{class:'loc-cursor',x1:W,x2:W,y1:0,y2:H,visibility:'hidden'})
 plot.append(...[0,.5,1].map(f=>drawing('line',{class:'loc-grid',x1:0,x2:W,y1:H*f,y2:H*f})),
  drawing('path',{class:'loc-wash',d:line+'V'+H+'H0Z'}),drawing('path',{class:'loc-line',d:line}),cursor)
 const read=el('p',''),say=i=>atTime(trend[i][0])+' · '+trend[i][1].toLocaleString()+' lines'
 let at=trend.length-1
 const show=i=>{at=Math.max(0,Math.min(trend.length-1,i));read.textContent=say(at);cursor.setAttribute('x1',x(trend[at][0]));cursor.setAttribute('x2',x(trend[at][0]));cursor.setAttribute('visibility','visible')}
 read.textContent=say(at);read.ariaLive='polite'
 plot.onpointermove=plot.onpointerdown=e=>{const box=plot.getBoundingClientRect(),t=first+span*(e.clientX-box.left)/box.width;show(trend.findLastIndex(p=>p[0]<=t))}
 plot.onkeydown=e=>{const to={ArrowLeft:at-1,ArrowRight:at+1,Home:0,End:trend.length-1}[e.key];if(to!==undefined){e.preventDefault();show(to)}}
 const frame=el('div',''),ends=el('div',''),high=el('small',top.toLocaleString()),half=el('small',(top/2).toLocaleString())
 frame.className='loc';half.className='half';frame.append(plot,high,half)
 ends.className='row';ends.append(el('small',codeDay(first)),el('small',codeDay(trend.at(-1)[0])))
 return [frame,ends,read]
}
// Where the figures come from: the reader's last count of main, or the one made with this copy.
function codeFrom(data){
 if(data.checked!=null)return (Date.now()/1000-data.checked>3600?'GitHub has not been checked since '+atTime(data.checked)+'.':'Follows main on GitHub, last checked '+atTime(data.checked)+'.')+(data.built?' This copy of Atlas runs revision '+data.built+'.':'')
 return data.recorded?'This copy could not count its own history, so these are the figures recorded on '+codeDay(data.read)+'.':'Counted '+atTime(data.read)+', when this copy of Atlas was built.'
}
// Where the lines go (LOC-01 v4): each area's share, its lines now and how it grew, drawn to its own height.
function codeAreas(data){
 const {areas,split,trend}=data
 if(!areas?.length||split?.length!==trend.length)return []
 const now=split.at(-1),all=now.reduce((a,b)=>a+b,0),docs=now[areas.indexOf('Documentation')]||0
 const first=trend[0][0],span=Math.max(1,trend.at(-1)[0]-first),dates=codeDay(first)+' to '+codeDay(trend.at(-1)[0])
 const rows=areas.map((name,i)=>{
  const top=Math.max(1,...split.map(p=>p[i])),x=t=>(600*(t-first)/span).toFixed(1),y=n=>(32-32*n/top).toFixed(1)
  const line='M'+x(first)+' '+y(split[0][i])+split.slice(1).map((p,k)=>'H'+x(trend[k+1][0])+'V'+y(p[i])).join('')
  const plot=drawing('svg',{viewBox:'0 0 600 32',preserveAspectRatio:'none',role:'img','aria-label':name+', '+dates+', from '+split[0][i].toLocaleString()+' to '+now[i].toLocaleString()+' lines'})
  plot.append(drawing('path',{class:'loc-wash',d:line+'V32H0Z'}),drawing('path',{class:'loc-line',d:line}))
  const row=item(name,now[i].toLocaleString()+' lines · '+(all?(100*now[i]/all).toFixed(1):'0.0')+'%'),frame=el('div','')
  frame.className='loc small';frame.append(plot);row.append(frame)
  return [now[i],row]
 }).filter(([n])=>n).sort((a,b)=>b[0]-a[0]).map(([,row])=>row)
 const grid=Object.assign(el('div',''),{className:'areas'});grid.append(...rows)
 return [el('h3','Where the lines go'),
  el('p','Shares of '+all.toLocaleString()+' lines: the code above and '+docs.toLocaleString()+' lines of documentation. Each line runs from '+dates+' and is drawn to its own height.'),
  grid,
  el('p','A file is sorted by where it is kept, and tests are counted together. Settings and data files are not counted. Your records are not in the code, so databases have no row: the code that stores them counts with its area.')]
}
function codeView(data){
 if(!Array.isArray(data?.trend?.[0])||!Array.isArray(data.rows))return []
 const trend=data.trend,total=trend.at(-1)[1],percent=(n,d)=>d?(100*n/d).toFixed(1)+'%':'—'
 const big=el('strong',total.toLocaleString()+' lines');big.className='big'
 const utcDay=d=>new Date(d+'T00:00:00Z').toLocaleDateString(undefined,{day:'numeric',month:'short',year:'numeric',timeZone:'UTC'})
 const daily=(data.days||[]).map(([d,n],i,all)=>item(utcDay(d),n.toLocaleString(),i?(n<all[i-1][1]?'−':'+')+Math.abs(n-all[i-1][1]).toLocaleString()+' that day':'')).reverse()
 return [el('h2','Lines of code'),big,
  el('p','Revision '+data.revision+' of '+atTime(data.at)+'. '+codeFrom(data)),
  ...codeChart(trend),
  el('p','Physical lines of Python, JavaScript, HTML, CSS, shell and PowerShell, with tests and blank lines.'+(data.joined?' Up to '+codeDay(data.joined)+' the history comes from the private archive.':'')+(data.areas?.length?' Documentation is counted only in the breakdown below.':'')),
  ...codeAreas(data),
  codeFold('Lines by day (UTC)',...daily),
  codeFold('By model',el('p','Estimates from the credit on each pull request. Removed counts deletions made by that model. Retained is how much of its own work remains.'),
   ...data.rows.map(([name,added,removed,left])=>item(name,percent(left,total),
    left.toLocaleString()+' remaining · '+added.toLocaleString()+' added · '+removed.toLocaleString()+' removed · '+percent(left,added)+' retained')))]
}
