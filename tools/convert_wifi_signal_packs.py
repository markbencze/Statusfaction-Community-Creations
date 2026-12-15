#!/usr/bin/env python3
"""
Convert Iconify (Mahmud0808/Iconify) Wi-Fi and cellular signal
VectorDrawable overlays into Statusfaction data-driven theme packs.

Input: the Iconify-8.0.0 source ZIP (or an extracted tree). The
relevant overlays live under
  app/src/main/assets/CompileOnDemand/com.android.systemui/WIFI<n>/
  app/src/main/assets/CompileOnDemand/com.android.systemui/SGIC<n>/
as Android VectorDrawable XML. Android cannot inflate VectorDrawable
XML from an imported ZIP at runtime, which is why imported styles
render blank; this converter extracts the vector data (viewport,
paths, fill/stroke, gradients, group transforms) into theme.json
states that a generic renderer can draw.

Output: one ZIP per style containing theme.json, manifest.json,
LICENSE (GPL-3.0), NOTICE.txt, SOURCE.md. Packs are derivative of
GPL-3.0 material: distribute them separately from the app, under
GPL-3.0, with source available (upstream + this script).

Usage:
  convert_wifi_signal_packs.py <Iconify-8.0.0.zip> <output_dir>
"""

import json
import os
import re
import sys
import zipfile
import xml.etree.ElementTree as ET

ANDROID_NS = "{http://schemas.android.com/apk/res/android}"
AAPT_NS = "{http://schemas.android.com/aapt}"

# Style names in ID order, from WifiIconScreen.kt / CellularIconScreen.kt
# (id = index + 1, matching WIFI<n> / SGIC<n> overlay directories).
WIFI_STYLES = [
    "Aurora", "Bars", "Dora", "Faint UI", "Lorn", "Gradicon", "Inside",
    "Nothing Dot", "Plumpy", "Round", "Sneaky", "Stroke", "Wavy",
    "Weed", "Xperia", "ZigZag",
]
SIGNAL_STYLES = [
    "Aquarium", "Aurora", "Bars", "Butterfly", "Circle", "Daun", "Dec",
    "Deep", "Dora", "ZigZag", "Equal", "Faint UI", "Fan", "Lorn",
    "Gradicon", "Huawei", "Inside", "iOS", "Mini", "Nothing Dot",
    "Odin", "Pills", "Plumpy", "Rel", "Roman", "Round", "Scroll",
    "Sea", "Sneaky", "Stack", "Stroke", "WannUI", "Wavy", "Windows",
    "Wing", "Xperia",
]

BASE = "Iconify-8.0.0/app/src/main/assets/CompileOnDemand/com.android.systemui"


def attr(el, name):
    return el.get(ANDROID_NS + name)


def num(value, default=None):
    if value is None:
        return default
    m = re.match(r"-?\d+(?:\.\d+)?", value)
    return float(m.group(0)) if m else default


def parse_gradient(el):
    stops = []
    for item in el.findall("item"):
        stops.append({
            "color": attr(item, "color"),
            "offset": num(attr(item, "offset"), 0.0),
        })
    return {
        "type": "gradient",
        "gradientType": attr(el, "type") or "linear",
        "startX": num(attr(el, "startX"), 0.0),
        "startY": num(attr(el, "startY"), 0.0),
        "endX": num(attr(el, "endX"), 0.0),
        "endY": num(attr(el, "endY"), 0.0),
        "stops": stops,
    }


def paint_spec(path_el, kind):
    """kind is 'fill' or 'stroke'; returns a paint spec dict or None."""
    # aapt:attr gradient overrides the plain colour attribute.
    for aapt in path_el.findall(AAPT_NS + "attr"):
        if aapt.get("name") == f"android:{kind}Color":
            grad = aapt.find("gradient")
            if grad is not None:
                spec = parse_gradient(grad)
                spec["alpha"] = num(attr(path_el, f"{kind}Alpha"), 1.0)
                return spec
    color = attr(path_el, f"{kind}Color")
    if color is None:
        return None
    return {
        "type": "solid",
        "color": color,
        "alpha": num(attr(path_el, f"{kind}Alpha"), 1.0),
    }


def parse_path(el, group_transform):
    spec = {
        "pathData": attr(el, "pathData"),
        "fill": paint_spec(el, "fill"),
        "stroke": paint_spec(el, "stroke"),
        "strokeWidth": num(attr(el, "strokeWidth")),
        "strokeLineCap": attr(el, "strokeLineCap"),
        "strokeLineJoin": attr(el, "strokeLineJoin"),
        "strokeMiterLimit": num(attr(el, "strokeMiterLimit")),
        "fillType": attr(el, "fillType"),
    }
    if group_transform:
        spec["group"] = group_transform
    return {k: v for k, v in spec.items() if v is not None}


def parse_vector(xml_bytes):
    root = ET.fromstring(xml_bytes)
    paths = []

    def walk(el, group_transform):
        for child in el:
            tag = child.tag.split("}")[-1]
            if tag == "group":
                transform = {
                    "pivotX": num(attr(child, "pivotX"), 0.0),
                    "pivotY": num(attr(child, "pivotY"), 0.0),
                    "scaleX": num(attr(child, "scaleX"), 1.0),
                    "scaleY": num(attr(child, "scaleY"), 1.0),
                    "rotation": num(attr(child, "rotation"), 0.0),
                    "translateX": num(attr(child, "translateX"), 0.0),
                    "translateY": num(attr(child, "translateY"), 0.0),
                }
                walk(child, transform)
            elif tag == "path":
                paths.append(parse_path(child, group_transform))

    walk(root, None)
    return {
        "viewportWidth": num(attr(root, "viewportWidth")),
        "viewportHeight": num(attr(root, "viewportHeight")),
        "widthDp": num(attr(root, "width")),
        "heightDp": num(attr(root, "height")),
        "paths": paths,
    }


def state_key(filename):
    """Map a drawable filename to a stable state key, or None to skip."""
    name = filename[:-4]  # strip .xml
    m = re.fullmatch(r"ic_wifi_(\d)(_error)?", name)
    if m:
        return f"wifi{m.group(1)}" + ("Error" if m.group(2) else "")
    if name == "ic_signal_wifi_transient_animation":
        return "wifiTransient"
    m = re.fullmatch(r"ic_mobile_(\d)_(\d)_bar(_error)?", name)
    if m:
        return f"signal{m.group(1)}of{m.group(2)}" + ("Error" if m.group(3) else "")
    m = re.fullmatch(r"ic_(.+)_mobiledata(_updated|_default)?", name)
    if m:
        return "network_" + m.group(1)
    if name == "ic_signal_location":
        return "location"
    return None


def convert_style(zin, category, style_id, style_name, license_text, out_dir):
    prefix = f"{BASE}/{style_id}/res/drawable/"
    states = {}
    skipped = []
    for name in sorted(zin.namelist()):
        if not name.startswith(prefix) or not name.endswith(".xml"):
            continue
        filename = name[len(prefix):]
        key = state_key(filename)
        if key is None:
            skipped.append(filename)
            continue
        # Prefer the plain variant over _updated/_default duplicates.
        if key in states and ("_updated" in filename or "_default" in filename):
            continue
        states[key] = parse_vector(zin.read(name))

    slug = re.sub(r"[^a-z0-9]+", "_", style_name.lower()).strip("_")
    pack_id = f"iconify.{category}.{slug}"
    theme = {
        "schemaVersion": 1,
        "packId": pack_id,
        "name": style_name,
        "category": category,
        "license": {
            "spdx": "GPL-3.0-only",
            "notice": "Derived from Iconify (Mahmud0808/Iconify) v8.0.0. "
                      "Distributed under GPL-3.0; see LICENSE and SOURCE.md.",
        },
        "attribution": "Iconify by Mahmud0808 and contributors.",
        "source": {
            "project": "Iconify",
            "version": "8.0.0",
            "repository": "https://github.com/Mahmud0808/Iconify",
            "overlayId": style_id,
            "overlayPath": f"app/src/main/assets/CompileOnDemand/"
                           f"com.android.systemui/{style_id}",
        },
        "renderer": {
            "type": "statusfaction-vector-theme",
            "runtimeReady": True,
            "tintMode": "alpha-mask",
            "states": states,
        },
    }
    manifest = {
        "schemaVersion": 1,
        "packId": pack_id,
        "name": style_name,
        "category": category,
        "source": theme["source"],
        "renderer": {
            "type": "statusfaction-vector-theme",
            "runtimeReady": True,
            "note": "Data-driven theme pack. Import theme.json with a generic "
                    "Statusfaction vector renderer; no code is executed.",
        },
        "license": theme["license"],
        "states": sorted(states.keys()),
    }
    notice = (
        f"{style_name} {category} theme pack\n"
        f"Derived from Iconify (Mahmud0808/Iconify) v8.0.0 overlay {style_id}.\n"
        "This pack is distributed under the GNU General Public License "
        "v3.0 (see LICENSE).\n"
    )
    source_md = (
        "# Corresponding source\n\n"
        "Upstream project: https://github.com/Mahmud0808/Iconify (v8.0.0)\n"
        f"Overlay: `app/src/main/assets/CompileOnDemand/com.android.systemui/{style_id}`\n"
        "This pack was generated by `convert_wifi_signal_packs.py`, which "
        "extracts VectorDrawable XML data into `theme.json`. Keep that "
        "script with the pack source so recipients can regenerate it.\n"
    )
    out_name = f"{category.capitalize()}_{slug}.zip"
    with zipfile.ZipFile(os.path.join(out_dir, out_name), "w",
                         zipfile.ZIP_DEFLATED) as zout:
        zout.writestr("theme.json", json.dumps(theme, indent=2))
        zout.writestr("manifest.json", json.dumps(manifest, indent=2))
        zout.writestr("LICENSE", license_text)
        zout.writestr("NOTICE.txt", notice)
        zout.writestr("SOURCE.md", source_md)
    return {
        "pack": out_name, "name": style_name, "category": category,
        "overlayId": style_id, "states": sorted(states.keys()),
        "skipped": skipped,
    }


def main():
    if len(sys.argv) != 3:
        print(__doc__)
        return 2
    src_zip, out_dir = sys.argv[1], sys.argv[2]
    os.makedirs(out_dir, exist_ok=True)
    zin = zipfile.ZipFile(src_zip)
    license_text = zin.read("Iconify-8.0.0/LICENSE")
    results = []
    for i, name in enumerate(WIFI_STYLES, start=1):
        results.append(convert_style(zin, "wifi", f"WIFI{i}", name,
                                     license_text, out_dir))
    for i, name in enumerate(SIGNAL_STYLES, start=1):
        results.append(convert_style(zin, "signal", f"SGIC{i}", name,
                                     license_text, out_dir))
    with open(os.path.join(out_dir, "conversion-report.json"), "w") as fh:
        json.dump(results, fh, indent=2)
    for r in results:
        print(f"{r['category']:6} {r['overlayId']:7} {r['name']:14} "
              f"{len(r['states'])} states"
              + (f" skipped={r['skipped']}" if r["skipped"] else ""))
    print(f"\nConverted {len(results)} packs -> {out_dir}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
