const fs=require('node:fs'),vm=require('node:vm'),assert=require('node:assert/strict');
const html=fs.readFileSync('index.html','utf8');
const code=html.split('<script>').at(-1).split('let RES = null;')[0];
global.window=global;
global.JSZip=require('../vendor/jszip.min.js');
vm.runInThisContext(code);
(async()=>{
 const text='Введение\n'+('Доля выросла с 10% до 15% на 5%. Изменение спроса зависит от уровня доходов населения и условий договора.\n').repeat(10)+'Заключение\nПолучены данные.';
 const result=await analyzeFile(new File([text],'test.txt'));
 const file=await buildReportDocx(result);
 const xml=await (await JSZip.loadAsync(await file.arrayBuffer())).file('word/document.xml').async('string');
 console.log(result.verdict.text,xml.length);
 if(!process.argv.includes('--baseline')){
   const r=result.stats.researchV2;
   assert.equal(r.sections.length,2);
   assert.equal(r.economics.length,10);
   assert.ok(xml.includes('MTLD'));
 }
})().catch(e=>{console.error(e.message,e.stack.split('\n').slice(1,3));process.exitCode=1});
if(!process.argv.includes('--baseline')){
  const {Worker}=require('node:worker_threads');
  const source='const {parentPort}=require("node:worker_threads");const engine=('+createResearchV2.toString()+')({});parentPort.once("message",a=>parentPort.postMessage(engine.analyze(a)));';
  const w=new Worker(source,{eval:true});
  w.once('message',r=>assert.equal(r.total.n,600));
  w.postMessage(Array.from({length:300},(_,i)=>({i,text:'Научная статья.'})));
}
