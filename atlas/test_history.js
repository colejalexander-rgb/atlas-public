// The balance day by day. ORBIT-01, ORB-13. Run with node test_history.js
const assert=require('node:assert/strict'),{over,newest}=require('./history.js')
const kept=[['2026-10-01',1],['2026-12-25',500],['2026-12-26',300],['2026-12-29',900],['2026-12-30',300]],tests={
 'opening, lowest, highest and change with their days'(){const h=over(kept,7,'2026-12-31');assert.deepEqual([h.opening,h.low,h.high,h.latest,h.change],[{day:'2026-12-25',cents:500},{day:'2026-12-26',cents:300},{day:'2026-12-29',cents:900},{day:'2026-12-30',cents:300},-200])},
 'a missing day is a gap, no line crosses it, and today is only waiting'(){const h=over(kept,7,'2026-12-31');assert.deepEqual(h.gaps,[{from:'2026-12-27',to:'2026-12-28',days:2}]);assert.deepEqual(h.runs,[[0,1],[4,5]]);assert.deepEqual([h.missing,h.waiting],[2,true]);assert.deepEqual(over(kept,7,'2027-01-02').gaps.at(-1),{from:'2026-12-31',to:'2027-01-01',days:2});assert.equal(over(kept,6,'2026-12-30').waiting,false);assert.equal(h.days.length,7);assert.equal(h.days[2].cents,null)},
 'only the days asked for'(){assert.equal(over(kept,90,'2026-12-31').opening.day,'2026-12-25');assert.equal(over(kept,92,'2026-12-31').opening.day,'2026-10-01');assert.deepEqual(over(kept,30,'2026-12-31').days[0].day,'2026-12-02')},
 'nothing known, one day, zero and less than zero'(){
  const none=over([],7,'2026-12-31');assert.deepEqual([none.opening,none.low,none.change,none.missing,none.gaps.length],[null,null,null,6,1]);const one=over([['2026-12-31',5]],7,'2026-12-31');assert.deepEqual([one.change,one.runs],[null,[[6]]])
  const low=over([['2026-12-30',0],['2026-12-31',-50]],7,'2026-12-31');assert.deepEqual([low.opening.cents,low.low.cents,low.change],[0,-50,-50])},
 'a bank that is a day ahead'(){assert.equal(newest([['2027-01-01',5]],'2026-12-31'),'2027-01-01');assert.equal(newest([['2027-01-02',5]],'2026-12-31'),'2026-12-31');assert.equal(newest([],'2026-12-31'),'2026-12-31')},
 'a year and a leap day'(){assert.deepEqual(over([],7,'2028-03-02').days.map(d=>d.day.slice(5)),['02-25','02-26','02-27','02-28','02-29','03-01','03-02'])},
}
for(const [name,run] of Object.entries(tests)){try{run()}catch(e){console.error('FAILED '+name);throw e}}
console.log(Object.keys(tests).length+' passed')
