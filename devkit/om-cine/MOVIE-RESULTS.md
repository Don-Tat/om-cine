# OM-3 movie tests with camera originals

## Standard picture modes through the HEVC menu

Add `"codecMenu": true` and `"retainRange": "standard"` to copies of
standard-hevc.json, picker-hevc.json and pipe1.json, then run them like
the other live plans. Add only `"codecMenu": true` to standard-avc.json
for the AVC control. Verify each with `verify_live.py --strict-stop`.

The [one-byte range experiment](../../research/notes/2026-12-28-hevc-standard-via-movie-menu.md)
lets stock menu inputs choose both codecs, and the HEVC Picture Mode
menu can select HLG, OM-Log400 and Same as Camera in sequence. The standard
range and codec are checked through REC and standby. This is an emulator
experiment with host encoding and the stop-only dial guard.

The [standard-family trial](../../research/notes/2026-12-29-standard-movie-dial-equality.md)
restores the stock equality check for standard family 898 alone. Muted
H.265 and Natural H.264 each stopped once in the emulator. A compiled
version also stopped Muted H.265 and retained both mapped film changes.
The same rule leaves the Portra H.265 restart reproducible.

The [compiled Movie-only guard](../../research/notes/2026-12-29-movie-dial-same-position.md)
uses the Creative Dial's last physical position and assignment to avoid
reapplying its active film at stop. It stopped Portra and Ektar in both
codecs and preserved their selection on actual dial turns in the emulator.
The 900-frame Main 10 Portra replay passed with the compiled guard and
matched the earlier host preview byte for byte.

## HEVC with the original range table

Use group-minute.json in place of wide-minute.json with the same Main 10
input and verify_live.py --minute. The [minute replay](../../research/notes/2026-12-27-movie-group-minute.md)
kept COLOR through standby and produced an identical clean preview across
all 900 frames without editing the range table.

The [grouped API test](../../research/notes/2026-12-25-movie-group-selection-and-look-names.md)
uses group-standard.json, group-picker.json and group-color.json. Run
them like the other live plans and use verify_live.py --strict-stop.
After setting codec 1, the lab selects the allowed pair [0,254] for group
1361. The firmware kept standard mode, Muted and COLOR respectively
through stop. All three REC-start headers matched their range-table
counterparts in native-stages.mjs when replayed together. This is an
emulator experiment with a stop-only dial hook and a host encoder.

## Native luminance table on a minute of footage

Natural and Muted share the stock RGB gamma curves in the tested
standard-range case. They select different luminance tables. The
firmware replay held those tables for 1,440 requests per mode and codec.
Applying each table to decoded footage on the host produced four
verified 60.06-second previews. Muted changed every frame on both
8-bit AVC and 10-bit HEVC. These previews model the tone stage alone.
They use already-developed input and host encoding.

[Replay details and reproduction](../../research/notes/2026-12-28-movie-native-luminance.md)

## Recorder header experiment

The [stock packer and receiver test](../../research/notes/2026-12-25-movie-mode-and-codec-header.md)
found separate picture mode and codec bytes in the same header.

| Selection | AVC bytes at 10, 44 | HEVC bytes at 10, 44 |
|---|---|---|
| Recalled standard | 2, 0 | 2, 1 |
| Muted | 3, 0 | 3, 1 |
| COLOR film 1 | 11, 0 | 11, 1 |

The stock receiver accepted the replayed headers in an isolated test with
synthetic state and packet tails. It reached state 1. The HEVC mapping is
experimental and movie pixels still come from the host.

Run the four standard and picker plans plus the four [filter trials](DETAIL.md)
in one output directory. From the kit directory, check the results with

```sh
python3 verify_headers.py "$OUT"
python3 verify_noise.py "$OUT"
node native-stages.mjs "$EMU" "$OUT"/run-{standard,picker,noise}-*/pipeline.json > "$OUT/native.json"
python3 verify_headers.py "$OUT" "$OUT/native.json"
```

The [recorder field tests](../../research/notes/2026-12-25-movie-recorder-fields-and-rate-input.md)
compare one change at a time. Stock code wrote picture mode at +196,
Noise Filter at +352 and codec at +444. Only the first 14 bytes of the
16-byte rate requests matched the booted controls. The independent
rate calculation agreed for both codecs. Pixel processing remains unverified.

### Captured start requests

Add `"movieQueueProbe": true` to copies of standard-avc.json,
group-standard.json, pipe-avc.json, group-color.json and the four filter
plans. Run them and verify strict stop as above. Pass the resulting
pipeline.json files to native-stages.mjs with their movie-requests.json
files alongside them. Keep these outputs private.

The [queue replay](../../research/notes/2026-12-28-movie-start-queue-replay.md)
checks the full booted start packet through the two stock wrappers. It
confirms that both codecs preserve Natural and COLOR and that Off and
High reach the recorder's Noise Filter metadata. It also identifies a
separate buffer ring initialized by the start packet. Its usable span for
full-height frames remains unverified.

## Evidence from E147

The [six short runs](README.md#standard-picture-mode-and-camera-references) used the same 30 source frames. Each pair used firmware codec 0 (AVC) and 1 (HEVC). Only HEVC used the experimental range mapping. Camera setting 1361 stayed at 0 and bitrate choice 1288 stayed at 9. Estimated rates were 100 and 75 Mbps respectively. All host encoders in this control used HEVC.

| Selection | Setting 897 | Active value | AVC and HEVC stop results |
|---|---:|---:|---|
| Standard, recalled | 898 | 1 | Both passed |
| Standard, Movie picker moved right to Muted | 898 | 2 | Both passed |
| COLOR, Movie picker selected Portra 400 | 901 | 54 | Both passed |

Both standard controls initially restarted. Each logged 898 compared with 898, a setter call at stop +29.4 ms, then commands [30,31,30]. Extending the existing stop-only equality guard to emulator position 2 gave two skips, [30,31] and at least two seconds in standby on each successful run. The guard doesn't suppress commands. This is an emulator-only change.

The ungraded display center differed from COLOR in 0/30 samples for each standard run. In each short REC the rate estimator ran 49 times per caller and the photo gate ran 22 times from 0x60f716a8. Film selection in pipe1 reached fl_sw, pf_put1 and cv_rec once each. No observed REC hits at the RGB gamma stage (0x60516ad9), copier (0x605169a4), luma builder (0x60518db2), post-builder LUT observation (0x605197d7), next tone step (0x60518fa4) or geometry accessor. These traces establish settings behavior only. They leave native pixel processing and open gate unresolved.

## Minute run

The model-minute plan read Portra 400 from E147 after native selection. PC251490 and PC251491 were concatenated, repeated and sampled at 640×360 and 15 fps for 900 frames. One REC interval lasted 60.559687242 emulated seconds with [30,31]. All 42 intermediate card checkpoints passed verification, with 835 frames in the last one. Independent decode confirmed 900 frames. Slot 54 and the profile stayed stable through standby. The first 30 graded display centers all differed from the matched pipe1 control. The host used the 8-bit live adapter and encoded HEVC Main 10. This run does not test native 10-bit inputs.

## Camera files and precision

All four originals are full-range 3840×2160 4:2:0 at 24000/1001 fps. The first pair is tagged BT.709, the second BT.2020 with BT.2020-10 transfer. Scores below are median center luma Laplacian RMS over eight samples on a 255-code scale. The last column rounds the same decoded luma samples to integer codes before filtering.

| Original | Codec | Frames | Native | Rounded |
|---|---|---:|---:|---:|
| PC251490 | AVC 8-bit | 264 | 5.43 | 5.43 |
| PC251491 | AVC 8-bit | 276 | 5.67 | 5.67 |
| PC251502 | HEVC 10-bit | 276 | 8.53 | 8.61 |
| PC251503 | HEVC 10-bit | 276 | 7.48 | 7.58 |

The 10-bit files have more high-frequency energy in these crops. At 5 s the same ornament is framed differently, with moving glitter and changing light. Rounding alone slightly increased the metric. The test cannot separate sharpening, noise reduction, contrast, compression or readout differences. It does not warrant an automatic sharpness boost.

To reproduce the silent 960×540 host previews, use the verified pipeline output with Node 24, FFmpeg with zscale, and ffprobe.

```sh
python3 reference.py PC25149{0,1}.MOV PC25150{2,3}.MOV
for f in PC25149{0,1}.MOV PC25150{2,3}.MOV; do
  ./grade-preview.sh run-pipe1/pipeline.json "$f" "${f%.MOV}-Portra.mp4"
done
```

This path converts the tagged signal to sRGB in 16-bit RGB, processes LookLab color and tone from the active profile, and outputs limited-range BT.709 at the input bit depth. Wide-gamut colors may clip. No camera log curve was inferred. The neutral ramp test retains 1,024 distinct values before encoding. All four previews decoded with their original frame counts. The model now supports split toning, tone balance, sharpness and shading when set. The earlier run used the neutral stock sharpness slider. [Later tests](DETAIL.md) corrected the film sharpness source and added WB shift.

## Reproduction environment

The official 1.1 file and stock main matched UPSTREAM.lock.json. The emulator was source index 2. Two builds from the feature branch on macOS arm64 produced identical main, GUIDES and LABELS files using binutils 2.42, Python 3.12, Pillow 10.2 with RAQM enabled and DejaVu Sans Condensed. The resulting main hash differs from CINE-002. The relevant linked symbols were checked against the trace addresses. Set OM_CINE_BUILD=mac-arm64 only for this exact build (1c27255ce434192b3251a7310240fbc7ee71345dfe232befca201be4e9a73884). The default still requires CINE-002. The virtual E147 FAT32 card carried the built guides and labels and the pinned v0.41-beta9 LOOKS.BIN. No hardware was flashed or tested.

## RGB curves and color mix

The earlier minute run used LOOKS.BIN alone. The follow-up added its
matching CURVES.BIN from releases/v0.41-beta9 to the virtual card. The
model now reads the active 26-byte slot indexed by cv_lk. Each channel
uses offsets 0, 2, 3, 4 and 5 within its six bytes. The next six signed
bytes carry the mix. The firmware profile at selection exactly matched
the corresponding card record for Portra 400 and Ektar 100. The slots
remained stable through standby. The verifier checks both the file CRC
and the individual film binding before comparing the values.

With the mac-arm64 build and the same 30 source frames for every plan,
Portra 400 produced identical graded inputs and center digests for AVC
and HEVC. The HEVC Ektar 100 trial differed from HEVC Portra 400 on all
30 inputs and centers. All three recordings stopped cleanly. No native
matrix, gamma or luminance-builder hits were observed during REC.

To reproduce, start with a fresh copy of the virtual card described above
without CURVES.BIN. Use the same pinned environment as live.mjs.

```sh
release=../../releases/v0.41-beta9
node "$EMU/bin/card.mjs" put "$OM_CINE_CARD" "$release/CURVES.BIN" OM3MOD/CURVES.BIN
for plan in model1 model-avc model6; do
  node live.mjs "$EMU" input.mp4 "run-$plan" "$plan.json" || exit 1
done
python3 verify_curves.py . "$release"
node native-stages.mjs "$EMU" run-model1/pipeline.json run-model6/pipeline.json
```

The isolated stock E147 check invokes the firmware matrix multiply at
0x60514290 with an identity base and the row normalizer at 0x605144ef.
Neutral, extreme, Portra and Ektar mixes matched LookLab in all nine
coefficients after scaling to row sum 128. This verifies the arithmetic
for those inputs. Actual camera base matrices, white balance, clipping
and live movie invocation remain unverified. The same script also tests
the [geometry accessor](CAMERA-MODES.md#geometry-consumers-and-candidate-spans).

For the updated previews use run-model-avc/pipeline.json for PC251490,
run-model1/pipeline.json for PC251503 and run-model6/pipeline.json for
PC251491 and PC251502 with grade-preview.sh. The two AVC and two Main 10
previews all retained their source frame counts and playback rates.

## Main 10 input through the firmware-driven preview

The subsequent wide-minute plan uses the tagged PC251503.MOV original.
Run it in the same emulator environment with both the film and curve banks.

```sh
node live.mjs "$EMU" PC251503.MOV run-wide-minute wide-minute.json
python3 verify_live.py --minute run-wide-minute
```

The source has 276 frames at 24000/1001 fps. FFmpeg converts it to
173 samples at 640×360 and 15 fps in full-range sRGB RGBA64. The adapter
repeats those samples to produce 900 frames. Each repeat must yield the
same graded frame digests. The clean stream goes directly from the
16-bit renderer to a limited-range BT.709 Main 10 encode with ordered
dithering. Only the emulator display branch converts to 8-bit YUYV.
The conversion may clip wide-gamut colors. The sensor path, native ISP
and camera encoder remain outside this test.

The emulator selected Portra 400, slot 54, with RGB curves and mix,
sharpness −1, and WB shift (+1,+1). The REC interval lasted 60.560
emulated seconds with one start, one stop and stable settings through
standby. The 60-second clean movie contains 173 distinct graded inputs.
This tests repetition with one short original, not a continuous minute
of unique action. See [detail and Noise Filter tests](DETAIL.md) for
the four ungraded trials and paired AVC conversion controls.

All 42 intermediate checkpoints passed the readback and decode checks.
The last intermediate prefix decoded to 835 frames. The final movie
decoded to 900 frames, matched the virtual card digest and carried the
expected Main 10, BT.709 and limited-range tags.

## Stock gamma selection

Run standard-avc, group-picker and group-color with the current live.mjs
and verify each with --strict-stop. From this directory, compare the
instrumented runs with isolated stock calls using
`node native-stages.mjs "$OM_CINE_EMU" --gamma-trace "$runs"/run-{standard-avc,group-picker,group-color}/pipeline.json`.
The [gamma tests](../../research/notes/2026-12-27-movie-gamma-selector.md)
check pre-record key conversion and curve addresses. The RGB stage is
called separately with synthetic descriptors. No REC pixel path proven.

Include gamma-sweep.json as a fourth run and pass its pipeline.json to
the same --gamma-trace command. It exercises the five movie ranges before
returning to standard HEVC for REC. The [range trace](../../research/notes/2026-12-27-movie-range-key.md)
separates dial key conversion from range-dependent key construction.

Run both gamma-sweep-avc.json and gamma-sweep.json with the current
live.mjs to compare [codec-dependent range decisions](../../research/notes/2026-12-27-movie-range-records.md).
Pass both pipeline.json paths after --gamma-trace. The adjacent sweep.json
must include rangeRecords. Each run returns to standard before REC.
