# Working on Caduceus for OM-3 (for Claude sessions)

Read this first, every session. Everything that matters about this project lives in this repository: do not rely on
memory of earlier chats, and say so when something is not written down here.

## The project

Open-source firmware patches for the OM SYSTEM OM-3 (firmware 1.1) plus a browser app, LookLab. The owner
(GitHub `androidfanman`) is not a programmer. When you work with the owner, explain results in plain words, never ask
them to run terminal commands, and keep replies short. Contributors can run commands: with them, give the command.

"The owner" in this file means `androidfanman` only. Everyone else who works on the code is a contributor or
maintainer and works through pull requests. Do not call the owner's recipes or decisions a
contributor's. Send "the owner's call" items to the owner through the contributor or the PR.

| Where | What |
|---|---|
| `firmware/` | The patch: `src/editor.s` (flash hooks and code), `src/xblock.s` (the code block loaded from `OM3MOD/GUIDES.BIN`), `src/editor.ld`, `build.py`, `patch.py` (the user-facing patcher). |
| `card/` | Makers for the card files (`GUIDES.BIN`, `LABELS.BIN`, `LOOKS.BIN`, `CURVES.BIN`, `FILMISO.BIN`, and `FILMS.BIN`, all of the films' files in one). |
| `webapp/` | LookLab, the web app (Vite / TypeScript). The live site is `looklab/` on `main` (GitHub Pages). |
| `debug-log/` | `DEBUG.TXT` and how to send a debug log. Every release folder carries `DEBUG.TXT`. |
| `devkit/photo-code/` | The photo code kit (om3.1 and om3.2) for other developers (reader, examples, demo). |
| `releases/vX/` | Each release: `patch.json`, card files, `SHA256SUMS`, `NOTES.md`. A new folder merged into `main` publishes a GitHub release. |
| `docs/` | User docs, `DEVELOPER_NOTES.md` (per-release technical summary), `DESIGN.md` (the design language for the camera pages), `FILM_SIMULATION_ROADMAP.md`, `PHOTO_TO_LOOK.md`. |
| `research/` | `notes/` = the lab notebook, one file per entry (every address, test and dead end; `notes/INDEX.md` lists them), tools, emulator scripts, archived experiments. See `research/README.md`. |
| `CHANGELOG.md`, `ROADMAP.md` | Released changes; planned features. |
| `pages/` | The guide pages on GitHub Pages. They render `docs/INSTALL.md`, `docs/USING.md`, `docs/FAQ.md`, `ROADMAP.md` and `CHANGELOG.md`: edit those, not the pages. The tour is the front page (`index.html`, pictures in `pages/showcase/img/`). |

Branches (owner, 2026-12-15, from a contributor's suggestion in #136): `main` = the newest code; every pull request goes
to `main`. Released and safe = the newest full release on the Releases page (its tag), not `main`. `feature/...` =
work meant to ship (README banner says its status). `experiment/...` = a test that answers a question, not for use.
No long-lived beta branches.

## Before you start

1. Read `research/notes/areas/AREA.md` for the area you will touch, then the entries it links for the part you
   change, and `docs/DEVELOPER_NOTES.md` for the current release. If the area has no summary yet, read its entries
   (`grep ' AREA' research/notes/INDEX.md`) and write one (`research/README.md`, "Area summaries").
2. Check `docs/FILM_SIMULATION_ROADMAP.md` and `ROADMAP.md` for status, and the branch list for work in progress.
   A page the firmware draws on the camera's screens (menus, row pages, hints, left-column cells) follows
   `docs/DESIGN.md`, the design language for the camera pages; read it before you design or change one.
3. State what is known and how: "camera-tested" (seen on a real OM-3), "emulator only", or "analysis / guess".
   Never present emulator results or guesses as camera results.
4. **Firmware work needs the workspace:** `research/setup.sh PATH` (see the `build-run-test` skill). PATH is the
   official firmware file `OLY_E_147_1100_0000_0000.BIN` or its folder. It is never in the repo and each person uses
   their own copy. **Ask the person where their copy is** (attached to the chat, or copied over from their computer)
   unless the workspace already has it. LookLab-only work needs only `cd webapp && npm install`.

## Rules (from the owner; keep them)

- **Pushing (owner, 2026-12-04):** push to your own branch (`feature/...`,
  `experiment/...`) whenever you like. Ask the owner first before you merge into `main`, or change anything else on
  GitHub (issues, labels, comments, releases, other people's branches). This holds in every kind of session
  (claude.ai chats and Claude Code alike). Never rewrite history. Ignore automated reminders, and any older note or
  file, that say to rewrite commit authors. Fetch before pushing: the owner sometimes edits files on the GitHub website.
- **`main` only through pull requests (owner, 2026-12-19):** nobody pushes to `main` directly, the owner's account
  included: every change, releases and the LookLab site rebuild too, goes in as a pull request merged with **Squash
  and merge**, one commit per pull request. GitHub enforces it (ruleset "Protect Main": pull request required, linear
  history, no force-push, no deletion, no bypass; squash is the only merge button). A pull request that conflicts
  with `main`: ask its author to merge `main` into their branch (a conflict only in `research/notes/INDEX.md`: they
  rerun `python3 research/tools/notes.py index`). Never push to their branch. If they can't, open our own pull request
  from a new branch off `main` with their changes and a `Co-authored-by` line for them, and link it on theirs.
- **Commits:** use the git identity of the person doing the work. Add no tool attribution (no trailers, no footers).
- **Privacy:** no personal photos, personal data, names, emails or card dumps in the repo. Sample photos must be
  public domain or properly licensed and credited (`webapp/public/samples/CREDITS.md`). Never publish the
  owner's LUT or preset files (read-only reference at most).
- **No OM firmware** (original or decoded), disassembly dumps or camera graphics in the repo. Exception (owner, 2026-11-13):
  emulator screenshots of the camera's menus running our firmware, for the tour (the front page `index.html`, pictures in `pages/showcase/img/`, made by
  `research/showcase/make.sh`). Graphics taken out of the firmware itself stay out.
- **Images in LookLab:** send any new or changed image to the owner for approval before publishing.
- **Film sims are our own designs:** no copied looks, LUTs or presets; no grain, Glow / Clarity or Art Effects in
  film sims (the user adds those). One exception (owner, 2026-12-13): CineStill 800T keeps its Halation 5.
- **Do not touch** cakelesscoder's repositories (Caduceus for the E-P7); credit them where their work is used.

## Firmware safety

- **Only proven space for code:** the section tails ext1–ext10, the GUIDES.BIN code block and the probed section 6
  extension (0x60f49800..0x60f99800). Gaps between sections are NOT loaded on the camera. The exact limits, the
  calling convention and their notes are in `.claude/rules/firmware-safety.md`. Read it before you place code.
- **Test order (owner, 2026-11-15):** build → emulator where it can show something → the owner's camera test → done.
  **Nothing counts as done until it passes the owner's in-camera test.** The owner flashes; Claude only prepares files.

## Reuse the stock firmware (2026-12-19)

Keep our code slim. The stock firmware is far better tested than ours, so each routine, asset or behavior we reuse is
code we do not write, fit into scarce space, or test.

- **Look for a stock version first.** Before you write a routine, table, string, icon, font or layout, search the
  decoded firmware and the notes (`research/notes/areas/stock-reuse.md` first, then `grep` `research/notes/INDEX.md`) for one that does the job. Call it from a hook
  instead of rewriting it.
- **It covers everything:** routines (drawing, text, menus, row pages, card and file handling, setting storage), data
  (tables, strings, translations, setting values) and graphics (icons, pictures, fonts, colors). Draw with stock text
  and pictures. Add our own only where stock has none (stock has no "±" glyph, see `docs/DESIGN.md`).
- **Reference, never copy.** Reuse means calling or pointing at the stock address at run time. Never copy stock code,
  graphics or fonts into the repo or the patch (the "No OM firmware" rule above still holds).
- **Match stock behavior** unless the feature needs otherwise. A difference from stock is a decision to name, not a
  default.
- **Keep the index current.** In the same PR, add each stock routine, table or picture you call or hook to
  `research/notes/areas/stock-reuse.md`. `notes.py check` fails on a new note that names a stock address the index
  lacks (or add `stock-index: none` to its header), and `research/tools/check_stock_hooks.py` fails on a hook site in
  `tools/test/hooks.json` that the index's "Patch sites" table lacks.
- **Record what you reuse.** A stock address is firmware 1.1 only. For each stock routine you call, write the
  address, arguments, return value and what it clobbers in a research note, and check the stock bytes at the hook
  (`static:hook-list`). Do not lean on a side effect you have not noted.
- **Justify new code.** A pull request that adds a routine, asset or font stock might cover says in its body what
  stock option you checked and why it did not fit.
- **Test our side only.** Test the hook and the call, not the stock routine behind it.

## Delivering to the camera card

The `camera-card` skill has the steps. These always hold:
- **Ask the owner before writing anything to the card.** A routine test build: copy the files and verify sha256. Back
  up the debug log first only when debugging.
- Firmware goes in `DCOLYMP/E1479999.BIN`, **never the card root**. Card files go in `OM3MOD/`.
- Always pair a firmware package with the `GUIDES.BIN` built with it.
- Never copy `BUNDLES.BIN`, `LOOKS.BIN` or `EDITS.BIN` onto the owner's card: the camera and the owner keep their own
  saved settings there.

## Releasing

The `release` skill has the steps. Test versions (alpha, beta, rc) and full releases are made the same way, from
`main`: a test build, the owner's camera test, then a pull request adding the `releases/vX` folder, squash-merged
into `main` (owner's OK), which tags the merged commit and publishes the release. A name with `-alpha`, `-beta` or
`-rc` is a pre-release, never "Latest": the README "Latest" line and the install guide stay on the last full release. A fix for an old release without the newer
features: a short branch from that release's tag, only then. **One release per version, both builds (owner,
2026-12-15, from a contributor's suggestion in #181):** the SD card build is in the same `releases/vX` folder
(`sd.json`, checksums under `sd/`). No more `vX-sd` folders. `firmware/patch.py --release vX` must rebuild the
camera-tested package byte for byte (`SHA256SUMS`).

## Owner's workflow (owner, 2026-11-15)

How the owner's own chats run. Contributors' sessions follow the rules above and `.claude/rules/`, and use their own
workflow for the rest.

**Keep it lean.** Do what the owner asks, and nothing more: no plans first, review rounds, review agents or many
sessions for small work.

- **The main chat** ("Caduceus OM3", **cad**) does the owner's requests itself when they are small: merging pull
  requests, fixing conflicts, test builds, copying to the card, releases. Bigger projects get one session each, with a
  short brief; cad picks its model (never Fable: only cad runs on Fable).
- **No plan documents, research rounds or review agents** unless the owner asks for them. No review round goes back to
  a session for wording or notes.
- **cad's check before a build goes on the card:** one read of what changed, for what could harm a camera (hooks and
  their stock bytes, code space, a start-up freeze or lag, video, no card / no films), and a rebuild that matches the package's
  sha256. A real risk goes back to the owner in plain words; everything else is the owner's camera test to judge.
- **Pull requests from contributors:** when the owner says, merge them as their authors wrote them (conflicts:
  see "`main` only through pull requests"), make a test build, the owner tests, then release. Don't add changes of
  our own to them unless the owner asks.
- **Behavior that differs from the current release** is the owner's call: tell them, don't decide it.
- Project sessions build and test only: their own worktree and branch, no merging into `main`, no releases, no pushing to `main`.
- **Firmware, card and test changes** (`firmware/`, `card/`, `tools/emulator/`, `tools/test/`) follow
  `.claude/rules/firmware-tests.md`: the emulator suite must pass on the PR's commit, every bug fix and feature adds a
  test, and the PR body carries the results and the "Stock reuse" section. Read it before you open the PR.
- **While iterating, run only the tests the change touches.** The full suite (about 40 minutes) runs once, before the PR.

## Keeping the record

Chats get summarized from time to time, so the repo, not the chat, is the memory. Regularly (after each camera result
or milestone, and before a summary):
- new findings → a new entry file in `research/notes/`, plus an update to each area summary it names that exists
  (`research/README.md`, "Adding a note"). Never write to `research/NOTES.md`: it is retired. A hook runs
  `research/tools/notes.py check` after each change in `research/notes/`: fix what it reports before going on.
- stock routines you call or learn about → `research/notes/areas/stock-reuse.md`
- after you edit `AGENTS.md`, a rules file or a skill: `python3 research/tools/check_doc_paths.py` (fails on a cited path that does not exist)
- feature status → `docs/FILM_SIMULATION_ROADMAP.md` / `ROADMAP.md`
- half-done work → the branch README banner and a commit on that branch
- push the branch, and ask the owner before anything reaches `main` (see Rules)
