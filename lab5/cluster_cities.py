"""Run the preliminary city clustering pipeline on saved web documents."""
import argparse
import json
from pathlib import Path
import subprocess
import sys
import hashlib
import csv
import numpy as np
from city_clustering.build_city_matrix import CITIES, build

BASE = Path(__file__).resolve().parent


def snapshot_matrix(source, output):
    rows = json.loads(source.read_text(encoding='utf-8-sig'))
    keys = [(r['city_id'], r['site']) for r in rows]
    if len(set(keys)) != len(keys):
        raise ValueError('Duplicate city/site pairs')
    audit = [dict(id=str(i), city_id=r['city_id'], domain=r['site'],
                  dishes=r['dishes'], status='candidate', reasons=[])
             for i, r in enumerate(rows)]
    reviews = {r['id']: {'status':'accepted','note':'Saved site snapshot'} for r in audit}
    cities, vocab, freq, norm, counts, sites, _ = build(audit, reviews)
    output.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(output/'matrix.npz', cities=np.array(cities), dishes=np.array(vocab), frequencies=freq, normalized=norm)
    for name, values in [('frequencies',freq),('normalized',norm)]:
        with (output/f'{name}.csv').open('w',encoding='utf-8-sig',newline='') as f:
            w=csv.writer(f); w.writerow(['city_id',*vocab]); w.writerows([[c,*v] for c,v in zip(cities,values)])
    meta = dict(status='preliminary', manual_relevance_verified=False, mode='site_snapshot',
                input_sha256=hashlib.sha256(source.read_bytes()).hexdigest(), city_site_pairs=len(sites),
                shape=list(freq.shape), site_counts={c:counts[c] for c in CITIES},
                excluded_cities=[c for c in CITIES if c not in cities], below_target=[c for c in CITIES if counts[c]<10])
    (output/'metadata.json').write_text(json.dumps(meta,indent=2),encoding='utf-8')
    (output/'site_dishes.json').write_bytes(source.read_bytes())
    print('MATRIX CHECKS PASSED')


def main():
    p = argparse.ArgumentParser(description=__doc__)
    group = p.add_mutually_exclusive_group()
    group.add_argument('--site-dishes', type=Path)
    p.add_argument('--reviews', type=Path)
    group.add_argument('--input', type=Path, default=BASE/'data/tmp/city_collection_final/city_pages.json')
    p.add_argument('--dictionary', type=Path, default=BASE/'data/dictionaries/dishes.json')
    p.add_argument('--output', type=Path, default=BASE/'results/clusters/pipeline_preliminary')
    p.add_argument('--min-k', type=int, default=2)
    p.add_argument('--max-k', type=int, default=8)
    a = p.parse_args()
    if not 2 <= a.min_k <= a.max_k:
        p.error('Expected 2 <= min-k <= max-k')
    source, dictionary, out = a.input.resolve(), a.dictionary.resolve(), a.output.resolve()
    if a.site_dishes and a.reviews:
        p.error("--reviews requires web documents")
    for path in ([a.site_dishes] if a.site_dishes else [source, dictionary] + ([a.reviews] if a.reviews else [])):
        if not path.is_file():
            p.error(f'Missing input: {path}')
    out.mkdir(parents=True, exist_ok=True)
    manifest = out/'pipeline.json'
    manifest.unlink(missing_ok=True)
    audit, matrix, clusters, plots = (out/name for name in ('audit','matrix','clusters','plots'))
    stages = [
        ('source_validation', ['--input', source, '--dictionary', dictionary, '--output', audit]),
        ('build_city_matrix', ['--input', audit/'audit.json', '--output', matrix]),
        ('run_clustering', ['--input', matrix/'matrix.npz', '--output', clusters, '--min-k', a.min_k, '--max-k', a.max_k]),
        ('build_cluster_plots', ['--input', matrix/'matrix.npz', '--results', clusters, '--output', plots]),
    ]
    if a.site_dishes:
        snapshot_matrix(a.site_dishes.resolve(), matrix)
        stages = stages[2:]
    elif a.reviews:
        stages[1][1].extend(['--reviews', a.reviews.resolve()])
    for i, (module, args) in enumerate(stages, 1):
        print(f'[{i}/{len(stages)}] {module}', flush=True)
        try:
            subprocess.run([sys.executable, '-m', 'city_clustering.'+module, *map(str,args)], cwd=BASE, check=True)
        except subprocess.CalledProcessError as exc:
            print(f'Pipeline failed at {module}: {exc.returncode}', file=sys.stderr)
            return 1
    meta = json.loads((matrix/'metadata.json').read_text(encoding='utf-8'))
    manifest.write_text(json.dumps({'status':'preliminary','manual_relevance_verified':False,'completed_stages':len(stages)+(1 if a.site_dishes else 0),'matrix':meta,'min_k':a.min_k,'max_k':a.max_k},ensure_ascii=False,indent=2),encoding='utf-8')
    print('PIPELINE COMPLETED (preliminary)')
    print(f'Output: {out}')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
