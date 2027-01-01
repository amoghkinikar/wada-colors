# Colormaps: make, check, repair and combine them

- [Make a map](#make-a-map)
- [A map from a photo](#a-map-from-a-photo)
- [Light maps](#light-maps)
- [Maps that change only in hue](#maps-that-change-only-in-hue)
- [Check a map](#check-a-map)
- [Repair a map](#repair-a-map)
- [Cyclic maps and their legend](#cyclic-maps-and-their-legend)
- [Maps with several turns](#maps-with-several-turns)
- [Highlight a range of values](#highlight-a-range-of-values)
- [Several maps, each for its own values](#several-maps-each-for-its-own-values)
- [Two maps in one figure](#two-maps-in-one-figure)

Most figures need only `heatmap()`, which also sets the limits: see [heatmaps.md](heatmaps.md).

## Make a map

```python
wada.colormap("sequential", "Scarlet")                         # start from one color
wada.colormap("diverging", ["Deep Indigo", "Blue"], "Scarlet") # or from a group for each side
wada.colormap("cyclic", "Blue", count=4)                       # four maps to choose from
```

The map passes close to each of your colors. Lightness changes at a steady rate and reaches a dark end and a pale end.
A sequential map runs from dark for low values to light for high ones, and `.reversed()` turns it around. If
your colors break a rule, you still get the map, with a warning, and `.broken` lists the rules.

## A map from a photo

```python
cmap = wada.from_photo("beach.jpg")
maps = wada.from_photo("beach.jpg", count=4)                   # different maps from the same photo
wada.show(maps)                                                # maps[2] is the one with the number 2
wada.from_photo("beach.jpg", crop=(.5, .5, 1, 1), along="down")     # the colors in their order from top to bottom
```

![An iris and a hot spring, each with three maps from its colors](../../examples/from_photos.webp)

*Each photo gives several maps. Photos: [an iris](https://commons.wikimedia.org/wiki/File:A_newly_opened_iris,_yet_another_color_of_this_year%27s_amazing_palette._(17440137959).jpg)
by cogdogblog, [CC0](https://creativecommons.org/publicdomain/zero/1.0/), and
[Grand Prismatic Spring](https://commons.wikimedia.org/wiki/File:Grand_prismatic_spring.jpg) by Jim Peaco, National Park Service, public domain.
Pollen: as in the [gallery](gallery.md#maps-with-a-dark-start).*

The map gives each lightness the main hue that the photo has there, and moves from one main hue to the next. Lightness rises at
a steady rate, so a color can be paler or darker than in the photo.

- **If a color is missing,** ask for several maps with `count=4`, or crop to the part that you like. A small bird in front of a large
  brown field gives a brown map. `crop=` takes left, top, right and bottom, from 0 to 1.
- **`hues="blue or green"`** uses only those colors of the photo.
- **`along="down"`** takes the colors in their order across the photo, with the top at the dark end. It suits water that gets
  shallower, or a sky at sunset.
- **For colors of separate groups,** use [`palette_from_photo()`](palettes.md#colors-from-a-photo).
- **To keep a map,** write it to a file with `wada.export(cmap, "beach.csv")`, which `wada.heatmap(z, cmap="beach.csv")` reads
  again. If you publish the map, name the photo and its author.

## Light maps

A map usually has a dark end, because lightness shows small differences best. `lightness=` sets the darkest and the palest
color yourself, in L* from 0 (black) to 100 (white).

```python
wada.colormap("sequential", "Scarlet", lightness=(45, 97))     # from a clear red, without a dark end
wada.colormap("sequential", lightness=(45, 97), count=4)       # four light maps to choose from
```

Black labels can be read on such a map, but it shows fewer steps. More hues make up for part of the lightness that is
missing. The named maps `opal`, `marigold`, `heather`, `fjord`, `grove`, `peony`, `pearl`, `lichen`,
`foxglove`, `sunset` and `winter_sky` are light too.

## Maps that change only in hue

An isoluminant map has the same lightness everywhere. Use one to lay a second value over something that needs the lightness,
such as the shading of a surface.

```python
wada.colormap("isoluminant", ["Violet", "Golden Yellow"])      # low to high; only the hues of the colors count
wada.colormap("isoluminant", ["Deep Lyons Blue", "Green", "Lemon Yellow"], lightness=60)
wada.colormap("isoluminant", count=3)                          # or let wada choose
```

![Shaded relief in grey, and with temperature as color in lagoon and in azurite](../../examples/colormaps_hue_only.webp)

*Relief as shading (a), with the temperature as color on top. In `lagoon`, dark always means shade (b). In `azurite`, the dark blue at the left
also means cold, so that the relief is hard to see there (c). The data is simulated, and [`examples/heatmaps.py`](../../examples/heatmaps.py)
draws the figure.*

Such a map shows fine detail only faintly, because the eye sees detail by lightness. In grey print it shows nothing.

**These maps are not for color-blind readers.** `check()` does not test them for it, and wada warns when you use one. Without lightness, those readers see too few
steps in any such map. If they are among your readers, use a sequential map, or show the second value in a panel of its own. The named maps `lantana` and `lagoon` are of this type, and so is
[`ceedee`](#phase-and-amplitude-together) for angles.

## Check a map

`check()` takes a matplotlib map or its name, or a map from another package. It also takes a list of colors, a table of red,
green and blue, or a text or csv file with such a table.

```python
print(wada.check("jet"))
wada.check("jet").worst["even rate"]                           # (place on the map from 0 to 1, margin)
```

| Rule | What it requires |
|---|---|
| lightness range | the darkest and the palest color of a one-way or a two-sided map are at least 25 L* apart |
| constant lightness | the lightness of a map that changes only in hue varies by at most 3 L*; also for a cyclic map of one lightness |
| lightness direction | lightness goes one way, turns once near the middle of a two-sided map, or rises and falls once on a circle |
| neutral middle | the middle of a two-sided map has little color, so that it belongs to neither side |
| even rate | no place changes so fast that it looks like an edge, or so slowly that it looks like a ring |
| distinct | values that are far apart look different, for typical vision and for red-green color blindness |
| no seam | the ends of a cyclic map meet |

viridis, cividis, Blues, RdBu and twilight pass all of these, and jet and hsv do not.

Two kinds of maps from wada have rules of their own. In a map with a [border](heatmaps.md#a-heatmap-that-suits-the-data), each side
is judged by itself. The shades of `sweep(values, center=0)` color lines and are milder than a heatmap, so for them the two ends must
look different.

## Repair a map

```python
better = wada.optimize("jet")
better.changes, better.moved, better.broken
wada.optimize("cividis", vivid=True)                           # stronger colors with the same hues
wada.optimize("jet", keep_hues=False)                          # fewer hues, for a calmer map: jet in greens and yellows
wada.optimize("harvest", smooth=True)                          # also rounds sharp turns in color
wada.optimize("cividis", linear=True)                          # lightness climbs in a straight line
```

`optimize()` returns a new map that looks as much like the old one as the checks allow. Where lightness goes up and
down, it makes it run one way. It also spaces the colors more evenly, rounds sharp turns, and fades the middle of a
two-sided map, each only as far as needed. The hues keep their order: jet runs from pale blue through green, gold and
red to dark red. A map that passes comes back unchanged.

With `linear=True`, lightness climbs in a straight line from one end of the map to the other. The hues keep their places, so
that most maps look nearly the same as before. It works for maps that run one way. Where a straight line would break a check, or
would make the steps between the colors uneven, the map goes only part of the way.

![Sea temperature with gist_ncar, before and after a repair, in two kinds of color vision](../../examples/ocean_temperature.png)

*Sea surface temperature in matplotlib's `gist_ncar` and in `wada.optimize("gist_ncar")`. Before the repair, stripes cross the
sea, although the water warms gradually. Grey is land, or sea without data. The script is
[`examples/ocean.py`](../../examples/ocean.py), and the data comes from the
NOAA Global Drifter Program, [Laurindo et al. 2017](https://doi.org/10.1016/j.dsr.2017.04.009), CC BY 4.0,
[simplified](../../examples/data/README.md#ocean).*

- Of matplotlib's 70 continuous maps, 48 pass as they are. The other 22 all pass after a repair.
- The colors of a repaired rainbow are softer than before, because a screen can show most strong hues only at some
  lightnesses.
- `colorblind=False` leaves out the checks for color-blind readers. RdYlGn, RdGy, Spectral and Wistia then pass as they
  are.

## Cyclic maps and their legend

Use a cyclic map for angles, phases and the time of day. `legend()` draws a color wheel, on which each direction has its own
color, or a straight bar.

```python
im = ax.imshow(phase, **wada.heatmap(phase, period=2 * np.pi))
wada.legend(im, label="Phase")                                 # a wheel beside the plot
wada.legend(im, shape="bar", label="Phase")                    # straight, like a colorbar
wada.legend(im, zero="N", clockwise=True)                      # as on a compass or a clock
wada.legend(im, cax=ax.inset_axes([.68, .68, .3, .3]))         # inside the plot
```

![Wheels and bars for maps with one and two turns](../../analysis/legend/legend.png)

The labels are in parts of π, in degrees or in plain numbers, depending on the period. Create the figure with
`layout="constrained"`, so that the labels of the wheel do not touch the next plot.

`wada.optimize(my_map, "cyclic")` repairs a cyclic map around its full circle. Every hue stays in its place if that passes, or
close to it, and lightness rises and falls once, in a round wave.

### Phase and amplitude together

A wave has a phase and an amplitude at every place. One picture can show both: the color stands for the phase and the brightness for
the amplitude. This needs a map of one lightness, such as `ceedee`, so that dark always means a small amplitude.

```python
ring = plt.get_cmap("ceedee")
turn = phase / (2 * np.pi) % 1                                 # from 0 to 1, once around
ax.imshow(ring(turn)[..., :3] * amplitude[..., None])          # amplitude from 0 to 1
```

![A wave with two vortices, with its amplitude as brightness, in anemone and in ceedee](../../examples/phase_amplitude.webp)

*The same wave in both pictures. In the vortices, the amplitude is zero. In `anemone`, dark blue is a phase, so that it looks like
a small amplitude. In `ceedee`, only the two vortices are dark. Data: our own calculation.*

**`ceedee` is not for color-blind readers.** With red-green color blindness, two different phases have nearly the same color in any cyclic map of
one lightness. wada warns when you use it with `heatmap()`. For these readers, show the phase in `anemone` and the amplitude in a panel of its own.

The [recipe for velocities](recipes.md#direction-and-speed-in-one-picture) shows direction and speed in the same way, with a key.

## Maps with several turns

Some values repeat only after two turns. An example is the phase of an oscillation with a doubled period, which repeats
after 4π. wada has no map for such values, but it works with yours. Such a map runs from dark to pale and back in each turn.

```python
mine = ["#2d2b4d", "#2450a4", "#3a78e2", "#77a7f9", "#c6d6fd", "#a0a3d0", "#7775ad", "#554d7d", "#432532",    # first turn
        "#8a3922", "#c85529", "#f18864", "#fdc6bb", "#cf9494", "#a4676c", "#6e4650", "#2d2b4d"]               # second
two = wada.optimize(mine)                                      # two.turns is 2
im = ax.imshow(phase, **wada.heatmap(phase, period=4 * np.pi, cmap=two))
wada.legend(im)                                                # the wheel becomes a spiral
```

You can copy this list, which passes every check after the repair. `check()`, `optimize()` and `legend()` find the
number of turns from the waves of lightness. If they do not recognize yours, say it: `wada.optimize(mine, "cyclic",
turns=2)`. For color-blind readers, each turn has to stay on one side of the color circle: blue to violet for one, and
orange to rose for the other. With `colorblind=False` any hues work.

## Highlight a range of values

`insert()` gives one range of values the color of another map, or a single color.

```python
look = wada.heatmap(z, cmap="gray")
ax.imshow(z, **wada.insert(look, "orange", .5, .7))            # the range in data values
wada.insert("viridis", "hearth", .4, .6)                       # for a map alone: places on it from 0 to 1
```

![A grey map with highlights](../../analysis/insert/insert.png)

The highlight changes the hue and keeps the lightness, so lightness still follows the values and no false edges appear.
Very dark and very pale colors show little hue, so a highlight there stands out less, and a warning says so.
`steady=False` inserts the colors as they are, which shows more detail but draws edges around the range.

## Several maps, each for its own values

Give `join()` the value where each map begins, and `None` where the last one ends:

```python
look = wada.join({-450: ("alpenglow", 0, .75), 0: ("grove", 1, .2), 850: ("snowline", .3, 1), 2200: None})
image = ax.imshow(height, **look)
plt.colorbar(image, ticks=look["norm"].borders)
```

![Heights around Vancouver Island in one map, and in three maps for sea, lowland and mountains](../../examples/joined.webp)

*The coast around Vancouver Island. With one map (a), the shoreline is hard to find. With three (b), the sea, the lowland and the
mountains each have their own colors. Data: `topobathy.npz`, sample data that comes with matplotlib.*

- **A stretch of a map** is `(map, from, to)`, with places from 0 to 1. `("grove", 1, .2)` runs backward, from pale to dark. Most
  maps run from dark to pale, so turn some of them around, or the figure shows stripes. For a whole map, `"grove_r"` does the same.
- **Each part has its own scale.** Equal steps in the values are equal steps in color only within one part. Say so in the caption, and
  put ticks at the borders. `widths=[2, 1, 1]` gives the first part more of the colorbar.
- **Values beyond the ends** get the color of the end. Add `extend="both"` to the colorbar to show that there are some.
- **A warning names two values that look alike,** also for color-blind readers, when a color of one part comes back in another.
  Use another map for one of them, or a different stretch. Parts that are neighbors may flow into each other.

## Two maps in one figure

`join()` puts two finished maps into one, for two parts of a figure, such as the phase inside and outside a domain. It
warns when a color of one map can be taken for a color of the other.

```python
both = wada.join("dusk", "reducing_flame")
wada.check(both).worst["sides differ"]                         # the two places, and the margin: 1 is just enough
```

Two ordinary cyclic maps always clash, because each one already uses two opposite hues. Keep each map on one side of the
color circle: blue to violet for one, and orange to rose for the other. [This script](../../analysis/join_cyclic/pair.py) makes
such a pair.
