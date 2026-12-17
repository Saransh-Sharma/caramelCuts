"""Deterministic, offline presentation shared by both Listening Bench reports."""
import base64
import hashlib
import html
from html.parser import HTMLParser
import json
import os
from pathlib import Path
import re

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
BRAND = ROOT / 'Brand'
SNAPSHOTS = HERE / 'Snapshots'


def digest(data):
    return hashlib.sha256(data).hexdigest()


def checked_bytes(path, sha):
    raw = path.read_bytes()
    if digest(raw) != sha:
        raise ValueError(f'Checksum mismatch for {path}')
    return raw


def media_path(root, relative):
    root = Path(root).resolve()
    relative = Path(relative)
    if relative.is_absolute() or '..' in relative.parts:
        raise ValueError('Expected a relative media path')
    path = (root / relative).resolve()
    if not path.is_relative_to(root) or path.suffix.lower() not in {'.flac', '.wav'}:
        raise ValueError('Unsafe audio reference')
    return path


def snapshot(name):
    data = json.loads((SNAPSHOTS / f'{name}.json').read_text(encoding='utf-8'))
    if data.get('version') != 1:
        raise ValueError('Unsupported Listening Bench snapshot')
    return data


def write_text(path, content):
    path = Path(path)
    path.parent.mkdir(exist_ok=True, parents=True)
    scratch = path.with_suffix(f'.{os.getpid()}.partial')
    scratch.write_text(content, encoding='utf-8')
    scratch.replace(path)


def display_catalog():
    catalog = json.loads((BRAND/'catalog.json').read_text())
    indexed = {m['id']: m for m in catalog['models']}
    if catalog.get('version') != 1 or len(indexed) != len(catalog['models']):
        raise ValueError('Unexpected catalog version or duplicate model ID')
    return indexed


class _Payload(HTMLParser):
    def __init__(self):
        super().__init__()
        self.recording = False
        self.chunks = []
        self.count = 0

    def handle_starttag(self, tag, attrs):
        props = dict(attrs)
        if tag == 'script' and props.get('id') == 'bench-data':
            if props.get('type') != 'application/json':
                raise ValueError('Expected a JSON data block')
            self.count += 1
            self.recording = True

    def handle_data(self, text):
        if self.recording:
            self.chunks.append(text)

    def handle_endtag(self, tag):
        if tag == 'script':
            self.recording = False


def read_payload(path):
    """Read the non-executable data block without interpreting a report's JS."""
    parser = _Payload()
    parser.feed(Path(path).read_text(encoding='utf-8'))
    parser.close()
    if parser.count != 1 or parser.recording:
        raise ValueError('Expected one complete Listening Bench data block')
    payload = json.loads(''.join(parser.chunks))
    if payload.get('version') != 1:
        raise ValueError('Unsupported report data version')
    return payload


def uri(path, mime):
    return 'data:' + mime + ';base64,' + base64.b64encode(path.read_bytes()).decode('ascii')


def typography():
    declarations = []
    for family, name, weight, style in [
        ('Geist', 'Geist-variable', '100 900', 'normal'),
        ('Geist Mono', 'GeistMono-variable', '100 900', 'normal'),
        ('Instrument Serif', 'InstrumentSerif-Regular', '400', 'normal'),
        ('Instrument Serif', 'InstrumentSerif-Italic', '400', 'italic'),
    ]:
        src = uri(BRAND / 'Fonts' / (name + '.ttf'), 'font/ttf')
        declarations.append(f'@font-face{{font-family:"{family}";src:url("{src}") format("truetype");'
                            f'font-style:{style};font-weight:{weight};font-display:swap}}')
    return '\n'.join(declarations)


def document(template, data, *, portable, audio=''):
    src = (HERE / template).read_text()
    licenses = []
    for name, file in [('Geist', 'geist'), ('Geist Mono', 'geistmono'), ('Instrument Serif', 'instrumentserif')]:
        notice = (BRAND / 'Fonts' / ('OFL-' + file + '.txt')).read_text()
        notice = '\n'.join(line.rstrip() for line in notice.splitlines())
        licenses.append(f'<details><summary>{name}</summary><pre>{html.escape(notice)}</pre></details>')
    data = dict(data, version=1, catalog=display_catalog(), portable=portable)
    payload = json.dumps(data, ensure_ascii=False, separators=(',', ':'), allow_nan=False).replace('<', r'\u003c')
    logo = lambda stem: uri(BRAND / 'Marks' / (stem + '.svg'), 'image/svg+xml')
    parts = {
        'ICON': logo('bench'), 'PRIMARY': logo('primary'), 'REVERSE': logo('reverse'),
        'STYLE': '\n'.join((typography(), (BRAND/'theme.css').read_text(), (HERE/'bench.css').read_text())),
        'LICENSES': '\n'.join(licenses), 'DATA': payload, 'AUDIO': audio,
        'SHARED': (HERE / 'bench.js').read_text(),
        'LOCAL': '' if portable else '<a href="../Models/">Local model folders ↗</a>',
    }
    # Single-pass substitution prevents a user's script from introducing another token.
    return re.sub(r'@@([A-Z]+)@@', lambda m: parts[m[1]], src)


def render_dashboard(data, portable=True):
    return document('template.html', data, portable=portable)
