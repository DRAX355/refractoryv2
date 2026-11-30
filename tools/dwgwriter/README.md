# dwgwriter - native DWG output (ACadSharp, MIT licence)

The Lining Copilot draws every drawing set once. After each set is saved, the server runs this small tool,
which writes the same drawing as a native AutoCAD DWG (lining_ga.dwg, brick_shapes.dwg, ...). The DWG files then
appear in the download list, the ZIP and the DWG button of each drawing tab.

## Build it once (Windows PC)

1. Install the .NET 8 SDK (free): https://dotnet.microsoft.com/download/dotnet/8.0 -> "SDK x64" for Windows.
2. Open Command Prompt in this folder (tools\dwgwriter) and run:

       dotnet publish -c Release -r win-x64 --self-contained true -p:PublishSingleFile=true -o publish

3. You now have tools\dwgwriter\publish\dwgwriter.exe. Restart the app - nothing else to set.
   (The .exe runs without .NET installed, so it can be copied to any Windows PC with the project.)

## Linux server (EC2)

Build on any machine with the .NET 8 SDK:

    dotnet publish -c Release -r linux-x64 --self-contained true -p:PublishSingleFile=true -o publish

Copy publish/dwgwriter to tools/dwgwriter/publish/ on the server and run `chmod +x dwgwriter`.

## Options (environment variables, optional)

- DWG_VERSION = R2018 (default) / R2013 / R2010 / R2004 / R2000 - for older AutoCAD versions
- DWG_WRITER  = full path of dwgwriter(.exe) if it is kept somewhere else

## Quick test by hand

    publish\dwgwriter.exe C:\path\lining_ga.dxf C:\path\lining_ga.dwg

Open the DWG in AutoCAD or the free DWG TrueView, run AUDIT, and compare layers, text, dimensions,
hatches and the A1 layout tabs with the PDF.
