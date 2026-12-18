#!/usr/bin/env python3
"""For compare_export.lrdevplugin: a plug-in can apply a preset but not a profile, so this writes a preset
"Apply NAME" for each profile (.xmp with crs:PresetType="Look") in a folder, and one for Lightroom's own Adobe Color.
The preset names the profile by its UUID, as Adobe's own presets do, so the profile has to be imported too.
usage: make_presets.py FOLDER"""
import hashlib, pathlib, re, sys
from xml.sax.saxutils import escape, quoteattr

GROUP = 'Caduceus test'
ADOBE_COLOR = ('Adobe Color', 'B952C231111CD8E0ECCF14B86BAA7077', 'Profiles', False)


def wrapper(name, uuid, group, amount):
    title = f'Apply {name}'
    alt = lambda tag, text, pad: (f'{pad}<crs:{tag}>\n{pad} <rdf:Alt>\n{pad}  <rdf:li xml:lang="x-default">{escape(text)}</rdf:li>\n'
                                  f'{pad} </rdf:Alt>\n{pad}</crs:{tag}>\n')
    return f'''<x:xmpmeta xmlns:x="adobe:ns:meta/" x:xmptk="Caduceus">
 <rdf:RDF xmlns:rdf="http://www.w3.org/1999/02/22-rdf-syntax-ns#">
  <rdf:Description rdf:about=""
    xmlns:crs="http://ns.adobe.com/camera-raw-settings/1.0/"
   crs:PresetType="Normal"
   crs:Cluster=""
   crs:UUID="{hashlib.md5(title.encode()).hexdigest().upper()}"
   crs:SupportsAmount="False"
   crs:SupportsColor="True"
   crs:SupportsMonochrome="False"
   crs:SupportsHighDynamicRange="True"
   crs:SupportsNormalDynamicRange="True"
   crs:SupportsSceneReferred="True"
   crs:SupportsOutputReferred="False"
   crs:CameraModelRestriction=""
   crs:Copyright=""
   crs:ContactInfo=""
   crs:Version="15.0"
   crs:ProcessVersion="11.0"
   crs:HasSettings="True">
{alt('Name', title, '   ')}{alt('ShortName', title, '   ')}{alt('SortName', title, '   ')}{alt('Group', GROUP, '   ')}   <crs:Look>
    <rdf:Description
     crs:Name={quoteattr(name)}
     crs:Amount="1.000000"
     crs:UUID="{uuid}"
     crs:SupportsAmount="{str(amount).lower()}"
     crs:SupportsMonochrome="false"
     crs:SupportsOutputReferred="false"
     crs:Stubbed="true">
{alt('Group', group, '    ')}    </rdf:Description>
   </crs:Look>
  </rdf:Description>
 </rdf:RDF>
</x:xmpmeta>
'''


def main(folder):
    looks = [ADOBE_COLOR]
    for f in sorted(folder.glob('*.xmp')):
        text = f.read_text()
        if 'crs:PresetType="Look"' in text:
            looks.append((f.stem, re.search(r'crs:UUID="(\w+)"', text)[1], GROUP, True))
    for look in looks:
        (folder / f'Apply {look[0]}.xmp').write_text(wrapper(*look))
        print('Apply', look[0])


if __name__ == '__main__':
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    main(pathlib.Path(sys.argv[1]))
