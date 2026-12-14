import pytest
from city_clustering.build_city_matrix import build

def test_zero_dish_site_denominator():
    rows=[dict(id=str(i),city_id='perm',domain=f'{i}.ru',dishes=d,status='review',reasons=[]) for i,d in enumerate([['plov'],[]])]
    reviews={r['id']:{'status':'accepted','note':'local menu'} for r in rows}
    cities,vocab,f,x,counts,sites,decisions=build(rows,reviews)
    assert counts['perm']==2
    assert f[0,0]==pytest.approx(.5)
    assert x[0,0]==pytest.approx(1)

def test_unknown_review():
    with pytest.raises(ValueError):
        build([],{'unknown':{'status':'accepted','note':'test'}})
