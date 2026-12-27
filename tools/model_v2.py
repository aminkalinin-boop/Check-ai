"""Optional research CLI. Only trusted, already installed local models."""
import os, json, argparse
from pathlib import Path
os.environ['HF_HUB_OFFLINE']='1'
import numpy as np

def scores(logits,ids):
    """Same-model analytic Fast-DetectGPT, GLTR and conditional perplexity."""
    bins=[0]*4
    total=expected=variance=0.
    n=0
    for row,i in zip(logits,ids,strict=True):
        x=np.asarray(row,dtype=float)
        if not np.isfinite(x).all() or not 0<=i<len(x):raise ValueError('invalid logits')
        x=x-x.max()
        lp=x-np.log(np.exp(x).sum())
        p=np.exp(lp)
        mu=p@lp
        total+=lp[i]
        expected+=mu
        variance+=0. if np.ptp(lp)==0 else p@((lp-mu)**2)
        rank=1+int((x>x[i]).sum())
        bins[int(rank>10)+int(rank>100)+int(rank>1000)]+=1
        n+=1
    if not n:raise ValueError('too short')
    return dict(tokens=n,mean_logp=float(total/n),ppl=float(np.exp(-total/n)) if -total/n<709.78 else None,gltr=bins,
                fast=float((total-expected)/np.sqrt(variance)) if variance>0 else None)

def discrepancy(original,variants):
    return float((original-np.mean(variants))/np.std(variants)) if len(variants)>1 and np.std(variants)>0 else None

def causal(text,path,variants):
    import torch
    from transformers import AutoTokenizer,AutoModelForCausalLM
    tok=AutoTokenizer.from_pretrained(path,local_files_only=True,trust_remote_code=False)
    model=AutoModelForCausalLM.from_pretrained(path,local_files_only=True,use_safetensors=True,trust_remote_code=False).eval()
    @torch.inference_mode()
    def run(s):
        ids=tok(s,return_tensors='pt',add_special_tokens=False).input_ids
        if not 2<=ids.size(1)<=min(2048,getattr(model.config,'max_position_embeddings',2048)):
            raise ValueError('Use 2 to min(context,2048) tokens, no silent truncation')
        return scores(model(ids,use_cache=False).logits[0,:-1].float().numpy(),ids[0,1:].tolist())
    r=run(text)
    r['detect_z']=discrepancy(r['mean_logp'],[run(s)['mean_logp'] for s in variants])
    r['variants']=len(variants)
    return r

def linguistic(text,path):
    import spacy
    from collections import Counter
    nlp=spacy.load(path)
    if not nlp.has_pipe('parser'):raise ValueError('dependency parser required')
    d=nlp(text)
    ts=[t for t in d if not t.is_space and not t.is_punct]
    if not ts or not d.has_annotation('POS'):raise ValueError('POS required')
    patterns=Counter(tuple(t.pos_ for t in s if not t.is_punct) for s in d.sents)
    return dict(pos=dict(Counter(t.pos_ for t in ts)),dependencies=dict(Counter(t.dep_ for t in ts)),
                max_depth=max(len(list(t.ancestors)) for t in ts),
                mean_distance=float(np.mean([abs(t.i-t.head.i) for t in ts])),
                repeated_patterns=sum(n-1 for n in patterns.values()),
                lemma_ttr=len(set(t.lemma_ for t in ts))/len(ts) if d.has_annotation('LEMMA') else None)

def semantic(text,path):
    from sentence_transformers import SentenceTransformer
    m=SentenceTransformer(str(path),local_files_only=True,trust_remote_code=False)
    lines=[x for x in text.splitlines() if x.strip()]
    if len(lines)<2:raise ValueError('Need two paragraphs')
    if any(len(m.tokenizer(x)['input_ids'])>m.max_seq_length for x in lines):raise ValueError('Split overlong paragraphs')
    v=m.encode(lines,normalize_embeddings=True)
    pairs=[]
    for j in range(1,len(v)):
        sim=v[:j]@v[j]
        pairs.append((float(sim.max()),int(sim.argmax())+1,j+1))
    return sorted(pairs,reverse=True)[:20]

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('mode',choices=['semantic','linguistic','causal'])
    p.add_argument('model',type=Path)
    p.add_argument('text',type=Path)
    p.add_argument('--variants',type=Path,nargs='*',default=[])
    a=p.parse_args()
    s=a.text.read_text(encoding='utf8')
    path=a.model.resolve(strict=True)
    result=causal(s,path,[f.read_text(encoding='utf8') for f in a.variants]) if a.mode=='causal' else globals()[a.mode](s,path)
    print(json.dumps(dict(mode=a.mode,model=path.name,result=result),allow_nan=False))
