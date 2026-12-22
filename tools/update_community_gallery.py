#!/usr/bin/env python3
"""Generate an SVG preview for a Statusfaction pack and add it to COMMUNITY_GALLERY.md.

Usage: update_community_gallery.py <pack.zip> [repo-relative dest, e.g. community/battery/Name.zip]
Run from the repository root. Used by the pack-submission workflow; also safe
to run by hand. Previews are drawn from theme.json only (battery ~72%,
Wi-Fi full, signal 4 of 4) on a dark background.
"""
import sys, zipfile, json, os, html, math, re
from pathlib import Path
from urllib.parse import quote
W,H=160,100; LEVEL=.72
def esc(s): return html.escape(s,quote=True)
def bounds(d):
 nums=[float(x) for x in re.findall(r"-?\d+(?:\.\d+)?(?:e-?\d+)?",d,re.I)]
 return (min(nums[0::2]),min(nums[1::2]),max(nums[0::2]),max(nums[1::2])) if nums else (0,0,1,1)
def alpha(color,a=1):
 c=(color or '#FF000000').lstrip('#')
 if len(c)==8: return int(c[:2],16)/255*a
 return a
def paint(paint,defs,prefix,color='#ffffff'):
 if not paint: return 'none',1
 if paint.get('type')=='gradient':
  gid=f"{prefix}{len(defs)}"
  stops=''.join(f'<stop offset="{s.get("offset",0)}" stop-color="{color}" stop-opacity="{alpha(s.get("color"),paint.get("alpha",1)):.3f}"/>' for s in paint.get('stops',[]))
  defs.append(f'<linearGradient id="{gid}" gradientUnits="userSpaceOnUse" x1="{paint.get("startX",0)}" y1="{paint.get("startY",0)}" x2="{paint.get("endX",0)}" y2="{paint.get("endY",0)}">{stops}</linearGradient>')
  return f'url(#{gid})',1
 return color,alpha(paint.get('color'),paint.get('alpha',1))
def svg_wrap(inner):
 return f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}"><rect width="{W}" height="{H}" rx="14" fill="#20242b"/>{inner}</svg>\n'
def battery(t):
 r=t['renderer']; parts=[]
 if r['kind'] in ('circle','filled-circle'):
  cx,cy,rad=W/2,H/2,32
  if r['kind']=='circle':
   dash=' stroke-dasharray="4 3"' if (r.get('circle') or {}).get('dotted') else ''
   sweep=360*LEVEL; x2=cx+rad*math.sin(math.radians(sweep)); y2=cy-rad*math.cos(math.radians(sweep)); large=1 if sweep>180 else 0
   parts=[f'<circle cx="{cx}" cy="{cy}" r="{rad}" fill="none" stroke="#ffffff" stroke-opacity="0.3" stroke-width="8"{dash}/>',
          f'<path d="M {cx} {cy-rad} A {rad} {rad} 0 {large} 1 {x2:.1f} {y2:.1f}" fill="none" stroke="#7ee787" stroke-width="8"{dash}/>']
  else:
   sweep=360*LEVEL
   parts=[f'<circle cx="{cx}" cy="{cy}" r="{rad}" fill="#ffffff" fill-opacity="0.3"/>',
          f'<path d="M {cx} {cy} L {cx} {cy-rad} A {rad} {rad} 0 1 1 {cx+rad*math.sin(math.radians(sweep)):.1f} {cy-rad*math.cos(math.radians(sweep)):.1f} Z" fill="#7ee787"/>']
  return svg_wrap(''.join(parts))
 vw=r['viewport']['width'] or 24; vh=r['viewport']['height'] or 12
 scale=min(110/vw,64/vh); ox=(W-vw*scale)/2; oy=(H-vh*scale)/2
 paths=r['paths']; fill=paths.get('fillMask',{}).get('pathData','')
 if fill:
  x0,y0,x1,y1=bounds(fill); w,h=x1-x0,y1-y0; d=r.get('fillDirection')
  if d=='bottom-to-top': rx,ry,rw,rh=x0,y0+h*(1-LEVEL),w,h*LEVEL
  elif d=='right-to-left': rx,ry,rw,rh=x0+w*(1-LEVEL),y0,w*LEVEL,h
  else: rx,ry,rw,rh=x0,y0,w*LEVEL,h
  parts.append(f'<defs><clipPath id="clip"><rect x="{rx}" y="{ry}" width="{rw}" height="{rh}"/></clipPath></defs>')
 parts.append(f'<g transform="translate({ox:.2f},{oy:.2f}) scale({scale:.4f})">')
 # extra paths faint first, perimeter, fill, then face/plus etc white
 for role in ('errorPerimeter','plus'):
  p=paths.get(role,{}).get('pathData','')
  if p: parts.append(f'<path d="{esc(p)}" fill="#ffffff" fill-opacity="0.35"/>')
 per=paths.get('perimeter',{}).get('pathData','')
 if per: parts.append(f'<path d="{esc(per)}" fill="#ffffff" fill-opacity="0.35"/>')
 if fill: parts.append(f'<path d="{esc(fill)}" fill="#7ee787" clip-path="url(#clip)"/>')
 parts.append('</g>')
 return svg_wrap(''.join(parts))
def vector(t,state):
 s=t['renderer']['states'][state]; vw=s['viewportWidth']; vh=s['viewportHeight']
 scale=min(96/vw,64/vh); ox=(W-vw*scale)/2; oy=(H-vh*scale)/2
 defs=[]; body=[]
 for i,p in enumerate(s.get('paths',[])):
  fc,fo=paint(p.get('fill'),defs,f'f{i}')
  attrs=f'fill="{fc}" fill-opacity="{fo:.3f}"'
  if p.get('fillType')=='evenOdd': attrs+=' fill-rule="evenodd"'
  st=p.get('stroke')
  if st:
   sc,so=paint(st,defs,f's{i}')
   attrs+=f' stroke="{sc}" stroke-opacity="{so:.3f}" stroke-width="{p.get("strokeWidth",0)}" stroke-linecap="{p.get("strokeLineCap","butt")}" stroke-linejoin="{p.get("strokeLineJoin","miter")}"'
  else: attrs+=' stroke="none"'
  g=p.get('group')
  tr=''
  if g: tr=f' transform="translate({g.get("translateX",0)},{g.get("translateY",0)}) rotate({g.get("rotation",0)} {g.get("pivotX",0)} {g.get("pivotY",0)}) scale({g.get("scaleX",1)},{g.get("scaleY",1)})"'
  body.append(f'<path d="{esc(p["pathData"])}" {attrs}{tr}/>')
 inner=(f'<defs>{"".join(defs)}</defs>' if defs else '')+f'<g transform="translate({ox:.2f},{oy:.2f}) scale({scale:.4f})">{"".join(body)}</g>'
 return svg_wrap(inner)


def preview_svg(theme):
    cat = theme.get("category")
    if cat == "battery":
        return battery(theme)
    states = theme["renderer"]["states"]
    want = "wifi4" if cat == "wifi" else "signal4of4"
    if want not in states:
        want = next(iter(states))
    return vector(theme, want)

def main():
    pack = Path(sys.argv[1])
    dest = sys.argv[2] if len(sys.argv) > 2 else pack.as_posix()
    with zipfile.ZipFile(pack) as z:
        theme = json.loads(z.read("theme.json"))
    category = theme.get("category")
    if category not in ("battery", "wifi", "signal"):
        sys.exit(f"Unknown pack category: {category}")
    name = str(theme.get("name") or Path(dest).stem)
    stem = Path(dest).stem
    preview_rel = f"previews/community/{category}/{stem}.svg"
    preview_path = Path(preview_rel)
    preview_path.parent.mkdir(parents=True, exist_ok=True)
    preview_path.write_text(preview_svg(theme))
    dl = "https://raw.githubusercontent.com/markbencze/Statusfaction-Community-Creations/main/" + quote(dest)
    safe = html.escape(name)
    # Contributor by-line: the submission workflow records the form's
    # "Your name" answer in community/contributors.json, keyed by the
    # pack's repo path. Show it under the pack name when present; packs
    # without a recorded name simply show no by-line.
    contributor = ""
    contributors_path = Path("community/contributors.json")
    if contributors_path.exists():
        try:
            contributor = str(json.loads(contributors_path.read_text()).get(dest) or "")
        except Exception:
            contributor = ""
    contributor = re.sub(r"\s+", " ", contributor.replace("|", " ")).strip()[:60]
    byline = f"<br>Submitted by {html.escape(contributor)}" if contributor else ""
    row = f'| <a href="{dl}"><img src="{preview_rel}" alt="{safe} preview" width="120"></a> | **[{safe}]({dl})**{byline} |'
    gallery = Path("COMMUNITY_GALLERY.md")
    text = gallery.read_text() if gallery.exists() else ""
    marker = f"<!-- community-{category} -->"
    if row in text:
        print("Gallery entry already present")
        return
    if marker not in text:
        sys.exit(f"Marker {marker} not found in COMMUNITY_GALLERY.md")
    # remove empty-state line for this section if present
    text = text.replace(f"_No community {category} packs yet._\n", "")
    text = text.replace(marker, row + "\n" + marker, 1)
    gallery.write_text(text)
    print(f"Preview {preview_rel} and gallery entry for {name}")

if __name__ == "__main__":
    main()
