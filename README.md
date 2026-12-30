# Statusfaction Iconify Packs

## Featured: Made with Vectorfy

[![Made with Vectorfy](community/vectorfy/vectorfy-sample-packs-banner.png)](https://vectorfy.ca)

*Click the image above to find out more.*

The three sample packs below were traced from hand-made PNG artwork with **Vectorfy** — the PNG-to-SVG tracer that exports straight into Statusfaction theme packs. AI guesses. Vectorfy traces.

- [Vectorfy WiFi](https://raw.githubusercontent.com/markbencze/Statusfaction-Community-Creations/main/community/wifi/Vectorfy_WiFi.zip) · [Vectorfy Signal](https://raw.githubusercontent.com/markbencze/Statusfaction-Community-Creations/main/community/signal/Vectorfy_Signal.zip) · [Vectorfy Battery](https://raw.githubusercontent.com/markbencze/Statusfaction-Community-Creations/main/community/battery/Vectorfy_Battery.zip)
- Watch the promo: [Vectorfy-Promo-v10-wide.mp4](community/vectorfy/Vectorfy-Promo-v10-wide.mp4)
- Get Vectorfy: [vectorfy.ca](https://vectorfy.ca) · [Google Play](https://play.google.com/store/apps/details?id=com.markbencze.vectorfy)

---

Data-driven battery, Wi-Fi, and cellular signal theme packs for
Statusfaction, converted from [Iconify](https://github.com/Mahmud0808/Iconify)
v8.0.0. Each pack is a ZIP containing `theme.json` (the design data),
`manifest.json`, `LICENSE`, `NOTICE.txt`, and `SOURCE.md`. No code.

## Download

Grab packs from the [Releases](../../releases) page, or let
Statusfaction fetch `catalog.json` and download packs on demand.
Packs are intentionally **not** bundled inside the Statusfaction app.

## Licence

These packs are derived from Iconify and are distributed under the
**GNU General Public License v3.0** (see `LICENSE`). Corresponding
source: upstream Iconify v8.0.0 plus the converters in `tools/`
(`convert_battery_packs.py`, `convert_wifi_signal_packs.py`), which
regenerate every pack. You may copy, modify, and redistribute the
packs under GPL-3.0 terms.

Statusfaction itself is a separate, proprietary app with a generic
theme renderer; it is not part of this repository.

## Making your own packs

See `PACK_AUTHORING.md`. Validate before sharing:

```
python3 tools/validate_pack.py MyPack.zip
```
