# OM-3 1.1 camera test packages

These are two separate test builds for the OM SYSTEM OM-3 running the
1.1 firmware family. Test one package at a time. They share the same
Caduceus baseline and matching card code. Camera startup, capture and
playback still need a physical test.

## Files to copy

Copy the listed paths from the chosen package to the same paths on a
test card. Keep `main.bin` and `SHA256SUMS` on the computer. Keep the
camera's saved `LOOKS.BIN`, `EDITS.BIN` and `BUNDLES.BIN`.

| Package | File | SHA-256 |
| --- | --- | --- |
| A | `DCOLYMP/E1479999.BIN` | `53ee10d39c9227f7ce9b69e04fc733391c383be731620fa8829b6cc05206219f` |
| B | `DCOLYMP/E1479999.BIN` | `2526b891cc7f37292742842a99d5b1b546993ad5fd40d4a93169610ab5966fa6` |
| A and B | `OM3MOD/GUIDES.BIN` | `a8d6f850fe059ea2509df73ffa4c0f413215ae7a4a8fd1afe17d9edd6247fd4b` |
| A and B | `OM3MOD/CODE.BIN` | `b356aa04a0ba2f441b0f711b67d3458d82f1c89f774e2c8b7c5239d644ca360e` |
| B | `OM3MOD/DEBUG.TXT` | `eb79777bd2c5d3807f28bdad4e51e6f07ac4688931f3dffb24e8496c771888ee` |

Use the [Caduceus SD update instructions](https://github.com/Don-Tat/om-cine/blob/experiment/movie-reference/docs/INSTALL.md#step-4-update-the-camera)
when you choose to install a test build. Use a fully charged battery and
wait for the completion blink before switching off. After updating,
remove the update file from the test card before the next startup.

### A. H.265 Picture Mode

1. Check startup, live view and a normal still photo.
2. In Movie mode, select H.265. Check that Picture Mode offers Same as
   Camera, OM-Log400 and HLG.
3. Select Same as Camera and choose Natural or Muted. Record 10 seconds
   in UHD. Stop with REC and play the clip back on the camera.
4. Open the original clip on the computer and check that it is HEVC Main
   10 and plays through. Repeat a short take in H.264 as a control.

There are 124 changed bytes in the decoded main image. One byte keeps
the Same as Camera range available, eight change the dial branch, and
115 install its guard in a 120-byte span. The manifest and the firmware
hash from the December 29 package note matched the fresh rebuild.

### B. Sensor logging

1. Check startup, live view and still capture. Use the standard movie
   settings and keep one codec and one nominal frame rate for the UHD
   and C4K comparison where the menu permits.
2. Capture in this order. Record the exact displayed size and frame rate
   beside each clip's filename.

   | Order | Capture |
   | ---: | --- |
   | 1 | Photo mode, full-size 4:3 RAW+JPEG still |
   | 2 | UHD 3840×2160, one short recording |
   | 3 | C4K 4096×2160, one short recording |
   | 4 | High-frame-rate movie, one short recording at the rate offered by the camera |

3. After the still, release the shutter. After each movie, stop REC,
   switch to Photo, half-press and release the shutter. Wait for the
   card activity to finish. Save a copy of `OM3MOD/CADLOG.TXT` for each
   numbered capture. If you shut down between captures to copy the log,
   the next power-on starts a new ring.
4. `S` lines at the end of the log show sequence, mode, rate, primary
   flag and profile in hexadecimal. The log retains up to 16 lookups.
   A capture can generate several entries as the camera changes modes.
   Save the log even if a capture generates no `S` lines. The still
   route's use of this lookup is unverified on camera.

Package B changes 665 decoded bytes. It records values after the
stock profile store and writes them through the background CADLOG
task on the usual photo shutter release. The lookups, ring wrap and
photo-release export passed in the emulator. The movie lookup inputs
were supplied to the stock routine during emulated REC. Physical
sensor capture, actual mode IDs and active height remain unverified.

## Restore original OM-3 firmware

With the camera still on the test build, set any Caduceus-only Image
Aspect in use, including in custom modes, back to 4:3. Use the verified
file from `Restore-OM3-1.1/DCOLYMP/E1479999.BIN` in the local delivery
folder. Its SHA-256 is
`8c133084414533159f587bf46bfb4152714c4074312a47c8d8503e33d605696d`.

Replace the card's update file with this restore file and follow the
same SD update steps. After the completion blink and shutdown, remove
the update file from the card, restart and check that the camera shows
stock firmware 1.1. See the [Caduceus restore instructions](https://github.com/Don-Tat/om-cine/blob/experiment/movie-reference/docs/INSTALL.md#going-back-to-the-cameras-own-firmware).
