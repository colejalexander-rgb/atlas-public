// What each Product Owner knows about its app (NOTES-01). Read only when the part is open. Every statement is shown as text, never as markup.
const notesBox=el('details',''),noting={app:'job-search',list:null,data:null,lost:'',asked:0,drawn:'',forms:new Map(),adder:null,parts:null}
notesBox.id='appnotes';notesBox.className='host'
const noteWho=by=>by==='owner'?'you':by,noteArea=most=>{const n=el('textarea','');n.rows=3;n.maxLength=most;return n}
const noteField=(label,n,key)=>{const l=el('label',label);n.className='field';n.ariaLabel=label;n.key=key;l.append(n);return l}
const notePress=(text,key,work,plain)=>{const b=action(text,work);b.key=key;if(plain)b.className='';return b}
const noteFile=()=>{const n=el('input','');n.type='text';n.maxLength=200;n.autocapitalize='none';n.spellcheck=false;return n}
const notePart=value=>{const n=el('select','');n.append(...Object.entries(noting.list.parts).map(([v,t])=>option(v,t)));n.value=value;return n}
// The two fields every statement has besides its words.
const noteBody=(part,text,file)=>({part:part.value,text:text.value.trim(),file:file.value.trim()||null})
function noteForm(n){
 const key=n.id+':'+n.revision,held=noting.forms.get(key);if(held)return held
 const box=el('details',''),part=notePart(n.part),text=noteArea(600),file=noteFile(),lock=el('input',''),tick=el('label',''),gone=el('details','')
 text.value=n.text;file.value=n.file||'';lock.type='checkbox';lock.checked=n.locked;lock.key='lock '+n.id;tick.className='tick';tick.append(lock,el('span','Lock it. Agents may then not change it'))
 gone.append(el('summary','Delete statement '+n.id),el('p','This removes it and its earlier words for good. Setting it aside keeps them.'),notePress('Delete statement '+n.id+' for good','delete '+n.id,()=>api('app-notes/line/'+n.id+'/delete',{revision:n.revision}),true))
 box.append(el('summary','Change statement '+n.id),noteField('Part',part,'part '+n.id),noteField('Statement',text,'text '+n.id),noteField('File it is about (optional)',file,'file '+n.id),tick,
  notePress('Save statement '+n.id,'save '+n.id,()=>api('app-notes/line/'+n.id+'/change',{revision:n.revision,...noteBody(part,text,file),locked:lock.checked})),gone)
 noting.forms.set(key,box);return box
}
function noteRow(n){
 const row=el('div',''),words=el('p',n.text);row.className='note';words.className='said'
 const about=[n.file,n.state==='checked'&&'checked '+moment(n.checked),'written by '+noteWho(n.by),n.locked&&'locked'].filter(Boolean).join(' · ')
 row.append(words,el('small',about))
 if(n.state==='unchecked'){const warn=el('p','Unchecked: the file changed since this was last read against it.');warn.className='stop';row.append(warn,notePress('Statement '+n.id+' is still right','check '+n.id,()=>api('app-notes/line/'+n.id+'/check',{revision:n.revision}),true))}
 if(n.archived)row.append(notePress('Bring back statement '+n.id,'back '+n.id,()=>api('app-notes/line/'+n.id+'/back',{revision:n.revision}),true))
 else row.append(noteForm(n),notePress('Set statement '+n.id+' aside','aside '+n.id,()=>api('app-notes/line/'+n.id+'/aside',{revision:n.revision}),true))
 return row
}
// Made once, so that news never wipes what is being typed.
function noteAdder(){
 if(noting.adder)return noting.adder
 const box=el('details',''),part=notePart('said'),text=noteArea(600),file=noteFile()
 box.append(el('summary','Add a statement'),noteField('Part for the new statement',part,'new part'),noteField('New statement, one line',text,'new text'),noteField('File the new statement is about (optional)',file,'new file'),
  notePress('Add statement','add',async()=>{if(!text.value.trim())throw Error('Write the statement first.');await api('app-notes/'+noting.app,noteBody(part,text,file));text.value=file.value=''}))
 return noting.adder=box
}
function noteParts(){
 if(noting.parts)return noting.parts
 const p=noting.parts={status:el('p',''),pick:el('select',''),room:el('p',''),list:el('div','')}
 p.status.role='status';p.pick.onchange=()=>{noting.app=p.pick.value;noting.data=null;noting.adder=null;noting.drawn='';noting.forms.clear();p.list.replaceChildren();loadNotes()}
 const head=el('summary','Product Owners’ notes');head.key='appnotes'
 notesBox.replaceChildren(head,el('p','What each app’s Product Owner knows. Nothing acts on it yet. No private records belong here.'),noteField('App',p.pick,'app'),p.status,p.room,p.list)
 return p
}
function drawNotes(){
 const p=noteParts(),l=noting.list,d=noting.data
 p.status.textContent=noting.lost;p.list.hidden=p.room.hidden=!!noting.lost||!d
 if(!l)return
 const names=l.apps.map(a=>a.name+(a.unchecked?' ('+a.unchecked+' unchecked)':''))
 if(p.pick.children.length!==names.length||names.some((t,i)=>p.pick.children[i].textContent!==t)){p.pick.replaceChildren(...l.apps.map((a,i)=>option(a.id,names[i])));p.pick.value=noting.app}
 if(!d)return
 p.room.textContent=d.used.toLocaleString()+' of '+d.room.toLocaleString()+' characters used'
 const now=JSON.stringify(d);if(now===noting.drawn)return
 noting.drawn=now
 const live=d.notes.filter(n=>!n.archived),aside=d.notes.filter(n=>n.archived),out=[]
 for(const [id,title] of Object.entries(l.parts)){const these=live.filter(n=>n.part===id);if(these.length)out.push(el('h3',title),...these.map(noteRow))}
 if(!live.length)out.push(el('p','Nothing is written about this app yet.'))
 out.push(noteAdder())
 if(aside.length){const old=el('details','');old.append(el('summary','Set aside ('+aside.length+')'),...aside.map(noteRow));old.open=!!noting.aside;old.ontoggle=()=>{noting.aside=old.open};out.push(old)}
 p.list.replaceChildren(...out)
}
async function loadNotes(){
 if(!overview?.identity.scopes.includes('owner'))return
 noteParts()
 if(!notesBox.open)return
 const current=session,mine=++noting.asked,old=()=>current!==session||mine!==noting.asked
 try{
  const [l,d]=await Promise.all([api('app-notes',undefined,false,10),api('app-notes/'+noting.app,undefined,false,10)])
  if(old())return
  noting.list=l;noting.data=d;noting.lost=''
 }catch(e){if(old())return;noting.lost='The notes are unavailable. '+e.message;noting.data=null;noting.drawn=''}
 drawNotes()
}
notesBox.ontoggle=()=>{if(notesBox.open)loadNotes()}
// Signing out leaves nothing behind.
function forgetNotes(){noting.asked++;noting.list=noting.data=noting.adder=noting.parts=null;noting.drawn=noting.lost='';noting.aside=false;noting.app='job-search';noting.forms.clear();notesBox.open=false;notesBox.replaceChildren()}
