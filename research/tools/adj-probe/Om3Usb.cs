using System;
using System.Runtime.InteropServices;
using System.Collections.Generic;
using System.Text;
using System.Text.RegularExpressions;

[StructLayout(LayoutKind.Sequential)]
struct PROPERTYKEY { public Guid fmtid; public uint pid; public PROPERTYKEY(Guid g, uint p) { fmtid = g; pid = p; } }

[StructLayout(LayoutKind.Explicit, Size = 24)]
struct PROPVARIANT { [FieldOffset(0)] public ushort vt; [FieldOffset(8)] public uint ulVal; }

[ComImport, Guid("6848f6f2-3155-4f86-b6f5-263eeeab3143"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
interface IPortableDeviceValues {
    void GetCount(out uint c);
    void GetAt(uint i, ref PROPERTYKEY k, IntPtr v);
    void SetValue(ref PROPERTYKEY k, IntPtr v);
    void GetValue(ref PROPERTYKEY k, IntPtr v);
    void SetStringValue(ref PROPERTYKEY k, [MarshalAs(UnmanagedType.LPWStr)] string v);
    void GetStringValue(ref PROPERTYKEY k, [MarshalAs(UnmanagedType.LPWStr)] out string v);
    void SetUnsignedIntegerValue(ref PROPERTYKEY k, uint v);
    void GetUnsignedIntegerValue(ref PROPERTYKEY k, out uint v);
    void SetSignedIntegerValue(ref PROPERTYKEY k, int v);
    void GetSignedIntegerValue(ref PROPERTYKEY k, out int v);
    void SetUnsignedLargeIntegerValue(ref PROPERTYKEY k, ulong v);
    void GetUnsignedLargeIntegerValue(ref PROPERTYKEY k, out ulong v);
    void SetSignedLargeIntegerValue(ref PROPERTYKEY k, long v);
    void GetSignedLargeIntegerValue(ref PROPERTYKEY k, out long v);
    void SetFloatValue(ref PROPERTYKEY k, float v);
    void GetFloatValue(ref PROPERTYKEY k, out float v);
    void SetErrorValue(ref PROPERTYKEY k, int v);
    void GetErrorValue(ref PROPERTYKEY k, out int v);
    void SetKeyValue(ref PROPERTYKEY k, ref PROPERTYKEY v);
    void GetKeyValue(ref PROPERTYKEY k, out PROPERTYKEY v);
    void SetBoolValue(ref PROPERTYKEY k, int v);
    void GetBoolValue(ref PROPERTYKEY k, out int v);
    void SetIUnknownValue(ref PROPERTYKEY k, [MarshalAs(UnmanagedType.IUnknown)] object v);
    void GetIUnknownValue(ref PROPERTYKEY k, [MarshalAs(UnmanagedType.IUnknown)] out object v);
    void SetGuidValue(ref PROPERTYKEY k, ref Guid v);
    void GetGuidValue(ref PROPERTYKEY k, out Guid v);
    void SetBufferValue(ref PROPERTYKEY k, IntPtr v, uint n);
    void GetBufferValue(ref PROPERTYKEY k, out IntPtr v, out uint n);
    void SetIPortableDeviceValuesValue(ref PROPERTYKEY k, IPortableDeviceValues v);
    void GetIPortableDeviceValuesValue(ref PROPERTYKEY k, out IPortableDeviceValues v);
    void SetIPortableDevicePropVariantCollectionValue(ref PROPERTYKEY k, IPortableDevicePropVariantCollection v);
    void GetIPortableDevicePropVariantCollectionValue(ref PROPERTYKEY k, out IPortableDevicePropVariantCollection v);
}

[ComImport, Guid("89b2e422-4f1b-4316-bcef-a44afea83eb3"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
interface IPortableDevicePropVariantCollection {
    void GetCount(ref uint c);
    void GetAt(uint i, ref PROPVARIANT v);
    void Add(ref PROPVARIANT v);
}

[ComImport, Guid("625e2df8-6392-4cf0-9ad1-3cfa5f17775c"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
interface IPortableDevice {
    void Open([MarshalAs(UnmanagedType.LPWStr)] string id, IPortableDeviceValues clientInfo);
    void SendCommand(uint flags, IPortableDeviceValues p, out IPortableDeviceValues r);
    void Content(out IntPtr c);
    void Capabilities(out IntPtr c);
    void Cancel();
    void Close();
}


// Read-only USB tool for the OM-3 (MTP mode): camera memory and the Caduceus debug log through the factory debug
// shell. The only shell command it sends is mdump4, so it cannot change the camera.

static class U {
    static readonly Guid COMMON = new Guid("F0422A9C-5DC8-4440-B5BD-5DF28835658A");
    static readonly Guid MTPEXT = new Guid("4D545058-1A2E-4106-A357-771E0819FC56");
    const uint CMD_NO_DATA = 12, CMD_READ = 13, CMD_WRITE = 14, CMD_READ_DATA = 15, CMD_WRITE_DATA = 16, CMD_END = 17;
    const uint OP_ADJ_SESSION = 0x9034, OP_MODEL_DATA_IN = 0x902a, OP_MODEL_DATA_OUT = 0x902b;
    const uint SESSION_OPEN = 1, SESSION_CLOSE = 2, SKIP_TAKE_INIT = 0xa55a;
    const uint SUB_SHELL_CMD = 0x0f, SUB_SHELL_OUTPUT = 0x2f, SHELL_CAPTURE_AND_RUN = 0x3, SHELL_READ_AND_FREE = 0;
    const uint PTP_OK = 0x2001;
    const uint OUTPUT_LIMIT = 16385;           // the camera's capture ring is 16 KiB
    const uint CHUNK = 0x800;                  // bytes per mdump4: ~8.7 KB of text, under the ring
    const uint LOG_BUF = 0x60f8c670, LOG_SIZE = 9216;   // lg_buf / lg_bend - lg_buf in every build so far
    const string LOG_HEADER = "Caduceus for OM-3 debug log";
    const uint VERSION_STR = 0x60f8eb9d, VERSION_MAX = 0x60;   // lg_ver: the build's VERSION line
    const uint FWVER_STR = 0x60f968ba, FWVER_MAX = 15;        // fv_ver: version on the Firmware Version screen (UTF-16)
    static IPortableDevice dev;

    static IPortableDeviceValues NewValues() {
        return (IPortableDeviceValues)Activator.CreateInstance(Type.GetTypeFromCLSID(new Guid("0c15d503-d017-47ce-9016-7b3f978721cc")));
    }
    static PROPERTYKEY K(Guid g, uint p) { return new PROPERTYKEY(g, p); }
    static IPortableDeviceValues Send(uint cmdId, Action<IPortableDeviceValues> fill) {
        var v = NewValues();
        var cat = K(COMMON, 1001); var id = K(COMMON, 1002); var g = MTPEXT;
        v.SetGuidValue(ref cat, ref g); v.SetUnsignedIntegerValue(ref id, cmdId);
        fill(v);
        IPortableDeviceValues r; dev.SendCommand(0, v, out r);
        var hrk = K(COMMON, 1003); int hr; r.GetErrorValue(ref hrk, out hr);
        if (hr != 0) throw new Exception(string.Format("WPD command {0} failed, HRESULT 0x{1:x8}", cmdId, hr));
        return r;
    }
    static void SetOp(IPortableDeviceValues v, uint op, uint[] ps) {
        var opk = K(MTPEXT, 1001); v.SetUnsignedIntegerValue(ref opk, op);
        var col = (IPortableDevicePropVariantCollection)Activator.CreateInstance(Type.GetTypeFromCLSID(new Guid("08a99e2f-6d6d-4b80-af5a-baf2bcbe4cb9")));
        foreach (var p in ps) { var pv = new PROPVARIANT(); pv.vt = 19; pv.ulVal = p; col.Add(ref pv); }
        var pk = K(MTPEXT, 1002); v.SetIPortableDevicePropVariantCollectionValue(ref pk, col);
    }
    static uint Response(IPortableDeviceValues r) { var k = K(MTPEXT, 1003); uint c; r.GetUnsignedIntegerValue(ref k, out c); return c; }
    static void Check(uint code, string what) { if (code != PTP_OK) throw new Exception(string.Format("{0}: response 0x{1:x4}", what, code)); }

    static void NoData(uint op, params uint[] ps) { Check(Response(Send(CMD_NO_DATA, v => SetOp(v, op, ps))), "0x" + op.ToString("x4")); }
    static byte[] Read(uint op, params uint[] ps) {
        var r = Send(CMD_READ, v => SetOp(v, op, ps));
        var ck = K(MTPEXT, 1006); string ctx; r.GetStringValue(ref ck, out ctx);
        var sk = K(MTPEXT, 1007); ulong size; r.GetUnsignedLargeIntegerValue(ref sk, out size);
        uint n = (uint)Math.Min(size, OUTPUT_LIMIT);
        var bytes = new byte[0];
        if (n > 0) {
            IntPtr buf = Marshal.AllocCoTaskMem((int)n);
            var rr = Send(CMD_READ_DATA, v => {
                v.SetStringValue(ref ck, ctx);
                var nk = K(MTPEXT, 1008); v.SetUnsignedIntegerValue(ref nk, n);
                var dk = K(MTPEXT, 1012); v.SetBufferValue(ref dk, buf, n);
            });
            var dk2 = K(MTPEXT, 1012); IntPtr outp; uint got; rr.GetBufferValue(ref dk2, out outp, out got);
            bytes = new byte[got]; Marshal.Copy(outp, bytes, 0, (int)got); Marshal.FreeCoTaskMem(outp); Marshal.FreeCoTaskMem(buf);
        }
        Check(Response(Send(CMD_END, v => v.SetStringValue(ref ck, ctx))), "0x" + op.ToString("x4") + " end");
        return bytes;
    }
    static void Write(uint op, byte[] data, params uint[] ps) {
        var r = Send(CMD_WRITE, v => { SetOp(v, op, ps); var sk = K(MTPEXT, 1007); v.SetUnsignedLargeIntegerValue(ref sk, (ulong)data.Length); });
        var ck = K(MTPEXT, 1006); string ctx; r.GetStringValue(ref ck, out ctx);
        IntPtr buf = Marshal.AllocCoTaskMem(data.Length); Marshal.Copy(data, 0, buf, data.Length);
        Send(CMD_WRITE_DATA, v => {
            v.SetStringValue(ref ck, ctx);
            var nk = K(MTPEXT, 1010); v.SetUnsignedIntegerValue(ref nk, (uint)data.Length);
            var dk = K(MTPEXT, 1012); v.SetBufferValue(ref dk, buf, (uint)data.Length);
        });
        Marshal.FreeCoTaskMem(buf);
        Check(Response(Send(CMD_END, v => v.SetStringValue(ref ck, ctx))), "0x" + op.ToString("x4") + " end");
    }

    // Run one shell command, return what it printed.
    static string ShellText(string cmd) {
        Write(OP_MODEL_DATA_OUT, Encoding.ASCII.GetBytes(cmd), SUB_SHELL_CMD, SHELL_CAPTURE_AND_RUN);
        return Encoding.ASCII.GetString(Read(OP_MODEL_DATA_IN, SUB_SHELL_OUTPUT, SHELL_READ_AND_FREE));
    }
    // One mdump4 through the shell: returns the bytes it printed (32-bit words, little-endian).
    static byte[] Dump(uint addr, uint len) {
        string text = ShellText(string.Format("mdump4 {0:x} {1:x}", addr, len));
        var bytes = new List<byte>();
        foreach (Match m in Regex.Matches(text, @"^([0-9a-f]{8}):((?: [0-9a-f]{8}){1,4})", RegexOptions.Multiline)) {
            foreach (var w in m.Groups[2].Value.Trim().Split(' ')) bytes.AddRange(BitConverter.GetBytes(Convert.ToUInt32(w, 16)));
        }
        if (bytes.Count < len) throw new Exception(string.Format("mdump4 {0:x}: {1} of {2} bytes; output: {3}", addr, bytes.Count, len, text.Trim()));
        return bytes.GetRange(0, (int)len).ToArray();
    }
    const uint LINE = 16;                      // mdump4 starts at an address rounded down to this
    static byte[] ReadMem(uint addr, uint len) {
        uint start = addr & ~(LINE - 1), total = (addr - start + len + LINE - 1) & ~(LINE - 1);
        var all = new List<byte>();
        for (uint off = 0; off < total; off += CHUNK) all.AddRange(Dump(start + off, Math.Min(CHUNK, total - off)));
        return all.GetRange((int)(addr - start), (int)len).ToArray();
    }

    // Write one 32-bit word (mem_put4) and return the value the shell echoed back.
    static uint Put(uint addr, uint val) {
        string text = ShellText(string.Format("mem_put4 {0:x} {1:x}", addr, val));
        var m = Regex.Match(text, @"return\s+([0-9a-f]+)");
        if (!m.Success) throw new Exception("mem_put4: no echo; output: " + text.Trim());
        return Convert.ToUInt32(m.Groups[1].Value, 16);
    }
    static uint Get(uint addr) { var b = ReadMem(addr, 4); return BitConverter.ToUInt32(b, 0); }
    static void PutByte(uint addr, byte val) { ShellText(string.Format("mem_put1 {0:x} {1:x}", addr, val)); }
    static string Ascii(uint addr, uint len) {
        var b = ReadMem(addr, len); int e = Array.IndexOf(b, (byte)0, 0, (int)len); if (e < 0) e = (int)len;
        return Encoding.ASCII.GetString(b, 0, e);
    }
    static void Stamp(byte[] four) { for (uint i = 0; i < 4; i++) PutByte(VERSION_STR + i, four[i]); }
    static string AsciiUtf16(uint addr, uint chars) {
        var sb = new StringBuilder(); var b = ReadMem(addr, chars * 2);
        for (uint i = 0; i < chars; i++) { byte lo = b[i * 2]; if (lo == 0) break; sb.Append((char)lo); }
        return sb.ToString();
    }
    static void SetFwVer(string text) {
        for (uint i = 0; i < text.Length && i < FWVER_MAX; i++) { PutByte(FWVER_STR + i * 2, (byte)text[(int)i]); PutByte(FWVER_STR + i * 2 + 1, 0); }
        PutByte(FWVER_STR + (uint)text.Length * 2, 0); PutByte(FWVER_STR + (uint)text.Length * 2 + 1, 0);
    }

    static int Main(string[] a) {
        if (a.Length < 2 || !(a[1] == "log" || a[1] == "version" || a[1] == "writetest" || a[1] == "verstamp" || a[1] == "verrestore" || (a[1] == "fwset" && a.Length >= 3) || (a[1] == "read" && a.Length == 4) || (a[1] == "poke" && a.Length == 4))) {
            Console.WriteLine("usage: Om3Usb DEVICE_PATH writetest        (prove the write path, self-restoring)");
            Console.WriteLine("       Om3Usb DEVICE_PATH verstamp         (write USB! over the version string in RAM)");
            Console.WriteLine("       Om3Usb DEVICE_PATH verrestore       (put v0.4 back)");
            Console.WriteLine("       Om3Usb DEVICE_PATH fwset STRING     (version on the camera's Firmware Version screen)");
            Console.WriteLine("       Om3Usb DEVICE_PATH version          (the running build's name)");
            Console.WriteLine("usage: Om3Usb DEVICE_PATH log [OUT.TXT]   (the Caduceus debug log, live)");
            Console.WriteLine("       Om3Usb DEVICE_PATH read ADDR LEN   (hex; prints a hex dump)");
            Console.WriteLine("       Om3Usb DEVICE_PATH poke ADDR HEX   (write bytes in RAM, mem_put1 each; power-off reverts)");
            return 2;
        }
        dev = (IPortableDevice)Activator.CreateInstance(Type.GetTypeFromCLSID(new Guid("728a21c5-3d9e-48d7-9810-864848f0f404")));
        dev.Open(a[0], NewValues());
        bool opened = false;
        try {
            NoData(OP_ADJ_SESSION, SESSION_OPEN, SKIP_TAKE_INIT); opened = true;
            if (a[1] == "fwset") {
                Console.WriteLine("fw version before: {0}", AsciiUtf16(FWVER_STR, FWVER_MAX));
                SetFwVer(a[2]);
                Console.WriteLine("fw version after : {0}", AsciiUtf16(FWVER_STR, FWVER_MAX));
                return 0;
            } else if (a[1] == "verstamp" || a[1] == "verrestore") {
                byte[] four = a[1] == "verstamp" ? new byte[] { 0x55, 0x53, 0x42, 0x21 } : new byte[] { 0x76, 0x30, 0x2e, 0x34 };
                Console.WriteLine("version before: {0}", Ascii(VERSION_STR, 32));
                Stamp(four);
                Console.WriteLine("version after : {0}", Ascii(VERSION_STR, 32));
                return 0;
            } else if (a[1] == "writetest") {
                Put(LOG_BUF + 0x100, 0);   // clear the marker left by an earlier aborted run
                uint target = LOG_BUF + 0x200, marker = 0xa5a5a5a5;
                uint before = Get(target);
                Console.WriteLine("{0:x8}: before   = {1:x8}", target, before);
                if (before != 0) throw new Exception("target not zero; aborting to stay reversible");
                uint echo = Put(target, marker);
                Console.WriteLine("{0:x8}: wrote    = {1:x8} (shell echoed {2:x8})", target, marker, echo);
                uint after = Get(target);
                Console.WriteLine("{0:x8}: readback = {1:x8} -> {2}", target, after, after == marker ? "WRITE WORKS" : "MISMATCH");
                uint rEcho = Put(target, before);
                uint restored = Get(target);
                Console.WriteLine("{0:x8}: restored = {1:x8} -> {2}", target, restored, restored == before ? "ok" : "RESTORE FAILED");
                return (after == marker && restored == before) ? 0 : 1;
            } else if (a[1] == "poke") {
                uint addr = Convert.ToUInt32(a[2], 16);
                string hex = a[3];
                if (hex.Length == 0 || hex.Length % 2 != 0) throw new Exception("HEX must be an even number of hex digits");
                var want = new byte[hex.Length / 2];
                for (int i = 0; i < want.Length; i++) want[i] = Convert.ToByte(hex.Substring(i * 2, 2), 16);
                Console.WriteLine("before: {0}", BitConverter.ToString(ReadMem(addr, (uint)want.Length)).ToLower());
                for (uint i = 0; i < want.Length; i++) PutByte(addr + i, want[i]);
                Console.WriteLine("after : {0}", BitConverter.ToString(ReadMem(addr, (uint)want.Length)).ToLower());
            } else if (a[1] == "read") {
                uint addr = Convert.ToUInt32(a[2], 16), len = Convert.ToUInt32(a[3], 16);
                var b = ReadMem(addr, len);
                for (int i = 0; i < b.Length; i += 16) {
                    var line = new byte[Math.Min(16, b.Length - i)]; Array.Copy(b, i, line, 0, line.Length);
                    Console.WriteLine("{0:x8}: {1}", addr + i, BitConverter.ToString(line).Replace('-', ' ').ToLower());
                }
            } else if (a[1] == "version") {
                var b = ReadMem(VERSION_STR, VERSION_MAX);
                int end = Array.IndexOf(b, (byte)0); if (end < 0) end = b.Length;
                Console.WriteLine(Encoding.ASCII.GetString(b, 0, end));
            } else {
                var b = ReadMem(LOG_BUF, LOG_SIZE);
                int end = Array.IndexOf(b, (byte)0); if (end < 0) end = b.Length;
                string text = Encoding.ASCII.GetString(b, 0, end);
                if (!text.StartsWith(LOG_HEADER)) Console.WriteLine("no debug log in memory (DEBUG.TXT on the card, then a half-press, fills it)");
                if (a.Length > 2) System.IO.File.WriteAllText(a[2], text); else Console.Write(text);
            }
            return 0;
        } catch (Exception e) { Console.WriteLine("error: " + e.Message); return 1; }
        finally {
            if (opened) { try { NoData(OP_ADJ_SESSION, SESSION_CLOSE); } catch (Exception e) { Console.WriteLine("close error: " + e.Message); } }
            dev.Close();
        }
    }
}
