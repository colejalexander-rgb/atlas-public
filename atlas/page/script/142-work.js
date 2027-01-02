// Work done, by model (LOC-02): what each model's pull requests added and what became of it, for a week or a month.
// Counted with the lines of code (tools/loc.py). The page is rebuilt every 30 seconds, so the choices live out here.
const workPick={open:false,by:'week',from:null,shown:new Set()}
let workPlace=null
const makers=[['Anthropic',/^(Claude|Sonnet|Opus|Haiku|Fable|Anthropic)\b/i],['Google',/^(Gemini|Google)\b/i],['OpenAI',/^(GPT|Codex|OpenAI)\b/i]]
const workMaker=model=>makers.find(m=>m[1].test(model))?.[0]||'Provider unknown'
const utcDate=d=>new Date(d+'T00:00:00Z')
const workName=(by,start)=>by==='week'?'Week of '+utcDate(start).toLocaleDateString(undefined,{day:'numeric',month:'short',year:'numeric',timeZone:'UTC'}):utcDate(start).toLocaleDateString(undefined,{month:'long',year:'numeric',timeZone:'UTC'})
// Whether the 7 days in which a line of the period can still be replaced are not over yet.
function workOpen(by,start,counted){
 const end=utcDate(start)
 by==='week'?end.setUTCDate(end.getUTCDate()+7):end.setUTCMonth(end.getUTCMonth()+1)
 return counted*1000<end.getTime()+7*86400000
}
function workModel([model,prs,added,still,tests,replaced],open){
 const row=el('details',''),head=el('summary','');row.open=workPick.shown.has(model)
 row.ontoggle=()=>{row.open?workPick.shown.add(model):workPick.shown.delete(model)}
 head.append(el('strong',model),el('small',many(prs,'pull request','pull requests')+' · '+still.toLocaleString()+' lines still there · tokens unknown'))
 row.append(head,
  item('App code',still.toLocaleString()+' still there',added.toLocaleString()+' added'),
  item('Tests',tests.toLocaleString()+' still there'),
  item('Replaced within 7 days',replaced.toLocaleString()+(added?' · '+(100*replaced/added).toFixed(1)+'%':''),(open?'so far, ':'')+'of the app lines added'))
 return row
}
function workBody(data){
 const S=workPick,root=el('div','');root.className='lc work'
 const button=(label,press,pressed)=>{const b=el('button',label);b.type='button';if(pressed!=null)b.ariaPressed=String(pressed);b.setAttribute('data-key','work'+label);b.onclick=()=>{press();draw()};return b}
 function draw(){
  const held=root.contains?.(document.activeElement)&&document.activeElement.getAttribute('data-key')
  const periods=data.work[S.by],found=periods.findIndex(p=>p[0]===S.from),at=found<0?periods.length-1:found
  root.textContent=''
  const by=el('div','');by.className='seg';by.setAttribute('role','group');by.setAttribute('aria-label','Period')
  by.append(...['week','month'].map(k=>button(k==='week'?'Weeks':'Months',()=>{S.by=k;S.from=null},S.by===k)))
  if(!periods.length){root.append(by,el('p','No pull request is counted yet.'));return}
  const [start,total,models]=periods[at],open=workOpen(S.by,start,data.read||data.at)
  // The newest period follows as new ones come. An older one that was picked stays.
  const pick=i=>{S.from=i===periods.length-1?null:periods[i][0]}
  const step=(label,to)=>{const b=button(label,()=>pick(to));b.disabled=to<0||to>=periods.length;return b}
  const line=el('div','');line.className='choices';line.append(by,step('Earlier',at-1),step('Later',at+1))
  // The trend: merged pull requests in the periods up to the one shown. A press picks one.
  const trend=el('div','');trend.className='work-trend'
  const near=periods.slice(Math.max(0,at-11),at+1),most=Math.max(1,...near.map(p=>p[1]))
  trend.append(...near.map(p=>{const i=periods.indexOf(p),b=el('button',''),bar=el('i','');b.type='button';b.setAttribute('data-key','work'+p[0]);b.setAttribute('aria-label',workName(S.by,p[0])+', '+many(p[1],'pull request merged','pull requests merged'));b.ariaPressed=String(i===at)
   bar.style.height=Math.max(2,40*p[1]/most)+'px';b.append(el('small',p[1]),bar);b.onclick=()=>{pick(i);draw()};return b}))
  root.append(line,el('h3',workName(S.by,start)),el('p',many(total,'pull request merged','pull requests merged')+(open?', replaced lines counted so far':'')),trend)
  // By name, never by amount: these figures are no ranking.
  const groups={}
  for(const row of models)(groups[workMaker(row[0])]||=[]).push(row)
  for(const maker of Object.keys(groups).sort((a,b)=>(a==='Provider unknown')-(b==='Provider unknown')||a.localeCompare(b)))
   root.append(el('h4',maker),...groups[maker].map(row=>workModel(row,open)))
  root.append(el('p','Tokens are unknown for all '+many(total,'pull request','pull requests')+': the counts are in your private memory, which Atlas has no key to read. What is left of each allowance is on Usage.'),
   aboutFold('How this is counted',el('p','A line is credited to the commit that wrote it. A pull request counts for every model that signed a commit in it. Still there means main holds the line now, edits and moves between files count as replaced, and documentation is left out.'),
    el('p','Models get different tasks, so the figures say what happened and not which model is better. Weeks start on Monday, in UTC.')))
  // A press on Earlier or Later may switch that button off. The keyboard then goes to the period shown.
  if(held){const again=root.querySelector?.('[data-key="'+CSS.escape(held)+'"]');(again&&!again.disabled?again:trend.querySelector?.('[aria-pressed=true]'))?.focus({preventScroll:true})}
 }
 draw()
 return root
}
// Its own place on Development, under the tile that opens it, like the graph of lines.
function workView(data){
 workPlace=null
 if(!Array.isArray(data?.work?.week)||!Array.isArray(data.work.month))return []
 const place=el('div',''),title=el('h2',''),press=el('button',''),inside=el('div','');press.type='button'
 const fill=()=>{press.ariaExpanded=String(workPick.open);place.className=workPick.open?'code-place':'code-place shut';sayOpen(workPick.open,'work');inside.hidden=!workPick.open;inside.textContent=''
  if(workPick.open)inside.append(workBody(data))}
 press.append(el('span','Work and usage'));title.append(press);place.append(title,inside);fill()
 press.onclick=()=>{workPick.open=!workPick.open;fill();if(workPick.open)place.scrollIntoView?.({block:'start'})}
 workPlace=place
 return [place]
}
