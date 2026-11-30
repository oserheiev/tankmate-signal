# Mods monorepo design

Tankmate Signal moves to `mods/tankmate-signal/`. Each mod owns its code, assets, tests, build script, verifier, and `VERSION`. Shared repository commands discover mods from their folders and take an explicit mod ID. Keeping packaging inside each mod lets future mods work with their own assets and game hooks.

The shared workflow expects a mod's `Build-AndInstall.ps1` to accept `-GameRoot` and `-PackageOnly` and produce `dist/<mod-id>.wotmod`. Regression tests live in `tests/`. Release verification uses `tools/verify_package.py` with the package path and `--release-version`.

Tankmate Signal's editable Python, ActionScript, and translations live in `src/`. Bundled movies and their build metadata live in `assets/scaleform/`. The two old DDS files live in `assets/legacy/`. Package builds still generate PNGs. Game-facing entry names, config, and package identity stay the same.

CI checks the mods touched by a change. Shared changes and unavailable comparisons trigger all current mods. Root documentation changes can skip mod tests. Releases are manual, selected by mod ID, and independently versioned and tagged. Publish runs build the tip of `main` when their turn starts. Publishing updates only the selected mod's `VERSION` and lists commits that touched the mod in its release notes. Existing tags and releases remain available.

## Approaches considered

The repository will use shared commands that delegate to each mod's build and verifier. A single shared build script would require predicting which Tankmate Signal steps future mods need. A central registry would add a second place to edit when adding a mod. Filesystem discovery and a standard output path give the shared commands a fixed interface without either dependency.
