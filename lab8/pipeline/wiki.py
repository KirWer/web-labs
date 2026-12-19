"""Адаптация клиента ЛР 3 без переводчиков и дополнительных сервисов."""
from __future__ import annotations
import logging
import time
from typing import Any
from urllib.parse import quote
import json
from urllib.request import Request, urlopen
from urllib.error import HTTPError
from urllib.parse import urlencode

logger = logging.getLogger(__name__)
DEFAULT_TIMEOUT = 15
USER_AGENT = "WebLabs8/1.0 (https://github.com/KirWer/web-labs)"

class WikimediaClient:

    def __init__(self, timeout: int=DEFAULT_TIMEOUT, min_delay: float=0.12) -> None:
        self.timeout = timeout
        self.min_delay = min_delay
        self._last_request_ts = 0.0
    def _get_json(self, api_url: str, params: dict[str, Any]) -> dict[str, Any]:
        """Выполняет GET-запрос к MediaWiki API с соблюдением rate limit и повтором при 429."""
        for attempt in range(4):
            elapsed = time.monotonic() - self._last_request_ts
            if elapsed < self.min_delay:
                time.sleep(self.min_delay - elapsed)
            request = Request(api_url + "?" + urlencode(params),
                              headers={"User-Agent": USER_AGENT})
            try:
                with urlopen(request, timeout=self.timeout) as response:
                    return json.load(response)
            except HTTPError as exc:
                if exc.code != 429 or attempt == 3:
                    raise
                time.sleep(2 ** attempt)
            finally:
                self._last_request_ts = time.monotonic()

    @staticmethod
    def wikipedia_api(lang: str='ru') -> str:
        return f'https://{lang}.wikipedia.org/w/api.php'

    def get_wikipedia_article(self, title: str, lang: str='ru', extract_chars: int=2500, links_limit: int=80, images_limit: int=10, include_langlinks: bool=True) -> dict[str, Any] | None:
        """Получает содержимое статьи Википедии, изображения, ссылки и Q-ID Викиданных."""
        props = ['extracts', 'info', 'links', 'images', 'pageprops']
        if include_langlinks:
            props.append('langlinks')
        params: dict[str, Any] = {'action': 'query', 'format': 'json', 'formatversion': 2, 'titles': title, 'redirects': 1, 'prop': '|'.join(props), 'explaintext': 1, 'exchars': extract_chars, 'inprop': 'url', 'plnamespace': 0, 'pllimit': links_limit, 'imlimit': images_limit, 'ppprop': 'wikibase_item'}
        if include_langlinks:
            params['lllimit'] = 50
        data = self._get_json(self.wikipedia_api(lang), params)
        pages = data.get('query', {}).get('pages', [])
        if not pages or pages[0].get('missing'):
            return None
        page = pages[0]
        raw_links = [link['title'] for link in page.get('links', []) if link.get('ns', 0) == 0 and link.get('title')]
        raw_images = [img['title'] for img in page.get('images', []) if img.get('title') and (not img['title'].lower().endswith('.svg'))]
        image_urls = []
        langlinks = {ll['lang']: ll['title'] for ll in page.get('langlinks', []) if 'lang' in ll and 'title' in ll}
        return {'source': f'wikipedia:{lang}', 'lang': lang, 'pageid': page.get('pageid'), 'title': page.get('title'), 'url': page.get('fullurl') or f"https://{lang}.wikipedia.org/wiki/{quote(page.get('title', '').replace(' ', '_'))}", 'wikidata_id': page.get('pageprops', {}).get('wikibase_item'), 'text': page.get('extract', '').strip(), 'images': image_urls, 'image_titles': raw_images, 'links': raw_links, 'langlinks': langlinks}
