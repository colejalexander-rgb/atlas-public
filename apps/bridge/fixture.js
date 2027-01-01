const g=require('./gig-core.js');
const inputs=[
{date:'2026-12-27',app:'Mixed',settled:'100',bonus:'10',miles:'60',minutes:'240',cost:'0.35',toll:'0',reserve:'20'},
{date:'2026-12-28',app:'Mixed',settled:'45.37',bonus:'1.25',miles:'12.37',minutes:'94.75',cost:'0.36',toll:'2.11',reserve:'17.25'},
{date:'2026-12-28',app:'Mixed',settled:'45.37',bonus:'1.25',miles:'12.37',minutes:'94.75',cost:'0.36',toll:'2.11',reserve:'17.25'},
{date:'2026-12-29',app:'Example',settled:'10',bonus:'0',miles:'100.01',minutes:'62.5',cost:'0.35',toll:'1.25',reserve:'20'}
];
const rows=inputs.map((f,i)=>({shift_id:'sample-shift-'+(i+1),...f,...g.shift(f)})),keys=Object.keys(rows[0]);
const esc=v=>{let s=String(v??'');if(/^[=+@-]/.test(s)&&!/^[-]?\d+(\.\d+)?$/.test(s))s="'"+s;return '"'+s.replaceAll('"','""')+'"'};
console.log(JSON.stringify({rows,csv:keys.join(',')+'\n'+rows.map(r=>keys.map(k=>esc(r[k])).join(',')).join('\n'),aggregate:g.aggregate(rows)}))
