const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const path = require('node:path');
const html = fs.readFileSync(path.join(__dirname,'../result/index.html'),'utf8');
const helpers = html.slice(html.indexOf('function minorUnit('),html.indexOf('function fmtHour('));
const world = html.slice(html.indexOf('async function buildWorldHook('),html.indexOf('function countryForZone('));
async function compare(currency, price, unit, rates, destPrice, lang='fi') {
  const elements = {};
  const ctx=vm.createContext({
    lang, zoneCode:'FI', kwh:2, device:'washer', deviceLabel:'washer', waitHours:24,
    ZONE_META:{}, localizedZoneName:(_c,n)=>n, trim:n=>String(n), countryForZone:c=>c,
    withLang:()=>'', qs:{get:()=>null}, t:(_l,key,...args)=>[key,...args].join(' '),
    document:{getElementById:id=>elements[id]??(elements[id]={})},
    fetchJSON:async url=>url.includes('frankfurter')?{rates}:
      url.endsWith('zone=DE')?{price:destPrice,currency:'EUR',unit:'c/kWh'}:
      {price:null,currency:'EUR',unit:'c/kWh'},
  });
  vm.runInContext(helpers+'\n'+world,ctx);
  await ctx.buildWorldHook({currency,price,unit},0);
  return {text:elements.worldText?.textContent, formatted:ctx.fmtUnitPrice(price,unit,currency)};
}
(async()=>{
  let result = await compare('EUR',20,'c/kWh',{EUR:0.9},10);
  assert.match(result.text,/€0\.20 \(EUR\)/);
  assert.doesNotMatch(result.text,/\$/);
  assert.match(result.formatted,/snt\/kWh/);
  result = await compare('JPY',30,'JPY/kWh',{EUR:0.9,JPY:150},10,'ja');
  assert.match(result.text,/¥33 \(JPY\)/);
  result = await compare('AUD',60,'c/kWh',{EUR:0.9,AUD:1.5},10,'en');
  assert.match(result.text,/A\$0\.33 \(AUD\)/);
  assert.match(result.formatted,/AUD c\/kWh/);
  result = await compare('USD',40,'c/kWh',{EUR:0.9},10,'en');
  assert.match(result.text,/\$0\.22 \(USD\)/);
  result = await compare('EUR',10,'c/kWh',{EUR:0.9},30);
  assert.match(result.text,/€0\.60 \(EUR\)/);
  result = await compare('JPY',30,'JPY/kWh',{EUR:0.9,JPY:0},10,'ja');
  assert.equal(result.text,undefined);
  console.log('World comparison local currency tests passed (6 scenarios)');
})().catch(err=>{console.error(err);process.exitCode=1;});
