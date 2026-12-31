// Settings of an agent. Atlas checks them all again, and a new agent stays off until it is switched on.
// The form is made once. News from a check only renews the list behind it, so it cannot wipe what is being typed.
function agentForm(){
 const box=el('details',''),fields={},wait='None, it waits',note=el('p',''),GROUPS={'Main staff':'staff',Experiment:'experiment'},SETTINGS=['name','duty','part','provider','fallback','share_pct','topic']
 let known=[],typed=false,before=''
 box.className='settings';note.role='status'
 box.append(el('summary','Add or change an agent'),el('p','A new agent is off until you switch it on.'))
 const field=(key,label,n)=>{const l=el('label',label);n.className='field';l.append(n);box.append(l);return fields[key]=n}
 const options=(n,all)=>n.replaceChildren(...all.map(([v,t])=>{const o=el('option',t);o.value=v;return o}))
 field('who','Which agent',el('select',''));field('name','Agent name',el('input','')).type='text';fields.name.maxLength=80
 field('duty','What it does',el('textarea','')).rows=3;fields.duty.maxLength=400;field('topic','What it works on',el('select',''))
 field('provider','AI provider',el('select',''));field('fallback','Second choice, when the first cannot be used',el('select',''));field('part','Agent group',el('select',''))
 options(fields.part,Object.keys(GROUPS).map(t=>[GROUPS[t],t]))
 const share=field('share','Share of the week, %. Main staff only',el('input',''));share.type='number';share.min=0;share.max=100;share.step='any'
 const chosen=()=>known.find(a=>a.id===fields.who.value),fit=()=>{share.disabled=fields.part.value==='experiment'}
 const fill=()=>{
  const a=chosen(),listed=(overview.providers||[]).map(p=>p.name),names=[...new Set([...listed,a?.provider,a?.fallback].filter(Boolean))].map(n=>[n,listed.includes(n)?n:n+' (not available)'])
  options(fields.topic,[['','Unassigned'],...crew.topics.map(t=>[t.id,t.name])]);fields.topic.value=a?.topic||''
  options(fields.provider,names);options(fields.fallback,[['',wait],...names])
  fields.name.value=a?.name||'';fields.duty.value=a?.duty||'';before=fields.provider.value=a?.provider||listed[0]||'';fields.fallback.value=a?.fallback||'';fields.part.value=a?.part||'staff';share.value=a?.share_pct??0
  typed=false;note.textContent='';fit()
 }
 const pick=id=>{fields.who.value=id;fill()}
 box.oninput=e=>{if(e.target!==fields.who)typed=true}
 fields.who.onchange=fill;fields.part.onchange=fit
 // Moving an agent to its own second choice swaps the two.
 fields.provider.onchange=()=>{if(fields.fallback.value===fields.provider.value)fields.fallback.value=before;before=fields.provider.value}
 box.renew=all=>{
  const id=fields.who.value||'',old=chosen()
  known=all;options(fields.who,[['','A new agent'],...known.map(a=>[a.id,a.name+' ('+a.id+')'])]);fields.who.value=id
  const now=chosen();if(!typed)fill()
  else if(old&&now&&SETTINGS.some(k=>old[k]!==now[k]))note.textContent=now.name+' was changed elsewhere meanwhile. Save agent keeps what is typed here. Undo my typing loads the new settings.'
 }
 box.open_for=a=>{box.open=true;pick(a.id);fields.provider.focus();box.scrollIntoView({block:'center'})}
 const save=async()=>{
  const a=chosen(),tidy=n=>String(n.value).trim().replace(/\s+/g,' '),name=tidy(fields.name),duty=tidy(fields.duty),part=fields.part.value||'staff',pct=part==='staff'?String(share.value).trim():'0'
  if(!name||!duty)throw Error('Give the agent a name and say what it does.')
  if(pct===''||!(+pct>=0&&+pct<=100))throw Error('The share must be a number from 0 to 100.')
  const body={name,duty,part,provider:fields.provider.value,fallback:fields.fallback.value||null,share_pct:+pct,topic:fields.topic.value||null}
  const id=a?a.id:name.toLowerCase().replace(/[^a-z0-9]+/g,'-').replace(/^-+|-+$/g,'').slice(0,64)
  if(!id)throw Error('Use at least one plain letter or digit in the name.')
  await api(a?'crew/'+id+'/change':'crew',a?{revision:a.revision,...body}:{id,...body})
  box.open=false;pick('');crew.pick=id;crew.talk=null;crew.asked++;crew.drawn='';crew.back=id
 }
 // Said beside the button too, because the usual place is at the top of the page.
 box.append(action('Save agent',async()=>{
  note.textContent='';for(const n of Object.values(fields))n.disabled=true
  try{await save()}catch(e){note.textContent=e.message;throw e}finally{for(const n of Object.values(fields))n.disabled=false;fit()}
 }))
 const undo=el('button','Undo my typing');undo.onclick=fill;box.append(undo,note)
 return box
}
