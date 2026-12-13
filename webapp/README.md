# LookLab: the Caduceus for OM-3 web app

A static web app for making, previewing and sharing the films of
[Caduceus for OM-3](https://github.com/androidfanman/caduceus-om3) (the creative profiles the camera lists as FILM
1–20). Everything runs in the browser: there is no backend, and no photo or look is ever uploaded. The live site is
`looklab/` in the repo root (GitHub Pages).

It started as the Caduceus Control Panel of [Caduceus for the E-P7](https://github.com/cakelesscoder/caduceus-ep7)
by cakelesscoder (Apache-2.0), which also gave it its tone model, preview and starter looks. Since 2026-11-09 it is
OM-3 only: the E-P7 side (its packs, `EP7MOD/LOOKS.BIN`, look codes and export targets) was removed. Use
cakelesscoder's own tool for the E-P7.

- **The list**: FILM 1–20 in camera order (positions in a bank of 4 × 5, `src/om3.ts`), then any number of films
  after them (21, 22, …: LookLab only, never in the card files; `more` in a list, a looks file and a share link).
  Drag, ↑ ↓ or Alt+↑/↓ move a film; × empties a place; right-click or Ctrl / ⌘ C, V copy and paste a film. An empty
  place offers a blank look, a film sim, a library look or a pasted link.
- **Editor**: Hue / Lightness / Saturation ±5 per colour, Tone (Highlights / Shadows / Midtones ±7, Blacks / Whites
  ±7), the camera's Contrast, Sharpness and Shading, a WB shift (±7), split toning (v0.26, `src/split.ts`) and the
  Extras: Noise Filter, Glow / Clarity, lens vignette correction and Grain. Names are up to 15 characters.
- **Lists**: named sets of films (localStorage `caduceus.om3.lists.v1`: `lists` the 20 of each, `more` the films
  after them; the looks from before lists are "Default"), with New list…, Save as…, Rename and Delete; the current
  list is the one being edited.
- **Library**: the sidebar's second tab (`src/library.ts`): our own film looks (`src/data/om3films.json`, made by
  `scripts/films.py` from hand-written recipes), the 20 defaults first, and your saved film sims; a click shows a
  film on the big photo.
- **Backup**: everything LookLab keeps in the browser (localStorage keys and IndexedDB, photos included) in one file
  (`src/backup.ts`).
- **Preview**: turns hue the OM-3 way (+ toward the clockwise neighbour) and includes Contrast, Sharpness, Shading,
  split toning and the grain (`research/grain/model.py`). Drag the line on the photo to compare before and after, or
  another film (Compare, with both films' settings side by side: `src/compare.ts`). Exposure (`src/exposure.ts`) is preview only. Raw photos are unpacked in a worker and the
  last five kept (`src/rawcache.ts`, `src/rawworker.ts`).
- **Open**: a `FILMS.BIN`, a `LOOKS.BIN`, a `CURVES.BIN`, a `FILMISO.BIN` or a looks file (`*.om3.json`).
- **Export**: for v0.41 or later one `FILMS.BIN` (looks, names, curves, grain, radius, Channel Swap, ISOs); for older firmware `LOOKS.BIN`, `CURVES.BIN` (for v0.28 or later), `FILMISO.BIN` (v0.41-beta8 – beta9) and `NAMES.BIN` (the names as pictures in the camera's label style) straight to the card
  (Chrome / Edge), as a card zip, or singly; a looks file; RapidRAW presets. "Firmware on the camera" picks the file
  layout (v0.26 adds split toning at record +53..+56).
- **Share**: a link to all films (`ob1_…`) or one (`op1_…`): base64url of the deflated JSON, in the URL fragment
  (never sent to the server). Opening such a link imports it.
- **Look format** (2026-11-09): every look in a link or a looks file starts with `"schema": "caduceus-om3-look/1"` and
  `"min_fw"` (the oldest Caduceus firmware that carries all its settings, e.g. `"0.26"` for split toning, `"0.26.1"`
  for a WB shift past ±5; the bank / file gets the newest of its looks'). `min_fw` is worked out from the settings when
  written and ignored when read (worked out again), so a hand-edited value can't mislead. Looks without the fields
  (older links and files) read as format 1. The number goes up only if a setting's meaning changes; a new setting is
  a new field, read as off / 0 from older looks. A higher format is refused with "reload the page to update".

| File | What |
|---|---|
| `src/main.ts`, `src/style.css` | UI |
| `src/om3.ts` | The bank, `LOOKS.BIN` read / write, converting looks, checks |
| `src/om3names.ts` | `NAMES.BIN` |
| `src/om3films.ts` | Film sims |
| `src/split.ts` | Split toning (same table as the firmware) |
| `src/pack.ts` | The look model and parsing |
| `src/preview.ts`, `src/tone.ts` | Approximate preview and its tone LUT |
| `src/convert.ts` | Make a film from your own .cube LUT or Lightroom preset (approximate, stays in the browser) |
| `src/curves.ts`, `src/curvesbin.ts` | Per-film R / G / B tone curves and Color Mix, and `CURVES.BIN` |
| `src/wheel.ts` | The color wheel's "Sat. All" (all 12 saturations together) |
| `src/history.ts` | Undo / redo |
| `src/recipe.ts` | Reads a readable recipe `.json` (photo code plus curves and Color Mix) |
| `src/saved.ts` | Your own saved film sims, kept in this browser (and Reset look back to one) |
| `src/library.ts` | The Library's sections, makers and order |
| `src/backup.ts` | Save backup / Import backup |
| `src/exposure.ts` | The preview's Exposure |
| `src/rawcache.ts`, `src/rawworker.ts` | Quicker raw photos: unpacked away from the page, the last few kept |
| `src/photos.ts`, `src/photostore.ts` | Your own photos in the preview, and keeping them for your next visit |
| `src/theme.css`, `src/fonts/` | Look of the tour and guide pages, and the self-hosted fonts |
| `src/reset.ts` | Reset a look to its library or film values |
| `src/rapidraw.ts`, `src/zip.ts`, `src/format.ts` | RapidRAW presets, zip, CRC-32 |
| `tests/` | `om3.test.ts` checks the `PROFILES.BIN` writer byte for byte against `card/mkprofiles.py` of this repo. `tone.test.ts` checks the tone model against the E-P7 tools when they are present (skipped in this repo) |
| `public/samples/` | Sample photos ([CREDITS.md](public/samples/CREDITS.md)) |

## Run it locally

Node 22 (20.19+ works):

```bash
cd webapp
npm ci
npm run dev        # http://localhost:5173
npm test
npm run build      # typecheck, then vite build: static site in dist/. `make looklab` copies it to ../looklab/
```

To publish: from the repo root, `make looklab` builds, copies `dist/` into `looklab/` and removes the old
`assets/index-*.js` and `index-*.css`.

## Self-host on a NAS (Docker)

The image is a two-stage build: Node builds the site, then plain `nginx:alpine` serves it on port **8080** as the
unprivileged `nginx` user. The same files are served at `/` and at `/caduceus/`. A health check is at `/healthz`.

```bash
cd webapp
docker compose up -d --build          # or: docker build -t caduceus-looks . && docker run -d -p 8080:8080 caduceus-looks
curl -fsS http://localhost:8080/healthz
```

`docker-compose.yml` runs the container read-only, with a tmpfs `/tmp`, all capabilities dropped and
`no-new-privileges`.

### Behind a tunnel at your own domain (e.g. Cloudflare Tunnel)

You don't need to open any port on the NAS:

1. In Cloudflare Zero Trust → Networks → Tunnels, create a tunnel and copy its token.
2. Add a public hostname for it. For the app on its own subdomain: `looks.example.com` → `http://caduceus-looks:8080`.
   For a sub-path: hostname `example.com`, path `caduceus*` → `http://caduceus-looks:8080`. The tunnel forwards
   `/caduceus/...` unchanged and the container serves the app there, so no rewrite is needed.
3. Uncomment the `cloudflared` service in `docker-compose.yml`, put `TUNNEL_TOKEN=...` in a `.env` file next to it,
   then run `docker compose up -d`. You can then remove the `ports:` mapping if only the tunnel should reach the app.

Any other reverse proxy (Caddy, Traefik, nginx, Tailscale Funnel) works the same way. Proxy to port 8080, and either
keep the `/caduceus/` prefix or strip it: both paths serve the app. The build uses relative URLs, so it also works
under any other sub-path if you serve `dist/` yourself. Share links are made from the page's own address
(`https://example.com/caduceus/#...`).

## Limits of the preview

The preview is a rough port of the desktop simulator, applied to finished JPEGs instead of RAW files. Use it for
the direction and relative strength of a look. Exact colours will differ from the camera. The grain is drawn a
little stronger than the full-size grain would look when scaled down, so you can still see it. Vignette and Art
Effects are not previewed. The tone is applied to luminance only, as a display-domain LUT after the base curve:
each display value goes through the camera's contrast-0 LUT -> the same LUT with the look's tone, which is a
bit-exact port of the firmware model from Caduceus for the E-P7 (`tools/ep7_tone_model.py` for H/S/M, `tools/ep7_tone.py` for Blacks/Whites;
`src/data/tone_hsm.json` was generated from that project's `tools/ep7_tone_model.py`. `npm run gen-library` regenerates it only with that checkout present).
