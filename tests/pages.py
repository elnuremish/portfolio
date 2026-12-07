"""Check language navigation, translation coverage and unchanged media selection."""
import re
from html.parser import HTMLParser
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class Page(HTMLParser):
    def __init__(self, path):
        super().__init__()
        self.tags = []
        self.text = []
        self.feed(path.read_text())

    def handle_starttag(self, tag, attrs):
        self.tags.append((tag, dict(attrs)))

    def handle_data(self, text):
        self.text.append(text)


for slug in ('index', 'scherdakov', 'adat', 'nebesnaya', 'other'):
    pages = [Page(ROOT / f'{slug}{suffix}.html') for suffix in ('', '-en')]
    for page, lang, suffix in zip(pages, ('ru', 'en'), ('', '-en')):
        assert page.tags[0] == ('html', {'lang': lang})
        switches = [a for tag, a in page.tags if tag == 'nav' and a.get('class') == 'language-switch']
        assert len(switches) == 1
        target = f'{slug}{"-en" if lang == "ru" else ""}.html'
        if target == 'index.html':
            target = './'
        assert any(a.get('href') == target and a.get('hreflang') for tag, a in page.tags if tag == 'a')
        for tag, attrs in page.tags:
            href = attrs.get('href', '')
            assert href != 'index.html', attrs
            if tag == 'a' and (href == './' or href.endswith('.html')):
                filename = 'index.html' if href == './' else href
                assert (ROOT / filename).is_file(), attrs
                if not attrs.get('hreflang'):
                    assert filename.endswith('-en.html') == (lang == 'en'), attrs
        if slug != 'index':
            home_url = 'index-en.html' if lang == 'en' else './'
            assert sum(tag == 'a' and a.get('href') == home_url for tag, a in page.tags) == 2
        if lang == 'en':
            assert not re.search('[А-Яа-яЁё]', ''.join(page.text)), slug
        contacts = ('написать', 'телеграм-канал', 'почта') if lang == 'ru' else ('message', 'telegram channel', 'email')
        for label in contacts:
            assert label in page.text, (slug, lang, label)
        media = [(tag, {k: v for k, v in a.items() if k not in ('alt', 'aria-label', 'title')})
                 for tag, a in page.tags if tag in ('video', 'img', 'source')]
        if lang == 'ru':
            original_media = media
        else:
            assert media == original_media, f'{slug}: translated page changed media loading'
    print(f'{slug}: RU/EN links, text and media verified')
