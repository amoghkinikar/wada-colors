# wada: a guide for agents

wada chooses, checks and repairs the colors of matplotlib figures, so that every reader can tell them apart, also with color
blindness. It is not in your training data: take calls from this page, from the pages in `wada/docs/` and from
`help(wada.palette)`, not from memory.

This page covers most figures. Open another page only when the table sends you there. To change the library itself, go to
[the last section](#if-you-change-wada-itself).

## Steps for a figure

1. **List everything that gets a color,** also greys, text and gridlines, and what each one draws: fills (`"areas"`), lines
   (`"lines"`), small markers (`"points"`), `"text"`, or axes and gridlines (`"guides"`).
2. **Say how these things relate:** a pair, opposites, levels of one thing, context that recedes, a hue fixed by custom.
   Then ask for that, so that the colors explain the figure.
3. **Plan all of them in one call** from the table below. A panel beside a heatmap may repeat its colors. Only marks
   drawn on top of the map need `avoid=`.
4. **Draw** with the colors of the plan.
5. **Run `wada.check(fig, names=p)`** and correct every `FAIL`. Warnings name the call that solves the problem.
6. **Save `wada.preview(fig, names=p)` and look at it.**

A figure is done when `all(wada.check(fig).values())` is true, you have looked at the preview, and labels, markers or
position also say what the colors say. If a script makes several figures, this holds for each one.

## Which call

| You have | Call | More |
|---|---|---|
| Named groups, no colors yet | `p = wada.palette({"A": 1, "B": 1, "Others": "quiet"}, use="areas", room=0)`, then `p["A"]` | [palettes](wada/docs/palettes.md) |
| Groups that relate | `between={("Gain", "Loss"): "complementary"}`; `("shades", ["low", "high"])` for levels | [palettes](wada/docs/palettes.md#say-how-the-colors-relate) |
| A palette that readers know | `style="tab10"`, `"okabe-ito"`, `"tol"` or `"petroff"`; fills start from `"observable"`, and `style="wada"` gives Wada's own colors | [palettes](wada/docs/palettes.md#known-palettes-style) |
| Other colors for lines or points | `seed=1` to `seed=4` give the next sets that were chosen by eye | [palettes](wada/docs/palettes.md#sets-for-lines-and-points) |
| A hue fixed by custom | `colors={"Flooded": "blue"}`; words such as `"pale blue"` or `"any teal"` work | [palettes](wada/docs/palettes.md#choose-hues-in-words) |
| One color to use exactly | `{"Reference": "#1f3f8f"}` in the same `palette()` | |
| Several plans to choose from | `sets = wada.suggest({...})`, `wada.show(sets)`, then `wada.palette(sets[0].subsets)` | [palettes](wada/docs/palettes.md#see-several-plans-suggest) |
| More than 10 fills, or 7 fills or lines on a dark page | `between="any"`; for clusters `near = wada.touching(x, y, labels)`, `palette(list(near), touching=near)`, and `touching=p` in `check()` and `preview()` | [palettes](wada/docs/palettes.md#many-groups) |
| Colors you were given | `wada.optimize(colors, use="lines")`; `keep=["A"]` locks one; then read `.moved` for changes that are too large | [own colors](wada/docs/own-colors.md) |
| Colors to replace with Wada's own | `p = wada.match(colors, use="lines")`, then `p.names`; `combinations=True` for one of his combinations; `sets = wada.match(..., count="all")` and `wada.show(sets)` to let a person choose | [own colors](wada/docs/own-colors.md#replace-colors-with-the-closest-of-wadas) |
| A figure that is already drawn | `wada.optimize(fig)` changes it in place | [own colors](wada/docs/own-colors.md#repair-a-finished-figure) |
| Paler states or bands of a color | `wada.tint(color, among=p)`, `levels=2` for two bands | [own colors](wada/docs/own-colors.md#paler-states-bands-and-text) |
| Text on a fill or a cell | `wada.text_color(fill)` | |
| Lines ordered by a value | `shade = wada.sweep(values)`, then `shade(v)` and `shade.bar` for the colorbar | [heatmaps](wada/docs/heatmaps.md#lines-with-an-order-sweep) |
| Values in 2D | `ax.imshow(z, **wada.heatmap(z))` with `center=0`, `log=True` or `bins=[...]` | [heatmaps](wada/docs/heatmaps.md) |
| Several named maps to choose from | `wada.show(data=z)` draws the data in maps that suit it, `wada.show(["orbit", "reef"], data=z)` in these | [heatmaps](wada/docs/heatmaps.md#choose-a-map-by-eye) |
| Lines, points or labels on top of a heatmap | `wada.palette({...}, avoid=look["cmap"])`, or give them an outline | [heatmaps](wada/docs/heatmaps.md#colors-on-a-heatmap-or-beside-it) |
| Limits of your own, with other colors beyond them | `wada.heatmap(z, limits=(-70, 0), extend="both")`; `under=` and `over=` set yours | [heatmaps](wada/docs/heatmaps.md#extreme-values-classes-and-missing-data) |
| Several panels, one scale | `look = wada.heatmap([z1, z2])`, then `imshow(z1, **look)` | |
| Angles or phase | `wada.heatmap(z, period=360)`, and `wada.legend(im)` for a color wheel | [colormaps](wada/docs/colormaps.md#cyclic-maps-and-their-legend) |
| Values that repeat after two turns (4π) | copy the two-turn map from the page: wada has none of its own | [colormaps](wada/docs/colormaps.md#maps-with-several-turns) |
| A photo whose colors the map should have | `maps = wada.from_photo("beach.jpg", count=4)`, then `wada.show(maps)` | [colormaps](wada/docs/colormaps.md#a-map-from-a-photo) |
| A photo whose colors the groups should have | `p = wada.palette_from_photo("beach.jpg", ["Sand", "Clay"])`; `count=4` and `wada.show(sets)` to let a person choose | [palettes](wada/docs/palettes.md#colors-from-a-photo) |
| Ranges of values that need a map each, such as sea and land | `ax.imshow(z, **wada.join({-450: "alpenglow", 0: "grove_r", 2200: None}))` | [colormaps](wada/docs/colormaps.md#several-maps-each-for-its-own-values) |
| Channels of a microscope or telescope to merge | `mix = wada.channels({"DNA": a, "Actin": b})`, then `mix.image` and `mix.legend(ax)` | [recipes](wada/docs/recipes.md#merged-channels-microscopy-and-astronomy) |
| Another program: Fiji, Origin, Gwyddion, ParaView, LaTeX | `wada.export("reef", "reef.lut")` | [reference](wada/docs/reference.md#use-the-colors-in-other-software) |
| A range to highlight | `wada.insert(look, "orange", 3, 5)` | [colormaps](wada/docs/colormaps.md#highlight-a-range-of-values) |
| A map without a dark end, or of one lightness | `cmap="fjord"` or `"lantana"`; `wada.colormap("sequential", "Scarlet", lightness=(45, 97))` | [colormaps](wada/docs/colormaps.md#light-maps) |
| A colormap from elsewhere | `wada.check("jet")`, `wada.optimize("jet")`; `linear=True` for straight lightness | [colormaps](wada/docs/colormaps.md) |
| A light and a dark page | `background=["white", "#191919"]` | [palettes](wada/docs/palettes.md#light-and-dark-pages) |
| A figure that must meet WCAG | `contrast=3` for lines and fills | |

The [recipes](wada/docs/recipes.md) have code for each of these, and for volcano plots, election maps, rainfall and more.

## Examples

```python
# Groups as bars, one grey for context, black ink. All colors come from one call.
p = wada.palette({"Treated": 1, "Control": 1, "Not recorded": "quiet", "Ink": "Black"}, colors={"Treated": "blue"},
                 use={"Ink": "text", "rest": "areas"}, room=0)
ax.bar(["Treated", "Control", "Not recorded"], [5, 3, 1], color=[p["Treated"], p["Control"], p["Not recorded"]])
```

```python
# A heatmap with a point marked on it. The mark keeps clear of the map's colors, because it lies on top of them.
look = wada.heatmap(z)
ax.imshow(z, **look)
mark = wada.palette({"Defect": 1}, avoid=look["cmap"], use="lines", room=0)
ax.plot(12, 20, "o", color=mark["Defect"])
```

```python
# Colors that you were given: see what fails, then change only that.
parties = {"Labour": "#d93a2f", "National": "#1f3f8f", "Lib Dems": "#f2c200", "Greens": "#2e9d4f"}
print(wada.check(parties, use="lines"))
fixed = wada.optimize(parties, use="lines")
print(fixed.changes, fixed.broken)
```

## Common mistakes

| Instead of | Do this |
|---|---|
| adding a grey, black or hex code by hand | put it in the plan, or check it together with the plan |
| leaving out `use=` | say what each color draws; without it, `check()` and `optimize()` do not test the colors against the page |
| `("greys", 1)` for context, which may be nearly black | `"quiet"` |
| line colors from a colormap, where the pale end disappears | `sweep()` |
| adding names in later calls, which may change every color | name everything in the first call, or save to a file: `palette({...}, "paper.json")` |
| `strict=False` or `colorblind=False` to stop a warning | read the failure first; `wada.check(colors).failures` lists every pair |
| `grey=True` as a precaution | use it only for a figure that is printed in black and white, because it makes colors weaker |

wada checks colors, not layout. It does not handle CMYK or finished SVG and PDF files.

## Other pages

| Page | Open it when |
|---|---|
| [warnings.md](wada/docs/warnings.md) | a warning or an error is not clear: search for its words |
| [reference.md](wada/docs/reference.md) | you need a signature, or what a call returns |
| [gallery.md](wada/docs/gallery.md) | a person wants to choose a named map by eye |
| [wada-sets.md](wada/docs/wada-sets.md) | someone asks for Wada's own combinations, or for a cover or poster |
| [combinations.md](wada/docs/combinations.md), [months.md](wada/docs/months.md), [picks.md](wada/docs/picks.md) | a person wants to choose a set of colors by eye |
| [methods.md](wada/docs/methods.md) | someone asks how colors are compared, or where a limit comes from |

## If you change wada itself

- Run only the test files that your change touches, such as `python tests/test_sets.py`. The whole collection takes several
  minutes. [CONTRIBUTING.md](CONTRIBUTING.md) lists which file covers which module.
- For a bug that you fix, add a line to the test of that feature. Write a new test only for a new feature.
- `python tests/test_docs.py` runs every example in the guides and checks signatures, limits, links and the length of this
  page. Run it after a change to a public function or to a guide.
- Put new details on a page in `wada/docs/`, not here. This page is read into every session and has a limit of 150 lines.
- Do not edit `wada/data/`. Edit the lists in `source/` and run `python -m wada.build`.
