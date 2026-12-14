import numpy as np
import pytest
from topic_models import coherence as c, topic_selection as s
from topic_models.vectorization import build_vectorizers, validate_vectorization, matrix_statistics

@pytest.mark.parametrize('docs,error', [([],ValueError),([''],ValueError),([1],TypeError)])
def test_bad_documents(docs,error):
    with pytest.raises(error): build_vectorizers(docs)

def test_statistics():
    v=build_vectorizers(['apple pear','pear plum'],min_df=1,max_df=1.0)
    assert matrix_statistics(v.count_matrix)['nonzero_elements']==4
    assert matrix_statistics(v.count_matrix)['density']==pytest.approx(4/6)
    assert all(x=='OK' for x in validate_vectorization(v).values())

@pytest.mark.parametrize('docs,vocab', [([],None),([[]],None),([['a']],['b'])])
def test_empty_context(docs,vocab):
    with pytest.raises(ValueError): c.build_coherence_context(docs,vocab)

def topic(*words): return {'words':[{'word':w} for w in words]}

@pytest.mark.parametrize('topics', [[],[topic('a')],[topic('a','a')]])
def test_bad_topics(topics):
    with pytest.raises(ValueError): c.extract_topic_terms(topics)

def test_coherence():
    texts,d=c.build_coherence_context([['apple','pear','fruit'],['apple','pear'],['car','road'],['car','road','wheel']], ['apple','pear','car','road'])
    assert len(d)==4 and len(texts)==4
    r=c.calculate_coherence([topic('apple','pear'),topic('car','road')],texts,d)
    assert r['metric']=='c_v' and len(r['per_topic'])==2
    assert np.isfinite(r['coherence'])
    assert r['coherence']==pytest.approx(np.mean(r['per_topic']))
    with pytest.raises(ValueError): c.calculate_coherence([topic('apple','missing')],texts,d)

def row(k=3,score=.5,**kwargs):
    return dict(dataset='news',method='lda',n_topics=k,coherence=score,converged=True,empty_topics=0,unassigned_documents=0)|kwargs

def test_selection():
    best=row(3,.7)
    assert s.select_best_configuration([row(4,.7),best,row(5,.9,converged=False),row(6,.99,empty_topics=1),row(7,.98,unassigned_documents=1)])==best

@pytest.mark.parametrize('rows',[[],[row(converged=False)],[row(),row(dataset='mixed')]])
def test_bad_selection(rows):
    with pytest.raises(ValueError): s.select_best_configuration(rows)

@pytest.mark.parametrize('method',s.METHODS)
def test_configuration(method):
    docs=['apple pear fruit','pear apple orchard','fruit orchard pear','engine wheel car','car wheel road','engine road car']
    v=build_vectorizers(docs,min_df=1,max_df=1.0)
    texts,d=c.build_coherence_context([x.split() for x in docs],v.feature_names)
    r=s.evaluate_configuration('news',method,2,v,texts,d,n_top_words=3)
    assert r['method']==method and r['n_topics']==2 and r['n_documents']==6
    assert np.isfinite(r['coherence']) and len(r['topics'])==2
