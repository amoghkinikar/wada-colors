# Colors for named things: `palette()` and `suggest()`

- [Plan all colors in one call](#plan-all-colors-in-one-call)
- [Say how the colors relate](#say-how-the-colors-relate)
- [Say what each color is for](#say-what-each-color-is-for)
- [Keep the colors in a file](#keep-the-colors-in-a-file)
- [Greys for context](#greys-for-context)
- [Light and dark pages](#light-and-dark-pages)
- [Many groups](#many-groups)
- [See several plans: `suggest()`](#see-several-plans-suggest)
- [Colors from a photo](#colors-from-a-photo)
- [Choose hues in words](#choose-hues-in-words)
- [Where the colors come from](#where-the-colors-come-from)
- [Neither too dark nor too pale](#neither-too-dark-nor-too-pale)
- [How a set feels](#how-a-set-feels)
- [Black-and-white print and WCAG](#black-and-white-print-and-wcag)

## Plan all colors in one call

`palette()` takes a name for each thing that needs a color and finds colors that work together.

```python
p = wada.palette({"STS": ["center", "edge"], "ESR": 3, "Reference": "Black", "Others": "quiet"}, use="areas", room=0)
p["center"], p["STS"], p["ESR", 0]       # a hex code, a tuple of two, and the first of three
p.colors                                 # {name: hex code} for all of them, in the order of the call
```

| You write | You get |
|---|---|
| `1` | one color that is unlike all others |
| `3` | three shades that belong together |
| `["center", "edge"]` | the same, with a name for each member |
| `("shades", ["low", "high"])` | one hue from dark to light |
| `"Black"` or `"#1f3f8f"` | exactly this color |
| `["#1c4286", "#9a72aa"]` | exactly these colors |
| `("shades", 3, "Scarlet")` | three shades that start from a color |
| `"quiet"` or `("quiet", 2)` | greys that recede, for context |

- **Name everything in the first call,** also the ink, the greys and any accent. Without a file, a later change to the call
  can change every color.
- `room` is the number of families to keep space for, and the default is 1. Use `room=0` when no more names will come.
- Colors go to names by their place in the list. `order="dark to light"` gives the darkest colors to the first names, and
  `start={"STS": "Scarlet"}` starts a family from your color. In a new family the first member stands out most from the page.
- For a script that keeps its colors in variables, one line is enough, because the colors come back in the order of the call:
  `ours, theirs, ink = wada.palette({"Ours": 1, "Theirs": 1, "Ink": "Black"}, use="lines", room=0).colors.values()`.
- `p.paint(ax)` colors what is plotted by its labels, so a color and its label cannot disagree. A label that is not in the
  palette gives an error, and then nothing is changed.
- Most calls take less than a second, and a plan for 30 groups takes several. When nothing fits, the error says what would.

## Say how the colors relate

Colors that are chosen by relationship explain the figure by themselves. Write down how the things relate, then ask for it.

| Relationship | For example | Ask for it with |
|---|---|---|
| They belong together | drivers and passengers | one family: `2`, or `["driver", "passenger"]` |
| They are opposites | gain and loss | two families and `between={("Gain", "Loss"): "complementary"}` |
| They are different, but not opposite | a third theme | `between={("Gain", "Theme"): "different hue"}` |
| One thing has levels or states | low, medium, high | `("shades", 3)` |
| It is context | not recorded, others | `"quiet"`, with all context greys in one family |
| The color is fixed | party colors | your own color, `"#d93a2f"` |
| Only the hue is fixed | flooding is blue | `colors={"Flooded": "blue"}` |

The relationships by hue are `"unrelated"` (the default), `"complementary"` (at least 120° apart), `"neighboring"`,
`"different hue"`, `"same hue"`, `"evenly spaced"` and `"any"`. The words `"lighter"`, `"darker"`, `"stronger"`,
`"quieter"` and `"same lightness"` compare the first family with the second. They can be combined, as in
`("same hue", "lighter")`. `"rest"` stands for every pair that you do not name.

```python
p = wada.palette({"Gain": 2, "Loss": 2, "Others": "quiet"}, between={("Gain", "Loss"): "complementary"},
                 colors={"Gain": "blue"}, use="areas", room=0)
```

![Bars in four color plans: two families, opposites with a grey, three levels of orange, and blue, green and yellow for water, forest and sand](../../examples/palettes_relations.webp)

*Four relationships. Two families of two members (a). Two opposite hues, with a quiet grey for context (b). Three levels of one thing, from dark
to light (c). Three hues that are fixed by custom (d). The data in all figures of this page is simulated, and
[`examples/palettes.py`](../../examples/palettes.py) draws them.*

## Say what each color is for

`use=` is one word for all colors, or one for each name: `use={"Held": "areas", "Ink": "text", "rest": "lines"}`.

| `use` | For | What it needs on the page |
|---|---|---|
| `"areas"` | bars, maps, bands, large dots | to stand out from the page; pale fills pass |
| `"lines"` | thin lines | a contrast of 2:1 on a light page and 3:1 on a dark one |
| `"points"` | small markers, scatter plots | the same contrast as lines |
| `"text"` | labels and numbers | a contrast of 4.5:1 |
| `"guides"` | axes, gridlines, borders | to be visible |
| `"any"` | colors without a page | nothing |

`palette()` and `suggest()` aim for this, and keep lines further apart than fills. `check()` and `optimize()` ask less
of colors that you already have, such as 1.5:1 for a line on a light page: see [methods.md](methods.md#the-limits).

### Known palettes: `style=`

Many readers already know the palettes of their programs. `style=` takes the colors from one of five:

| `style` | Colors | Changed | Source |
|---|---|---|---|
| `"observable"`, the default for fills | 10 | teal, purple and grey | [Observable 10](https://observablehq.com/blog/crafting-data-colors) |
| `"tab10"` | 10 | orange, red, purple and cyan | [matplotlib's default colors](https://matplotlib.org/stable/users/prev_whats_new/dflt_style_changes.html), from Tableau |
| `"okabe-ito"` | 8 | none | [Okabe and Ito](https://jfly.uni-koeln.de/color/) |
| `"tol"` | 7 | none | the bright scheme of [Paul Tol](https://sronpersonalpages.nl/~pault/) |
| `"petroff"` | 10 | none | the ten colors of [Petroff (2021)](https://arxiv.org/abs/2107.02270) |

```python
p = wada.palette(["Quartz", "Feldspar", "Garnet"], use="areas", room=0)                       # blue, yellow and teal
q = wada.palette(["Quartz", "Feldspar", "Garnet"], use="areas", room=0, style="tab10")        # blue, orange and green
r = wada.palette(["Quartz", "Feldspar", "Garnet"], use="areas", room=0, style="wada")         # calculated from Wada's colors
```

![Bars in the five palettes of style=, with dots above the colors that were changed](../../examples/palettes_styles.webp)

*The five palettes. A dot marks a color that differs from the published one.*

As they were published, Observable 10 and tab10 have colors that look alike to readers with red-green color blindness. Those colors were changed
as little as the checks allow. All five palettes now pass `check()` as fills.

- **Fills** start from `"observable"` when each name gets one color on a light page. Wada's colors are calculated instead when you ask for
  a hue, a relationship, shades, a dark page, `avoid=`, `touching=`, `feel=` or `grey=True`, and for more names than fit.
- **Lines and points** take a known palette only when you name one. The yellow of `"okabe-ito"` is too pale for them and is left out.
- **A hue word** picks from the palette: `style="tab10", colors={"Garnet": "red"}`.
- **`style=` gives one color to each name.** It does not go with shades, `between=`, `feel=` or `grey=True`, and an error then says so.
- **A file** keeps its style for names that you add later.
- **For another palette,** such as Set2, `wada.optimize("Set2", use="areas")` returns a version that passes.

### Sets for lines and points

For lines and points on a light page, `palette()` starts from sets that one person chose by eye, on figures, from Wada's colors.
Every color in them has another everyday name, so that you can write "the red line". The first set is blue, red, yellow, green and grey.

```python
p = wada.palette(["Up", "Down", "Strange"], use="lines", room=0)               # blue, red and yellow
q = wada.palette(["Up", "Down", "Strange"], use="lines", room=0, seed=1)       # the next set: blue, orange and teal
```

![Five sets of colors, each on five lines and on five groups of points](../../examples/palettes_sets.webp)

*The sets for five names, from `seed=0` to `seed=4`: for lines (a to e), and for points (f to j).*

- `seed=1` to `seed=4` give the other sets. The first two are the same for lines and points. The other three for points have a very
  dark color, which the same person preferred in scatter plots.
- With more than five names, more colors with a name of their own are added.
- A color or a hue that you fix is taken into account. A dark page, `grey=True`, `avoid=`, `between=`, `touching=`, `feel=`
  and shades need more than these sets offer. The colors are then calculated from Wada's, and so they are when no set fits.
- These sets meet the limits of `check()`. The yellows and pinks in them have less than 2:1 with a white page. Use `contrast=2` to
  leave them out.

Text is compared only with other text, and guides with nothing, because their shape tells them apart from the data. An
ink that also draws a line or a marker is not only text. Without `use=`, `palette()` and `suggest()` take new colors for
fills, and `check()` and `optimize()` do not test the colors against the page.

## Keep the colors in a file

A file keeps the same colors across figures and scripts. A color in the file never changes, and coauthors can read the
file without Python.

```python
p = wada.palette({"Rabi": 1, "Ramsey": 1, "Reference": "Black"}, "paper.json", use="lines", room=1)
p = wada.palette("paper.json")                          # in other scripts: only read it
p = wada.palette({"Echo": 1}, "paper.json")             # later: add a name
p.rename({"Echo": "Hahn echo"})                         # the same color under a new name, also in the file
```

The file lists names in the order in which they were added. A call with names returns them, and the members of a family, in
its own order.

`replace=["Pair"]` plans one entry again and keeps the others. Colors that are kept free for later families are in
`p.reserved`. To keep a set that you already have, give its colors and a file: `wada.palette({"Drivers": "#72523f"}, "colors.json")`.

## Greys for context

`"quiet"` gives a grey that is as close to the page as the checks allow. It stands apart from every other color, and
every other color stands out from the page more. On white it is pale and suits fills. With `use={"Others": "lines"}`
it is just dark enough for a thin line, such as a coastline.

![The same scatter plot twice: the other points in yellow, and in grey](../../examples/palettes_greys.webp)

*The points that are only context compete with the two groups when they have a color of their own (a). In a quiet grey they recede (b).*

`("greys", 1)` is not the same: that grey may be nearly black. For gridlines and borders alone, use
`use={"Grid": "guides"}`, which uses up none of the colors that the data needs.

## Light and dark pages

Give both pages. Each name keeps its hue, and the ink changes from dark to pale.

```python
p = wada.palette({"UK": 1, "US": 1, "Ink": "Black", "Grid": "quiet"}, "site.json", background=["white", "#191919"],
                 use={"Ink": "text", "Grid": "guides", "rest": "lines"})
dark = p.on("#191919")                                  # the same names: p["UK"] and dark["UK"]
css = "\n".join(f"--{name.lower()}: {color};" for name, color in dark.colors.items())
```

![Five labelled lines on a white and on a dark page](../../examples/palettes_pages.webp)

*One plan for two pages. The purple line is clearly lighter on the dark page, and blue, green and red change a little. The names and gridlines
change as well.*

Check each page by itself: `wada.check(p.on(page), background=page, use=use)`.

## Many groups

The [known palettes](#known-palettes-style) have up to 10 colors for fills on white. With Wada's own colors and unrelated hues, at most 7 fit. For lines and points, the
[chosen sets](#sets-for-lines-and-points) can be extended to 10 colors with different names, but lines that cross are easier to follow
with labels from about 6 on. On a dark page 7 fills or lines fit. There are three ways to get more:

| Way | What fits on white | What it costs |
|---|---|---|
| `between="any"` | 19 fills or 13 lines | hues may be related |
| `between="any", colors="any"` | 30 fills or 18 lines | the colors are no longer in Wada's style |
| `touching=wada.touching(x, y, labels)` | 28 and more | only groups that touch are easy to tell apart, so write the names on the plot |

On a dark page, `between="any"` gives 20 fills or 11 lines.

![Ten bars, twelve bars, and twenty numbered clusters of points, each in colors of its own](../../examples/palettes_many.webp)

*Ten fills in the default palette (a). Twelve fills whose hues may be related (b). Twenty clusters, of which only neighbors have to be easy to
tell apart, so each one has its number (c).*

`touching=` also takes pairs that you know, such as `[("T cells", "NK cells")]`. Groups that do not touch may come closer, to half
the usual distance. For dots up to size 100, use `use="lines", colors="any"`. Check the figure with the same information:
`wada.check(fig, touching=p)` and `wada.preview(fig, touching=p)`.

## See several plans: `suggest()`

`suggest()` returns a list of sets, best first. Give it names, as for `palette()`, or only numbers.

```python
sets = wada.suggest({"Gain": 2, "Loss": 2, "Others": "quiet"}, between={("Gain", "Loss"): "complementary"},
                    background="white")
wada.show(sets)                                                    # draws all of them side by side, with their numbers
p = wada.palette(sets[0].subsets, background="white", room=0)      # keep the set that you like
wada.suggest(4)[0].colors                                          # four separate colors
wada.suggest([2, 2, 1], between={(0, 1): "neighboring", (0, 2): "complementary"})     # families counted from 0
wada.suggest([["Scarlet", "Carmine"], 2], between="complementary")                    # your group, and two opposite
wada.suggest([("shades", 3, "#1f3f8f")], colors="near", background="white")           # your blue, and shades for it
```

- `.colors` has the whole set, and `.subsets` the same colors in families or under their names.
- A plain number `4` means four separate colors, and `[4]` means one family of four. In `palette()` a plain number prefers
  shades of one hue.
- `suggest()` assumes no page unless you give `background=`. `palette()` assumes a white one.
- Every set differs from the others in at least half of its new colors, so a difficult request may give only a few sets.
- When the page asks for contrast, more sets may follow with less of it: 1.5:1 instead of 2:1, for example. They say so in
  `.loosened`, which is `None` for sets that meet the request in full. No other rule is loosened.
- The order is partly one person's taste, measured in blind rankings: light and dark together, a dark color, no green or
  teal, and hues that are close together. Green and teal come first when you ask for them.

## Colors from a photo

`palette_from_photo()` takes the colors for your groups from a photo.

```python
wada.palette_from_photo("beach.jpg")                                    # six hex codes
p = wada.palette_from_photo("beach.jpg", ["Sand", "Clay", "Silt"])      # p["Sand"]
sets = wada.palette_from_photo("beach.jpg", 5, count=4)                 # different sets from the same photo
wada.show(sets)                                                         # sets[2] is the one with the number 2
wada.palette_from_photo("beach.jpg", 5, colors="wada")                  # Wada's colors that are closest to the photo
wada.palette_from_photo("beach.jpg", None)                              # every color that was found, without a choice
```

The function works in steps:

1. It finds up to 30 colors: first the common ones, however dull, and then small accents with other hues, such as a few red
   flowers in a meadow. `palette_from_photo("beach.jpg", None)` returns all of them.
2. It chooses the colors that show most of the photo and as many of its hues as possible.
3. It moves them apart with `optimize()` where they are too close, so a color can differ a little from the photo.
4. With `colors="wada"`, it replaces them with the closest of Wada's colors, as `match()` does.

The colors can be told apart as fills on a white page, also with red-green color blindness. For lines and points, say
`use="lines"` or `use="points"`, and give a dark page with `background=`.

- **If a color is missing,** ask for more colors or for several sets with `count=4`. Or use a part of the photo with
  `crop=(left, top, right, bottom)`, from 0 to 1.
- **A photo with few colors,** such as snow or marble, may give fewer colors than you ask for. You get a warning, or an error if you
  gave names.
- **To add a grey, black or another color,** pass the colors on to `palette()`, which keeps them exactly:
  `wada.palette({**p, "Others": "quiet"}, use="areas")`.
- **For a colormap,** use [`from_photo()`](colormaps.md#a-map-from-a-photo).

## Choose hues in words

`colors=` takes words, for all colors or by name: `colors={"Loss": "brown or yellow", "rest": "wada"}`.

- **Hues:** red, orange, yellow, green, teal (or cyan), blue, purple, pink, brown, olive, warm, cool, grey.
- **Descriptors,** before a hue or alone: light, pale, dark, deep, bright, muted, pastel, neon, dusty. For example
  `"pale blue"` or `"dark red or deep purple"`.
- **Color words:** the 77 words that people use most in the xkcd color survey, such as `"navy"`, `"khaki"`, `"mint"` and
  `"burgundy"`. `wada.colors.words` lists them. The ISCC-NBS names also work, such as `"vivid purplish blue"`.
- **Kinds of set:** `"earthy"` and `"jewel"`.

![Rows of colors for six words, and rows of four colors for six feelings](../../examples/palettes_words.webp)

*Some of Wada's colors for six words, from dark to light; there are only two pale blues (a). The first set of `suggest(4, feel=...)` for six
[feelings](#how-a-set-feels) (b).*

A color can have several names, as in speech: a muted dark red is also a brown. Wada has only a few colors of each kind. Write
`"near teal"` to add new colors that are close to his, or `"any teal"` for every teal that a screen can show.

```python
wada.colors(hue="pale blue")                            # {name: hex code} of Wada's pale blues
wada.colors(near="#1f3f8f", n=3)                        # his three colors that are closest to yours
sets = wada.suggest([("shades", 3), 1], colors={0: "any teal", "rest": "wada"}, background="white", use="lines")
```

## Where the colors come from

`colors="wada"` is the default and takes Wada's 159 colors. `"near"` adds new colors that are close to his. `"any"` takes
every color that a screen can show. It finds the most sets, but some of them are garish, so look at them. This many
different sets were found, all of them safe for color-blind readers:

| Request | `"wada"` | `"near"` | `"any"` |
|---|---|---|---|
| 3 lines on white | 45 | 53 | 134 |
| 4 lines on white | 74 | 93 | 247 |
| 5 lines on white | 12 | 20 | 67 |
| 6 lines on `#191919` | 9 | 21 | 103 |
| 6 fills on white | 30 | 50 | 184 |
| 7 fills on white | 2 | 5 | 51 |
| 8 fills on white | 0 | 0 | 10 |
| 3 shades and 1 line on white | 29 | 52 | 257 |

To keep one color of your own exactly and make shades for it, start the family from that color:
`("shades", 3, "#1f3f8f")` with `colors={"Pair": "near"}`. Here `"near"` means close to Wada's colors, not close to yours.

## Neither too dark nor too pale

On a light page the darkest color is often nearly black. `avoid="Black"` keeps only colors that can be told from black, and
`avoid=["Black", "#2b2b2b"]` does the same for small markers. `contrast=1.5` with `use="areas"` leaves out creams and the
palest tints. `contrast=2` leaves out every pale color, but the sets then look heavy.

## How a set feels

`feel=` asks that every color leans one way: warm or cool, heavy or light, active or passive, hard or soft. Join several
with "and".

```python
wada.suggest(4, feel="light and soft")
wada.feel(["#bb7125", "#f37420", "#eeb480"])            # measures any set
```

The measures come from the models of Ou, Luo and colleagues (2004). Warm and cool are measured from grey, so browns are
warm. Four unrelated hues go all around the color circle, so a warm or cool set may have related hues.

## Black-and-white print and WCAG

- `grey=True` also keeps the colors apart by lightness alone. Use it only for a figure that will be printed without color:
  it rules out three to four times as many pairs, and the colors become weaker.
- `contrast=3` applies the 3:1 that WCAG 2.1 requires of lines and fills. `contrast=4.5` suits a projector in a bright room.
  It can differ by name, as `use=` does.

![Three bars in color and as they look in black-and-white print, without and with grey=True](../../examples/palettes_grey_print.webp)

*Without `grey=True`, two colors that are easy to tell apart (a) can become the same grey in print (b). With it, all three stay different (c, d),
but the colors have less freedom.*
