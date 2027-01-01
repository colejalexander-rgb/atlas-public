// How a score is made up (JOB-30), under the ring of the open job. job_score.py works it out. What a posting or a setting says goes in as text.
const how={id:'',data:null,lost:'',asked:0,session:null,box:null,ring:null}
// What the number means (JOB-30).
const scoreName=p=>p.local?'Local fit':p.old?'Old score':'Chance of being hired'
const howPoints=n=>(n<0?'−':'+')+Math.abs(n)
// The ring as a button, and the box that it opens. where tells the two places that show a job apart, so that each is opened by itself.
function jobScore(p,where=''){
 const key=where+p.id
 if(how.session!==session)Object.assign(how,{id:'',data:null,lost:'',session})
 const ring=jobButton('',()=>{const open=how.id!==key;Object.assign(how,{id:open?key:'',data:null,lost:''});drawHow(p,key,ring,box);if(open)loadHow(p,key)},'score '+key),box=el('div',''),hint=el('span','How?')
 ring.className='scorebutton';hint.setAttribute('aria-hidden','true');ring.append(jobRing(p.rank,p.new,scoreName(p)),hint);ring.ariaLabel=scoreName(p)+' '+Math.round(p.rank)+' of 100. How it is calculated';ring.setAttribute('aria-controls','jobhow'+where);box.id='jobhow'+where;box.className='jobhow';box.setAttribute('role','region');box.ariaLabel='How the score is calculated'
 box.onkeydown=ring.onkeydown=e=>{if(e.key==='Escape'&&how.id===key){e.stopPropagation();Object.assign(how,{id:'',data:null});drawHow(p,key,ring,box);ring.focus()}}
 drawHow(p,key,ring,box)
 return [ring,box]
}
async function loadHow(p,key){
 const current=session,mine=++how.asked;let d=null,lost=''
 try{d=await api('job-search/score/'+encodeURIComponent(p.id),undefined,false,15);if(!Array.isArray(d?.parts))throw Error('Atlas sent nothing to show.')}catch(e){lost=e.message;d=null}
 if(current!==session||mine!==how.asked||how.id!==key)return
 how.data=d;how.lost=lost;drawHow(p,key,how.ring,how.box)
}
function drawHow(p,key,ring,box){
 const open=how.id===key,d=how.data;if(open){how.ring=ring;how.box=box}ring.ariaExpanded=String(open);box.hidden=!open
 if(!open){box.replaceChildren();return}
 if(!d){const said=el('p',how.lost?'The sum could not be read. '+how.lost:'Working it out…');said.role='status';box.replaceChildren(said,...(how.lost?[jobButton('Try again',()=>{how.lost='';drawHow(p,key,ring,box);loadHow(p,key)},'score again')]:[]));return}
 box.replaceChildren(...howTable(d))
}
function howTable(d){
 const shown=Math.round(d.score),out=[],say=t=>out.push(el('p',t))
 if(d.how==='old')say('This is an old score, '+shown+' of 100, from '+dayOf(d.rated)+(d.by==='ai'?', by the older app’s AI':'')+'. It does not yet mean your chance of being hired, and its reasons are not known.'+(d.parts.length?' These are the parts that were saved.':' No parts were saved.'))
 if(d.how==='rules')say('Your chance of being hired. Pay, growth, hours and place do not change it.')
 if(d.how==='local')say('Local fit: how well this job near home suits you.')
 if(d.problem)say('Atlas cannot work out the score of '+shown+' again. '+flat(d.problem)+'.')
 if(d.total!=null&&Math.abs(d.total-d.score)>.05){const warn=el('p','The card shows '+shown+', saved on '+dayOf(d.rated)+'. With today’s settings, answers and rules it comes to '+d.total+'. The sum below is today’s.');warn.className='warn';out.push(warn)}
 if(!d.parts.length)return out
 const table=el('table',''),body=el('tbody',''),head=el('tr',''),sum=d.total!=null,names=sum?['Part','Score','Weight','Adds']:['Part','Score']
 const row=(cls,...cells)=>{const r=el('tr','');r.className=cls;r.append(...cells);body.append(r);return r},cell=(t,span,tag='td')=>{const c=el(tag,String(t));if(span)c.colSpan=span;return c},name=(t,span)=>{const c=cell(t,span,'th');c.scope='row';return c}
 head.append(...names.map(t=>{const c=el('th',t);c.scope='col';return c}));const top=el('thead','');top.append(head)
 for(const x of d.parts){
  row('part',name(x.name),cell(x.score),...(sum?[cell(Math.round(1000*x.weight/d.weights)/10+'%'),cell(howPoints(x.points))]:[]))
  if(x.why){const c=cell('',names.length),l=el('ul','');l.append(...x.why.map(w=>el('li',w)));c.append(l);row('why',c)}
 }
 for(const x of d.cuts)row('cut',name(x.what,3),cell(howPoints(x.points)))
 if(sum)row('total',name('Total'+(Math.abs(d.total-shown)>0?', shown as '+Math.round(d.total):''),3),cell(d.total))
 table.append(el('caption',d.how==='old'?'Saved parts, each out of 100':'Each part is out of 100. Its weight says how much it counts.'),top,body);out.push(table)
 if(d.facts?.length){const list=el('dl','');for(const f of d.facts){const l=el('dd','');l.append(...f.why.map(w=>el('div',w)));list.append(el('dt',f.name+', '+f.score+' of 100'),l)}out.push(el('h4','Facts that do not count'),list)}
 return out
}
