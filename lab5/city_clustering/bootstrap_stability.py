"""Conditional bootstrap of city clustering at fixed selected k."""
import argparse, csv, json, hashlib, warnings
from pathlib import Path
from collections import defaultdict
import numpy as np
from sklearn.cluster import KMeans, AgglomerativeClustering, SpectralClustering
from sklearn.metrics import adjusted_rand_score
from sklearn.metrics.pairwise import cosine_similarity
from sklearn.preprocessing import normalize
from threadpoolctl import threadpool_limits

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--input',type=Path,default=Path('data/processed/city_matrix_reviewed/site_dishes.json'))
    p.add_argument('--reference',type=Path,default=Path('results/clusters/reviewed'))
    p.add_argument('--output',type=Path,default=Path('results/clusters/bootstrap'))
    p.add_argument('--repeats',type=int,default=200)
    a=p.parse_args()
    if a.repeats<1: p.error('repeats must be positive')
    rows=json.loads(a.input.read_text(encoding='utf-8-sig'))
    best=json.loads((a.reference/'best.json').read_text(encoding='utf-8-sig'))
    refs=list(csv.DictReader((a.reference/'assignments.csv').open(encoding='utf-8-sig')))
    cities=list(dict.fromkeys(r['city_id'] for r in refs)); vocab=sorted({d for r in rows for d in r['dishes']})
    groups=defaultdict(list); seen=set()
    for r in rows:
        key=(r['city_id'],r['site'])
        if key in seen: raise ValueError('duplicate city-site')
        seen.add(key); groups[key[0]].append(set(r['dishes']))
    if set(groups)!=set(cities): raise ValueError('city mismatch')
    arrays=[np.array([[d in s for d in vocab] for s in groups[c]],dtype=float) for c in cities]
    methods=['kmeans','ward','spectral']; rng=np.random.default_rng(42)
    reference={m:np.array([next(int(r['cluster']) for r in refs if r['method']==m and r['city_id']==c) for c in cities]) for m in methods}
    scores={m:[] for m in methods}; co={m:np.zeros((len(cities),len(cities))) for m in methods}; invalid=0; failures=defaultdict(int); details=[]
    with threadpool_limits(limits=1):
        for i in range(a.repeats):
            f=np.array([v[rng.integers(len(v),size=len(v))].mean(axis=0) for v in arrays])
            if np.any(np.linalg.norm(f,axis=1)==0): invalid+=1; continue
            x=normalize(f); affinity=np.clip(cosine_similarity(x),0,1)
            for m in methods:
                k=best[m]['k']; model={'kmeans':KMeans(n_clusters=k,n_init=10,random_state=42),'ward':AgglomerativeClustering(n_clusters=k,linkage='ward'),'spectral':SpectralClustering(n_clusters=k,affinity='precomputed',n_init=10,random_state=42)}[m]
                try:
                    with warnings.catch_warnings(record=True) as caught:
                        warnings.simplefilter('always'); y=model.fit_predict(affinity if m=='spectral' else x)
                    if len(set(y))!=k: raise ValueError('cluster count mismatch')
                except (ValueError,RuntimeError,np.linalg.LinAlgError): failures[m]+=1; continue
                score=float(adjusted_rand_score(reference[m],y)); scores[m].append(score); co[m]+=(y[:,None]==y[None,:]); details.append({'repeat':i,'method':m,'ari':score,'warnings':len(caught)})
    a.output.mkdir(parents=True,exist_ok=True)
    summary={'repeats':a.repeats,'seed':42,'zero_vector_repeats':invalid,'site_counts':{c:len(groups[c]) for c in cities},'input_sha256':hashlib.sha256(a.input.read_bytes()).hexdigest(),'methods':{}}
    for m in methods:
        s=scores[m]; n=len(s); summary['methods'][m]={'k':best[m]['k'],'valid':n,'failed':failures[m],'mean_ari':float(np.mean(s)) if n else None,'median_ari':float(np.median(s)) if n else None,'p05_ari':float(np.quantile(s,.05)) if n else None,'p95_ari':float(np.quantile(s,.95)) if n else None,'exact_fraction':float(np.mean(np.isclose(s,1))) if n else None}
        with (a.output/f'coassignment_{m}.csv').open('w',encoding='utf-8-sig',newline='') as h:
            w=csv.writer(h); w.writerow(['city_id',*cities]); w.writerows([[c,*((co[m][j]/n).tolist() if n else ['']*len(cities))] for j,c in enumerate(cities)])
    with (a.output/'replicates.csv').open('w',encoding='utf-8-sig',newline='') as h:
        w=csv.DictWriter(h,fieldnames=['repeat','method','ari','warnings']); w.writeheader(); w.writerows(details)
    (a.output/'summary.json').write_text(json.dumps(summary,indent=2,ensure_ascii=False),encoding='utf-8'); print(json.dumps(summary,indent=2,ensure_ascii=False))
if __name__=='__main__': main()
