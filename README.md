# World of Tanks mods

| Mod | Description |
| --- | --- |
| [Tankmate Signal](mods/tankmate-signal/README.md) | Friend presence alerts and private messaging in battle. |
| [Frontline](mods/frontline/README.md) | Dynamic nearest-tank boundary on the battle minimap. |
| [WWII Facts](mods/wwii-facts/README.md) | A historical fact when the Random Battle HUD appears. |

## Test, build, and install

Run these commands from the repository root in 64-bit Windows PowerShell 5.1 or PowerShell 7. Tests and verification use Python 3. Packaging uses the game client's Python 2.7 runtime.

```powershell
$gameRoot = 'C:\Games\World_of_Tanks_EU'
.\Test-Mod.ps1 -Mod tankmate-signal
.\Build-AndInstall.ps1 -Mod tankmate-signal -GameRoot $gameRoot -PackageOnly
python -B mods/tankmate-signal/tools/verify_package.py mods/tankmate-signal/dist/tankmate-signal.wotmod
```

The package is written to `mods/<mod-id>/dist/<mod-id>.wotmod`. Close the game and omit `-PackageOnly` to install it.

## Add a mod

Create a folder under `mods/` with a lowercase ID such as `my-mod`. Mod IDs use lowercase letters, digits, and single hyphens between words.

- Add a `VERSION` containing a three-part version such as `0.1.0`.
- Add a `Build-AndInstall.ps1` that accepts `-GameRoot` and `-PackageOnly` and stages the package at `dist/<mod-id>.wotmod`. Package-only builds must leave the game files alone. In CI, the build root provides `win64/python27.dll`.
- Put the mod's Python 3 unittest suite in `tests/`. Use the mod directory as the working directory for its tests.
- Add `tools/verify_package.py` with a package path argument and a `--release-version` option. The verifier must exit nonzero if the package or release requirements fail.
- Add a mod README and link it from the table above.

CI discovers mods by their `VERSION` and build script. It tests changed mods individually. Shared code changes and unavailable Git comparisons run every mod's tests. Root documentation changes can skip mod tests.

## Release a mod

Open **Actions → Release mod → Run workflow** on `main`. Enter the folder name in **mod** and choose a version bump. Leave **Publish a GitHub Release** unchecked for a verified build artifact.

Publishing builds the tip of `main` when the run starts. It updates the selected mod's `VERSION`, creates a tag such as `tankmate-signal/v0.4.0`, and uploads its `.wotmod` and `SHA256SUMS.txt`. Release notes list commits that touched the selected mod. Existing Tankmate Signal releases keep their original tags. Start a fresh publish run if `main` advances during the build.
