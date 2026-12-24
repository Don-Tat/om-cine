# OM-Cine development tracker

[Draft PR #1](https://github.com/Don-Tat/om-cine/pull/1) · [Run the experiments](README.md)

| Milestone | Status | Evidence or next check |
| --- | --- | --- |
| Native Movie film picker | Verified in E147 | Picture Mode events and active slots checked for the tested films |
| Stop and return to standby | Verified in scripted REC | One start and one stop per take, followed by at least two seconds of observation |
| Mapped Creative Dial | Simulated assignments | MONO recalls Ektar 100 and COLOR recalls Portra 400 through fixture settings |
| Multi-clip session | Passed | Three independently decoded HEVC Main 10 movies, 50 frames each, one boot |
| Virtual card retention | Passed | Three numbered movies verified against the cumulative snapshot, eight intermediate writes per take |
| Continuous native recording | Open | Extend the current 180-frame input limit with bounded streaming and run a full minute in the GUI |
| Persistent dial assignments | Open | Configure through the native assignment menu and confirm after reboot without fixtures |
| Camera encoder and open gate | Research only | Establish hardware encoder and sensor-mode evidence before making capability claims |

The session test uses an 8-bit SDR input and host grading and encoding. The camera emulator handles controls, movie timing and live preview. Clean clips are saved through a detached virtual card. No physical camera tests were performed.

## Endurance runs

The five-minute runs use a synthetic moving bar and a fresh virtual card per codec. They exercise continuous host encoding, recoverable MP4 fragments and card readback. They do not measure physical card bandwidth, thermal limits, or five minutes of camera firmware activity.

| Host codec | Duration | Frames | Verified intermediate writes | Result |
| --- | ---: | ---: | ---: | --- |
| HEVC Main 10 | 300 s | 4,500 | 97 | Passed |
| H.264 High | 300 s | 4,500 | 101 | Passed |

Both completed at 640×360 and 15 fps with a full independent decode. The last intermediate checkpoint in each run contained 4,410 frames. Finalization retained all 4,500. Intermediate counts depend on scheduling. Automated checks passed for 10 Node tests and 23 Python tests.
