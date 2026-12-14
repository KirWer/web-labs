"""Offline integration tests; all synthetic fixtures live in tmp_path."""
import csv
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys

import numpy as np
import pytest
from PIL import Image
from topic_models import datasets, visualization as viz

ROOT = Path(__file__).resolve().parents[1]


def dump(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False), encoding='utf-8')


def read(path):
    return json.loads(path.read_text(encoding='utf-8'))


def record(i, words):
    return dict(id=str(i), dataset='products', source='synthetic_test',
                tokens=words.split(), processed_text=words, token_count=len(words.split()))


@pytest.fixture
def records():
    return [record(i, words) for i, words in enumerate([
        'phone screen battery camera', 'phone camera battery display',
        'screen phone display camera', 'battery screen phone charger',
        'kitchen spoon plate bowl', 'kitchen plate bowl fork',
        'spoon bowl kitchen fork', 'plate spoon kitchen cup'])]


def test_dataset_roundtrip(tmp_path, monkeypatch, records):
    monkeypatch.setattr(datasets, 'DATA_DIR', tmp_path)
    dump(tmp_path/'products.json', records)
    loaded = datasets.load_records('products')
    assert loaded == records
    assert datasets.get_documents(loaded) == [r['processed_text'] for r in records]
    assert datasets.get_tokenized_documents(loaded) == [r['tokens'] for r in records]


@pytest.mark.parametrize('case', ['unknown','missing','object','empty','fields','duplicate','tokens','count','text','json'])
def test_dataset_rejections(tmp_path, monkeypatch, records, case):
    monkeypatch.setattr(datasets, 'DATA_DIR', tmp_path)
    path = tmp_path/'products.json'
    if case == 'unknown':
        with pytest.raises(ValueError): datasets.load_records('unknown')
        return
    if case == 'missing':
        with pytest.raises(FileNotFoundError): datasets.load_records('products')
        return
    if case == 'object': records = {}
    elif case == 'empty': records = []
    elif case == 'fields': del records[0]['source']
    elif case == 'duplicate': records.append(records[0].copy())
    elif case == 'tokens': records[0]['tokens'] = []
    elif case == 'count': records[0]['token_count'] += 1
    elif case == 'text': records[0]['processed_text'] = 'wrong'
    if case == 'json': path.write_text('{', encoding='utf-8')
    else: dump(path, records)
    with pytest.raises(ValueError): datasets.load_records('products')


def check_png(path):
    with Image.open(path) as im:
        assert im.format == 'PNG'
        assert min(im.size) > 100
        assert im.info['dpi'][0] == pytest.approx(300, abs=1)
        im.verify()


@pytest.mark.parametrize('kind', ['dominant','heatmap','corpus'])
def test_topic_plots(tmp_path, kind):
    x = np.array([[.9,.1],[.8,.2],[.2,.8],[.1,.9]])
    path = tmp_path/f'{kind}.png'
    if kind == 'dominant': viz.plot_dominant_topics(x,path,'Test')
    elif kind == 'heatmap': viz.plot_document_heatmap(x,path,'Test')
    else: viz.plot_corpus_topic_weights(x,[{'dataset':v} for v in ['news','news','products','products']],path,'Test')
    check_png(path)


def run_cli(script, *args):
    env = dict(os.environ, MPLBACKEND='Agg', OMP_NUM_THREADS='1', OPENBLAS_NUM_THREADS='1', MKL_NUM_THREADS='1')
    return subprocess.run([sys.executable,str(ROOT/script),*map(str,args)],cwd=ROOT,env=env,capture_output=True,text=True,encoding='utf-8',errors='replace',timeout=180)


def test_city_pipeline(tmp_path):
    pages=[]
    for i,(city,label,food) in enumerate([
        ('perm','Пермь','борщ уха'),('kungur','Кунгур','борщ уха'),('solikamsk','Соликамск','борщ уха плов'),
        ('kazan','Казань','плов эчпочмак'),('ufa','Уфа','плов эчпочмак'),('moscow','Москва','плов эчпочмак уха')]):
        text=f'{label}: {food}'
        domain=f'test{i}.example.org'
        pages.append(dict(id=str(i),city_id=city,text=text,title=label,domain=domain,url=f'https://{domain}',text_sha256=hashlib.sha256(text.casefold().encode()).hexdigest()))
    source=tmp_path/'pages.json'; dictionary=tmp_path/'dishes.json'; out=tmp_path/'out'
    dump(source,pages); dump(dictionary,{d:[] for d in ['борщ','уха','плов','эчпочмак']})
    result=run_cli('cluster_cities.py','--input',source,'--dictionary',dictionary,'--output',out,'--max-k',2)
    assert result.returncode==0, result.stdout+result.stderr
    manifest=read(out/'pipeline.json')
    assert manifest['completed_stages']==4 and manifest['status']=='preliminary'
    assert manifest['manual_relevance_verified'] is False
    with np.load(out/'matrix/matrix.npz',allow_pickle=False) as z:
        assert z['frequencies'].shape==(6,4)
        np.testing.assert_allclose(np.linalg.norm(z['normalized'],axis=1),1)
    best=read(out/'clusters/best.json')
    assert set(best)=={'kmeans','ward','spectral'}
    assert all(v['k']==2 and -1<=v['silhouette']<=1 for v in best.values())
    with (out/'clusters/assignments.csv').open(encoding='utf-8-sig',newline='') as f:
        assert len(list(csv.DictReader(f)))==18
    meta=read(out/'plots/metadata.json')
    assert len(meta['files'])==7
    for name,digest in meta['files'].items():
        path=out/'plots'/name
        assert hashlib.sha256(path.read_bytes()).hexdigest()==digest
        check_png(path)


@pytest.mark.parametrize('script,args', [('cluster_cities.py',['--min-k','1']),('topic_modeling.py',['--dataset','news','--topics','0'])])
def test_cli_invalid(script,args):
    assert run_cli(script,*args).returncode==2


def test_topic_pipeline(tmp_path, monkeypatch, records):
    import topic_modeling as cli
    data=tmp_path/'data/processed'
    dump(data/'products.json',records)
    monkeypatch.setattr(datasets,'DATA_DIR',data)
    monkeypatch.setattr(cli,'BASE_DIR',tmp_path)
    prefix=tmp_path/'result'
    monkeypatch.setattr(sys,'argv',['topic_modeling.py','--dataset','products','--method','both','--topics','2','--top-words','3','--compare','--output',str(prefix)])
    cli.main()
    for method in ['lda','nmf_frobenius','nmf_kl']:
        meta=read(tmp_path/f'result_{method}_metrics.json')
        assert meta['n_documents']==8 and meta['n_topics']==2
        assert np.isfinite(meta['coherence']['coherence'])
        with np.load(tmp_path/f'result_{method}_matrices.npz',allow_pickle=False) as z:
            assert z['document_topic'].shape==(8,2)
            np.testing.assert_allclose(z['document_topic'].sum(axis=1),1,atol=1e-6)
        for name,info in meta['files'].items():
            assert hashlib.sha256((tmp_path/name).read_bytes()).hexdigest()==info['sha256']
        check_png(tmp_path/f'result_{method}_topics.png')
