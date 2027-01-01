# Reference: every function, how to write a color, and what comes back

- [Functions](#functions)
- [How to write a color](#how-to-write-a-color)
- [What comes back](#what-comes-back)
- [Use the colors in other software](#use-the-colors-in-other-software)

## Functions

`help(wada.palette)`, and the same for the others, explains every argument.

| Purpose | Functions |
|---|---|
| Colors for named things | `palette`, `suggest`, `palette_from_photo`, `distinct`, `touching` |
| Values as color | `heatmap`, `sweep`, `colormap`, `from_photo`, `legend`, `insert`, `join`, `channels`, `export` |
| Your own colors and figures | `check`, `optimize`, `match`, `preview`, `tint`, `text_color`, `lightness`, `feel` |
| Look up colors and sets | `color`, `colors`, `find`, `get`, `months`, `picks`, `show`, `use` |

```text
channels(data, colors=None, limits=None, *, stretch=None, colorblind=True, strict=True)
check(cmap, type=None, *, background=None, use='any', grey=False, avoid=None, colorblind=True, contrast=None, touching=None, names=None, turns=None)
color(name)
colormap(type='sequential', *groups, count=None, background='white', focus=None, seed=0, colorblind=True, strict=True, soft=False, lightness=None)
colors(near=None, n=5, hue=None)
distinct(n, background='white', include=())
export(what, file, kind=None)
feel(colors)
find(role=None, n=None, include=None, background=None, colorblind=True, kind=None, ordered=None, opposed=None)
from_photo(photo, *, crop=None, hues=None, along=None, lightness=None, count=None, colorblind=True, strict=True)
get(number)
heatmap(data, *colors, center=None, period=None, border=None, log=False, ignore=None, focus=None, background='white', missing=None, cmap=None, optimize=False, soft=False, bins=None, avoid=None, seed=0, colorblind=True, strict=True, extend=None, turns=None, limits=None, under=None, over=None)
insert(base, highlight, low=None, high=None, *, steady=True, blend=0.12, colorblind=True, strict=True)
join(*parts, widths=None, strict=True)
legend(im, ax=None, cax=None, shape='wheel', *, label=None, turns=None, zero='E', clockwise=False, size=0.35, location='right')
lightness(colors)
match(colors, combinations=False, count=None, *, spare=False, use='any', background='white', grey=False, avoid=None, contrast=None, keep=(), colorblind=True, strict=True)
months(month=None, main=None, accent=None, n=None)
optimize(cmap, type=None, vivid=False, colorblind=True, strict=True, *, smooth=False, linear=False, background='white', use='any', grey=False, avoid=None, keep=(), hue=20, contrast=None, families=None, fewest=False, keep_hues=True, turns=None)
palette(families=None, file=None, *, start=None, replace=(), room=None, between='unrelated', colors='wada', use=None, touching=None, avoid=None, background=None, colorblind=None, grey=None, contrast=None, feel=None, order=None, style=None, strict=True, seed=0)
palette_from_photo(photo, groups=6, *, crop=None, count=None, colors='photo', use='areas', background='white', colorblind=True)
picks(hue=None, without=None, twice=None, background=None)
preview(figure, views=('normal', 'deutan', 'protan', 'tritan', 'grey'), width=4.5, checks=True, grey=False, *, background=None, touching=None, names=None)
show(what=None, data=None, **scale)
suggest(what, n=None, between='unrelated', include=(), count=8, colors='wada', colorblind=True, background=None, ordered=None, opposed=None, seed=0, avoid=None, use=None, grey=False, contrast=None, feel=None)
sweep(values, *groups, center=None, log=False, avoid=None, background='white', reverse=False, colorblind=True, strict=True, seed=0)
text_color(fill, dark='#000000', light='#ffffff')
tint(colors, share=None, background='white', *, levels=1, among=None, use='areas', colorblind=True, grey=False, strict=True)
touching(x, y, labels, near=0.04)
use(what)
```

`wada.maps` holds the named maps, `wada.combinations` Wada's 348 combinations, and `wada.LIMITS` every limit with its unit and
source.

## How to write a color

Every argument that takes a color takes all of these forms:

| Form | Example |
|---|---|
| one of Wada's names | `"Scarlet"` |
| a name that matplotlib knows | `"crimson"`, `"tab:blue"`, `"C0"`, `"xkcd:teal"` |
| a code | `"#cb2f43"`, `"#c24"`, `"rgb(203, 47, 67)"` |
| red, green and blue from 0 to 1 | `(.8, .18, .26)` |

`wada.color(c)` turns any of them into a hex code. Wada's names come first: `"blue"` is his Blue, `#006eb8`, and `"black"` is
his Black, `#272325`. Only as a page are `"white"` and `"black"` pure.

An argument that takes several colors accepts a list, `{name: color}`, a combination or a whole palette, as in `check(p)` and
`avoid=p`. In `palette()`, a list of words names the members of a family. To give those members colors by name, write
`{"alone": "Scarlet", "with others": "Blue"}`.

## What comes back

| Call | Result |
|---|---|
| `palette()` | a palette: `p["A"]` is a hex code and `p["Pair"]` a tuple; `.colors` in the order of the call, `.on(page)`, `.paint(ax)`, `.rename({...})`, `.reserved` |
| `suggest()` | a list of sets, best first, each with `.colors`, `.subsets` and `.loosened` |
| `check()` | `{rule: passed}` with `.worst`; for sets and figures also `.failures`; for several pages `{page: report}` |
| `optimize()` | what you gave, repaired: the same names, a list, a map or the figure itself; `.changes`, `.moved`, `.broken` |
| `match()` | the same names or a list, with Wada's colors: `.names`, `.moved`, `.changes`, `.combinations`, `.spare`, `.broken` and your own colors in `.given`; with `count=`, a list of such sets |
| `heatmap()` | `{"cmap": ..., "norm": ...}` for `imshow(z, **look)` |
| `from_photo()` | a colormap, or with `count=` a list of them; `.source` names the photo |
| `palette_from_photo()` | a list of hex codes, or `{name: hex code}` if you gave names; with `count=` a list of such sets, best first; with `None` instead of groups, every color found |
| `channels()` | `.image` for `imshow()`, `.colors`, `.legend(ax)`, `.limits`, `.clipped`, `.margins`, `.broken` |
| `join()` | for colors, a combination; for two maps, one map; for `{value: map}`, `{"cmap": ..., "norm": ...}` like `heatmap()` |
| `sweep()` | a function: `shade(value)` is a color, and `shade.bar` is for a colorbar |
| `tint()` | the same shape as you gave; with `levels=2`, one result for each level, palest last |
| `preview()`, `show()` | a matplotlib figure; `show()` draws one set on lines, bars and maps, and a list of sets side by side; with `data=z` it draws your data in each map |

- A margin in `.worst` always comes last. For a colormap, `.worst` has places on the map from 0 to 1 instead of colors, and a
  margin is infinite when nothing counts against the map.
- A dict, a combination, a matplotlib list of 20 colors or fewer and what `optimize()` or `match()` gives back for one count as
  a set of separate colors. A plain list of colors counts as a colormap, unless you pass `type="categorical"`. `match()` reads
  every list as separate colors.
- A set from `suggest()` and one from `palette()` for the same request need not be the same. To keep a set, pass it on:
  `palette(sets[0].subsets)`.

## Use the colors in other software

`export()` writes a file for another program. The ending of the file says which one:

```python
wada.export("reef", "reef.lut")                                # Fiji and ImageJ
wada.export("reef", "reef.pal")                                # Origin
wada.export("reef", "reef.json")                               # ParaView
wada.export("reef", "reef", kind="gwyddion")                   # Gwyddion: its files have no ending
wada.export("reef", "reef.csv")                                # MATLAB: colormap(readmatrix("reef.csv"))
wada.export({"Treated": "Scarlet", "Control": "Blue"}, "colors.tex")      # LaTeX: also for colormaps, with pgfplots
wada.export({"Treated": "Scarlet", "Control": "Blue"}, "colors.gpl")      # GIMP and Inkscape
```

`help(wada.export)` says where each program looks for the file. For seaborn, scanpy and R, pass the colors directly:

```python
p = wada.palette({"Treated": 1, "Control": 1}, use="areas", room=0)
look = wada.heatmap(z)
colors = {name: p[name] for name in ["Treated", "Control"]}                            # seaborn and scanpy: palette=
in_r = "c(" + ", ".join(f"'{name}' = '{code}'" for name, code in p.colors.items()) + ")"   # R
table = look["cmap"](np.linspace(0, 1, 256))[:, :3]                                    # a colormap as red, green, blue
```
