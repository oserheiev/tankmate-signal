# WWII Facts for World of Tanks

## Player experience

WWII Facts is the working name for a standalone mod under `mods/wwii-facts/`. It gives players something short to read during the pre-battle countdown. Show one fact in a compact, noninteractive card centered above the ammunition and equipment bar. The card appears when the countdown and battle HUD are ready, including when a player finishes loading after the countdown begins. Remove it when the countdown ends or the battle HUD closes. Keep the same fact if the HUD is temporarily hidden and restored during the same countdown. The card has no sound and takes no keyboard or mouse input.

Use variant 3 from the real client mockups. Center the white text above the slots and use a soft black gradient that fades into the battlefield on all sides. Keep the slot numbers and replay help clear. While a replay message is visible, move the card above it if the card cannot fit below it. Use a HUD-scaled font with Latin and Cyrillic glyphs.

```text
         [ Short historical fact over two or three lines ]
         [ Ammunition ][ Equipment ][ Consumables ]
```

Enable the card in live Random Battles with Standard, Encounter, and Assault rules. Training and other modes leave it hidden. Replays leave it hidden by default. A local development flag enables a sample card during the recorded countdown of a supported battle, using the same display lifecycle. The sample uses a fixed catalog entry and leaves live rotation progress untouched. Keep the flag off in shared builds and omit it from the player-facing Settings UI. Check the installed client's battle and countdown APIs before implementing the eligibility checks.

## Catalog and rotation

Bundle 45 short facts as the initial catalog. Cover the breadth of World War II, including land, sea, and air, along with industry, science, resistance, and civilian life. Each entry has a stable ID, an authoritative source reference, and English, Russian, and Ukrainian text. Use the client's language with English as the fallback. Keep source references in the catalog so readers can verify them and the in-game card stays short. The catalog is available offline.

Draw facts in a shuffled order and persist rotation progress across game launches. Each fact appears once per cycle, and the next cycle starts with a different fact from the previous cycle's last entry when the catalog contains more than one. Language changes keep the same rotation. Count a fact when its card is first shown. Bypassed battles and disabled cards leave the rotation untouched. Catalog updates preserve progress for IDs that still exist and add new IDs to the current rotation. A missing or unreadable progress file starts a fresh rotation.

## Settings and compatibility

Add an enabled-by-default checkbox and a **Card size** dropdown under **Settings → Mods → WWII Facts**, with native Apply/OK and Cancel behavior. The dropdown scales the card and text together to 80%, 100%, or 125% of their HUD-scaled size. It defaults to 100%. Save both preferences alongside rotation progress in a mod-owned configuration file and preserve unrelated keys. Reuse the repository's shared native Settings integration so the mod works independently and alongside Tankmate Signal and Frontline. The new package's Settings movie takes precedence when another installed package registers an older two-panel movie through the same bridge. Include localized labels for the three catalog languages, with English fallback. The mod uses the client's Python 2.7 runtime and the repository's packaging, versioning, and verification conventions.

## Approaches considered

- **Separate HUD card, selected.** Build on the existing mod's HUD rendering approach. Position the card relative to the stock ammunition and equipment bar and verify its placement across resolutions and interface scales. Use the installed client's APIs to determine the exact positioning and lifecycle hooks.
- **Card within the stock ammunition and equipment panel.** This would inherit the panel's position directly. It also requires a modified battle SWF that must be maintained against client updates and can conflict with other mods changing that panel.

## Verification

Automate coverage for mode eligibility, countdown lifecycle, late HUD initialization, the replay flag, settings persistence, rotation and localization, and package validity. Build a package with the client's Python 2.7 runtime. In the actual client, check the card's position and legibility at different interface scales, its removal at battle start, the three supported modes, and Settings Apply, Cancel, and persistence. Use the replay flag to check the HUD during development. Check Settings both with this mod alone and with the existing mods installed. Report any client checks that could not be observed.
