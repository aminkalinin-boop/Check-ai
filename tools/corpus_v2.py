"""Private, local corpus processing. No network. Paths stay in the local manifest."""
import argparse, hashlib, json, re, subprocess
from pathlib import Path
from collections import Counter
import numpy as np

def extract(path):
    if path.suffix.lower()=='.docx':
        from docx import Document
        return [dict(text=p.text,heading=p.style.name.startswith('Heading')) for p in Document(path).paragraphs]
    if path.suffix.lower()=='.pdf':
        import fitz
        with fitz.open(path) as d:
            text='\n'.join(p.get_text() for p in d)
    else:
        text=path.read_text(encoding='utf-8-sig')
    return [dict(text=p) for p in text.splitlines() if p.strip()]

def profile(rows):
    for i,r in enumerate(rows):
        r['i']=i
    script="const r=require('./src/research_v2');console.log(JSON.stringify(r.analyze(JSON.parse(require('fs').readFileSync(0,'utf8')))))"
    return json.loads(subprocess.run(['node','-e',script],cwd=Path(__file__).resolve().parents[1],
        input=json.dumps(rows,ensure_ascii=False).encode(),capture_output=True,check=True).stdout)

def scan(root,out):
    folders=[p for p in root.iterdir() if p.is_dir() and re.match(r'^(05|10|20|25)(?!\d)',p.name)]
    if not folders:
        raise ValueError('Нет каталогов 05, 10, 20, 25')
    if out.resolve().is_relative_to(Path(__file__).resolve().parents[1]) or out.resolve().is_relative_to(root.resolve()):
        raise ValueError('Выберите отдельный приватный каталог вне репозитория и корпуса')
    out.mkdir(parents=True,exist_ok=False)
    seen=set()
    with (out/'manifest.jsonl').open('w',encoding='utf8') as f:
        for folder in sorted(folders):
            for path in sorted(folder.rglob('*')):
                if not path.is_file() or path.name.startswith('~$'):continue
                entry=dict(path=str(path),origin='unknown',year=None,author=None,domain=None)
                try:
                    if path.suffix.lower() not in ('.docx','.txt','.md','.pdf'):
                        entry['status']='unsupported'
                    else:
                        rows=extract(path)
                        token=re.findall(r'\w+',' '.join(r['text'] for r in rows).lower())
                        uid=hashlib.sha256(' '.join(token).encode()).hexdigest()
                        entry.update(id=uid,words=len(token))
                        if not token:entry['status']='needs OCR / empty'
                        elif uid in seen:entry['status']='duplicate'
                        else:
                            result=profile(rows)
                            if result['total'].get('n', 0) < 1:
                                entry['status'] = 'needs OCR / empty'
                            else:
                                entry.update(status='review',features=result['total'],sections=result['sections'],
                                             vocabulary=dict(Counter(token)))
                                seen.add(uid)
                except Exception as e:
                    entry['status']=type(e).__name__
                print(json.dumps(entry,ensure_ascii=False),file=f,flush=True)
    print('Проверены каталоги:',[p.name for p in folders])

def compare(records,uid,author):
    if not uid or not author:raise ValueError("Require --author and --target")
    target=next(x for x in records if x['id']==uid)
    refs=[x for x in records if x['id']!=uid and x.get('author')==author and x.get('origin')=='human']
    if len(refs)<2:raise ValueError('Нужно минимум две независимые работы автора')
    distances={}
    for k,v in target['features'].items():
        col=[x['features'].get(k) for x in refs]
        if isinstance(v,(float,int)) and all(isinstance(t,(float,int)) for t in col) and np.std(col)>0:
            distances[k]=float(abs(v-np.mean(col))/np.std(col))
    return dict(reference_count=len(refs),absolute_z=distances,mean_absolute_z=float(np.mean(list(distances.values()))) if distances else None)

def excess(records,terms,start=2022):
    # Document prevalence by year. Extrapolation is descriptive only.
    from collections import defaultdict
    years=defaultdict(list)
    for x in records:
        if isinstance(x.get('year'),int):years[x['year']].append(x)
    before=sorted(y for y in years if y<start)
    if len(before)<3 or not any(y>=start for y in years):raise ValueError('Нужны три года до границы и данные после неё')
    for word in terms:
        rates={y:sum(word in x['vocabulary'] for x in group)/len(group) for y,group in years.items()}
        trend=np.polyfit(before,[rates[y] for y in before],1)
        for y in sorted(years):
            if y>=start:
                base=float(np.clip(np.polyval(trend,y),0,1))
                yield dict(term=word,year=y,n=len(years[y]),observed=rates[y],expected=base,excess=rates[y]-base)

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--root',type=Path,default=Path(r'F:\База_статей'))
    p.add_argument('--out',type=Path)
    p.add_argument('--manifest',type=Path)
    p.add_argument('--author')
    p.add_argument('--target')
    p.add_argument('--terms',nargs='+')
    a=p.parse_args()
    if a.manifest:
        records=[json.loads(line) for line in a.manifest.read_text(encoding='utf8').splitlines()]
        records=[x for x in records if x['status']=='review' and x.get('approved') is True]
        print(json.dumps(list(excess(records,a.terms)) if a.terms else compare(records,a.target,a.author),ensure_ascii=False))
    elif a.out:scan(a.root,a.out)
    else:p.error('Укажите --out или --manifest')
