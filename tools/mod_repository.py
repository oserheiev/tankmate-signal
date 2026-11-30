"""Discover mods, select affected checks, and update a selected mod's version."""

import argparse
import json
import os
from pathlib import Path
import re
import subprocess
import sys

from release_version import BUMP_INDEX, next_version


ROOT = Path(__file__).resolve().parents[1]
MOD_ID = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*")
COMMIT = re.compile(r"[0-9a-f]{40}|[0-9a-f]{64}")


def discover_mods(root):
    mods = root / "mods"
    if not mods.is_dir():
        return []
    return sorted(
        folder.name for folder in mods.iterdir()
        if MOD_ID.fullmatch(folder.name) and not folder.is_symlink() and folder.is_dir()
        and (folder / "VERSION").is_file() and (folder / "Build-AndInstall.ps1").is_file()
    )


def affected_mods(root, mods, base, head):
    if not all(COMMIT.fullmatch(revision) and revision.strip("0") for revision in (base, head)):
        return mods
    try:
        paths = subprocess.check_output(
            ["git", "diff", "--no-renames", "--name-only", "-z", base, head, "--"], cwd=root,
        )
    except (OSError, subprocess.CalledProcessError):
        print("Git comparison unavailable. Checking all mods.", file=sys.stderr)
        return mods

    affected = set()
    for path in filter(None, os.fsdecode(paths).split("\0")):
        if path in {"README.md", "AGENTS.md"} or path.startswith("docs/"):
            continue
        parts = path.split("/", 2)
        if parts[0] != "mods" or len(parts) != 3 or parts[1] not in mods:
            return mods
        affected.add(parts[1])
    return [mod for mod in mods if mod in affected]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=ROOT)
    commands = parser.add_subparsers(dest="command", required=True)
    affected = commands.add_parser("affected")
    affected.add_argument("base")
    affected.add_argument("head")
    bump = commands.add_parser("bump")
    bump.add_argument("mod")
    bump.add_argument("bump", choices=("none", *BUMP_INDEX))
    args = parser.parse_args()

    mods = discover_mods(args.root)
    if args.command == "affected":
        print(json.dumps(affected_mods(args.root, mods, args.base, args.head)))
        return

    if args.mod not in mods:
        parser.error(f"Unknown mod {args.mod!r}. Available mods: {', '.join(mods) or '(none)'}")
    version_file = args.root / "mods" / args.mod / "VERSION"
    try:
        version = next_version(version_file.read_text(encoding="ascii").strip(), args.bump)
        if args.bump != "none":
            version_file.write_bytes((version + "\n").encode("ascii"))
    except (OSError, ValueError) as error:
        parser.exit(1, f"{error}\n")
    print(version)


if __name__ == "__main__":
    main()
