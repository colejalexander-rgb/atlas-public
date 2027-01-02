// The top of Development answers "does anything need me?" (issue 223). Each part of the page tells its own tile what
// it read. A new question is a new line in DEVTILES and a call to sayTile() where its answer is read.
const DEVTILES=[['version','Atlas version',()=>updateBox],['changes','Changes',()=>changesBox],['features','Features',()=>featuresBox],['lines','Lines of code',()=>linesPlace],['work','Work and usage',()=>workPlace]]
const devBox=el('div',''),devTiles={};let linesPlace=null
devBox.className='dev-tiles'
for(const [key,label,where] of DEVTILES){
 const b=el('button',''),value=el('strong','…'),note=el('small','');b.type='button';b.append(el('span',label),value,note);b.tile=key
 b.onclick=()=>{
  const to=where();if(!to)return
  // The graph and the work figures open and close under their tile, which keeps the keyboard.
  if(key==='lines'||key==='work'){to.querySelector('button').click();return}
  to.scrollIntoView?.({block:'start'});const head=to.querySelector('h2')||to;head.tabIndex=-1;head.focus({preventScroll:true})
 }
 devBox.append(b);devTiles[key]={b,value,note}
}
const sayOpen=(open,key='lines')=>{devTiles[key].b.ariaExpanded=String(open)}
// Nothing to say yet is a pause mark, never a zero.
function sayTile(key,value='…',note='',tone=''){const t=devTiles[key];t.value.textContent=value;t.note.textContent=note;t.b.className=tone}
function tellLines(code,place){linesPlace=place||null;const last=code?.trend?.at?.(-1);last&&place?sayTile('lines',last[1].toLocaleString(),''):sayTile('lines','unknown','Not counted here')}
function tellWork(code,place){const last=code?.work?.week?.at?.(-1);last&&place?sayTile('work',many(last[1],'merged','merged'),workName('week',last[0])):sayTile('work','unknown','Not counted here')}
function forgetTiles(){linesPlace=null;workPlace=null;for(const key in devTiles){sayTile(key);devTiles[key].b.ariaExpanded=null}}
function tellFeatures(){
 if(!growth.data)return
 const stuck=growth.data.filter(f=>AtlasToday.blocked(f)).length,mine=growth.data.filter(f=>f.stage==='waiting for the owner').length
 if(failed)return sayTile('features','unknown','Atlas could not be read','warn')
 sayTile('features',!growth.data.length?'None recorded':stuck?stuck+' blocked':'None blocked',[mine&&many(mine,'waits for you','wait for you'),!bare&&growth.data.length&&'sample data'].filter(Boolean).join(' · '),stuck||mine?'warn':'')
}
