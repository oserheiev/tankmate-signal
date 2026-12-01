using System;
using System.ComponentModel;
using System.IO;
using System.Runtime.InteropServices;
using System.Text;

public static class WotmodBuilder
{
    [DllImport("kernel32.dll", CharSet = CharSet.Unicode, SetLastError = true)]
    private static extern IntPtr LoadLibrary(string path);

    [DllImport("kernel32.dll", ExactSpelling = true)]
    private static extern IntPtr GetProcAddress(IntPtr library, string name);

    [DllImport("kernel32.dll")]
    private static extern bool FreeLibrary(IntPtr library);

    [UnmanagedFunctionPointer(CallingConvention.Cdecl)]
    private delegate void Initialize(int installSignals);

    [UnmanagedFunctionPointer(CallingConvention.Cdecl)]
    private delegate int RunScript([MarshalAs(UnmanagedType.LPStr)] string script);

    [UnmanagedFunctionPointer(CallingConvention.Cdecl)]
    private delegate void FinalizePython();

    private static IntPtr Export(IntPtr library, string name)
    {
        IntPtr address = GetProcAddress(library, name);
        if (address == IntPtr.Zero)
            throw new EntryPointNotFoundException(name);
        return address;
    }

    public static void Run(string dll, string script)
    {
        IntPtr library = LoadLibrary(dll);
        if (library == IntPtr.Zero)
            throw new Win32Exception(Marshal.GetLastWin32Error());

        try
        {
            var initialize = Marshal.GetDelegateForFunctionPointer<Initialize>(Export(library, "Py_InitializeEx"));
            var run = Marshal.GetDelegateForFunctionPointer<RunScript>(Export(library, "PyRun_SimpleString"));
            var finalize = Marshal.GetDelegateForFunctionPointer<FinalizePython>(Export(library, "Py_Finalize"));
            Marshal.WriteInt32(Export(library, "Py_NoSiteFlag"), 1);
            Marshal.WriteInt32(Export(library, "Py_IgnoreEnvironmentFlag"), 1);
            initialize(0);

            try
            {
                if (run(script) != 0)
                    throw new InvalidOperationException("Python 2.7 could not compile the mod.");
            }
            finally
            {
                finalize();
            }
        }
        finally
        {
            FreeLibrary(library);
        }
    }

    // The WoT mod loader requires ZIP method 0. .NET Framework emits method 8
    // even when ZipArchive is given CompressionLevel.NoCompression.
    public static void WritePackage(string path, string manifest, string[] assetNames, string[] assetPaths)
    {
        byte[][] names = new byte[assetNames.Length + 1][];
        byte[][] contents = new byte[names.Length][];
        names[0] = Encoding.ASCII.GetBytes("meta.xml");
        contents[0] = Encoding.UTF8.GetBytes(manifest);
        for (int i = 0; i < assetNames.Length; ++i)
        {
            names[i + 1] = Encoding.ASCII.GetBytes(assetNames[i]);
            contents[i + 1] = File.ReadAllBytes(assetPaths[i]);
        }
        uint[] offsets = new uint[names.Length];
        uint[] checksums = new uint[names.Length];
        using (var writer = new BinaryWriter(File.Open(path, FileMode.CreateNew)))
        {
            for (int i = 0; i < names.Length; ++i)
            {
                offsets[i] = (uint)writer.BaseStream.Position;
                checksums[i] = Crc32(contents[i]);
                writer.Write(0x04034b50u);
                WriteZipEntryHeader(writer, names[i], contents[i], checksums[i]);
                writer.Write(names[i]);
                writer.Write(contents[i]);
            }

            uint directoryOffset = (uint)writer.BaseStream.Position;
            for (int i = 0; i < names.Length; ++i)
            {
                writer.Write(0x02014b50u);
                writer.Write((ushort)20); // version made by
                WriteZipEntryHeader(writer, names[i], contents[i], checksums[i]);
                writer.Write((ushort)0); // comment length
                writer.Write((ushort)0); // starting disk
                writer.Write((ushort)0); // internal attributes
                writer.Write(0u); // external attributes
                writer.Write(offsets[i]);
                writer.Write(names[i]);
            }

            uint directorySize = (uint)writer.BaseStream.Position - directoryOffset;
            writer.Write(0x06054b50u);
            writer.Write(0u); // both disk numbers
            writer.Write((ushort)names.Length);
            writer.Write((ushort)names.Length);
            writer.Write(directorySize);
            writer.Write(directoryOffset);
            writer.Write((ushort)0); // archive comment length
        }
    }

    private static void WriteZipEntryHeader(BinaryWriter writer, byte[] name, byte[] contents, uint checksum)
    {
        writer.Write((ushort)20); // version needed
        writer.Write((ushort)0); // flags
        writer.Write((ushort)0); // stored compression method
        writer.Write((ushort)0); // DOS time
        writer.Write((ushort)33); // DOS date, January 1, 1980
        writer.Write(checksum);
        writer.Write((uint)contents.Length); // compressed size
        writer.Write((uint)contents.Length); // uncompressed size
        writer.Write((ushort)name.Length);
        writer.Write((ushort)0); // extra field length
    }

    private static uint Crc32(byte[] contents)
    {
        uint crc = uint.MaxValue;
        foreach (byte value in contents)
        {
            crc ^= value;
            for (int bit = 0; bit < 8; ++bit)
            {
                crc = (crc >> 1) ^ ((crc & 1u) != 0 ? 0xedb88320u : 0u);
            }
        }
        return ~crc;
    }
}
