// The balance day by day (ORBIT-01, ORB-13). It reads nothing itself and draws nothing. A day without a kept balance is a gap, never a guess.
const AtlasHistory=(()=>{
 const DAY=864e5,back=(day,n)=>new Date(Date.parse(day)-n*DAY).toISOString().slice(0,10)
 /* kept: [[day, cents]] in the order of the days. span: how many days, the last one being today. */
 function over(kept,span,today){
  const known=new Map(kept),days=[...Array(span)].map((_,i)=>back(today,span-1-i)).map(day=>({day,cents:known.get(day)??null})),have=days.filter(d=>d.cents!==null),gaps=[]
  days.forEach((d,i)=>{if(d.cents!==null)return;const g=gaps.at(-1);if(g&&i&&days[i-1].cents===null){g.to=d.day;g.days++}else gaps.push({from:d.day,to:d.day,days:1})})
  // The first and the last of equal days both hold, so the earliest is named.
  const pick=better=>have.reduce((m,d)=>!m||better(d.cents,m.cents)?d:m,null),opening=have[0]||null,latest=have.at(-1)||null
  return {days,gaps,opening,latest,low:pick((a,b)=>a<b),high:pick((a,b)=>a>b),change:have.length>1?latest.cents-opening.cents:null,missing:span-have.length,
   // Runs of days in a row. Only these are joined by a line.
   runs:days.reduce((out,d,i)=>{if(d.cents!==null)i&&days[i-1].cents!==null?out.at(-1).push(i):out.push([i]);return out},[])}
 }
 return {over}
})()
if(typeof module!=='undefined')module.exports=AtlasHistory
