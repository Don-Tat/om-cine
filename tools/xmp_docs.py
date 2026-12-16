#!/usr/bin/env python3
"""docs/xmp-fields.json -> docs/xmp-namespace-1.rdf and docs/caduceus-xmp.config (the look in the photo's XMP fields,
docs/FORMATS.md "XMP fields (v2)"). Both files are made from the JSON only: edit a field's description or range there,
then run this. `--check` writes nothing and exits 1 when either file is not what the JSON gives (webapp/tests/xmp.test.ts
runs it).

A field's `description` holds `{range}` where its OM-3 range goes ("-5 to 5"); the RDF also names the E-P7 range when
the JSON has one, and starts the fields new in a version with "vN.".
"""
import json
import pathlib
import sys
from xml.sax.saxutils import escape

ROOT = pathlib.Path(__file__).resolve().parent.parent
DOCS = ROOT / 'docs'
RDF, CFG = DOCS / 'xmp-namespace-1.rdf', DOCS / 'caduceus-xmp.config'


def text(f, ep7=True):
    """A field's description with its ranges filled in."""
    d = f['description']
    if 'ranges' in f:
        lo, hi = f['ranges']['om3']
        assert '{range}' in d, f['name']
        d = d.replace('{range}', f'{lo} to {hi}')
        if ep7 and 'ep7' in f['ranges']:
            lo, hi = f['ranges']['ep7']
            d += f' (E-P7: {lo} to {hi}.)'
    if f.get('since', 1) > 1:
        d = f"v{f['since']}. {d}"
    return d


def rdf(j):
    ns = j['namespace']
    out = ['<?xml version="1.0" encoding="UTF-8"?>',
           '<!-- Made by tools/xmp_docs.py from docs/xmp-fields.json: edit that file, not this one. -->',
           '<rdf:RDF xmlns:rdf="http://www.w3.org/1999/02/22-rdf-syntax-ns#"',
           '         xmlns:rdfs="http://www.w3.org/2000/01/rdf-schema#">',
           f'  <rdf:Description rdf:about="{ns}">',
           '    <rdfs:label>Caduceus XMP namespace, version 1</rdfs:label>',
           f"    <rdfs:comment>Metadata written by Caduceus firmware for OM System cameras, used by om-recipes.com. "
           f"Conventional prefix: {j['prefix']}. Field set version {j['version']} (cad:Version).</rdfs:comment>",
           '  </rdf:Description>']
    for f in j['fields']:
        out += [f'  <rdf:Description rdf:about="{ns}{f["name"]}">',
                '    <rdf:type rdf:resource="http://www.w3.org/1999/02/22-rdf-syntax-ns#Property"/>',
                f'    <rdfs:label>{f["name"]}</rdfs:label>',
                f'    <rdfs:comment>{escape(text(f), {chr(34): "&quot;"})}</rdfs:comment>',
                '  </rdf:Description>']
    return '\n'.join(out + ['</rdf:RDF>']) + '\n'


def config(j):
    q = lambda s: s.replace('\\', '\\\\').replace("'", "\\'")
    out = ["# exiftool config: names the Caduceus for OM-3 look fields a patched camera writes into a JPG's XMP.",
           '# Use:  exiftool -config caduceus-xmp.config -XMP-cad:all photo.jpg',
           '# Made by tools/xmp_docs.py from docs/xmp-fields.json (docs/FORMATS.md "XMP fields"): edit that file, not this one.',
           'package Image::ExifTool::UserDefined;', '',
           '%Image::ExifTool::UserDefined = (',
           "    'Image::ExifTool::XMP::Main' => {",
           f"        {j['prefix']} => {{",
           f"            SubDirectory => {{ TagTable => 'Image::ExifTool::UserDefined::{j['prefix']}' }},",
           '        },', '    },', ');', '',
           f"%Image::ExifTool::UserDefined::{j['prefix']} = (",
           f"    GROUPS => {{ 0 => 'XMP', 1 => 'XMP-{j['prefix']}', 2 => 'Image' }},",
           f"    NAMESPACE => {{ '{j['prefix']}' => '{j['namespace']}' }},",
           "    WRITABLE => 'string',"]
    out += [f"    {f['name']} => {{ Description => '{q(text(f, ep7=False))}' }}," for f in j['fields']]
    return '\n'.join(out + [');', '', '1;  # end']) + '\n'


def main():
    j = json.loads((DOCS / 'xmp-fields.json').read_text())
    want = {RDF: rdf(j), CFG: config(j)}
    if '--check' in sys.argv[1:]:
        stale = [p.name for p, t in want.items() if not p.exists() or p.read_text() != t]
        if stale:
            sys.exit(f"{', '.join(stale)}: not what docs/xmp-fields.json gives. Run: python3 tools/xmp_docs.py")
        return
    for p, t in want.items():
        p.write_text(t)
        print(f'wrote {p.relative_to(ROOT)}')


if __name__ == '__main__':
    main()
