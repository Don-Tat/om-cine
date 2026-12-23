# Install Caduceus for OM-3

> [!WARNING]
> This is an unofficial, experimental change to the camera's firmware. You use it at your own risk (see
> [Safety](../README.md#safety)). Read this page once all the way through before you start.

Installing takes about 15 minutes. You make the update file on your computer, copy it to the SD card, and the camera
installs it from the card. You can go back to the camera's own firmware at any time.

## Before you start

You need:

- **An OM SYSTEM OM-3 on firmware 1.1.** To check, open the camera's menu: *Setup › Firmware*. If it shows another
  version, update the camera to 1.1 with OM Workspace first. Other cameras don't work.
- **A fully charged battery.** The camera must not switch off while it installs.
- **An SD card.** Your photos on it are not touched, but back them up anyway.
- **A computer** (Mac, Windows or Linux) with an internet connection.

<!-- picture: the camera's Setup › Firmware screen showing 1.1 -->

## Choose a build

Each release comes in two builds, made from the same Caduceus. Both have the same films and features.

| | Firmware build | SD card build |
|---|---|---|
| What is flashed | Caduceus itself, written into the camera's firmware | Only a small loader (764 bytes); Caduceus stays on the card |
| At switch-on | Ready straight away | Ready about a second and a half later (films come in at the first half-press) |
| Without the card | Works in full, with any card or none | The camera runs as stock |
| Updating | Flash the new version | Copy the new card files (flash only when the loader changes) |
| Where | The release marked **Latest** | Its own release page, "vX, SD card release" |

Not sure? Take the **firmware build**: [install the firmware build](#install-the-firmware-build). For the SD card
build: [install the SD card build](#install-the-sd-card-build).

## Install the firmware build

The usual build. Follow steps 1 to 5 below, then [how to use it](USING.md).

## Step 1. Download Caduceus

1. Open the [latest release](https://github.com/androidfanman/caduceus-om3/releases/latest) on GitHub.
2. Under *Assets*, download **`caduceus-om3-v0.41.1-install.zip`** (the name carries the version). It is small, a few
   hundred KB: only what you need.
3. Unzip the file anywhere, for example on your Desktop. You get a folder called `caduceus-om3-install`.

(Older releases have no install zip. Use the green **Code** button on the
[project page](https://github.com/androidfanman/caduceus-om3), then **Download ZIP**: you get the whole project in a
folder called `caduceus-om3-main`.)

<!-- picture: the release's Assets list with the install zip -->

## Step 2. Make the update file

OM's licence doesn't allow anyone to share their firmware. So the update file is made on your own computer, from OM's
official OM-3 firmware 1.1. A small program (the "launcher") does this for you: it downloads OM's file from OM's own
server, checks it, adds the Caduceus changes and checks the result.

**On a Mac**

1. In the unzipped folder, right-click **`Make SD card files (Mac).command`** and choose **Open**. (The first time,
   macOS warns that it's from an unidentified developer. Right-clicking and choosing Open lets it run. If macOS still
   blocks it, open *System Settings › Privacy & Security*, scroll down and click **Open Anyway**.)
2. You don't need to install anything. If the Mac has no Python, the launcher downloads a portable copy (about 22 MB,
   once, checked against its checksum) into a `python-portable` folder next to it. You can delete that folder afterwards.
3. A Terminal window opens. It makes the version in the zip. (From the whole project download it lists the five newest versions: press Return for the newest.)
4. Wait until it says **Done**, then press any key to close the window.

**On Windows**

1. In the unzipped folder, double-click **`Make SD card files (Windows).bat`**. If Windows SmartScreen warns, click
   **More info**, then **Run anyway**.
2. You don't need to install anything. If the computer has no Python, the launcher downloads Python's official portable
   copy (about 10 MB, once, checked against its checksum) into a `python-portable` folder next to it. You can delete that folder afterwards.
3. It makes the version in the zip. (From the whole project download it lists the five newest versions: press Enter for the newest.)
4. Wait until it says **Done**, then close the window.

**On Linux:** in the unzipped folder, double-click **`Make SD card files (Linux).sh`** (choose *Run* or *Run in
Terminal* if the file manager asks), or run it from a terminal. It works like the Mac and Windows launchers: no
install needed, and it uses the system's Python when there is one. If there is no Python 3, it downloads a portable
copy (about 60 MB, once, x86_64 and ARM64 only) into a `python-portable` folder.

The launcher makes two new folders next to it:

```
SD card files/               everything for the SD card
  DCOLYMP/                   the update for the camera       → copy to the card
  OM3MOD/                    the 20 films (FILMS.BIN) and    → copy to the card
                             Film ISO's code (CODE.BIN)
  README.txt                 these steps, short
Keep on your computer/       never copy this to the card
  restore/                   the camera's original firmware (to undo Caduceus)
  VERSION.txt                which version you made
  README.txt                 how to go back to the camera's own firmware
```

If it says **Stopped** instead of Done, nothing was written: see [If something goes wrong](#if-something-goes-wrong).

<!-- picture: the launcher window showing Done -->

## Step 3. Copy the files to the SD card

1. Put the camera's SD card in your computer. (The launcher can also copy the files for you: when it asks
   *Copy the files to the SD card now?*, type `y`. It only writes `DCOLYMP` and `OM3MOD`, checks every file after
   copying, and never touches `DCIM`. If the card already has your own films, it asks before replacing them; press
   Enter to keep them. If you press Enter at the first question instead, copy by hand as below.)
2. Copy the two folders **`DCOLYMP`** and **`OM3MOD`** from `SD card files` to the **top of the card**, next to the
   `DCIM` folder (not inside it). If the card already has an `OM3MOD` folder, let the new files merge into it.
   The films are in `OM3MOD`: there is nothing else to download. The camera copies them into its own memory at the first
   half-press; after that the films work with any card. Leave `OM3MOD` on this card all the same: a film's own ISO
   (Film ISO) needs `CODE.BIN` and `FILMS.BIN` there. (You can also make your own films in the
   [LookLab](https://androidfanman.github.io/caduceus-om3/looklab/).)
3. Eject the card properly before you take it out.

The card should now look like this:

```
DCIM/
DCOLYMP/E1479999.BIN
OM3MOD/FILMS.BIN
OM3MOD/CODE.BIN
```

(Up to v0.41-beta9 the films were `LOOKS.BIN` and `CURVES.BIN`, and the code `ISOLOCK.BIN`: copy whatever the folder
holds.) **Copying by hand onto a card that already has your own films:** `FILMS.BIN` brings this version's films, and
the camera takes them over yours. To keep yours, copy only `DCOLYMP` and `CODE.BIN`, or open your films in the
LookLab afterwards and Save to card. The old `LOOKS.BIN`, `CURVES.BIN`, `NAMES.BIN`, `FILMISO.BIN` and `ISOLOCK.BIN` can
go once the card has `FILMS.BIN` and `CODE.BIN` (the launcher's copy and the LookLab's Save to card take them off).

<!-- picture: the SD card's folders in Finder / Explorer -->

## Step 4. Update the camera

1. Put the card in the camera. Check the battery is **fully charged**. Switch the camera **off**.
2. **Hold the OK button** and switch the camera **on**. Keep holding OK until the update starts.
3. The light stays **on (steady)** while the update is written. This can take **up to about five minutes**:
   that's normal, just wait. **Don't switch off, open the battery door or take the card out.**
4. When the light starts **blinking**, it's finished. Switch the camera off.

If the light blinks straight away, without a steady phase, the camera didn't accept the file and nothing changed. The
copy on the card is most likely incomplete or damaged (making the files again won't help: if the launcher said
**Done**, the file it made is already checked). Copy the `DCOLYMP` folder to the card again (step 3), eject the card
properly, check the battery is fully charged and try once more. If you know how, you can compare the SHA-256 of
`DCOLYMP/E1479999.BIN` on the card with the one in the release's `SHA256SUMS`.

<!-- picture: the camera's light during and after the update -->

## Step 5. Tidy the card and start shooting

1. Put the card back in your computer and delete **`DCOLYMP/E1479999.BIN`**, so the camera isn't updated again by
   accident.
2. Put the card in the camera, switch it on and **half-press the shutter once**: that loads your films (the first
   time, from the card into the camera's own memory). From then on your films and the changes you make on the camera
   live in the camera: any card works, even a blank one (from v0.29.1 also no card at all).
3. Turn the mode dial to the COLOR position and open **Picture Mode**. After COLOR 1–4 you'll find **FILM 1–20**.

Next: [how to use it](USING.md).

## Install the SD card build

The same Caduceus, but only a small loader goes into the camera. Caduceus itself stays on the card and is read each
time you switch on. The method is OMKit's ([necrostaz/omkit](https://github.com/necrostaz/omkit)). You need the same
things as above (an OM-3 on firmware 1.1, a full battery, a card, a computer).

1. **Download.** Open the [releases](https://github.com/androidfanman/caduceus-om3/releases) and pick the newest
   **"SD card release"** (for example "Caduceus for OM-3 v0.41.1, SD card release"). Under *Assets*, download
   **`caduceus-om3-v0.41.1-sd-install.zip`** and unzip it.
2. **Make the files.** Run the launcher for your computer exactly as in [step 2](#step-2-make-the-update-file). It
   gets OM's official firmware, adds the small loader, and makes Caduceus's card files from it. Wait for **Done**.
3. **Copy to the card.** Copy the two folders `DCOLYMP` and `OM3MOD` from `SD card files` to the top of the card (or
   let the launcher copy them). The card should now look like this:

   ```
   DCIM/
   DCOLYMP/E1479999.BIN      the official firmware + the small loader (for one flash)
   OM3MOD/CORE.BIN           the card code the loader runs
   OM3MOD/CADUCEUS.BIN       Caduceus itself
   OM3MOD/SDFULL.BIN         the switch that turns Caduceus on
   OM3MOD/CODE.BIN           Film ISO's code
   OM3MOD/FILMS.BIN          the 20 films (your own can stay: the launcher asks)
   ```
4. **Flash the loader once.** Camera off, **hold OK** and switch on, exactly as in
   [step 4](#step-4-update-the-camera): steady light while it writes (up to about five minutes), blinking when done.
5. **Tidy the card.** Put the card back in your computer and delete **`DCOLYMP/E1479999.BIN`**, so the camera isn't
   updated again by accident. **Leave everything in `OM3MOD`**: the camera
   reads `CORE.BIN`, `CADUCEUS.BIN`, `SDFULL.BIN` and `CODE.BIN` at every switch-on.
6. **Shoot.** Switch on, wait a moment and half-press once: your films are in Picture Mode as usual.

Good to know:

- **Without the card** the camera runs exactly as stock (the official firmware plus the unused loader). Put the card
  back and switch on again for Caduceus.
- **The shutter button at switch-on:** if you hold it while switching on, Caduceus goes in when you let go.
- **A log only when asked:** the card code writes `OM3MOD/SDLOAD.TXT` only while `OM3MOD/DEBUG.TXT` is on the card.
- **Updating:** a new SD card release with the same loader needs no flash: copy its `OM3MOD` files over the old ones.
  Its notes say when the loader changed (then do steps 3 to 5 again).
- **Each card needs the files:** a card without them gives a stock camera. Your films, changes and settings stay in
  the camera either way.
- **Not in the SD card build:** the white frame pictures of the camera's own Frame Art Effect (an old leftover).
- **Going back:** [flash the camera's own firmware](#going-back-to-the-cameras-own-firmware), or install the firmware
  build. Or just take the card out.
- v0.41 had the SD card build only in the whole project download (Code › Download ZIP, the launcher asks which build).

## Updating from an earlier version

Do steps 1–5 again with the new version. From v0.29 on, copying both folders (`DCOLYMP` and `OM3MOD`) is always safe: the camera
ignores a film set it already has and keeps your changes. The notes below say what each older version needed at least:

- **To v0.41.1 (from v0.41):** copy `DCOLYMP` and `OM3MOD/CODE.BIN` (this version's goes with this firmware); your
  films can stay. The launcher's copy asks before it replaces your films.
- **To v0.41 (from any earlier version):** copy both folders. With the launcher's copy, press Enter when it asks about
  your own films to keep them: it puts them, with their names and ISOs, into the new `FILMS.BIN`. Copying by hand,
  copy `DCOLYMP` and `OM3MOD/CODE.BIN` only to keep your films, or Save to card from LookLab afterwards (*v0.41 or
  later*). The old `LOOKS.BIN`, `CURVES.BIN`, `NAMES.BIN`, `FILMISO.BIN` and `ISOLOCK.BIN` can go.
- **To v0.30 (from v0.29 or later):** copy `DCOLYMP`, and for the 20 films regraded with Color Mix and RGB curves put
  `CURVES.BIN` in `OM3MOD`. The camera takes it at the next half-press and keeps it (you can delete it afterwards);
  curves or a mix you changed yourself on a film stay. Your films, changes and custom modes stay in the camera.
- **From v0.29 to v0.29.1:** copy only `DCOLYMP`. Your films stay in the camera.
- **From v0.28 or older to v0.29 or v0.29.1:** copy only `DCOLYMP`. **Keep** `LOOKS.BIN`, `EDITS.BIN` and `BUNDLES.BIN` in
  `OM3MOD` for the first start: at the first half-press the camera copies your films and your changes into its own
  memory (once). `GUIDES.BIN`, `LABELS.BIN` and `TONES.BIN` aren't needed any more (the camera ignores them).
- **New film sims (v0.29):** copy the new `LOOKS.BIN` into `OM3MOD`. The camera takes a set of films once, if it never
  had it, and keeps your selection, your Extras and your changes to the films that didn't change. The new films reach
  every mode, custom modes included. A `LOOKS.BIN` the camera already had is ignored.
- **Between versions before v0.29:** replace `GUIDES.BIN`, `LABELS.BIN` and `TONES.BIN` with the new ones (always
  with their firmware) and keep `LOOKS.BIN`, `EDITS.BIN` and `BUNDLES.BIN`.

## Going back to an older version

Download that version's own install zip from its release page (older releases without one: the whole project, Code › Download ZIP), run its launcher, and copy the files as in step 3. Copy `DCOLYMP` and the version's own `GUIDES.BIN`, `LABELS.BIN` and `TONES.BIN`
to the card, and update the camera as in step 4. Versions before v0.29 read your films from the card again: the card's
`LOOKS.BIN`, `EDITS.BIN` and `BUNDLES.BIN` as they were when you installed v0.29 (v0.29 keeps its changes in the
camera's memory, which older versions don't read).

From v0.30 your films load as the camera starts. v0.27.1 to v0.29.5 load them at the first half-press after
switching on. v0.26.2 and v0.27 load them at switch-on, which could rarely freeze the camera.

## Going back to the camera's own firmware

1. If Image Aspect is 5:4, XPan or 21:9, set it to 4:3. Do the same in each custom mode that uses one.
2. Copy `restore/E1479999.BIN` from the `Keep on your computer` folder into the card's `DCOLYMP` folder.
3. Update the camera exactly as in [step 4](#step-4-update-the-camera).
4. If you like, delete the `OM3MOD` folder: the camera's own firmware ignores it.

If the ratio label is blank afterwards, pick a ratio in Shooting Menu 1 > Image Aspect.

The camera is then exactly as it came from OM, on firmware 1.1.

## If something goes wrong

**The camera restarts over and over when you switch it on at the viewfinder.** With Caduceus the viewfinder stays
black for up to about a second after switching on. If the camera is switched off during that black moment, the next
switch-on at the viewfinder can restart over and over. Switch the camera off and on again: it then starts normally.
Fixed from v0.41 ([#124](https://github.com/androidfanman/caduceus-om3/issues/124)): update to the latest version.

**The camera freezes or switches off.** Take the battery out for a few seconds. Then (before v0.29) check that the
firmware and `OM3MOD/GUIDES.BIN` come from the same version (`VERSION.txt` in `Keep on your computer` says which one you made). If it keeps
happening, turn Film Grain off on that film and [tell us](https://github.com/androidfanman/caduceus-om3/issues), with
your `OM3MOD` files if you can.

**Holding OK doesn't start the update.** Check that the file is at `DCOLYMP/E1479999.BIN` at the top of the card (not
inside another folder), that the battery is full, and that you hold OK *before* switching on.

**There are no films in Picture Mode.** Half-press the shutter once. The camera reads new card files then. The first
time with v0.29, or after a Reset in the camera's menu, the camera needs the films on the card: `OM3MOD/FILMS.BIN` from v0.41 (`LOOKS.BIN` before). Check it is there; if
not, make the version again and copy its `OM3MOD`, or save your films again from LookLab. Check the update really went on: v0.27 adds
rows called CRT, ART, COLOR and MONO to the camera's Button Function menu. If they aren't there, do step 4 again.

**Settings change on the camera but the photo doesn't.** Before v0.29: the card's `GUIDES.BIN` isn't the one made
with this firmware; copy it again from `SD card files/OM3MOD`. (From v0.29 it's built into the firmware.)

**My changes don't stay.** From v0.29 the camera keeps them in its own memory: it saves when you go back to shooting
from a menu or Picture Mode and when you switch off, so pulling the battery right after a change can lose that change.
Before v0.29 they were saved on the card at the next half-press (a locked or full card can't be written).

**New films from LookLab don't appear.** Half-press once with the card in. The camera takes a card's films when they
differ from its own. Up to v0.41-beta6 it takes a `LOOKS.BIN` only if it never had that set of films: change anything
in LookLab, export again, and half-press once.

**The launcher says "Stopped: this is not the official …".** The firmware file it found is damaged, renamed or for
another camera. Delete it and run the launcher again, so it downloads a fresh copy.

**The launcher says "Stopped: download failed" or "OM server offered …".** OM's server couldn't be reached, or it now
offers another firmware version. Get the official OM-3 1.1 file (`OLY_E_147_1100_0000_0000.BIN`) another way, put it
in Downloads or next to the launcher, and run the launcher again.

**On a Mac, nothing happens when I open the launcher.** Open Terminal, type `cd ` (with a space), drag the unzipped
folder onto the Terminal window, press Return, then type `python3 firmware/patch.py` and press Return.

**Sending us a debug log.** Download [`DEBUG.TXT`](https://github.com/androidfanman/caduceus-om3/releases/latest/download/DEBUG.TXT) and put it in the card's `OM3MOD` folder. Switch on,
use the camera until the problem happens (half-press a few times), then attach the `OM3MOD/CADLOG.TXT` it writes to
your report. Delete `DEBUG.TXT` afterwards. No `CADLOG.TXT` at all means the camera isn't running v0.27 or later.
[More about the log](https://github.com/androidfanman/caduceus-om3/tree/main/debug-log).

**Something else.** Copy the card's `OM3MOD` folder to your computer (your films are in it), delete it from the card
and switch on again. If that doesn't help, [go back to the camera's own firmware](#going-back-to-the-cameras-own-firmware).

## More questions

See the [questions and answers](FAQ.md).
