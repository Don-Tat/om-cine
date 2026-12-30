# OM-3 detail measurements and firmware settings

## What the original movies recorded

The [stock serializer test](../../research/notes/2026-12-25-movie-recorder-fields-in-original-tags.md)
connects the recorder block to the OMDS parameters in each MOV. Run
packet_audit.py on a clip to read these fields without exporting camera
identifiers or thumbnails.

| Original | Stream | Codec code | [Mode](../../research/notes/2026-12-25-movie-group-selection-and-look-names.md) | Noise Filter fields |
|---|---|---:|---:|---|
| PC251490 | AVC | 1 | OM-Cinema2 (21) | −2, −2, 1 |
| PC251491 | AVC | 1 | OM-Cinema1 (20) | −2, −2, 1 |
| PC251502 | HEVC | 14 | OM-Log400 (16) | −2, −2, 1 |
| PC251503 | HEVC | 14 | OM-Log400 (16) | −2, −2, 1 |

All four filter triples match the Off trial. This weakens the explanation
that different Noise Filter selections caused the observed detail gap.
The four listed clips use different mode codes across codecs. Four other
AVC originals provide a closer OM-Log400 comparison below.

## Why a global sharpness boost is risky

The 8-bit originals have lower high-frequency energy in the center but
**narrower transitions and larger halos on the left post**. The latter
is consistent with existing edge emphasis. It does not establish that
the camera itself creates the halo. Focus, framing, internal processing,
backlighting and transfer function all vary or remain uncontrolled.

| Original | Format | Usable edge frames | Median 80–20% width (px) | Median overshoot | Median center texture |
|---|---|---:|---:|---:|---:|
| PC251490 | AVC | 29/31 | 2.94 | 14.23% | 5.63 |
| PC251491 | AVC | 25/31 | 2.57 | 12.20% | 5.69 |
| PC251502 | HEVC | 25/31 | 4.14 | 5.68% | 8.59 |
| PC251503 | HEVC | 31/31 | 3.03 | 3.40% | 7.61 |

Measurements use native luma, without display conversion. Every eighth
frame from 0 through 240 supplies 35 eight-row averages at y=320…599.
The strongest four-pixel drop near the left post locates the edge in
each strip. Median flanks estimate the step. The method rejects contrast
below 32/255 and ambiguous crossings. Cycling lights sometimes obscure
the edge, so at least 18 valid strips are required per edge frame.
Overshoot is relative to the local step. Texture is the 512-square center
Laplacian RMS in 255-code units on all 31 frames. These are scene
measurements, not a calibrated lens resolution test.

### OM-Log400 across both codecs

PC251494 through PC251497 share mode code 16 and the Off filter triple
with PC251502 and PC251503. Measure the inner right rail in native luma.
Divide the transition width by the distance to the neighboring rail edge
to account for the approximate horizontal scale difference. Texture uses
the central patch of the glass and is also shown divided by its local
10th-to-90th-percentile contrast.

| Original | Nominal capture override | Usable edge frames | Edge width (px) | Width as % of rail spacing | Texture RMS | Texture per 100 contrast codes |
|---|---:|---:|---:|---:|---:|---:|
| PC251494 AVC | — | 17/31 | 4.33 | 10.89 | 5.65 | 5.29 |
| PC251495 AVC | — | 27/31 | 3.39 | 9.12 | 5.89 | 5.39 |
| PC251502 HEVC | — | 31/31 | 4.44 | 14.96 | 7.33 | 6.28 |
| PC251496 AVC | 50 fps | 31/31 | 3.83 | 9.99 | 6.51 | 5.92 |
| PC251497 AVC | 50 fps | 12/31 | 3.11 | 8.22 | 5.79 | 5.25 |
| PC251503 HEVC | 50 fps | 31/31 | 4.59 | 15.66 | 6.15 | 5.42 |

The 8-bit rail transitions are narrower in both cadence groups.
Normalized texture is lower in the two ordinary 8-bit takes and overlaps
at the 50 fps capture setting. The moving glitter, focus, view angle and
BT.709 or BT.2020 signaling can differ between takes. Run
`python3 edge_response.py --matched-log "$MEDIA"` to repeat the comparison.

### Same-pixel control

Both Main 10 originals were decoded and encoded as full-range AVC at
the same resolution and cadence, retaining BT.2020 tags. Resulting video
payload rates were 99.67 and 99.27 Mbps. In paired frames the median
width increased 0.039 px for PC251502 and 0.002 px for PC251503.
Overshoot changed +0.009 and +0.082 percentage points. Center texture
increased 0.203 and 0.420. Compression can introduce detail-like noise.
This desktop transcode tests one additional conversion after HEVC
compression. It cannot reproduce the sensor, ISP or camera AVC encoder.

Run from devkit/om-cine with PyAV, NumPy, FFmpeg and ffprobe. Set MEDIA
to the folder containing the unmodified camera originals.

```sh
controls=$(mktemp -d)
for n in 1502 1503; do
  ffmpeg -n -i "$MEDIA/PC25$n.MOV" -map 0:v:0 -t 11.5115 \
    -vf 'scale=in_range=full:out_range=full,format=yuv420p' \
    -c:v libx264 -preset fast -threads 5 -b:v 100M -color_range pc \
    -color_primaries bt2020 -color_trc bt2020-10 -colorspace bt2020nc \
    -an "$controls/PC25$n-control.mp4"
done
python3 edge_response.py "$MEDIA" --controls "$controls"
python3 packet_audit.py "$MEDIA"/PC25{1490,1491,1494,1495,1496,1497,1498,1499,1502,1503}.MOV
```

All ten MOVs had regular presentation intervals at 24000/1001 fps
after reordering video packets. The [S&Q metadata replay](../../research/notes/2026-12-29-original-movie-capture-cadence.md)
identifies five nominal 50 fps captures among these files. Payload averages were 96.80–100.69 Mbps
for AVC and 72.94–73.07 Mbps for HEVC. The initial coded VUI indicated
full range and primaries/transfer/matrix 1/1/1 or 9/14/9 respectively.
No matching container color box was found by clip.py. FFmpeg reported
a missing referenced chapter track. Video timing does not rule out
duplicated pixels or identify sensor capture speed.

## Firmware-driven controls

The original preview read 904+k as sharpness. In the tested bank this
is a zero-valued stock slider. The film's own signed sharpness comes from
LOOKS record +52, copied by pf_bt to active slot +54. The new renderer
uses the latter and logs both. Portra 400 reads −1 and Ektar 100 reads
+1. White balance shift uses +26/+27 when (+25 & 0x81) equals 1.
Portra reads (+1,+1), Ektar (−1,0). This applies a host approximation
to already-developed footage. It does not change the camera WB mode.
The 0x603e767f sharpness site was not observed in the three short film
runs. Slot contents alone do not demonstrate a camera-side effect.

### Noise Filter Off and High

Use the matching LOOKS and CURVES files with the [movie lab](MOVIE-RESULTS.md).
Each plan changes only film 1's Noise Filter in the temporary card copy
and recomputes the associated file and record checksums. The source card
remains unchanged. Host grading is disabled. The host codec stays HEVC.

```sh
for plan in noise-avc-off noise-avc-high noise-hevc-off noise-hevc-high; do
  node live.mjs "$EMU" input.mp4 "run-$plan" "$plan.json" || exit 1
done
python3 verify_noise.py .
node native-stages.mjs "$EMU" run-noise-*/pipeline.json
```

Each REC observed key 0x9719 once at s_nr, returning to 0x603c803f.
At 0x603c8044 the signed value was −2 for Off and +1 for High.
The buffer at 0x603c8050 held three signed halfwords at offsets
52/54/56, respectively [−2,−2,1] and [1,−2,1] under both codec settings.
The latter two fields are consistent with bounds. None of the 30 center
digests changed in either comparison. The [dispatch trace](../../research/notes/2026-12-25-movie-noise-filter-command-trace.md) follows the same fields into command 16 on queue 0x2001. All four zero replies came from the [emulator stand-in](../../research/notes/2026-12-25-movie-command-reply-and-decoder.md). The stock command decoder ran separately. A [separate stock wrapper test](../../research/notes/2026-12-25-movie-filter-packet-second-task.md) confirmed that MVR_MOVIE receives the signed value at offset 160 in synthetic states. Its effect on recorded pixels remains unknown. Noise filtering remains unmodeled.

For a camera comparison, lock focus, exposure, white balance and framing
on a static scene with a slanted edge and low-contrast texture. Include
a frame border reference. Record both codecs with the same supported
settings and change just one control per pair. Confirm matched field of
view before comparing local edge widths. The post coordinates in
edge_response.py apply only to the supplied ornament scene.

The [selector replay](../../research/notes/2026-12-25-movie-selector-replay-after-packet-copy.md) uses four booted settings in the isolated receiver. Off and High produced the same four downstream arguments. This leaves other consumers of the packet untested.

### Sharp Off and +2

Copy `pipe-avc.json` and `pipe1.json` twice each. Use the compiled
`movie-dial` image, remove `dialControl`, and set `sharpnessTrial` to −5
or 2. Enable `movieQueueProbe`, use `retainRange: "standard"` for HEVC,
and use `codec: "h264"` and `retainRange: false` for AVC. Run the same
input for all four plans, with output directories `sharpness-0-off`,
`sharpness-0-high`, `sharpness-1-off`, and `sharpness-1-high`.

`verify_noise.py --sharpness` checks that the active value holds through
standby and compares both start payloads and all 30 display-center digests
within each codec. All four passed. The
[stock dispatch replay](../../research/notes/2026-12-29-movie-development-gates-and-gain.md)
checks both caller paths through development setup. An outer descriptor
determines admission, and a separate request field determines whether
the gain is written. The live AVC and HEVC probes reached neither
decision during the packaged takes.

## Codec-dependent geometry candidate

The [stock selector replay](../../research/notes/2026-12-27-movie-codec-geometry.md)
provides a specific mechanism to test for 8-bit softness. At synthetic
kind 10 and rate-like input 24 the AVC request was 3968×2214 and HEVC
was 5248×2984. At 31 both selected 3968×2214. A change in sampling
or rescaling could affect texture independently of edge overshoot.
We have no trace tying these inputs to the supplied clips. For a
matched chart comparison, include both 24 and 50 or 60 fps where
available, keeping shutter time, illumination and exposure fixed.
