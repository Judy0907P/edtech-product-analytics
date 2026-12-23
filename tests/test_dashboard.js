// Run the standalone report script with lightweight DOM stubs.
const fs=require('fs'),assert=require('node:assert/strict');
const script=fs.readFileSync(require('path').join(__dirname,'../dashboard.html'),'utf8').split('<script>')[1].split('</script>')[0];
const elements={},buttons=Array.from({length:3},()=>({setAttribute(){}}));
global.Option=class {constructor(text){this.value=text}};
global.document={body:{style:{setProperty(){}}},querySelectorAll:()=>buttons,querySelector:key=>elements[key]??={add(option){this.value??=option.value},value:key==='input'?1:undefined,max:459,setAttribute(){}}};
eval(script+`
for(const [name,c] of Object.entries(groups)){
 picker.value=name;
 for(const tab of tabs){
  tab.onclick();picker.onchange();
  const report=$('#report').innerHTML;
  assert(!/undefined|NaN|Infinity/.test(report),name+' '+current);
  assert(report.includes(['Practice funnel','Multimedia behavior','Refund behavior'][current]));
 }
 for(let n of windows)for(let key of ['d'+n,'p'+n])for(let suffix of ['','N']){
  assert.equal(Object.values(c.months).reduce((a,m)=>a+(m[key+suffix]||0),0),c[key+suffix])
 }
 for(let [prefix,total] of [['days',c.users],['depth',c.users],['lag',c.u_pay]]){
  assert.equal(Array.from({length:6},(_,i)=>c[prefix+i]||0).reduce((a,b)=>a+b),total)
 }
 assert(c.five<=c.second&&c.second<=c.u_answered&&c.u_answered<=c.u_starts);
 assert.equal(c.starts,c.completed);
 assert.equal(rank(c,'pay').reduce((a,k)=>a+c[k],0),c.pay);
 assert.equal(rank(c,'refund').reduce((a,k)=>a+c[k],0),c.refund);
 console.log(name,'passed')
}`)
