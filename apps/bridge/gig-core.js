/* All inputs are decimal strings, at most 2 decimal places. BigInt fixed point. */
(function(root){
function fixed(v,name,positive=false){
 if(!/^\d{1,7}(?:\.\d{1,2})?$/.test(String(v).trim()))throw Error(name+' must be a nonnegative number, up to two decimal places');
 let [a,b='']=String(v).trim().split('.'),n=BigInt(a)*100n+BigInt(b.padEnd(2,'0'));
 if(positive&&n===0n)throw Error(name+' must be greater than zero');return n;
}
const ceil=(n,d)=>(n+d-1n)/d;
function round(n,d){return n<0n?-round(-n,d):(n+d/2n)/d}
const cents=(n)=>{let x=BigInt(n);return (x<0n?'-':'')+'$'+(x<0n?-x:x)/100n+'.'+String((x<0n?-x:x)%100n).padStart(2,'0')};
function offer(o){
 let p=fixed(o.pay,'Pay'),out=fixed(o.out,'Outbound miles'),extra=fixed(o.extra,'Extra miles'),mins=fixed(o.minutes,'Total minutes',true),cost=fixed(o.cost,'Cost/mile'),target=fixed(o.target,'Hourly target',true),toll=fixed(o.toll??'0','Tolls');
 // net numerator uses cents times 100; target time numerator uses cents times 6000.
 let n=p*100n-(out+extra)*cost-toll*100n, min=ceil(((out+extra)*cost+toll*100n)*60n+mins*target,6000n);
 return {minimumCents:Number(min),netCents:Number(round(n,100n)),hourlyCents:Number(round(n*60n,mins)),meets:n*60n>=mins*target,maxWholeMinutes:n<=0n?0:Number(n*60n/(target*100n))};
}
function card(o){
 let ds=String(o.distances).split(',').map(v=>v.trim()).filter(Boolean);if(!ds.length||ds.length>8)throw Error('Use 1–8 distances');
 let speeds=fixed(o.speed,'Speed mph',true),wait=fixed(o.wait,'Wait minutes'),cost=fixed(o.cost,'Cost/mile'),target=fixed(o.target,'Hourly target',true);
 return ds.map(x=>{let d=fixed(x,'Distance',true);return {distance:Number(d)/100,cells:[0n,50n,100n].map(r=>{
 let total=d*(100n+r); // miles hundredths * 100
 let min100=wait+ceil(total*60n,speeds); // round time UP to hundredth minute
 let amount=ceil(total*cost*60n+min100*target*100n,600000n);
 return {minimumCents:Number(amount),minutes:Number(min100)/100};
 })};});
}
function shift(o){
 let pay=fixed(o.settled,'Settled payout'),bonus=fixed(o.bonus,'Included bonus'),miles=fixed(o.miles,'Total miles'),mins=fixed(o.minutes,'Total minutes',true),cost=fixed(o.cost,'Cost/mile'),toll=fixed(o.toll,'Tolls'),rate=fixed(o.reserve,'Tax reserve percent');
 if(bonus>pay)throw Error('Bonus must be part of settled payout');if(rate>=10000n)throw Error('Tax reserve must be below 100%');
 let vehicle=miles*cost,net=pay*100n-vehicle-toll*100n,tax=pay*rate,spent=round(net*100n-tax,10000n);
 return {payCents:Number(pay),bonusCents:Number(bonus),miles:Number(miles)/100,minutes:Number(mins)/100,vehicleCents:Number(round(vehicle,100n)),tollCents:Number(toll),preTaxCents:Number(round(net,100n)),hourlyCents:Number(round(net*60n,mins)),hourlyWithoutBonusCents:Number(round((net-bonus*100n)*60n,mins)),reserveCents:Number(round(tax,10000n)),spendableCents:Number(spent)};
}
function aggregate(rows,monthlyTarget='2500'){let s=rows.reduce((a,r)=>{for(let k of ['payCents','bonusCents','vehicleCents','tollCents','preTaxCents','reserveCents','spendableCents','miles','minutes'])a[k]=(a[k]||0)+r[k];return a;},{});let target=Number(fixed(monthlyTarget,'Monthly target'));return {...s,weeklyTargetCents:Math.ceil(target*12/52),gapCents:Math.max(0,Math.ceil(target*12/52)-(s.spendableCents||0)),hourlyCents:s.minutes?Math.round(s.preTaxCents*60/s.minutes):null}}
function payout(q,rate,paid){let due=round(fixed(q,'Quantity')*fixed(rate,'Rate'),100n),p=fixed(paid,'Paid');return {dueCents:Number(due),paidCents:Number(p),differenceCents:Number(due-p)}}
// A random ID given once, when a shift is recorded. Exports carry it so an import can tell shifts apart.
function shiftId(){return 'gc-'+Array.from(globalThis.crypto.getRandomValues(new Uint8Array(12)),b=>b.toString(16).padStart(2,'0')).join('')}
// What the accepted offers promised, against the shift as it was logged afterwards. A positive gap means it did better.
function compare(offers,actual){
 if(!offers.length)throw Error('Add at least one accepted offer');
 let t=offers.reduce((a,o)=>{a.pay+=fixed(o.pay,'Pay');a.miles+=fixed(o.out,'Outbound miles')+fixed(o.extra,'Extra miles');a.minutes+=fixed(o.minutes,'Total minutes',true);return a},{pay:0n,miles:0n,minutes:0n});
 let forecast={payCents:Number(t.pay),miles:Number(t.miles)/100,minutes:Number(t.minutes)/100};
 let diff=(k,scale)=>Math.round((actual[k]-forecast[k])*scale)/scale;
 return {forecast,payGapCents:actual.payCents-forecast.payCents,milesGap:diff('miles',100),minutesGap:diff('minutes',100)};
}
let api={fixed,cents,offer,card,shift,shiftId,aggregate,payout,compare};if(typeof module!=='undefined')module.exports=api;else root.G=api;
})(globalThis);
