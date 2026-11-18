"""Read-only publication PDF checks; run in an environment with pypdf installed.

These checks complement, rather than replace, visual inspection of every page.
"""
from pathlib import Path
import json
import re

from pypdf import PdfReader

ROOT = Path(__file__).resolve().parents[2]


def embedded_fonts(resources, names, seen):
    """Check fonts in pages and nested vector-figure resources."""
    if resources is None:
        return
    resources = resources.get_object()
    for ref in resources.get('/Font', {}).values():
        font = ref.get_object()
        descendants = font.get('/DescendantFonts', [font])
        for child in descendants:
            child = child.get_object()
            name = str(child.get('/BaseFont', 'Type3'))
            names.add(name)
            if child.get('/Subtype') == '/Type3':
                assert child.get('/CharProcs'), f'empty Type3 font: {name}'
                continue
            descriptor = child.get('/FontDescriptor')
            assert descriptor, f'font descriptor missing: {name}'
            descriptor = descriptor.get_object()
            assert any(key in descriptor for key in ('/FontFile', '/FontFile2', '/FontFile3')), f'unembedded font: {name}'
    for ref in resources.get('/XObject', {}).values():
        key = (getattr(ref, 'idnum', None), getattr(ref, 'generation', None))
        if key in seen:
            continue
        seen.add(key)
        embedded_fonts(ref.get_object().get('/Resources'), names, seen)


def main():
    results = {}
    for name in ('helixguard_ieee', 'helixguard_supplement'):
        reader = PdfReader(ROOT / f'paper/{name}.pdf')
        text = '\n'.join(p.extract_text() for p in reader.pages)
        if name == 'helixguard_ieee':
            assert len(reader.pages) == 6, f'expected six pages, got {len(reader.pages)}'
            assert re.findall(r'TABLE\s+([IVX]+)\b', text) == ['I', 'II', 'III', 'IV', 'V']
            assert len(re.findall(r'Fig\.\s+[123]\.', text)) == 3
            assert '0.923 [0.842, 0.984]' in text
            assert '0.814 [0.740, 0.883]' in text
            assert not re.search(r'\bp\s*=\s*0\.', text), 'pilot p-values belong in supplement'
        else:
            assert 'Monte Carlo' in text and '100' in text and '200' in text
        assert '\ufffd' not in text and '??' not in text
        assert all(p.extract_text().strip() for p in reader.pages), 'empty page'
        fonts = set()
        for page in reader.pages:
            embedded_fonts(page.get('/Resources'), fonts, set())
        assert any('NimbusRom' in font or 'Times' in font for font in fonts), 'IEEE Times font missing'
        log = (ROOT / f'paper/{name}.log').read_text(errors='replace')
        assert not re.search(r'Overfull|undefined|Missing character|defaults substituted', log), 'TeX errors/warnings need review'
        results[name] = {'pages': len(reader.pages), 'words': len(text.split()),
                         'table_captions': re.findall(r'TABLE\s+([IVX]+)\b', text),
                         'all_fonts_embedded': True}
    print(json.dumps(results, indent=2))


if __name__ == '__main__':
    main()
