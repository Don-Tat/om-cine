# Using LookLab

The **[Caduceus LookLab](https://androidfanman.github.io/caduceus-om3/looklab/)** is a web page where you make and change
your films (FILM 1–20 on the camera) on your computer, with a preview. Your work stays in your browser: nothing is
uploaded.

## Making and changing films

1. **My films, on the left, starts with FILM 1–20**, in the same order as on the camera. Click a film to edit it. Drag
   a film to another place, or use ↑ ↓; × empties a place (empty places are left out of the camera's list and the
   films after them move up a number). Right-click a film (or Ctrl / ⌘ C and V) to **Copy** it and **Paste** it into
   another place or another list.
   **More films:** a list can hold as many films as you like. Films 21 and up are under **More films (not on the
   camera)**: try them on your photos, change and share them, but only FILM 1–20 go to the card. Drag one up into
   FILM 1–20, or pick it and press **Put on camera…**: the film it replaces moves down.
2. **Start from the 20 film sims.** The first time you open it, the list holds the [20 film sims](../README.md#the-20-film-sims). Already used it
   before? **New › Reset looks to standard** puts the 20 back (Undo brings your old list back).
3. **The Library** (the sidebar's Library tab, or **Film sims** at the top) holds all 67 film looks and your saved
   film sims: **The 20** first, in FILM order, then the other slide and negative films, Fujifilm-style simulations,
   instant films and cinema print stocks, A to Z, with Kodak and Fujifilm apart. Search, or pick a group; sections
   fold open and closed. Click a film to see it on your photo; **+** (or a double-click, or dragging it onto a
   number) puts it in an empty place. When all 20 are used it asks: add it after FILM 20, or replace one.
4. **Edit** a film, laid out like the camera's Picture Mode screen: the color wheel with Hue / Saturation / Luminance
   pages (drag a color on the wheel or use the slider), the Split toning panel (Shadows / Balance / Highlights), the
   Highlight & Shadow curve with Blacks and Whites as its ends (drag its handles), the WB grid (click or drag) and the rows below. In short: Hue,
   Lightness and Saturation for each of the 12 colours; split toning (Shadows / Highlights, 0–10) and its Tone Balance;
   the tone (Highlights, Shadows, Midtones, Blacks, Whites to ±7); the camera's Contrast and Shading; the WB shift (A-B /
   G-M) and the film's WB mode (Auto, Sunny, … Custom WB with its Kelvin); and the Extras (Noise Filter, lens vignette
   correction, Grain, Sharp, Glow ↔ Clarity, Halation). The preview on the test photos (or your own: drag
   the line on the photo to compare before and after) shows grain, glow and clarity; Noise Filter and the lens
   correction are not previewed. Art Effects are not used from v0.25. **Split toning** and **Tone Balance** show in the
   preview too; the **WB mode** as if the photo was taken in daylight; **Halation** around bright lights in night
   photos (as on the camera, it fades out in bright daylight photos). The sections fold (**Fold all**, **Open all**,
   **One at a time**). **Reset look** puts the film back as it came (a film sim, or the saved film sim you added it
   from); **Reset all** sets every setting to 0.
5. **Export & share › Save to card…** (Chrome or Edge on a computer) writes your films straight onto the card. With
   **Firmware on the camera: v0.41 or later (one FILMS.BIN)** that is one file, `OM3MOD/FILMS.BIN`: the films, their
   names, curves and Color Mix, Film Grain, Grain Size, Halation Radius, Channel Swap and each film's ISO. The separate
   `LOOKS.BIN`, `NAMES.BIN`, `CURVES.BIN` and `FILMISO.BIN` are taken off the card. **Card folder (.zip)** downloads the
   same. For older firmware pick its version: it gets the separate files, and the settings it can't read are left out.
   The camera takes a set of films when it differs from its own (up to v0.41-beta6: only if it never had it). A
   window then lists the films saved, by number. New visitors start with "v0.41 or later" (from 2026-12-12).
6. On the camera: switch on and half-press the shutter once (that loads your films): they are FILM 1–20 in Picture Mode. A film you changed in the
   LookLab starts as built on the camera; the others keep the changes you made on the camera.

## A film from your own LUT or Lightroom preset

1. Choose **Open…** at the top and pick (or drop) a `.cube` file (a 3D or 1D LUT for normal pictures) or a
   Lightroom preset (`.xmp`, or `.lrtemplate` from older Lightroom).
2. LookLab tries the camera's own settings on a set of test colours (greys, skin, sky, foliage and every
   hue) and keeps the ones that come closest: the 12 colours' saturation, hue and brightness, Contrast, Highlights /
   Shadows / Midtones, Blacks / Whites, the WB shift, split toning and Tone Balance.
3. It shows your grade and the film side by side on the preview photo, with a **Close / Fair / Rough match** and a
   colour difference (lower is closer).
4. From a Lightroom preset, Grain, Vignette and Clarity become Film Grain, Shading and Clarity / Glow; settings with no
   camera match (such as Dehaze or Texture) are listed as left out. Most film presets keep their colours in a
   profile's colour table, not in the sliders: LookLab reads that table when the file holds it (a profile's own
   `.xmp`, or a preset with its profile inside). A preset that only names a profile kept in another file says so:
   open the profile's `.xmp` instead (some sellers keep those in a separate "profiles" folder).
5. Name the film and choose **Add as a film**. It's a normal film from then on: change it as you like.

Good to know: the result is an approximation. Warm, faded, soft-contrast and teal-and-orange grades usually carry over
well; grades that move one shade of a colour differently from its neighbours don't. LUTs made for Log video (V-Log,
S-Log, Log to Rec.709) expect flat footage and are flagged. Your file stays in your browser.

## More

- **The photo:** your own photos (up to 20, raw `.ORF` and DNG too) and the samples are in the strip under it.
  **Compare** shows another film (from your list, your saved films or the Library) on the left of the line, the film
  you edit on the right, with both films' settings side by side under the photos (only the ones that differ, or
  all; **Hide** puts them away). **Exposure** shows the photo as if shot up to 3 stops over or under: preview only, never in
  the film or on the card. A raw photo's white balance is at the top of the right sidebar.
- **Lists** keep whole sets of films under a name, like playlists: **New list…** starts an empty one, **Save as…**
  stores the current set, the **List** menu switches between them, **Rename** / **Delete** manage them. Lists stay
  in this browser; export one to put it on the card.
- **Backup › Save backup** keeps everything LookLab holds in this browser (lists, saved film sims, settings, your
  photos) in one file; **Import backup…** brings it back, here or in another browser.
- **Open…** (one window for files and links) a `FILMS.BIN` or `LOOKS.BIN` to edit those films, then save them back. Before v0.29 the card's `OM3MOD/LOOKS.BIN` held the
  camera's films; from v0.29 the camera keeps its films and your on-camera changes in its own memory and writes nothing
  to the card, so work from your saved list here.
- **Export & share › Share** / a film's **Share** make a link to all your films or to one; paste a link into
  **Open…** to open it. Both also show the **recipe code** (`Caduceus FILM 5 CineStill 800T om3.1.…`), the same short
  code the camera writes into each photo: copy it to post a film anywhere; **Open…** (pasting it, or opening a photo)
  turns it back into the film.
- **From the built-in library** (on an empty place) adds one of the starter looks from Caduceus for the E-P7, converted
  for the OM-3. E-P7 files, packs and look codes are no longer opened (the E-P7 side of the tool was removed
  2026-11-09: use cakelesscoder's own tool for the E-P7).

## Good to know

The preview is an approximation of the camera, good for direction and strength: judge the final look in live view. On a Mac, Safari's **File › Add to Dock** makes
LookLab an app.
