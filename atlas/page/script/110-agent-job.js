// A job for an agent. Atlas checks it, the loop hands it out, and it stays with this agent.
// Made once, like the form above. It stays open and keeps the agent, because one job often follows another.
function jobForm(){
 const box=el('details',''),note=el('p',''),who=el('select',''),what=el('textarea',''),soon=el('select',''),by=el('select',''),byLabel=el('label','Works by'),more=el('textarea',''),project=el('input',''),test=el('input',''),all=[who,by,what,more,project,test,soon],SOON={Normal:5,'Before other jobs':1,'After other jobs':9}
 let known=[]
 box.className='give';note.role='status';what.rows=3;what.maxLength=200;more.rows=5;more.maxLength=8000
 for(const n of [project,test]){n.type='text';n.maxLength=40;n.autocapitalize='none';n.spellcheck=false}
 box.append(el('summary','Give an agent a job'),el('p','The agent with the ID checker checks the results, so a job given to that one does not start. A checked result waits for you. An agent that is off keeps the job until you switch it on. The agent reads your text. The pretend AI only repeats it and does the same sample work.'))
 for(const [label,n] of [['Agent for this job',who],[null,by],['What should be done',what],['Details, as long as you need (optional)',more],['Project (optional, by its name on the agents\' computer)',project],['Its test (by its name there)',test],['How soon',soon]]){const l=label?el('label',label):byLabel;n.className='field';l.append(n);box.append(l)}
 soon.append(...Object.keys(SOON).map(t=>el('option',t)))
 what.oninput=more.oninput=project.oninput=test.oninput=()=>{note.textContent=''}
 const usual=()=>{byLabel.hidden=true;by.replaceChildren(el('option',''))};usual();who.onchange=usual
 box.renew=all=>{
  const id=who.value
  if(JSON.stringify(all.map(a=>[a.id,a.name]))===JSON.stringify(known))return
  known=all.map(a=>[a.id,a.name]);who.replaceChildren(...known.map(([id,name])=>{const o=el('option',name+' ('+id+')');o.value=id;return o}));if(known.some(k=>k[0]===id))who.value=id
 }
 box.open_for=(a,trial)=>{
  box.open=true;who.value=a.id;note.textContent='';usual()
  if(trial){byLabel.hidden=false;by.replaceChildren(...[[trial,'Version '+trial+', as a trial'],['','What the agent works by now']].map(([v,t])=>{const o=el('option',t);o.value=v;return o}))}
  what.focus();box.scrollIntoView({block:'center'})}
 box.append(action('Give this job',async()=>{
  const title=String(what.value).trim().replace(/\s+/g,' '),id=who.value,trial=+by.value||null,details=more.value.trim()?more.value:null,names=[project,test].map(n=>n.value.trim());note.textContent=''
  for(const n of all)n.disabled=true
  try{
   if(!title)throw Error('Say what should be done.')
   if(!names[0]!==!names[1])throw Error('Name the project and its test together, or neither.')
   await api('tasks',{title,agent:id,priority:SOON[soon.value]||5,needs_review:true,...(trial&&{trial}),...(details&&{details}),...(names[0]&&{project:names[0],test:names[1]})})
   what.value=more.value='';note.textContent='Given to '+(known.find(k=>k[0]===id)?.[1]||id)+' ('+id+')'+(trial?', as a trial of version '+trial:'')+'.';if(who.value===id&&(+by.value||null)===trial)usual();crew.pick=id;crew.talk=null;crew.asked++;crew.drawn=''
  }catch(e){note.textContent=e.message;throw e}finally{for(const n of all)n.disabled=false}
 }),note)
 return box
}
