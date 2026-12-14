import argparse
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace
import pytest
from scripts import collect_news as n, collect_products as p, collect_city_food as city

@pytest.mark.parametrize('value,expected',[('$1,234.50',1234.5),('0',0),('-1',None),('bad',None),(None,None)])
def test_price(value,expected): assert p.parse_price(value)==expected

@pytest.mark.parametrize('value,expected',[(' Phones ','smartphones'),('mobile-phones','smartphones'),('Laptops','laptops')])
def test_category(value,expected): assert p.normalize_category(value)==expected

def test_deduplication():
    a=dict(id='1',url='https://a',text='Hello world')
    b=dict(id='2',url='https://b',text=' hello  WORLD ')
    c=dict(id='3',url='https://c',text='Other')
    rows,count=p.deduplicate_products([a,b,c])
    assert rows==[a,c] and count==1

def test_dates():
    assert n.parse_datetime('2026-01-01T03:00:00+03:00').isoformat()=='2026-01-01T00:00:00+00:00'
    with pytest.raises(ValueError): n.parse_datetime('invalid')

def test_news_parser():
    html='''<article class="tm-articles-list__item"><h2><a href="/ru/articles/123/">Title</a></h2><time datetime="2026-01-01T00:00:00Z"></time><div class="article-formatted-body">Summary</div></article><article class="tm-articles-list__item"></article>'''
    cards, articles = n.extract_articles(html, n.ARTICLES_URL)
    assert len(cards) == 2
    assert len(articles) == 1
    row = articles[0]
    assert row['id']=='123' and row['text']=='Title. Summary'
    assert row['url']=='https://habr.com/ru/articles/123/'

@pytest.mark.parametrize('status',[403,429])
def test_blocked_domain(monkeypatch,status):
    collector=city.CityCollector()
    calls=[]
    def get(url,**kwargs):
        calls.append(url)
        return SimpleNamespace(status_code=status)
    monkeypatch.setattr(collector.session,'get',get)
    monkeypatch.setattr(city.time,'sleep',lambda _:None)
    with pytest.raises(ValueError,match=f'http_{status}'): collector.request('https://example.org/a')
    with pytest.raises(ValueError,match='domain_blocked'): collector.request('https://example.org/b')
    assert len(calls)==1

@pytest.mark.parametrize('value',['0','-1'])
def test_positive_int(value):
    with pytest.raises(argparse.ArgumentTypeError): n.positive_int(value)

BASE=Path(__file__).resolve().parents[1]
@pytest.mark.parametrize('script,args,code',[('cluster_cities.py',['--help'],0),('cluster_cities.py',['--min-k','1'],2),('topic_modeling.py',['--help'],0),('topic_modeling.py',['--dataset','news','--method','lda','--topics','0'],2)])
def test_cli(script,args,code):
    r=subprocess.run([sys.executable,str(BASE/script),*args],cwd=BASE,capture_output=True,timeout=60)
    assert r.returncode==code, r.stderr.decode(errors='replace')
