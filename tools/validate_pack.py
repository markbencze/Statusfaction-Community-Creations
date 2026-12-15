#!/usr/bin/env python3
"""Validate a Statusfaction theme pack ZIP before sharing it.

Checks the things that make imported packs render blank: missing
theme.json, wrong renderer type, runtimeReady false, empty states,
missing path data, and missing licence/notice files.

Usage: validate_pack.py Pack.zip [More.zip ...]
Exit code 0 = all packs valid, 1 = problems found.
"""

import json
import re
import sys
import zipfile

PATH_DATA_RE = re.compile(r"^[MmLlHhVvCcSsQqTtAaZz0-9,.\-+eE\s]+$")


def check_path_data(value, where, problems):
    if not value or not isinstance(value, str):
        problems.append(f"{where}: missing pathData")
    elif not PATH_DATA_RE.match(value.strip()):
        problems.append(f"{where}: pathData has unexpected characters")


def validate(path):
    problems, warnings = [], []
    try:
        z = zipfile.ZipFile(path)
    except zipfile.BadZipFile:
        return [f"{path}: not a ZIP file"], warnings
    names = z.namelist()
    if "theme.json" not in names:
        problems.append(
            "no theme.json at ZIP root (source-code and VectorDrawable "
            "XML packs cannot render at runtime; convert them first)")
        return problems, warnings
    for extra in ("manifest.json", "LICENSE", "NOTICE.txt"):
        if extra not in names:
            warnings.append(f"missing {extra} (needed when distributing)")
    try:
        theme = json.loads(z.read("theme.json"))
    except json.JSONDecodeError as e:
        return [f"theme.json is not valid JSON: {e}"], warnings

    if theme.get("schemaVersion") != 1:
        problems.append(f"schemaVersion must be 1, got {theme.get('schemaVersion')}")
    for field in ("packId", "name", "category"):
        if not theme.get(field):
            problems.append(f"missing {field}")
    renderer = theme.get("renderer", {})
    if not renderer.get("runtimeReady"):
        problems.append("renderer.runtimeReady is not true")
    category = theme.get("category")
    rtype = renderer.get("type")

    if category == "battery":
        if rtype != "statusfaction-battery-theme":
            problems.append(f"battery pack renderer.type must be "
                            f"statusfaction-battery-theme, got {rtype}")
        viewport = renderer.get("viewport", {})
        if not viewport.get("width") or not viewport.get("height"):
            problems.append("battery viewport width/height missing")
        if renderer.get("kind") == "path":
            paths = renderer.get("paths", {})
            for role in ("perimeter", "fillMask"):
                if role not in paths:
                    problems.append(f"battery paths missing required role: {role}")
            for role, spec in paths.items():
                check_path_data(spec.get("pathData"), f"paths.{role}", problems)
        elif renderer.get("kind") == "circle":
            if not renderer.get("circle"):
                problems.append("circle battery pack missing circle config")
        elif renderer.get("kind") == "filled-circle":
            pass  # no extra config; renderer draws a filled disc
        else:
            problems.append(f"unknown battery kind: {renderer.get('kind')}")

    elif category in ("wifi", "signal"):
        if rtype != "statusfaction-vector-theme":
            problems.append(f"{category} pack renderer.type must be "
                            f"statusfaction-vector-theme, got {rtype}")
        states = renderer.get("states", {})
        required = (["wifi0", "wifi1", "wifi2", "wifi3", "wifi4"]
                    if category == "wifi" else
                    ["signal0of4", "signal1of4", "signal2of4",
                     "signal3of4", "signal4of4"])
        for key in required:
            if key not in states:
                problems.append(f"missing required state: {key}")
        for key, state in states.items():
            if not state.get("viewportWidth") or not state.get("viewportHeight"):
                problems.append(f"state {key}: viewport missing")
            if not state.get("paths"):
                problems.append(f"state {key}: no paths (renders blank)")
            for i, p in enumerate(state.get("paths", [])):
                check_path_data(p.get("pathData"), f"{key}.paths[{i}]", problems)
    else:
        problems.append(f"unknown category: {category}")
    return problems, warnings


def main():
    if len(sys.argv) < 2:
        print(__doc__)
        return 2
    failed = False
    for path in sys.argv[1:]:
        problems, warnings = validate(path)
        status = "OK  " if not problems else "FAIL"
        print(f"{status} {path}")
        for p in problems:
            print(f"     error: {p}")
        for w in warnings:
            print(f"     warning: {w}")
        failed = failed or bool(problems)
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
