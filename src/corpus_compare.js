// Local, per-document descriptive comparison. Never retain raw manifest records.
const CorpusCompare=(()=>{
  const keys=['avg','cv','delta','charH','wordH','ttr','mattr','mtld','service','word3','start','end','wordLength'];
  const labels=new Map(RESEARCH_REGISTRY.entries.map(e=>[e.id,e.label]));
  function quantile(sorted,q){
    const i=(sorted.length-1)*q,lo=Math.floor(i),hi=Math.ceil(i);
    return sorted[lo]+(sorted[hi]-sorted[lo])*(i-lo);
  }
  async function read(file,target,verified,signal,progress=()=>{}){
    const reader=file.stream().pipeThrough(new TextDecoderStream('utf-8',{fatal:true})).getReader();
    const seen=new Set(),cols=keys.map(()=>[]);
    const stats={lines:0,invalid:0,skipped:0,duplicates:0,used:0};
    let pending='';
    function accept(line){
      if(!line.trim())return;
      stats.lines++;
      let item;
      try{item=JSON.parse(line)}catch{stats.invalid++;return}
      if(!item||typeof item.status!=='string'){stats.invalid++;return}
      if(item.status==='duplicate'){stats.duplicates++;return}
      if(item.status!=='review'||(verified&&!(item.approved===true&&item.origin==='human'&&typeof item.evidence==='string'&&item.evidence.trim()))){
        stats.skipped++;return;
      }
      const f=item.features;
      if(typeof item.id!=='string'||!item.id.trim()||!Number.isSafeInteger(f?.n)||f.n<1||
          !keys.some(k=>Number.isFinite(f[k]))){stats.invalid++;return}
      if(seen.has(item.id)){stats.duplicates++;return}
      seen.add(item.id);
      stats.used++;
      keys.forEach((k,i)=>{if(Number.isFinite(f[k]))cols[i].push(f[k])});
    }
    try{
      while(true){
        signal?.throwIfAborted();
        const {done,value}=await reader.read();
        if(done)break;
        const lines=(pending+value).split('\n');
        pending=lines.pop();
        if(pending.length>16777216)throw Error('line');
        lines.forEach(accept);
        progress(stats.lines);
      }
      accept(pending);
      signal?.throwIfAborted();
    }finally{await reader.cancel().catch(()=>{});reader.releaseLock()}
    const rows=[];
    cols.forEach((a,i)=>{
      const k=keys[i];
      if(!Number.isFinite(target[k])||a.length<2)return;
      a.sort((x,y)=>x-y);
      rows.push({label:labels.get(k),value:target[k],n:a.length,p10:quantile(a,.1),p50:quantile(a,.5),p90:quantile(a,.9)});
    });
    return {stats,verified,rows};
  }
  function lines({stats:s,verified,rows}){
    return ['Локальный корпус · '+(verified?'с отметкой проверяющего о человеческом происхождении':'все доступные профили, включая неизвестное происхождение'),
      'Строк '+s.lines+' · принято '+s.used+' · дублей '+s.duplicates+' · исключено '+s.skipped+' · ошибок '+s.invalid+'.',
      'P10, P50 и P90 — процентили по документам. Состав корпуса, длина и качество OCR влияют на результат. Проверяемая статья может входить в корпус. Сравнение не устанавливает авторство.',
      ...(rows.length?rows.map(r=>r.label+' · статья '+fmt(r.value)+' · P10 / P50 / P90: '+[r.p10,r.p50,r.p90].map(fmt).join(' / ')+' · N='+r.n):
        ['Недостаточно данных. Для показателя нужны значение статьи и минимум два профиля корпуса.'])];
  }
  const fmt=v=>String(Number(v.toFixed(4)));
  function mount(parent,res){
    const root=document.createElement('details');
    root.innerHTML='<summary>Сравнить с локальным корпусом</summary><p>Выберите manifest.jsonl после обработки статей. Файл читается на устройстве. В Word попадут только сводные показатели сравнения. Вердикт не меняется.</p>'+
      '<label><input type="checkbox"> Только проверенные человеком записи с origin=human и основанием evidence</label><p><input type="file" accept=".jsonl" style="max-width:100%" aria-label="Локальный корпус JSONL"></p>'+
      '<button type="button" disabled>Очистить или остановить</button><div role="status"></div>';
    const [mode,input]=root.querySelectorAll('input'),clear=root.querySelector('button'),out=root.querySelector('div');
    let active;
    function reset(){
      active?.abort();active=null;input.value='';out.replaceChildren();clear.disabled=true;
      delete res.stats.corpusComparison;
    }
    mode.onchange=clear.onclick=reset;
    input.onchange=async()=>{
      const file=input.files[0];reset();if(!file)return;
      clear.disabled=false;
      const task=active=new AbortController();
      try{
        const result=await read(file,res.stats.researchV2.total,mode.checked,task.signal,n=>{
          if(!task.signal.aborted)out.textContent='Прочитано строк: '+n;
        });
        if(task.signal.aborted||!root.isConnected)return;
        res.stats.corpusComparison=result;
        out.replaceChildren(...lines(result).map(x=>{const p=document.createElement('p');p.textContent=x;return p}));
      }catch{if(!task.signal.aborted)out.textContent='Не удалось прочитать файл. Проверьте формат JSONL и кодировку UTF-8.'}
    };
    parent.prepend(root);
  }
  return {read,lines,mount};
})();
