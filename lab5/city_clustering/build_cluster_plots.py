"""Visualize saved preliminary clustering results without refitting."""
import argparse
import csv
import hashlib
import json
from pathlib import Path
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np
from scipy.cluster.hierarchy import linkage, dendrogram
from sklearn.decomposition import PCA
from sklearn.metrics import silhouette_score

BASE = Path(__file__).resolve().parents[1]
METHODS = ('kmeans', 'ward', 'spectral')

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--input', type=Path, default=BASE/'data/processed/city_matrix_preliminary/matrix.npz')
    p.add_argument('--results', type=Path, default=BASE/'results/clusters/preliminary')
    p.add_argument('--output', type=Path, default=BASE/'results/plots/clusters/preliminary')
    a = p.parse_args()
    meta = json.loads((a.results/'metadata.json').read_text(encoding='utf-8'))
    if hashlib.sha256(a.input.read_bytes()).hexdigest() != meta['input_sha256']:
        raise ValueError('Matrix hash mismatch')
    with np.load(a.input, allow_pickle=False) as z:
        x, f, cities, dishes = [z[k] for k in ('normalized','frequencies','cities','dishes')]
    def read(name):
        with (a.results/name).open(encoding='utf-8-sig', newline='') as h:
            return list(csv.DictReader(h))
    rows, assignments = read('evaluation.csv'), read('assignments.csv')
    best = json.loads((a.results/'best.json').read_text(encoding='utf-8'))
    a.output.mkdir(parents=True, exist_ok=True)
    files = []
    def save(fig, name):
        fig.suptitle('Preliminary experiment — source relevance not fully verified', fontsize=10)
        fig.tight_layout(rect=(0,0,1,.95))
        path = a.output/(name+'.png'); fig.savefig(path,dpi=300,bbox_inches='tight'); plt.close(fig); files.append(path)
    pca = PCA(n_components=2); xy = pca.fit_transform(x)
    for m in METHODS:
        subset = [r for r in assignments if r['method']==m]
        lookup = {r['city_id']:int(r['cluster']) for r in subset}
        if len(subset)!=len(cities) or set(lookup)!=set(cities): raise ValueError('Invalid assignments')
        y = np.array([lookup[c] for c in cities])
        if not np.isclose(silhouette_score(x,y),best[m]['silhouette']): raise ValueError('Silhouette mismatch')
        fig, ax = plt.subplots(figsize=(11,8))
        for k in np.unique(y):
            mask=y==k; ax.scatter(*xy[mask].T,label=f'Cluster {k}',s=65)
        for i,c in enumerate(cities): ax.annotate(c,xy[i],xytext=(4,5+(i%3)*7),textcoords='offset points',fontsize=8)
        ax.margins(.2); ax.legend(); ax.set_title(f'{m}: k={best[m]["k"]}, silhouette={best[m]["silhouette"]:.4f}')
        ax.set_xlabel(f'PC1 ({pca.explained_variance_ratio_[0]:.1%})'); ax.set_ylabel(f'PC2 ({pca.explained_variance_ratio_[1]:.1%})'); save(fig,'pca_'+m)
    fig,ax=plt.subplots(figsize=(11,7)); dendrogram(linkage(x,method='ward'),labels=cities.tolist(),leaf_rotation=65,ax=ax); ax.set_ylabel('Ward distance'); save(fig,'ward_dendrogram')
    fig,ax=plt.subplots(figsize=(9,5))
    for m in METHODS:
        r=sorted([r for r in rows if r['method']==m and r['silhouette']],key=lambda r:int(r['k'])); ax.plot([int(v['k']) for v in r],[float(v['silhouette']) for v in r],marker='o',label=m)
    ax.set(xlabel='k',ylabel='Silhouette (Euclidean)'); ax.legend(); ax.grid(alpha=.2); save(fig,'silhouette_curves')
    r=sorted([r for r in rows if r['method']=='kmeans'],key=lambda r:int(r['k'])); fig,ax=plt.subplots(figsize=(8,5)); ax.plot([int(v['k']) for v in r],[float(v['inertia']) for v in r],marker='o'); ax.set(xlabel='k',ylabel='Inertia'); save(fig,'kmeans_elbow')
    idx=np.argsort(-f.mean(axis=0),kind='stable')[:25]; fig,ax=plt.subplots(figsize=(13,8)); im=ax.imshow(f[:,idx],aspect='auto',vmin=0,vmax=1,cmap='viridis'); ax.set_xticks(range(len(idx)),dishes[idx],rotation=65,ha='right'); ax.set_yticks(range(len(cities)),cities); fig.colorbar(im,ax=ax,label='Fraction of sites'); save(fig,'dish_frequency_heatmap')
    (a.output/'metadata.json').write_text(json.dumps({'status':'preliminary','matrix_sha256':meta['input_sha256'],'pca_explained_variance':pca.explained_variance_ratio_.tolist(),'files':{v.name:hashlib.sha256(v.read_bytes()).hexdigest() for v in files}},indent=2),encoding='utf-8')
    print(f'Plots saved: {len(files)} (300 DPI)'); print('PLOT CHECKS PASSED')
if __name__=='__main__': main()
