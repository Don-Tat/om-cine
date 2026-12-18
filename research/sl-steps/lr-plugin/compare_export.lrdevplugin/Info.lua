-- Camera against Lightroom: exports the comparison JPEGs of the selected photo (what lines 1 to 3 make: Core.lua), and
-- every HSL slider step for data/lightroom.json (line 4: SlSteps.lua).
-- Install: File > Plug-in Manager > Add, pick this .lrdevplugin folder. The presets come from
-- `node scripts/looklab.mjs lightroom DIR` (in webapp/), then make_presets.py DIR.
return {
  LrSdkVersion = 13.0,
  LrSdkMinimumVersion = 6.0,
  LrToolkitIdentifier = 'com.caduceus.compare-export',
  LrPluginName = 'Caduceus comparison export',
  LrExportMenuItems = {
    { title = 'Caduceus 1: hue target', file = 'Target.lua', enabledWhen = 'photosSelected' },
    { title = 'Caduceus 2: real photos', file = 'Photos.lua', enabledWhen = 'photosSelected' },
    { title = 'Caduceus 3: effects (one photo)', file = 'Effects.lua', enabledWhen = 'photosSelected' },
    { title = 'Caduceus 4: HSL slider steps (sl_target.py)', file = 'Sliders.lua', enabledWhen = 'photosSelected' },
  },
  VERSION = { major = 1, minor = 0, revision = 0 },
}
