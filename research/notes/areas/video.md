---
area: video
through: 2026-12-31
---

# Video and Stills & Quick (S&Q)

Our looks and films apply to photos only. Video and S&Q stay stock: no films put back, no split toning, no curves, no Glow. This holds from v0.30.4 on (the two fixes below were camera-tested on branch builds, then released) and is unchanged in the newest release, v0.41-beta9 (b9.1). A movie started from the photo switch position is also stock, for a reason not known.

## Now

- [Open-gate recorder sizing](../2026-12-29-open-gate-recorder-sizing.md), emulator. Both 4:3 sizes reach the [native frame worker's processing call](../2026-12-30-open-gate-frame-worker-handoff.md) via a modeled queue transfer. The [full-ring experiment](../2026-12-29-open-gate-full-ring-cleanup.md) rejects an occupied slot and exercises native error cleanup.

- [Open-gate development context](../2026-12-30-open-gate-development-context.md), emulator. Both 4:3 sizes pass the stock software preparation path for both codecs. The 5184×3888 AVC trial now allocates for the converter's rounded 5,376-sample pitch. The isolated context uses backend selector zero.

- [Alternate development workspace](../2026-12-30-open-gate-route-two-workspace.md), emulator. The alternate route reaches the clock register for all six inputs. Both 4:3 sizes produce two buffer commands spanning 191,360 bytes against a 177,152-byte allocation request.

- [Native workspace pool](../2026-12-30-open-gate-workspace-pool.md), emulator. The 4:3 command span comes from two format-specific regions. The test expands the workspace request to fit and verifies disjoint native allocations and reuse while all recorder slots have workspaces held.

- [Imaging register transfer](../2026-12-30-open-gate-imaging-register-transfer.md), emulator. UHD and both resized 4:3 layouts write the auxiliary configuration and start register with both codecs. The first region differs between UHD and 4:3, and the 4:3 writes match across the two sizes. Device completion and pixel output remain open.

- [Auxiliary imaging completion](../2026-12-30-open-gate-auxiliary-imaging-completion.md), emulator. A modeled done bit exercises the stock interrupt handler and releases the worker's wait via its own event. Both codecs and all three test sizes reach the first pending write to a second imaging device. The UHD AVC control without a done bit reports an internal failure and releases its workspace.

- [Full-frame movie registers](../2026-12-30-open-gate-full-frame-registers.md), emulator. The second device receives the full dimensions, allocated processing and recorder buffer addresses and expected byte pitch for UHD and both 4:3 sizes. The firmware writes the start bit and reaches a second wait. The passive register file produces no image samples.

- [Movie completion handoff](../2026-12-30-open-gate-movie-completion-handoff.md), emulator. A modeled completion runs the stock interrupt and the recorder consumes the resulting descriptor for all six cases. The isolated recording branch for full-size HEVC requests 739,264 bytes from pool 41 and receives an allocation failure.

- [Recorder output pool](../2026-12-31-open-gate-recorder-output-pool.md), emulator. The startup fragment for pool 41 lets the same full-size HEVC replay reserve both output buffers. The image-post task handles the messages and returns both buffers to the native allocator after a separate working-buffer failure.

- [Video submission layout](../2026-12-31-open-gate-video-submission-layout.md), emulator. For both codecs the stock video packet still uses UHD plane offsets with taller 4:3 buffers. Changing the submissions' pitch and offsets in a private emulator image matches both candidate buffer layouts at the mailbox boundary.

- [Video mailbox receiver](../2026-12-31-open-gate-video-mailbox-receiver.md), emulator. The native receiver queues the 3840×2880 input on both codecs, including with stock UHD encoder setup. It copies both plane addresses and pitch. The separate setup supplies dimensions and output sizes. The cam_seq_movie.c dispatcher is a static lead for sensor mode selection.

- [Movie sensor mode profiles](../2026-12-31-trace-movie-sensor-mode-profiles.md), emulator. Kind 1 carries the requested mode and rate in a separate 64-byte record. The primary configuration's +44 flag changes mode 17 at rate 30 from profile 104 to 106. Profile 106's timing row contains 3912. Actual active height and stock REC mode selection remain unverified.

- [Movie sensor device configurations](../2026-12-31-dump-movie-sensor-device-configurations.md), emulator and static analysis. Both device builders copied and overlaid stock templates for profiles 103, 104, 106, 108 and 111. Their word at +0 encodes the mode and profile in these cases. The primary EXP writer can use an optional overlay to set +44 for mode 17. The AVC and HEVC UHD controls sent recorder start command 16 without reaching the observed sensor builders. Neither the normal UHD profile nor an active-height field has been identified.

- [Sensor profile logging probe](../2026-12-31-package-sensor-profile-logging-probe.md), emulator. The separate Package B build preserves the baseline lookup and adds a RAM-only ring. CADLOG exported the 16 newest lookups after a simulated Movie-to-Photo switch and shutter release. Physical still, UHD, C4K and high-frame-rate profiles remain open. Package A independently reproduces the earlier H.265 test hash.

- [Open-gate processing pool bounds](../2026-12-29-open-gate-processing-pool-bounds.md), emulator. The stock processing pool shares its tail with pool 7. One- and two-byte-per-sample estimates leave room for two and one disjoint slots respectively. Actual packing and sensor delivery remain open.

- [Original movie capture cadence](../2026-12-29-original-movie-capture-cadence.md), emulator and originals. Five supplied MOVs carry a nominal 50 fps capture override with 23.976 fps delivery. This lets the OM-Log400 detail comparison hold the nominal capture cadence constant within each group.

- [Movie Sharpness controls](../2026-12-29-movie-sharpness-path.md), emulator and original footage. Sharp Off and +2 reached the film slot, and the observed REC request stayed identical within each codec. The [stock development replay](../2026-12-29-movie-development-gates-and-gain.md) separates the entry gate from request-class gain selection. Six OM-Log400 originals show narrower 8-bit rail edges and generally lower texture contrast.

- [Movie writes at the same Creative Dial position](../2026-12-29-movie-dial-same-position.md), emulator. The compiled guard stopped Muted H.265 and film takes with both codecs while preserving distinct ART and COLOR assignments.

- [Standard movie dial equality](../2026-12-29-standard-movie-dial-equality.md), emulator. The stock equality rule for family 898 prevents Muted H.265 and Natural H.264 from restarting REC. The compiled trial preserves mapped film selection. Film recording requires a separate stop condition.

- [HEVC through the Movie menu](../2026-12-28-hevc-standard-via-movie-menu.md), emulator. A one-byte range-table change keeps Same as Camera available alongside OM-Log400 and HLG. A [local test package](../2026-12-29-movie-standard-test-package.md) pairs the range change with the compiled Movie stop guard.

- [Movie job frame descriptors](../2026-12-28-movie-job-frame-descriptors.md), emulator. The job codec selects the stock buffer variant. Native secondary-output selection rejects 5184×3888 on the first call and reuses a fallback on repeat.

- [Movie start queue replay](../2026-12-28-movie-start-queue-replay.md), emulator. Actual REC-start packets passed through the isolated stock movie wrappers. The recorder uses a separate buffer ring and writes fixed 1080- or 2160-line frame descriptors.

- [Movie color records](../2026-12-28-movie-color-records.md), emulator. Portra and Ektar produced distinct native color records in isolated booted calls with both codecs. Portra retained the records through two minute runs and clean standby.

- [Movie luminance replay](../2026-12-28-movie-native-luminance.md), emulator. The stock Natural and Muted luminance tables differ. The replay retains each table over 1,440 requests and applies it to private silent previews.

- [Movie encoder size](../2026-12-28-movie-encoder-size.md), emulator. The stock setup maps movie selector 8 to 3840×2160 encode parameters on both codecs. Encoder-side acceptance of enlarged frames remains unverified.

- [Movie output buffer](../2026-12-28-movie-output-buffer.md), emulator. ID 1 returns 40197 in downstream size selection on both codecs. The four-slot movie pool refuses a fifth request and reuses a released slot.

- [Movie pools](../2026-12-27-movie-pools.md), emulator. Native allocation and mode assignment run through the builder. Mode 3 HEVC passed 1440 isolated stock requests. Full-height ID 1 does not increase slot spacing.

- [Movie admission](../2026-12-27-movie-admission.md), emulator. Booted admission enabled. Native preparation and descriptor copy distinguish full-height ID 1 from four widescreen IDs.

- [Full-height request](../2026-12-27-movie-height.md), emulator. ID 1 held 3912 lines in isolated AVC and HEVC requests but was absent from the selector sweep. No sensor validation.

- [Movie cadence](../2026-12-27-movie-cadence.md), emulator. AVC geometry stayed unchanged after late overrides. Three 1,440-request tests passed with ID selection from the first request.

- [Movie dispatch](../2026-12-27-movie-dispatch.md), emulator. Event 1 reads the primary request tail. Registered in both boots, no activity observed.

- [Movie control globals](../2026-12-27-movie-control-globals.md), emulator. Zero is valid for the flag predicate. Both boots held zero and the pair 100/100.

- [Movie rate controls](../2026-12-27-movie-rate-controls.md), emulator. Codes 10 and 11 preserve the rate before format selection. The recording code remains unknown.

- [Codec-dependent format selection](../2026-12-27-movie-codec-geometry.md) produced larger geometry requests for HEVC at low synthetic inputs. AVC accepted the larger IDs in isolated replay only.

- [Full format caller](../2026-12-27-movie-format-caller.md) passed the range decision internally in isolated tests. No booted REC hits.

- [Format request replay](../2026-12-27-movie-format-flag.md) connects the codec-dependent predicate to request +58. IDs 11 and 12 here are format selectors.

- [Range record replay](../2026-12-27-movie-range-records.md) found a stock decision that differs for Cinema between AVC and HEVC. Pixel effect unknown.

- [Range setup](../2026-12-27-movie-range-writer.md) matched the recorder converter on 512 inputs and wrote the expected job byte in isolated replay.

- [Range changes](../2026-12-27-movie-range-key.md) moved recorder headers while the dial converter stayed independent. The range-sensitive builder ran only in isolation.

- [Gamma selection](../2026-12-27-movie-gamma-selector.md) matched AVC key 2 and grouped HEVC keys 3 and 11 before REC. The stock RGB stage ran separately in the emulator.

- [Stock matrix order](../2026-12-27-movie-matrix-order.md) changed both tested mixes. Isolated emulator calls only.

- [Stock geometry scales](../2026-12-27-movie-geometry-scale.md) depend on descriptor kind and width. The fallback can select a 4:3 row without proving a sensor mode.

- [One-minute grouped HEVC replay](../2026-12-27-movie-group-minute.md) retained COLOR through standby and matched the earlier host output byte for byte (emulator only).

[Grouped movie selection](../2026-12-25-movie-group-selection-and-look-names.md) retained HEVC with standard and COLOR selections without a range table edit in the emulator.

[Original MOV tags](../2026-12-25-movie-recorder-fields-in-original-tags.md) confirm a metadata destination for the recorder block. Mode codes vary across the original footage.

[Recorder fields](../2026-12-25-movie-recorder-fields-and-rate-input.md) tracks picture mode, codec and filter through a separate 472-byte block and compares isolated and booted rate requests.

[Movie header](../2026-12-25-movie-mode-and-codec-header.md) carries standard mode and codec independently in isolated calls. The movie receiver reached state 1. No encoded image validation yet.

[Movie selector replay](../2026-12-25-movie-selector-replay-after-packet-copy.md) found identical selector arguments in paired filter trials.

[Movie packet test](../2026-12-25-movie-filter-packet-second-task.md) follows the Noise Filter into MVR_MOVIE using synthetic recorder states. Pixel effects remain unknown.

Movie Noise Filter reaches command 16 on queue 0x2001 under both codec settings in the emulator. The emulator supplies the reply. The stock decoder was tested separately. [Movie command experiment](../2026-12-25-movie-command-reply-and-decoder.md) [Trace](../2026-12-25-movie-noise-filter-command-trace.md)

- In video and S&Q, nothing puts films back at the first half-press. Fixed in VF1 and VF2 (camera-tested, [video freeze](../2026-11-15-video-freeze-at-the-first-half-press-in-video.md)).
- `rc_go` does no film work while `ss_photo` is 0. A dial turn or Recall made in video is done at the next photo look (emulator, [video freeze](../2026-11-15-video-freeze-at-the-first-half-press-in-video.md)).
- Photo after video, and photo to video to photo while on, keep the film with its photos looking right (camera-tested, [video freeze](../2026-11-15-video-freeze-at-the-first-half-press-in-video.md)).
- `st_run` calls `mx_photo` right after the COLOR key gate, so video and S&Q leave the tone tables stock. Split toning, Tone Balance and RGB curves are photos only (camera-tested, [#68](../2026-11-16-68-our-looks-for-photos-only-video-and-s-q.md)).
- `s_lv` (live view and movie request flags) calls `mx_photo` first, so video and S&Q get no Glow or Art Effect flag (camera-tested, [#68](../2026-11-16-68-our-looks-for-photos-only-video-and-s-q.md)).
- Colour Mix was already `mx_photo`-gated. Grain and halation are stills only (analysis, [#68](../2026-11-16-68-our-looks-for-photos-only-video-and-s-q.md)).
- A movie started with a button mapped to recording while the switch is at photo (mode code 0, switch 2) also looked stock (camera-tested, [#68](../2026-11-16-68-our-looks-for-photos-only-video-and-s-q.md)).
- A video clip can still show dark corners from the film's own camera settings, which are left to video (camera-tested, [#72](../2026-11-16-72-scrolling-the-films-in-the-picture-mode.md)).
- Mode code 10 means video and S&Q in om-emu. On the camera B reads code 0 and the switch gives photo, so B keeps its looks (analysis, [#68](../2026-11-16-68-our-looks-for-photos-only-video-and-s-q.md)).
- Blacks / Whites, the one tone setting video has, reaches live view in video at once, not at the camera's next rebuild (emulator, [#216](../2026-12-19-live-view-keeps-its-tone-tables.md)).
- Clarity has the same gate as Glow: not in video or S&Q (emulator, [#216](../2026-12-19-live-view-keeps-its-tone-tables.md)).

## Code and addresses
| What | Where | Status | Entry |
|---|---|---|---|
| `ss_post` leaves nothing for `rc_put` in video and S&Q | firmware/src/editor.s | camera-tested | [video freeze](../2026-11-15-video-freeze-at-the-first-half-press-in-video.md) |
| `ss_mvp`, the video branches of `ss_pre`, `ss_post` and `ss_phv` | removed | camera-tested | [video freeze](../2026-11-15-video-freeze-at-the-first-half-press-in-video.md) |
| `ss_photo` (video test, MC_B check) | editor.s | camera-tested | [#68](../2026-11-16-68-our-looks-for-photos-only-video-and-s-q.md) |
| `mx_photo` (no MC_B check) | editor.s | camera-tested | [#68](../2026-11-16-68-our-looks-for-photos-only-video-and-s-q.md) |
| `st_run` gate | after the COLOR key gate | camera-tested | [#68](../2026-11-16-68-our-looks-for-photos-only-video-and-s-q.md) |
| `s_lv6` (body of `s_lv`) | .ext11, moved because `.ext2` was 7 B short | camera-tested | [#68](../2026-11-16-68-our-looks-for-photos-only-video-and-s-q.md) |
| Test `video-keeps-the-stock-tables` | tools/test/emu_test.py | emulator | [#68](../2026-11-16-68-our-looks-for-photos-only-video-and-s-q.md) |

## Rules and dead ends
- Keep films out of video. Putting them back is the path behind #53 (the first half-press in video freezes live view while the overlay updates). Writes at the photo-to-video switch are what to avoid ([#68](../2026-11-16-68-our-looks-for-photos-only-video-and-s-q.md)).
- VF1 alone was not enough. `cm_go` still ran in video with the dial on C1..C5 and a Recall still put films back, so `rc_go` was gated too ([video freeze](../2026-11-15-video-freeze-at-the-first-half-press-in-video.md)).
- om-emu cannot show the #53 freeze, because its video boot puts back no films on either build. Only the camera shows it ([video freeze](../2026-11-15-video-freeze-at-the-first-half-press-in-video.md)).
- The v0.24-era changelog line "Movies recorded with such a look get the effect too" no longer holds ([#68](../2026-11-16-68-our-looks-for-photos-only-video-and-s-q.md)).
- om-emu needs the movie switch set, because it reads an unset switch as photo ([v0.30 test 8](../2026-11-15-v0-30-test-8-issue-54-fixed-on-the-merged.md)).
- `clarity-and-glow-show-in-live-view` calls the Glow / Clarity gate directly in om-emu. The picture stays camera-only ([#216](../2026-12-19-live-view-keeps-its-tone-tables.md)).

## Open
- SD card builds with a crop saved as itself (Image Aspect 6, the crop built-in draft): video is black and a recording does not save, on sdw2, sdw3 and scs1 (camera-tested). Black with 4:3 saved, with the card out and on the official firmware too; a full reset of the camera brought video back (camera-tested). So it was the camera's saved state, not running code; which value and what wrote it is not known. After the reset scs1 recorded movies at 4:3, XPan and 21:9, and video worked after a start with a crop saved: not seen again ([scs1 on the camera](../2026-12-20-sd-card-build-scs1-on-the-camera.md)).
- Why a movie started from the photo position gets no look is not known. The camera may change the mode code while recording, or the frames may not reach `st_run` / `s_lv6` as a COLOR job. That is a guess, and no recording flag is needed for now ([#68](../2026-11-16-68-our-looks-for-photos-only-video-and-s-q.md)).
- B reads code 0 on the camera and 62 in om-emu, so om-emu would count B as video in `mx_photo` (analysis, [#68](../2026-11-16-68-our-looks-for-photos-only-video-and-s-q.md)).

## History
- `2026-11-15` #53 found: films put back at an early half-press in video freeze live view. VF1 and VF2 fix it, tested on a contributor's camera ([video freeze](../2026-11-15-video-freeze-at-the-first-half-press-in-video.md)).
- `2026-11-16` #68: split toning, curves and Glow no longer reach video or S&Q. Camera-tested on `feature/dial-label-per-page` ([#68](../2026-11-16-68-our-looks-for-photos-only-video-and-s-q.md)).
- `2026-11-17` v0.30.4 test 5 camera check: the movie clip shows no split toning, curve or Glow, the S&Q clip is stock ([#72](../2026-11-16-72-scrolling-the-films-in-the-picture-mode.md)).
