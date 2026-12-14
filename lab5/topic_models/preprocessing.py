import html
import re
import unicodedata

from functools import lru_cache

import ftfy
import nltk
import pymorphy3

from bs4 import BeautifulSoup
from nltk.corpus import stopwords
from nltk.stem import WordNetLemmatizer

from topic_models.nltk_resources import (
    ensure_nltk_resources,
)


TOKEN_PATTERN = re.compile(
    r"[а-яё]+|[a-z]+",
    flags=re.IGNORECASE,
)

CYRILLIC_PATTERN = re.compile(
    r"^[а-яё]+$"
)

LATIN_PATTERN = re.compile(
    r"^[a-z]+$"
)

URL_PATTERN = re.compile(
    r"(?:https?://|www\.)\S+",
    flags=re.IGNORECASE,
)

EMAIL_PATTERN = re.compile(
    r"\b[\w.+-]+@[\w.-]+\.[a-zA-Z]{2,}\b"
)

# Technical abbreviations protected from
# incorrect morphological normalization.
PROTECTED_RUSSIAN_TOKENS = frozenset({
    "ии",
    "ит",
    "гб",
    "мб",
    "тб",
    "кб",
    "пк",
    "ос",
    "рф",
    "сша",
    "бд",
    "субд",
    "цпу",
    "озу",
    "эцп",
    "чпу",
    "вм",
    "впн",
})

# Additional general-purpose Russian stopwords.
EXTRA_RUSSIAN_STOPWORDS = frozenset({
    "который",
    "это",
    "этот",
    "свой",
    "каждый",
    "самый",
    "такой",
    "какой",
    "чей",
    "наш",
    "ваш",
    "мой",
    "твой",
    "данный",
})

def clean_html(text):
    text = ftfy.fix_text(text)
    text = html.unescape(text)

    soup = BeautifulSoup(
        text,
        "lxml",
    )

    for node in soup.select(
        "script, style, noscript"
    ):
        node.decompose()

    return soup.get_text(
        " ",
        strip=True,
    )


def normalize_text(text):
    if not isinstance(text, str):
        raise TypeError(
            "Text must be a string"
        )

    text = clean_html(text)

    text = URL_PATTERN.sub(" ", text)
    text = EMAIL_PATTERN.sub(" ", text)

    text = unicodedata.normalize(
        "NFKC",
        text,
    )

    text = text.casefold()
    text = text.replace("ё", "е")

    return " ".join(text.split())


def tokenize(text):
    normalized = normalize_text(text)

    return TOKEN_PATTERN.findall(
        normalized
    )


def wordnet_pos(tag):
    mapping = {
        "J": "a",
        "V": "v",
        "N": "n",
        "R": "r",
    }

    return mapping.get(
        tag[:1],
        "n",
    )


class TextPreprocessor:
    def __init__(
        self,
        min_token_length=2,
        download_resources=True,
        nltk_data_dir=None,
    ):
        if min_token_length < 1:
            raise ValueError(
                "Minimum token length must be positive"
            )

        self.min_token_length = (
            min_token_length
        )

        # Automatic NLTK resource preparation.
        self.resource_statuses = (
            ensure_nltk_resources(
                data_dir=nltk_data_dir,
                download=download_resources,
            )
        )

        self.russian_stopwords = {
            word.casefold().replace("ё", "е")
            for word in stopwords.words("russian")
        }

        self.russian_stopwords.update(
            EXTRA_RUSSIAN_STOPWORDS
        )

        self.russian_stopwords.difference_update(
            PROTECTED_RUSSIAN_TOKENS
        )

        self.english_stopwords = {
            word.casefold()
            for word in stopwords.words("english")
        }

        self.morph = pymorphy3.MorphAnalyzer()

        self.wordnet_lemmatizer = (
            WordNetLemmatizer()
        )

    @lru_cache(maxsize=100_000)
    def lemmatize_russian(self, token):
        if token in PROTECTED_RUSSIAN_TOKENS:
            return token

        parsed = self.morph.parse(token)

        if not parsed:
            return token

        return (
            parsed[0]
            .normal_form
            .replace("ё", "е")
        )

    @lru_cache(maxsize=100_000)
    def lemmatize_english(self, token, pos):
        return self.wordnet_lemmatizer.lemmatize(
            token,
            pos=pos,
        )

    def is_stopword(self, token):
        return (
            token in self.russian_stopwords
            or token in self.english_stopwords
        )

    def preprocess(self, text):
        tokens = tokenize(text)

        if not tokens:
            return []

        # Tag English words before removing
        # stopwords to retain more context.
        english_positions = [
            index
            for index, token in enumerate(tokens)
            if LATIN_PATTERN.fullmatch(token)
        ]

        english_tokens = [
            tokens[index]
            for index in english_positions
        ]

        tagged = (
            nltk.pos_tag(english_tokens)
            if english_tokens
            else []
        )

        english_tags = {
            index: wordnet_pos(tag)
            for index, (_, tag) in zip(
                english_positions,
                tagged,
            )
        }

        result = []

        for index, token in enumerate(tokens):
            if len(token) < self.min_token_length:
                continue

            if self.is_stopword(token):
                continue

            if CYRILLIC_PATTERN.fullmatch(token):
                lemma = self.lemmatize_russian(
                    token
                )

            elif LATIN_PATTERN.fullmatch(token):
                lemma = self.lemmatize_english(
                    token,
                    english_tags.get(index, "n"),
                )

            else:
                continue

            if len(lemma) < self.min_token_length:
                continue

            if self.is_stopword(lemma):
                continue

            result.append(lemma)

        return result

    def preprocess_text(self, text):
        return " ".join(
            self.preprocess(text)
        )