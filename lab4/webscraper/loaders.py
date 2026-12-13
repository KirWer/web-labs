import re
from html import unescape

from ftfy import fix_text
from itemloaders import ItemLoader
from itemloaders.processors import (
    Identity,
    Join,
    MapCompose,
    TakeFirst,
)
from w3lib.html import remove_tags


def clean_text(value):
    """Normalize extracted text without changing its case."""

    if value is None:
        return None

    text = str(value)
    text = fix_text(text)
    text = remove_tags(text)
    text = unescape(text)
    text = re.sub(r"\s+", " ", text).strip()

    return text or None


class NewsLoader(ItemLoader):
    """Loader for news articles."""

    default_input_processor = MapCompose(clean_text)
    default_output_processor = TakeFirst()

    summary_out = Join(" ")

    url_in = Identity()
    date_in = Identity()
    collected_at_in = Identity()


class ProductLoader(ItemLoader):
    """Loader for ecommerce products."""

    default_input_processor = MapCompose(clean_text)
    default_output_processor = TakeFirst()

    description_out = Join(" ")

    url_in = Identity()
    price_in = Identity()
    rating_in = Identity()
    collected_at_in = Identity()