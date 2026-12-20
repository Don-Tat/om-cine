---
name: release
description: How to make a release of Caduceus for OM-3 or rebuild the published LookLab. Read before creating releases/vX, running tools/mkpatch.py, editing CHANGELOG.md for a release, or updating looklab/.
---

# Releasing

- Only a camera-tested build. Owner says when.
- `tools/mkpatch.py` makes `releases/vX/patch.json`. `firmware/patch.py --release vX` must rebuild the camera-tested package byte for byte (`SHA256SUMS`).
- Every release folder carries `DEBUG.TXT` (users linked to `releases/latest/download/DEBUG.TXT`).
- Update `CHANGELOG.md` (section plus "At a glance" row), `releases/README.md`, `README.md` "Latest" line, docs.
- `webapp/` changed: `make looklab` (rebuilds `looklab/` from `webapp/dist`, removes old asset JS and CSS). The rebuild reaches `main` through a pull request like any change.
- A new `releases/vX` folder merged into `main` publishes a GitHub release (`.github/workflows/releases.yml`). `main` takes no direct pushes: open a pull request with the folder and the docs, and squash-merge it only with the owner's OK. The release tags the merged commit; `patch.py --release` rebuilds from the tree, so the new commit id doesn't matter.
- Betas come from `main` too (owner, 2026-12-15): no `try/...` branch. Build `main`, the owner camera-tests it, then its `releases/vX-betaN` folder goes to `main`. Names with `-alpha`, `-beta` or `-rc` are published as pre-releases, never "Latest"; for a test version leave the `README.md` "Latest" line and the install guide on the last full release (add its `CHANGELOG.md` section and `releases/README.md` row as usual).
- Both builds in one release (owner, 2026-12-15, from v0.42): put the SD card build's `sd.json` in the same `releases/vX` folder, and its sums in `SHA256SUMS` with an `sd/` prefix (`sd/DCOLYMP/E1479999.BIN`, `sd/OM3MOD/CORE.BIN`, `sd/OM3MOD/CADUCEUS.BIN`, `sd/OM3MOD/SDFULL.BIN`); `static_check.py release-rebuild` rebuilds and checks both. No `vX-sd` folder. At the first such full release, point the SD card install steps in `README.md` and `docs/INSTALL.md` (they name `v0.41.1-sd` and "the newest SD card release") at the one release and its "Which build?" question.
