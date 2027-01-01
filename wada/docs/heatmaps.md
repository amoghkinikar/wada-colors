# Values as color: `heatmap()` and `sweep()`

- [A heatmap that suits the data](#a-heatmap-that-suits-the-data)
- [Extreme values, classes and missing data](#extreme-values-classes-and-missing-data)
- [Colors on a heatmap or beside it](#colors-on-a-heatmap-or-beside-it)
- [Named maps](#named-maps)
- [Choose a map by eye](#choose-a-map-by-eye)
- [Lines with an order: `sweep()`](#lines-with-an-order-sweep)

To make, check or repair a colormap itself, see [colormaps.md](colormaps.md).

## A heatmap that suits the data

`heatmap()` returns a colormap and its limits. Say what the data means, and it chooses the type of map.

```python
plt.imshow(z, **wada.heatmap(z))                               # how much
plt.imshow(z, **wada.heatmap(z, center=0))                     # above or below a reference
plt.imshow(phase, **wada.heatmap(phase, period=2 * np.pi))     # a cycle, whose ends meet
plt.imshow(height, **wada.heatmap(height, border=0))           # a real border, such as sea level
plt.imshow(rain, **wada.heatmap(rain, bins=[0, .1, 1, 5, 20, 50], extend="max"))   # classes
look = wada.heatmap([z1, z2, z3])                              # one scale for several panels
```

![Six heatmaps: an amount with the strong color on one range, a change, a phase, heights with a coast, rain in classes, and counts over decades](../../examples/heatmaps_kinds.webp)

*What `heatmap()` chooses for six kinds of data. In (a), `focus=(2.8, 3.3)` keeps the strong color for values
near 3 g, and it fades on both sides. (f) has the default map. The data is simulated. [`examples/heatmaps.py`](../../examples/heatmaps.py)
draws this figure and the ones for marks and for `sweep()` below.*

Values without a center, a cycle or a border get the map `lightning`, from near-black to pale lavender. `cmap="reef"` takes
another named map, and `heatmap(z, "Blue")` makes one from a color. All of these run from dark for low values to light for high
values, on every page. Where zero means that there is nothing, such as no rain, low values are often shown in the color of the
page. `cmap="lightning_r"` or `cmap=wada.colormap("sequential", "blue").reversed()` does this on a white page.

| Option | What it does |
|---|---|
| `"Blue", "Scarlet"` | sets the hues, with the low side first; one color for a one-way map |
| `center=0` | scales both sides equally, so equal strength means equal distance from the center |
| `log=True` | spaces the colors by ratio; it warns when this would show more, but does not switch by itself |
| `focus=(3, 5)` | keeps the strong color for values from 3 to 5; the others are nearly grey, and lightness still shows them |
| `cmap="lantern"` | uses this map, with limits and a missing color that suit the data |
| `optimize=True` | with `cmap=`, repairs the map first |
| `soft=True` | keeps the colors as strong as the ones that you gave, for a calmer figure |
| `background="#191919"` | suits the colors to a dark page |

## Extreme values, classes and missing data

- **Extreme values:** the scale leaves out the 2% most extreme values at each end if at least five values would lie beyond
  it. These values get the colors of the two ends, and the colorbar gets pointed ends. If they are what your figure is about, use
  `ignore=0`.
- **Your own limits:** `limits=(-70, 0)` sets the ends of the scale, and `limits=(0, None)` only the lower one.
- **Colors beyond the limits:** `extend="both"`, `"min"` or `"max"` gives the values beyond an end a quiet color that is not
  in the map, so that they do not look like values at the limit. `under="navy"` and `over="Ivory Buff"` set your own.
  Maps that start nearly black leave little room for another dark color; `kelp`, `azurite` and `fjord` leave more.
- **Classes:** `bins=[0, 1, 2, 5, 10]` gives one color to each class. It warns when two classes are too close to tell apart
  and says how many would work. With classes, `extend=` gives the next color of the map to
  the values outside them.
- **Missing values** get a quiet color that is not in the map. Choose your own with `missing="Scarlet"`, or use
  `missing="none"` to see through them.
- **Detail in one range:** compute the look from that range and draw all of the data:
  `plt.imshow(z, **wada.heatmap(z[z > 80]))`.

```python
look = wada.heatmap(height, cmap="kelp", limits=(-70, 0), extend="both")      # deeper water and land get their own colors
plt.colorbar(plt.imshow(height, **look))                                     # they are the pointed ends of the colorbar
```

![A reef without and with colors of their own beyond the limits](../../examples/beyond_limits.webp)

*Sea floor of the Great Barrier Reef near Lizard Island. In (a), the open sea has the color of a depth of 70 m, although it
is up to 2.8 km deep. In (b) and (c), the open sea and the land have colors that are not in the map. Data: GMRT
synthesis, [Ryan et al. 2009](https://doi.org/10.1029/2008GC002332), CC BY 4.0, [simplified](../../examples/data/README.md#reef-and-spiral-waves).*

## Colors on a heatmap or beside it

**Beside the map,** colors may repeat. Plan them as if the map were not there. If a bar or a line shows a value of the map,
the same color for the same value even helps.

**On top of the map,** a mark must stand out from the cells beneath it. `avoid=` makes sure of that wherever the mark
lies: it keeps colors out of a map, or a map away from colors. `suggest()`, `palette()`, `sweep()` and `heatmap()` all
take it. An outline around the mark also works, and leaves all colors free.

```python
look = wada.heatmap(z)
p = wada.palette({"center": 1, "edge": 1}, avoid=look["cmap"], use="lines", room=0)      # for marks on top of the map
other = wada.heatmap(z, avoid=["#d93a2f", "#1f3f8f"])          # a map whose hues are clear of these colors
wada.check(["#d93a2f"], "categorical", avoid=look["cmap"])     # does this mark stand out from every cell?
```

![A track on a heatmap: in a color of the map, in orange, and with a white outline](../../examples/heatmaps_marks.webp)

*A track in a color of the map gets lost where the cells look like it (a). A color from `avoid=` stands out everywhere (b), and so does any
color with an outline (c).*

How many colors are left depends on the map. With lines that must also be readable on white, `afmhot` leaves 5 separate
colors, `gray` 3 and `viridis` 2. Two-sided maps often leave only 1 or 2. When the colors in `avoid=` cover every hue, the
map is grey. A mark that is too close to some cells needs an outline.

For points that are colored by value on a white page, use `sweep()`, because the pale end of a heatmap disappears there.

## Named maps

`import wada` registers these maps with matplotlib, so `cmap="lantern"` works everywhere. The sequential maps run from
dark to pale. Add `_r` to reverse one.

Low values are on the left of each color bar. The [gallery](gallery.md) shows all of the maps on the same picture.

**The named maps are approximately perceptually uniform:** equal steps in the data look about equally large. We divided each
map into equal parts, once 32 and once 85, and measured them in CAM16-UCS, for typical color vision. In every named map, the
largest part is at most 1.5 times the average. It is 1.1 times for viridis and more than 2 times for jet.

**In the sequential maps, lightness also climbs in a straight line.** On a scale from 0 for black to 100 for white, no map is
more than 1 away from that line, except `moonrise`, which is up to 2 away. `wada.optimize(cmap, linear=True)` does the same for
[a map of your own](colormaps.md).

| Name | Color bar | Type | What it is |
|---|---|---|---|
| `lightning` | ![lightning](bars/lightning.png) | sequential | near-black to pale lavender in one purple hue; quiet, and good in grey print |
| `lantern` | ![lantern](bars/lantern.png) | sequential | black, bronze, white; a wide range of lightness |
| `daybreak` | ![daybreak](bars/daybreak.png) | sequential | navy, copper, pale grey |
| `moonrise` | ![moonrise](bars/moonrise.png) | sequential | indigo, mauve, silver; leaves the most colors for marks on the map |
| `canyon` | ![canyon](bars/canyon.png) | sequential | rust, ochre, ice blue |
| `snowline` | ![snowline](bars/snowline.png) | sequential | rust to white |
| `harvest` | ![harvest](bars/harvest.png) | sequential | dark olive, gold, pale straw; starts fairly light |
| `reef` | ![reef](bars/reef.png) | sequential | deep turquoise, pale green, golden sand, cream; light, from a photo of a beach |
| `kelp` | ![kelp](bars/kelp.png) | sequential | dark brown, golden green, soft teal, pale blue; from photos of kelp |
| `hearth` | ![hearth](bars/hearth.png) | sequential | soot, ember, gold, cream |
| `heather` | ![heather](bars/heather.png) | sequential | moss green, heather purple, pale lilac, white; light, with no dark end |
| `dusk` | ![dusk](bars/dusk.png) | sequential | slate blue, grey-brown, dusty pink, near-white; quiet |
| `estuary` | ![estuary](bars/estuary.png) | sequential | deep blue, teal, grey-mauve, pale pink |
| `lichen` | ![lichen](bars/lichen.png) | sequential | violet, terracotta, yellow-green, pale mint; light, from photos of lichen on rock |
| `grove` | ![grove](bars/grove.png) | sequential | forest green, leaf green, pale straw; light, from photos of trees |
| `meadow` | ![meadow](bars/meadow.png) | sequential | night violet, teal, green, peach, pale gold; the most hues |
| `pinkrose` | ![pinkrose](bars/pinkrose.png) | sequential | dark red, orange red, pink, near-white; the strongest colors |
| `passionfruit` | ![passionfruit](bars/passionfruit.png) | sequential | deep violet, mauve, peach, pale yellow; from photos of irises |
| `tulip` | ![tulip](bars/tulip.png) | sequential | plum, magenta, orange, pale gold; strong colors, from a photo of the flower |
| `oxidizing_flame` | ![oxidizing_flame](bars/oxidizing_flame.png) | sequential | soot, plum, violet, pale blue, near-white; a pair with the next |
| `reducing_flame` | ![reducing_flame](bars/reducing_flame.png) | sequential | near-black, ember red, orange, pale gold; like `hearth` with stronger colors |
| `aurora` | ![aurora](bars/aurora.png) | sequential | near-black, deep blue, sea green, pale mint |
| `azurite` | ![azurite](bars/azurite.png) | sequential | deep blue, teal, malachite green, pale mint; from a photo of the minerals |
| `alpenglow` | ![alpenglow](bars/alpenglow.png) | sequential | dark indigo, slate blue, lilac, pale pink |
| `fjord` | ![fjord](bars/fjord.png) | sequential | deep blue, glacier blue, white; light, with no dark end |
| `marigold` | ![marigold](bars/marigold.png) | sequential | brick red, orange, straw, near-white; light, with no dark end |
| `opal` | ![opal](bars/opal.png) | sequential | sea green, lavender, pale pink, white; the lightest, made from four of Wada's colors |
| `mammatus` | ![mammatus](bars/mammatus.png) | sequential | dark teal, steel blue, icy blue; nearly one hue, from a photo of storm clouds |
| `nacreous` | ![nacreous](bars/nacreous.png) | sequential | petrol blue, mauve, coral, pale gold; from a photo of clouds |
| `orbit` | ![orbit](bars/orbit.png) | sequential | dark red, violet, azure, icy white; from a photo of a sunset seen from space |
| `pearl` | ![pearl](bars/pearl.png) | sequential | slate, lilac, peach, cream; light, from a photo of clouds |
| `peony` | ![peony](bars/peony.png) | sequential | crimson, rose, pale pink; light, with no dark end |
| `sunset` | ![sunset](bars/sunset.png) | sequential | blue, pink, orange, bright yellow; light and strong |
| `foxglove` | ![foxglove](bars/foxglove.png) | sequential | brick red, rose, lilac, white; light |
| `winter_sky` | ![winter_sky](bars/winter_sky.png) | sequential | medium blue, pale blue, white; light and nearly one hue |
| `arcade` | ![arcade](bars/arcade.png) | sequential | near-black, indigo, mauve, gold |
| `lantana` | ![lantana](bars/lantana.png) | isoluminant | blue, violet, pink, orange, olive yellow; one lightness throughout |
| `lagoon` | ![lagoon](bars/lagoon.png) | isoluminant | violet, blue, teal, green, gold, orange; one lightness throughout |
| `jellyfish` | ![jellyfish](bars/jellyfish.png) | diverging | lavender and blue against gold, dark in the middle |
| `kingfisher` | ![kingfisher](bars/kingfisher.png) | diverging | turquoise against orange, cream in the middle; the ends are of medium lightness |
| `malmaison` | ![malmaison](bars/malmaison.png) | sequential | leaf green, beige, blush pink, ice blue; from a photo of a rose |
| `lavender` | ![lavender](bars/lavender.png) | sequential | olive green, warm grey, lavender; fairly light |
| `ammolite` | ![ammolite](bars/ammolite.png) | sequential | plum, coral, gold, green, aqua; many hues, for telling values apart |
| `verdigris` | ![verdigris](bars/verdigris.png) | sequential | copper brown, grey green, pale turquoise, like the patina on copper; light |
| `artichoke` | ![artichoke](bars/artichoke.png) | diverging | plum against olive green, cream in the middle; the partner of `kingfisher`, which looks nearly the same with red-green color blindness |
| `jellyfish_circle` | ![jellyfish_circle](bars/jellyfish_circle.png) | cyclic | the same two sides, dark in the middle; the ends meet in a pale mauve |
| `solstice` | ![solstice](bars/solstice.png) | cyclic | blue against orange, pale in the middle; the ends meet in near-black |
| `pinwheel` | ![pinwheel](bars/pinwheel.png) | cyclic | blue and magenta against green, cream in the middle; the ends meet in dark blue |
| `anemone` | ![anemone](bars/anemone.png) | cyclic | blue and aqua against coral and rose, cream in the middle; the ends meet in indigo |
| `ceedee` | ![ceedee](bars/ceedee.png) | cyclic | red, gold, green, blue, violet, and back to red, like the shimmer of a CD; one lightness throughout |

Every named map passes every check of its type. For `lantana`, `lagoon` and `ceedee` these leave out color blindness. The sequential maps show 5 to 7 steps that every reader can clearly tell
apart, which is about as many as viridis shows. Only `opal`, `winter_sky`, `reef`, `foxglove` and `verdigris` show 4. `moonrise`, `snowline` and `dusk`
are quiet, which suits shapes and texture.

`marigold`, `heather`, `fjord`, `grove`, `peony`, `pearl` and `lichen` are lighter than most: their darkest color is a clear
red, green, blue, brown or violet, about a third of the way from black to white. They suit a white page and black
labels. The price is a smaller range of lightness, so they show only 5 or 6 steps.

`foxglove`, `sunset`, `winter_sky` and `opal` are lighter still: they start at a medium red, blue or green, about halfway to white.
They suit broad shapes under black labels. They are a poor choice for small differences in value, or for printing in grey.

`lantana`, `lagoon` and the cyclic `ceedee` change only in hue. Use them where lightness already shows something else, such as the shading of a
surface, and not for an ordinary heatmap. They show fine detail only faintly, they look like one flat grey in a grey print, and
they are not for color-blind readers. [How to make one](colormaps.md#maps-that-change-only-in-hue).

```python
plt.imshow(z, cmap="lantern")
plt.imshow(z, **wada.heatmap(change, cmap="jellyfish", center=0))
wada.maps["lightning"].source                                 # where a map comes from
```

## Choose a map by eye

Which map looks best depends on the data, because most of the picture gets the colors of the most common values. So
compare the maps on your own data:

```python
wada.show(data=z)                                                    # up to eight named maps that suit the data
wada.show(["orbit", "sunset", "pearl", "tulip"], data=z)             # your data in each map, side by side
wada.show(["jellyfish", "RdBu"], data=z, center=0)                   # further arguments go to heatmap()
wada.show(wada.maps, data=z)                                         # all named maps; this figure is large
```

Without a list, `show()` looks at where most of the values lie:

| Data | Maps that it shows |
|---|---|
| mostly low values, a few high ones | maps with a quiet dark end and stronger colors above it, such as `reducing_flame` and `lantern` |
| mostly high values, a few low ones | maps with a quiet light end and stronger colors below it, such as `marigold` and `peony` |
| no rare end | eight varied maps, such as `sunset` and `orbit` |
| `center=0` or `period=360` | the two-sided or the cyclic maps |

This follows from small trials in which one person compared simulated pictures. Pictures with quiet common values and vivid
rare ones won most of the pairs, more clearly when the rare values were high. Take the maps as suggestions, and choose by eye.

Every map gets the limits that `heatmap(z, cmap=...)` would give it. The list also takes matplotlib's colormaps and your own.
Then use the one you like: `plt.imshow(z, **wada.heatmap(z, cmap="pearl"))`.

## Lines with an order: `sweep()`

For temperature, field, time or position, `sweep()` computes the color from the value. No shade is too pale to read.

```python
shade = wada.sweep(temperatures, "Scarlet")                    # or a group of colors, or none
for T in temperatures:
    ax.plot(bias, curves[T], color=shade(T), label=f"{T} K")
plt.colorbar(shade.bar, ax=ax, label="Temperature (K)")

wada.sweep([-2, -1, 0, 1, 2], center=0)                        # signed values: grey at 0, and a hue for each side
wada.sweep([1, 10, 100], log=True)                             # equal ratios get equal steps
wada.sweep([1, 2, 3], avoid="afmhot")                          # also for markers on that heatmap
```

![Five curves in colors from viridis and in shades of red, and five curves for signed values](../../examples/heatmaps_sweep.webp)

*Colors taken from viridis: the yellow line is hard to see on white (a). With `sweep()`, every line can be read, and the order is clear (b).
For signed values, zero is grey and each side has its own hue (c).*

About five shades can be told apart. With more, the order is still visible, but readers need the colorbar or labels to
identify a single line. A warning says so.
