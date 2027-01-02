// Draw every section of the page from a real overview, with a stand-in for the browser. Layout is not checked here.
const assert=require('node:assert/strict'),vm=require('node:vm'),fs=require('node:fs')
const data=JSON.parse(fs.readFileSync(0,'utf8'))
const {libraries,code}=require('./page_parts.cjs')
function node(tag){return {tag,style:{},dataset:{},children:[],value:'',textContent:'',setAttribute(k,v){this[k]=v},classList:{toggle(){},add(){},remove(){}},querySelectorAll:()=>[],contains:()=>false,append(...i){this.children.push(...i)},replaceChildren(...i){this.children=i},focus(){}}}
const nodes={},$=id=>nodes[id]??=node(id)
const ctx={$,menu(){},URL,setInterval(){},setTimeout,clearTimeout,AbortSignal,crypto:require('node:crypto'),document:{createElement:node,createElementNS:(ns,tag)=>node(tag),addEventListener(){},querySelector:()=>null,querySelectorAll:()=>[],body:{classList:{toggle(){}}}},
 fetch:async path=>({ok:true,json:()=>data[path.slice(4)]??data[path.slice(4).split('?')[0]]??{}})}
vm.createContext(ctx)
for(const library of libraries)vm.runInContext(library,ctx)
vm.runInContext(code,ctx)
const walk=(n,out)=>{if(typeof n==='string'){out.push(n);return out}
 if(n.tag!=='pre'){if(typeof n.textContent==='string')out.push(n.textContent);for(const c of n.children||[])walk(c,out)}return out}
async function main(){
 $('#token').value='x'
 await $('#connect').onclick()
 assert.equal($('#ws-message').textContent,'Signed in to Atlas')
 const press=t=>$('#tabs').children.find(n=>n.textContent===t).onclick()
 press('Apps')
 await new Promise(r=>setTimeout(r,20))
 const seen=[]
 const apps=()=>$('#ws-content').children.find(n=>n.section==='Apps'&&n.children.length)
 const row=apps().children.find(n=>n.id==='apps')
 for(const b of [...row.children]){
  await b.onclick();await new Promise(r=>setTimeout(r,40));walk(apps(),seen)
  // The owner's GigCheck has views of its own.
  const own=apps().children.flatMap(n=>n.children||[]).find(n=>n.id==='gig')
  for(const v of [...(own?.children[1]?.children||[])]){v.onclick();walk(apps(),seen)}
  const strips=apps().children.flatMap(n=>n.children||[]).find(n=>n.id==='bur')
  for(const v of [...(strips?.children[0]?.children||[])]){v.onclick();walk(apps(),seen)}
  // These two stand under the settings of Job Search. A browser draws the others, in smoke_jobset.py.
  const day=apps().children.flatMap(n=>[n,...(n.children||[])]).find(n=>n.id==='jobday')
  // The list of every job is read once its view is opened.
  if(day){vm.runInContext("jobs.view='all';drawJobs()",ctx);await new Promise(r=>setTimeout(r,40));walk(apps(),seen);vm.runInContext("jobs.view='today';drawJobs()",ctx)}
  if(day)for(const part of ['owner','fetching']){vm.runInContext('openJobSettings',ctx)(part);await new Promise(r=>setTimeout(r,20));walk(day,seen)}
 }
 press('Status')
 await new Promise(r=>setTimeout(r,20))
 const service=n=>n.children?.flatMap(c=>/^History of/.test(c.textContent)?[c]:service(c))||[]
 for(const b of service($('#ws-content')))await b.onclick()
 press('Agents')
 await new Promise(r=>setTimeout(r,20))
 walk($('#ws-content'),seen)
 press('Development')
 await new Promise(r=>setTimeout(r,20))
 // The lines of code are drawn only once their line is pressed.
 const place=n=>n.className?.startsWith('code-place')?n:(n.children||[]).map(c=>typeof c==='string'?null:place(c)).find(Boolean)
 place($('#ws-content'))?.children[0].children[0].onclick()
 for(const id of ['#status','#hosts','#controls','#ws-content'])walk($(id),seen)
 const text=seen.join('\n')
 assert.doesNotMatch(text,/undefined|NaN|\[object|null/)
 for(const no of data.absent??[])assert.ok(!text.includes(no),'should not be on the page: '+no)
 for(const want of data.expect)assert.ok(text.includes(want),'missing on the page: '+want)
}
main().catch(e=>{console.error(e.message);process.exitCode=1})
