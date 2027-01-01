# Warnings and errors: what to do

Search this page for a few words of the message. Most messages already name the call that solves the problem. To turn warnings into errors, use `warnings.simplefilter("error")`.

- [No colors fit](#no-colors-fit)
- [Colors are too close or too weak](#colors-are-too-close-or-too-weak)
- [Greys](#greys)
- [Heatmaps and colormaps](#heatmaps-and-colormaps)
- [Finished figures](#finished-figures)

## No colors fit

| Message | What to do |
|---|---|
| `no set found. ... It works with X` | Use X, or ask for fewer colors. For a hue word such as `"teal"`, use `"near teal"` or `"any teal"`. |
| `found only k of n`, `only k sets of these look different` | Take the first set if one is enough. Otherwise use `colors="near"`, then `colors="any"`, or `between="different hue"`. |
| `no colors fit for ... It works with between="any"` | Use that option. It was tried and works. |
| `no colors fit ... For paler or darker states of colors you have, tint(colors, among=plan)` | Make the states with `tint(colors, among=plan)`, then give them to `palette()` as colors. |
| `there is no room for any more families` | Use `room=0` if no more names will come. Otherwise plan markers or line styles. |
| `Color alone rarely separates more than 5 lines on this page` | Use `between="any"`, `touching=` for groups that lie side by side, or line styles, markers and direct labels. |
| `... have less contrast with the page and say so in .loosened` | Use those sets only for fills or thick marks, or keep to sets whose `.loosened` is `None`. |
| `no shares give tints that pass every check` | Use fewer levels or colors, or run `optimize(..., keep=...)` on the tints that came back. |

## Colors are too close or too weak

| Message | What to do |
|---|---|
| `'A' has less than 1.5:1 contrast with the page` | Use `use={"A": "areas"}` if it is a fill. Otherwise run the `optimize(...)` call in the message. |
| `is hard to tell from another color` | Use `use={"X": "text"}` if it is only for text. If the other colors came from `suggest()`, give it this color too. Otherwise run the `optimize(...)` call in the message. |
| `'A' and 'B' now touch, but their colors are hard to tell apart` | Plan one of them again: `replace=["B"]`. |
| `still breaks ... after adjusting` | Use fewer colors, allow a larger change of hue with `hue=`, or add labels. |
| `no set of Wada's colors passes` | Use fewer colors or more combinations. Or use `optimize()`, which is not limited to Wada's colors. |
| `match() never changes the colors in keep` | Take one of the colors in the message out of `keep=`. |
| `only kept colors still fail` | Take them out of `keep=`, or give them labels, thicker lines or an outline. |
| `'X' keeps almost none of its hue` | Use one color fewer, or `grey=False` if the figure will not be printed in black and white. |
| `... is see-through, and is used here as if solid` | Only `check()` and `optimize()` take transparency into account. Elsewhere, use `tint(color, share)` for a solid pale version. A share of 1 − alpha looks about the same. |
| `neither ... nor ... reaches 4.5:1 on ...` | Use the text color in the message, or make the fill lighter or darker. |
| `'Scarlet', 'Carmine' in 'A' are read as names of its members` | If you meant these colors, write `{"A": {"Scarlet": "Scarlet", "Carmine": "Carmine"}}`. |

## Greys

| Message | What to do |
|---|---|
| `no room for a grey for 'X'`, `leave no room for a quiet grey` | Use `use={"X": "guides"}` if it draws only gridlines, axes or borders. Otherwise your palest color is too pale: make it stronger, or plan the greys first and make the tints with `tint(colors, among=plan)`. |
| `'X' stands out from the page more than 'Y' ..., so it is not quiet beside it` | Remove the grey that you gave and ask for `"quiet"`. |

## Heatmaps and colormaps

| Message | What to do |
|---|---|
| `the scale leaves out the 2% most extreme values` | Use `ignore=0` if those values matter. |
| `most values sit at the low end ... log=True` | Use `log=True` if the data spans decades. |
| `bins a to b and c to d get colors too close to tell apart` | Use fewer classes (the message says how many work), or write the number in each cell. |
| `there are values below 0 ..., outside the classes` | Use `extend=` as the message says, or add classes. |
| `40% of the values are below the limits` | Use `extend=` as the message says, or wider limits. |
| `under=X can be taken for a color in the map` | Leave out `under=` or `over=` and use `extend=`, or name another color. |
| `the map shares colors with avoid` | Label the regions of the map, or outline its markers. |
| `the map's hues keep clear of avoid, but X would be hard to see on some of its cells` | Outline X if it is drawn on the map. If X is only next to the map, do nothing. |
| `the colors in avoid take every hue a map could use, so this map is grey` | Keep the grey map, or give a starting color and label the map. |
| `values near 75 and near 640 look alike` | In `join({value: map})`, use another map for one of the two parts, or a different stretch of it. |
| `the map from 0 on breaks the rule ...` | Repair that map with `wada.optimize()`, then join. |
| `found only 2 of 4 clearly different maps in this photo` | Use the ones you have, or another `crop=`. |
| `the photo gives only 5 colors that can be told apart, not 8` | Use another `crop=`, or ask for fewer colors. |
| `found only 2 of 4 clearly different sets in this photo` | Use the ones you have, or another `crop=`. |
| `merged channels: ...` | Leave out `colors=`, or keep fewer colors. Write `"#ff0000"` for a bright red: `"red"` is a dark color of Wada's. |
| `in a black-and-white print, marks on the heatmap share their grey` | Outline or hatch those marks. |
| `this ... map breaks N rules` | Start from other colors. Use `strict=False` only if you accept the map as it is. |
| `no ... map with X comes out as clear as colormap() aims for` | Start from another color. With `strict=False` you get the closest map, which misses the rules that the message names. |
| `this map shows values by hue alone, at one lightness` | Use a sequential map if color-blind readers may see the figure, or `anemone` for angles. If the map lies over shading and you know your readers, use `colorblind=False`. |
| `the highlight stands out too little in ...` | Use the color that the message names, a quieter map around it, or a wider range. |
| `... still breaks distinct, ... With several turns` | Keep each turn on one side of the color circle, give more colors, or use `colorblind=False` if no reader needs those checks. |

## Finished figures

| Message | What to do |
|---|---|
| `check(fig)` fails `readable as text on what is behind it` | Labels around a plot lie on the color of the figure, not of the plot. Use `ax.tick_params(colors=ink)` and `color=ink` for titles and labels, with an ink that was planned for that color. |
| `check(fig)` fails `readable as text on its fill` | Use `text_color(fill, dark=ink)` for that label, or put it beside the fill. |
| `#a1321c looks like a color of the map ...` | Do nothing if labels keep groups and values apart. Otherwise use `palette([...], avoid=look["cmap"])` for the groups, or make the map with `heatmap(z, avoid=groups)`. |
| `... use the same colormap on different scales` | Use one scale, `look = wada.heatmap([z1, z2])`, or a colorbar for each plot. |
| `where the see-through fills 'A' and 'B' overlap, they mix to ...` | Give each fill a solid outline in its own color, as in the [recipe](recipes.md#overlapping-groups), or use solid bands from `tint(color)`. |
| `... are only 0.4 pt thin` | Use lines of 1 pt or more, or labels. The checks do not know that a line is thin. |
| `the figure still fails ...` | Do what the message says: outline marks on a map, draw see-through colors with a higher `alpha`, use fewer groups, or add markers and labels. |
| `the figure has 98 separate colors, too many to adjust` | If the colors follow a value, plot with `c=values, cmap=...`, or add the colorbar of `sweep()`. |
| `the figure has a page of its own` | For a figure that is saved with `transparent=True`, use `fig.patch.set_alpha(0)` and `ax.patch.set_alpha(0)`, then `check(fig, background=page)`. |
