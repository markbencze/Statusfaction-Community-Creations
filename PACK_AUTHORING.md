# Creating your own Statusfaction theme packs

Anyone can make a battery, Wi-Fi, or signal pack and share it.
A pack is just a ZIP with data in it — no code. Statusfaction's
generic renderer draws it, so packs work without recompiling the app.

## What's in a pack

```
MyPack.zip
├── theme.json      <- the design (required)
├── manifest.json   <- name/category summary (required to share)
├── LICENSE         <- your licence for the design
└── NOTICE.txt      <- attribution line
```

Start from the example packs in `examples/` — unzip one, edit
`theme.json`, re-zip, import. Check your pack before sharing:

```
python3 tools/validate_pack.py MyPack.zip
```

The validator catches the things that make packs render blank:
missing `theme.json`, `runtimeReady` not set, empty states, or
missing path data.

## The design format

All geometry is SVG-style path data (`M`, `L`, `C`, `A`, `Z`, ...)
inside a viewport you choose, e.g. 24x24. Draw in black with alpha:
Statusfaction recolours your design to the user's icon colour or
gradient and keeps your alpha, so use full alpha for the active part
and ~0.3 alpha for the inactive part (like the unlit signal bars).

Design tips:

- Keep it bold. Status icons render around 16-24dp; thin details
  and small text disappear.
- Test at small size, on light and dark, at every level.
- Only share designs you made or have the rights to. If your pack
  is derived from a GPL project (like Iconify), the pack must stay
  GPL-3.0 with source available — see the compliance checklist in
  `theme-engine/README.md`.

### Battery packs

`renderer.type` is `statusfaction-battery-theme`, `kind` is `path`,
`circle`, or `filled-circle`. For `path` packs you supply named
paths; the renderer clips the fill by battery level for you:

| Role | Required | What it is |
| --- | --- | --- |
| `perimeter` | yes | Outline/body shape (use an even-odd hole for a hollow body) |
| `fillMask` | yes | Area that fills with charge level |
| `errorPerimeter` | no | Body shown in power-save/error state |
| `bolt` | no | Charging bolt (drawn with a cut-out) |
| `plus` | no | Power-save plus/leaf |

Set `viewport`, `fillDirection` (`left-to-right`, `right-to-left`,
or `bottom-to-top`), `criticalLevel` (red below this %), and
`dualTone` if the unfilled part should show at reduced alpha.
See `examples/Example_Battery_Pill.zip`.

### Wi-Fi packs

`renderer.type` is `statusfaction-vector-theme`. Supply one state
per level — each state is a viewport plus a list of paths with
`fill`/`stroke` paint specs (`solid` colour + alpha, or a linear
`gradient` with stops):

- Required: `wifi0`, `wifi1`, `wifi2`, `wifi3`, `wifi4`
- Optional: `wifi0Error` ... `wifi4Error`, `wifiTransient`

See `examples/Example_Wifi_Arcs.zip`.

### Signal packs

Same vector format, one state per bar count:

- Required: `signal0of4` ... `signal4of4`
- Optional: `signal0of5` ... `signal5of5`, `...Error` variants,
  and network badges like `network_5g`, `network_lte`

See `examples/Example_Signal_Bars.zip`.

## Converting existing artwork

- **Android VectorDrawable XML** (e.g. from an icon pack): the
  converter in `tools/convert_wifi_signal_packs.py` shows how XML
  path/fill/stroke data maps into `theme.json` states.
- **SVG**: copy each `<path d="...">` into a state's `pathData`,
  set the viewport from the SVG `viewBox`, and convert fills to
  black + alpha. Flatten transforms and strokes-to-outlines first
  in your editor (Inkscape/Figma) for predictable results.

## In-app Pack Creator (feature plan)

Statusfaction can do this conversion for users, so nobody has to
hand-edit JSON. The pieces already exist in the renderers; the
creator is mostly UI plus two parsers:

1. **Import artwork** — let the user pick SVG files or Android
   VectorDrawable XML, one per state, or a single file the app
   slices by level. Parse with `XmlPullParser`: `pathData`,
   `fillColor`/`fillAlpha`, `strokeColor`/`strokeWidth`, gradients,
   and group transforms map directly onto the `theme.json` schema
   (the Python converter is the reference implementation to port).
2. **Assign states** — a grid of slots (Wi-Fi 0-4, signal 0-4,
   battery roles) with drag/drop or tap-to-assign, auto-filling
   missing levels by dimming the full-strength artwork's alpha.
3. **Live preview** — render with `BatteryThemeDrawable` /
   `VectorThemeDrawable` at real status-bar size, light/dark,
   every level, charging and error states, user colour/gradient.
4. **Validate on export** — same checks as `validate_pack.py`:
   required states present, no empty paths, viewport sane.
   Refuse to export a pack that would render blank, and say why.
5. **Export/share** — write `theme.json` + `manifest.json` +
   `LICENSE`/`NOTICE.txt` (creator name + chosen licence) into a
   ZIP via the system share sheet / Storage Access Framework.
   Importing a shared pack is the existing theme-engine import.

Suggested order: export-from-existing-pack first (clone and tweak),
then VectorDrawable XML import, then SVG import, since SVG has the
widest feature variance (transforms, CSS, masks) to normalize.
