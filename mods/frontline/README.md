# Frontline

Frontline draws a nearest-tank boundary on the World of Tanks minimap in standard 15v15 Random Battles and their replays.

- Before the first enemy sighting, a faint dotted line splits the map halfway between two distinct opposing bases. Maps without such a pair start blank.
- Translucent green and red show the two teams' nearest-tank regions. A solid segment uses a currently spotted enemy. A dashed segment uses a last-known position with no age limit.
- Any ally passing within the configured distance retires that last-known position. A fresh sighting supplies a new position, and confirmed destruction removes the contact.
- If an enemy remains alive but all usable positions are gone, the last computed line remains as a faint dashed outline. An enemy that has never been spotted supplies no position. The outline clears when the last enemy is confirmed destroyed.

Hold **Ctrl** to use the cursor and open the **Frontline** controls above the minimap. Choose **50 m**, **100 m**, or **150 m** for the check distance. Larger distances use proximity as an estimate that an ally has checked the old position. Choose **Smooth** to round the line and shading together, or **Angular** for sharp corners. Changes apply immediately and persist in `mods/configs/frontline.json`. The defaults are **50 m** and **Angular**.

## Build and install

From the repository root in 64-bit PowerShell, with the game closed:

```powershell
$gameRoot = 'D:\Games\Wargaming.net\World_of_Tanks_EU'
.\Build-AndInstall.ps1 -Mod frontline -GameRoot $gameRoot
```

The installer selects the newest numbered folder under the client's `mods` directory. Add `-PackageOnly` to build `dist/frontline.wotmod` without modifying the client. To uninstall, close the game and remove `frontline.wotmod` from the corresponding numbered folder. Keep the settings file to preserve your selected distance.

The included native minimap movie was built for the EU 2.4.2.0 client. The build compares its source movies against the installed client and reports a mismatch. Frontline and other mods that provide `res/gui/flash/minimap.swf` share that asset path.

## Development

```powershell
.\Test-Mod.ps1 -Mod frontline
.\Build-AndInstall.ps1 -Mod frontline -GameRoot $gameRoot -PackageOnly
python -B mods/frontline/tools/verify_package.py mods/frontline/dist/frontline.wotmod
```

If the stock minimap changes, inspect its API and rebuild the movie and its checksum metadata with Java 17+ and FFDec 26.5.0:

```powershell
python -B mods/frontline/tools/build_minimap_ui.py --game-root $gameRoot --ffdec 'C:\Tools\ffdec'
```

In the game, confirm the opening line, updates after spotting and losing contact, minimap resizing, the distance selector and persistence, and cleanup when leaving the replay. The Python tests cover the geometry, contact lifecycle, config, and marker filtering.
