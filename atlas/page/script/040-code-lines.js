// Lines of code over time (LOC-01). Counted when Atlas was built, or sent by the reader from main. Nothing here reads Git.
const codeFolds=new Set()
const codeDay=t=>new Date(t*1000).toLocaleDateString(undefined,{day:'numeric',month:'short',year:'numeric'})
const atTime=t=>new Date(t*1000).toLocaleString(undefined,{day:'numeric',month:'short',year:'numeric',hour:'numeric',minute:'2-digit'})
const shortDay=t=>new Date(t*1000).toLocaleDateString(undefined,{day:'numeric',month:'short'})
function codeFold(title,...nodes){const d=el('details','');d.append(el('summary',title),...nodes);d.open=codeFolds.has(title);d.ontoggle=()=>{d.open?codeFolds.add(title):codeFolds.delete(title)};return d}
// What was chosen on the chart. The page is rebuilt every 30 seconds, so the choices live out here.
// win is the stretch zoomed to, was the range it was zoomed from, and at the point read.
const codePick={open:false,options:false,view:'Stacked',by:'Areas',range:'All',was:'All',across:'Time',off:new Set(['Documentation']),marks:new Set(['Milestones','Big merges','Days']),win:null,at:null}
const codeRanges={'24 hours':1,'3 days':3,'7 days':7,'30 days':30,All:0}
// Zooming keeps the range it started from, so that Reset can go back to it. A stretch as wide as the whole history is no zoom.
function codeZoom(p,q,t0,t1,least){
 const S=codePick,span=Math.max(Math.min(least,t1-t0),q-p);S.at=null
 if(span>=(t1-t0)*.999){S.win=null;S.range='All';return}
 const from=Math.max(t0,Math.min(t1-span,(p+q-span)/2))
 if(!S.win&&S.range)S.was=S.range
 S.win=[from,from+span];S.range=''
}
// A place along the plot counts seconds, or merges when the points are placed one after another.
const codeAlong=(times,t)=>{const i=times.findLastIndex(v=>v<=t);return i<0?0:i>=times.length-1?times.length-1:i+(t-times[i])/Math.max(1,times[i+1]-times[i])}
const codeAtAlong=(times,u)=>{const i=Math.max(0,Math.min(times.length-1,Math.floor(u)));return times[i]+(u-i)*((times[i+1]??times[i])-times[i])}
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
 // Short writes the ranges as 24h and 7d, so that they share a phone's line with Options. Their names stay whole.
 const seg=(label,key,options,short)=>{const g=el('div','');g.className='seg';g.setAttribute('role','group');g.setAttribute('aria-label',label)
  g.append(...options.map(o=>{const n=button(short?o.replace(/ hours| days/,m=>m[1]):o,S[key]===o,()=>{S[key]=o;S.at=null;if(key==='range'||key==='by')S.win=null;if(key==='by'&&!S.range)S.range='All';if(key==='by')S.off=new Set(o==='Areas'?['Documentation']:[])},key+o);if(short)n.setAttribute('aria-label',o);return n}));return g}
 const dot=tone=>{const i=el('i','');i.className='dot s'+tone;return i}
 const group=(cls,...nodes)=>{const n=el('div','');n.className=cls;n.append(...nodes);return n}
 // The stage stays when the drawing inside it is made again, so a drag goes on across redraws. The text of a point lies on it, by the pointer.
 const read=el('p',''),above=el('div',''),below=el('div',''),stage=el('div',''),shown=el('div',''),band=el('div','');read.className='read';read.ariaLive='polite';stage.className='stage';band.className='band-pick';band.hidden=true
 stage.setAttribute('tabindex','-1');stage.append(shown,band,read);root.append(above,stage,below)
 // Set by draw: the times of what is drawn, how a point is read and where a pointer is on it.
 let view=null,moving=0
 const redraw=()=>{if(moving)return;moving=(globalThis.requestAnimationFrame||(f=>(f(),0)))(()=>{moving=0;draw()})}
 const along=()=>{const {times,a,b}=view;return S.across==='Time'?[a,b,times[0],times.at(-1),3600]:[codeAlong(times,a),codeAlong(times,b),0,times.length-1,2]}
 // Both ends of a stretch in places along the plot, turned back into times.
 const zoom=(p,q)=>{const [,,first,last,least]=along(),time=u=>S.across==='Time'?u:codeAtAlong(view.times,u),span=Math.max(Math.min(least,last-first),q-p),from=Math.max(first,Math.min(last-span,(p+q-span)/2))
  span>=(last-first)*.999?codeZoom(view.times[0],view.times.at(-1),view.times[0],view.times.at(-1),0):codeZoom(time(from),time(from+span),view.times[0],view.times.at(-1),0)}
 // Where a pointer is on the plot, from 0 at its left edge to 1 at its right.
 const part_=(x,box=view.box())=>Math.max(0,Math.min(1,(x-box.left)/Math.max(1,box.width)))
 // The place under a share of the width. Daily stands its bars in whole slots, which reach past the window at both ends.
 const place=(k,p,q)=>{if(!view.slots)return p+(q-p)*k;const t=view.slots[0]+(view.slots[1]-view.slots[0])*k;return S.across==='Time'?t:codeAlong(view.times,t)}
 const fingers=new Map()
 let drag=null,pinch=null
 const done=()=>{drag=null;band.hidden=true}
 stage.onpointerdown=e=>{
  if(!view||e.button>0||!view.within(e.target))return
  const box=view.box(e.target);fingers.set(e.pointerId,e.clientX)
  if(fingers.size===2){const [x,y]=[...fingers.values()],[p,q]=along();done();pinch={box,apart:Math.max(20,Math.abs(x-y)),mid:place(part_((x+y)/2,box),p,q),span:q-p};for(const id of fingers.keys())stage.setPointerCapture?.(id);return}
  const [p,q,first,last]=along()
  drag={box,id:e.pointerId,x:e.clientX,y:e.clientY,p,q,pans:q-p<(last-first)*.999,moved:false}
 }
 stage.onpointermove=e=>{
  if(e.pointerType==='mouse'&&!e.buttons&&drag){fingers.delete(e.pointerId);done()}
  if(fingers.has(e.pointerId))fingers.set(e.pointerId,e.clientX)
  if(pinch){
   if(fingers.size<2)return
   const [x,y]=[...fingers.values()],span=pinch.span*pinch.apart/Math.max(20,Math.abs(x-y)),at=part_((x+y)/2,pinch.box),from=pinch.mid-span*at
   zoom(from,from+span);redraw();return
  }
  if(drag?.id===e.pointerId){
   if(!drag.moved&&Math.abs(e.clientX-drag.x)<6)return
   if(!drag.moved){drag.moved=true;S.at=null;view.point();stage.setPointerCapture?.(e.pointerId)}
   if(drag.pans){const by=(drag.x-e.clientX)/Math.max(1,drag.box.width)*(drag.q-drag.p);zoom(drag.p+by,drag.q+by);redraw()}
   else{const left=stage.getBoundingClientRect().left,one=Math.max(drag.box.left,Math.min(drag.x,e.clientX)),two=Math.min(drag.box.left+drag.box.width,Math.max(drag.x,e.clientX));band.hidden=false;band.style.left=one-left+'px';band.style.width=Math.max(0,two-one)+'px'}
   return
  }
  if(e.pointerType==='mouse'&&view?.within(e.target))view.read(e)
 }
 stage.onpointerup=e=>{
  fingers.delete(e.pointerId)
  if(pinch){if(!fingers.size)pinch=null;return}
  if(drag?.id!==e.pointerId)return
  const d=drag;done()
  if(!d.moved){if(e.pointerType!=='mouse')view.read(e,true)}
  else if(!d.pans){const from=part_(d.x,d.box),to=part_(e.clientX,d.box);zoom(place(Math.min(from,to),d.p,d.q),place(Math.max(from,to),d.p,d.q));draw()}
 }
 // The browser takes a finger that goes up or down the page, to scroll it.
 stage.onpointercancel=e=>{fingers.delete(e.pointerId);if(!fingers.size)pinch=null;done()}
 stage.onpointerleave=e=>{if(e.pointerType==='mouse'&&!drag?.moved&&S.at!=null){S.at=null;view?.point()}}
 // The wheel zooms around the pointer, and sideways it moves along. Turned down on the whole history, it scrolls the page as anywhere else.
 stage.addEventListener?.('wheel',e=>{
  if(!view||!view.within(e.target))return
  const [p,q,first,last,least]=along(),step=e.deltaMode===1?16:1,dx=(e.shiftKey&&!e.deltaX?e.deltaY:e.deltaX)*step,dy=(e.shiftKey?0:e.deltaY)*step,whole=q-p>=(last-first)*.999
  const sideways_=Math.abs(dx)>Math.abs(dy),chosen=e.ctrlKey||e.metaKey||stage.contains(document.activeElement)
  // A page being scrolled past must not be caught: zooming takes a press on the graph first, or Ctrl, which a trackpad's pinch sends.
  if(sideways_?whole:!chosen||(dy>0?whole:q-p<=least*1.001))return
  e.preventDefault()
  const box=view.box(e.target)
  if(sideways_){const by=dx/Math.max(1,box.width)*(q-p);zoom(p+by,q+by)}
  else{const at=place(part_(e.clientX,box),p,q),k=Math.exp(Math.max(-100,Math.min(100,dy))*.004);zoom(at-(at-p)*k,at+(q-at)*k)}
  redraw()
 },{passive:false})
 function draw(){
  const held=root.contains?.(document.activeElement)&&document.activeElement.getAttribute('data-key'),ring=held&&document.activeElement.matches?.(':focus-visible')
  if(!byModel)S.by='Areas'
  const areas=S.by==='Areas',pool=areas?all.points:all.points.slice(first),src=p=>(areas?p.a:p.m)||{},kinds=areas?all.areas:all.models
  const names=kinds.filter(([n])=>!S.off.has(n)&&pool.some(p=>src(p)[n]))
  const total=p=>names.reduce((sum,[n])=>sum+(src(p)[n]||0),0)
  const end=pool.at(-1).t,days=codeRanges[S.range],from=S.win?S.win[0]:days?end-days*86400:pool[0].t,b=S.win?Math.min(end,S.win[1]):end
  const list=pool.slice(Math.max(0,pool.findLastIndex(p=>p.t<=from))).filter(p=>p.t<=b),a=Math.max(from,pool[0].t),n=list.length
  const now=S.at==null?n-1:Math.min(S.at,n-1),at=list[now],last=list[n-1]
  // The figure at the point read, and how far it moved across what is shown.
  const big=el('strong',total(at).toLocaleString()+' lines');big.className='big'
  const moved=el('p',signed(total(at)-total(list[0]))+' since '+shortDay(a))
  const head=group('head',group('',big,moved))
  const more=button('Options',null,()=>S.options=!S.options);more.ariaExpanded=String(S.options)
  const reset=S.win?button('Reset zoom',null,()=>{S.win=null;S.range=S.was;S.at=null},'reset'):null
  const row1=group('choices',seg('View','view',['Total','Stacked','Share','Lanes','Daily']),seg('Range','range',Object.keys(codeRanges),wide<500),more,...reset?[reset]:[])
  // The plot is drawn at its real size, so its words are not stretched.
  const W=Math.max(280,wide),roomy=W>560,L=roomy?46:34,R=roomy?14:8,H=roomy?330:250,T=22,B=22,w=W-L-R,h=H-T-B
  const tx=(t,i)=>S.across==='Time'?L+w*(t-a)/Math.max(1,b-a):L+w*i/Math.max(1,n-1)
  const xs=list.map((p,i)=>Math.max(L,tx(p.t,i)))
  const plot=drawing('svg',{width:W,height:H,viewBox:'0 0 '+W+' '+H,tabindex:'0',role:'img','data-key':'plot','aria-label':'Lines of code from '+codeDay(a)+' to '+codeDay(b)+'. Arrow keys read each point, plus and minus zoom.'})
  const add=(tag,set,into=plot)=>{const q=drawing(tag,set);into.append(q);return q}
  const word=(x,y,text,set={},into=plot)=>{add('text',{x,y,...set},into).textContent=text}
  const short=v=>Math.abs(v)>=1000?+(v/1000).toFixed(1)+'k':String(Math.round(v))
  const edge=S.across==='Time'||n<2?W-R:xs[n-1]
  const step=f=>'M'+xs[0]+' '+f(0)+xs.slice(1).map((x,k)=>'H'+x+'V'+f(k+1)).join('')+'H'+edge
  const grid=(y,text)=>{add('line',{class:'grid',x1:L,x2:W-R,y1:y,y2:y});word(L-6,y+4,text,{'text-anchor':'end'})}
  const flat=S.view!=='Lanes'&&S.view!=='Daily',share=S.view==='Share',bigs=[]
  let body=plot,spot=null,lanes=[],slots=null
  if(S.view==='Daily'){
   plot.removeAttribute?.('tabindex');plot.setAttribute('aria-label','Lines added and removed, '+codeDay(a)+' to '+codeDay(b))
   const size=b-a<=3*86400?3*3600:86400,zone=new Date().getTimezoneOffset()*60,slotOf=t=>Math.floor((t-zone)/size),bars=new Map()
   list.forEach((p,i)=>{if(!i)return;const sum=bars.get(slotOf(p.t))||{};for(const [name] of names)sum[name]=(sum[name]||0)+(src(p)[name]||0)-(src(list[i-1])[name]||0);bars.set(slotOf(p.t),sum)})
   const part=sign=>Math.max(0,...[...bars.values()].map(s=>Object.values(s).reduce((x,v)=>x+Math.max(0,sign*v),0)))
   const up=codeTop(part(1)),down=part(-1),low=down>up*.04?codeTop(down):0,Y=v=>T+h*(up-v)/(up+low)
   for(const v of [up,up/2,0,...low?[-low]:[]])grid(Y(v),short(v))
   const start=slotOf(a),each=w/(slotOf(b)-start+1),bar=Math.max(2,Math.min(56,each-4))
   slots=[start*size+zone,(slotOf(b)+1)*size+zone]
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
    const own=el('b',value.toLocaleString()),change_=el('small',signed(value-values[0])),cursor=add('line',{class:'cursor',x1:600*(xs[now]-L)/w,x2:600*(xs[now]-L)/w,y1:0,y2:40},q)
    lanes.push(i=>{const v=values[i],x=600*(xs[i]-L)/w;own.textContent=v.toLocaleString();change_.textContent=signed(v-values[0]);cursor.setAttribute('x1',x);cursor.setAttribute('x2',x)})
    return group('lane',group('cap',dot(tone),el('span',name),own,change_),q)}))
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
   if(S.marks.has('Days')&&b-a>=2*86400){const d=new Date(a*1000);d.setHours(24,0,0,0)
    let last=-99,named=-99
    for(let t=d/1000;t<b;t+=86400){const i=list.findIndex(p=>p.t>=t),x=S.across==='Time'?tx(t):xs[i];if(x===undefined||x-last<12)continue
     last=x;add('line',{class:'day',x1:x,x2:x,y1:T,y2:T+h})
     const right=x>W-40;if(x-named<(right?90:48))continue
     named=x;word(right?x-4:x+4,H-6,shortDay(t),right?{'text-anchor':'end'}:{})}}
   if(!S.marks.has('Days')||b-a<2*86400){const end_=b-a<2*86400?atTime:shortDay;word(L,H-6,end_(a));word(W-R,H-6,end_(b),{'text-anchor':'end'})}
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
     pin.onclick=()=>point(i)})}
   if(areas&&byModel&&a<all.points[first].t&&b>all.points[first].t&&data.joined){const x=S.across==='Time'?tx(all.points[first].t):xs[list.findIndex(p=>p.m)];add('line',{class:'join',x1:x,x2:x,y1:T-6,y2:T+h});word(x+5,T-9,'public history begins')}
   const cursor=add('line',{class:'cursor',x1:xs[now],x2:xs[now],y1:T,y2:T+h}),here=share?null:add('circle',{class:'here',cx:xs[now],cy:y(total(at)),r:4})
   spot=i=>{cursor.setAttribute('x1',xs[i]);cursor.setAttribute('x2',xs[i]);here?.setAttribute('cx',xs[i]);here?.setAttribute('cy',y(total(list[i])))}
   plot.onkeydown=e=>{if(e.ctrlKey||e.metaKey||e.altKey)return;const i=S.at??n-1,to={ArrowLeft:i-1,ArrowRight:i+1,Home:0,End:n-1}[e.key];if(to!==undefined){e.preventDefault();point(Math.max(0,Math.min(n-1,to)))}
    else if('+=-'.includes(e.key)){e.preventDefault();const [p,q]=along(),mid=S.at==null?(p+q)/2:S.across==='Time'?list[i].t:codeAlong(pool.map(x=>x.t),list[i].t),half=(q-p)*(e.key==='-'?1:.25);zoom(mid-half,mid+half);draw()}}
   plot.onblur=()=>{if(plot.isConnected&&S.at!=null){S.at=null;view.point()}}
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
  strip.onpointerup=e=>{if(down==null)return;const u=time(e),p=Math.min(down,u),q=Math.max(down,u);q-p>(t1-t0)*.02?codeZoom(p,q,t0,t1,3600):codeZoom(t0,t1,t0,t1,0);down=null;draw()}
  const marks=group('choices',el('small','Markers'),...['Milestones','Big merges','Days'].map(k=>button(k,S.marks.has(k),()=>S.marks.has(k)?S.marks.delete(k):S.marks.add(k))))
  const options=S.options?group('options',...byModel?[seg('Split by','by',['Areas','Models'])]:[],seg('Across','across',['Time','Merges']),...flat?[marks]:[]):null
  // The legend is the filter. Each row hides its part, and "only" leaves it alone.
  // The rows keep the order of the end of what is shown, so they do not trade places while a point is read.
  const have=kinds.filter(([name])=>pool.some(p=>src(p)[name])).sort((p,q)=>(src(last)[q[0]]||0)-(src(last)[p[0]]||0))
  const largest=Math.max(1,...have.map(([name])=>src(at)[name]||0)),sum=Math.max(1,total(at)),figures=[]
  const rows=have.map(([name,tone])=>{
   const value=src(at)[name]||0,off=S.off.has(name),row=el('button','');row.type='button';row.className='main';row.ariaPressed=String(!off);row.setAttribute('data-key','row'+name)
   const meter=el('i','');meter.className='meter s'+tone;meter.style.width=100*value/largest+'%'
   const own=el('b',value.toLocaleString()),part=el('small',off?'hidden':(100*value/sum).toFixed(1)+'%')
   row.append(dot(tone),el('span',name),own,part,meter)
   figures.push([name,off,own,part,meter])
   const credit=!areas&&data.rows.find(r=>r[0]===name)
   if(credit){const [,added,removed,left]=credit,note=el('small',added.toLocaleString()+' added · '+removed.toLocaleString()+' removed · '+(added?(100*left/added).toFixed(1):'0')+'% retained');note.className='credit';row.append(note)}
   row.onclick=()=>{off?S.off.delete(name):S.off.add(name);draw()}
   const solo=button('only',null,()=>{S.off=new Set(have.map(x=>x[0]).filter(x=>x!==name))},'only'+name);solo.className='only';solo.setAttribute('aria-label','Only '+name)
   const chip=group('chip'+(off?' off':''),row,solo);return chip})
  const preset=(label,hide)=>button(label,S.off.size===hide.length&&hide.every(x=>S.off.has(x)),()=>S.off=new Set(hide))
  const presets=group('choices',el('small','Show'),...areas?[preset('Code only',['Documentation']),preset('Code and docs',[]),preset('Apps only',['Documentation','Tests','Atlas core','Tools and setup'])]:[preset('Everything',[]),preset('Models only',['Initial imports','Unknown','Mixed'])])
  const list5=bigs.length&&S.marks.has('Big merges')?el('ol',''):null
  list5?.append(...bigs.map(([d,i])=>{const li=el('li',''),go=button(mergeName(list[i].merge)+' · '+signed(d),null,()=>S.at=i,'big'+i);li.append(go);return li}))
  above.textContent='';shown.textContent='';below.textContent=''
  above.append(head,row1,...options?[options]:[])
  shown.append(body)
  below.append(strip,el('small',(S.view==='Lanes'?'':'Drag on the graph to '+(b-a<(t1-t0)*.999?'move along it':'zoom')+', or pinch. The wheel zooms after a click on it. ')+(pool.some(p=>p.merge)?'Each tick under the small graph is a merge, taller for a bigger one.':'')),
   presets,group('chips',...rows),...list5?[codeFold('Biggest merges in view',list5)]:[],
   ...areas?[]:[el('p','Estimates from the credit on each pull request. Removed counts deletions made by that model. Retained is how much of its own work remains.')])
  // Reading a point moves the line and changes words and figures. Nothing is drawn again.
  // The text of the point lies by the pointer, or by the point when the keyboard or a button reads it.
  function say(i,pointer){
   const p=list[i]
   if(S.at!=null||!read.textContent)read.textContent=atTime(p.t)+' · '+total(p).toLocaleString()+' lines'+(p.merge?' · '+mergeName(p.merge)+(i?' ('+signed(total(p)-total(list[i-1]))+')':''):'')
   read.className=S.at==null?'read':'read on'
   if(S.at==null)read.style.left=read.style.top=''
   if(S.at==null||!stage.getBoundingClientRect)return
   const frame=stage.getBoundingClientRect(),drawn_=shown.firstChild?.getBoundingClientRect?.()||frame,x=pointer?pointer[0]-frame.left:xs[i]*(drawn_.width/W),y=pointer?pointer[1]-frame.top:T+40
   const wide_=read.offsetWidth,tall=read.offsetHeight,left=x+14+wide_>frame.width?x-14-wide_:x+14
   read.style.left=Math.max(0,Math.min(frame.width-wide_,left))+'px';read.style.top=(y-tall-14>=0?y-tall-14:y+22)+'px'
  }
  function point(i=null,pointer){
   S.at=i;const to=i??n-1,p=list[to],whole=Math.max(1,total(p))
   spot?.(to);lanes.forEach(set=>set(to));say(to,pointer)
   big.textContent=total(p).toLocaleString()+' lines';moved.textContent=signed(total(p)-total(list[0]))+' since '+shortDay(a)
   const most_=Math.max(1,...have.map(([name])=>src(p)[name]||0))
   for(const [name,off,own,part,meter] of figures){const v=src(p)[name]||0;own.textContent=v.toLocaleString();part.textContent=off?'hidden':(100*v/whole).toFixed(1)+'%';meter.style.width=100*v/most_+'%'}
  }
  // The plot's own width in the window, which the words beside and under it do not count to. A lane has its own.
  const within=target=>S.view==='Lanes'?!!target?.closest?.('.lane svg'):!!target&&(target===plot||!!plot.contains?.(target))
  const boxOf=target=>{if(S.view==='Lanes'){const r=target.closest('.lane svg').getBoundingClientRect();return {left:r.left,width:r.width}}
   const r=plot.getBoundingClientRect(),k=r.width/W||1;return {left:r.left+L*k,width:w*k}}
  view={times:pool.map(p=>p.t),a,b,slots,within,box:target=>boxOf(target||(S.view==='Lanes'?shown.querySelector('.lane svg'):plot)),point,
   read:S.view==='Daily'?()=>{}:(e,tap)=>{if(e.target.closest?.('.pin'))return;const box=boxOf(e.target),px=L+w*Math.max(0,Math.min(1,(e.clientX-box.left)/Math.max(1,box.width)));const i=Math.max(0,xs.findLastIndex(x=>x<=px+1))
    // A second tap on the same point puts its text away.
    point(tap&&S.at===i?null:i,[e.clientX,e.clientY])}}
  say(now)
  if(S.at!=null&&stage.isConnected===false)globalThis.requestAnimationFrame?.(()=>say(now))
  if(held)(root.querySelector?.('[data-key="'+CSS.escape(held)+'"]')||root.querySelector?.('[data-key="rangeAll"]'))?.focus({preventScroll:true,focusVisible:!!ring})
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
 // Its own place on Development, under the tile that opens it (issue 223). It shows, and is drawn, only while it is open.
 const place=el('div',''),title=el('h2',''),press=el('button',''),inside=el('div','');press.type='button'
 const fill=()=>{press.ariaExpanded=String(codePick.open);place.className=codePick.open?'code-place':'code-place shut';sayOpen(codePick.open);inside.hidden=!codePick.open;inside.textContent=''
  if(codePick.open)inside.append(codeChart(data),
  el('p','Revision '+data.revision+' of '+atTime(data.at)+'. '+codeFrom(data)),
  // A count from an older reader has no model at each point, so the chart cannot split by model. The totals still show.
  ...data.held?[]:[codeFold('By model',...data.rows.map(([name,added,removed,left])=>item(name,data.trend.at(-1)[1]?(100*left/data.trend.at(-1)[1]).toFixed(1)+'%':'—',left.toLocaleString()+' remaining · '+added.toLocaleString()+' added · '+removed.toLocaleString()+' removed · '+(added?(100*left/added).toFixed(1)+'%':'—')+' retained')))],
  el('p','Physical lines of Python, JavaScript, HTML, CSS, shell and PowerShell, with tests and blank lines, and documentation where it is shown.'+(data.joined?' Up to '+codeDay(data.joined)+' the history comes from the private archive.':'')+' A file is sorted by where it is kept. Settings, data files and your records are not counted.'),
  codeFold('Lines by day (UTC)',...daily))}
 const figure=el('small',data.trend.at(-1)[1].toLocaleString()+' lines')
 press.append(el('span','Lines of code'),figure);title.append(press);place.append(title,inside);fill()
 press.onclick=()=>{codePick.open=!codePick.open;fill();if(codePick.open)place.scrollIntoView?.({block:'start'})}
 return [place]
}
