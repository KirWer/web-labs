import numpy as np
import pytest
from topic_models.vectorization import build_vectorizers
from topic_models.lda_model import fit_lda
from topic_models.nmf_model import fit_nmf

@pytest.fixture(scope='module')
def vectors():
    return build_vectorizers(['apple pear fruit','pear apple orchard','fruit orchard pear','engine wheel car','car wheel road','engine road car'])

def test_vectorization(vectors):
    c,t=vectors.count_matrix,vectors.tfidf_matrix
    assert c.shape==t.shape==(6,len(vectors.feature_names))
    assert len(set(vectors.feature_names))==c.shape[1]
    assert np.all(c.data>0) and np.all(t.data>0)
    assert np.all(c.data==np.floor(c.data))
    np.testing.assert_allclose(np.sqrt(t.multiply(t).sum(axis=1)).A1,1)

def test_lda(vectors):
    r=fit_lda(vectors.count_matrix,vectors.feature_names,n_topics=2,n_top_words=3)
    assert r.document_topic.shape==(6,2)
    assert np.all(r.document_topic>=0)
    np.testing.assert_allclose(r.document_topic.sum(axis=1),1)
    assert len(r.topics)==2

@pytest.mark.parametrize('variant',['frobenius','kl'])
def test_nmf(vectors,variant):
    r=fit_nmf(vectors.tfidf_matrix,vectors.feature_names,variant=variant,n_topics=2,n_top_words=3)
    assert r.document_topic.shape==(6,2)
    assert np.all(r.raw_w>=0) and np.all(r.raw_h>=0)
    np.testing.assert_allclose(r.document_topic.sum(axis=1),1)
    assert r.metrics['init']=='nndsvda' and r.metrics['max_iter']==2000
    assert len(r.topics)==2
