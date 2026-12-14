from dataclasses import dataclass

import numpy as np

from scipy.sparse import csr_matrix

from sklearn.feature_extraction.text import (
    CountVectorizer,
    TfidfVectorizer,
)


@dataclass
class VectorizationResult:
    count_vectorizer: CountVectorizer
    tfidf_vectorizer: TfidfVectorizer
    count_matrix: csr_matrix
    tfidf_matrix: csr_matrix
    feature_names: np.ndarray


def validate_documents(documents):
    documents = list(documents)

    if not documents:
        raise ValueError("Empty document collection")

    for document in documents:
        if not isinstance(document, str):
            raise TypeError(
                "All documents must be strings"
            )

        if not document.strip():
            raise ValueError(
                "Empty document detected"
            )

    return documents


def build_vectorizers(
    documents,
    max_features=1000,
    min_df=2,
    max_df=0.95,
):
    documents = validate_documents(documents)

    if max_features is not None:
        if max_features < 1:
            raise ValueError(
                "max_features must be positive"
            )

    common_parameters = {
        "tokenizer": str.split,
        "token_pattern": None,
        "lowercase": False,
        "stop_words": None,
        "ngram_range": (1, 1),
    }

    count_vectorizer = CountVectorizer(
        **common_parameters,
        max_features=max_features,
        min_df=min_df,
        max_df=max_df,
        dtype=np.int64,
    )

    count_matrix = (
        count_vectorizer.fit_transform(documents)
        .tocsr()
    )

    tfidf_vectorizer = TfidfVectorizer(
        **common_parameters,
        vocabulary=count_vectorizer.vocabulary_.copy(),
        use_idf=True,
        smooth_idf=True,
        sublinear_tf=False,
        norm="l2",
        dtype=np.float64,
    )

    tfidf_matrix = (
        tfidf_vectorizer.fit_transform(documents)
        .tocsr()
    )

    feature_names = np.asarray(
        count_vectorizer.get_feature_names_out(),
        dtype=str,
    )

    if count_matrix.shape != tfidf_matrix.shape:
        raise RuntimeError(
            "Vectorization matrix shape mismatch"
        )

    if not np.array_equal(
        feature_names,
        tfidf_vectorizer.get_feature_names_out(),
    ):
        raise RuntimeError(
            "Vectorizer vocabulary mismatch"
        )

    if count_matrix.nnz == 0:
        raise RuntimeError(
            "Empty count matrix"
        )

    if tfidf_matrix.nnz == 0:
        raise RuntimeError(
            "Empty TF-IDF matrix"
        )

    return VectorizationResult(
        count_vectorizer=count_vectorizer,
        tfidf_vectorizer=tfidf_vectorizer,
        count_matrix=count_matrix,
        tfidf_matrix=tfidf_matrix,
        feature_names=feature_names,
    )


def matrix_statistics(matrix):
    rows, columns = matrix.shape

    total_cells = rows * columns

    nonzero = int(matrix.nnz)

    row_nnz = np.asarray(
        matrix.getnnz(axis=1)
    ).ravel()

    density = (
        nonzero / total_cells
        if total_cells else 0.0
    )

    sparse_bytes = (
        matrix.data.nbytes
        + matrix.indices.nbytes
        + matrix.indptr.nbytes
    )

    return {
        "documents": int(rows),
        "features": int(columns),
        "nonzero_elements": nonzero,
        "zero_elements": int(
            total_cells - nonzero
        ),
        "density": float(density),
        "sparsity": float(1 - density),
        "empty_rows": int(
            np.sum(row_nnz == 0)
        ),
        "mean_nonzero_per_document": float(
            row_nnz.mean()
        ) if rows else 0.0,
        "sparse_memory_bytes": int(sparse_bytes),
        "dense_memory_bytes": int(
            total_cells * matrix.dtype.itemsize
        ),
    }


def validate_vectorization(result):
    counts = result.count_matrix
    tfidf = result.tfidf_matrix

    assert counts.shape == tfidf.shape

    assert counts.shape[1] == len(
        result.feature_names
    )

    assert len(set(result.feature_names)) == len(
        result.feature_names
    )

    assert np.issubdtype(
        counts.dtype,
        np.integer,
    )

    assert np.all(counts.data >= 0)
    assert np.all(tfidf.data >= 0)

    assert np.all(
        np.isfinite(tfidf.data)
    )

    assert (
                   (counts != 0) != (tfidf != 0)
           ).nnz == 0

    row_norms = np.sqrt(
        np.asarray(
            tfidf.multiply(tfidf).sum(axis=1)
        ).ravel()
    )

    nonempty = counts.getnnz(axis=1) > 0

    assert np.allclose(
        row_norms[nonempty],
        1.0,
    )

    assert np.allclose(
        row_norms[~nonempty],
        0.0,
    )

    return {
        "matrix_shapes": "OK",
        "shared_vocabulary": "OK",
        "nonnegative_values": "OK",
        "finite_values": "OK",
        "l2_normalization": "OK",
    }