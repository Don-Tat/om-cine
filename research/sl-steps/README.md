# Colour tools: the camera's 12 colours and Lightroom

Everything LookLab knows about matching the camera and Lightroom was measured with these. Run them with the workspace's
Python (`. ~/om3-work/env.sh`). Photos and exports stay outside the repository.

| File | What |
|---|---|
| `colour_model.py` | What a camera or Lightroom colour slider does. `export` writes `webapp/src/data/measured_colour.json` |
| `sector_edges.py` | The 12 stock colour areas, checked against the decoded firmware |
| `sl_target.py` | The 12-colour chart. The fine one is `../hue-steps/hue_target.py --fine` |
| `collect_patches.py` | Photos and exports to `data/*.json` (`levels`: the four-saturation chart, `sl_target.py --levels`) |
| `wb_shift.py` | The camera's WB shift and light curve to `data/wb_light.json` |
| `lr_base.py` | Adobe Standard to the camera's JPEG: `webapp/src/data/lr_base.json` |
| `compare.py` | Colour difference between two developments. Also LookLab's film maths against a camera JPEG, and its reading of a preset against Lightroom's export |
| `makernote.py` | The settings in a photo's maker notes. `--wb` gives a RAW another photo's white balance gains |
| `photos.py` | Shared: even blocks of a photo, CIEDE2000 |
| `lr_effects.py` | Lightroom's Clarity, vignette and grain closest to the camera's effects, from the plug-in's effects exports |
| `lr-plugin/compare_export.lrdevplugin` | Lightroom plug-in: exports the comparison JPEGs to `caduceus-lr-test` on the desktop. Line 4 exports every HSL slider at every 20 units, for `data/lightroom.json` |
| `lr-plugin/test_compare_export.py` | Runs that plug-in in a pretend Lightroom (`simulator.lua`). Needs `lupa` |

`webapp/scripts/looklab.mjs` runs LookLab's own code from the command line.

## Check a film again

1. Develop one RAW in the camera with RAW Data Edit: once without a film, once per film. Check with `makernote.py` that
   the settings are as meant. RAW Data Edit came out with Auto WB when 6400 K was asked for: use `--wb` for the RAW that
   goes to Lightroom.
2. `compare.py FILM.JPG NOFILM.JPG --film "Portra 400"`: LookLab's maths against the camera.
3. `node scripts/looklab.mjs lightroom DIR` (in `webapp/`), then `make_presets.py DIR`. Add the plug-in in Lightroom's
   Plug-in Manager and import every `.xmp` of DIR in the Presets panel. Select the RAW, then File > Plug-in Extras >
   Caduceus 1. Films on the camera older than today's: `lightroom DIR RECIPES.json`, with the `om3films.json` of then.
4. `compare.py FILM.JPG target-portra400-profile.jpg`: the whole chain.
