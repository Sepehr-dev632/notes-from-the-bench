# Scripting EasyEDA Pro 4.x from the command line: what works and the traps

**TL;DR:** EasyEDA Pro 4.1 ships its own CLI. `easyeda-pro.exe invoke` runs your JavaScript inside the editor window that is already open, so a script can place parts, route, pour, run DRC and export DSN while you watch. The rules that matter:
- **Run one CLI process at a time.**
- **Wrap every write in one command group,** so it is one undo step.
- **Draw fills as closed polygons.**
- **Never change a part's Footprint attribute through the API.** It corrupts the part, and every later save fails.

## Context

We drove the editor from Git Bash on Windows, on PCB and schematic copies of a 2-layer board. Version: EasyEDA Pro **4.1.126**, Pro API runtime 0.3.99. Signatures were checked against the `api-types.d.ts` that ships with the client.

## How to run code

```bash
E=/c/easyeda-pro/easyeda-pro.exe
"$E" session list                                   # pick the window you opened, by title
"$E" invoke --session <id> --code-file D:/abs/task.js --args '{"dx":100}' --timeout 120000
```

`task.js` is an **async function body**:

```js
const A = __CLI__.args || {};
const doc = await eda.dmt_SelectControl.getCurrentDocumentInfo();
if (!doc || doc.documentType !== 3 || doc.uuid !== A.pcbUuid) throw new Error('wrong document');  // 3 = PCB
const { groupId } = await eda.pcb_Document.beginCommandGroup('my change');
try {
  // ... edits ...
  await eda.pcb_Document.commitCommandGroup(groupId);
} catch (e) { await eda.pcb_Document.rollbackCommandGroup(groupId); throw e; }
return { ok: true };
```

## What worked (live, 4.1.126)

- **Primitives:** tracks, arcs, vias, pads, silkscreen text; `modify()` to move, rotate or resize. Each call takes about 10–40 ms.
- **Parts from the library:** `lib_Device.getByLcscIds('C25804')`, then `pcb_PrimitiveComponent.create(...)`. This places the part on the PCB without going through the schematic, so DRC then reports a netlist mismatch. That is expected.
- **Undo:** `beginCommandGroup` → `commitCommandGroup` → one `undoLastCommandGroup()` removes the whole block.
- **Pours:** `pcb_PrimitivePour.create(net, layer, polygon)`, then `rebuildCopperRegionsByLayer([1, 2])`. (`rebuildAllCopperRegions()` returned an empty list for us.)
- **Stitching vias by script:** a few hundred vias on a grid in about 2 s, each run its own undo group.
- **Autorouting loop:**
  1. `pcb_ManufactureData.getDsnFile()`. It returns null until the board has an outline.
  2. Run FreeRouting headless.
  3. `pcb_Document.importAutoRouteSesFile(file)` reads the result back. The API import keeps existing unlocked tracks.
- **MCP mode:** `easyeda-pro.exe --mcp stdio` exposes three meta-tools (`help`, `discover`, `call`) over the same command tree.

## Traps

| Trap | What happens | Do this |
|---|---|---|
| Parallel CLI calls | Each call starts an Electron process tree (~600 MB). A parallel fan-out pinned the PC at 100 % CPU and ~8 GB RAM | Strictly one `easyeda-pro.exe` at a time. Put long waits inside one invoke. Kill the whole process tree after `--mcp` |
| PowerShell | stdout of the CLI is lost | Use Git Bash (or capture to a file) |
| `ok: true` | Only means the JS ran, not that it did what you wanted | Re-read the result inside the script and `throw` on mismatch |
| Closing windows | `session close` on a window the user opened destroys it | Only `invoke` into user windows. Never close, stop or switch mode |
| Units / axes | PCB uses **mil** with **Y up**; the schematic uses 0.01 inch | Convert explicitly (1 mm = 39.3701 mil) |
| Fills | `pcb_PrimitiveFill.create` with an open polygon fails with a "primitiveId" error and **rolls back the whole command group** | Close the polygon (last point = first point). Put fills in their own group |
| Vias after tracks | Vias created after the tracks were not counted as connected until recreated | Create vias first, or recreate them |
| SES import | Re-creates protected vias | De-duplicate vias afterwards. Pass long SES text inside the script file (Windows argument length) |
| `IPCB_Polygon.discretize()` | "Not implemented" in this runtime | Parse the polygon source array yourself |
| Schematic net rename | `sch_PrimitiveWire.modify(id, {net})` sometimes does nothing, silently, especially when a label already sits on the wire | Re-read the netlist after every rename. If it didn't apply, delete the wire and `create` it with the net |
| Part replace | `sch_SourcePrimitiveComponent.replace` is rejected when the symbol size or pin positions differ by more than about 5 % | Delete and re-create the part so its pins land on the existing wires |
| **Footprint attribute** | Changing a part's Footprint attribute via `sch_PrimitiveAttribute.modify` to a footprint outside the project **corrupts the part data**. From then on **every save fails** ("Found abnormal data… Footprint") | Never do it. Use a library device that already has the footprint, or change it in the GUI |
| Silent save failures | `save()` returns `false` without an exception | Check that `sch_Document.save()` returns `true`. If not, read `sys_Log.find('abnormal', ['error'])`: it names the broken attribute and the part id |

## Working habits

- **Back up first:** copy the project file before any write session, and test new scripts on a throwaway board first.
- **Guard every script:** check the active document's UUID before writing anything.
- **One task, one undo group:** keep one `invoke` per logical task, so the user can undo it with one Ctrl+Z.
- **Let the user see:** select and zoom to what you changed (`doSelectPrimitives` + `zoomToSelectedPrimitives`).
- **Verify by netlist and DRC:** compare the netlist with your spec pin by pin, and run DRC (`pcb_Drc.check`) after each block. Screenshots are not enough.

## References

- EasyEDA Pro user guide and API docs: <https://prodocs.easyeda.com/>
- EasyEDA Pro download (the client includes the CLI): <https://easyeda.com/page/download>
- FreeRouting, the Specctra DSN/SES autorouter (in our test, 2.5.0 needed Java 25; Java 21 failed with class version 69): <https://github.com/freerouting/freerouting>

*Found while laying out a 2-layer board with scripted help, December 2026.*
