// What a shift was expected to bring against what it brought, also worked out here and kept nowhere.
function forecastForm(){
 const box=el('div',''),grid=el('div',''),fields={},answer=el('p','');box.className='host';grid.className='fields';answer.role='status'
 box.append(el('h3','Compare a shift with its forecast'),el('p','Use totals for the whole shift, with every mile and minute.'))
 for(const [key,label] of [['pay','Forecast pay, $'],['miles','Forecast miles'],['minutes','Forecast minutes'],['paid','Actual pay, $'],['driven','Actual miles'],['spent','Actual minutes']]){
  const l=el('label',label),n=el('input','');n.type='number';n.inputMode='decimal';n.className='field';l.append(n);grid.append(l);fields[key]=[label.replace(', $',''),n]
 }
 const read=(key,positive)=>{
  const [name,n]=fields[key],v=String(n.value??'').trim().replace(/^\./,'0.')
  try{G.fixed(v,name,positive)}catch{throw Error(name+': enter '+(positive?'a number above zero':'zero or a higher number')+', with at most two decimals.')}
  return v
 }
 const go=el('button','Compare');go.className='primary'
 go.onclick=()=>{
  try{
   const planned={pay:read('pay'),out:read('miles'),extra:'0',minutes:read('minutes',true)}
   const s=G.shift({settled:read('paid'),bonus:'0',miles:read('driven'),minutes:read('spent',true),cost:'0',toll:'0',reserve:'0'}),r=G.compare([planned],s),f=r.forecast
   const line=(name,gap,size,more,less,actual,forecast)=>name+': '+(gap?size+' '+(gap>0?more:less)+' than forecast':'same as forecast')+' ('+actual+' against '+forecast+'). '
   answer.textContent=(line('Pay',r.payGapCents,usd(Math.abs(r.payGapCents)),'more','less',usd(s.payCents),usd(f.payCents))
    +line('Miles',r.milesGap,Math.abs(r.milesGap),'more','fewer',s.miles,f.miles)+line('Minutes',r.minutesGap,Math.abs(r.minutesGap),'more','fewer',s.minutes,f.minutes)).trim()
  }catch(e){answer.textContent=e.message}
 }
 box.append(grid,go,answer)
 return box
}
