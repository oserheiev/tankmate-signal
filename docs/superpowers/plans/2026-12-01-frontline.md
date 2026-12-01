# Frontline Implementation Plan

> **For agentic workers:** Follow the tasks below in order and verify each boundary.

**Goal** Add the agreed nearest-tank frontline to the native battle minimap.

**Architecture** A Python 2.7 model receives stock marker positions, roster status, and map bounds. A narrow Scaleform extension draws the returned segments and lets players select a persisted distance.

**Spec** [Frontline](../specs/2026-12-01-frontline-design.md)

## Model

- [x] Test an uneven opening, a mixed solid/dashed boundary, proximity retirement, a fresh sighting, and the faint outline while an unseen enemy is alive.
- [x] Implement `Frontline.update(allies, spotted, living_enemies, distance)` and the clipped nearest-site geometry in `mods/frontline/src/python/frontline_model.py`.

## Client

- [x] Read the installed minimap's native layers and vehicle-entry contracts.
- [x] Adapt the standard minimap lifecycle and gate on 15v15 Random Battles. Reset battle data when seeking backward.
- [x] Draw segments in the minimap's coordinate space and add the persistent radius selector.

## Distribution

- [x] Add the standalone build, package verifier, version, and README.
- [x] Verify the model, package, and existing tests. Check native rendering in a compatible replay.

The EU 2.4.2.0 Himmelsdorf replay showed the dotted opening, a moving line after first contact, solid and dashed stretches, and the 50 m selector. The replay run ended with exit code 0. Physical input for changing presets, reload persistence in the client, and resize behavior were outside the observed smoke-test coverage.
