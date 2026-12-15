#!/usr/bin/env python3
"""
Convert Iconify (Mahmud0808/Iconify) battery source packs into
Statusfaction data-driven theme packs (Option B).

Input packs contain Kotlin Drawable source + battery_configs.xml path
strings and are NOT runtime-ready. This converter extracts only the
data a generic renderer needs -- path strings, viewport, fill
direction, dual-tone flag, critical level, stroke constants -- into
theme.json, and writes a new ZIP per style containing:

  theme.json   runtime-ready theme data
  manifest.json  pack metadata (renderer.runtimeReady = true)
  LICENSE      GPL-3.0 text copied from the source pack
  NOTICE.txt   attribution + source provenance
  SOURCE.md    where the corresponding source lives

The generated packs are derivative of GPL-3.0 material and must be
distributed under GPL-3.0 with source available. The Statusfaction
app/engine must not contain this data or the original Kotlin code;
packs are imported separately by the user.

Usage:
  convert_battery_packs.py <input_dir_with_style_zips> <output_dir>
"""

import json
import os
import re
import sys
import zipfile
import xml.etree.ElementTree as ET

ROLE_PATTERNS = [
    # (role, regex searched in config key name) -- order matters
    ("perimeterStrip", r"PerimeterStrip"),
    ("errorPerimeter", r"Error"),
    ("fillOutline", r"FillOutline"),
    ("fillMaskSegment", r"FillMask[A-Z]\d+$"),
    ("perimeter", r"Perimeter"),
    ("fillMask", r"FillMask"),
    # Smiley's Bolt*High/Mid/Low are level faces, not charging bolts;
    # its base bolt config is intentionally empty upstream.
    ("faceHigh", r"BoltSmileyHigh$|FillNgguyu"),
    ("faceMid", r"BoltSmileyMid$|FillMingkem"),
    ("faceLow", r"BoltSmileyLow$|FillMrengut"),
    ("bolt", r"Bolt"),
    ("plus", r"Plus"),
    ("powersave", r"Powersave"),
    ("leaf", r"Leaf"),
]


def role_for(key: str) -> str:
    for role, pat in ROLE_PATTERNS:
        if re.search(pat, key):
            return role
    return "extra"


def parse_configs(xml_bytes: bytes) -> dict:
    """battery_configs.xml -> {name: pathString}, resolving @string refs."""
    root = ET.fromstring(xml_bytes)
    raw = {}
    for el in root.iter("string"):
        name = el.get("name")
        if name:
            raw[name] = (el.text or "").strip()

    def resolve(name, seen=None):
        seen = seen or set()
        if name in seen or name not in raw:
            return None
        seen.add(name)
        value = raw[name]
        m = re.fullmatch(r"@string/(\w+)", value)
        if m:
            return resolve(m.group(1), seen)
        return value

    return {name: resolve(name) for name in raw}


def const_float(text: str, name: str):
    m = re.search(rf"const val {name}\s*=\s*([0-9.]+)f?", text)
    return float(m.group(1)) if m else None


def convert_pack(zip_path: str, out_dir: str) -> dict:
    zin = zipfile.ZipFile(zip_path)
    manifest = json.loads(zin.read("manifest.json"))
    names = zin.namelist()
    src_name = next(
        n for n in names
        if n.startswith("source/") and not n.endswith("BatteryDrawable.kt")
    )
    src = zin.read(src_name).decode("utf-8", "replace")
    configs = parse_configs(zin.read("reference/battery_configs.xml"))
    license_text = zin.read("LICENSE")

    style_name = manifest["name"]
    pack_id = manifest["packId"]

    # --- geometry / behaviour constants -------------------------------------
    width = const_float(src, "WIDTH")
    height = const_float(src, "HEIGHT")
    critical = const_float(src, "CRITICAL_LEVEL")
    prot_w = const_float(src, "PROTECTION_STROKE_WIDTH")
    prot_min = const_float(src, "PROTECTION_MIN_STROKE_WIDTH")

    dual_matches = re.findall(r"dualTone\s*=\s*(true|false)", src)
    dual_tone = dual_matches[-1] == "true" if dual_matches else False

    level_edges = re.findall(r"levelRect\.(\w+) =", src)
    if "top" in level_edges:
        fill_direction = "bottom-to-top"
    elif "left" in level_edges:
        fill_direction = "right-to-left"
    elif "right" in level_edges:
        fill_direction = "left-to-right"
    else:
        fill_direction = None

    # --- paths ---------------------------------------------------------------
    refs = re.findall(r"R\.string\.(\w+)", src)
    paths = {}
    extras = []
    missing = []
    for ref in refs:
        value = configs.get(ref)
        if value is None:
            missing.append(ref)
            continue
        if not value:
            # Intentionally empty upstream (e.g. Smiley's base bolt):
            # the style simply has no path for that role.
            continue
        role = role_for(ref)
        entry = {"configKey": ref, "pathData": value}
        if role in ("fillMaskSegment", "extra") or role in paths:
            entry["role"] = role
            extras.append(entry)
        else:
            paths[role] = entry

    # --- kind ----------------------------------------------------------------
    if "CircleFilledBattery" in src_name:
        kind = "filled-circle"
        width = height = const_float(src, "INTRINSIC_DIMENSION") or 45.0
    elif "CircleBattery" in src_name:
        kind = "circle"
        width = height = const_float(src, "CIRCLE_DIAMETER") or 45.0
    else:
        kind = "path"

    # Level-face behaviour differs per style (from the original draw code):
    # Battery I faces hide while charging or showing percent; Smiley's
    # happy face is also its charging indicator.
    if any("Ngguyu" in r for r in refs):
        face = {"highMin": 71, "midMin": 41,
                "showWhenCharging": False, "hideWhenPercent": True}
    elif any("BoltSmileyHigh" in r for r in refs):
        face = {"highMin": 75, "midMin": 26,
                "showWhenCharging": True, "hideWhenPercent": False}
    else:
        face = None

    dotted = "dotted" in pack_id
    special = []
    if extras:
        special.append("extra-paths:" + ",".join(sorted({e["role"] for e in extras})))
    if kind != "path":
        special.append(f"kind:{kind}")

    theme = {
        "schemaVersion": 1,
        "packId": pack_id,
        "name": style_name,
        "category": "battery",
        "license": {
            "spdx": "GPL-3.0-only",
            "notice": "Derived from Iconify (Mahmud0808/Iconify) v8.0.0. "
                      "Distributed under GPL-3.0; see LICENSE and SOURCE.md.",
        },
        "attribution": "Iconify by Mahmud0808 and contributors; "
                       "some original files carry Apache-2.0 AOSP headers.",
        "source": {
            "project": "Iconify",
            "version": manifest["source"].get("version"),
            "repository": "https://github.com/Mahmud0808/Iconify",
            "sourceClass": manifest["source"].get("sourceClass"),
            "batteryStyleIndex": manifest.get("batteryStyleIndex"),
        },
        "renderer": {
            "type": "statusfaction-battery-theme",
            "runtimeReady": True,
            "kind": kind,
            "viewport": {"width": width, "height": height},
            "fillDirection": fill_direction,
            "dualTone": dual_tone,
            "criticalLevel": int(critical) if critical is not None else None,
            "protectionStrokeWidth": prot_w,
            "protectionMinStrokeWidth": prot_min,
            "circle": {"dotted": dotted} if kind == "circle" else None,
            "face": face,
            "paths": paths,
            "extraPaths": extras,
            "fidelityNotes": special,
        },
    }

    new_manifest = dict(manifest)
    new_manifest["renderer"] = {
        "type": "statusfaction-battery-theme",
        "runtimeReady": True,
        "note": "Data-driven theme pack. Import theme.json with a generic "
                "Statusfaction battery renderer; no code is executed.",
    }
    new_manifest["license"] = theme["license"]

    notice = (
        f"{style_name} battery theme pack\n"
        "Derived from Iconify (Mahmud0808/Iconify) v8.0.0, "
        f"style class {manifest['source'].get('sourceClass')}.\n"
        "This pack is distributed under the GNU General Public License "
        "v3.0 (see LICENSE). Some original source files retain Apache-2.0 "
        "Android Open Source Project headers.\n"
    )
    source_md = (
        "# Corresponding source\n\n"
        "Upstream project: https://github.com/Mahmud0808/Iconify (v8.0.0)\n"
        f"Style class: `{manifest['source'].get('sourceFile')}`\n"
        "Path data: `battery_configs.xml` in the upstream resources.\n"
        "This pack was generated by `convert_battery_packs.py`, which "
        "extracts path/geometry data into `theme.json`. Keep that script "
        "with the pack source so recipients can regenerate it.\n"
    )

    out_name = os.path.basename(zip_path)
    out_path = os.path.join(out_dir, out_name)
    with zipfile.ZipFile(out_path, "w", zipfile.ZIP_DEFLATED) as zout:
        zout.writestr("theme.json", json.dumps(theme, indent=2))
        zout.writestr("manifest.json", json.dumps(new_manifest, indent=2))
        zout.writestr("LICENSE", license_text)
        zout.writestr("NOTICE.txt", notice)
        zout.writestr("SOURCE.md", source_md)

    return {
        "pack": out_name,
        "name": style_name,
        "kind": kind,
        "fillDirection": fill_direction,
        "dualTone": dual_tone,
        "viewport": [width, height],
        "pathRoles": sorted(paths.keys()),
        "extraPaths": len(extras),
        "missingRefs": missing,
        "fidelityNotes": special,
    }


def main() -> int:
    if len(sys.argv) != 3:
        print(__doc__)
        return 2
    in_dir, out_dir = sys.argv[1], sys.argv[2]
    os.makedirs(out_dir, exist_ok=True)
    results = []
    for name in sorted(os.listdir(in_dir)):
        if name.endswith(".zip"):
            results.append(convert_pack(os.path.join(in_dir, name), out_dir))
    report = os.path.join(out_dir, "conversion-report.json")
    with open(report, "w") as fh:
        json.dump(results, fh, indent=2)
    for r in results:
        flag = " SPECIAL " + ",".join(r["fidelityNotes"]) if r["fidelityNotes"] else ""
        miss = f" MISSING {r['missingRefs']}" if r["missingRefs"] else ""
        print(f"{r['name']:16} {r['kind']:13} {str(r['fillDirection']):14} "
              f"dual={r['dualTone']} roles={','.join(r['pathRoles'])}{flag}{miss}")
    print(f"\nConverted {len(results)} packs -> {out_dir}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
