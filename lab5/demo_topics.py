"""Synthetic smoke test; not experimental web data. Run from lab5."""
import json
from pathlib import Path
import numpy as np
from topic_models.preprocessing import TextPreprocessor
from topic_models.vectorization import build_vectorizers
from topic_models.lda_model import fit_lda
from topic_models.nmf_model import fit_nmf
from topic_models.coherence import build_coherence_context, calculate_coherence

# Original, deliberately synthetic documents, three groups of six.
DOCUMENTS = [
    'Сервер обрабатывает запросы базы данных и хранит записи.',
    'База данных хранит записи, сервер выполняет запросы.',
    'Сервер базы данных ускоряет запросы и индексирует записи.',
    'Запросы к базе данных выполняет сервер, индекс ускоряет поиск.',
    'Индекс базы данных ускоряет поиск записей на сервере.',
    'Сервер хранит индекс и записи базы данных для поиска.',
    'Laptop battery powers the processor and display.',
    'Laptop display and processor consume battery power.',
    'Laptop processor supports memory and display.',
    'Battery power supports laptop memory and processor.',
    'Laptop memory and processor improve performance.',
    'Laptop battery and display affect performance.',
    'Garden soil supports plants and flowers.',
    'Garden plants need water and soil.',
    'Water helps flowers grow in garden soil.',
    'Garden flowers and plants grow with water.',
    'Soil and water support garden flowers.',
    'Garden plants grow in soil with water.',
]

def main():
    p = TextPreprocessor()
    tokens = [p.preprocess(doc) for doc in DOCUMENTS]
    v = build_vectorizers([' '.join(t) for t in tokens], min_df=1)
    texts, dictionary = build_coherence_context(tokens, v.feature_names)
    models = {
        'lda': fit_lda(v.count_matrix, v.feature_names, n_topics=3, n_top_words=5),
        **{f'nmf_{variant}': fit_nmf(v.tfidf_matrix, v.feature_names, variant=variant, n_topics=3, n_top_words=5) for variant in ('frobenius', 'kl')},
    }
    report = {'synthetic': True, 'documents': len(DOCUMENTS), 'models': {}}
    for name, result in models.items():
        score = calculate_coherence(result.topics, texts, dictionary)['coherence']
        if result.document_topic.shape != (len(DOCUMENTS), 3) or not np.isfinite(score) or not np.isfinite(result.document_topic).all():
            raise RuntimeError(f'Invalid result: {name}')
        report['models'][name] = {'coherence': score, 'topics': result.topics}
        print(f'{name}: c_v={score:.6f}')
    output = Path(__file__).resolve().parent / 'results' / 'smoke' / 'demo_topics.json'
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
    print('DEMO TOPIC MODELING PASSED (synthetic data)')

if __name__ == '__main__':
    main()
