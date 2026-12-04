# WWII Facts

WWII Facts shows one short historical fact above the ammunition and equipment bar when the HUD is ready in Standard, Encounter, and Assault Random Battles. The card stays up through the countdown and remains visible after battle start until it has met the minimum display time, 10 seconds by default. Its display timer pauses while the game is minimized or the HUD is hidden and resumes when the card is visible again. The card fades out over one second. The catalog includes 1,045 facts in English, Russian, and Ukrainian, covering the war in Europe and the Pacific, civilian life, equipment, and logistics. The mod uses the client language with English as the fallback. Facts are shuffled and shown once each per cycle, with progress kept between launches.

Under **Settings → Mods → WWII Facts**, use **Enable mod** to turn the card on or off and **Card size** to select 80%, 100%, or 125%. The card is enabled at 100% by default. **Apply** or **OK** saves changes and **Cancel** discards them. The file `mods/configs/wwii_facts.json` stores preferences and rotation progress.

Set `"min_display_seconds": 10` in that file to control the minimum visible time. Use a whole number of seconds of 10 or more. The mod reads the value in each new battle and uses 10 when the setting is missing or invalid.

The welcome window appears in the Garage the first time you use the mod. It explains when the card appears and shows an example fact. Select **Got it** to dismiss it or open it again later from **About this mod** in the Garage settings.

WWII Facts works on its own and shares the native **Mods** tab with Tankmate Signal and Frontline. Its Settings movie supports all three panels.

## Build and install

Run the following from the repository root with `$gameRoot` set to the game installation containing `win64/python27.dll` and `mods`.

```powershell
.\Test-Mod.ps1 -Mod wwii-facts
.\Build-AndInstall.ps1 -Mod wwii-facts -GameRoot $gameRoot -PackageOnly
python -B mods/wwii-facts/tools/verify_package.py mods/wwii-facts/dist/wwii-facts.wotmod
```

To install, close the game and run the build again without `-PackageOnly`. To uninstall, close the game and remove `wwii-facts.wotmod` from the active game version's mods directory.

## Replay check for development

With the game closed, set `"replay_sample": true` in `mods/configs/wwii_facts.json` while keeping the other keys. Open a supported Random Battle replay. The card uses the same position, size, and display timer as in a live battle and shows a fixed sample without advancing the rotation. Remove the flag or set it to `false` for normal replay behavior.
