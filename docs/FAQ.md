# Questions and answers

Short answers to what people ask most. Something missing? Ask in
[GitHub issues](https://github.com/androidfanman/caduceus-om3/issues).

## Before you install

### Which cameras does it work on?

Only the **OM SYSTEM OM-3 on firmware 1.1**. To check, open *Setup › Firmware* on the camera. For the Olympus PEN
E-P7 there's a sister project, [Caduceus for the E-P7](https://github.com/cakelesscoder/caduceus-ep7). Other cameras
aren't supported.

Why not other cameras, including the new OM SYSTEM PEN? See [Other cameras](../README.md#other-cameras).

### Is it safe for my camera?

It's experimental, so there's some risk: it can crash or freeze the camera, and you use it at your own risk. Every
change is tested in an emulator of the camera before it goes on a real OM-3, and the camera's own SD card update is
proven for both installing and going back. You can always go back to the camera's own firmware. See
[Safety](../README.md#safety).

### What about my warranty?

It's an unofficial change to the camera's firmware, so it may affect your warranty with OM Digital Solutions. Going
back to the official firmware puts the camera exactly as it came from OM.

### Why do I have to make the update file myself?

OM's licence doesn't allow anyone to share their firmware. This project only publishes its own changes, and the
launcher adds them to your copy of OM's official file. It downloads that file from OM's own server for you.

### Can I go back to the camera's own firmware?

Yes, at any time: see [going back](INSTALL.md#going-back-to-the-cameras-own-firmware). It takes up to about five minutes.

## Films and settings

### Does it change the Monochrome profiles?

No. Caduceus works on COLOR 1–4 and your films, FILM 1–20. The Monochrome profiles keep the camera's own settings.

### Does it work for video?

No, and it isn't planned: Caduceus for OM-3 is for photos (2026-11-25, see the
[roadmap](https://androidfanman.github.io/caduceus-om3/pages/roadmap/)). Video keeps the camera's normal look. From
v0.30.4-alpha split toning, Tone Balance, RGB curves, Glow and the Art Effects stay out of video and S&Q; a film's basic
picture settings can still show. If Caduceus ever breaks video (a crash or a freeze), that's a bug: please report it.

### What does the `*` mean?

Something has changed. After FILM n, something differs from how the film was built. After COLOR n, something differs
from the camera's factory settings. A row with its own `*` is one of the changes. **Hold OK** on the film (or the
COLOR) to put it back.

On white balance, a film's own WB shift is not a change, so it gets no `*`. Only the WB mode in use gets one, and only
while you have changed the shift. On the camera's own picture modes (Natural, Vivid, ...) the WB `*` is the camera's:
see [A WB mode shows a `*` on Natural](#a-wb-mode-shows-a--on-natural).

### Can I use my own presets or LUTs?

Yes, as a starting point, in LookLab. Choose **Open…** and pick (or drop) a `.cube`
LUT, a Lightroom preset (`.xmp` or the older `.lrtemplate`) or a Capture One style (`.costyle`). LookLab finds the camera settings that come
closest, shows your grade and the film side by side, and says how close they are. It's an approximation: the camera
has 12 colour sectors, a tone curve, a WB shift, split toning and (from v0.30) RGB curves and Color Mix, while a LUT
can do much more. A LUT says exactly what each colour becomes. In a Lightroom preset, the HSL sliders, the tone and
RGB curves, grain, vignette and Clarity follow measurements of Lightroom's own exports. The other sliders (white
balance, the tone sliders, Vibrance, split toning) are imitated, so a preset that leans on them comes out rougher. Most film presets keep
their colours in a profile's colour table instead, which LookLab reads like a LUT when the file holds it (a profile's
own `.xmp`); a preset that only names a profile in another file says so. LUTs made for Log
video are flagged, since they're far too strong on a photo. For Capture One styles the Color Editor is left out
(its format isn't published), and Capture One ICC profiles can't be used: they describe a camera's raw colour,
not a look on a finished photo. Your file stays on your computer.

You can also have an AI assistant build a look from a photo you like with [these instructions](PHOTO_TO_LOOK.md).

### Can I share films?

Yes. Send your `FILMS.BIN` (from v0.41; `LOOKS.BIN` before), or use **Share** in LookLab to send a link. Putting it on a
card replaces all the films on that camera, in every mode including the custom modes, whenever it differs from the
camera's films (v0.29 to v0.41-beta6: only a set the camera never had); it keeps the selection and Extras.

From v0.27 a JPEG taken on a FILM carries the film too: whoever has the photo can open it in LookLab
(**Open...**) and get the film. Sites can read it with the [developer kit](../devkit/photo-code/).

### Does grain slow the camera down?

Hardly. From v0.40 the grain is Caduceus's own, and v0.40.2 made it faster, so long bursts with Film Grain keep up.
On Low ISO Processing: Drive Priority, long grain bursts may slow a little sooner.

## Updating

### Will a new version lose my films?

No. From v0.29 your films and changes live in the camera, and an update of Caduceus keeps them. Updating to v0.29
from an older version, keep `LOOKS.BIN`, `EDITS.BIN` and `BUNDLES.BIN` on the card for the first start: the camera copies
them in once. See [updating](INSTALL.md#updating-from-an-earlier-version).

### Do I need to put my films on the card again when I update?

No. The films in the camera stay as they are, with your changes. The launcher asks before it replaces the films on
your card (press Enter to keep yours). Copying by hand, copy `DCOLYMP` and `OM3MOD/CODE.BIN` only. A films file on the
card (`FILMS.BIN`, or the older `LOOKS.BIN` with `CURVES.BIN`) matters only when its films differ from the camera's: then
the camera takes it in at the first half-press and it replaces your films. The same set again changes nothing, so one
left on the card does no harm. To change your films, Save to card from LookLab. You can keep different films on
different cards: swapping cards swaps the films (from v0.41). So keep a films file only on cards whose films you want.

### Can I use any SD card?

From v0.29, yes: your films, your changes and the Extras are in the camera, and the rest is built into the firmware, so
a card with nothing of ours works in full. A card only brings new films in (`OM3MOD/FILMS.BIN`, or `LOOKS.BIN` before
v0.41), and only films that differ from the camera's (up to v0.41-beta6: only films the camera never had). A film's own
ISO (Film ISO) is the exception: it needs `CODE.BIN` and the films file on the card. From v0.29.1 the films also load with no card in the camera. A Reset in the camera's menu or an OM firmware update probably clears the films from the camera:
keep a copy of your films (LookLab's Save backup, or the card's `FILMS.BIN`) to bring them back.

### I'm coming from v0.16–v0.18.

Your films were in `PROFILES.BIN`: rename it to `LOOKS.BIN`.

### Do custom modes (C1–C5) keep my films?

Yes, with one thing to know: all modes share **one set of 20 films** (the films from your films file), and each
custom mode keeps **its own settings for them**.

- **What a custom mode keeps (from v0.29.5):** when you Assign it (Shooting menu 1 › Custom Mode › Cn › Assign › Set),
  it keeps which films its COLORs are on, every change you made to those films, and the camera's picture settings.
  Turning to it brings all of that back, and nothing you do in another mode (an edit, a film reset, a film pick)
  changes it. P / A / S / M share one copy of their own. Assign your custom modes once after updating to v0.29.5.
- **Changes made inside a custom mode** follow its Save Settings: Reset (the default) forgets them when you leave the
  mode or switch off, Hold keeps them. Assign › Reset puts a custom mode back to the films as built.
- **What is shared:** the 20 films themselves. A new set of films replaces them in every mode, custom modes included.
  Each mode stays on the same film numbers, picture mode and Save Settings; a film the new set changed comes in as
  built, and your changes to the films that stayed the same are kept.

So to give custom modes different films, put them all in one set of 20 (LookLab) and assign each custom mode the ones
it uses.

### Do I still need to half-press after switching on?

No, from v0.30. Your films and changes load from the camera's own memory as it starts, in every mode, so the right film
is there straight away ([#56](https://github.com/androidfanman/caduceus-om3/pull/56), by crombach). New card files (a
`FILMS.BIN`, or `LOOKS.BIN` and `CURVES.BIN`) are still read at the first half-press. v0.27.1 to v0.29.5 loaded everything at the first
half-press, because an earlier automatic load could rarely freeze the camera at start-up; v0.30's load reads only the
camera's memory, not the card.

## Problems

### There are no films in the Picture Mode list.

Half-press the shutter once. The camera reads new card files then. (With no card in the camera, v0.29 never
loaded them: update to v0.29.1.) The first time with v0.29 (or after a
Reset in the camera's menu), check that the films are on the card: `OM3MOD/FILMS.BIN` from v0.41, `LOOKS.BIN` before (step 3 of the
[install guide](INSTALL.md#step-3-copy-the-files-to-the-sd-card)); if not, make the version again and copy its `OM3MOD`,
or save your films again from LookLab. Then check the update
really went on: v0.27 adds rows called CRT, ART, COLOR and MONO to the camera's Button Function menu. If they aren't
there, flash again (install step 4). Still no films? Send us a [debug log](https://github.com/androidfanman/caduceus-om3/tree/main/debug-log).

### A setting changes on the camera but the photo doesn't.

Before v0.29: the card's `GUIDES.BIN` must come from the same version as the firmware; copy it again from the
`SD card files` folder the launcher made. From v0.29 it's built into the firmware: send a [debug log](https://github.com/androidfanman/caduceus-om3/tree/main/debug-log).

### A WB mode shows a `*` on Natural.

The camera has a WB compensation of its own stored for that mode. It may be one you set. It may also be left over from
v0.40.1 to v0.40.3-beta3, which wrote a film's shift into the camera's setting. Later versions don't write there, and
don't clear it. To remove it, turn to Natural, open White Balance in the super control panel, pick each WB mode with a
`*`, and set its WB compensation to 0, 0. You only need to do this once.

### The camera froze or switched off after a photo.

Take the battery out for a few seconds. Check that you made the latest version
(`VERSION.txt` in `Keep on your computer` says which one you made). If it happens again, turn Film Grain off on that film and
[tell us](https://github.com/androidfanman/caduceus-om3/issues), with your `OM3MOD` files if you can. Reports being
looked into are listed under Bugs on the [roadmap](https://androidfanman.github.io/caduceus-om3/pages/roadmap/).

### My changes were lost.

From v0.29 they're kept in the camera: it saves when you go back to shooting from a menu or Picture Mode and when you
switch off, so pulling the battery right after a change can lose that change. Before v0.29 they were saved on the card
at the next half-press (a locked or full card can't be written).

### Can I send a log with a bug report?

Yes, from v0.27. Download [`DEBUG.TXT`](https://github.com/androidfanman/caduceus-om3/releases/latest/download/DEBUG.TXT) (also under *Assets* on the
[latest release](https://github.com/androidfanman/caduceus-om3/releases/latest)), put it in the card's `OM3MOD` folder, switch the camera on and use it until the problem happens. The
camera writes `OM3MOD/CADLOG.TXT`: attach it to your report. Then delete `DEBUG.TXT` from the card.

### Something else is wrong.

See [if something goes wrong](INSTALL.md#if-something-goes-wrong) in the install guide, or
[ask in GitHub issues](https://github.com/androidfanman/caduceus-om3/issues).
