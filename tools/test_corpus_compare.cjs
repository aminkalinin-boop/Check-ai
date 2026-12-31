const fs=require('node:fs'),vm=require('node:vm'),assert=require('node:assert/strict');
global.window=global;
global.JSZip=require('../vendor/jszip.min.js');
vm.runInThisContext(fs.readFileSync('index.html','utf8').split('<script>').at(-1).split('let RES = null;')[0]);
(async()=>{
  const text='Один пример для статьи. Второй пример содержит больше слов.';
  const result=await analyzeFile(new File([text],'sample.txt'));
  const before=JSON.stringify(result.verdict);
  const target=result.stats.researchV2.total;
  const entry=(id,avg)=>JSON.stringify({id,status:'review',path:'private-path',vocabulary:{'private-word':2},
    features:{n:400,avg},approved:true,origin:'human',evidence:'private-note'});
  const data=[entry('A',1),entry('A',2),'broken',entry('B',3),'{"status":"duplicate"}',
    entry('C',8).replace('human','unknown')].join('\r\n');
  const file=new Blob([data]);
  const all=await CorpusCompare.read(file,target,false);
  assert.deepEqual(all.stats,{lines:6,used:3,invalid:1,skipped:0,duplicates:2});
  const filtered=await CorpusCompare.read(file,target,true);
  assert.equal(filtered.stats.used,2);
  assert.equal(filtered.rows[0].p50,2);
  assert.equal(filtered.rows[0].p10,1.2);
  assert.equal(filtered.rows[0].p90,2.8);
  assert.equal((await CorpusCompare.read(new Blob(['{}']),target,false)).rows.length,0);
  await assert.rejects(CorpusCompare.read(file,target,false,AbortSignal.abort()),{name:'AbortError'});
  const bulk=await CorpusCompare.read(new Blob([Array.from({length:3080},(_,i)=>entry(String(i),i)).join('\n')]),target,false);
  assert.equal(bulk.stats.used,3080);
  assert.equal(bulk.rows[0].p50,1539.5);
  const zero=await CorpusCompare.read(new Blob([entry('zero',0).replace('"n":400','"n":0')]),target,false);
  assert.equal(zero.stats.invalid,1);
  assert.equal(zero.stats.used,0);
  result.stats.corpusComparison=filtered;
  const doc=await buildReportDocx(result);
  const xml=await (await JSZip.loadAsync(await doc.arrayBuffer())).file('word/document.xml').async('string');
  assert.match(xml,/Локальный корпус/);
  assert.doesNotMatch(xml+JSON.stringify(filtered),/private-/);
  assert.equal(before,JSON.stringify(result.verdict));
  console.log('Corpus, stream, cancellation, privacy and Word checks passed');
})().catch(e=>{console.error(e);process.exitCode=1});
