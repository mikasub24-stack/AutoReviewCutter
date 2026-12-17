# Muse Live3D 1.26.54 — progress and retry hotfix

This branch records the **source patch** shipped in the 1.26.54 installer.
It is not a new installer, GitHub Release, or a full 1.26.54 source snapshot.
The public base is the 1.26.47 tag; the patch targets the exact **1.26.52 Muse
source** (the packaged app.asar's source files), not that public tag.

From a checkout matching 1.26.52, with `MuseVideoStudio/src` present:

```sh
git apply --check /path/to/live3d-status-and-retry.patch
git apply /path/to/live3d-status-and-retry.patch
```

Contains the 1.26.53 and 1.26.54 renderer progress, elapsed wait, live log
and non-retryable scene-validation changes. Transient failures retain the
existing retry behavior. No scene assets, project data, or build workflows
were changed. App version and build metadata are deliberately excluded.

Verification: applied to the exact three 1.26.52 source files, compared
byte-for-byte with the 1.26.54 files, and checked their Node syntax. A Windows
log reported the data error and halted without an automatic retry; this is
not evidence of a successful scene render.

The Ariobarzanes scene data error and the four separately reported visual
issues are not repaired here.
