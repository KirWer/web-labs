import scrapy


class NewsItem(scrapy.Item):
    """Structured data for a news article."""

    title = scrapy.Field()
    date = scrapy.Field()
    url = scrapy.Field()
    summary = scrapy.Field()
    source = scrapy.Field()
    collected_at = scrapy.Field()


class ProductItem(scrapy.Item):
    """Structured data for an ecommerce product."""

    title = scrapy.Field()
    price = scrapy.Field()
    currency = scrapy.Field()
    rating = scrapy.Field()
    url = scrapy.Field()
    description = scrapy.Field()
    category = scrapy.Field()
    store = scrapy.Field()
    collected_at = scrapy.Field()