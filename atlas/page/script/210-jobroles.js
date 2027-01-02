// Titles the owner does not search for that their skills fit (JOB-33). job_roles.py works them out. A press puts one into the limits form, and only Save keeps it.
const roles={data:null,lost:'',asked:0,open:false,want:null,kinds:{}}
function roleBox(){
 if(!roles.box){const b=roles.box=el('details',''),s=roles.head=el('summary','Titles you could add');s.key='roles';b.className='day-card jobroles';roles.body=el('div','');b.append(s,roles.body);b.ontoggle=()=>{roles.open=b.open}}
 return roles.box
}
async function loadRoles(){
 const current=session,mine=++roles.asked;let d=null,lost=''
 try{d=await api('job-search/roles',undefined,false,15);if(!d?.roles)throw Error('Atlas sent nothing to show.')}catch(e){lost=e.message;d=null}
 if(current!==session||mine!==roles.asked||!roles.box)return
 roles.lost=lost;if(d)roles.data=d
 drawRoles()
}
function drawRoles(){
 const d=roles.data,now=JSON.stringify([d,roles.lost]);if(roles.drawn===now)return;roles.drawn=now
 const held=roles.box.contains?.(document.activeElement)&&document.activeElement.key
 roles.head.textContent='Titles you could add'+(d?.roles.length?' ('+d.roles.length+')':d&&!d.problem?': none found yet':'')
 const out=roles.lost?[el('p',(d?'Not updated. ':'This could not be read. ')+roles.lost),jobButton('Try again',loadRoles,'roles again')]:[]
 if(d)out.push(el('p',d.problem?flat(d.problem)+'.':d.roles.length?'You do not search for these titles. Each is in at least 2 postings that name 3 or more of your skills and that your other rules allow. A posting Atlas does not hold was judged when fetched, so a change can take a week to show here. Nothing changes until you save it.':'No title you do not search for is in 2 postings that name 3 of your skills and pass your other rules. Fetches add to what is looked at.'),...(d.problem?[]:d.roles.map(r=>roleRow(r,d.kinds))))
 roles.body.replaceChildren(...out)
 if(held)[...roles.box.querySelectorAll('button,summary,select')].find(b=>b.key===held)?.focus({preventScroll:true})
}
function roleRow(r,kinds){
 const box=el('section',''),have=el('ul',''),some=el('ul',''),add=el('div','');box.className='jobrole';add.className='limitadd';some.className='roleposts'
 have.append(...r.have.map(([w,line])=>el('li',w+': '+(line?'your record says “'+clipped(flat(line))+'”':'no checked line of your record says it'))))
 some.append(...r.examples.map(e=>{const l=el('li',''),words=flat(e.title)+' · '+[e.company,e.location].filter(Boolean).map(flat).join(' · ');if(e.id)l.append(jobButton(words,()=>showJob(e.id),'role job '+e.id));else l.append(el('span',words),original(e.url));return l}))
 const chosen=()=>kinds.includes(roles.kinds[r.role])?roles.kinds[r.role]:kinds[0],pick=el('select','');pick.className='field';pick.key='role kind '+r.role;pick.ariaLabel='Kind of work for '+r.role;pick.append(...kinds.map(k=>{const o=el('option',k);o.value=k;return o}));pick.value=chosen();pick.onchange=()=>{roles.kinds[r.role]=pick.value}
 add.append(...(kinds.length>1?[pick]:[]),jobButton('Add to titles searched',()=>{roles.want=[chosen(),r.role];openJobSettings('limits');roleWanted()},'role add '+r.role))
 box.append(el('h4',r.role),el('p',many(r.jobs,'posting')+(r.lack.length?'. Asked and not in your resumes: '+r.lack.map(([w,n])=>w+' ('+n+')').join(', '):'. Nothing asked is missing from your resumes, as far as the words show')+'.'),have,some,add)
 return box
}
// Into the field of that kind of work, as typed there. It is tried like any change and saved only by Save.
function roleWanted(){
 if(!roles.want||!lim.draft||jobs.view!=='settings'||jobs.part!=='limits'||lim.busy)return      // during a save it waits: the form is filled again after
 const [kind,role]=roles.want,add=lim.adds.find(a=>a.field.key==='field Add a title to '+kind);if(!add)return
 roles.want=null;const said=lim.said.textContent;add.field.value=role;add();const fold=add.field.closest('details');if(fold)fold.open=true
 limitSay((said?said+' ':'')+'“'+role+'” is added to '+kind+'. Press Save to keep it, or Put back.');add.field.focus()
}
function forgetRoles(){const asked=roles.asked+1;roles.box?.replaceChildren();for(const k in roles)delete roles[k];Object.assign(roles,{data:null,lost:'',asked,open:false,want:null,kinds:{}})}
