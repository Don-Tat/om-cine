---
date: 2026-12-20
status: camera-tested
areas: [crop, start-up, video]
branch: feature/sd-crop-start
issues: [204]
---

## SD card build scs1 on the camera: the crops right at switch-on, video still black

Build scs1 (feda9371; [first frame](2026-12-20-sd-card-build-the-crop-at-the-first-frame.md)), flashed by the owner.

**Camera-tested (owner, 2026-12-20):** "the photo and crop modes work well, but video is still broken. still black
screen and still unable to record and save video".
- The crops at switch-on work with the start-up kit and no hold (the owner's steps: XPan at the rear screen and the
  viewfinder, an XPan photo, 21:9). From the card: 5184 x 1920 (XPan) and 5184 x 2224 (21:9) photos; the debug log's
  crop line: "start-up check 3 at Image Aspect 6, set again 1", Image Aspect now 7, photos tagged 1.
- The load (SDLOAD.TXT, four starts on scs1): the hook at 509-682 ms, Caduceus in at 1290, 1730, 1306 and 2062 ms
  (the last: CORE.BIN at its second try, 1883 ms). Locked 1.6-2.6 ms.
- **Video:** black screen in video, and a recording does not save, as on sdw2 / sdw3.

**What this changes (analysis):** scs1 has no hold, so the hold (sdw1-sdw3) is not shown to be what breaks video; the
[hold note](2026-12-20-sd-build-hold-breaks-video.md) on `feature/sd-load-wait` drew that from a start with no card
code, which shares the same other conditions. What every build with black video had (sdw2, sdw3, sdw3 without
CORE.BIN, scs1): the crop draft's loader image and **a crop saved as itself** (Image Aspect 6 in the store). Up to
v0.42-beta a crop was saved as its base (16:9), and the SD build sl2 recorded video on the camera then. Video with a
crop saved as itself has no camera result on any build, flashed or SD card (cb12 SD's video step was optional;
`crop-saved-crop-through-video` passes in om-emu, which shows no picture).

**Not known:** whether video works on scs1 with a stock ratio (4:3 / 16:9) saved (the next check, no flash needed);
whether the flashed crop draft (cb13) has the same black video with XPan saved; which stock code takes Image Aspect 6
in video.

**Video with 4:3 saved (camera-tested, owner, 2026-12-20, scs1): "Still black".** The debug log of that power-on:
Image Aspect 1, the crop check "1 no crop". So a crop saved as itself is not the cause either. (The start without
CORE.BIN on sdw3 was also at 4:3: the loader's `sl_crx` sets 4:3 when no card code comes.)

**Where it stands (analysis):** the last camera result with video working is 2026-12-16 (a 4K movie on a flashed
build of main). Since then no build on the camera has a video result until sdw2. What the black-video builds share:
the SD card loader of the crop draft with the crops' five table rows flashed (stock zeros there; v0.42-beta writes
the same rows after its load), the crop draft's card code (nine hooks more than v0.42-beta; not in the start without
CORE.BIN), the camera's own saved state, and the card. Next check, no flash: scs1 with the card out, then video. A
picture: the card code. Black: the flashed image or the camera's state, then the official firmware as the check.

**Video with the card out (camera-tested, owner, 2026-12-20, scs1 flashed): "Still black".** No card code runs then
(no CORE.BIN to load; `sl_crx` does nothing at 4:3), so the crop draft's card code and the card itself are not the
cause. Left: the flashed loader image, or the camera's own state.
- The flashed image against the stock (analysis): the loader's hook and task (as v0.42-beta's SD build, plus `sl_crx`),
  the crops' five table rows (stock zeros; the same rows the flashed builds have had since v0.40), and scs1's start-up
  kit (ids 6 / 7 only; not in sdw3, which was black too). Nothing there is new to video that a released build lacks.
- The loader keeps nothing in the camera's saved settings (its breadcrumbs are RAM at 0xa103ef00).
- Next check: the official firmware 1.1 flashed, then video. Black there too: the camera's saved state (or the
  camera), not our builds. A picture: the flashed loader image.

**The official firmware, then a reset (camera-tested, owner, 2026-12-20):** the official firmware 1.1 flashed:
"still black video". Then, still on 1.1: "I got video back by reseting the whole camera". **So the black video was the
camera's own saved state, not code that was running:** not the hold, not a saved crop, not the card code, not the
flashed loader image.
- Which saved value it was, and what wrote it, is not known: the reset cleared it before it was read. First seen on
  sdw2 (2026-12-19), the first video try on the camera since 2026-12-16; that session ended with a movie stuck at
  "saving" and a battery pull.
- om-emu (analysis, this build): Image Aspect has two copies in the saved store and no third one for video; after
  XPan, a video session and back, the store differs from the 16:9 run only in those two bytes and two check bytes.
- To find the trigger: after the reset, flash again and try video at each step (before a crop is set, with XPan set,
  after a power cycle), reading the log the first time it goes black.

**scs1 again after the reset (camera-tested, owner, 2026-12-20): "video worked".** One power-on (Caduceus in at
1234 ms), started at 4:3 ("start-up check 1 at Image Aspect 1"): a 4K movie at 4:3 (9.0 s), an XPan photo
(5184 x 1920), a movie with XPan set (6.5 s), a 21:9 photo (5184 x 2224), a movie with 21:9 set (5.5 s). All three
movies saved and are 3840 x 2160. So scs1's running code does not break video, with or without a crop set.
- The camera's reset did not clear our blocks: "films block in camera memory at power-on: valid", 7 films with
  changes, the custom modes' films as before.
- Not done yet: a switch-off and switch-on with a crop saved, then video (every black-video session on 2026-12-19/20
  had started with XPan saved).

**A start with a crop saved, then video (camera-tested, owner, 2026-12-20): "video still works. xpan and 21:9 are
still saved".** The card's log: a second start with 21:9 saved ("start-up check 3 at Image Aspect 7, set again 1";
CORE.BIN at its second try, 2617 ms; Caduceus in at 2798 ms), "no restart seen", Image Aspect then 6. No movie was
recorded in that power-on (the owner's word for the picture), and a start with the switch already on video is not in
the log.
- **So after the reset the black video did not come back** in any case tried on scs1: 4:3, XPan set, 21:9 set, and a
  start with a crop saved. What put the camera's saved state wrong on 2026-12-19 stays not known.
- The load's time varies a lot (Caduceus in at 1.2 to 2.8 s over today's starts; CORE.BIN sometimes only at the
  second try). With the start-up kit the picture no longer depends on it.
