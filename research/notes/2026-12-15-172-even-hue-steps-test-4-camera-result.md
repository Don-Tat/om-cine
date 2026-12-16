---
date: 2026-12-15
status: camera-tested
areas: [tone-colour]
branch: feature/even-hue-steps
issues: [172]
---

## #172 test 4 on the camera: the three short settings now at 30; test 4's table is final
- Test 4 (bf1e8ede, table from test 3's RAW check) on the owner's camera; test 3's RAW photo PC159485 developed again
  in the camera (RAW Data Edit, Current), so the same picture as test 3's check (untouched patches moved 0.00).
- At +-5: Green Hue + 30.2 (test 3: 22.5), Blue-cyan Hue + 30.6 (26.6), Orange Hue - 31.2 (26.5), Yellow-green Hue +
  29.9 (29.4). Each landed within about 1 degree of the prediction from the per-1000 numbers (linear in raw). The other
  21 settings were 28.5..31.7 on test 3 and their raw moved 5 % or less.
- So all 12 colours, both directions: about 30 degrees at +-5 (6 a step), from 28..46 on the old flat 1000 a step.
  Measured as the mean of the largest turn in the full and the darker row of the fine target (LookLab degrees, the
  JPEG's Cb / Cr angle); a colour's own shades still differ (Blue-cyan + 23 on the bright row, 39 on the dark one).
