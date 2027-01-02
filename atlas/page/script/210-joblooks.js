// What Job Search looks for, above the jobs, and what each rule left out (JOB-27). job_looks.py works it out. Nothing is changed here: a press leads to the page that changes it.
const look={data:null,lost:'',asked:0,open:false,lists:{},want:''}
// The end of a list that goes on while it is scrolled. more() reads the next part once the end comes near. Without that, or after a failure, a button does.
function endless(more){
 const n=el('div',''),said=el('p',''),press=el('span',''),eye=globalThis.IntersectionObserver&&new IntersectionObserver(l=>{if(l.at(-1).isIntersecting)more()},{rootMargin:'0px 0px 900px'});n.className='listend';said.role='status';n.append(said,press)
 n.tell=(there,all,busy,lost)=>{
  const left=there<all,words=busy?'Reading more…':lost?'The rest could not be read. '+lost:!left&&all>25?'That is all '+all.toLocaleString('en-US')+'.':'';if(said.textContent!==words)said.textContent=words
  const name=left&&!busy&&(lost||!eye)?(lost?'Try again':'Show more'):'',old=press.firstChild;if((old?.textContent||'')!==name){const held=old&&document.activeElement===old;press.replaceChildren(...(name?[jobButton(name,()=>{said.tabIndex=-1;said.focus({preventScroll:true});more()},'list more')]:[]));if(held&&name)press.firstChild.focus({preventScroll:true})}
  eye?.unobserve(n);if(left&&!busy&&!lost)eye?.observe(n)      // begun anew, it says at once whether the end is near already
 }
 return n
}
// As much of a list as was there before, in parts of at most 1,000. Every part says what stands before it, so that one of another list is noticed.
// ask reads a part, and rows and all name what the answer calls the jobs and their number.
async function listParts(ask,size,rows,all){
 const d=await ask(0,Math.min(1000,size))
 while(Array.isArray(d[rows])&&d[rows].length<Math.min(size,d[all])){const e=await ask(d[rows].length,Math.min(1000,size-d[rows].length));if(!listFits(d,e,all)||!e[rows].length)break;d[rows].push(...e[rows]);d.mark=e.mark}
 return d
}
const listFits=(d,e,all)=>e.before===d.mark&&e[all]===d[all]
const LOOKRULES={family:'Titles you look for',title:'Words that leave a title out',pay:'Pay',drive:'Drive',town:'Towns that are not on your list',place:'Places',years:'Years of experience',old:'Age of a posting',license:'Licenses',watch:'An employer to watch for',hidden:'Hidden employers',answers:'Your earlier answers'}
const LOOKGOES={family:['limits','the titles you look for'],title:['limits','the words that leave a title out'],pay:['limits','the pay'],drive:['limits','the drive'],town:['towns','the towns'],years:['limits','the years'],hidden:['hidden','the hidden employers']}
const LOOKFILE='This one is in the settings file, not on a page.'
const lookDrive=w=>(w.towns?'Up to '+w.drive+' min':'')+(w.remote?(w.towns?' or remote':'Remote'):'')
function lookWords(k,d){
 const w=d.looks,titles=Object.values(w.titles).flat()
 return {
  family:()=>titles.length?'Only titles with one of these: '+titles.join(', ')+'.':'No title is set.',
  title:()=>(w.leave_out.length?'Left out with one of these, unless it is part of a title you look for: '+w.leave_out.join(', ')+'.':'No word is set.')+(w.patterns?' And '+many(w.patterns,'more rule')+' in the settings file.':'')+(w.senior_max_years?' “Senior” stays where at most '+many(w.senior_max_years,'year')+(w.senior_max_years===1?' is':' are')+' asked.':''),
  pay:()=>w.pay.floor?'At least '+jobMoney(w.pay.floor)+' a year. You hope for '+jobMoney(w.pay.target)+'. A job that does not state its pay stays.':'Any pay.',
  drive:()=>'Up to '+many(w.drive,'minute')+' one way, by the '+many(w.towns,'town')+' on your list.'+(w.remote?' A remote job has none.':''),
  town:()=>w.unlisted_is_far?'A town in '+w.state+' that is not on your list counts as too far.'+(d.missing.length?' Press one to add it.':''):'A town in '+w.state+' that is not on your list stays, with its drive unknown.',
  place:()=>'Jobs in '+w.state+(w.remote?', and remote ones that '+w.state+' may apply to':'')+(w.move_to.length?', and some in '+listOf(w.move_to):'')+'. '+LOOKFILE,
  years:()=>'At most '+many(w.years,'year')+' asked. A job that does not state its years stays.',
  old:()=>(w.max_age_days?'Posted in the last '+many(w.max_age_days,'day')+'. An employer’s own page takes a closed job down by itself, so there no age counts.':'Any age.')+' '+LOOKFILE,
  license:()=>(w.licenses.length?'Left out when it requires a license for '+listOf(w.licenses)+'.':'None is set.')+' '+LOOKFILE,
  watch:()=>(w.watch?'Left out when it is tied to '+w.watch+'.':'None is left out.')+' '+LOOKFILE,
  hidden:()=>'Jobs of an employer that you hid.',
  answers:()=>'Jobs like one you refused for its pay, its place, its level or its kind of work. An answer counts for 90 days, or until you take it back under All jobs.'}[k]()
}
function lookBox(){
 if(!look.box){
  const q=look,tiles=q.tiles=el('div',''),list=q.list=el('div','');q.box=el('div','');q.box.className='joblooks';tiles.className='looktiles';tiles.role='group';tiles.ariaLabel='What Atlas looks for';list.className='day-card lookrules';list.id='lookrules';q.box.append(tiles,roleBox(),list)
  drawLooks()
 }
 return look.box
}
async function loadLooks(){
 if(!look.box&&!hunt.shown)return
 const current=session,mine=++look.asked;let d=null,lost=''
 try{d=await api('job-search/looks',undefined,false,15);if(!d||!('looks' in d))throw Error('Atlas sent nothing to show.')}catch(e){lost=e.message;d=null}
 if(current!==session||mine!==look.asked)return
 look.lost=lost;if(d)look.data=d
 drawLooks();loadRoles()
}
function drawLooks(){
 const q=look,d=q.data,w=d?.looks;if(!q.box)return
 const now=JSON.stringify([d,q.lost,q.open]);if(q.drawn===now)return;const fresh=q.known!==JSON.stringify(d);q.drawn=now;q.known=JSON.stringify(d)
 const held=q.box.contains?.(document.activeElement)&&document.activeElement,key=held&&held.key
 q.list.hidden=!q.open||!w
 if(roles.box)roles.box.hidden=!w
 if(!w){q.tiles.replaceChildren(...(q.lost?[el('p','What Atlas looks for could not be read. '+q.lost),jobButton('Try again',loadLooks,'looks again')]:d?[]:[el('p','Reading what Atlas looks for…')]));q.box.hidden=!!d&&!q.lost;return}      // without settings the page says so itself
 q.box.hidden=false
 const titles=Object.values(w.titles).flat(),left=Object.entries(d.left).reduce((n,[k,v])=>n+(k==='family'?0:v),0)
 const tile=(name,value,go,key,about)=>{const b=jobButton('',go,key);b.append(el('small',name),el('b',value));if(about)b.title=about;return b}
 const more=tile('Left out',left.toLocaleString('en-US')+(q.open?', hide':left?', see why':', see the rules'),()=>{q.open=!q.open;drawLooks()},'looks left');more.ariaExpanded=String(q.open);more.setAttribute('aria-controls','lookrules');more.className='lookmore'
 q.tiles.replaceChildren(tile('Titles, '+titles.length,titles.join(', ')||'None',()=>openJobSettings('limits'),'looks titles',titles.join(', ')),tile('Pay',w.pay.floor?jobMoney(w.pay.floor)+' or more':'Any pay',()=>openJobSettings('limits'),'looks pay'),tile('Place',lookDrive(w)||'Anywhere',()=>openJobSettings('limits'),'looks drive'),
  tile('Experience','Up to '+many(w.years,'year'),()=>openJobSettings('limits'),'looks years'),tile('Reads',many(w.employers,'employer')+(w.searches?', '+many(w.searches,'search','searches'):''),()=>openJobSettings('employers'),'looks employers'),more)
 if(fresh){
  // The jobs behind a number are read again when they are looked at again.
  const rules=Object.keys(LOOKRULES).map(k=>{
   const n=d.left[k],row=el('div',''),head=el('div',''),words=el('div',''),go=LOOKGOES[k],l=q.lists[k]
   row.className='lookrule';head.className='lookhead';words.append(el('b',LOOKRULES[k]),el('p',lookWords(k,d)));if(words.lastChild.textContent.length>260){const t=words.lastChild,x=el('details',''),s=el('summary',clipped(t.textContent));s.key='looks words '+k;t.replaceWith(x);x.append(s,t);x.open=!!q.full?.[k];x.ontoggle=()=>{(q.full||={})[k]=x.open}}
   const count=k==='family'||!n?el('span',k==='family'&&n?n.toLocaleString('en-US')+' other titles':'none left out'):jobButton(n.toLocaleString('en-US')+' left out',()=>lookInto(k),'looks '+k);count.className='lookcount'
   head.append(words,count,...(go?[lookGo(k,go)]:[]));row.append(head)
   if(k==='town'&&w.unlisted_is_far&&d.missing.length){const c=el('div','');c.className='chips';c.append(...d.missing.map(m=>jobButton(flat(m.town)+', '+many(m.jobs,'job'),()=>lookTown(m.town),'looks town '+m.town)));row.append(c)}
   if(l&&n)l.n===n?row.append(l.box):lookInto(k,row);else delete q.lists[k]
   if(q.lists[k])count.ariaExpanded='true';else if(count.type)count.ariaExpanded='false'
   row.rule=k;return row})
  const title=el('h3','What decides which jobs you see'),more=[];title.tabIndex=-1
  if(d.unsaid)more.push(el('p',many(d.unsaid,'job')+' that an earlier fetch left out '+(d.unsaid===1?'has':'have')+' no reason yet. The next fetches give one.'))
  if(d.other)more.push(el('p',many(d.other,'more job')+' without a decision '+(d.other===1?'is a weak match or has':'are weak matches or have')+' no rating. '+(d.other===1?'It stands':'They stand')+' under All jobs.'))
  if(w.local)more.push(jobRowOf(jobButton('Local jobs have their own pay and kinds of work',()=>openJobSettings('local'),'looks local')))
  q.list.replaceChildren(title,el('p','Each job counts once, under the first rule that leaves it out'+(d.at?', as of the fetch of '+bankWhen(d.at):'')+'. After you change a rule, the next fetch judges again what it finds.'),...rules,...more)
 }
 if(held&&document.activeElement!==held)([...q.box.querySelectorAll('button,summary')].find(b=>b.key===key&&jobSeen(b))||q.tiles.querySelector('button'))?.focus({preventScroll:true})
}
function lookGo(k,[part,what]){const b=jobButton('Change',()=>openJobSettings(part),'looks change '+k);b.ariaLabel='Change '+what;return b}
// The jobs that one rule left out, under it. A second press puts them away.
function lookInto(k,into){
 const q=look,row=into||[...q.list.children].find(r=>r.rule===k),b=row.querySelector('.lookcount');if(!into&&q.lists[k]){q.lists[k].box.remove();delete q.lists[k];b.ariaExpanded='false';return}
 const box=el('div',''),rows=el('div',''),n=q.data.left[k],l=q.lists[k]={n,box,there:0,mark:'',found:n,busy:false};box.className='looklist';b.ariaExpanded='true'
 const read=async()=>{
  if(l.busy||q.lists[k]!==l)return
  const current=session,at=l.there,ask=(start,size)=>api('job-search/looks/'+k+'?start='+start+'&size='+size,undefined,false,15);l.busy=true;end.tell(at,l.found,true);let d=null,lost=''
  try{d=await ask(at,25);if(at&&!listFits({mark:l.mark,found:l.found},d,'found')){d=await listParts(ask,at+25,'rows','found');d.whole=true}}catch(e){lost=e.message}
  if(current!==session||q.lists[k]!==l)return
  l.busy=false;if(d){if(d.whole)rows.replaceChildren();rows.append(...d.rows.map(lookRow));Object.assign(l,{there:rows.children.length,mark:d.mark,found:d.found})}
  end.tell(l.there,l.found,false,lost)
 },end=endless(read)
 box.append(rows,end);row.append(box);end.tell(0,n)
}
function lookRow(r){
 const box=el('div',''),about=el('small',[r.company,r.location||'place unknown'].map(flat).join(' · '));box.className='lookjob'
 if(r.held){const b=jobButton('',()=>showJob(r.id),'job '+r.id);b.className='post';b.append(el('b',r.title),about);box.append(b)}
 else box.append(el('b',r.title),about,original(r.url))
 return box
}
// One press puts the town into the form, and the owner types the minutes.
function lookTown(town){openJobSettings('towns');look.want=town;lookWanted()}
function lookWanted(){
 const p=opt.parts.towns;if(!look.want||!p?.form||jobs.view!=='settings'||jobs.part!=='towns')return
 const b=[...p.form.querySelectorAll('button')].find(b=>b.key==='lack '+look.want);if(!b)return
 look.want='';b.click()
}
function forgetLooks(){const asked=look.asked+1;look.box?.replaceChildren();for(const k in look)delete look[k];Object.assign(look,{data:null,lost:'',asked,open:false,lists:{},want:''})}
