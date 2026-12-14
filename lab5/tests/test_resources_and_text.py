import pytest
from topic_models import nltk_resources as nr

@pytest.fixture
def isolated_path(monkeypatch):
    monkeypatch.setattr(nr.nltk.data, 'path', list(nr.nltk.data.path))


def test_path(tmp_path, isolated_path):
    p = nr.configure_nltk_path(tmp_path/'new')
    assert p.is_dir()
    nr.configure_nltk_path(p)
    assert nr.nltk.data.path[0] == str(p)
    assert nr.nltk.data.path.count(str(p)) == 1

@pytest.mark.parametrize('present', [True, False])
def test_resource_exists(tmp_path, monkeypatch, present):
    def find(name, paths):
        assert paths == [str(tmp_path)]
        if present and name.endswith('.zip'): return object()
        raise LookupError(name)
    monkeypatch.setattr(nr.nltk.data, 'find', find)
    assert nr.resource_exists('corpora/example', tmp_path) is present

@pytest.mark.parametrize('mode', ['available','downloaded','disabled','false','exception','missing_after'])
def test_resource_setup(tmp_path, monkeypatch, isolated_path, mode):
    monkeypatch.setattr(nr, 'REQUIRED_RESOURCES', {'example':'corpora/example'})
    installed = set()
    if mode == 'available': installed.add('corpora/example')
    monkeypatch.setattr(nr, 'resource_exists', lambda path, directory: path in installed)
    calls = []
    def download(name, **kwargs):
        calls.append(name)
        assert kwargs['download_dir'] == str(tmp_path)
        if mode == 'exception': raise OSError('offline')
        if mode == 'false': return False
        if mode != 'missing_after': installed.add('corpora/example')
        return True
    monkeypatch.setattr(nr.nltk, 'download', download)
    if mode in ('available','downloaded'):
        assert nr.ensure_nltk_resources(tmp_path) == {'example':mode}
    else:
        with pytest.raises(RuntimeError): nr.ensure_nltk_resources(tmp_path, download=mode!='disabled')
    assert calls == ([] if mode in ('available','disabled') else ['example'])

@pytest.mark.parametrize('text,expected', [('<p>ЁЖ</p><script>bad</script>', 'еж'), ('  HELLO   world ', 'hello world'), ('Текст https://example.org user@example.org', 'текст')])
def test_normalize_text(text, expected):
    from topic_models.preprocessing import normalize_text
    assert normalize_text(text) == expected

@pytest.mark.parametrize('tag,expected', [('JJ','a'),('VBG','v'),('NN','n'),('RB','r'),('','n')])
def test_wordnet_pos(tag, expected):
    from topic_models.preprocessing import wordnet_pos
    assert wordnet_pos(tag) == expected

def test_tokenize():
    from topic_models.preprocessing import tokenize
    assert tokenize('ИИ, 123, Cars!') == ['ии','cars']

def test_invalid_text():
    from topic_models.preprocessing import normalize_text, TextPreprocessor
    with pytest.raises(TypeError): normalize_text(None)
    with pytest.raises(ValueError): TextPreprocessor(min_token_length=0)

def test_preprocess_mocked_resources(monkeypatch):
    from types import SimpleNamespace
    from topic_models import preprocessing as p
    monkeypatch.setattr(p, 'ensure_nltk_resources', lambda **kw: {})
    monkeypatch.setattr(p, 'stopwords', SimpleNamespace(words=lambda lang: ['и'] if lang=='russian' else ['the']))
    monkeypatch.setattr(p.pymorphy3, 'MorphAnalyzer', lambda: SimpleNamespace(parse=lambda word: [SimpleNamespace(normal_form={'кошки':'кошка'}.get(word,word))]))
    monkeypatch.setattr(p, 'WordNetLemmatizer', lambda: SimpleNamespace(lemmatize=lambda word,pos: {'cars':'car'}.get(word,word)))
    monkeypatch.setattr(p.nltk, 'pos_tag', lambda words: [(w,'NN') for w in words])
    processor = p.TextPreprocessor(download_resources=False)
    assert processor.preprocess('И кошки ИИ the cars') == ['кошка','ии','car']
    assert processor.preprocess_text('') == ''
