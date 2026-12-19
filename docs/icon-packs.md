# Icon packs that follow the style

Flamingo Settings › Appearance › Tint Icons recolours an app's icon
properly when the icon theme draws it for that: the shapes are marked with
the colour they stand for, and Flamingo puts the style's colours in their
place. Icons that are not marked keep the gentle tint (their lightness laid
over the accent, half and half).

The marks are KDE's own convention (kiconthemes, `KIconLoaderPrivate::processSvg`),
so the same pack follows the colour scheme in Plasma's Qt programs too when
its `index.theme` says `FollowsColorScheme=true`.

## Drawing an icon for it

An SVG (`.svg` or `.svgz`) with a stylesheet whose id is
`current-color-scheme`, and shapes that take their colour from a class
through `currentColor`:

```xml
<svg xmlns="http://www.w3.org/2000/svg" width="64" height="64" viewBox="0 0 64 64">
  <style type="text/css" id="current-color-scheme">
    .ColorScheme-Background { color:#fafafb; }
    .ColorScheme-Accent { color:#3584e4; }
  </style>
  <rect class="ColorScheme-Background" style="fill:currentColor" x="4" y="4" width="56" height="56" rx="14"/>
  <path class="ColorScheme-Accent" style="fill:currentColor" d="…"/>
</svg>
```

The colours written in the stylesheet are what the icon shows where nothing
recolours it (Tint Icons off, another desktop). Flamingo replaces the whole
stylesheet, so put only these classes in it and keep other styling on the
shapes themselves.

| Class | Flamingo's colour |
|---|---|
| `ColorScheme-Background` | the style's window background (light or dark with the style) |
| `ColorScheme-Text` | the style's text |
| `ColorScheme-Accent`, `ColorScheme-Highlight` | the accent |
| `ColorScheme-HighlightedText` | text on the accent |
| `ColorScheme-PositiveText`, `-NeutralText`, `-NegativeText` | the style's green, yellow and red |

Shades of a colour (a darker rim, a lighter shine) are best drawn as the
class colour with `opacity` or a translucent white or black shape over it,
so they follow too.

## How Flamingo uses it

`tools/icon-tint.py` writes a recoloured copy of each marked app icon (and
folder) to `~/.local/share/icons/Flamingo-Tinted/scalable/`, as an SVG, so it
stays sharp at every size; the rest are tinted 256 px PNGs in `256x256/`. It
runs again when the accent, the style or the icon theme changes.
