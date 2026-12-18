#!/usr/bin/env bash
# Copies an SD card build to the camera card from WSL, checks each file's sha256 on the card, then ejects the card.
# usage: tools/copy_to_card.sh BUILD_DIR SD_BUILD_DIR [DRIVE] [FILMS.BIN]     DRIVE: the card's Windows letter, F by default
# BUILD_DIR is build.py's output, SD_BUILD_DIR build_sd.py's from it. Nothing is ejected unless every file matches.
# FILMS.BIN replaces the films on the card: only when asked for (today's standard films: webapp/scripts/films_bin.mjs).
# A folder in place of DRIVE (a Windows path) is a trial: same copy and check, no eject.
set -euo pipefail
[ $# -ge 2 ] || { sed -n '2,6s/^# //p' "$0"; exit 2; }
build=$1 sd=$2 drive=${3:-F}
files=("$sd/CADUCEUS.BIN" "$sd/CORE.BIN" "$sd/SDFULL.BIN" "$build/GUIDES.BIN" "$build/CODE.BIN" ${4:+"$4"})
sums=$(sha256sum "${files[@]}")
list=$(while read -r sum path; do printf "@('%s','%s')," "$sum" "$(wslpath -w "$path")"; done <<<"$sums")
[[ $drive =~ ^[A-Za-z]$ ]] && { root="$drive:\\"; eject=1; } || { root="$drive\\"; eject=0; }

powershell.exe -NoProfile -Command "
\$ErrorActionPreference = 'Stop'
\$root = '$root'; \$dir = \$root + 'OM3MOD'
if (-not (Test-Path \$dir)) { 'No OM3MOD folder in ' + \$root + ': nothing copied'; exit 1 }
\$bad = 0
foreach (\$f in @(${list%,})) {
  \$to = Join-Path \$dir (Split-Path \$f[1] -Leaf)
  Copy-Item -Force -LiteralPath \$f[1] -Destination \$to
  if ((Get-FileHash -LiteralPath \$to).Hash -eq \$f[0]) { 'ok   ' + \$to } else { 'BAD  ' + \$to; \$bad++ }
}
if (\$bad) { 'Not ejected: ' + \$bad + ' file(s) differ from the build'; exit 1 }
if (-not $eject) { exit 0 }
Add-Type -Namespace Win -Name Disk -MemberDefinition '
[DllImport(\"kernel32\", SetLastError=true, CharSet=CharSet.Unicode)] public static extern Microsoft.Win32.SafeHandles.SafeFileHandle CreateFile(string n, uint a, uint s, IntPtr p, uint c, uint f, IntPtr t);
[DllImport(\"kernel32\", SetLastError=true)] public static extern bool DeviceIoControl(Microsoft.Win32.SafeHandles.SafeFileHandle h, uint c, IntPtr i, uint il, IntPtr o, uint ol, out uint r, IntPtr v);'
\$ask = [uint32]'0xC0000000'; \$none = [IntPtr]::Zero; \$n = [uint32]0
foreach (\$i in 1..20) {                  # another program may still be reading the card
  \$card = [Win.Disk]::CreateFile('\\\\.\\$drive:', \$ask, 3, \$none, 3, 0, \$none)
  \$ok = \$true                            # lock, dismount, eject; a step that fails stops the rest
  foreach (\$step in 0x90018, 0x90020, 0x2D4808) { \$ok = \$ok -and [Win.Disk]::DeviceIoControl(\$card, \$step, \$none, 0, \$none, 0, [ref]\$n, \$none) }
  \$card.Close()
  if (\$ok) { 'Ejected: the card can come out'; exit 0 }
  Start-Sleep -Milliseconds 500
}
'All files match, but Windows did not eject the card: eject it by hand'; exit 3
"
