"""Validate and increment a mod release version."""

import re


BUMP_INDEX = {"major": 0, "minor": 1, "patch": 2}


def next_version(version, bump):
    if not re.fullmatch(r"(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)", version):
        raise ValueError("VERSION must contain a major.minor.patch version")
    if bump == "none":
        return version
    parts = [int(part) for part in version.split(".")]
    index = BUMP_INDEX[bump]
    parts[index] += 1
    parts[index + 1:] = [0] * (2 - index)
    return ".".join(map(str, parts))
