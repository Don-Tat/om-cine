# Caduceus for OM-3 v0.41.1, SD card release

**The same Caduceus v0.41.1, with only a small loader flashed.** Everything else lives on the SD card and is read at
each switch-on. Camera-tested (2026-12-12). For the usual flashed build, see the v0.41.1 release.

**Re-issued 2026-12-12.** The first files of this release could restart the camera over and over when the shutter
button was half-pressed right at switch-on (taking the card out ended it). Fixed: Caduceus now goes in earlier and in
a fraction of a millisecond, and waits if the shutter button is held. If you made the SD card files before this, make
them again, copy them, and flash the loader once more (hold OK at switch-on).

**How it works:** the official OM-3 1.1 firmware gets one small hook (764 bytes) at the end of start-up. About a
second after switch-on it reads `OM3MOD/CORE.BIN` from the card, checks it, and puts Caduceus v0.41.1
(`CADUCEUS.BIN`) into the camera's memory. The method is OMKit's ([necrostaz/omkit](https://github.com/necrostaz/omkit),
for the OM-5 Mark II); our code is our own. Thanks to OMKit.

**Speed for safety**
- **Slower start:** Caduceus is ready about a second and a half after switch-on, so films and our settings come in
  at your first half-press. If you hold the shutter button while switching on, it goes in when you let go. Anything
  v0.41.1 does in the first moment after switch-on happens at the first half-press or lever flip instead.
- **Safer:** the camera's firmware is the official one plus the small loader. Without the card the camera runs
  exactly as stock. Updating is mostly copying card files.
- **Needs its card:** leave `CORE.BIN`, `CADUCEUS.BIN`, `SDFULL.BIN` and `CODE.BIN` in `OM3MOD`. A card without them
  gives a stock camera until the next switch-on.

**What's in it:** everything in v0.41.1, including the Fn lever per custom mode
([#144](https://github.com/androidfanman/caduceus-om3/issues/144)). Not in the SD card build: the white frame pictures
of the camera's own Frame Art Effect (an old leftover).

**Make it and copy it:** download this release's install zip and run the launcher (or
`python3 firmware/patch.py --release v0.41.1-sd`). Copy `DCOLYMP` and `OM3MOD` to the top of the card, hold OK while
switching on once to flash the loader, then delete `DCOLYMP/E1479999.BIN` from the card (so the camera isn't updated
again by accident). Your own `FILMS.BIN` can stay: the launcher asks before replacing it.

The card code keeps a small log, `OM3MOD/SDLOAD.TXT`, only while `OM3MOD/DEBUG.TXT` is on the card.

Going back: flash the camera's own firmware (the launcher keeps it in `Keep on your computer/restore`), or the usual
v0.41.1 flashed build. Or just take the card out.

If something looks wrong, please open an issue with a [debug log](../../debug-log/README.md).
