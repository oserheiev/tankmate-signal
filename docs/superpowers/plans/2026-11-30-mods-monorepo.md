# Mods Monorepo Implementation Plan

> **For agentic workers:** Use superpowers:executing-plans for inline execution. Steps use checkbox syntax.

**Goal:** Move Tankmate Signal into a repository that can check, build, and release multiple independent World of Tanks mods.

**Architecture:** Root PowerShell commands delegate to the selected mod. A repository tool selects affected mods for CI and the manual release workflow uses each mod's version, build, and verifier.

**Tech stack:** Windows PowerShell, Python 3.13 tools and tests, Python 2.7 game runtime, GitHub Actions.

**Spec:** [Mods monorepo design](../specs/2026-11-30-mods-monorepo-design.md)

## Tasks

- [x] Prove the existing tests and package build, then move Tankmate Signal into its agreed paths. Update the builders, verifier, tests, and current documentation. Check that the generated package has the original files and version.
- [x] Test discovery and affected-mod selection with two mod folders, incomplete folders, missing Git history, and shared and documentation-only changes. Add the shared PowerShell build and test commands and CI matrix.
- [x] Update manual release to build and verify one selected mod, compare its package version, and publish its scoped tag and version commit. Check the release build locally and parse both YAML workflows.
- [x] Run both test suites, build with the game runtime in package-only mode, verify the package, and review the repository changes.
