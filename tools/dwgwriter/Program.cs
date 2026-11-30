// dwgwriter <drawing.dxf> <drawing.dwg> [AC1032]
// Loads the drawing saved by the Lining Copilot and writes it as a native AutoCAD DWG with ACadSharp.
// Version codes: AC1032 = AutoCAD 2018 (default), AC1027 = 2013, AC1024 = 2010, AC1018 = 2004, AC1015 = 2000.
using ACadSharp;
using ACadSharp.IO;

if (args.Length < 2)
{
    Console.Error.WriteLine("usage: dwgwriter <in.dxf> <out.dwg> [AC1032|AC1027|AC1024|AC1018|AC1015]");
    return 2;
}
try
{
    CadDocument doc;
    using (var reader = new DxfReader(args[0]))
    {
        doc = reader.Read();
    }
    var version = args.Length > 2 ? Enum.Parse<ACadVersion>(args[2], true) : ACadVersion.AC1032;
    doc.Header.Version = version;
    using (var writer = new DwgWriter(args[1], doc))
    {
        writer.Write();
    }
    Console.WriteLine($"ok {args[1]} ({version})");
    return 0;
}
catch (Exception e)
{
    Console.Error.WriteLine($"{e.GetType().Name}: {e.Message}");
    return 1;
}
