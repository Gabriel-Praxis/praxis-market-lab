"""Publish matched, versioned public demo assets. No broker or private data.

Windows runtime files are unchanged. A release-specific preview URL avoids
mixing a new static page with an older cached script on GitHub Pages.
"""
import argparse
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parent


def build(release):
    if not re.fullmatch(r'v[1-9][0-9]*(?:_[0-9]+)?', release):
        raise ValueError('Use a version such as v2 or v3_1.')
    script = 'operator-preview-' + release + '.js'
    style = 'operator-preview-' + release + '.css'
    page = 'Operator_Preview_' + release + '.html'
    source = (ROOT/'operator.html').read_text()
    source = source.replace('<body>', '<body data-demo="true">').replace('Praxis · Paper operator','Praxis · Operator preview')
    source = source.replace('src="operator.js"','src="'+script+'"').replace('href="operator.css"','href="'+style+'"')
    assets = {script:(ROOT/'operator.js').read_bytes(), style:(ROOT/'operator.css').read_bytes(),page:source.encode()}
    for name,data in assets.items():
        path = ROOT/name
        if path.exists() and path.read_bytes() != data:
            raise ValueError('Published preview version differs; choose a new release name.')
    for name,data in assets.items():
        (ROOT/name).write_bytes(data)
    (ROOT/'Operator_Preview.html').write_bytes(assets[page])
    print(page)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--release',default='v2')
    build(parser.parse_args().release)
