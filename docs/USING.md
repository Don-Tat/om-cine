# Using Caduceus for OM-3

This page is for **v0.41.1**, the latest version. Not installed yet? Start with [Install](INSTALL.md).

> [!NOTE]
> Caduceus works on the **COLOR** profiles (COLOR 1–4) and your **films** (FILM 1–20). The Monochrome profiles keep
> the camera's own settings.

## In one minute

- Your films are ready as soon as you switch on (from v0.30; earlier versions loaded them at the first half-press).
- Turn the creative dial to **COLOR** and open **Picture Mode**. After COLOR 1–4 the list shows your films,
  **FILM 1–20**. Pick one: its name becomes the big title, and the shooting screen and viewfinder show it.
- Change anything on the rows below: the film changes at once, and so does live view (from v0.40-beta split toning,
  Split Tone Balance, the RGB curves and B/W too; before, they showed after a half-press).
- Your changes stay with that film, even after you switch the camera off.
- **Hold OK** on a film to put it back the way it was built.

<!-- picture: Picture Mode list with FILM 1 (Portra 400) selected -->

## Choosing a film

1. Turn the creative dial to **COLOR**.
2. Open **Picture Mode** (from the super control panel or the menu).
3. The top row lists **COLOR 1–4, then FILM 1–20**. Turn to the film you want.

Your films load from the camera's own memory as it starts. New card files (`FILMS.BIN`, or the older `LOOKS.BIN` and `CURVES.BIN`) are read at
the first half-press. The camera remembers the film you were on when you switch it off.

What each of the 20 film sims looks like: [the film sims](../README.md#the-20-film-sims).

From v0.40-alpha Picture Mode stays open 30 s when you leave it alone (8 s before); other screens still close after 8 s.

**Quicker:** on the super control panel, select the Picture Mode cell and turn a dial. It steps through COLOR 1–4, then
FILM 1–20.

<!-- picture: super control panel with the Picture Mode cell showing a film name -->

## Changing a film

The rows under Picture Mode change the film (or the COLOR) you're on, straight away:

| Row | What it does |
|---|---|
| **Tone Curve** (Highlight & Shadow) | A five-point tone curve, then a curve for each of red, green and blue. It opens on **Tone**, the five-point curve: the front dial picks a point, from black to white (Blacks, Shadows, Midtones, Highlights, Whites), and the rear dial moves it (−7 to +7). On Blacks and Whites plus lifts the blacks or brightens the whites, minus deepens or softens them. **INFO** steps on to **Red**, **Green** and **Blue**, which work the same way, and back to Tone; the colour curves are for photos only. Until the next release the red, green and blue curves had their own **RGB** row, and INFO stepped the five-point curve through Sh / Hi, Mid and Blk / Wht pages. |
| **Color wheel (HSL)** | The colour wheel: change each colour's saturation, hue and brightness, and split toning (see below). |
| **Split toning** | From v0.41: its own row. A bar for the tint's colour, **Shadows**, **Balance** and **Highlights**; **INFO** steps them. Shadows and Highlights each tint the dark or the bright parts toward one colour (front dial: the colour, rear dial: the strength, 0 to 10, 0 = off). On **Balance** the rear dial moves where the two meet (−5 to +5). |
| **Color Mix** | Red, green and blue as dots on a ring: the rear dial makes the chosen colour stronger or weaker (Sat), the front dial turns it toward its neighbour (Hue), −7 to +7; **INFO** picks the colour. Greys stay grey. Photos only. |
| **Channel Swap** | From v0.41: Off, R-G, G-B, R-B, GBR or BRG. Swaps the camera's colour channels before the film's Color Mix, for false-colour looks such as infrared film (with R-G, green leaves turn red). In test builds after v0.41.1 also black and white: B&W, B&W Yellow, Orange, Red and Green. Photos only. See [Channel Swap](#channel-swap-from-v041). |
| **WB Compensation** | Shifts the colour balance: A–B (amber to blue) and G–M (green to magenta), −7 to +7. It is the camera's own WB compensation for the film's white balance mode, so the super control panel's White Balance screen shows the same value. Press **OK** to open the camera's own grid; **MENU** or **OK** brings you back. |
| **Contrast** | The camera's own contrast. |
| **Sharpness** | −5 = off, −4 to −1 softer, 0 the camera's normal, +1 and +2 crisper. |
| **Corrections** | One page, two values. **Noise Filter** (front dial): Off, Low, Std or High. On a COLOR without a film, a "*" shows when it differs from the camera's own Noise Filter setting. **Vignette** (rear dial): Off = the lens's natural darker corners, On = the camera corrects them. Until the next release each had its own row. |
| **Shading** | The camera's own Shading setting, −5 to +5: darker or lighter corners, as an effect. |
| **Glow / Clarity** | One page, one value (either dial). +1 to +5 adds Clarity (crisper local contrast). −1 to −5 adds a soft glow. Both show in live view. 0 = off. Until the next release the signs were the other way round; saved settings keep their look. |
| **Halation** | One page, two values. **Strength** (rear dial), 0 to 5: a red-orange glow around bright lights, as on cinema film (CineStill). Works with or without Glow; fades out in bright daylight scenes. The halo fades away from the light. Saving takes a little longer with it on (much less since v0.30.3, and less again since v0.40-beta3). **Radius** (front dial): Tight, Medium or Wide, how far the glow spreads (about 32, 64 and 128 pixels). Each film keeps its own. Until the next release Radius had its own row and a fourth setting, Bloom; a film set to Bloom now uses Medium. |
| **Film Grain** | One page, two values. **Strength** (rear dial): our own colour grain, Off and 1 to 5 (a film's Low / Med / High become 2 / 3 / 5); highlights stay white and Halation keeps its glow. Added in colour, with no extra wait after the photo. **Size** (front dial): Fine, Medium or Coarse. Until the next release Size had its own row. |
| **Border** | −5 to +5, the same width on every side: minus is black, plus is white, 0 is off. JPEG only: the photo keeps its size and the border covers its outer edge; RAW is untouched. From v0.41 live view shows the whole band, on the rear screen and in the viewfinder, and on the COLOR / FILM pages; the grid stops at it. Not in video. |

The rows come five to a page in the order of Lightroom's and Camera Raw's panels: white balance and tone, then the
curves and colour, then detail and lens, then the effects and the border. The 20 film sims have their own Color Mix and RGB
curves once the camera has taken `CURVES.BIN` (from v0.30); changing them on a film gives it a "*" like any other row.

<!-- picture: the Picture Mode rows for one film -->

## The colour wheel (HSL)

1. Go to the **color wheel** row and open it.
2. The **H / S / L bar** under the wheel shows the chosen colour's **Hue**, **Saturation** and **Lightness** together.
   It opens on **Hue**; **INFO** steps Hue → Saturation → Lightness.
3. The **front dial** picks the colour, the **rear dial** sets the value.

The 12 colours run clockwise from Yellow at 12 o'clock: Yellow, Orange, Orange-red, Red, Magenta, Violet, Blue,
Blue-cyan, Cyan, Green-cyan, Green, Yellow-green.

- **Hue**, −5 to +5: plus turns a colour toward its clockwise neighbour (Yellow toward Orange).
- **Lightness**, −5 to +5: makes that colour darker or brighter.

**Split toning** has its own row under the wheel (from v0.41; before, the wheel's Shadows and Highlights pages). For a
classic split tone use both: for example blue shadows and orange highlights.

<!-- picture: the colour wheel with its H / S / L bar; the Split toning row -->

## Your changes are kept

- Change a film and the change stays: switch to another film and back, or switch the camera off and on, and it's
  still there. COLOR 1–4 keep their own changes the same way.
- The camera saves your changes in its own memory when you go back to shooting and when you switch off.
- A **`*`** after a name means it's changed: after FILM n, something differs from how the film was built; after
  COLOR n, something differs from the camera's factory settings. A row with its own `*` is one of the changes.

**To start over:**

- **Hold OK on a film** in the Picture Mode list: the film goes back to how it was built.
- **Hold OK on COLOR n:** that COLOR goes back to the camera's factory settings.
- **Hold OK on the Tone Curve row:** Tone, Red, Green and Blue all go back together, whichever of the four is open.

## Buttons and the Creative Dial

Both are in the camera's **Button Function** menu, with the other buttons.

- **Arrow keys:** set the arrow pad (✥) to **Direct Function**. Then ▲ ◀ ▶ ▼ each have their own row: pick any function
  for each.
- **Delete button** (v0.29.3): its row (the trash can, after ▼) takes any function Fn can, in photo and video mode.
  Playback still erases with it; Off keeps it as before.
- **Creative Dial:** the rows **CRT, ART, COLOR and MONO** are the four positions of the front dial. Set each to
  **Normal** (its usual mode), **CRT**, **ART**, **COLOR** or **MONO**.
- **A film per position:** every position set to COLOR remembers the COLOR 1–4 or FILM 1–20 you pick while the dial is
  on it. Set all four to COLOR and you have four films on the dial.
- When you switch the camera on, your films are ready and the dial position's setting is in effect.

## The film's white balance

Each film and COLOR remembers the white balance mode you last used with it (any mode, Custom WB with its Kelvin), as it
keeps its HSL. Picking the film brings that mode back; one that never had its own gets Auto. The camera's own picture
modes (Natural, Vivid, ...) keep the white balance mode the last film left.

WB compensation (the A-B / G-M shift) is kept apart for films and for the camera's own picture modes. Each film and
COLOR has one shift of its own: on a film, the super control panel's White Balance screen shows the film's shift, a
change you make there goes into the film at once (it gets a "*"; resetting the film brings its own back), and your
photos use the film's shift in place of the camera's. Turn the Creative Dial to the camera's own picture modes and the
camera's own compensation is there, as you left it; a change there is the camera's and never reaches a film. No
half-press is needed in between. Set a film's shift in LookLab too.

## The film in your photos

Every JPEG taken on a FILM keeps the film in its EXIF: the name (Image Description, for example `FILM 9 Velvia 50`) and
the whole recipe as a short code in the User Comment: the film as it was set when you took the photo, with your
changes on the camera and the white balance. Open the JPEG in LookLab (**Open...**), or paste the
comment into **Open…**, and the film is added to your films. Photos on COLOR 1–4 with your own settings, CRT, ART
and MONO don't get one. From v0.40.3-beta playback shows each photo's own film, read from the photo (a photo taken
with no film shows "COLOR n").

## New films from LookLab

The [LookLab](https://androidfanman.github.io/caduceus-om3/looklab/) is a web page for making and changing films on your
computer, with a preview. It starts with the same 20 film sims.

1. Make or change your films in LookLab.
2. Under **Export › Firmware on the camera** choose **v0.41 or later (one FILMS.BIN)**.
3. **Save to card** (Chrome or Edge): it writes `OM3MOD/FILMS.BIN`, your films with their names, curves, grain,
   Halation Radius, Channel Swap and ISOs in one file. (Or download the card folder and copy it to the card.) Then
   switch on and half-press once.

The camera takes the card's films into its own memory when they differ from its own. Swapping cards swaps the films;
the same card again changes nothing. A film you changed in LookLab starts again as you built it there; the other films
keep the changes you made on the camera, and your selection and Extras stay. To put one film back as built, hold OK on
it in Picture Mode. (Older firmware reads the separate `LOOKS.BIN`, `NAMES.BIN`, `CURVES.BIN` and `FILMISO.BIN`: pick
its version under *Firmware on the camera*.)

More on LookLab: [how to use it](CONTROL_PANEL.md).

## Crop modes: XPan, 21:9 and 5:4 (v0.40-alpha)

Image Aspect has three more choices, on the super control panel and in the Image Aspect menus: **5:4**, **XPan**
(65:24, the panoramic film camera's shape) and **21:9**.

- **Photos:** JPEGs are saved at that shape: XPan 5184 × 1920, 21:9 5184 × 2224, 5:4 4864 × 3888. RAW keeps the whole
  sensor with the crop marked, as for the camera's own ratios.
- **Shooting:** live view shows the crop; the grid lines, the focus target and the histogram fit inside it, and a
  film's Border is drawn inside the crop.
- **Image review and playback** show XPan, 21:9 or 5:4 with the quality (for example LSF+RAW). A photo trimmed to one
  of those shapes in the camera gets the same label.
- **Switching on:** from v0.40-beta the crop is back as soon as the camera has started, with no half-press. (In
  v0.40-alpha the camera showed 16:9 or 4:3 until your first half-press.) The camera's green frame lines sit at the
  crop's edges.
- Photos only. LookLab previews the crops.

## Centre lines: Cross and Ticks (from v0.41)

Custom menu → **5. Grid/Other Displays** → **Grid Settings** → **Displayed Grid** has two more choices after the
camera's own: **Cross** (a line down the middle and one across) and **Ticks** (short marks at the middle of each edge
and a small cross in the centre, so the picture stays clear). They help keep the horizon level and split a photo into
two halves, and in XPan, 21:9 and 5:4 they sit inside the crop. With a film's Border on, Ticks shows only its centre
cross beside the frame. Like the camera's own grids, they also show in video.

## Choosing what the shooting screen shows (v0.40-beta)

Custom menu → **4. Information** → **Camera Info Settings** → **Information 1**, **2** or **3** (press ▶): after the
camera's own four rows come 18 tick rows (Shooting Mode, Shutter Speed, Aperture Value, Exposure Comp., Exposure Level
Meter, ISO, WB, Picture Mode, Image Stabilizer, AF Mode, Subject Detection, Drive Mode, Metering, Image Aspect, Record
Mode, Remaining Files, Remaining Movie Time, Touch screen; Exposure Level Meter, Subject Detection and Image Aspect from
v0.40-beta2). Remaining Files is the number of photos left; Remaining Movie Time is the video time left beside it, such
as [10:45] (its own row from test build rt1; before, Remaining Files hid both). Untick a row and that item leaves that
display; INFO steps through your displays as before. Rear screen only, from the first
half-press after switch-on; the viewfinder, video and playback are unchanged.

The camera's **Firmware Version** page (wrench tab, page 6) shows Caduceus's version under OM's.

## Film Rolls

> [!NOTE]
> **Not in v0.41.** Film Rolls is being reworked; it was in the v0.41-beta2 to beta4 test versions. This section is
> kept for when it comes back.

Shoot like a roll of film: pick a film and a length (24, 36 or 72 exposures). The roll keeps that film and its ISO
until you've shot it and wound it back, and you only see the photos after the rewind.

**Turning it on:** copy the release's `FILMROLL` folder into `OM3MOD` on the card (`FILMROLL.BIN`, `ROLLART.BIN`,
`SCREENS.BIN`, `WINDOW.BIN`). The camera reads it at the first half-press. A card without it is a normal camera.

**Loading a roll**

1. Press **OK**, then **OK** again: Picture Mode opens on the film selection row.
2. Pick the film with **Left / Right** or the **front dial**.
3. Turn the **rear dial** for the length: *No roll*, 24, 36 or 72 exposures. The canister on the right shows the film,
   its ISO and the length.
4. Leave Picture Mode and shoot. The first photo starts the roll.

**During a roll**

- The film and the ISO stay the roll's: the film's box speed, never below 200 (COLOR 1–4: ISO 400). Picking another
  film is refused until the roll is out. The ISO you had before (ISO Auto, say) comes back when the roll is out.
- The shooting screen's shots-remaining number counts the frames left on the roll.
- Playback and Image Review are off, as with film: no looking until the roll is developed. Image Review comes back
  as you had it after the rewind.
- A burst stops at the roll's last frame.
- Photos only: video is not counted and works as always.

**At the end of the roll**

- The shutter locks and a slip says so. Press **OK**: Picture Mode opens on the film selection row.
- Turn the **rear dial** to wind the roll back, two frames a click, with the rewind panel counting down. When it's
  wound back, the next click takes it out and picks the next length.
- You can wind a roll back before its end the same way.

**The roll log:** `OM3MOD/FILMROLL/ROLLS.TXT` lists every roll: its film, ISO, length, frames shot and the numbers of
its photos. The roll you're shooting is kept on the card (`ROLL.BIN`), so it survives switching off.

## A film's own ISO (Film ISO, from v0.41)

A film sim can have an ISO of its own, like a roll of film: ISO L80, L100, or 200 to 102400. While that film is the
Picture Mode, the camera holds its ISO in the photo modes (P, A, S, M, B and the custom modes): the ISO changes to it
when the Picture Mode screen closes, and turning ISO on the super control panel or the ISO screen leaves it there.
Pick a film without one, or take the card out, and the ISO you had before comes back. Video and S&Q are left alone.
A mode that doesn't allow the film's ISO (the camera refuses it) keeps its own until the mode or film changes.

The ISO is chosen for each film in LookLab and saved to the card with the films (in `FILMS.BIN` from v0.41,
`FILMISO.BIN` before); the code is `CODE.BIN` from the release (`ISOLOCK.BIN` up to v0.41-beta9). Without them the camera works as before. In LookLab,
pick the ISO in the film's Film ISO row and choose "v0.41 or later" under Export › Firmware on the camera.

## The Fn lever keeps Drive and Subject Detection (from v0.41)

Each position of the Fn lever remembers its own **Drive** mode and **Subject Detection**, as the camera already does
for the AF settings in mode2. Set them while the lever is on a position, any way you like (menu, super control panel,
a button, a custom mode); flip the lever and the other position's come back. Flipping the lever while the camera is
off works too: the right ones are there when it comes on, with no half-press needed.

**Per custom mode (from v0.41.1):** P, A, S, M and B share one set, and C1 to C5 each keep their own, as they do
for the films. A custom mode follows its Save Settings (Hold keeps lever changes made in it, Reset forgets them when
you leave it), and Assign › Set / Recall copy the lever's settings with the rest.

Photo modes only (P, A, S, M, B and the custom modes): in video and S&Q the lever does what the camera does. Nothing
happens with Fn Lever Function set to Off, or with the lever used as a power lever. A Drive mode the shooting mode
doesn't allow is left as it is. Nothing to put on the card: it's kept in the camera's memory.

## Peaking from the menu (from v0.41)

Two rows at the bottom of the camera's **MF Assist** page (AF tab › 7. MF › MF Assist) change how the peaking you
switch on with a button (a button set to **Peaking**) behaves:

- **Peaking at half-press:** **Off** (as the camera came), **Keep on** (peaking stays on while you half-press; it goes
  off for the shot and comes back after), or **Half-press only** (after the button, peaking shows only while you
  half-press).
- **Peaking stays on:** **On** brings the button's peaking back by itself after the menu, the control panel, the mode
  dial or a lens change; pressing the button again switches it off. With a manual lens (no contacts) it comes on at
  the first half-press after you switch the camera on. Photo modes only.

Press **OK** on a row to step to its next choice. While the first row is not Off and the button's peaking is on,
**PEAK** shows in the top row of the shooting screen. Both rows start Off, and the camera keeps your choices.

The rows work on the **button's** peaking only. The camera's own MF Assist › **Peaking** (peaking when you turn the
focus ring in manual focus) is not changed: with it On, the focus ring's peaking comes on by itself in MF and the
Peaking button switches it off. Set it to Off if you want the button and these rows to decide.

## Dial Swap: a button that swaps the dials (from v0.41)

**Dial Swap** is a new choice in every Button Function list (Custom Menu › Button Settings › Button Function), just
after Off. A press gives the front and rear dials the jobs you set for the Fn lever's position 2 in Custom Menu › Dial
Settings › Dial Function (each mode has its own); another press gives back position 1's. The dial marks on the
shooting screen move with it at once, as when you flip the lever.

- The lever wins: flipping the Fn lever ends a swap, so after a flip the dials always do what the lever says.
- With Fn Lever Function mode1 the button swaps whatever the lever chose; with mode2 or Off the button alone switches.
- Every power-on starts unswapped. Nothing to put on the card.

## A minimum shutter speed on a dial in A (from v0.41)

In A mode a dial can set the camera's own **ISO-A Lowest S/S** (Shooting Menu 1 › 3. ISO/Noise Reduction: the slowest
shutter speed Auto ISO lets A use before it raises the ISO). Choose **ISO-A Lowest S/S** for a dial in Custom Menu ›
Dial Settings › Dial Function › **A** (on either dial, on either Fn lever position; it moves with the lever and Dial
Swap like any other choice).

- Turn that dial to step the minimum in 1/3 steps from 60" to 1/8000. **Off** (the camera's "Auto", as it came) is one
  step below 60". From Off, a step toward faster speeds switches it on at the speed it last had (1/250 the first time);
  a step toward slower speeds while Off does nothing.
- While a dial has it, the shutter speed is lit with that dial's mark, so you can see which dial sets it. For about 2 s
  after a click, the minimum shows in the shutter speed's place, as S mode shows its speed; then the metered speed
  comes back, still lit.
- The exposure is the camera's own: with ISO Auto the camera keeps the shutter at or faster than the minimum and raises
  the ISO; once the ISO reaches its upper limit the shutter goes slower. With a fixed ISO, or a film with its own ISO
  (Film ISO), the minimum has no effect, as on the camera without Caduceus.
- P, S, M and video are unchanged. The camera keeps the value over power off.

## An ISO upper limit on a dial in A (from v0.41)

In A mode a dial can also set the camera's own **ISO-Auto upper limit** (Shooting Menu 1 › 3. ISO/Noise Reduction ›
ISO-A Upper/Default, the first number: the highest ISO Auto ISO may use). Choose **ISO-A Upper Limit** (the box says
"ISO Limit") for a dial in Custom Menu › Dial Settings › Dial Function › **A**, on either dial and lever position.

- Turn that dial to step the limit in 1/3 steps from ISO 200 to 102400. It stops at the ISO-A default (the second
  number), so the limit is never below it.
- While a dial has it, the ISO on the shooting screen is lit with that dial's mark. For about 2 s after a click, the
  limit shows in the ISO's place; then the ISO the camera picked comes back, still lit.
- Only with ISO Auto. Together with ISO-A Lowest S/S on the other dial: the shutter stays at or faster than the
  minimum while the ISO rises to the limit; past it, the shutter goes slower.

## Channel Swap (from v0.41)

The last row in COLOR 1–4 › Picture Mode, after Border: **Off**, **R-G**, **G-B**, **R-B**, **GBR** or **BRG**. It swaps
two of the camera's colour channels (or turns all three round) before the film's Color Mix, for false-colour looks
such as infrared film: with **R-G**, green leaves turn red and red things turn green. Greys stay grey.

- Each COLOR and film keeps its own. Photos only, like Color Mix; video is left alone.
- A film made in LookLab can carry its own swap (under Color Mix): picking the film sets the row. A swap you change on
  the camera stays until the film is picked again or the Mix row is reset.

**Black and white** (test builds after v0.41.1): after BRG come **B&W**, **B&W Yellow**, **B&W Orange**, **B&W Red** and
**B&W Green** (on the strip `B&W`, `BWY`, `BWO`, `BWR`, `BWG`), like the colour filters of the camera's Monochrome
mode. B&W keeps each colour's natural brightness; Yellow darkens blue skies a little, Orange more, Red a lot (lighter
skin and reds); Green lightens leaves and darkens reds.

- The film's Color Mix still works first, as a colour filter of your own; the curves, contrast and split toning (a
  warm or cool tint on the greys) work as usual. The colour wheel has no colour left to change.
- Halation glows grey and Film Grain is grey on a black and white film.
## The look in the photo's XMP (test builds after v0.41.1)

The camera writes the settings a JPEG was shot with on COLOR 1–4 into the photo's XMP (`cad:` fields: the film's
number and name, the three colour wheels as 12-number lists, tone, white balance, Glow / Clarity, Border, NR,
VigFix, Grain, Sharp, split toning, Halation, Tone Balance and the film's WB; the list is in `docs/FORMATS.md`, "XMP
fields"). Unlike the photo code, they are plain text, so photo apps that read XMP can show them, and they are there
for COLOR's own settings too. RAW files don't get them. LookLab's **Open…** takes such a photo. To see the fields in
exiftool by name:

```
exiftool -config docs/caduceus-xmp.config -XMP-cad:all photo.jpg
```

## Questions

See the [questions and answers](FAQ.md): no films in the list, settings that don't show in the photo, freezes, lost changes, video and more.

## The files on the card

From v0.29 the camera keeps your films, your changes and the Extras settings in its own memory, and Caduceus's code,
labels and guides are part of the firmware. The card only brings films in, in the `OM3MOD` folder at its top:

| File | What it is | Where it comes from |
|---|---|---|
| `FILMS.BIN` | From v0.41: the films and everything that goes with them in one file (`LOOKS.BIN`, `NAMES.BIN`, `CURVES.BIN`, `FILMISO.BIN` inside). The camera reads it first; a card without it works with the separate files as before | The release or LookLab |
| `CODE.BIN` | From v0.41: Film ISO's code (keep it with its firmware; `ISOLOCK.BIN` before) | The release |
| `LOOKS.BIN` | Films FILM 1–20, with their names: the camera takes them when they differ from its own (before v0.41-beta7: once, if it never had that set) | The release or LookLab |
| `CURVES.BIN` | The films' Color Mix and RGB curves (from v0.30; from v0.41-beta6 also their Film Grain, Grain Size and Halation Radius). Keep it with its `LOOKS.BIN` | The release or LookLab |
| `EDITS.BIN`, `BUNDLES.BIN` | Your changes and Extras from versions before v0.29: copied into the camera at the first start | Written by the camera before v0.29 |
| `GUIDES.BIN`, `LABELS.BIN`, `TONES.BIN` | Code, labels and guides of versions before v0.29 (ignored from v0.29) | The release, before v0.29 |
| `ISOLOCK.BIN`, `FILMISO.BIN` | Film ISO up to v0.41-beta9: its code (keep it with its firmware), and each film's own ISO | The release; LookLab |
| `FILMROLL/` | Film Rolls: its code and drawings (`FILMROLL.BIN`, `ROLLART.BIN`, `SCREENS.BIN`, `WINDOW.BIN`); the camera adds the roll (`ROLL.BIN`, `ROLL2.BIN`) and the roll log (`ROLLS.TXT`) | The release |

[`DEBUG.TXT`](https://github.com/androidfanman/caduceus-om3/releases/latest/download/DEBUG.TXT) (optional) turns on a debug log: the camera then writes `CADLOG.TXT`. Only
add it if you're asked for a log, and delete it afterwards. Older versions also used `NAMES.BIN`; it's harmless. Technical details: [FORMATS.md](FORMATS.md).
