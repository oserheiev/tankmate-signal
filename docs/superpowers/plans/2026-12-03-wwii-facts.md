# WWII Facts Implementation Plan

> **For agentic workers:** Use superpowers:executing-plans or superpowers:subagent-driven-development. Steps use checkbox syntax.

**Goal** — Show a localized historical fact during the Random Battle countdown.

**Architecture** — A Python battle HUD adapter draws a separate card. A local catalog and persisted rotation supply its text. The common Settings bridge exposes the opt-out checkbox.

**Tech stack** — Python 2.7 runtime, Python 3 unittest, native GUI and Scaleform, PowerShell packaging.

**Spec** — `docs/superpowers/specs/2026-12-03-wwii-facts-design.md`.

## Catalog and rotation

- [x] Test persistence, language fallback, malformed configuration, catalog changes, and cycle boundaries.
- [x] Implement `FactStore(path, entries)` with `next_fact(language)`, `record_shown(fact_id)`, `enabled`, `card_scale`, and `set_preferences(enabled, card_scale)`. Validate 45 localized and sourced bundled entries.
- [x] Run the mod tests.

## Battle HUD

- [x] Inspect the installed countdown, replay, and positioning contracts. Cover pre-battle setup, period transitions, late HUD creation, HUD hiding, replay eligibility, and disposal with mocked lifecycle tests.
- [x] Add `mod_wwii_facts.py` and an overlay with centered white text on a soft gradient. Draw the card on the existing HUD without consuming input. Keep the replay flag off by default and use a separate sample path.
- [x] Run the HUD tests.

## Settings and package

- [x] Cover pending edits, Apply, cancel and failed writes for the display checkbox and 80%/100%/125% card size dropdown. Integrate the third Settings pane into the shared SWF, rebuild it with checksum metadata, and keep the existing mods eligible for package validation.
- [x] Add build, verification, version and documentation for the mod. Use the stored ZIP builder and native Python 2.7 bytecode.
- [x] Verify packages, regression suites and whitespace. Observe the Ukrainian card at 100% in the installed client and confirm it disappears at battle start in a Standard Battle replay.
- [x] Observe the native Settings controls alongside Tankmate Signal and Frontline. Apply 125%, verify that Cancel preserves the previously saved checkbox state, and observe 125% in the replay after restarting the client.
- [x] Compare variant 3 against the real-client mockup in the same Ukrainian replay at 100%. Verify centered line breaks, shade, and spacing above the ammunition row.
