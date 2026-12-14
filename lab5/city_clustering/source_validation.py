import argparse
import csv
import hashlib
import json
import re
import unicodedata
from collections import Counter, defaultdict
from pathlib import Path

BASE = Path(__file__).resolve().parents[1]
CITIES = dict(zip('perm kungur solikamsk kudymkar berezniki kazan ufa yekaterinburg moscow nizhny_novgorod saint_petersburg petrozavodsk novosibirsk vladivostok khabarovsk'.split(), ['перм','кунгур','соликамск','кудымкар','березник','казан','уф','екатеринбург','моск','нижн','петербург','петрозаводск','новосибирск','владивосток','хабаровск']))

def normalize(text):
    return ' '.join(unicodedata.normalize('NFKC', text).casefold().replace('ё','е').split())

def extract(text, dictionary):
    text = normalize(text)
    return sorted(name for name, aliases in dictionary.items() if any(re.search(r'(?<!\w)'+re.escape(normalize(alias))+r'(?!\w)', text) for alias in [name,*aliases]))

def audit(pages, dictionary):
    hashes = defaultdict(set)
    for r in pages:
        assert hashlib.sha256(' '.join(r['text'].casefold().split()).encode()).hexdigest() == r['text_sha256'], r['id']
        hashes[r['text_sha256']].add(r['city_id'])
    results = []
    for r in pages:
        text = normalize(r['text']); title = normalize(r['title']); city = r['city_id']
        dishes = extract(text, dictionary)
        reasons = []
        if re.search(r'казино|casino|greatfirevpn|футбольном клубе|восстановление сайтов', title): reasons.append('unrelated_title')
        if r['domain'] == '8minut.com' or text.count('�') > 5: reasons.append('encoding')
        if len(hashes[r['text_sha256']]) > 1: reasons.append('cross_city_duplicate')
        if not dishes: reasons.append('no_dictionary_matches')
        if not re.search(r'(?<![а-я])'+CITIES[city]+r'[а-я]*', title+' '+text): reasons.append('city_not_confirmed')
        if city != 'moscow' and re.search(r'в москве|москва$', title): reasons.append('other_city_title')
        results.append(dict(id=r['id'],city_id=city,domain=r['domain'],url=r['url'],title=r['title'],dishes=dishes,reasons=reasons,status='review' if reasons else 'candidate'))
    return results

def main():
    p=argparse.ArgumentParser(); p.add_argument('--input',type=Path,default=BASE/'data/tmp/city_collection_final/city_pages.json'); p.add_argument('--dictionary',type=Path,default=BASE/'data/dictionaries/dishes.json'); p.add_argument('--output',type=Path,default=BASE/'data/tmp/city_audit'); a=p.parse_args()
    pages=json.loads(a.input.read_text(encoding='utf-8')); dictionary=json.loads(a.dictionary.read_text(encoding='utf-8')); rows=audit(pages,dictionary)
    a.output.mkdir(parents=True,exist_ok=True)
    (a.output/'audit.json').write_text(json.dumps(rows,ensure_ascii=False,indent=2),encoding='utf-8')
    with (a.output/'audit.csv').open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0])); w.writeheader(); w.writerows({**r,'dishes':'; '.join(r['dishes']),'reasons':'; '.join(r['reasons'])} for r in rows)
    print('Documents:',len(rows),'Dictionary:',len(dictionary)); print('Statuses:',dict(Counter(r['status'] for r in rows))); print('Flags:',dict(Counter(x for r in rows for x in r['reasons'])))
    for city in CITIES:
        subset=[r for r in rows if r['city_id']==city and r['status']=='candidate']; print(city, 'pages:',len(subset),'hosts:',len({r['domain'] for r in subset}))
    print('AUDIT COMPLETED (manual relevance review still required)')
if __name__=='__main__': main()
