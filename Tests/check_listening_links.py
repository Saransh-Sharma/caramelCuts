"""Static check of listening bundle navigation. No recording library or ZIP required."""
from html.parser import HTMLParser
from pathlib import Path
import posixpath
import re
import sys
from urllib.parse import unquote, urlsplit

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'Reports'))
from package import listening_docs, listening_files


class Page(HTMLParser):
    def __init__(self):
        super().__init__()
        self.ids = set()
        self.links = []

    def handle_starttag(self, tag, attrs):
        for attr, value in attrs:
            if attr == 'id':
                self.ids.add(value)
            if attr in ('href','src') and not value.startswith('data:'):
                self.links.append(value)


def check():
    files, required = listening_files()
    entries = {name: ROOT/name for name in [*files,'Reports/index.html']}
    assert required <= entries.keys() and all(p.is_file() for p in entries.values())
    for count in (103,407):
        docs = entries.copy()
        listening_docs(docs, count)
        assert f'{count} matched Mac recordings' in docs['README.md']
        assert docs['Reports/iPhone.md'].count('../Brand/Samples/') == 3
        for path, value in docs.items():
            if not path.endswith(('.md','.html')):
                continue
            source = value.read_text() if isinstance(value,Path) else value
            if path.endswith('.html'):
                page = Page()
                page.feed(source)
                links = page.links
                # Export controls inserted by the dashboard script.
                links.extend(re.findall(r"csv\([^\n]+,'([^']+\.csv)'\)",source))
                assert all(ref[1:] in page.ids for ref in links if ref.startswith('#')), path
            else:
                links = re.findall(r'\]\(([^)\n]+)\)',source)
            for ref in links:
                url = urlsplit(ref)
                if url.scheme in ('https','http','mailto') or not url.path:
                    continue
                target = posixpath.normpath(posixpath.join(posixpath.dirname(path),unquote(url.path)))
                assert target in docs, (path,ref)
        print('PASS', count, 'recording guide, study documents and listening page links')


if __name__ == '__main__':
    check()
