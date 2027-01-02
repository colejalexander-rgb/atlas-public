// The page of each area, which agents are given too (NOTES-02), and what the owner wrote in Atlas before. Read only when the part is open.
// Every word is shown as text, never as markup.
const notesBox=el('details',''),noting={app:'job-search',list:null,data:null,lost:'',asked:0,drawn:'',parts:null}
notesBox.id='appnotes';notesBox.className='host'
const notePress=(text,key,work)=>{const b=action(text,work);b.key=key;b.className='';return b}
// Enough of Markdown for the area pages: headings, lists and table rows. Links and marks give way to their words.
const noteWords=text=>text.replace(/\[([^\]]*)\]\([^)]*\)/g,'$1').replace(/\*\*|`/g,'')
function notePage(text){
 const out=[];let list=null,para=null
 for(const line of text.split('\n')){
  const head=line.match(/^(#{1,6}) +(.*)/),item=line.match(/^ *([-*]|\d+\.) +(.*)/),row=line.match(/^\|(.*)\|\s*$/)
  if(item){const kind=item[1].length>1?'ol':'ul';if(!list||list.localName!==kind){list=el(kind,'');out.push(list)}list.append(el('li',noteWords(item[2])));para=null;continue}
  list=null
  const bold=line.match(/^\*\*([^*]+)\*\*$/)
  if(bold){out.push(el('h4',noteWords(bold[1])));para=null}
  else if(head){if(head[1].length>1)out.push(el(head[1].length>2?'h4':'h3',noteWords(head[2])));para=null}
  else if(row){if(!/^[\s|:-]*$/.test(row[1]))out.push(el('p',row[1].split('|').map(cell=>noteWords(cell.trim())).join(' · ')));para=null}
  else if(!line.trim())para=null
  else if(para)para.textContent+=' '+noteWords(line.trim())
  else{para=el('p',noteWords(line.trim().replace(/^\*(Last edited .*)\*$/,'$1')));out.push(para)}
 }
 return out
}
function noteRow(n,parts){
 const row=el('div',''),words=el('p',n.text),gone=el('details','');row.className='note';words.className='said'
 row.append(words,el('small',[parts[n.part],n.file,n.stale&&'the file has changed since','written '+moment(n.changed)].filter(Boolean).join(' · ')))
 gone.append(el('summary','Delete statement '+n.id),el('p','This removes it and its earlier words for good. Setting it aside keeps them.'),notePress('Delete statement '+n.id+' for good','delete '+n.id,()=>api('app-notes/line/'+n.id+'/delete',{revision:n.revision})))
 row.append(n.archived?notePress('Bring back statement '+n.id,'back '+n.id,()=>api('app-notes/line/'+n.id+'/back',{revision:n.revision})):notePress('Set statement '+n.id+' aside','aside '+n.id,()=>api('app-notes/line/'+n.id+'/aside',{revision:n.revision})),gone)
 return row
}
const NOTE_PARTS={purpose:'What it is for',map:'Which file does what',rules:'What must stay true',said:'What you have said',open:'Open problem'}
function noteParts(){
 if(noting.parts)return noting.parts
 const p=noting.parts={status:el('p',''),pick:el('select',''),where:el('p',''),link:el('a','Open this page on GitHub to correct it'),page:el('div',''),yours:el('div','')}
 const label=el('label','App');p.pick.ariaLabel='App';p.pick.className=label.className='field';label.append(p.pick)
 p.status.role='status';p.pick.onchange=()=>{noting.app=p.pick.value;noting.data=null;noting.drawn='';p.page.replaceChildren();p.yours.replaceChildren();loadNotes()}
 p.link.target='_blank';p.link.rel='noopener noreferrer';p.where.append(p.link);p.page.className='areapage'
 const head=el('summary','Area pages');head.key='appnotes'
 notesBox.replaceChildren(head,el('p','What Atlas and your coding tools know about each area. Agents here are given the same page.'),label,p.status,p.where,p.page,p.yours)
 return p
}
function drawNotes(){
 const p=noteParts(),l=noting.list,d=noting.data
 p.status.textContent=noting.lost;p.page.hidden=p.yours.hidden=p.where.hidden=!!noting.lost||!d
 if(!l)return
 const names=l.apps.map(a=>a.name+(a.yours?' ('+a.yours+' of yours)':''))
 if(p.pick.children.length!==names.length||names.some((t,i)=>p.pick.children[i].textContent!==t)){p.pick.replaceChildren(...l.apps.map((a,i)=>option(a.id,names[i])));p.pick.value=noting.app}
 if(!d)return
 const now=JSON.stringify(d);if(now===noting.drawn)return
 noting.drawn=now
 p.link.href='https://github.com/colejalexander-rgb/atlas-public/blob/main/'+d.file
 p.page.replaceChildren(...(d.text?notePage(d.text):[el('p','This copy of Atlas has no page for this app.')]))
 const live=d.notes.filter(n=>!n.archived),aside=d.notes.filter(n=>n.archived),out=[]
 if(d.notes.length)out.push(el('h3','What you wrote in Atlas'),el('p','The page does not hold these. '+(d.handed?'Builders of a ticket’s job here are still given the ones in use, unless one matches your private list.':'No agent is given them, as Atlas has no private word list.')),...live.map(n=>noteRow(n,NOTE_PARTS)))
 if(aside.length){const old=el('details','');old.append(el('summary','Set aside ('+aside.length+')'),...aside.map(n=>noteRow(n,NOTE_PARTS)));old.open=!!noting.aside;old.ontoggle=()=>{noting.aside=old.open};out.push(old)}
 p.yours.replaceChildren(...out)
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
 }catch(e){if(old())return;noting.lost='The area pages are unavailable. '+e.message;noting.data=null;noting.drawn=''}
 drawNotes()
}
notesBox.ontoggle=()=>{if(notesBox.open)loadNotes()}
// Signing out leaves nothing behind.
function forgetNotes(){noting.asked++;noting.list=noting.data=noting.parts=null;noting.drawn=noting.lost='';noting.aside=false;noting.app='job-search';notesBox.open=false;notesBox.replaceChildren()}
