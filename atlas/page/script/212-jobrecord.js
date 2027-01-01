// The master record and the resume versions made from it (JOB-31). job_record.py keeps them. A version is a choice of lines and
// holds no text of its own. What is typed stays until it is saved or the owner signs out.
const record={}
const KINDNAMES={work:'Experience',projects:'Projects',education:'Education',certifications:'Certifications',skills:'Skills'}
const recordHead=e=>[e.title,e.org].filter(Boolean).join(', ')||KINDNAMES[e.kind]
const recordUnder=e=>[KINDNAMES[e.kind],e.place,e.dates].filter(Boolean).join(' · ')
const recordCopy=()=>JSON.parse(JSON.stringify(record.data.entries))
// What was opened for changing, as it was then. Another tab may have saved it since.
const recordEntryNow=id=>JSON.stringify(record.data.entries.find(x=>x.id===id)??null)
// Typed words are not thrown away without a word: the first press says so, the second does it.
function recordLeaves(what){
 const f=record.editing!=null&&record.form?.dirty,v=record.data.versions.find(v=>v.id===record.open),d=record.draft,own=v&&d&&(d.name!==v.name||String(d.picked)!==String(v.picked))
 if(!(what==='entry'?f:own)||record.leaving===what){record.leaving=null;return true}
 record.leaving=what;record.said.textContent=(what==='entry'?'The entry you are changing':'The version you are changing')+' is not saved. Save it first, or press again to leave it.';record.said.scrollIntoView?.({block:'nearest'});return false
}
function recordBox(){
 if(!record.box){record.box=el('div','');record.box.className='jobapply jobrecord';record.said=el('p','');record.said.role='status';record.box.append(jobTitle('Resumes'),el('p','Reading your record…'))}
 return record.box
}
async function loadRecord(){
 const current=session,mine=record.asked=(record.asked||0)+1
 try{
  const d=await api('job-search/record',undefined,false,15);if(current!==session||mine!==record.asked)return false
  record.data=d;record.lost='';drawRecord();return true
 }catch(e){
  if(current!==session||mine!==record.asked)return false
  record.lost=e.message
  if(record.data)record.said.textContent='Not read again. '+e.message
  else recordBox().replaceChildren(jobTitle('Resumes'),el('p','Your record could not be read. '+e.message),jobButton('Try again',loadRecord,'record again'))
  return false
 }
}
// One press at a time. What went wrong is said at the top, and what was typed stays.
async function recordDo(words,path,body,done,after){
 if(record.busy){record.said.textContent='The last press is not done yet. Try again in a moment.';return false}
 const current=session;record.busy=true;record.said.textContent=words;let got=null
 try{got=await api(path,body)}
 catch(e){
  if(current!==session)return false
  record.busy=false;if(e.status===409)await loadRecord()
  if(current!==session)return false
  record.said.textContent=e.lost?e.message:'Not done. '+e.message;record.said.scrollIntoView?.({block:'nearest'});return false
 }
 if(current!==session)return false
 record.busy=false;after?.(got)
 const read=await loadRecord();if(current!==session)return false
 record.said.textContent=read?(typeof done==='function'?done(got):done):'Saved, but it could not be read again.'
 return got
}
const saveRecord=(entries,done,after,seen=false)=>recordDo('Saving…','job-search/record',{revision:record.data.revision,entries:JSON.stringify({entries}),seen},done,after)
function recordFile(b64,name,type){
 const a=el('a',''),url=URL.createObjectURL(new Blob([Uint8Array.from(atob(b64),c=>c.charCodeAt(0))],{type}))
 a.href=url;a.download=name;document.body.append(a);a.click();a.remove();setTimeout(()=>URL.revokeObjectURL(url),60000)
}
const FILETYPES={pdf:'application/pdf',docx:'application/vnd.openxmlformats-officedocument.wordprocessingml.document'}
const recordSave=(got,kind)=>recordFile(got[kind],'Resume - '+got.name.replace(/[^\p{L}\p{N} _-]/gu,'').slice(0,60)+'.'+kind,FILETYPES[kind])
// The two buttons that make the files of a version. job: the posting they are for, when there is one.
function fileButtons(id,job,say){
 return ['pdf','docx'].map(kind=>{const b=jobButton(kind==='pdf'?'Download PDF':'Download Word',async()=>{
  const current=session;b.disabled=true;say('Making the file…')
  try{
   const got=await api('job-search/record/versions/'+encodeURIComponent(id)+'/files',job?{job}:{},true);if(current!==session)return
   recordSave(got,kind);say((got.left_out.length?'Made without what is still to check. ':'')+(got.pages>1?'The PDF is '+got.pages+' pages long.':'The file is downloaded.'))
  }catch(e){if(current===session)say('Not made. '+e.message)}
  b.disabled=false
 },'file '+kind);if(kind==='pdf')b.className='solid';return b})
}
function recordEditor(e){
 const box=el('div',''),fields={},add=fieldsIn(box,fields),kind=el('select','');box.className='recordform';box.oninput=()=>{box.dirty=true};let base=e.id?recordEntryNow(e.id):'null'
 kind.append(...Object.entries(KINDNAMES).map(([k,n])=>option(k,n)));kind.value=e.kind;add('kind','Kind',kind)
 for(const [k,label,most] of [['title','Role, school or group',200],['org','Employer',200],['place','Place',200],['dates','Dates, as the resume should say them',100]]){const n=el('input','');n.value=e[k];n.maxLength=most;n.autocomplete='off';n.key='record '+k;add(k,label,n)}
 const lines=el('textarea','');lines.rows=Math.max(4,e.lines.length+2);lines.value=e.lines.map(l=>l.text).join('\n');lines.key='record lines';add('lines','Lines, one fact on each',lines)
 const save=jobButton('Save',()=>{
  if(e.id&&recordEntryNow(e.id)!==base){base=recordEntryNow(e.id);record.said.textContent='This entry was changed elsewhere since you opened it. Press Save again to put yours in its place, or Cancel to see the other.';record.said.scrollIntoView?.({block:'nearest'});return}
  const now=Object.fromEntries(['kind','title','org','place','dates'].map(k=>[k,fields[k].value.trim()])),same=Object.keys(now).every(k=>now[k]===e[k])
  const said=lines.value.split('\n').map(t=>t.replace(/^\s*[•\-*]\s+/,'').trim().replace(/\s+/g,' ')).filter(Boolean),left=[...e.lines]
  // A line that reads as before keeps its ID and its mark. A changed one keeps its ID by its place. What the owner wrote is checked.
  const made=said.map(text=>{const at=left.findIndex(l=>l.text===text);return at<0?{text}:left.splice(at,1)[0]})
  made.forEach((l,i)=>{if(l.id===undefined){const was=e.lines[i],free=was&&left.indexOf(was);if(was&&free>=0){left.splice(free,1);l.id=was.id}else l.id='';l.checked=true;l.ask=''}})
  const entry={...e,...now,lines:made,checked:same?e.checked:true,ask:same?e.ask:''},entries=recordCopy(),at=entries.findIndex(x=>x.id===e.id)
  // What another tab removed is new now: its ID is gone for good.
  const known=new Set(entries.flatMap(x=>[x.id,...x.lines.map(l=>l.id)]));entry.lines=made.map(l=>known.has(l.id)?l:{...l,id:''})
  if(at<0){entry.id='';entries.push(entry)}else entries[at]=entry
  saveRecord(entries,'Saved.',()=>{record.editing=null})
 },'save entry'),off=jobButton('Cancel',()=>{record.editing=null;drawRecord()},'cancel entry');save.className='solid'
 const row=jobRowOf(save,off)
 if(e.id)row.append(jobButton('Remove this entry',()=>{if(box.sure){saveRecord(recordCopy().filter(x=>x.id!==e.id),'Removed.',()=>{record.editing=null})}else{box.sure=true;record.said.textContent='Press Remove this entry once more to remove it and its lines.'}},'remove entry'))
 box.append(row);return box
}
function recordEntry(e){
 if(record.editing===e.id)return applyPart('Change '+recordHead(e),record.form)
 const head=el('div',''),under=el('p',recordUnder(e)),box=applyPart(recordHead(e),under)
 const tick=(x,label,line)=>{const t=draftTick('Checked',x.checked,'checked '+(line?line.id:e.id));t.tick.ariaLabel=label;t.tick.onchange=()=>{const entries=recordCopy(),entry=entries.find(n=>n.id===e.id),on=line?entry.lines.find(l=>l.id===line.id):entry;on.checked=t.tick.checked;if(t.tick.checked)on.ask='';saveRecord(entries,'Saved.')};return t}
 head.className='recordline';head.append(el('p','The heading and dates'),tick(e,'Checked: the heading of '+recordHead(e)));box.append(head)
 if(e.ask){const p=el('p',e.ask);p.className='draftwarn';box.append(p)}
 for(const l of e.lines){const row=el('div',''),t=el('div','');row.className='recordline';t.append(el('p',l.text));if(l.ask){const p=el('small',l.ask);p.className='draftwarn';t.append(p)}row.append(t,tick(l,'Checked: '+l.text,l));box.append(row)}
 const all=!e.checked||e.lines.some(l=>!l.checked)
 box.append(jobRowOf(jobButton('Change',()=>{if(!recordLeaves('entry'))return;record.editing=e.id;record.form=recordEditor(e);drawRecord();record.form.querySelector('input').focus()},'change '+e.id),...(all?[jobButton('All of it is right',()=>{const entries=recordCopy(),entry=entries.find(n=>n.id===e.id);for(const x of [entry,...entry.lines]){x.checked=true;x.ask=''}saveRecord(entries,'Saved.')},'all '+e.id)]:[])))
 return box
}
// ─── Versions ────────────────────────────────────────────────────────────────
const everything=()=>record.data.entries.flatMap(e=>[e.id,...e.lines.map(l=>l.id)])
const saveVersion=(v,done,after)=>recordDo('Saving…','job-search/record/versions',{revision:record.data.revision,version:JSON.stringify({id:v.id,name:v.name,picked:v.picked})},done,after)
function openVersion(v){record.open=v.id;record.draft={id:v.id,name:v.name,picked:[...v.picked]};record.base=JSON.stringify([v.name,v.picked]);record.preview=null;drawRecord();readPreview();record.box.querySelector('input')?.focus()}
async function readPreview(){
 const current=session,id=record.open
 try{const p=await api('job-search/record/versions/'+encodeURIComponent(id),undefined,false,15);if(current!==session||record.open!==id)return;record.preview=p}
 catch(e){if(current!==session||record.open!==id)return;record.preview={why:'The preview could not be read. '+e.message}}
 drawRecord()
}
function versionsCard(){
 const d=record.data,box=applyPart('Resume versions')
 for(const v of d.versions){
  const row=el('div',''),t=el('div',''),b=jobButton(record.open===v.id?'Close':'Open',()=>{if(!recordLeaves('version'))return;if(record.open===v.id){record.open=null;drawRecord()}else openVersion(v)},'open '+v.id)
  row.className='recordline';b.ariaLabel=(record.open===v.id?'Close ':'Open ')+v.name
  t.append(el('b',v.name),el('small',many(v.lines,'line')+(v.changed?' · changed since you saved it':'')+(v.left_out.length?' · '+v.left_out.length+' left out, still to check':'')));row.append(t,b);box.append(row)
 }
 const name=el('input',''),label=el('label','Name of a new version'),make=jobButton('Add it',()=>{const n=name.value.trim();if(!n){record.said.textContent='Give the version a name first.';name.focus();return}saveVersion({id:'',name:n,picked:everything()},'Added with everything in it. Open it to choose.',()=>{record.newname=''})},'add version')
 name.className='field';name.maxLength=100;name.autocomplete='off';name.key='version name';name.value=record.newname||'';name.oninput=()=>{record.newname=name.value};label.append(name)
 box.append(label,jobRowOf(make));if(!d.versions.length)box.append(el('p','A version is the lines one kind of job should see, such as General or Analyst.'))
 return box
}
function versionCard(v){
 const d=record.data,own=record.draft,box=applyPart('Version: '+v.name),name=el('input',''),label=el('label','Name')
 name.className='field';name.maxLength=100;name.value=own.name;name.key='version rename';name.oninput=()=>{own.name=name.value};label.append(name);box.append(label,el('p','Tick what this version shows. Up moves a line or an entry earlier.'))
 const at=id=>{const n=own.picked.indexOf(id);return n<0?1e9:n}
 const redraw=key=>{drawRecord();[...record.box.querySelectorAll('input,button')].find(n=>n.key===key)?.focus({preventScroll:true})}
 // Up: trade places with the one shown above that is also ticked.
 const up=(id,list,word,key)=>{const b=jobButton('Up',()=>{const i=list.indexOf(id),other=list[i-1],a=own.picked.indexOf(id),z=own.picked.indexOf(other);[own.picked[a],own.picked[z]]=[own.picked[z],own.picked[a]];redraw(key)},key);b.ariaLabel='Move up: '+word;b.disabled=list.indexOf(id)<1;return b}
 const pick=(id,word,key)=>{const t=draftTick(word,own.picked.includes(id),key);t.tick.onchange=()=>{if(t.tick.checked)own.picked.push(id);else own.picked=own.picked.filter(x=>x!==id);redraw(key)};return t}
 const first=e=>Math.min(at(e.id),...e.lines.map(l=>at(l.id)))
 for(const kind of Object.keys(KINDNAMES)){
  const entries=d.entries.filter(e=>e.kind===kind).sort((a,b)=>first(a)-first(b));if(!entries.length)continue
  box.append(el('h5',KINDNAMES[kind]))
  const on=entries.filter(e=>own.picked.includes(e.id)).map(e=>e.id)
  for(const e of entries){
   const head=el('div','');head.className='recordline';head.append(pick(e.id,recordHead(e)+(e.checked?'':' (to check)'),'pick '+e.id),...(own.picked.includes(e.id)?[up(e.id,on,recordHead(e),'up '+e.id)]:[]));box.append(head)
   const lines=[...e.lines].sort((a,b)=>at(a.id)-at(b.id)),ticked=lines.filter(l=>own.picked.includes(l.id)).map(l=>l.id)
   for(const l of lines){const row=el('div','');row.className='recordline inner';row.append(pick(l.id,l.text+(l.checked?'':' (to check)'),'pick '+l.id),...(own.picked.includes(l.id)?[up(l.id,ticked,l.text,'up '+l.id)]:[]));box.append(row)}
  }
 }
 const save=jobButton('Save the version',()=>{
  const now=JSON.stringify([v.name,v.picked])
  if(now!==record.base){record.base=now;record.said.textContent='This version was changed elsewhere since you opened it. Press Save the version again to put yours in its place, or Close to see the other.';record.said.scrollIntoView?.({block:'nearest'});return}
  saveVersion(own,'Saved.',()=>{record.base=JSON.stringify([own.name.trim(),own.picked]);record.preview=null;readPreview()})},'save version');save.className='solid'
 const gone=jobButton('Remove the version',()=>{if(record.sure!==v.id){record.sure=v.id;record.said.textContent='Press Remove the version once more to remove it. Your record stays.';return}recordDo('Removing…','job-search/record/versions/remove',{revision:d.revision,id:v.id},'Removed.',()=>{record.open=null;record.sure=null})},'remove version')
 const p=record.preview,saved=v.name===own.name&&String(v.picked)===String(own.picked)
 box.append(jobRowOf(save,gone),el('h5','The file'))
 if(!saved)box.append(el('p','Save the version to see and download it as you have it now.'))
 else if(!p)box.append(el('p','Reading the file…'))
 else{
  if(p.why)box.append(el('p',p.why))
  if(p.left_out?.length){const w=el('p','Left out because it is still to check: '+p.left_out.join(' · '));w.className='draftwarn';box.append(w)}
  if(p.text)box.append(draftText(p.text,'The text of this version'))
  if(p.pages){const say=el('p',p.pages>1?'The PDF is '+p.pages+' pages long. Untick lines to make it one.':'The PDF is one page.');say.role='status';box.append(say,jobRowOf(...fileButtons(v.id,null,t=>{say.textContent=t})))}
 }
 return box
}
// ─── The page ────────────────────────────────────────────────────────────────
function bringCard(){
 const d=record.data,area=el('textarea',''),label=el('label','Paste the text of a resume'),box=applyPart('Bring in a resume')
 area.className='field';area.rows=8;area.maxLength=30000;area.key='bring text';area.value=record.paste||'';area.oninput=()=>{record.paste=area.value};label.append(area)
 if(d.resumes.length){const pick=el('select',''),l=el('label','Or start from one saved under Settings, Drafting');pick.className='field';pick.key='bring saved';pick.append(option('','Choose one'),...d.resumes.map((r,i)=>option(String(i),r.name)));pick.onchange=()=>{if(pick.value){area.value=record.paste=d.resumes[+pick.value].text}};l.append(pick);box.append(l)}
 const go=jobButton('Bring it in',()=>{if(!area.value.trim()){record.said.textContent='Paste the text of a resume first.';area.focus();return}recordDo('Reading the resume…','job-search/record/import',{revision:d.revision,text:area.value},got=>'Brought in '+many(got.added,'entry','entries')+' with '+many(got.lines,'line')+'. All of it is to check.'+(got.left?' '+many(got.left,'line')+' of it did not fit, shown below.':''),()=>{record.paste='';record.bring=false})},'bring')
 go.className='solid';box.append(label,el('p','It adds to your record and changes nothing in it. Each line waits for your mark.'),jobRowOf(go,...(d.entries.length?[jobButton('Cancel',()=>{record.bring=false;drawRecord()},'cancel bring')]:[])));return box
}
const recordText=()=>record.data.entries.map(e=>[KINDNAMES[e.kind].toUpperCase()+': '+recordHead(e),[e.place,e.dates].filter(Boolean).join(' | '),...e.lines.map(l=>'- '+l.text+(l.checked?'':' (to check)'))].filter(Boolean).join('\n')).join('\n\n')
function drawRecord(){
 const d=record.data;if(!d||!record.box)return
 const on=document.activeElement,held=record.box.contains(on)&&on.key,mark=on?.selectionStart!=null?[on.selectionStart,on.selectionEnd]:null
 const all=d.entries.flatMap(e=>[e,...e.lines]),todo=all.filter(x=>!x.checked).length,top=el('div',''),two=el('div',''),left=el('div',''),right=el('div','');two.className='applytwo';top.className='recordside';left.className=right.className='recordside'
 top.append(el('p',d.entries.length?'Every resume version is picked from this. '+(todo?todo+' still to check. Only what is checked goes into a file.':'All of it is checked.'):'Keep your work, schooling and skills here once. Every resume version is picked from it.'))
 if(!d.named||!d.reachable)top.append(el('p','Your files need your name and contact details.'),jobButton('Add them under Settings',()=>openJobSettings('drafting'),'add contact'))
 const add=jobButton('Add an entry',()=>{if(!recordLeaves('entry'))return;record.editing='';record.form=recordEditor({id:'',kind:'work',title:'',org:'',place:'',dates:'',checked:true,ask:'',lines:[]});drawRecord();record.form.querySelector('input').focus()},'add entry')
 const copy=jobButton('Copy all as text',async()=>{try{await navigator.clipboard.writeText(recordText());record.said.textContent='Your record is copied.'}catch{record.said.textContent='The browser did not let Atlas copy it.'}},'copy record')
 top.append(jobRowOf(add,jobButton('Bring in a resume',()=>{record.bring=true;drawRecord();record.box.querySelector('textarea').focus()},'bring open'),...(d.entries.length?[copy]:[])))
 if(record.bring||!d.entries.length)left.append(bringCard())
 if(d.left?.length)left.append(applyPart('Not used from what you brought in',el('p','Add what matters by hand. The list stays until you clear it.'),...d.left.map(t=>el('p',t)),jobRowOf(jobButton('Clear this list',()=>saveRecord(recordCopy(),'Cleared.',null,true),'clear left'))))
 if(record.editing==='')left.append(applyPart('A new entry',record.form))
 else if(record.editing!=null&&!d.entries.some(x=>x.id===record.editing))left.append(applyPart('An entry that was removed elsewhere',record.form))
 const order=Object.keys(KINDNAMES)
 left.append(...[...d.entries].sort((a,b)=>order.indexOf(a.kind)-order.indexOf(b.kind)).map(recordEntry))
 const v=d.versions.find(v=>v.id===record.open);right.append(versionsCard(),...(v?[versionCard(v)]:[]));two.append(right,left)
 record.box.replaceChildren(jobTitle('Resumes'),record.said,top,two)
 if(held){const to=on.isConnected&&record.box.contains(on)?on:[...record.box.querySelectorAll('button,input,select,textarea')].find(n=>n.key===held)||record.box.querySelector('.jobtitle');to.focus({preventScroll:true});if(mark&&to.setSelectionRange)to.setSelectionRange(...mark)}
}
function forgetRecord(){const asked=(record.asked||0)+1;record.box?.replaceChildren();for(const k in record)delete record[k];record.asked=asked}
