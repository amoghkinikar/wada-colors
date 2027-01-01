# Wada's combinations, the months and the picks

- [Find a combination](#find-a-combination)
- [What a combination can do: roles](#what-a-combination-can-do-roles)
- [How its colors relate: kinds](#how-its-colors-relate-kinds)

Three pages show every set with its number:

- [Wada's 348 combinations](combinations.md)
- [the combinations for the months](months.md)
- [picks](picks.md), which are not Wada's

Sanzo Wada (1883–1967) was a Japanese artist who published books of color combinations. wada has 159 of his named colors,
348 numbered combinations and 72 combinations for the months. The library builds the colormaps and the
sets from `suggest()`, `palette()` and `distinct()`. `palette()` can also start from [known palettes](palettes.md#known-palettes-style).

![Rows of colors: a combination of each kind, one combination for each month, and eight picks](../../examples/wada_sets.webp)

*One combination of each [kind](#how-its-colors-relate-kinds) (a), the first combination of each [month](months.md), with the areas that Wada
gave its colors (b), and eight of the [picks](picks.md) (c). [`examples/wada_sets.py`](../../examples/wada_sets.py) draws the
figure.*

## Find a combination

```python
wada.find("categorical", n=4, background="white")              # sets for lines and markers
wada.find("diverging", include="Carmine")                      # maps for data with a meaningful zero
wada.get(182).colors                                           # by the number in the dataset
wada.show(182)                                                 # a preview on lines, bars and maps
wada.show(wada.find("categorical", include="Blue"))            # several sets side by side, to choose by eye
wada.use(182)                                                  # sets matplotlib's color cycle
wada.join(64, 119)                                             # two combinations make a new one
wada.distinct(6, background="white")                           # six separate colors from the whole library
wada.match(["#004dff", "#ff8c00"], combinations=True)          # the combination that is closest to colors of your own
```

Colormaps that are made from a combination have its number in their name, as in `cmap="wada_154_div"`. The endings are
`_seq`, `_div` and `_cyc`, and `_r` reverses a map. A combination only gets the maps whose roles it passes.
[The page on your own colors](own-colors.md#replace-colors-with-the-closest-of-wadas) explains `match()`.

## What a combination can do: roles

`wada.get(182).roles` lists the roles of a combination.

| Role | Use it for | What is checked |
|---|---|---|
| categorical | lines, markers, bars | the closest pair is at least 0.14 apart, and 0.10 for each kind of color blindness |
| sequential | heatmaps, densities | the colors make a good one-way map |
| diverging | data with a meaningful zero | the colors make a good two-sided map |
| cyclic | angles, phases, time of day | the colors make a good map whose ends meet |
| accent | one highlighted series | one color is at least twice as strong as any other |
| decorative | covers, slides | none of these |

`find("categorical", background="white")` keeps the sets in which every color has enough contrast for lines. Paler sets can
still work for bars and other fills.

## How its colors relate: kinds

Two colors are related if their hues are close enough. The limit depends on lightness: dark colors look like one family up
to 80° apart, and very light ones up to 30°. A family covers at most 120° of the hue circle.

| Kind | Families |
|---|---|
| homologous | one family |
| one apart | a family and one unrelated color |
| paired | two families |
| mixed | a family and two unrelated colors |
| separate | every color is unrelated to the others |
| neutral | at most one real color; the rest are black, white or grey |

A combination can also be `ordered`, with a clear step in lightness between its colors, and `opposed`, with families at least
120° apart.

```python
wada.find(kind="homologous")
wada.find(kind="separate", ordered=True, n=3)
wada.get(205).families
```

The kinds are a rough guide to what one person sees. In a blind test on 49 new sets, the kind matched in 27 of 48 clear
answers, and guessing gives 13.
