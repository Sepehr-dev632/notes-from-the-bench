# Driving a running SOLIDWORKS from Python (pywin32 COM): what works and what bites

**TL;DR:** `GetActiveObject("SldWorks.Application")` gives Python full control of the SOLIDWORKS session you already have open. The API works in **metres**, wants typed `VARIANT`s for empty out-arguments, and only edits the document you **activated**. Some operations (splitting cuts, undo after delete) fail in ways the GUI never shows, so check every result by geometry.

## Context

We drove SOLIDWORKS 2026 from Python on Windows to edit an enclosure assembly: moving components, adding holes, countersinks and inserts, splitting a printed part in two, and checking interference. The user kept working in the GUI while scripts ran.

## Setup

```python
import pythoncom
from win32com.client import GetActiveObject, VARIANT

sw = GetActiveObject("SldWorks.Application")      # attach, don't start a new instance
NONE = VARIANT(pythoncom.VT_DISPATCH, None)        # empty callout / out-object
ERR  = VARIANT(pythoncom.VT_BYREF | pythoncom.VT_I4, 0)
MM   = 0.001                                       # API lengths are metres

def get_doc(name):
    """Find an open document by title or file name (GetOpenDocumentByName was unreliable for us)."""
    import os
    key = os.path.splitext(os.path.basename(name))[0].lower()
    for d in sw.GetDocuments or []:
        if os.path.splitext(d.GetTitle)[0].lower() == key or \
           os.path.splitext(os.path.basename(d.GetPathName))[0].lower() == key:
            return d
```

## Gotchas

| Area | What happens | What to do |
|---|---|---|
| Units | Every length in and out is metres; angles are radians | Multiply by `0.001` on the way in and by `1000` on the way out. Print mm in logs |
| Active document | `SketchManager` / `FeatureManager` calls on a part that is not the active document fail or act on the wrong one | `sw.ActivateDoc3(title, False, 0, ERR)` before editing; re-activate the assembly afterwards |
| Out-arguments | Passing plain `None` where the API expects a callout raises a type mismatch | Use `VARIANT(pythoncom.VT_DISPATCH, None)`. Exception we hit: `Body2.Select2` accepted plain `None` |
| Properties vs methods | Late binding exposes some getters as properties. Calling `GetInterferenceBody()` fails | Read it as a property: `it.GetInterferenceBody` |
| Cut that splits a body | A cut that leaves two bodies needs a "bodies to keep" choice; through the API it just **fails** | Extrude the cutting tool as a separate body (`Merge=False`), then `InsertCombineFeature` with subtract |
| Combine (add) | `InsertCombineFeature(15903, …)` (add) wants `MainBody=None` and **all** bodies in the tool list. Bodies that only touch face-to-face do not join | Give the pieces a small overlap so they actually intersect |
| Undo | `EditUndo2` after `DeleteSelection2` once did **not** restore the feature, with no error | Don't rely on undo. Verify by volume / bounding box, or by ray-probing a few points, before and after |
| Feature order | A feature early in the tree that fuses regions can make a later `DeleteBody` remove more than intended | Add new geometry as new features at the **end** of the tree |
| Stored body references | Some features (e.g. move/copy body) store their target by the name of the last feature; adding or removing features before them re-points them | Re-select bodies after editing the tree above such features |
| Suppressed parts | Interference checks ignore suppressed components, so a crowded assembly can report 0 | Unsuppress temporarily, check, then restore the user's state |

`InsertCombineFeature` operation codes come from `swBodyOperationType_e`: 15901 intersect, 15902 subtract, 15903 add.

## Habits that kept the model safe

- **Backup first:** copy the assembly folder before any script that changes geometry.
- **One script per change:** small single-purpose scripts (holes, countersinks, a move) are easy to re-run and easy to undo by hand.
- **Verify by geometry:** read volumes, bounding boxes and mass properties before and after. A feature can rebuild "OK" and still be wrong.
- **Check references:** list each document's dependencies after moving files, so the assembly doesn't silently point at an old copy.
- **Save explicitly:** loop over open documents, save the modified ones, and log which were saved.

## References

- SOLIDWORKS API Help (ISldWorks, IModelDoc2, IFeatureManager): <https://help.solidworks.com/2024/english/api/sldworksapiprogguide/Welcome.htm>
- `IFeatureManager::InsertCombineFeature` and `swBodyOperationType_e`: in the same API Help
- pywin32 (`win32com.client`, `VARIANT`): <https://github.com/mhammond/pywin32>

*Found while scripting changes to a 3D-printed enclosure assembly, November 2026.*
