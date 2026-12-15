---
date: 2026-12-14
status: emulator
areas: [menus, split-tone]
branch: feature/hsl-bars
---

## The row pages drew the color wheel after Balance got it (emulator only, camera test pending)
- Camera: Corrections, Glow / Clarity, Halation and Film Grain showed the color wheel. Cause: the row pages run on
  Split toning's Balance footing (page 6 with `st_bal`, rowpages.s), and `sp_case1` asked for no wheel for every
  `st_bal` page. Giving Balance the wheel ([viewfinder entry](2026-12-14-viewfinder-layout-and-balance-wheel.md))
  gave it to them too. Now only the Split toning row keeps it (`hb_item` = `ST_IT`).
- Test `row-pages-ask-for-no-camera-wheel`: down every row, the display update asks for the wheel on two rows. On the
  build before the fix it asked on six.
