import hashlib
import numpy as np
import pytest
from sklearn.metrics import silhouette_score, adjusted_rand_score
from city_clustering.source_validation import normalize, extract, audit
from city_clustering.build_city_matrix import build, site_key
from city_clustering.run_clustering import evaluate

@pytest.mark.parametrize('text,expected', [('  ЁЖ  ','еж'),('ПЛОВ','плов')])
def test_normalize(text, expected):
    assert normalize(text) == expected

@pytest.mark.parametrize('text,expected', [('ПЛОВ, плова, плов',['плов']),('пловец',[]),('посекунчики',['посикунчики']),('',[])])
def test_extract(text, expected):
    assert extract(text, {'плов':['плова'], 'посикунчики':['посекунчики']}) == expected

def page(city, text, title='Меню'):
    return dict(id=city,city_id=city,text=text,title=title,domain='example.org',url='https://example.org',text_sha256=hashlib.sha256(' '.join(text.casefold().split()).encode()).hexdigest())

def test_audit_local():
    row, = audit([page('perm','Пермь: плов')], {'плов':[]})
    assert row['status']=='candidate' and row['dishes']==['плов']

def test_audit_duplicate():
    rows=audit([page('perm','Пермь и Казань: плов'),page('kazan','Пермь и Казань: плов')],{'плов':[]})
    assert all('cross_city_duplicate' in r['reasons'] and r['status']=='review' for r in rows)

def test_audit_bad_hash():
    p=page('perm','Пермь: плов'); p['text_sha256']='bad'
    with pytest.raises(AssertionError): audit([p],{'плов':[]})

@pytest.mark.parametrize('domain,expected',[('www.example.org','example.org'),('ekb.stolle.ru','stolle.ru'),('a.pirnnov.ru','pirnnov.ru'),('notstolle.ru','notstolle.ru')])
def test_site_key(domain,expected):
    assert site_key(domain)==expected

def row(city,domain,dishes,status='candidate'):
    return dict(city_id=city,domain=domain,dishes=dishes,status=status,reasons=[])

def test_frequency_and_deduplication():
    cities,vocab,f,x,counts,sites,decisions=build([row('perm','a.ru',['плов','плов']),row('perm','a.ru',['плов','борщ']),row('perm','b.ru',['борщ']),row('kazan','a.ru',['плов']),row('perm','c.ru',['уха'],'review')])
    assert cities==['perm','kazan'] and vocab==['борщ','плов']
    assert counts['perm']==2 and len(sites)==3
    np.testing.assert_allclose(f,[[1,.5],[0,1]])
    np.testing.assert_allclose(np.linalg.norm(x,axis=1),1)
    assert not decisions[-1]['included']

def test_no_usable_data():
    with pytest.raises(ValueError): build([row('perm','a.ru',[])])

def test_unknown_city():
    with pytest.raises(ValueError): build([row('unknown','a.ru',['плов'])])

@pytest.fixture(scope='module')
def experiment():
    x=np.array([[1,.1],[1,.2],[1,.3],[.1,1],[.2,1],[.3,1]])
    x=x/np.linalg.norm(x,axis=1)[:,None]
    rows,labels=evaluate(x,2,3)
    return x,rows,labels

@pytest.mark.parametrize('method',['kmeans','ward','spectral'])
def test_clustering(method,experiment):
    x,rows,labels=experiment
    y=labels[method,2]
    assert len(y)==len(x) and len(set(y))==2
    assert adjusted_rand_score([0,0,0,1,1,1],y)==pytest.approx(1)
    r=next(r for r in rows if r['method']==method and r['k']==2)
    assert r['silhouette']==pytest.approx(silhouette_score(x,y))
    assert r['singleton_clusters']==0

def test_grid(experiment):
    _,rows,labels=experiment
    assert len(rows)==len(labels)==6
    assert all(-1<=r['silhouette']<=1 for r in rows)
