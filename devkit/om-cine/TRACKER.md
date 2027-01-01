# OM-Cine development tracker

[Draft PR #1](https://github.com/Don-Tat/om-cine/pull/1) · [Run the experiments](README.md)

| Milestone | Status | Evidence or next check |
| --- | --- | --- |
| Native Movie film picker | Verified in E147 | Picture Mode events and active slots checked for the tested films |
| Stop and return to standby | Verified in scripted REC | One start and one stop per take, followed by at least two seconds of observation |
| Creative Dial | Passed | Native MONO, COLOR Ektar 100, ART Portra 400 in the saved settings test |
| Multi-clip session | Passed | Three independently decoded HEVC Main 10 movies, 50 frames each, one boot |
| Virtual card retention | Passed | Three numbered movies verified against the cumulative snapshot, eight intermediate writes per take |
| One-minute native UI recording | Passed | Separate 60.56-second REC intervals for AVC and HEVC Main 10. Both retained Portra 400 and decoded 900 host frames at 15 fps from looped sources. |
| Native color record replay | Emulator | Portra 400 and Ektar 100 produced matching isolated color records across codecs. Portra kept its record through both minute tests. [Color stage details](../../research/notes/2026-12-28-movie-color-records.md) |
| Persistent dial assignments | Passed via firmware settings API | Two fresh processes recalled both films from virtual NVRAM. Verified Ektar 100 recording on COLOR. Native assignment menu entry remains untested. |
| HEVC and COLOR | Emulator experiment passed | The [one-byte range trial](MOVIE-RESULTS.md#standard-picture-modes-through-the-hevc-menu) uses the native Video Codec and Movie Picture Mode menus. Same as Camera, OM-Log400 and HLG work in the menu. Natural, Muted and Portra have separate REC tests. |
| Movie pixel response | Host model only | 0 of 30 center samples differed without grading, 30 of 30 with the firmware-driven preview. Native recording remains unverified. |
| Camera codec selection | Estimate verified | 100 Mbps AVC and 75 Mbps HEVC at choice 9. Hardware encoder output remains unverified. |
| Noise Filter during REC | Emulator setting verified | [Off and High reached a signed field on AVC and HEVC](DETAIL.md). Pixel impact unproven. |
| 8-bit softness | Camera originals and emulator controls | Six OM-Log400 takes show narrower 8-bit edges and generally lower normalized texture. Sharp Off and +2 produced identical start payloads within each codec. [Measurements](DETAIL.md) |
| Open gate | Emulator input submission | Both codecs queued [3840×2880 input](CAMERA-MODES.md) for the encoder. 5184×3888 reached the sender. Full-ring rejection, cleanup and reuse passed with an emulator guard. Sensor readout, native buffer capacity and encoded output remain open. |
| Sensor mode selection | Emulator profile and device configuration replay | [Both stock builders](CAMERA-MODES.md#sensor-mode-request) copied and overlaid five profiles. Booted UHD controls reached the recorder start. The sensor request, its selected profile and active height remain unverified in normal UHD REC. |
| Sensor logging package | Local camera test pending | [Package B](CAMERA-TEST.md) passed the seven profile fixtures and exported the wrapped records through CADLOG after release in Photo mode. The emulator supplied the Movie lookup inputs. |

See also [OM-3 originals, native mode trials and 16-bit rendering](MOVIE-RESULTS.md).

The session test uses an 8-bit SDR input and host grading and encoding. The camera emulator handles controls, movie timing and live preview. Clean clips are saved through a detached virtual card. No physical camera tests were performed.

## Endurance runs

The five-minute runs use a synthetic moving bar and a fresh virtual card per codec. They exercise continuous host encoding, recoverable MP4 fragments and card readback. They do not measure physical card bandwidth, thermal limits, or five minutes of camera firmware activity.

| Host codec | Duration | Frames | Verified intermediate writes | Result |
| --- | ---: | ---: | ---: | --- |
| HEVC Main 10 | 300 s | 4,500 | 97 | Passed |
| H.264 High | 300 s | 4,500 | 101 | Passed |

Both completed at 640×360 and 15 fps with a full independent decode. The last intermediate checkpoint in each run contained 4,410 frames. Finalization retained all 4,500. Intermediate counts depend on scheduling. Automated checks passed for 10 Node tests and 26 Python tests.
