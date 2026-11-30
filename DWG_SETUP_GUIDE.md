# DWG output (ACadSharp) + safety lining update – setup guide

Date: 30 Nov 2026 · From: Dhanashree

## What this update does

1. **DWG output.** Every Generate now also writes a real AutoCAD DWG for each of the 8 drawing sets
   (lining_ga, brick_shapes, lining_layers, zone_drawings, bottom_layout, shape_drawings, mhp_drawings,
   taphole_drawings). They appear in the download list, in Download all (ZIP) and as a "DWG" button on each
   drawing tab. The DWG is written by our own small tool `tools/dwgwriter` built on **ACadSharp**
   (MIT licence, free for commercial use). **ODA File Converter is not needed.**
2. **Permanent (safety) lining – Sumit's TRL method** (step 5): bottom BSM-1 per layer, lower cone LC-1/LC-2,
   barrel TYP1/TYP2 from the TRL library, top cone TM-1/TM-2, counts rounded up per course; the BOM uses
   these counts and the GA draws the permanent rows at their real heights.

If the DWG tool is not built, nothing breaks: generation finishes, DXF/PDF are delivered and the log says
"DWG not made - dwgwriter is not built yet".

## Files in this zip (copy them into the project, same paths)

| File | New / replace | Part of |
|---|---|---|
| `app/services/part3_lining/lining/pages.py` | replace | DWG (runs the DWG writer after each drawing set) |
| `ui/app.html` | replace | DWG buttons + safety lining step 5 |
| `app/services/part3_lining/lining/bom.py` | replace | safety lining (BOM uses step-5 counts) |
| `app/services/part3_lining/service.py` | replace | safety lining (passes step-5 result, derived brick shapes) |
| `app/services/part3_lining/lining/drawings.py` | replace | safety lining (permanent rows at real heights on the GA) |
| `app/api/v1/routes_lining.py` | replace | safety lining (sends TRL TYP bricks to the UI) |
| `tools/dwgwriter/Program.cs` | **new folder** | DWG writer source |
| `tools/dwgwriter/dwgwriter.csproj` | new | DWG writer project (pulls ACadSharp from NuGet) |
| `tools/dwgwriter/README.md` | new | short build notes |
| `tools/dwgwriter/.gitignore` | new | keeps bin/ obj/ publish/ out of git |

Nothing in extraction (part1 / part2) is changed. No new Python packages.

---

## Part A – Build the DWG writer (once, on a PC with .NET 8 SDK)

The server and the client PCs do **not** need .NET. Only the PC that builds the tool needs the SDK.
The built file is self-contained (.NET is packed inside it).

### A1. Install .NET 8 SDK (once per build PC)

1. Open https://dotnet.microsoft.com/download/dotnet/8.0
2. Under **SDK 8.0.x** click **Windows x64**, install (Next → Next → Finish).
3. Close and reopen the terminal (VS Code: close VS Code completely and reopen), then check:
   ```
   dotnet --version
   ```
   Expected: `8.0.xxx`

### A2. Build for Windows (to test on the PC)

```
cd "<project folder>\tools\dwgwriter"
dotnet publish -c Release -r win-x64 --self-contained true -p:PublishSingleFile=true -o publish
```
Expected last line: `dwgwriter -> ...\tools\dwgwriter\publish\`
Result: `tools\dwgwriter\publish\dwgwriter.exe` (about 69 MB).

### A3. Build for Linux (for the EC2 server)

```
cd "<project folder>\tools\dwgwriter"
dotnet publish -c Release -r linux-x64 --self-contained true -p:PublishSingleFile=true -o publish-linux
```
Result: `tools\dwgwriter\publish-linux\dwgwriter` (no extension).

---

## Part B – Check the DWG writer by hand

### On Windows (PowerShell, in `tools\dwgwriter`)

Take any `*_lining_ga.dxf` from an earlier lining package, copy it to `C:\temp`, then:
```
.\publish\dwgwriter.exe "C:\temp\LC_BOF_2026_018_test_1_lining_ga.dxf" "C:\temp\lining_ga.dwg"
```
Expected output: `ok C:\temp\lining_ga.dwg (AC1032)` and the file `C:\temp\lining_ga.dwg`.

### On the server (Linux)

```
cd /home/ubuntu/refractory-server
./tools/dwgwriter/publish/dwgwriter /path/to/some_lining_ga.dxf /tmp/test.dwg
ls -l /tmp/test.dwg
```
Expected output: `ok /tmp/test.dwg (AC1032)` and a file of some hundred KB.

Open the DWG in AutoCAD or the free Autodesk **DWG TrueView**, type `AUDIT` – no errors expected.

---

## Part C – Host on the EC2 server

Server folder (from `deploy/refractory.service`): `/home/ubuntu/refractory-server`, service `refractory`.

1. Upload the files of this zip into the same paths under `/home/ubuntu/refractory-server/` (WinSCP).
2. Create the folder and upload the **Linux** build from A3:
   ```
   mkdir -p /home/ubuntu/refractory-server/tools/dwgwriter/publish
   ```
   Upload `publish-linux/dwgwriter` to `/home/ubuntu/refractory-server/tools/dwgwriter/publish/dwgwriter`
   (the file name must be exactly `dwgwriter`, inside a folder called `publish`).
3. Make it executable and restart the app:
   ```
   chmod +x /home/ubuntu/refractory-server/tools/dwgwriter/publish/dwgwriter
   sudo systemctl restart refractory
   sudo systemctl status refractory --no-pager
   ```
4. Quick check that the app finds the tool:
   ```
   cd /home/ubuntu/refractory-server
   ./venv/bin/python -c "from app.services.part3_lining.lining.pages import find_dwg_writer; print(find_dwg_writer())"
   ```
   Expected: `/home/ubuntu/refractory-server/tools/dwgwriter/publish/dwgwriter` (not `None`).
5. Do Part B (server) once by hand.

No .NET install, no ODA, no xvfb needed on the server.

## Part D – Check in the app

1. Open the app (desktop exe or browser), run a job through the wizard, Step 14 → **Generate**.
2. Expected:
   - Download list shows 8 `.dwg` files (`<job>_lining_ga.dwg` … `<job>_taphole_drawings.dwg`)
   - each drawing tab shows a **DWG** button next to DXF / PDF / PNG
   - **Download all (ZIP)** contains the DWG files
   - Step log has **no** "DWG not made" line
3. Open 2–3 DWGs in AutoCAD / DWG TrueView: `AUDIT` clean, dimensions match the PDF, layers, text,
   hatches and A1 layout tabs present. Report anything missing to Dhanashree.

## Part E – Safety lining quick check (step 5)

New jobs start step 5 with "TRL safety design (radius-ratio)" for every zone. With 2 bottom layers and
Sumit's diameters (lower cone Ø5942, barrel Ø7570, top cone neck Ø4080, top cone ends at 9395, MHP 10)
the result is 1079 BSM-1 / 1295 LC / 5406 TYP / 1292 TM = 9072 bricks, 106.91 t – same as Sumit's record.
The bottom starts with 1 layer; the user can increase it in step 5.

## Optional settings (environment variables)

| Variable | Values | Use |
|---|---|---|
| `DWG_VERSION` | `R2018` (default), `R2013`, `R2010`, `R2004`, `R2000` | client uses an older AutoCAD |
| `DWG_WRITER` | full path of the tool | tool kept outside `tools/dwgwriter/publish/` |

On the server add them to the `[Service]` section of the systemd unit, e.g. `Environment=DWG_VERSION=R2013`,
then `sudo systemctl daemon-reload && sudo systemctl restart refractory`.

## When to rebuild the tool

Only when `tools/dwgwriter/Program.cs` or `dwgwriter.csproj` changes. Changes to Python files or
`ui/app.html` need only an app restart.

## Troubleshooting

| Symptom | Fix |
|---|---|
| `dotnet` is not recognized | Close and reopen the terminal / VS Code after installing the SDK |
| Log: "dwgwriter is not built yet" | Tool not at `tools/dwgwriter/publish/dwgwriter(.exe)`; check the path and file name |
| Log: "DWG writer failed: Permission denied" (server) | `chmod +x tools/dwgwriter/publish/dwgwriter` |
| Log: "DWG writer failed: …" (other) | Run the tool by hand (Part B) on that set's DXF and send the message to Dhanashree |
| DWG opens but something is missing | Note which drawing and what is missing (hatch, text, layout tab) and send a screenshot |
