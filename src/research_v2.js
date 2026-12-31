// Independent descriptive profile. No score, network, persistent text or findings.
function createResearchV2(registry){
 const service='и в во из на к по при а но или для об о от до с со за без у под над через не бы же что как чтобы если'.split(' ');
 const dictionary=new Set(service);
 const words=s=>s.toLowerCase().match(/\p{L}+(?:-\p{L}+)*/gu)||[];
 const sum=a=>a.reduce((x,y)=>x+y,0);
 const mean=a=>a.length?sum(a)/a.length:null;
 function counts(a){
   const m=new Map();
   for(const x of a)m.set(x,(m.get(x)||0)+1);
   return m;
 }
 function entropy(a){
   if(!a.length)return null;
   let h=0;
   for(const n of counts(a).values()){const p=n/a.length;h-=p*Math.log2(p)}
   return h;
 }
 function mattr(w,k=400){
   if(w.length<k)return null;
   const m=counts(w.slice(0,k));
   let total=m.size;
   for(let i=k;i<w.length;i++){
     const x=w[i-k],n=m.get(x);
     if(n===1)m.delete(x);else m.set(x,n-1);
     m.set(w[i],(m.get(w[i])||0)+1);
     total+=m.size;
   }
   return total/k/(w.length-k+1);
 }
 function factors(w){
   let n=0,f=0;
   const seen=new Set();
   for(const x of w){
     seen.add(x);
     if(seen.size/++n<=.72){f++;seen.clear();n=0}
   }
   if(n)f+=(1-seen.size/n)/.28;
   return f?w.length/f:null;
 }
 function repeat(a){return a.length>1?1-new Set(a).size/a.length:null}
 function profile(rows){
   const text=rows.map(r=>r.text).join('\n'),w=rows.flatMap(r=>r.tokens),n=w.length;
   const sent=rows.flatMap(r=>r.sent),l=sent.map(s=>s.length),avg=mean(l);
   const v=l.length>1?mean(l.map(x=>(x-avg)**2)):null;
   const ordered=l.slice().sort((a,b)=>a-b),mid=Math.floor(l.length/2);
   const chars=Array.from(text.toLowerCase().replace(/\s+/g,' '));
   const freq=counts(w),p=rows.map(r=>r.tokens.length),pm=mean(p);
   const histogram=a=>[a.filter(x=>x<=10).length,a.filter(x=>x>10&&x<=30).length,a.filter(x=>x>30).length];
   const mt=n>=100?[factors(w),factors(w.slice().reverse())]:[];
   return {n,sentences:l.length,paras:p.length,avg,
     median:l.length?(ordered[mid]+ordered[(l.length-1)>>1])/2:null,
     min:ordered[0]??null,max:ordered.at(-1)??null,variance:v,sd:v===null?null:Math.sqrt(v),
     cv:v===null?null:Math.sqrt(v)/avg,delta:mean(l.slice(1).map((x,i)=>Math.abs(x-l[i]))),
     lengths:histogram(l).join(' / '),paraMean:pm,paraSD:p.length>1?Math.sqrt(mean(p.map(x=>(x-pm)**2))):null,
     perPara:mean(rows.map(r=>r.sent.length)),punct:(text.match(/\p{P}/gu)||[]).length,
     dash:(text.match(/[–—]/g)||[]).length,colon:(text.match(/:/g)||[]).length,
     semi:(text.match(/;/g)||[]).length,bracket:(text.match(/[([]/g)||[]).length,
     numbers:(text.match(/\d+(?:[.,]\d+)?/g)||[]).length,abbr:(text.match(/(?<!\p{L})[А-ЯЁA-Z]{2,}(?!\p{L})/gu)||[]).length,
     service:n?w.filter(x=>dictionary.has(x)).length/n:null,
     char3:repeat(chars.slice(2).map((x,i)=>chars[i]+chars[i+1]+x)),
     word3:repeat(sent.flatMap(a=>a.slice(2).map((x,i)=>a[i]+' '+a[i+1]+' '+x))),
     start:repeat(sent.filter(a=>a.length>=2).map(a=>a.slice(0,2).join(' '))),
     end:repeat(sent.filter(a=>a.length>=2).map(a=>a.slice(-2).join(' '))),
     charH:entropy(chars),wordH:entropy(w),ttr:n?freq.size/n:null,mattr:mattr(w),
     mtld:mt.length&&!mt.includes(null)?mean(mt):null,unique:freq.size,
     hapax:n?[...freq.values()].filter(x=>x===1).length/n:null,
     repeats:n?n-freq.size:0,wordLength:mean(w.map(x=>x.length)),
     wordBins:[w.filter(x=>x.length<=3).length,w.filter(x=>x.length>=9).length].join(' / ')};
 }
 function analyze(paras){
   const rows=[],economics=[],groups=[];
   let group=null,skip=false;
   for(const p of paras){
     if(p.inBox||p.inTable||p.toc||p.bib)continue;
     const t=p.text.trim();
     if(!t)continue;
     if(p.heading||/^(введение|актуальность|аннотация|обзор литературы|методология|материалы и методы|методы|результаты( исследования)?|обсуждение|научная новизна|практическая значимость|заключение|выводы|список литературы|библиография|references|приложения?|глава \d+.*)$/i.test(t)){
       skip=/^(список (литературы|использованных)|библиограф|references|приложени)/i.test(t);
       group=null;
       if(!skip){group={name:t.slice(0,120),rows:[]};groups.push(group)}
       continue;
     }
     if(skip||/^(?:рис(?:унок|\.)|таблица)\s*\d|^«[^»]+»[.]?$|^ключевые слова\s*:/i.test(t))continue;
     const sent=t.split(/(?<!\b[A-Z]\.)(?<![А-ЯЁ]\.)(?<=[.!?…])\s+(?=[«"А-ЯЁA-Z])/u).map(words).filter(s=>s.length);
     const tokens=sent.flat();
     if(!tokens.length)continue;
     if(!group){group={name:'Без заголовка',rows:[]};groups.push(group)}
     const r={text:t,tokens,sent,id:p.i+1};
     group.rows.push(r);rows.push(r);
     for(const m of t.matchAll(/(?:^|\s)с\s+(\d+(?:[.,]\d+)?)\s*%\s+до\s+(\d+(?:[.,]\d+)?)\s*%\s+на\s+(\d+(?:[.,]\d+)?)\s*%/gi)){
       const [a,b,c]=m.slice(1).map(x=>Number(x.replace(',','.')));
       economics.push('Абзац '+r.id+' · указано '+c+'%. Разность '+fmt(b-a)+' п. п., относительное изменение '+(a?fmt((b-a)*100/a)+'%':'при нулевой базе не определено')+'. Сверьте единицы и округление.');
     }
   }
   const changes=[];
   for(const g of groups){
     const vectors=g.rows.map(r=>{const m=counts(r.tokens);return service.map(x=>(m.get(x)||0)/r.tokens.length)});
     for(let i=3;i<=vectors.length-3;i++){
       const side=j=>service.map((_,k)=>mean(vectors.slice(j,j+3).map(v=>v[k])));
       const a=side(i-3),b=side(i);
       changes.push({id:g.rows[i].id,d:sum(a.map((x,k)=>Math.abs(x-b[k])))});
     }
   }
   return {total:profile(rows),sections:groups.filter(g=>g.rows.length).map(g=>({name:g.name,...profile(g.rows)})),
     economics,changes:changes.sort((a,b)=>b.d-a.d).slice(0,5)};
 }

 const fmt=x=>x==null?'нет оценки':typeof x==='number'?String(+x.toFixed(4)):x;
 function lines(r){
   return ['Профиль v2 · описательные измерения. Авторство не устанавливается. Нет оценки при недостатке данных. Модель языка и парсер в этом блоке не запускались.',
     ...registry.entries.map(e=>e.label+' — '+fmt(r.total[e.id])),
     ...r.sections.map(s=>s.name+' · слов '+s.n+', средняя длина предложения '+fmt(s.avg)+', TTR '+fmt(s.ttr)+', MATTR '+fmt(s.mattr)+', MTLD '+fmt(s.mtld)+', энтропия слов '+fmt(s.wordH)+' бит'),
     ...r.changes.map(x=>'Перед абзацем '+x.id+' · расстояние L1 частот служебных слов '+fmt(x.d)+' (по три абзаца с каждой стороны).'),
     ...r.economics];
 }
 function html(r,escape){
   const max=r.sections.reduce((m,s)=>Math.max(m,s.avg||0),1);
   const bars=r.sections.map(s=>'<div>'+escape(s.name)+' · '+fmt(s.avg)+' <meter min="0" max="'+max+'" value="'+(s.avg||0)+'"></meter></div>').join('');
   const metrics=registry.entries.map(e=>'<tr><td>'+escape(e.label)+'</td><td>'+escape(fmt(r.total[e.id]))+'</td><td>'+escape(e.formula)+'</td></tr>').join('');
   const refs=registry.sources.map(([name,url])=>'<li><a target="_blank" rel="noopener noreferrer" href="'+url+'">'+escape(name)+'</a></li>').join('');
   const info=lines(r);
   return '<summary>Профиль разделов и процентные пункты</summary><p>'+escape(info[0])+'</p>'+
     '<h4>Средняя длина предложения по разделам, слов</h4>'+bars+
     '<div style="overflow:auto"><table><thead><tr><th>Измерение</th><th>Значение</th><th>Расчёт</th></tr></thead><tbody>'+metrics+'</tbody></table></div>'+
     '<p>N — слова, S — предложения, P — абзацы, L — длина предложения, V — число разных единиц, F — факторы MTLD. Диапазоны служат для описания.</p>'+
     info.slice(registry.entries.length+1).map(x=>'<p>'+escape(x)+'</p>').join('')+
     '<h4>Научные ориентиры, включая отдельные локальные инструменты</h4><ul>'+refs+'</ul>';
 }
 return {html,analyze,lines,mattr,entropy,profile,factors};
}
const ResearchV2=createResearchV2(typeof RESEARCH_REGISTRY!=='undefined'?RESEARCH_REGISTRY:require('../data/research_v2.json'));
async function localResearchProfile(paras){
  if(typeof Worker==='undefined'||paras.length<150)return ResearchV2.analyze(paras);
  let worker,url,timer;
  try{
    const code='const engine=('+createResearchV2.toString()+')({});onmessage=e=>postMessage(engine.analyze(e.data));';
    url=URL.createObjectURL(new Blob([code],{type:'text/javascript'}));
    worker=new Worker(url);
    return await new Promise((resolve,reject)=>{
      timer=setTimeout(()=>reject(new Error('timeout')),60000);
      worker.onmessage=e=>resolve(e.data);
      worker.onerror=e=>{e.preventDefault();reject(new Error('worker'))};
      worker.postMessage(paras.map(({i,text,heading,inTable,inBox,toc,bib})=>({i,text,heading,inTable,inBox,toc,bib})));
    });
  }catch(e){
    if(e.message==='timeout')return null;
    return ResearchV2.analyze(paras);
  }finally{
    clearTimeout(timer);
    worker?.terminate();
    if(url)URL.revokeObjectURL(url);
  }
}
if(typeof module!=='undefined' && module.exports)module.exports=ResearchV2;
