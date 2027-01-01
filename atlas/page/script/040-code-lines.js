// Lines of code over time (LOC-01). Counted when Atlas was built, or sent by the reader from main. Nothing here reads Git.
const codeFolds=new Set()
const codeDay=t=>new Date(t*1000).toLocaleDateString(undefined,{day:'numeric',month:'short',year:'numeric'})
const atTime=t=>new Date(t*1000).toLocaleString(undefined,{day:'numeric',month:'short',year:'numeric',hour:'numeric',minute:'2-digit'})
const shortDay=t=>new Date(t*1000).toLocaleDateString(undefined,{day:'numeric',month:'short'})
function codeFold(title,...nodes){const d=el('details','');d.append(el('summary',title),...nodes);d.open=codeFolds.has(title);d.ontoggle=()=>{d.open?codeFolds.add(title):codeFolds.delete(title)};return d}
// What was chosen on the chart. The page is rebuilt every 30 seconds, so the choices live out here.
const codePick={view:'Stacked',by:'Areas',range:'All',across:'Time',off:new Set(['Documentation']),marks:new Set(['Milestones','Big merges','Days']),win:null,at:null}
// A colour follows the area, never its rank. Tests, documentation and what is not sorted are greys.
const codeAreaTones={'Atlas core':1,'Job Search':2,'Finance':3,'Tools and setup':4,'Food':5,'Income experiments':6,'Burble':7,'GigCheck':8,'Tests':'t','Documentation':'d','Not sorted yet':'d'}
// One entry for each point of the trend: its lines by area and by model, and the merge there.
function codePoints(data){
 const named=(names,row)=>Object.fromEntries(names.map((n,i)=>[n,row[i]]))
 const areas=data.areas?.length&&data.split?.length===data.trend.length
 const points=data.trend.map(([t,n],i)=>({t,a:areas?named(data.areas,data.split[i]):{'All code':n},m:data.held?.[i]?.length?named(data.models,data.held[i]):null,merge:data.merges?.[i]?.[2]?data.merges[i]:null}))
 // A model takes the next colour when it first appears, so a new one does not repaint the others.
 const tones={'Initial imports':'t',Unknown:'d'};let next=1
 for(const p of points)for(const name in p.m||{})if(p.m[name]&&!(name in tones))tones[name]=next<9?next++:'t'
 const order=Object.keys(codeAreaTones)
 return {points,areas:areas?[...data.areas].sort((a,b)=>order.indexOf(a)-order.indexOf(b)).map(n=>[n,codeAreaTones[n]||'t']):[['All code',1]],models:(data.models||[]).map(n=>[n,tones[n]||'t'])}
}
const mergeName=m=>(m[0]?'#'+m[0]+' ':'')+(m[1]||'Merge')+(m[2]>1?' and '+(m[2]-1)+' more':'')
const signed=n=>(n<0?'−':'+')+Math.abs(n).toLocaleString()
// The next round figure above, for the top of the scale.
function codeTop(v){const u=10**Math.floor(Math.log10(Math.max(1,v)));return [1,1.5,2,2.5,3,4,5,6,8,10].find(m=>m*u>=v)*u}
function codeChart(data){
 const S=codePick,all=codePoints(data),root=el('div','');root.className='lc'
 const first=all.points.findIndex(p=>p.m),byModel=first>=0
 let wide=ws?.clientWidth||600
 const button=(label,pressed,press,key=label)=>{const b=el('button',label);b.type='button';if(pressed!=null)b.ariaPressed=String(pressed);b.setAttribute('data-key',key);b.onclick=()=>{press();draw()};return b}
 const seg=(label,key,options)=>{const g=el('div','');g.className='seg';g.setAttribute('role','group');g.setAttribute('aria-label',label)
  g.append(...options.map(o=>button(o,S[key]===o,()=>{S[key]=o;S.at=null;if(key==='range'||key==='by')S.win=null;if(key==='by'&&!S.range)S.range='All';if(key==='by')S.off=new Set(o==='Areas'?['Documentation']:[])},key+o)));return g}
 const dot=tone=>{const i=el('i','');i.className='dot s'+tone;return i}
 const group=(cls,...nodes)=>{const n=el('div','');n.className=cls;n.append(...nodes);return n}
 const read=el('p',''),above=el('div',''),below=el('div','');read.className='read';read.ariaLive='polite';root.append(above,read,below)
 function draw(){
  const held=root.contains?.(document.activeElement)&&document.activeElement.getAttribute('data-key')
  if(!byModel)S.by='Areas'
  const areas=S.by==='Areas',pool=areas?all.points:all.points.slice(first),src=p=>(areas?p.a:p.m)||{},kinds=areas?all.areas:all.models
  const names=kinds.filter(([n])=>!S.off.has(n)&&pool.some(p=>src(p)[n]))
  const total=p=>names.reduce((sum,[n])=>sum+(src(p)[n]||0),0)
  const end=pool.at(-1).t,from=S.win?S.win[0]:S.range==='All'?pool[0].t:end-(S.range==='3 days'?3:1)*86400,b=S.win?S.win[1]:end
  const list=pool.slice(Math.max(0,pool.findLastIndex(p=>p.t<=from))).filter(p=>p.t<=b),a=Math.max(from,pool[0].t),n=list.length
  const now=S.at==null?n-1:Math.min(S.at,n-1),at=list[now]
  // The figure at the point read, and how far it moved across what is shown.
  const big=el('strong',total(at).toLocaleString()+' lines');big.className='big'
  const moved=el('p',signed(total(at)-total(list[0]))+' since '+shortDay(a))
  const head=group('head',group('',big,moved),seg('View','view',['Total','Stacked','Share','Lanes','Daily']))
  const choices=group('choices',...byModel?[seg('Split by','by',['Areas','Models'])]:[],seg('Range','range',['All','3 days','24 hours']),seg('Across','across',['Time','Merges']))
  // The plot is drawn at its real size, so its words are not stretched.
  const W=Math.max(280,wide),roomy=W>560,L=roomy?46:34,R=roomy?14:8,H=roomy?330:250,T=22,B=22,w=W-L-R,h=H-T-B
  const tx=(t,i)=>S.across==='Time'?L+w*(t-a)/Math.max(1,b-a):L+w*i/Math.max(1,n-1)
  const xs=list.map((p,i)=>Math.max(L,tx(p.t,i)))
  const plot=drawing('svg',{width:W,height:H,viewBox:'0 0 '+W+' '+H,tabindex:'0',role:'img','data-key':'plot','aria-label':'Lines of code from '+codeDay(a)+' to '+codeDay(b)+'. Arrow keys read each point.'})
  const add=(tag,set,into=plot)=>{const q=drawing(tag,set);into.append(q);return q}
  const word=(x,y,text,set={},into=plot)=>{add('text',{x,y,...set},into).textContent=text}
  const short=v=>Math.abs(v)>=1000?+(v/1000).toFixed(1)+'k':String(Math.round(v))
  const edge=S.across==='Time'||n<2?W-R:xs[n-1]
  const step=f=>'M'+xs[0]+' '+f(0)+xs.slice(1).map((x,k)=>'H'+x+'V'+f(k+1)).join('')+'H'+edge
  const grid=(y,text)=>{add('line',{class:'grid',x1:L,x2:W-R,y1:y,y2:y});word(L-6,y+4,text,{'text-anchor':'end'})}
  const flat=S.view!=='Lanes'&&S.view!=='Daily',share=S.view==='Share',bigs=[]
  let body=plot
  if(S.view==='Daily'){
   plot.removeAttribute?.('tabindex');plot.setAttribute('aria-label','Lines added and removed, '+codeDay(a)+' to '+codeDay(b))
   const size=b-a<=3*86400?3*3600:86400,zone=new Date().getTimezoneOffset()*60,slotOf=t=>Math.floor((t-zone)/size),bars=new Map()
   list.forEach((p,i)=>{if(!i)return;const sum=bars.get(slotOf(p.t))||{};for(const [name] of names)sum[name]=(sum[name]||0)+(src(p)[name]||0)-(src(list[i-1])[name]||0);bars.set(slotOf(p.t),sum)})
   const part=sign=>Math.max(0,...[...bars.values()].map(s=>Object.values(s).reduce((x,v)=>x+Math.max(0,sign*v),0)))
   const up=codeTop(part(1)),down=part(-1),low=down>up*.04?codeTop(down):0,Y=v=>T+h*(up-v)/(up+low)
   for(const v of [up,up/2,0,...low?[-low]:[]])grid(Y(v),short(v))
   const start=slotOf(a),each=w/(slotOf(b)-start+1),bar=Math.max(2,Math.min(56,each-4))
   let k=0
   for(const [slot,sum] of bars){
    const x=L+each*(slot-start)+(each-bar)/2;let over=0,under=0
    for(const [name,tone] of names){const v=sum[name]||0;if(!v)continue;const top=v>0?Y(over+v):Y(under),tall=Math.abs(Y(0)-Y(v));if(v>0)over+=v;else under+=v
     add('title',{},add('rect',{class:'fill s'+tone,x,y:top,width:bar,height:Math.max(0,tall-(tall>3?1.5:0))})).textContent=name+' '+signed(v)}
    if(each>34)word(x+bar/2,Y(over)-5,signed(Math.round(over+under)),{'text-anchor':'middle',class:'val'})
    const when=new Date((slot*size+zone)*1000)
    if(k++%Math.max(1,Math.ceil(48/each))===0)word(x+bar/2,H-6,size<86400?when.toLocaleTimeString(undefined,{hour:'numeric'}):shortDay(when/1000),{'text-anchor':'middle'})
   }
  }else if(S.view==='Lanes'){
   body=group('lanes',...names.map(([name,tone])=>{
    const values=list.map(p=>src(p)[name]||0),top=Math.max(1,...values),f=i=>38-36*values[i]/top,line='M0 '+f(0)+values.slice(1).map((v,i)=>'H'+600*(xs[i+1]-L)/w+'V'+f(i+1)).join('')+'H'+600*(edge-L)/w
    const q=drawing('svg',{viewBox:'0 0 600 40',preserveAspectRatio:'none','aria-hidden':'true'});add('path',{class:'wash s'+tone,d:line+'V40H0Z'},q);add('path',{class:'edge s'+tone,d:line},q)
    const value=src(at)[name]||0
    return group('lane',group('cap',dot(tone),el('span',name),el('b',value.toLocaleString()),el('small',signed(value-values[0]))),q)}))
  }else{
   const top=share?100:codeTop(Math.max(1,...list.map(total))),y=v=>T+h-h*v/top
   for(const f of [0,.25,.5,.75,1])grid(y(f*top),share?f*100+'%':short(f*top))
   if(S.view==='Total'){const line=step(i=>y(total(list[i])));add('path',{class:'wash total',d:line+'V'+y(0)+'H'+xs[0]+'Z'});add('path',{class:'edge total',d:line})}
   else{let base=list.map(()=>0)
    for(const [name,tone] of names){
     const up=list.map((p,i)=>base[i]+(src(p)[name]||0)*(share?100/Math.max(1,total(p)):1)),under=base
     let back='';for(let i=n-1;i>=0;i--)back+=(i===n-1?'':'H'+xs[i+1])+'V'+y(under[i])
     add('title',{},add('path',{class:'band s'+tone,d:step(i=>y(up[i]))+back+'H'+xs[0]+'Z'})).textContent=name
     if(roomy&&y(under[n-1])-y(up[n-1])>17)word(W-R-6,(y(up[n-1])+y(under[n-1]))/2+4,name.replace('Claude ',''),{'text-anchor':'end',class:'in'})
     base=up
    }}
   if(S.marks.has('Days')){const d=new Date(a*1000);d.setHours(24,0,0,0)
    let last=-99,named=-99
    for(let t=d/1000;t<b;t+=86400){const i=list.findIndex(p=>p.t>=t),x=S.across==='Time'?tx(t):xs[i];if(x===undefined||x-last<12)continue
     last=x;add('line',{class:'day',x1:x,x2:x,y1:T,y2:T+h})
     if(x-named<48)continue
     named=x;const right=x>W-40;word(right?x-4:x+4,H-6,shortDay(t),right?{'text-anchor':'end'}:{})}}
   else{word(L,H-6,shortDay(a));word(W-R,H-6,shortDay(b),{'text-anchor':'end'})}
   if(S.marks.has('Milestones')&&!share){let next=(Math.floor(total(list[0])/10000)+1)*10000,last=-99
    list.forEach((p,i)=>{const v=total(p);if(v<next)return;const mark=Math.floor(v/10000)*10000,x=xs[i];next=mark+10000
     if(x-last>30){add('path',{class:'flag',d:'M'+x+' '+y(v)+'v-15h6l-2 4 2 4h-6'});word(x+8,y(v)-9,mark/1000+'k',{class:'val'});last=x}})}
   // The five merges that moved the shown lines most, numbered in the order they came.
   bigs.push(...list.map((p,i)=>[i&&p.merge?total(p)-total(list[i-1]):0,i]).filter(q=>q[0]).sort((p,q)=>Math.abs(q[0])-Math.abs(p[0])).slice(0,5).sort((p,q)=>p[1]-q[1]))
   if(S.marks.has('Big merges')){const spots=[]
    bigs.forEach(([d,i],k)=>{const x=xs[i];let yy=share?T+12:Math.min(T+h-10,y(total(list[i]))+14)
     while(spots.some(p=>Math.abs(p[0]-x)<18&&Math.abs(p[1]-yy)<18))yy+=18
     spots.push([x,yy])
     const pin=add('g',{class:'pin'});add('circle',{cx:x,cy:yy,r:8},pin);word(x,yy+3.5,String(k+1),{'text-anchor':'middle'},pin);add('title',{},pin).textContent=mergeName(list[i].merge)+' ('+signed(d)+')'
     pin.onclick=()=>{S.at=i;draw()}})}
   if(areas&&byModel&&a<all.points[first].t&&b>all.points[first].t&&data.joined){const x=S.across==='Time'?tx(all.points[first].t):xs[list.findIndex(p=>p.m)];add('line',{class:'join',x1:x,x2:x,y1:T-6,y2:T+h});word(x+5,T-9,'public history begins')}
   add('line',{class:'cursor',x1:xs[now],x2:xs[now],y1:T,y2:T+h})
   if(!share)add('circle',{class:'here',cx:xs[now],cy:y(total(at)),r:4})
   const read=i=>{if(i!==S.at){S.at=i;draw()}}
   const under=e=>read(Math.max(0,xs.findLastIndex(x=>x<=e.clientX-plot.getBoundingClientRect().left+1)))
   plot.onpointerdown=under;plot.onpointermove=e=>{if(e.pointerType==='mouse')under(e)}
   plot.onkeydown=e=>{const to={ArrowLeft:now-1,ArrowRight:now+1,Home:0,End:n-1}[e.key];if(to!==undefined){e.preventDefault();read(Math.max(0,Math.min(n-1,to)))}}
  }
  // The whole history, small. A drag across it zooms, and each tick under it is a merge.
  const t0=pool[0].t,t1=end,bx=t=>L+w*(t-t0)/Math.max(1,t1-t0),peak=Math.max(1,...pool.map(total))
  const strip=drawing('svg',{width:W,height:46,viewBox:'0 0 '+W+' 46',class:'strip',role:'img','aria-label':'The whole history. Drag across it to zoom.'})
  add('path',{class:'mini',d:'M'+L+' 30'+pool.map(p=>'H'+bx(p.t)+'V'+(30-28*total(p)/peak)).join('')+'V30Z'},strip)
  const change=pool.map((p,i)=>i&&p.merge?Math.abs(total(p)-total(pool[i-1])):0),most=Math.max(1,...change)
  pool.forEach((p,i)=>{if(p.merge)add('line',{class:'tick',x1:bx(p.t),x2:bx(p.t),y1:46,y2:44-11*Math.sqrt(change[i]/most)},strip)})
  add('rect',{class:'sel',x:bx(a),y:1,width:Math.max(3,bx(b)-bx(a)),height:29,rx:3},strip)
  let down=null
  const time=e=>t0+(t1-t0)*Math.max(0,Math.min(1,(e.clientX-strip.getBoundingClientRect().left-L)/w))
  strip.onpointerdown=e=>{down=time(e);strip.setPointerCapture(e.pointerId)}
  strip.onpointerup=e=>{if(down==null)return;const u=time(e),p=Math.min(down,u),q=Math.max(down,u);S.win=q-p>(t1-t0)*.02?[p,q]:null;S.range=S.win?'':'All';down=null;S.at=null;draw()}
  const marks=group('choices',el('small','Markers'),...['Milestones','Big merges','Days'].map(k=>button(k,S.marks.has(k),()=>S.marks.has(k)?S.marks.delete(k):S.marks.add(k))))
  // What is under the cursor.
  read.textContent=(atTime(at.t)+' · '+total(at).toLocaleString()+' lines'+(at.merge?' · '+mergeName(at.merge)+(now?' ('+signed(total(at)-total(list[now-1]))+')':''):''))
  // The legend is the filter. Each row hides its part, and "only" leaves it alone.
  const have=kinds.filter(([name])=>pool.some(p=>src(p)[name])).sort((p,q)=>(src(at)[q[0]]||0)-(src(at)[p[0]]||0))
  const largest=Math.max(1,...have.map(([name])=>src(at)[name]||0)),sum=Math.max(1,total(at))
  const rows=have.map(([name,tone])=>{
   const value=src(at)[name]||0,off=S.off.has(name),row=el('button','');row.type='button';row.className='main';row.ariaPressed=String(!off);row.setAttribute('data-key','row'+name)
   const meter=el('i','');meter.className='meter s'+tone;meter.style.width=100*value/largest+'%'
   row.append(dot(tone),el('span',name),el('b',value.toLocaleString()),el('small',off?'hidden':(100*value/sum).toFixed(1)+'%'),meter)
   const credit=!areas&&data.rows.find(r=>r[0]===name)
   if(credit){const [,added,removed,left]=credit,note=el('small',added.toLocaleString()+' added · '+removed.toLocaleString()+' removed · '+(added?(100*left/added).toFixed(1):'0')+'% retained');note.className='credit';row.append(note)}
   row.onclick=()=>{off?S.off.delete(name):S.off.add(name);draw()}
   const solo=button('only',null,()=>{S.off=new Set(have.map(x=>x[0]).filter(x=>x!==name))},'only'+name);solo.className='only';solo.setAttribute('aria-label','Only '+name)
   const chip=group('chip'+(off?' off':''),row,solo);return chip})
  const preset=(label,hide)=>button(label,S.off.size===hide.length&&hide.every(x=>S.off.has(x)),()=>S.off=new Set(hide))
  const presets=group('choices',el('small','Show'),...areas?[preset('Code only',['Documentation']),preset('Code and docs',[]),preset('Apps only',['Documentation','Tests','Atlas core','Tools and setup'])]:[preset('Everything',[]),preset('Models only',['Initial imports','Unknown','Mixed'])])
  const list5=bigs.length&&S.marks.has('Big merges')?el('ol',''):null
  list5?.append(...bigs.map(([d,i])=>{const li=el('li',''),go=button(mergeName(list[i].merge)+' · '+signed(d),null,()=>S.at=i,'big'+i);li.append(go);return li}))
  above.textContent='';below.textContent=''
  above.append(head,choices,body,strip,el('small','Drag the strip to zoom.'+(pool.some(p=>p.merge)?' Each tick under it is a merge, taller for a bigger one.':'')),
   ...flat?[marks]:[])
  below.append(presets,group('chips',...rows),...list5?[codeFold('Biggest merges in view',list5)]:[],
   ...areas?[]:[el('p','Estimates from the credit on each pull request. Removed counts deletions made by that model. Retained is how much of its own work remains.')])
  if(held)root.querySelector?.('[data-key="'+CSS.escape(held)+'"]')?.focus({preventScroll:true})
 }
 draw()
 if(globalThis.ResizeObserver)new ResizeObserver(([box])=>{const width=Math.round(box.contentRect.width);if(width&&width!==wide){wide=width;draw()}}).observe(root)
 return root
}
// Where the figures come from: the reader's last count of main, or the one made with this copy.
function codeFrom(data){
 if(data.checked!=null)return (Date.now()/1000-data.checked>3600?'GitHub has not been checked since '+atTime(data.checked)+'.':'Follows main on GitHub, last checked '+atTime(data.checked)+'.')+(data.built?' This copy of Atlas runs revision '+data.built+'.':'')
 return data.recorded?'This copy could not count its own history, so these are the figures recorded on '+codeDay(data.read)+'.':'Counted '+atTime(data.read)+', when this copy of Atlas was built.'
}
function codeView(data){
 if(!Array.isArray(data?.trend?.[0])||!Array.isArray(data.rows))return []
 const utcDay=d=>new Date(d+'T00:00:00Z').toLocaleDateString(undefined,{day:'numeric',month:'short',year:'numeric',timeZone:'UTC'})
 const daily=(data.days||[]).map(([d,n],i,all)=>item(utcDay(d),n.toLocaleString(),i?signed(n-all[i-1][1])+' that day':'')).reverse()
 return [el('h2','Lines of code'),
  el('p','Revision '+data.revision+' of '+atTime(data.at)+'. '+codeFrom(data)),
  codeChart(data),
  // A count from an older reader has no model at each point, so the chart cannot split by model. The totals still show.
  ...data.held?[]:[codeFold('By model',...data.rows.map(([name,added,removed,left])=>item(name,data.trend.at(-1)[1]?(100*left/data.trend.at(-1)[1]).toFixed(1)+'%':'—',left.toLocaleString()+' remaining · '+added.toLocaleString()+' added · '+removed.toLocaleString()+' removed · '+(added?(100*left/added).toFixed(1)+'%':'—')+' retained')))],
  el('p','Physical lines of Python, JavaScript, HTML, CSS, shell and PowerShell, with tests and blank lines, and documentation where it is shown.'+(data.joined?' Up to '+codeDay(data.joined)+' the history comes from the private archive.':'')+' A file is sorted by where it is kept. Settings, data files and your records are not counted.'),
  codeFold('Lines by day (UTC)',...daily)]
}
