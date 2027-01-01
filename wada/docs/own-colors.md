# Colors you already have: `check()`, `optimize()`, `match()` and `tint()`

- [Check a set of colors](#check-a-set-of-colors)
- [Repair a set of colors](#repair-a-set-of-colors)
- [Replace colors with the closest of Wada's](#replace-colors-with-the-closest-of-wadas)
- [Check a finished figure](#check-a-finished-figure)
- [Repair a finished figure](#repair-a-finished-figure)
- [See a figure as color-blind readers do](#see-a-figure-as-color-blind-readers-do)
- [Paler states, bands and text](#paler-states-bands-and-text)

Colors may be fixed by a brand, by custom or by a colleague. wada checks them, and makes small changes to the ones
that fail. For a colormap, see [colormaps.md](colormaps.md).

## Check a set of colors

```python
parties = {"Labour": "#d93a2f", "National": "#1f3f8f", "Lib Dems": "#f2c200", "Greens": "#2e9d4f"}
print(wada.check(parties, use="lines"))
```
```
pass  apart: Lib Dems and Greens, 2.89
FAIL  apart for color-blind readers: Labour and Greens, 0.91
pass  readable as lines on the page: Lib Dems, 1.7:1, needs 1.5:1
lightness: Labour 52, National 30, Lib Dems 81, Greens 55
page: #ffffff
```

- **The margin** at the end of a line is what was measured divided by the limit. 1 is just enough, and 2 is twice the limit.
- `.worst` has the worst case of each rule, with the margin always last: `(a, b, margin)` for a pair, `(color, margin)` for
  one color. `.failures` has every failure, for a set or a figure.
- **What counts as a set:** `{name: color}`, one of Wada's combinations, a palette, a matplotlib list such as `"tab10"`, or
  a list with `type="categorical"`. A plain list of colors is read as a colormap.
- `use=` says what the colors are for, and can differ by name. [palettes.md](palettes.md#say-what-each-color-is-for) lists
  the words. Without it, `check()` does not test the colors against the page.
- `avoid=map` checks that marks stand out from every cell of a heatmap. `contrast=3` applies the contrast of WCAG, and
  `grey=True` checks the colors for black-and-white print.
- `background=["white", "#191919"]` checks several pages, and the result is `{page: report}`.

## Repair a set of colors

```python
fixed = wada.optimize(parties, use="lines", background=["white", "#191919"])
fixed["#191919"]                         # {"Labour": "#d22315", "National": "#264898", "Lib Dems": "#f2c200", ...}
fixed["#191919"].changes                 # ["National: #1f3f8f -> #264898 (lighter by 3 L*)", ...]
```

`optimize()` changes lightness first, turns a hue by at most 20°, and gives up color strength last. A set that passes stays
as it is, and in other sets the colors without a problem usually stay too. With several pages, each color keeps one hue for
all of them.

**See-through colors** work in `check()` and `optimize()`. Write the alpha into the color, as `"#c8502d80"` or
`("#c8502d", 0.5)`. Each color is judged as it looks on the page, and it keeps its alpha:

```python
faint = {"North": ("#c8502d", 0.5), "South": ("#2a5fa5", 0.5), "West": ("#6d8b2c", 0.5)}
wada.optimize(faint, use="areas")        # {"North": "#b63f2680", "South": "#2a5fa580", "West": "#7f9d0080"}
```

If no color can pass at that alpha, a warning says which alpha would be enough. These two functions do not know which of
the colors overlap. For the colors that appear where fills overlap, use `check(fig)`.

A pair at the limit is only just apart. So the colors that have to change move a little further than they must. In known
palettes, the closest pair then ends at about 1.5 times the limit.

![Four lines in the given colors, after optimize() and after match(), in normal vision and with color blindness](../../examples/own_colors_repair.webp)

*The four party colors as lines. With green blindness, the red and the green line look alike (d). After `optimize()`, one is darker and
the other lighter (b, e). [`match()`](#replace-colors-with-the-closest-of-wadas) takes the closest of Wada's colors instead (c, f). The data in
all figures of this page is simulated, and [`examples/own_colors.py`](../../examples/own_colors.py) draws them.*

| Option | What it does |
|---|---|
| `keep=["Labour"]` | keeps a color exactly |
| `fewest=True` | changes as few colors as possible; each of those moves further |
| `families=[["Up", "Up, faded"], ["Down", "Down, faded"]]` | keeps related colors related: hues turn together, and the darker color stays darker |
| `hue=60` | allows larger changes of hue |
| `contrast=[3, 4.5]` | sets the contrast for each page |

```python
wada.optimize("tab10", use="areas", fewest=True).changes            # 4 of its 10 colors instead of 9
```

`.moved` says how far each color moved, and `.broken` lists the rules that still fail. When no change within the limits
passes, `optimize()` returns the closest set and warns.

**Look at `.moved` before you use the result.** A change of 0.14 is easy to see, and after a change of 0.5 a color is hard to
recognize. For example, a yellow line becomes brown if it needs `contrast=3` on white. If that is too much, lower the
contrast, or keep the yellow and give the lines labels and markers.

Give text its own `use`. In a call that treats all colors as text, the data colors become as dark as text has to be.

## Replace colors with the closest of Wada's

```python
ours = {"Ours": "#004dff", "Theirs": "#ff8c00", "Others": "#a3a3a3"}
p = wada.match(ours, use="lines")        # {"Ours": "#006eb8", "Theirs": "#f99d1b", "Others": "#a7a7a3"}
p.names                                  # {"Ours": "Blue", "Theirs": "Yellow Orange", "Others": "Neutral Gray"}
p.moved                                  # {"Ours": 0.304, "Theirs": 0.086, "Others": 0.018}
```

`match()` replaces each of your colors with one of Wada's 159 colors. It chooses them together, so that the set passes the
rules of `check()` and your colors change as little as possible. Equal colors stay equal.

Wada's colors were printed, so the strongest colors of a screen have no close match. `.moved` says how far each color is from
yours: 0.14 is clearly another color, and pure magenta is 0.44 away from the closest one. If that is too far, use
`optimize()`, which makes colors of its own.

`match()` can also take the colors from the combinations that Wada published:

```python
one = wada.match(ours, combinations=True)
one.combinations                         # {191: ("Light Brown Drab", "Yellow Ocher", "Blue")}
sets = wada.match(ours, combinations=2, count="all")    # every set that is nearly as close, the closest first
wada.show(sets)                                         # draws your colors and all sets side by side, with numbers
liked = sets[2]                                         # keep the one that you like
```

These colors are further from yours, because Wada chose them for each other and not for you. The order of the sets depends
on two things: how much each color changes, and how well the differences between your colors are kept. The first set is not
always the one that you like best, so look at the others too.

| Option | What it does |
|---|---|
| `combinations=True` | uses all colors of one combination, or of the fewest that have enough colors; with 2 or 3, up to so many combinations may be put together |
| `spare=True` | allows combinations with colors that you do not need, so that the others come closer; `.spare` has the colors that are left over |
| `count="all"` | returns a list of the sets that are nearly as close: on average, their colors are at most 0.1 further from yours than those of the closest set. Each one looks different from the others, and there are at most 24 |
| `count=8` | returns a list of the eight closest sets, also if some of them look almost the same |
| `keep=["Others"]` | leaves a color exactly as it is, and the other colors stay apart from it |

The other options work as in `check()`. If no set passes, `match()` returns the closest one and warns, and `.broken` lists
the rules that fail. The search through three combinations takes a few seconds, and in rare cases up to a minute.
`wada.find(include=p.names["Ours"])` finds every combination with one of the colors.

## Check a finished figure

`check(fig)` reads every color that is drawn and judges it as what it draws.

```python
report = wada.check(fig)
all(report.values())                     # True when everything passes
report.colors                            # the colors that were read
```

- Text and thin lines need contrast with the page, and fills have to be visible on it. A line without a label that was
  made with `axhline()` or `axvline()` counts as a guide.
- Colors must be apart where they meet: in one plot or in one legend. The band around a line belongs to the line, and
  lines that a colorbar explains are not compared.
- A label on a bar is compared with the bar. A label around a plot is compared with what is behind it.
- A mark on a heatmap is judged by the cells beneath it, and at most a fifth of it may look like them. An outline
  counts, and so does a halo: `matplotlib.patheffects.withStroke()`.
- Plots inside plots, colormaps, contours and overlapping see-through fills are included. The mix of two such fills is
  compared with the other colors of that plot, and with those of a legend that names both fills. A fill with a solid outline in its own
  color is left out, because readers can follow the outline.
- Text on the cells of a heatmap is not checked. Use `text_color()` for it.
- `names=p` uses the names of a palette in the report, and `touching=p` applies the rule for many groups. `preview()` takes
  both as well.
- Plots on pages of different colors give `{page: report}`.

## Repair a finished figure

```python
done = wada.optimize(old_fig)            # keep=, families=, fewest=, hue= and contrast= work here too
done.changes, done.broken, done.check
```

The figure itself changes, so save it first if you want both versions. `optimize(fig)` adjusts all colors together and
puts them back into lines, markers, fills, bands, contours, texts and the legend. A color becomes one new color wherever
it is drawn, and a band follows its line. Colormaps that fail are repaired. A white mark that would then be lost on its
map becomes black, and a black one white. A number that is hard to read on its bar gets a color that is easy to read.

![A map in jet, three lines and three bars with black numbers](../../examples/own_colors_before.webp)

![The same figure after the repair](../../examples/own_colors_after.webp)

*A figure before and after `optimize(fig)`. The repaired map gets steadily darker toward high values. The green is lighter and the red darker,
in the lines and in the bars. Two of the numbers have become white.*

Transparency never changes. If a color is so see-through that a small change cannot help, it stays as it is, and
`.broken` says what fails: draw it with a higher `alpha`. Shaded 3D surfaces and pictures in full color stay as they are
too.

## See a figure as color-blind readers do

```python
wada.preview(fig).savefig("check.png")
```

![Three lines as made, with green blindness and in grey, with a red title over the view that fails](../../examples/own_colors_preview.webp)

*The result of `preview(fig, views=("normal", "deutan", "grey"))`. The red title names the two lines that look alike.*

The picture shows the figure five times: as it was made, for three kinds of color blindness at full strength, and in grey.
A view in which two colors look alike has its title in red, and the failures are listed below the views.
`wada.preview("figure.png")` shows the views of an image file, without the checks. For fewer and larger views, use
`preview(fig, views=("grey", "deutan"), width=10)`.

## Paler states, bands and text

```python
pale = wada.tint(parties)                               # paler states that stand apart from the parties and each other
band50, band95 = wada.tint("Scarlet", levels=2)         # two nested bands, and the palest is last
half = wada.tint("Scarlet", .5)                         # your own share: 0 is the color, and 1 is the page
wada.text_color("#1f3f8f")                              # "#ffffff": black or white, whichever is easier to read
wada.text_color("#f2c200", dark="#1a1c20")              # your ink where it can be read
wada.lightness(["Scarlet", "#1f3f8f"])                  # L* from 0 to 100: what is left in black-and-white print
```

![A line with two bands, bars with a strong and a pale part, and bars with numbers in black or white](../../examples/own_colors_tint.webp)

*Two nested bands around a line (a), a paler state of each color (b), and numbers in black or white, whichever is easier to read (c).*

`tint()` chooses how pale the result is, so that it stands apart from its own color, the other tints, the page and
everything in `among=`. If the figure also has a pale grey that fills areas, plan that grey first and pass the plan as
`among=p`. On a dark page the tints become darker: `wada.tint(colors, background="#191919")`.
