---
date: 2026-12-10
status: analysis
areas: [tooling]
seq: 277
---

## Debug interfaces: USB / Wi-Fi debug shell (2026-12-10; analysis only, nothing camera-tested)
Question: does the OM-3 1.1 have a debug interface (USB or Wi-Fi) that could replace card swaps for testing?
Starting point: the OM firmware atlas page on debug interfaces and rigs
(https://xulfr.github.io/om-firmware-atlas/knowledge/interfaces/debug-and-rigs/). It lists a PARAMDT card-file Wi-Fi
shell (E-M5 III, PEN-F), a USB PTP service tunnel with a debug console at 0x902B / 0x902A (E-M10 IV, protocol notes
only), an OM-5 II telnet shell opened by an S*.csv card file, and an E-M10 II Wi-Fi dev monitor. Nothing on the OM-3.

Found in the decoded main block (strings and tables; addresses are runtime, base 0x60021020):
- **A full shell is built in.** Command table entries near 0x6005873f / 0x6005880e point at `mdump`, `mdump2/4`,
  `ddump4`, `mem_get[1|2|4]`, `mem_put[1|2|4]`, `heaplist`, OS object lists (`tsk1`, `sem1`, ...). Other command groups:
  `usb ...` (register dumps, `usb tpc|uam [storage|mtp|...]`, `usb media mount|umount`), `stb dbglog [init|start|stop|
  dump|nmi|autostop|real]`, `spc isdio vapi`. How the shell's input reaches it (serial only, or something else) is not
  traced. Block 02 (Linux) has an `mn-sio-1-uart` driver and block 03 a `COM_DEBUG_SHELL` handler: likely a serial
  console on board pads, not usable without opening the camera.
- **`debugshell.cgi` is a stub (dead end).** The Wi-Fi HTTP server has it in both CGI tables (0x61938fdc, name /
  handler / flags; 0x6194c9d4, name / handler). The second table's handler, 0x6182e0ab, only calls the reply sender
  0x6181cb65 with status 200 and no body, then returns 0. It reads no command. So on the OM-3 this page does nothing.
- **Card trigger present.** The DCF code has `PARAMDT` and `CP??????CSV` (strings at 0x60a2d208 / 0x60a2d320 area).
  Which parameter value, if any, starts a diagnostic Wi-Fi network here is not traced.
- **USB vendor path present.** Olympus PTP over USB (`[TPC_OLPTP]`, `ADJ_P15740_COM_VENDOR_OPERATION` string at 0x61994df9),
  plus PTP-IP over Wi-Fi (`PTPIP`, `PTPCOM_EXEC`). Whether a vendor opcode passes text to the shell is not traced.

**USB vendor commands, traced (same day, analysis only):**
- Opcode name table 0x61954bb0 ({u16 op, u16 0, u32 name}): standard 0x1001..0x101b, then the factory-adjustment set
  0x9001..0x902b (`GET_CALIB_DATA`, `SET_CALIB_DATA`, `READ_DATA` 0x9021, `WRITE_DATA` 0x9022, ...,
  `MODEL_ORIENTED_DATA_NONE / _IN / _OUT` 0x9029 / 0x902a / 0x902b). Name lookup 0x6184597a; the three
  model-oriented ops have sub-command tables ({u32 sub, u32 name}, end 0xffffffff): 0x9029 at 0x619553ac (74, `MDN_*`),
  0x902a at 0x61955b48 (66, `MDI_*`, data to the host), 0x902b at 0x61955fa4 (28, `MDO_*`, data from the host).
- **The shell over USB:** 0x902b sub 0x0f `MDO_USR_DEBUG_SHELL` (send a command) and 0x902a sub 0x2f
  `MDI_GET_USR_DEBUG_SHELL` (read its output). Also there: 0x902a 0x32 `MDI_GET_ACCUMULATED_LOG`, 0x3c `MDI_READ_DATA`,
  0x3e `MDI_GETDBGSIODATA`, 0x34 `MDI_GET_USB_INFO`; 0x902b 0x17 `MDO_WRITE_DATA`, 0x18 `MDO_SENDRELOCATECODE`.
- **Mode gate:** 0x6183ba7f checks an opcode against one of two allowed lists. Mode 6: the full list at 0x61953100
  (23 ops, u16 op + u16 data-phase type). Any other mode: a short list at 0x6195315c (9 ops: 0x9030..0x9034, 0x9029,
  0x902a, 0x902b). So the model-oriented ops are allowed outside mode 6 as well. Not traced: what mode 6 is, which USB
  connection setting (`usb tpc [storage|mtp|camecon|print|pcmlink|webcam|pcapl]`) gives which mode, and whether the
  sub-commands have their own gate.
- `TPC_OLPTPAPI` (0x618ce7df op check, 0x618ce8b2 vendor operation) only forwards the request to another task through
  0x6004f3bd. The code that runs `MDO_USR_DEBUG_SHELL` is not found yet.
- Shell I/O can be switched: `shell` / `siodbg setting sd1` / `siodbg setting siodbg` (`<am shell sd1>`, strings at
  0x60090ead..). "sd1" may be the SD interface (the atlas's SDIO lead; `spc isdio vapi` suggests iSDIO cards).
- The camera also sends 0x902a / 0x902b itself as a PTP initiator (0x618bb662 / 0x618bb6c1, 5 params, expects 0x2001):
  probably to an accessory, not relevant here.
- **Danger:** the same command set erases all pictures (`MDN_PICTURE_ALL_ERASE`), formats internal flash
  (`MDN_ONENAND_STLFORMAT`), and rewrites calibration and Wi-Fi / BLE passwords. A probe must send only read-only
  sub-commands, chosen by number, and never `SET_*`, `WRITE_*`, erase or format.

Open, in order of promise: (1) find the `MDO_USR_DEBUG_SHELL` handler behind the forward at 0x6004f3bd and any
sub-command gate; (2) find what sets mode 6; (3) a camera probe: from a computer, open a PTP session in the camera's
normal USB mode, send 0x902a sub 0x34 (`MDI_GET_USB_INFO`, read-only) and see if it answers 0x2001 (OK) or 0x2005
(not supported). That one answer settles whether the factory USB channel is open without a factory mode.

**Camera, 2026-12-10 (OM-3 on USB in the menu's RAW mode, read on Windows through WPD; nothing sent but the standard
connection):** the camera shows up as USB VID 0x33A2, PID 0x0136. The PID table at 0x612e5af8 (name / PID) gives
0x0136 = `pcapl`, so the menu's RAW mode is the firmware's PC-application mode (mode number 0x0b in the table at
0x612e5aa0; not the "mode 6" of the opcode gate). Its DeviceInfo lists 15 vendor opcodes: 0x94cd..0x94db only. So the
factory set (0x9001..0x902b) is **not advertised** in RAW mode. The atlas calls the console "unadvertised" on the
E-M10 IV, so a device may still accept it: only sending one read-only 0x902a request would tell. Not tried.
Same day, MTP mode: PID 0x012F (`mtp` in the PID table), 23 vendor opcodes: 0x9700..0x970e, 0x9119, 0x911c,
0x9120..0x9125. The factory set (0x9001..0x902b) is not advertised in MTP mode either.

**The trace (same day, analysis only): MTP mode can reach the factory handler; RAW mode cannot.**
- PC side (TPC, `tpc_p15740_p.c`): an opcode the PC layer does not know goes to 0x618ce576. It reads the connection kind
  (0x618ca371; same numbers as the mode table 0x612e5aa0: storage 0, print 1, mtp 4, camecon 7, pcmlink 8, pcapl 11,
  webcam 13). Kinds 7, 11 and 14 answer "not supported" at once. Others ask the factory handler (0x618ce7df,
  `ADJ_P15740_COM_OPE_CODECHK`), passing list 9 when the kind is 4 (MTP), else 6. List 9 is the short list
  0x6195315c: 0x9030..0x9034, 0x9029, 0x902a, 0x902b. A listed opcode is then forwarded (0x618ce8b2,
  `..._VENDOR_OPERATION`). So in MTP mode 0x902a / 0x902b / 0x9034 should reach the factory handler; in the menu's RAW
  mode (pcapl, 11) nothing does.
- Factory handler (0x6183bc76): opcodes 0x1002..0x9034, looked up in a hash table at 0x61953548 ({op - 0x1001,
  handler}): 0x902a -> 0x6183f566, 0x902b -> 0x61841830, 0x9034 -> 0x6183dcca. First a gate: the halfword
  0x62d31d10 (read by 0x60f1a6a8) must be 1, else only 0x1002 and 0x9034 run and the rest get 0x2003 (session not
  open). 0x9034 param1 = 1 opens (the same code as 0x1002, 0x6183be43), param1 = 2 closes (0x6183bedb). Opening sets
  0x62d31d10 = 1 with no password. Param2 = 0xa55a skips a take-function init (`[adj] NOT TAKE_FUNC_COM_INIT`);
  otherwise 0x61842d34 runs, effect not traced. Opening also calls 0x60069210(1) and 0x61842f0d, effects not traced.
- Request layout (both dispatchers): (4,req) = PTP param1 = the sub-command, (8..20,req) = params 2..5, (36,req) = data
  length, (44,req) = data pointer, reply at (48,req) (response code, then params).
- 0x902b dispatcher 0x61841830: sub-commands 4..28 through a jump table at 0x6195394c (others "not supported"). Sub 15
  (`MDO_USR_DEBUG_SHELL`, 0x61841bc8): param2 bits. Bit 0 with a 1-byte empty command calls 0x60155532 alone.
  Otherwise the data (up to 255 bytes) is copied to 0x62d31dbc and NUL-ended. Bit 1 calls 0x602181c8, bit 2 calls
  0x60037598(cmd, 256, 1000) and signals `S_SHELL`, neither calls 0x602181e3. Which one runs the command and where its
  output goes (to be read with 0x902a sub 0x2f) is not traced.
- 0x902a dispatcher 0x6183f566: not traced yet (its sub 0x34 `MDI_GET_USB_INFO` is the read-only candidate).

So the probe, in **MTP mode**: 0x9034 (1, 0xa55a) to open, 0x902a (0x34) as the read-only question, 0x9034 (2) to
close. Not sent yet: first trace 0x902a sub 0x34 and what opening does (0x60069210, 0x61842f0d).
- Opening (0x6183be43) also sets 0xa31936c8 = 1 (0x60069210) and clears the pointer 0x62d31d50 (0x61842f0d). If
  feature bit 13 (0x60700e3f) is set, it posts event 0x631 and skips the take-function init. Closing (0x6183bedb)
  clears 0x62d31d10 and, with feature bit 13 set, calls 0x61842d34. Nothing touches calibration, media or flash.
- 0x902a sub 0x34 (0x6184007f) returns 4 bytes: a u16 from 0x610592be (USB link state from register 0x9a60c70c; it
  also stores a status in 0xa320e8c0) and a u16 from 0x610617c3(0) (a status asked of another task). Read-only apart
  from that status variable.
- 0x902a sub 0x2f (0x6183fe90, `MDI_GET_USR_DEBUG_SHELL`) copies the shell's output buffer (0x6015555e) to the host;
  param2 bit 0 clear also clears it (0x601555ca).
- Probe: `research/tools/adj-probe/AdjProbe.cs` (Windows, WPD MTP vendor commands; build with the .NET 4 `csc.exe`).
  It can send only the fixed sequence 0x9034(1, 0xa55a), 0x902a(0x34), 0x9034(2), closing whenever the open
  succeeded. `VendorOps.cs` lists the advertised vendor opcodes.

**Camera-tested 2026-12-10 (OM-3, MTP mode, Windows WPD, `AdjProbe.exe --send`): the factory USB channel is open.**
0x9034(1, 0xa55a) -> 0x2001; 0x902a(0x34) -> 4 bytes `02 00 04 00` (u16 2, u16 4), 0x2001; 0x9034(2) -> 0x2001.
So in MTP mode a computer can open the factory session with no password and run 0x902a sub-commands. The shell
(0x902b sub 0x0f, then 0x902a sub 0x2f) is the next step, not tried. Meaning of the two USB-info values not traced.
- Shell trace (analysis only): 0x902b sub 0x0f with param2 = 3 copies the command, starts output capture
  (0x60155532: a 16 KiB ring at *(0xa32d3e5c), fed by the console print at 0x60023d0a), prints ":-) " and the
  command, then runs it through 0x602181c8 (tokenise 0x60218019, dispatch 0x6005867c: `help`, `?`, `ps`, `mdump4`, ...
  by name). Bit 2 instead sends it to 0x60037598 (256 B, 1000 ms timeout; another shell). No bits: 0x602181e3, which
  checks for ':' and a 0xa5 flag first. 0x902a sub 0x2f with param2 = 0 reads the ring and frees it. The PC side's data
  buffer is 0xa5525600, 43008000 bytes, both ways, so a 16 KiB reply cannot overflow it.
- `AdjProbe.exe DEVICE help --send` sends only: open, 0x902b(0x0f, 3) with "help", 0x902a(0x2f, 0), close.

**Camera-tested 2026-12-10 (OM-3, MTP mode, `AdjProbe.exe DEVICE help --send`): the debug shell works over USB.**
All four requests answered 0x2001. The reply was 1005 bytes: ":-) help", then the "System Utility COM" list: `ps`;
`mdump4/2/1`, `mem_get4/2/1`, `mem_put4/2/1`, `ddump4`, `dram`, `dma`; `chgpri`; CPU switch `:0`..`:3`, `:c`; an
"Ashell" to the ARM side (`:cc`, `:ccr`, `:ccon`, `:ccoff`); `od tsk|stk|sem|flg|dtq|mbx|mbf[1-3]`, `oserr`;
`OlyTask*`, `OlyEvent*`, `OlySemaphore*`; `initbuff`; `dqsdelay`, `busmes`, `arbit`, `cpulog`, `show_reqq`,
`shelloff`, `clear`, `dbgsup`, `wdt`, `help`. So a computer can read and write camera memory and inspect tasks live
over a USB cable, with no card swap and no flashing. Not tried yet: any command but `help`.

**Camera-tested 2026-12-10 (`AdjProbe.exe DEVICE mdump --send`): memory reads over USB are proven.** The shell ran
`mdump4 60021020 10` (hex address and byte count, 16 bytes a line) and printed
`60021020: f0fffcfa fef8cbcb 8cfffcfc f8000000`, 32-bit words read little-endian. The decoded main block has
`fa fc ff f0 cb cb f8 fe fc fc ff 8c 00 00 00 f8` at that address: the same bytes. All requests 0x2001.

**Live reader, camera-tested 2026-12-10:** `research/tools/adj-probe/Om3Usb.cs` (Windows, .NET 4 `csc.exe`). It opens
the factory session, sends only `mdump4` (in 2 KiB pieces, under the 16 KiB capture ring), parses the words, and
closes. `read ADDR LEN` (hex), `version` (lg_ver, 0x60f8eb9d), `log [OUT]` (lg_buf 0x60f8c670, 9216 B; the same
address in every local build). On the camera: 64 bytes at 0x60021020 match the decoded main block; `version` printed
"v0.41-b9.1 (beta 9.1: b9 + ISO Limit dial, lit S/S mark)", so this reads our patch's own RAM; the 9 KiB log read
took about 4 s and found the buffer empty (all zeros: DEBUG.TXT off or no half-press yet). `mdump4` rounds its start
down to 16 bytes; the reader allows for it.

**Camera-tested 2026-12-10: the write path works (RAM, power-cycle reversible).** `mem_put4 <hexaddr> <hexval>`
parses both as hex (0x6004a56f, "%x"), does one 32-bit store (0x60057de6: `*(u32*)addr = val`), and echoes the stored
value as "return %x" (variable width). `Om3Usb.exe writetest` wrote 0xa5a5a5a5 to lg_buf+0x200 (a zeroed spot in our
own log buffer), read it back (matched), and restored it to 0. No flash write (the shell's flash-exec path reports
"not support"), so power-off reverts any RAM write. So over USB in MTP we can both read and patch the loaded RAM
region live, without reflashing. Not yet done: writing into our code/hook region to change behaviour, then shoot
unplugged and read back.

**Camera-tested 2026-12-10: the no-reflash loop works.** With DEBUG.TXT on the card: over USB (MTP) wrote "USB!" over
the first 4 bytes of lg_ver (0x60f8eb9d) with mem_put1; unplugged (camera left on); a half-press built the log;
replugged and read lg_buf. The log's "Build:" line read "Build: USB!1-b9.1 (beta 9.1: ...)" (shutter event 2, 1 log
write this power-on). So a RAM edit to our loaded region, made over USB without reflashing, was used by the running
firmware. `verrestore` put "v0.4" back (power-off reverts it too). This proves the iterate-without-reflash loop for
data in the loaded region: edit over USB -> unplug -> shoot -> replug -> read. Still a data edit, not executable code;
a code-byte change is the next thing to try if wanted.

**Camera-tested 2026-12-10: a RAM edit over USB changed what the camera shows on screen.** fv_ver (0x60f968ba,
UTF-16, the version on our "Caduceus" line of MENU > wrench 6 > Firmware Version) was overwritten with "USB-TEST" over
USB (`Om3Usb.exe fwset USB-TEST`, mem_put1 per byte). Unplugged, opened the Firmware Version screen: our line read
"USB-TEST". So an edit to our loaded region, made over USB with no reflash, is read by the camera's own menu code and
shown on screen. Cosmetic, power-off reverts (or `fwset 0.41-b9.1`). The no-reflash loop is proven for data the
running firmware reads; patching an executable instruction is still untried.

**Camera-tested 2026-12-10: no shooting on any USB data connection.** RAW mode (pcapl) shows the same black /
"connected" screen as MTP: the shutter and menus are dead while plugged in. So opening the debug channel in RAW (the
mode gate at 0x618ce576 rejects kind 11) would gain nothing: there is no live-while-shooting path over USB on this
body. The hook idea is dropped. The usable loop stays: edit / read over USB -> unplug (camera on) -> shoot -> replug
-> read.

**Camera-tested 2026-12-10: power-off reverts a RAM edit.** After `fwset USB-TEST`, a power cycle restored the
Firmware Version line to "0.41-b9.1" with no action from us. Confirms every write through this channel is RAM-only and
undone by turning the camera off. A Linux/macOS port of the tool (`research/tools/adj-probe/om3usb.py`, pyusb) is
written but untested on hardware; the Windows tool is the tested reference.
