"""Preliminary clustering of L2-normalized city dish frequencies."""
import argparse
import csv
import hashlib
import json
from pathlib import Path
import numpy as np
from sklearn.cluster import KMeans, AgglomerativeClustering, SpectralClustering
from sklearn.metrics import silhouette_score, adjusted_rand_score
from sklearn.metrics.pairwise import cosine_similarity

BASE = Path(__file__).resolve().parents[1]
METHODS = ('kmeans', 'ward', 'spectral')

def evaluate(x, min_k=2, max_k=8):
    affinity = np.clip(cosine_similarity(x), 0, 1)
    rows, labels = [], {}
    for k in range(min_k, min(max_k, len(x)-1)+1):
        models = {'kmeans': KMeans(n_clusters=k, random_state=42, n_init=10),
                  'ward': AgglomerativeClustering(n_clusters=k, linkage='ward'),
                  'spectral': SpectralClustering(n_clusters=k, affinity='precomputed', random_state=42, n_init=10)}
        for name, model in models.items():
            y = model.fit_predict(affinity if name == 'spectral' else x)
            n = len(np.unique(y))
            score = float(silhouette_score(x,y)) if 2 <= n < len(x) and n == k else None
            rows.append({'method':name,'k':k,'actual_clusters':n,'silhouette':score,'inertia':float(model.inertia_) if name=='kmeans' else None,'singleton_clusters':int(sum(np.bincount(y)==1))})
            labels[name,k] = y
    return rows, labels

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--input',type=Path,default=BASE/'data/processed/city_matrix_preliminary/matrix.npz')
    p.add_argument('--output',type=Path,default=BASE/'results/clusters/preliminary')
    p.add_argument('--min-k',type=int,default=2); p.add_argument('--max-k',type=int,default=8)
    a=p.parse_args()
    with np.load(a.input,allow_pickle=False) as z:
        x=z['normalized']; f=z['frequencies']; cities=z['cities'].tolist(); dishes=z['dishes'].tolist()
    if not (2 <= a.min_k <= a.max_k and a.min_k < len(cities)): p.error('invalid k range')
    if x.shape != (len(cities),len(dishes)) or f.shape != x.shape or not np.isfinite(x).all() or not np.isfinite(f).all() or not np.all((f>=0)&(f<=1)) or not np.allclose(np.linalg.norm(x,axis=1),1) or not np.allclose(x,f/np.linalg.norm(f,axis=1)[:,None]): raise ValueError('Invalid matrix')
    rows, labels=evaluate(x,a.min_k,a.max_k)
    best={}; assignments=[]; profiles=[]
    for name in METHODS:
        eligible=[r for r in rows if r['method']==name and r['silhouette'] is not None]
        if not eligible: raise ValueError(f'No valid configuration: {name}')
        b=max(eligible,key=lambda r:(r['silhouette'],-r['k'])); best[name]=b
        y=labels[name,b['k']]
        assignments.extend({'method':name,'city_id':c,'cluster':int(v)} for c,v in zip(cities,y))
        for v in sorted(set(y)):
            mask=y==v; mean=f[mask].mean(axis=0); idx=np.argsort(-mean,kind='stable')[:5]
            profiles.append({'method':name,'cluster':int(v),'cities':[c for c,m in zip(cities,mask) if m],'top_dishes':[{'dish':dishes[i],'mean_frequency':float(mean[i])} for i in idx if mean[i]>0]})
        print(f"{name}: k={b['k']} silhouette={b['silhouette']:.6f} singletons={b['singleton_clusters']}")
    agreement=[{'method_a':m,'method_b':n,'ari':float(adjusted_rand_score(labels[m,best[m]['k']],labels[n,best[n]['k']]))} for i,m in enumerate(METHODS) for n in METHODS[i+1:]]
    a.output.mkdir(parents=True,exist_ok=True)
    for name,data in [('evaluation',rows),('assignments',assignments),('agreement',agreement)]:
        with (a.output/f'{name}.csv').open('w',encoding='utf-8-sig',newline='') as h:
            w=csv.DictWriter(h,fieldnames=list(data[0])); w.writeheader(); w.writerows(data)
    for name,data in [('best',best),('profiles',profiles),('metadata',{'status':'preliminary','manual_relevance_verified':False,'input_sha256':hashlib.sha256(a.input.read_bytes()).hexdigest(),'shape':list(x.shape),'random_state':42,'silhouette_metric':'euclidean','spectral_affinity':'cosine','experiments':len(rows)})]:
        (a.output/f'{name}.json').write_text(json.dumps(data,ensure_ascii=False,indent=2,allow_nan=False),encoding='utf-8')
    print(f'Experiments: {len(rows)}; assignments: {len(assignments)}')
    print('CLUSTERING COMPLETED (preliminary)')

if __name__=='__main__': main()
