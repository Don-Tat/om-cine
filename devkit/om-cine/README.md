# OM-Cine research lab

[Development tracker](TRACKER.md)

[Local camera test packages and checklist](CAMERA-TEST.md)

Read-only checks for OM-3 E147 v1.1. No firmware, card images or clips are distributed. Run from this directory with Python 3.10+ and FFmpeg with ffprobe, trace_headers, libx264 and 10-bit libx265.

```sh
python3 -m unittest discover -v
python3 check.py --source 0 ../.. --stock "$STOCK" --decoded "$DECODED"
python3 probe.py factory "$DECODED"
python3 probe.py baseline "$BUILD/main.bin"
python3 probe.py pr51 "$HISTORICAL_BUILD/main.bin"
python3 space.py ../.. "$BUILD"
python3 clip.py "$MOV"
```

Use absolute paths. STOCK is the official v1.1 download and DECODED is its decoded main block. BUILD and HISTORICAL_BUILD are separate output directories from firmware/build.py at source indices 0 and 3. Use GNU binutils 2.42 targeting mn10300-elf and the same stock input. See [research setup](../../research/README.md). Source checks inspect Git objects at locked commits, independent of working tree edits. Repeat --source INDEX REPO for other local clones holding those commits. The firmware checks reject unfamiliar hashes.

## Timeline and evidence

- **CINE-001**. UPSTREAM.lock.json pins OM-3, E-P7, OM-Emu, [PR 51](https://github.com/androidfanman/caduceus-om3/pull/51) and a historical comparison revision. Use the emulator specified for each build. The newer standalone movie tests use index 2.
- **CINE-002**. Both stock hashes verified. Two baseline builds in separate directories compared identical with cmp for main.bin and E1479999.BIN. Main hashes are in probe.py. Baseline package SHA-256 was cd284f6dc8978021af05030f9deb441ed018a27c01274b9663f355e506347312. This checks repeatability on one host.
- **CINE-003**. [Section report](sections.csv) measures linked payloads against build.py boundaries and the actual section 4 loaded end for ext16. The last column counts differences between linker blobs and final image after build-time edits. Remaining bytes include alignment slack and confer no allocation rights. ext12 shrank from 262144 to 131072 bytes with 2792 remaining. Recheck ownership, boot order and alignment before adding menu code.
- **CINE-004**. Rebuild the historical branch separately. Run the video cases below using its emulator pin. The debug line scales a reference input of 100000000 bps. It cannot measure storage throughput.
- **CINE-005**. Verified all three images against the rule record and six value pairs from [the historical builder](https://github.com/buburun/caduceus-om3/blob/5bdbd26a4db7ada27060c7c468f00d832fdf4de9/firmware/build.py#L395-L404). Factory and baseline both force setting 1361 to 254 for inputs 0, 252, 251, 253 and 254 under codec 2131=1. Input 255 survives. PR 51 preserves all six. Only four bytes differ within this table. Next isolate this rule in an emulator fixture, exercise both codec directions and reboot, and require unchanged bitrate and menu data.
- **CINE-006**. Compare MOV nclc/nclx declarations against initial H.264 or HEVC sequence parameters. Generated AVC matched and a deliberately conflicting Main 10 stream had matrix 9 versus container 1. Missing or ambiguous evidence can be inconclusive. A match covers declared fields only. Require original camera clips, fixed exposure/WB, matched chart frames and a neutral control before inferring a baked look. Check later sequence changes separately.
- **CINE-007**. Keep bitrate independent until repeatable file measurements, dropped-frame checks and thermal evidence exist. Do not infer encoder limits from menu choices.
- **CINE-008**. Run OM_EMU_MODEL=E147 node emu/test/test_moviedial.mjs with rec, recp and sq separately at index 2. Movie-dial rec passed 21/21 and S&Q sq passed 31/31. recp stopped at test_moviedial.mjs:400 because setting 48 references unmodelled object 2100. Resolve its storage mapping before asserting P-mode parity.

## Regression notes

Run tools/test/emu_test.py BUILD_DIR --only followed by the named cases in each checkout. Local tests used source archives. The runner's Git HEAD check was replaced locally with a check of the archive commit comment against the emulator pin and every archived regular file against the extracted tree. Normal Git checkouts should use the original pin check.

Baseline passed video-keeps-the-stock-tables, video-boot-after-photo-boot, live-view-gates-wait-for-section-6, patch-audit, static:hook-list, static:loader-end and static:section-order. static:changed-bytes initially failed. All 15 missing low bytes are the label pointer at offset 12 of movie variants 16–31 except 23 in [dial_swap_menu](../../firmware/build.py#L1346-L1355). Each changes from 0x61571540 to 0x60aa2898 inside loaded ext16. Extending those 15 reviewed ranges back one byte passed changed_bytes on the same image. No executable changes.

For monitoring, require a verified preview buffer and separation from recorded pixels before overlay work. For open gate, require sensor mode, active area, stride, buffer capacity and encoder dimensions. None of these tests establish full-height readout or hardware recording safety.

### Historical PR 51 cases

All five cases below and video-boot-after-photo-boot passed on the historical build.

| Test | Observed debug result |
| --- | --- |
| video-bitrate-stock-by-default | 100000000 bps |
| video-bitrate-high | 150000000 bps |
| video-bitrate-medium | 66666666 bps |
| video-bitrate-low | 33333333 bps |
| video-h265-keeps-picture-mode | Codec 1, choice 9, picture-mode range 0, 100000000 bps |

These results establish the historical menu and setting behavior in emulation. They do not demonstrate E-P7 film bank compatibility, correct colour rendering or 10-bit output from the camera.

## Synthetic movie preview

Use Node 24 and source index 2 with the E147 firmware already provisioned. Set EMU to that checkout's absolute emu subdirectory. Run from this directory with fresh output paths.

```sh
node movie.mjs "$EMU" rec rec.json
python3 render.py rec.json normal
node movie.mjs "$EMU" sq sq.json
python3 render.py sq.json speed
```

The adapter observes CamApp.movframes assignments during the upstream movie dial tests in a separate process. It retains object references until stop and uses the same floor calculation as S-MOVFRAMES in src/lab/camapp.mjs. No source edits or simulated SD writes are needed for export. Timing comes from lab nanoseconds, independent of the time Node takes to run. A test failure, incomplete take or unrecognized CamApp source aborts export.

FFmpeg generates a moving 640×360 test pattern at capture speed. Each frame is presented once at the playback rate. The clean and monitor outputs are lossless H.264 MP4s. Only the monitor applies stripes above 8-bit luma 210 and a 640×268 guide. The renderer reads back counts and rates with ffprobe. test_movie.py also compares clean pixels against the source and checks the white guide.

This is an offline timing replay. There is no sensor, sound, TruePic processing, camera encoder, live display injection or card throughput simulation. To test actual film colour, first establish where a preview transform can be compared with recorded chart footage. Treat synthetic overlays as host-side prototypes.

### Verified replay results

All 21 rec and 31 sq assertions passed with the observer attached. Both rendered outputs per take decoded to the counts and playback rates below. The frame counts are computed from the emulator's start and stop timestamps, not measurements of physical frames.

| Session | Capture fps | Playback fps | Frames per output |
| --- | ---: | ---: | ---: |
| rec | 29.970 | 29.970 | 95 |
| sq 0 | 59.940 | 29.970 | 229 |
| sq 1 | 14.985 | 29.970 | 57 |
| sq 2 | 119.880 | 59.940 | 459 |
| sq 3 | 29.970 | 29.970 | 114 |

## CINE-005 paired settings replay

Use the baseline build, its card0.omsd from the emulator test runner, and the **baseline emulator pin** (88e6502), distinct from the synthetic preview revision. From this directory run both arms.

```sh
python3 retention.py ../../tools/emulator/session_ed1.mjs "$BASE_EMU" "$BUILD/main.bin" "$CARD"
python3 retention.py ../../tools/emulator/session_ed1.mjs "$BASE_EMU" "$BUILD/main.bin" "$CARD" --trial
```

BASE_EMU points to the pinned emu subdirectory. Each arm starts with fresh virtual NVRAM. A temporary copy of the session driver uses its settings API after a half-press in Movie mode. The debug worker address comes from lg_wk in the baseline ELF. The second boot reuses that arm's saved card and NVRAM. The trial changes only the four differing bytes of the PR 51 mapping in a temporary decoded image.

| Setting | Start | H.265 | H.264 | H.265 | Reboot |
| --- | ---: | ---: | ---: | ---: | ---: |
| Codec 2131 in both | 0 | 1 | 0 | 1 | 1 |
| Range 1361, control | 0 | 254 | 0 | 254 | 254 |
| Range 1361, trial | 0 | 0 | 0 | 0 | 0 |
| Bitrate choice 1288 in both | 9 | 9 | 9 | 9 | 9 |

This verifies standard-range retention via the settings API. A direct debugger experiment stopped away from its expected return address and was excluded. Next verify selection through the menu and persistence of a specific look. Neither the table nor the synthetic preview establishes that the ISP applies it to a recording.

## Local footage, LookLab films and waveform

Run from devkit/om-cine with Node 24, FFmpeg and the rec.json or sq.json produced above.

```sh
node look.mjs ../../webapp/src
python3 render.py rec.json street --source input.mov --film "Portra 400" --waveform
python3 render.py rec.json reference --source input.mov
python3 -m unittest discover -v
```

Use a fresh output directory per run. Omit --film for the ungraded reference. The clean file includes the selected grade and excludes monitoring graphics. The optional waveform measures post-grade 8-bit luma before the guides or zebra pass. Each take starts at the beginning of the input, samples by timestamps at the emulator capture rate, and plays at its playback rate. Use square-pixel SDR clips at least as long as the take. Short clips fail count verification and may leave partial files. No audio or HDR conversion is provided.

look.mjs streams 640×360 RGBA frames through the repository's [filmLook](../../webapp/src/om3films.ts) and [renderLook](../../webapp/src/preview.ts) with OM-3 advice enabled. Use --web only with trusted LookLab source since Node executes it. If testing from a separate archive, set OM_CINE_WEB to its absolute webapp/src path for unittest. This is an offline, display-referred approximation. The input is already developed and scaled. It does not enter the emulated sensor, firmware or encoder.

The pinned library lists 68 recipes. Portra 400, Velvia 50 and CineStill 800T each produced 95-frame clean and monitor outputs at 30000/1001 fps using a motion clip made from the [CC0 taxi sample](../../webapp/public/samples/CREDITS.md). The test suite also exercises a 24 fps input with 59.94 capture and 29.97 playback, comparing the first three decoded frames for the film effect and overlay isolation.

## Focus peaking and false colour

Select a single monitor mode. Zebra remains the default. All three can use --waveform, with the scope sampled before any overlays. For example, from devkit/om-cine run

```sh
python3 render.py rec.json edges --source input.mov --monitor peaking --threshold 100
python3 render.py rec.json exposure --source input.mov --monitor false-color --waveform
```

Peaking marks strong Sobel edges in green on the scaled, graded 640×360 frame. Raising the threshold (1–255) hides weaker edges. Texture, sharpening and noise can trigger the detector. It cannot measure lens focus or confirm critical sharpness.

False colour uses these inclusive 8-bit display luma ranges. These are project defaults for limited-range SDR. They do not measure sensor clipping, stops, or OM-Log exposure.

| Luma code | Display |
| --- | --- |
| 0–15 | Violet |
| 16–26 | Blue |
| 104–114 | Green |
| 159–169 | Pink |
| 213–234 | Yellow |
| 235–255 | Red |
| Remaining codes | Greyscale |

The palette test measures the interior of each of 256 constant-luma patches. Export to 4:2:0 can blend colours at patch boundaries. The edge test checks strong and weak steps against two thresholds. The 95-frame taxi replay yielded identical decoded clean-frame SHA-256 hashes for all three modes.

## E147 live-view injection

Use the newer standalone emulator (source 2), provision its E147 resources and point EMU at its emu directory. Use Node 24, FFmpeg and a new output path.

```sh
node live.mjs "$EMU" input.mp4 session
python3 verify_live.py session
```

To test a film, supply a clean MP4 from render.py as input. The grade is baked into the input on the host. Feeding a monitor file instead also bakes in those monitoring graphics.

The adapter switches to Movie, selects S-SCENE and provides 1620×1080 packed YUYV rows through the session's scene_render method. PlaySession.scene_frame loads the existing live-view bank. The emulator composites the E147 GUI and input at the TFT boundary with A15 enabled. The REC button is pressed twice. Counter-region bounds follow test/test_moviedial.mjs. Only the local session is adapted. The emulator checkout and firmware remain unchanged.

- before.png and after.png show the states before and after the take. display.mp4 is a host export of the 900×600 display during REC. No movie is written to the virtual card.
- trace.json records input indices, composite and counter-region hashes, lab timestamps and the S-MOVFRAMES recording interval. The verifier checks ordering, boundaries, counter activity, output sizes and decoded counts.
- The default source is predecoded at 15 fps, limited to 60 samples (four seconds, about 310 MB temporary space). Each sample is held through histogram reads and display boundary advances to avoid losing frames. Playback is fixed at 15 fps. Lab time may jitter and wall-clock execution can be much slower.
- The preview substitutes display pixels. Sensor exposure, autofocus, film development and hardware compression are outside this test. GUI indications such as 4K are emulated settings and do not describe the exported clip.

Verified on the CC0 taxi motion source (53 samples) and its shorter Portra 400 LookLab export (48 samples). Both passed verify_live.py. An earlier clock-only implementation skipped input 19 and repeated input 20. test_live.py covers that regression, a frozen counter region and the exclusive stop boundary.

## Film switching and a virtual-card copy

With the same E147 setup, add a JSON schedule as the fourth argument. Use a new output directory and a source long enough to reach every scheduled frame.

```sh
node live.mjs "$EMU" input.mp4 switched switch.json
python3 verify_live.py switched
node --test test_record.mjs
```

Each pair in switch.json gives a zero-based 15 fps input index and a LookLab film name. A null name restores the source. Changes must be in increasing order. Pass an empty array for an ungraded recording. Omitting the schedule entirely preserves the original display-only pipeline. For separate checkouts the optional fifth argument is a trusted LookLab webapp/src directory. Set OM_CINE_WEB for the Node tests when using separate checkouts.

With a schedule, the host decodes 640×360 SDR frames and evaluates the current LookLab recipe as each sample enters the scene. The graded pixel buffer feeds both the TFT scene and an independent clean stream before the emulator draws its GUI. Changes are scripted on the host. For firmware menu selection use the object mode below. Native film development remains unverified.

### Streaming and recovery

The host starts a silent 640×360 H.264 encoder after REC begins. Frames enter FFmpeg through a pipe with backpressure. The encoder produces a fragmented MP4 at 15 fps with a five-frame keyframe interval. The adapter checks for complete media fragments every five samples initially, increasing the interval by five every 60 frames. If no fragment is available at index 15 the host waits up to 1.5 seconds for the first one. It writes the complete playable prefix to DCIM/100OMCIN/OC000001.MP4 on a detached snapshot of the virtual card. The mounted card is untouched. A pre-existing movie is refused.

Each checkpoint is written to a temporary OMSD image, reopened with the emulator's independent volume reader, compared byte for byte and renamed to movie.omsd. On interruption the most recent published image remains available. Frames still in the encoder or an unpublished fragment can be lost. Stop drains the encoder and publishes the final file. trace.json records submission indices, lab times, byte counts and digests. verify_live.py checks each recorded prefix against clean.mp4 and decodes the fragments to check frame counts.

To exercise interruption recovery, set OM_CINE_EMU to the pinned emu directory and OM_CINE_CARD to a freshly formatted emulator card image without the destination file. Then run these tests from this directory.

```sh
node --test test_record.mjs test_stream.mjs
python3 -m unittest discover -v
```

The interruption test skips when OM_CINE_CARD is absent. The taxi replay produced 53 ordered samples and nine verified checkpoints during REC. The last held 45 decodable frames. Stop produced a 1,561,118-byte clean file containing all 53 frames. A separate interruption test recovered 10 frames from 17 submitted. Checkpoint availability varies with encoder buffering.

The host rewrites the complete prefix at each checkpoint. This costs additional I/O and sparse card images can retain previously allocated sectors. This bounded simulation cannot measure card throughput, native encoder performance, firmware playback or physical power-loss safety. Array schedules retain the original 60-sample limit.

## Native Movie picker and host HEVC

Use the CINE-002 baseline main.bin and a fresh card0.omsd generated by the OM-3 test runner with the standard LOOKS.BIN, GUIDES.BIN, LABELS.BIN and DEBUG.TXT. Use the E147 resources and standalone emulator at source index 2. From devkit/om-cine run

```sh
export OM_CINE_MAIN="$BUILD/main.bin"
export OM_CINE_CARD="$TEST_RESULTS/card0.omsd"
export OM_CINE_EMU="$EMU"
node live.mjs "$EMU" input.mp4 movie-test menu.json
python3 verify_live.py movie-test
```

The object in menu.json selects a one-based film (1–20), host codec (h264 or hevc) and maximum display frames (2–900 at 15 fps, up to 180 per take for multi-clip plans). Use a clip at least six seconds long for the supplied 76-frame menu example. An array instead of an object still selects scripted mode. The firmware and test card stay local. Use trusted inputs. The snapshot contains the original virtual card's files, so do not publish it.

The adapter loads the checked Caduceus image and film bank. In Movie standby it half-presses the shutter, opens the Super Control Panel and enters the existing Picture Mode picker. Starting at COLOR 1 it steps right past COLOR 2–4 and onto the requested film. It captures picker.png and presses OK, then half-presses again. No setting is written directly by the adapter.

- [fl_set](../../firmware/src/editor.s#L6515) receives setting 901 with value 100+j. The observer uses the pinned ELF's fl_set address 0x60f4d103 converted to the emulator code address by subtracting 0x10021020. The permitted writer task comes from lg_wk in the same ELF.
- The adapter validates the selected COLOR group's slot at P+712 after confirmation and at the first and last parts of recording. For film index j starting at zero, the active group is floor(j/5) and the slot must equal j%5+1. Other groups may retain their previous slots. The look name comes from the checked bank's 16-byte labels at offset 1312. A mismatch aborts the take.
- The host passes that name to LookLab for the entire take. The camera GUI controls the selection. Colour processing and encoding still run on the host. The codec option does not change camera setting 2131. No camera firmware modification or physical recording is required.
- Short inputs hold the final display until at least 3.5 seconds of emulator recording time before requesting stop. The host output contains only the requested samples. Stop must be confirmed before the final checkpoint. A partial checkpoint can still exist after a failed run.

HEVC uses libx265, hvc1 and yuv420p10le. The Main 10 container and stream test starts with 8-bit SDR samples. It cannot establish native sensor precision, dynamic range, sustained SD bandwidth or OM-3 encoder support. Colour, motion and compression results are a simulation.

## One-minute encoder and card test

```sh
node soak.mjs "$EMU" "$OM_CINE_CARD" long-avc h264
node soak.mjs "$EMU" "$OM_CINE_CARD" long-hevc hevc
python3 verify_live.py --soak long-avc
python3 verify_live.py --soak long-hevc
```

This test bypasses the camera boot and GUI. A moving bar exercises the same encoder and virtual-card code for 900 samples at 15 fps. The runner decodes the final movie and checks its count, duration, codec and HEVC profile. The verifier decodes every saved prefix and compares its digest with the matching portion of the final movie. Counts of intermediate writes can vary with host scheduling.

The native path expects the film bank matching releases/v0.41-beta9/LOOKS.BIN. It removes DEBUG.TXT only from the in-memory card copy to isolate movie events from debug logging. The original OMSD is unchanged. The test with DEBUG.TXT present showed the same REC restart.

To isolate the emulator's original movie controls, run the stock comparison below. It uses a scheduled grade without loading Caduceus or entering the picker.

```sh
node live.mjs "$EMU" input.mp4 stock-test long.json
python3 verify_live.py --strict-stop stock-test
```

### Stop diagnostics

A second REC can issue TAKE_FUNC 31 and then TAKE_FUNC 30 again with a film active. In a separate instrumented E147 test the second start occurred about 117 ms after stop. Keep a reference to the original recording for validation because the emulator replaces camapp.movframes on each start. The host captures only the first interval. If another begins, trace.json contains restarted, after.png can show REC, and verify_live.py emits a warning. Use --strict-stop to reject that condition. A verified first interval alone does not establish a return to standby. No manual intervention or flash procedure is part of this test.

The 150-frame stock comparison passed at 640×360, 15 fps, HEVC Main 10 with 18 intermediate writes. The one-minute synthetic runs decoded 900 frames per codec. In the final pair the H.264 run had 38 intermediate writes and HEVC had 37. The recovery test reproduced a race where FFmpeg accepted input before the first complete fragment was visible. The host now polls briefly at sample index 15 if needed. No recovery is guaranteed before the first published checkpoint.

### Isolating the second start on E147

Use the same environment as the native picker test and the same input clip (at least ten seconds). The two short controls share the same card contents, task registration, host Portra grade and REC inputs. Both skip the picker. The stock control substitutes the stock ROM after preparing the card, so both controls still require the local baseline image and card. Each run opens a fresh in-memory copy. Use a separate process for each.

```sh
node live.mjs "$EMU" input.mp4 stock-card-test stock-card.json
node live.mjs "$EMU" input.mp4 caduceus-card-test caduceus-card.json
node live.mjs "$EMU" input.mp4 menu-long-test menu-long.json
python3 verify_live.py --strict-stop stock-card-test
python3 verify_live.py caduceus-card-test
python3 verify_live.py menu-long-test
```

Each short run saves 30 frames and holds the last preview until at least 3.5 seconds from REC start. The long run requests 150 frames with native film selection. A shorter source shortens the test. Check the reported frame count.

The commands field collects incoming TAKE_FUNC movie commands from just before the first REC through the after capture. Strict verification requires exactly [30, 31], an explicit null restarted field and at least two seconds of emulated time after stop. Older traces lack this evidence and require a fresh capture for strict verification. Standard verification still checks the first interval and reports a warning on a second start. Use --strict-stop for all three runs when testing a candidate fix.

In a separate two-press probe (100 ms down, 2000 ms released, repeated twice), stock with either the default card or the test card produced [30, 31]. Caduceus with the test card and no menu navigation produced [30, 31, 30]. The stop at 6892674858 ns and next start at 7009745510 ns are 117.071652 ms apart. This reproduces the issue without selecting a film. The comparison isolates a difference between firmware images in this emulator. It does not identify a specific firmware change or establish behavior on hardware.

Recorded results with a shared input at 15 fps, HEVC Main 10, 640×360

| Plan | Ordered frames | Intermediate checkpoints | Movie commands | Next start after stop |
| --- | ---: | ---: | --- | --- |
| stock-card.json | 30 | 4 | 30, 31 | none observed |
| caduceus-card.json | 30 | 4 | 30, 31, 30 | 118.484476 ms |
| menu-long.json | 150 | 18 | 30, 31, 30 | 114.771634 ms |

The two short clean.mp4 files were byte-identical. Only the stock run passed strict stop verification. The next diagnostic is to compare the movie request caller and UI state transitions between command 31 and the extra 30. Filtering the extra command would hide this failure.

### E147 restart isolated to the Creative Dial equality check

The pinned [editor.s](https://github.com/androidfanman/caduceus-om3/blob/a66d3a1fd0c76c3084e091096164a0f81c2724c0/firmware/src/editor.s#L11985-L11987) changes the equal branch so mapped dial positions can act even within one picture-mode family. The [stock bytes](https://github.com/androidfanman/caduceus-om3/blob/a66d3a1fd0c76c3084e091096164a0f81c2724c0/firmware/build.py#L76) skip the setting path on equality. During movie stop the current and requested family both read 901 (COLOR).

In the caduceus-card.json run the E147 compared equal at stop +10.447 ms, reached the setup for the setting 897 call with value 901 at +13.318 ms, and posted TAKE_FUNC 30 again at +118.484 ms. The trace records entry to the call site, not a successful persistent settings write. The intermediate notification chain remains untraced.

Changing just the branch displacement in a private emulator image gave both directions of the counterfactual in the two-press probe above. Caduceus with stock equality handling stopped once. Stock with the Caduceus equality behavior restarted after 83.852 ms. No movie commands were suppressed.

Run the native menu comparison with the same input and environment as menu-long.json.

```sh
node live.mjs "$EMU" input.mp4 guarded-test menu-guard.json
python3 verify_live.py --strict-stop guarded-test
cmp menu-long-test/clean.mp4 guarded-test/clean.mp4
```

The guarded 150-frame Portra 400 run compared 901 with 901 twice after stop, never reached set897, and passed strict verification with [30, 31] and 18 intermediate checkpoints. The after capture showed FILM1 with REC off. The unguarded and guarded clean clips were byte-identical in this pair. Encoder builds and scheduling can affect reproducibility.

The optional dialControl field accepts stock on Caduceus or caduceus on stock-card. Omitting it keeps the original behavior. The diagnostic acts throughout the emulator session and may disable same-family dial remapping. A narrower fix would preserve actual position changes while skipping redundant reapplication during movie teardown. Validate mapped positions and repeated takes before adopting any change. No hardware behavior is established here.

For the standard-family control, copy `standard-hevc.json`, set `dialControl` to `standard-equal`, set `retainRange` to `"standard"`, and enable `codecMenu` and `movieQueueProbe`. Set `standardStep` to `"right"` to select Muted. The guard takes the stock equal branch whenever the current and requested family are both 898. It uses the firmware registers directly and runs in every phase. `verify_live.py --strict-stop` requires a matching guard hit after the take stops and two seconds in standby.

The compiled Movie experiment uses the cached Creative Dial position and its current assignment. Build its emulator image from the pinned `mac-arm64` image with the same binutils 2.42 build directory used for Caduceus.

```sh
python3 build_dial_reapply.py "$OM_CINE_MAIN" "$OM3_TOOLCHAIN" movie-dial.bin
export OM_CINE_BUILD=movie-dial OM_CINE_MAIN="$PWD/movie-dial.bin"
```

Remove `dialControl` from the live plan so the assembled routine handles the check. Keep the same virtual card. For the native menu round trip in H.265, set `retainRange` to `"standard"` and enable `codecMenu`. The builder produces a decoded image for the emulator.

### Local H.265 Picture Mode test package

```sh
python3 build_movie_standard.py "$BASELINE_BUILD" "$OM3_TOOLCHAIN" "$TRIAL"
```

Use the pinned macOS arm64 Caduceus build and its matching card files.
The builder checks their hashes and packages the compiled Movie stop
guard with the one-byte Same as Camera rule. It writes
`DCOLYMP/E1479999.BIN` and `OM3MOD/GUIDES.BIN` and `OM3MOD/CODE.BIN` to
the local trial directory, along with a checksum manifest and a decoded
`main.bin` for emulation.

For the menu replay, set `OM_CINE_BUILD=movie-standard` and
`OM_CINE_MAIN="$TRIAL/main.bin"`. Use the standard-only live plan with
`codecMenu` and without `dialControl`. The exact image hash establishes
that the range rule comes from the package. Physical camera testing
is pending.

[Package checks and camera test scope](../../research/notes/2026-12-29-movie-standard-test-package.md)

### Targeted shutdown guard for E147

Use menu-stop.json for native film selection with the targeted guard. The earlier menu-guard.json is a session-wide diagnostic. Omitting dialControl still gives the original firmware behavior for comparisons.

```sh
node live.mjs "$EMU" input.mp4 stop-test menu-stop.json
python3 verify_live.py --strict-stop stop-test
```

With dialControl set to stop-only the lab leaves the ROM intact. The E147 adapter checks the comparison and branch bytes before installing a runtime hook on the equal branch. It arms the hook for the synchronous stop press and clears it in a finally block. It follows the stock equal target only when all of these conditions hold.

- The emulator has acknowledged stop for that same recording.
- The Creative Dial still reports the position sampled at the stop press.
- The requested family matches the physical position and the current family matches its resolved assignment. The adapter uses the latest dm_turn return for that position or the native family when no assignment was observed.

Other cases execute the original Caduceus instruction. These include a new recording, a changed family, and same-family mapping outside shutdown. The adapter never filters TAKE_FUNC commands. The trace records skip897 for a bypass, set897 for entry to the setter path, and afterStop for the four film slots after the two-second observation. The verifier checks those slots against the end of the take.

This guard is specific to the pinned emulator and the scripted REC input. Asynchronous stops after the key transaction are outside its scope. It does not change any on-camera code.

Verified with Portra 400 (film 1, 150 frames, 18 intermediate checkpoints) and Ektar 100 (film 6, 30 frames, 4 checkpoints). Both traces had two equal comparisons, two skip897 events, unchanged film slots and exactly [30, 31]. Portra's clean clip matched the unguarded clip byte for byte. A follow-up Ektar probe switched the dial to MONO and back to COLOR after the observation interval. Both transitions reached set897 (988 then 901). This checks the normal setter path. Custom assignments for every position have not been exercised.

### Repeat recording and simulated dial assignments

Run with the native menu environment above. Each plan boots once, saves one 30-frame HEVC clip with Portra 400 and then performs two additional REC cycles using the held preview. The later cycles exercise firmware state only. They do not encode additional files or demonstrate the grade of a second clip.

```sh
node live.mjs "$EMU" input.mp4 repeat-test repeat.json
python3 verify_live.py --repeat repeat-test
node live.mjs "$EMU" input.mp4 mapped-test repeat-mapped.json
python3 verify_live.py --repeat mapped-test
```

The standard plan repeats REC without input, then turns MONO and back to COLOR before recording again. The mapped plan supplies simulated setting reads at the pinned dm_mode and dm_turn return sites after the encoded take. ART routes to COLOR with FILM6 (Ektar 100), then COLOR recalls FILM1 (Portra 400). This exercises the firmware mapping logic without editing the virtual card settings or going through the assignment menu. The fixture is confined to repeatProbe set to mapped.

A remapped position can request 899 (ART) while the active and intended family is 901 (COLOR). Comparing the raw values alone allowed a redundant write and another start. The adapter now observes dm_turn at its return, snapshots the resolved family when stopping, and only uses it for that same physical position. The normal dial path remains active outside the stop transaction. A repeated COLOR write during REC startup is permitted before the new take starts.

The repeat verifier checks the primary trace and both entries in cycles.json for distinct recording intervals, start/stop command pairs, two seconds of observation, expected dial writes and guard decisions. The mapped case checks the resolved family and choice against the last film selection event. It does not establish persistence across power cycles.

### Three independently encoded takes

Use the same pinned E147 environment as the native menu test. Supply at least ten seconds of input (150 samples after conversion to 15 fps). The clips plan selects film 1 from the native picker and applies the repeat-mapped fixture for takes two and three. Each REC gets its own FFmpeg process and zero-based movie timeline. The supplied plan uses three consecutive 50-frame segments from the same input, graded Portra 400, Ektar 100 and Portra 400. The firmware stop guard remains enabled.

```sh
node live.mjs "$EMU" input.mp4 clips-test clips.json
python3 verify_live.py --clips clips-test
```

| Take | Source samples | Clean file under clips-test | Card entry under DCIM/100OMCIN |
| --- | --- | --- | --- |
| 1 | 0–49 | clean.mp4 | OC000001.MP4 |
| 2 | 50–99 | take2/clean.mp4 | OC000002.MP4 |
| 3 | 100–149 | take3/clean.mp4 | OC000003.MP4 |

The recorder reopens the previous detached card snapshot for each new movie. It refuses occupied paths and checks the digest of every movie on the new snapshot before advancing. The final cumulative card is take3/movie.omsd. Keep all card snapshots private. The first take includes a display export. The later takes save clean video and sample metadata in cycles.json. The verifier requires complete independent decodes, clip timing and source continuity, the expected grade, card digests and valid intermediate prefixes. Use --clips for this plan because --repeat checks the control cycles alone.

### Longer encoder and card endurance

The optional final argument is a whole number of simulated seconds from 2 to 3600. The default is 60. Each run starts from a fresh copy of the formatted card and uses synthetic motion without a firmware session.

```sh
for codec in hevc h264; do
  node soak.mjs "$EMU" "$OM_CINE_CARD" "five-$codec" "$codec" 300
  python3 verify_live.py --soak "five-$codec"
done
```

The test checks 4,500 frames per codec at five minutes. The verifier reopens the completed MP4, checks duration, start time, dimensions, codec, count and digest, fully decodes it and checks each intermediate prefix. The upper argument limit is not a tested endurance claim. Card snapshots and repeated prefix checks can cost considerably more time and space than the final file.

### Minute test and persistent assignments

Use the same E147 environment as the native picker test. The minute plan requires a full 900 input samples. For a shorter motion fixture, explicitly repeat it into a 61-second source first. The host uses temporary raw files for input and display plus a detached virtual card. Allow several GiB of local free space. This is a bounded one-minute experiment, not an unlimited streaming recorder.

```sh
node live.mjs "$EMU" minute-source.mp4 minute-run minute.json
python3 verify_live.py --minute minute-run
export OM_CINE_STATE="$PWD/private-state"
node assignments.mjs "$EMU" "$OM_CINE_STATE" save 6 1
node assignments.mjs "$EMU" "$OM_CINE_STATE" recall
node assignments.mjs "$EMU" "$OM_CINE_STATE" recall
node live.mjs "$EMU" input.mp4 saved-take recall.json
python3 verify_live.py --strict-stop saved-take
```

Save requires a new directory and two film numbers from the pinned 20-film bank, first for COLOR and second for ART. The example assigns Ektar 100 to COLOR and Portra 400 to ART. MONO retains native monochrome. These are firmware settings API calls followed by power-off. Each recall uses a new process and a fresh copy of the original virtual card. It checks the resolved MONO family and both film events. The recording uses a temporary copy of the persisted virtual NVRAM. To record another assignment, match film and recall (color or art) in the JSON plan. Keep the state directory private and outside source control.

The separate repeat-mapped and clips examples use simulated assignments for a different test sequence. They leave MONO alone and alternate between ART and COLOR. Legacy repeat traces remain readable.

### Camera configuration probes

See [Camera modes and open gate](CAMERA-MODES.md). Read-only inventory uses hash-checked local images. The paired runtime probes hold the host codec constant. settings.json lists camera codec, range and bitrate choice in that order. modes.json groups executed observations by phase and return address. A missing site means no observed executions during this interval.

```sh
python3 modes.py factory "$DECODED"
python3 modes.py baseline "$BUILD/main.bin"
python3 modes.py pr51 "$HISTORICAL_BUILD/main.bin"
for plan in trace-modes codec0 codec1; do
  node live.mjs "$EMU" input.mp4 "run-$plan" "$plan.json"
  python3 verify_live.py --strict-stop "run-$plan"
done
```

### Separate film selection from pixel processing

Use the same moving, colorful SDR clip in all runs and fresh output directories.
The AVC control changes the camera setting only. Host encoding stays HEVC.

```sh
for plan in pipe-avc pipe1 pipe6 model1 model6; do
  node live.mjs "$EMU" input.mp4 "run-$plan" "$plan.json" || exit 1
done
python3 verify_live.py --strict-stop run-pipe-avc
python3 compare_pipeline.py .
```

For the HEVC runs, pipeline.mjs reproduces only the historical PR 51 range
mapping in a private copy of the E147 image after checking the six entries.
This leaves the rate and GUI code alone. The codec is set through the firmware
settings API. The film is picked through the camera UI. The later standard-mode runs below use a separate build. The physical encoder remains untested.

On the taxi clip, setting 1361 stayed at 0 with HEVC selected, versus 254
in the original HEVC control. Choice 9 and COLOR 901 persisted. Portra 400
selected slot 54 and Ektar 100 selected 55. The [firmware profile loader](../../firmware/src/editor.s#L1826-L1898)
and curve loader ran once for the first selection and six times navigating
to the sixth. Profile values matched at selection, REC, last sample and standby.

| Pair | Different input frames | Different center crops | Different full displays |
| --- | --- | --- | --- |
| pipe1 and pipe6 | 0/30 | 0/30 | 30/30 |
| model1 and model6 | 30/30 | 30/30 | 30/30 |

The center digest covers 160 by 100 pixels across all three uncompressed YUV
planes. Whole displays include UI. The [live-view feed](https://github.com/flatpanda/om-emu/blob/80b77ccf67789dde791e4bc71c7c85ed1e370375/emu/src/lab/play.mjs#L4383)
takes host frames. Clean files also originate on the host. Neither measures
native recorded pixels. The model reads hue, lightness, saturation, tone and
contrast at selection and applies them via LookLab before frame injection.
The original runs logged sharpness and shading only. New runs apply both via LookLab. The current model includes the film WB shift and omits glow. See [detail measurements](DETAIL.md).
It cannot establish 10-bit sensor precision from an 8-bit source.

### Standard picture mode and camera references

Use the pinned native menu environment above. The standard plans turn the
emulated Creative Dial to position 2 after codec selection. This follows
[the earlier dial trace](../../research/notes/2026-11-20-99-the-camera-s-own-picture-modes-get-their.md).
Position 2 is an emulator input. Its physical equivalent is uncertain.
The fifth observation field reads setting 898 in standard runs and 901 in
COLOR runs. The test checks the recalled standard value through standby.
It does not select a particular named preset. The picker plans additionally move one step right through the Movie UI.
The stop guard now recognizes position 2 only for family 898. A restart
fails strict verification.

```sh
for plan in standard-avc standard-hevc picker-avc picker-hevc pipe-avc pipe1; do
  node live.mjs "$EMU" PC251490.MOV "run-$plan" "$plan.json" || exit 1
done
python3 compare_standard.py .
python3 compare_standard.py . --picker
node live.mjs "$EMU" minute-source.mp4 run-model-minute model-minute.json
python3 verify_live.py --minute run-model-minute
```

The six controls hold the host encoder at HEVC. The comparison requires
identical ungraded inputs and reports center differences and observed REC
callers, including geometry indices. The minute plan requires at least 60 s
of source and uses the selected film's settings. See [the run report](MOVIE-RESULTS.md) for build selection and measured results.

With PyAV and NumPy installed, run
`python3 reference.py PC251490.MOV PC251491.MOV`. The metric takes the
median of eight native 512×512 center crops' four-neighbor luma Laplacian
RMS values, normalized to a 255-code span. Detail, motion, noise and
contrast can all affect it. Use matched framing, exposure, focus, lighting
and processing for codec comparisons.

Both files were full-range 3840×2160 AVC 8-bit 4:2:0 at 24000/1001 fps.
PC251490 had 264 frames and scored 5.43. PC251491 had 276 and scored 5.67.
Over 24 frames from 5 s, the two mean center images had only 0.30 Pearson
correlation, so these samples cannot establish an 8-bit softness penalty.
All eight initially supplied movies had the same stream format. Playback rate alone
cannot establish capture speed.

A separate host smoke test used the first minute of the supplied clips in
filename order, scaled to 640×360 at 15 fps. The profile renderer used the
LookLab Portra 400 color and tone settings with experimental sharpness +2
and shading −1. Both AVC High and HEVC Main 10 decoded to 900 frames in
60 s. Input and RGBA rendering were 8-bit. This test used no firmware.
