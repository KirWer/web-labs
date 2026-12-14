from dataclasses import dataclass


RANDOM_STATE = 42

DEFAULT_TOPICS = 10
DEFAULT_TOP_WORDS = 10

MIN_TOPICS = 3
MAX_TOPICS = 20

LDA_MAX_ITER = 100
NMF_MAX_ITER = 2000


@dataclass(frozen=True)
class VectorizerConfig:
    max_features: int | None
    min_df: int
    max_df: float = 0.95


VECTORIZER_CONFIGS = {
    "news": VectorizerConfig(
        max_features=None,
        min_df=2,
    ),
    "products": VectorizerConfig(
        max_features=1000,
        min_df=1,
    ),
    "mixed": VectorizerConfig(
        max_features=None,
        min_df=2,
    ),
}


def get_vectorizer_config(dataset):
    if dataset not in VECTORIZER_CONFIGS:
        raise ValueError(
            f"Unknown dataset: {dataset}"
        )

    return VECTORIZER_CONFIGS[dataset]