"""Build preliminary city/dish frequencies from the local source audit."""
import argparse
import csv
import json
from collections import defaultdict, Counter
from pathlib import Path
import numpy as np

BASE = Path(__file__).resolve().parents[1]
CITIES = 'perm kungur solikamsk kudymkar berezniki kazan ufa yekaterinburg moscow nizhny_novgorod saint_petersburg petrozavodsk novosibirsk vladivostok khabarovsk'.split()
# Conservative exclusions: regional rather than city-specific, or generic chain pages.
EXCLUDE = {'provereno.tutu.ru', 'rustravelforum.com', 'moy-region.ru', 'farfor.ru', 'c-machine.ru', 'food-master.ru'}

def site_key(domain):
    domain = domain.lower().removeprefix('www.').rstrip('.')
    for parent in ('pirnnov.ru', 'stolle.ru'):
        if domain == parent or domain.endswith('.' + parent):
            return parent
    return domain

def build(rows, reviews=None):
    reviews = reviews or {}
    if set(reviews) - {r.get("id") for r in rows}:
        raise ValueError("Unknown review document ID")
    sites = defaultdict(set)
    decisions = []
    for row in rows:
        city = row['city_id']
        if city not in CITIES:
            raise ValueError(f'Unknown city: {city}')
        site = site_key(row['domain'])
        dishes = set(row['dishes'])
        reason = ('audit_review' if row['status'] != 'candidate' or row['reasons'] else
                  'regional_or_generic_page' if site in EXCLUDE else
                  'no_dishes' if not dishes else '')
        review = reviews.get(row.get('id'))
        if review is not None:
            status = review['status']
            if status not in ('accepted', 'rejected', 'pending') or not review.get('note', '').strip():
                raise ValueError('Invalid review status or missing note')
            reason = '' if status == 'accepted' else 'manual_' + status
            if 'dishes' in review:
                dishes = set(review['dishes'])
        decisions.append({**row, 'manual_review': review, 'effective_dishes': sorted(dishes), 'site_key': site, 'included': not reason, 'exclusion_reason': reason})
        if not reason:
            sites[city, site].update(dishes)
    counts = Counter(city for city, site in sites)
    cities = [c for c in CITIES if any(ds for (city, _), ds in sites.items() if city == c)]
    vocab = sorted(set().union(*sites.values())) if sites else []
    if not cities or not vocab:
        raise ValueError('No usable data')
    matrix = np.array([[sum(d in ds for (c,s),ds in sites.items() if c == city)/counts[city] for d in vocab] for city in cities])
    norms = np.linalg.norm(matrix, axis=1)
    assert np.all(norms > 0) and np.all((matrix >= 0) & (matrix <= 1))
    normalized = matrix / norms[:,None]
    assert np.allclose(np.linalg.norm(normalized,axis=1),1)
    return cities,vocab,matrix,normalized,counts,sites,decisions

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--input',type=Path,default=BASE/'data/tmp/city_audit/audit.json')
    parser.add_argument('--output',type=Path,default=BASE/'data/processed/city_matrix_preliminary')
    parser.add_argument('--reviews', type=Path)
    args = parser.parse_args()
    rows = json.loads(args.input.read_text(encoding='utf-8-sig'))
    if len({r['id'] for r in rows}) != len(rows):
        raise ValueError('Duplicate document IDs')
    reviews = json.loads(args.reviews.read_text(encoding="utf-8-sig")) if args.reviews else {}
    cities,vocab,matrix,normalized,counts,sites,decisions = build(rows, reviews)
    args.output.mkdir(parents=True,exist_ok=True)
    for name,values in [('frequencies',matrix),('normalized',normalized)]:
        with (args.output/f'{name}.csv').open('w',encoding='utf-8-sig',newline='') as f:
            writer=csv.writer(f); writer.writerow(['city_id',*vocab]); writer.writerows([[c,*v] for c,v in zip(cities,values)])
    np.savez_compressed(args.output/'matrix.npz',cities=np.array(cities),dishes=np.array(vocab),frequencies=matrix,normalized=normalized)
    meta={'status':'preliminary','manual_relevance_verified':False,'documents':len(rows),'included_pages':sum(r['included'] for r in decisions),'city_site_pairs':len(sites),'shape':list(matrix.shape),'site_counts':{c:counts[c] for c in CITIES},'excluded_cities':[c for c in CITIES if c not in cities], 'manual_review_count':len(reviews), 'zero_dish_sites':sum(not ds for ds in sites.values()),'below_target':[c for c in CITIES if counts[c]<10],'site_grouping':'hostname with explicit parent-domain aliases; not full public suffix resolution'}
    for name,data in [('metadata',meta),('decisions',decisions),('site_dishes',[{'city_id':c,'site':s,'dishes':sorted(ds)} for (c,s),ds in sorted(sites.items())])]:
        (args.output/f'{name}.json').write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps(meta,ensure_ascii=False,indent=2)); print('MATRIX CHECKS PASSED')

if __name__ == '__main__':
    main()
