# Recipes: start from the figure nearest to yours

Find the figure that is closest to yours, copy its code and change the names. `palette()` gives plain hex codes and
`heatmap()` gives a plain colormap and norm, so you plot as usual.

- Groups: [bars or lines by group](#bars-or-lines-by-group), [one group to stress](#one-group-to-stress-among-greys),
  [two factors](#two-factors), [groups that relate](#groups-that-relate-to-each-other),
  [volcano plot](#volcano-plot), [scatter plot with many groups](#scatter-plot-with-many-groups)
- Colors you were given: [check and repair them](#colors-you-were-given),
  [replace them with Wada's](#wadas-colors-instead-of-yours), [paler states](#paler-states-of-given-colors),
  [election map](#election-map), [status colors](#status-colors)
- Values: [lines with an order](#lines-with-an-order), [heatmap with groups beside it](#heatmap-with-groups-beside-it),
  [numbers on cells](#numbers-on-heatmap-cells), [several panels](#several-panels-on-one-scale),
  [change around zero](#change-around-zero), [rainfall and counts](#rainfall-counts-and-other-data-that-spans-decades),
  [phase or direction](#phase-or-direction), [direction and speed](#direction-and-speed-in-one-picture), [a range to highlight](#a-range-to-highlight),
  [merged channels](#merged-channels-microscopy-and-astronomy)
- Any figure: [overlapping groups](#overlapping-groups), [text on a fill](#text-on-a-colored-fill),
  [a figure that is already drawn](#a-figure-that-is-already-drawn), [the final check](#the-final-check)

![Eight small figures, one for each of eight recipes](../../examples/recipes.webp)

*Eight of the recipes: [one group to stress](#one-group-to-stress-among-greys) (a), [two factors](#two-factors) (b),
[volcano plot](#volcano-plot) (c), [election map](#election-map) (d), [numbers on cells](#numbers-on-heatmap-cells) (e),
[change around zero](#change-around-zero) (f), [rainfall](#rainfall-counts-and-other-data-that-spans-decades) (g) and
[a range to highlight](#a-range-to-highlight) (h). The data is simulated, and [`examples/recipes.py`](../../examples/recipes.py) draws the figure.*

The examples assume `import wada`, `numpy as np`, `matplotlib.pyplot as plt`, a figure `fig` with an axes `ax`, and data
arrays such as `x`, `y` and `z`.

## Bars or lines by group

```python
p = wada.palette(["North", "South", "East", "West"], use="areas", avoid="Black")     # "lines" for a line plot
ax.bar(["North", "South"], [3, 5], color=[p["North"], p["South"]])
```

`avoid="Black"` keeps out dark colors that look black.

## One group to stress among greys

```python
p = wada.palette({"Focus": 1, "Others": "quiet"}, colors={"Focus": "blue"}, contrast={"Focus": 4.5}, use="areas")
```

`"quiet"` is a pale grey that stands out from the page less than every other color.

## Two factors

Here three drugs are tested with and without a mutation. Each drug gets a hue, and the second factor sets the shade.

```python
drugs = {d: ("shades", [f"{d}, mutant", f"{d}, wild type"]) for d in ["Drug A", "Drug B", "Drug C"]}
p = wada.palette(drugs | {"Vehicle": "Black"}, use="lines", room=0)
```

## Groups that relate to each other

`suggest()` returns several plans, so that you can look at them and choose. `palette()` then keeps the plan that you chose
and saves it under its names.

```python
sets = wada.suggest({"Inside": ["driver", "passenger"], "Outside": ["on foot", "by bicycle"],
                     "Speed": ("shades", ["high", "low"]), "Not recorded": "quiet"},
                    between={("Inside", "Outside"): "complementary", "rest": "different hue"},
                    background="white", use="areas")
plan = wada.palette(sets[0].subsets, "road.json", background="white", use="areas", room=0)
driver, context = plan["driver"], plan["Not recorded"]
```

## Volcano plot

Red and blue are fixed by custom, and the points that are not significant recede.

```python
p = wada.palette({"Up": 1, "Down": 1, "Not significant": "quiet"}, colors={"Up": "red", "Down": "blue"},
                 use={"Not significant": "areas", "rest": "points"}, room=0)
```

## Scatter plot with many groups

With 15 or 28 groups, such as clusters of cells, no palette keeps every pair easy to tell apart. `touching()` finds the
groups that lie next to each other, and only those must then be easy to tell apart. Write the names on the plot as well.

```python
near = wada.touching(x, y, cluster)
p = wada.palette(list(near), touching=near, use="lines", colors="any")       # "areas" for dots above size 100
ax.scatter(x, y, c=[p[c] for c in cluster], s=8)
report = wada.check(fig, touching=p)                                        # preview(fig, touching=p) as well
```

## Colors you were given

These can be party colors, a brand or the scenarios of a report. Check them first. `optimize()` then changes only what
fails, here once for a light page and once for a dark one.

```python
parties = {"Labour": "#d93a2f", "National": "#1f3f8f", "Lib Dems": "#f2c200", "Greens": "#2e9d4f"}
print(wada.check(parties, use="lines"))                                      # what fails, and by how much
fixed = wada.optimize(parties, use="lines", background=["white", "#191919"])  # keep=["Labour"] locks a color
print(fixed["white"].changes)
```

## Wada's colors instead of yours

A logo or a poster can have the closest of Wada's colors in place of its own. `match()` chooses colors that stay
apart. Colors that are equal stay equal.

```python
logo = ["#1f5fa8", "#f28c28", "#ffffff", "#2f3b45"]
closest = wada.match(logo)
print(closest.names)                                         # Blue, Yellow Orange, White and Deep Slate Green
ax.barh(range(4), 1, height=1, color=closest)
pair = wada.match(logo, combinations=True, keep=[2])         # his combination 140, and the white stays as it is
wada.show(wada.match(logo, combinations=2, count="all"))     # the other sets that are nearly as close, to choose by eye
```

## Paler states of given colors

`tint()` chooses how pale each state becomes, so that the states stand apart from the parties and from each other. One plan
then adds the ink and the grid, and says what each color is for.

```python
ours = wada.optimize(parties, use="lines", contrast=4)       # darker than lines need, which leaves room for pale states
held = {f"{name}, held": color for name, color in wada.tint(ours, background="white").items()}
use = {name: "areas" for name in held} | {"Ink": "text", "Grid": "guides", "rest": "lines"}
plan = wada.palette({**ours, **held, "Ink": "#1a1c20", "Grid": "quiet"}, use=use, room=0)
assert all(wada.check(plan, background="white", use=use).values())
```

Text and gridlines use up none of the colors that the data needs. A grey "Others" that fills areas does, so plan such a grey first and pass
that plan on: `tint(ours, among=plan)`.

## Election map

Each party has a color for "won" and a paler one for "leading". The greys mean that the result is not known, and must not
look like a narrow lead. Plan the greys first and the pale colors after them. `optimize()` then moves the few that are
still too close.

```python
won = wada.optimize(parties, use="areas")
p = wada.palette({**won, "Not known": ("quiet", ["too close to call", "not declared"])}, use="areas", room=0)
leading = {f"{name} leading": color for name, color in wada.tint(won, among=p, strict=False).items()}
states = wada.optimize({**p.colors, **leading}, use="areas", keep=list(won))
```

## Status colors

```python
status = wada.optimize({"OK": "Green", "Warning": "Orange Yellow", "Problem": "Scarlet"}, use="lines")
```

## Lines with an order

For temperature, time, field or position, the color is computed from the value. No line becomes too pale to read, which
often happens when line colors are taken from a colormap.

```python
shade = wada.sweep(temperatures)
for T in temperatures:
    ax.plot(bias, curves[T], color=shade(T), label=f"{T} K")
fig.colorbar(shade.bar, ax=ax, label="Temperature (K)")
```

## Heatmap with groups beside it

Plan the groups as usual. They may repeat colors of the map, because readers do not take a labeled panel for a part of it.

```python
look = wada.heatmap(z)
groups = wada.palette(["Treated", "Control"], use="areas")
```

When a bar or a point shows a value of the map, a repeated color even helps. Give it the color that the map has for that
value: `look["cmap"](look["norm"](value))`.

Use `avoid=look["cmap"]` only if a reader could take a group for a value, such as when a strip of group colors touches the
map. It leaves few colors: of Wada's, about a third with `viridis` and almost none with a two-sided map. The other
order works too: `wada.heatmap(z, avoid=list_of_colors)` finds a map whose hues are clear of your colors.

If `avoid=` leaves too few colors and the axis already names the bars, one color for all of them is enough. Draw a bar that is
only context as an outline:

```python
look = wada.heatmap(change, "brown", "teal", center=0)
p = wada.palette({"Stations": 1}, use="areas", avoid=look["cmap"], room=0)
axes[2].bar(["North", "South", "East"], [5, 3, 4], color=p["Stations"])
axes[2].bar("Not recorded", 1, facecolor="none", edgecolor="black")
```

## Numbers on heatmap cells

```python
look = wada.heatmap(z)
ax.imshow(z, **look)
for (row, column), value in np.ndenumerate(z):
    fill = look["cmap"](look["norm"](value))
    ax.text(column, row, f"{value:.1f}", ha="center", va="center", color=wada.text_color(fill))
```

## Several panels on one scale

The panels may differ in size. One colorbar then fits all of them.

```python
look = wada.heatmap([z1, z2, z3])
axes[0].imshow(z1, **look)
axes[1].imshow(z2, **look)
```

## Change around zero

The hues are fixed by custom (brown for dry, teal for wet), the values are shown in classes, and missing data gets a color
of your choice.

```python
look = wada.heatmap(change, "brown", "teal", center=0, bins=[-5, -1, 1, 5], extend="both", missing="#c8c8c8")
```

## Rainfall, counts and other data that spans decades

```python
blue = wada.colormap("sequential", "blue").reversed()                                     # from pale to dark
look = wada.heatmap(np.where(rain > 0, rain, np.nan), cmap=blue, log=True, ignore=0)      # zeros are shown as missing
look = wada.heatmap(rain, cmap=blue, bins=[.1, 1, 5, 20, 50], extend="both")              # zeros get a color of their own
```

`heatmap(rain, "blue")` would run from dark to light. Here the map is reversed, so that little rain is pale.

## Phase or direction

The two ends of the colormap meet, and a color wheel is the legend.

```python
im = ax.imshow(phase, **wada.heatmap(phase, period=2 * np.pi))
wada.legend(im, label="Phase")                                               # shape="bar" for a straight one
```

## Direction and speed in one picture

Here the color shows the direction of a flow, and the brightness shows its speed. `ceedee` has one lightness throughout, so dark always
means slow. The disc beside the plot is the key: it shows the color of each velocity.

```python
def colors(u, v, fastest):
    turn = np.arctan2(v, u) / (2 * np.pi) % 1                  # 0 to the right, 1/4 upward
    bright = np.sqrt(np.clip(np.hypot(u, v) / fastest, 0, 1))  # the square root keeps slow parts out of the black
    return plt.get_cmap("ceedee")(turn)[..., :3] * bright[..., None]

u, v = np.random.default_rng(0).normal(size=(2, 64, 64))       # your velocities to the right and upward
axes[0].imshow(colors(u, v, 2.5), origin="lower")

side = np.linspace(-2.5, 2.5, 300)
right, up = np.meshgrid(side, side)
disc = np.where((np.hypot(right, up) <= 2.5)[..., None], colors(right, up, 2.5), 1)
axes[1].imshow(disc, extent=(-2.5, 2.5, -2.5, 2.5), origin="lower")
```

![A turbulent flow with arrows, and with direction as color and speed as brightness, beside the key](../../examples/velocity.webp)

*The same flow twice: with its speed as color and its direction as arrows (a), and with both in one color (b). In (c), each velocity has its
color. L is the side of the square, and U is the root mean square of the speed. Data: our own simulation of turbulence in two dimensions.
[`examples/velocity.py`](../../examples/velocity.py) draws the figure.*

Every point of (b) shows a direction, and not only the places with an arrow. **Color-blind readers cannot read all directions in (b),** so give
them (a) as well. [More about `ceedee`](colormaps.md#phase-and-amplitude-together).

## A range to highlight

The highlight changes the hue and keeps the lightness, so lightness still follows the values.

```python
look = wada.heatmap(z, cmap="gray")
ax.imshow(z, **wada.insert(look, "orange", .5, .7))
```

## Merged channels: microscopy and astronomy

```python
nuclei, filaments = np.random.default_rng(0).random((2, 64, 64))
mix = wada.channels({"Nuclei": nuclei, "Filaments": filaments})
ax.imshow(mix.image)
mix.legend(ax)                                                 # which color is which, and what the overlap looks like
axes[0].imshow(nuclei, cmap="gray", clim=mix.limits["Nuclei"]) # one channel alone shows most detail in grey
wada.channels(["Nuclei", "Filaments"]).colors                  # the colors alone, for use in Fiji
wada.channels({"Nuclei": nuclei, "Filaments": filaments}, stretch="asinh")      # also shows what is faint beside something bright
```

![The galaxy M51 in visible light and X-rays, merged, and as color-blind readers see it](../../examples/galaxy.webp)

*The Whirlpool Galaxy, M51, turned on its side. Stars and dust show in visible light (a), and hot gas and very compact objects in X-rays
(b). In the merged picture (d), the X-ray sources stay clear with red-green color blindness (e). In red and green, they get lost among the
spiral arms (f). The files were prepared for pictures, so their numbers are not measured brightness. Credit: X-ray: NASA/CXC/Wesleyan
Univ./R.Kilgard, et al; Optical: NASA/STScI. [Source and changes](../../examples/data/README.md#sky).*

![Simulated cells in blue and gold and in red and green, as most people and as color-blind readers see them](../../examples/channels.webp)

*Simulated nuclei and filaments. In red and green (d), the nuclei fade among the filaments for readers with red-green color
blindness (e). In blue and gold (a), they stay clear (b), and overlaps turn white.*

- **Two channels** work for every reader. The colors are blue and gold, in the order of the names. For
  others, fix one with `colors={"Nuclei": "azure"}`, and the other is chosen to go with it.
- **Three channels** are the most. Color-blind readers can tell the channels and the overlaps apart at equal strength, but not in every
  mixture, whatever the colors. Show each channel in grey beside the merged picture. `colorblind=False` gives colors that
  are clearer for everybody else.
- **Brightness:** 0.35% of the pixels are cut off, half of them at each end. This also makes the noise of an empty channel
  bright. For pictures that readers compare, set the same limits: `wada.channels(data, limits=mix.limits)`.
- **`stretch="asinh"`** suits telescope pictures, where a core can be thousands of times brighter than what surrounds it, and very
  bright spots under a microscope. Faint things become visible, and the key keeps the values of the data. Say in the caption that brightness is stretched.
- **The channels are added as in Fiji,** so its composite pictures look the same with these colors.

## Overlapping groups

Where see-through fills overlap, their colors mix. Two groups give three colors, and three groups give up to seven. That is too many to tell
apart by color alone, so give each fill a solid outline in its own color:

```python
runs = {"Run 1": [3, 4, 4, 5], "Run 2": [4, 5, 5, 6], "Run 3": [6, 7, 7, 8]}      # your values
p = wada.palette(list(runs), use="areas", room=0)
for name, values in runs.items():
    ax.hist(values, bins=20, histtype="stepfilled", facecolor=(p[name], .5), edgecolor=p[name], lw=2, label=name)
```

![Three see-through histograms without outlines, with outlines and as seen with color blindness, and three bands with outlines](../../examples/overlap.webp)

*Three groups at an alpha of 0.5. Without outlines, it is hard to see which edge belongs to which group (a). With outlines, each group can be
followed through the others (b), also with red-green color blindness (c). The same works for bands (d). The data is simulated.
[`examples/overlap.py`](../../examples/overlap.py) draws the figure.*

`fill_between()` takes `facecolor` and `edgecolor` in the same way. The form `(color, alpha)` needs matplotlib 3.8 or newer.

**Solid bands** are another way, for example for two bands around one line:

```python
band50, band95 = wada.tint("#1f3f8f", levels=2)                              # solid, and the palest is last
```

`check(fig)` tests the colors that appear where see-through fills without outlines overlap. It also judges each see-through color as it
looks on the page. For a list of colors, write the alpha into the color: `wada.check({"Run 1": "#d93a2f80"}, use="areas")`.

## Text on a colored fill

```python
ax.text(.5, .5, "48 short", color=wada.text_color("#1f3f8f"))                # black or white, whichever is easier to read
```

## A figure that is already drawn

`optimize()` repairs the colors of a finished figure in place, whoever drew it: lines, bands, bars, legend, labels and
colormaps.

```python
done = wada.optimize(old_fig)                                                # save the figure first if you want both
print(done.changes, done.broken)
```

## The final check

```python
print(wada.check(fig, names=p))                                              # every color, judged as it is drawn
wada.preview(fig, names=p).savefig("check.png")                              # as color-blind readers see it
```

Look at the preview. A view in which two colors look alike has its title in red, and the failures are listed below it.
