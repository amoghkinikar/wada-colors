# Methods: how colors are compared, and where the limits come from

- [How distance is measured](#how-distance-is-measured)
- [The limits](#the-limits)
- [Color blindness](#color-blindness)
- [How colormaps are made and judged](#how-colormaps-are-made-and-judged)
- [What is judgment, not measurement](#what-is-judgment-not-measurement)
- [What the checks do not cover](#what-the-checks-do-not-cover)

## How distance is measured

wada measures the distance between two colors in OKLab, a color space that was made to follow perception. It changes two
things. Lightness is CIE L*, and the two color axes count double, because OKLab's own scale gives hue and strength too
little weight ([Ottosson](https://lists.w3.org/Archives/Public/public-css-archive/2024Mar/0390.html)). Among Wada's colors,
the result agrees with CAM16-UCS to within 5%, and to within 21% without these changes. CAM16-UCS was the best of 17
formulas on 28 sets of human judgments ([Luo et al. 2023](https://doi.org/10.1002/col.22844)).

Many tools report OKLab distances times 100. In those units, a distance of 0.14 is 7 for colors that differ in hue or
strength and 12 for colors that differ in lightness.

## The limits

`check()` and `optimize()` judge by the least that a reader needs, so that they leave alone what works. A margin is what
was measured divided by its limit, so 1 is just enough. `wada.LIMITS` holds the same numbers in the code.

| Rule for separate colors | Limit | Where it comes from |
|---|---|---|
| apart | 0.14 | two just-noticeable steps, for dots of 10 pixels read at 40 cm, by the model of [Szafir 2018](https://par.nsf.gov/servlets/purl/10074616) |
| apart for color-blind readers | 0.09 | our own comparison of known palettes: the pairs that people warn about end at 0.086, and palettes made for color-blind readers begin at 0.093 |
| apart in grey | 7 L* | one step in lightness by the same model, only with `grey=True` |
| not touching | half of "apart" | our own choice, with `touching=`; labels are then needed |
| stand out from the page | 0.03 | our own look at pictures: `#f5f5f5` can be seen on white, and `#fafafa` cannot |
| readable as lines | contrast 1.5 on a light page, 2 on a dark one | our own test with one reader, described below |
| readable as text | contrast 4.5 | [WCAG 2.1](https://www.w3.org/WAI/WCAG21/Understanding/contrast-minimum.html) |
| seen on the heatmap | a fifth of a mark may look like the cells beneath it | our own look at pictures |

| Rule for colormaps | Limit | Where it comes from |
|---|---|---|
| lightness range | 25 L* | our own choice |
| constant lightness | 3 L*, for an isoluminant map | our own look at pictures: a dip of 3 L* begins to show in a grey map |
| lightness direction | a dip of 3 L*, and a turn within 0.15 of the middle | our own look at pictures: a dip of 3 L* begins to show in a grey map |
| neutral middle | color strength 0.12 | our own measurement: the pale yellow of RdYlGn has 0.08, and the middle of rainbow 0.15 |
| even rate | from 0.3 to 2 times the mean rate | our own look at pictures: faster looks like an edge, and slower like a ring |
| distinct | 0.05, for places a fifth of the map apart | our own choice; it fails the two-sided maps that [ColorBrewer](https://raw.githubusercontent.com/axismaps/colorbrewer/master/colorbrewer_schemes.js) does not call safe for color-blind readers |
| no seam | 0.02 | our own choice |
| clear border, sides differ | 0.10 and 0.05, for a joined map | our own choice |

![Dots in two colors at five margins, grey lines at five contrasts, and twelve hues as four kinds of readers see them](../../examples/methods.webp)

*What the numbers look like. Two groups of dots whose colors are 0.5 to 3 times the limit apart; at a margin of 1, they are only just different
(a). Lines with five contrasts to white; `check()` asks for 1.5 (b). Twelve hues of one lightness, as four kinds of readers see them (c).
The figure is larger than the dots and lines for which the limits hold. [`examples/wada_sets.py`](../../examples/wada_sets.py) draws it.*

**Lines.** One person rated 144 lines of 1 and 1.5 pt on a sharp screen. Every line was easy to see from a contrast of
1.5 on white, 2 on dark grey and 2.1 on black. In another study, readers of scatter plots became slower for dots
lighter than L* 85, which is also a contrast of 1.5 on white ([Petroff 2021](https://arxiv.org/abs/2107.02270)). WCAG
2.1 requires 3 on any page, and `contrast=3` applies that rule.

**Known palettes.** By these limits, Petroff's palettes, the IBM palette and Tol's bright, vibrant, muted and
high-contrast palettes pass as lines on white, but for the pale grey that the muted one keeps for missing data.
Okabe-Ito passes as fills, but its yellow is too pale for a thin line. tab10, Set1, Set2 and Dark2 fail, because some of
their pairs look alike to color-blind readers, such as the orange and the green of tab10. The
[known palettes](palettes.md#known-palettes-style) of `palette()` include a version of tab10 with four other colors that passes.

**What wada chooses itself.** `palette()`, `suggest()`, `tint()`, `sweep()`, `colormap()` and `heatmap()` are free to
choose, so they aim higher, except for the [chosen sets](palettes.md#sets-for-lines-and-points) for lines and points and the [known palettes](palettes.md#known-palettes-style): 0.10 for each kind of color blindness, a contrast of 2 for lines on a light page and 3 on a
dark one, and fills that differ from the page as much as from each other. They also compare lines as thin lines, which
need more difference in lightness than dots of 10 pixels. The numbers are in `wada/aims.py`.

## Color blindness

Readers with color blindness, or color vision deficiency (CVD), see some colors as alike that look different to others. In
the two common kinds, these are reds and greens. In a third, rare kind, blue looks like green, and yellow looks like pale
pink.

wada simulates each kind in its strongest form, in which one type of cone is missing. For the two red-green kinds it follows
Machado et al. (2009), and for the blue-yellow kind Brettel et al. (1997). Most people with this condition have a milder form
and see more differences than the checks assume.

**Why the checks leave out blue-yellow color blindness.** It is far rarer:
[MedlinePlus](https://medlineplus.gov/genetics/condition/color-vision-deficiency) gives fewer than 1 in 10,000 people, and a
[pooled estimate](https://pubmed.ncbi.nlm.nih.gov/40769301/) that includes weak forms gives 0.7% of men. A check for it as well
would reject more colors that work for nearly all readers. We measured how many, with the limits of `check()`:

| Checked for | typical vision | also red-green | also blue-yellow |
|---|---|---|---|
| Wada's 348 combinations: how many have colors that are all apart | 321 | 277 | 267 |
| matplotlib's 70 continuous maps: how many pass | not measured | 48 | 45 |
| random sets of six of Wada's stronger colors: how many colors `optimize()` changes, on average | not measured | 3.6 | 4.0 |

Most of the cost thus comes from the red-green kinds, and the third kind adds a little. It affects some good palettes, however.
Paul Tol's "bright" palette passes for red-green color blindness, but its blue and its green look alike to readers with the
blue-yellow kind. `check()` judges colors that somebody has already chosen, so it does not ask for such changes.

The functions that choose colors, such as `palette()`, have more freedom, so they do test for blue-yellow color blindness. They
look for colors that readers with any of the three kinds can tell apart. `preview()` shows a figure as each kind of reader sees it.

## How colormaps are made and judged

**Making a map.** The colors that you give set the hues. Lightness changes at a steady rate from a proper dark end to a
proper pale end. The colors in between are as strong as the screen and the aims allow. The steps are then spaced so that
equal steps in the data look equal, which must hold both in OKLab and in CAM16-UCS.

**Aims and limits.** A one-way map that wada makes goes far enough through color to have room for four colors that are clearly
apart. Lightness and hue both count for this, and the reader who sees the least of it decides, so a map may start light if its
hue changes. Each side of a two-sided map covers at least 60% of the way from black to white, and both are equally strong. No
map changes faster than 1.6 times its mean rate, or has a color that stands out from its neighbors. An isoluminant map only
has to pass the checks and have room for the four colors. It is judged for typical vision only: on a screen, the best map of one
lightness gives readers with red-green blindness 1.15 times the least that `check()` asks for, and viridis 2.4 times. These aims follow Bujack et al. (2018), *The Good, the Bad, and the Ugly: A Theoretical Framework for the
Assessment of Continuous Colormaps*. That paper puts such rules into formulas, but the numbers are our own. `check()`
asks less of your own maps: only the rules in the table above.

**One-way maps that wada chooses** follow nature, where yellow is strongest when pale, and blue and purple when dark. From
pale to dark, their hue moves away from yellow, as it does in viridis and magma. Maps that go the other way, such as pale
blue to dark khaki, look muddy. `check()` does not ask this of your own maps.

**Repairs of maps.** `optimize()` starts from several simple repairs, moves each back toward the original as far as the
rules allow, and takes the one that changes the map least. Change is measured from place to place, so that values keep
their colors. Turned hues, lost color strength, fast changes of hue and sharp bends count extra, as the last two look
like rings.

**Whether a set exists.** Before `suggest()` and `palette()` choose a set, they test whether any set meets the request. The
test adds one color at a time, and it leaves a choice as soon as the remaining places cannot be filled. An impossible request
is therefore refused at once, and `suggest()` says how many of the colors do fit. For large requests the test can end without
an answer. Then a search from many random starts decides. It can miss a set, so another `seed=` may still find one.

**Repairs of sets.** `optimize()` first looks for the smallest change after which every rule passes. Losing strength counts
ten times as much as any other change. Otherwise grey, which is equally far from every hue, would be the easiest solution.

After that, the closest pair is only just apart. So a last step moves the colors that had to change a little further, toward
1.7 times the limit for each pair. It weighs what is missing to this aim against the change of each color, and therefore
stops earlier where more distance needs a large change. We measured both steps on 48 known palettes that fail. For readers
with red-green blindness, the last step raises the distance of the closest pair from 7 to 10 in the median, and the average
change of a color rises from 2.3 to 4.0. These numbers are differences by the CIEDE2000 formula, which wada itself does not
use.

**The closest of Wada's colors.** `match()` and `colors(near=...)` measure how much a replacement changes your color. A turn
of hue counts twice, because a purple that is a little weaker still looks purple, and one that has turned to blue does not.
We tried weights from 1 to 6 on 146 colors of known palettes and on 2,500 other colors. By CIEDE2000, the replacements are
closest with a weight of 2: for the known palettes the average difference is 6.25, and 6.52 if hue does not count extra.
By another formula, CAM16, weights from 1 to 2 are about equally good.

**The closest set.** `match()` raises the change of each color to the power 1.5 and adds up the results. With a plain sum,
one color can be given up for the others: when we replaced the first four colors of matplotlib's `Set1`, the green became an
orange yellow, because the other three then came closer. With squares, the sum depends mostly on the largest change, so that
several smaller changes count too little. Among sets that change your colors almost equally, `match()` prefers the one whose
closest pair is further apart.

Sets from Wada's combinations are further from your colors. For these sets, the differences between the colors count as well,
with half the weight, because a set looks more like yours if its colors differ from each other as much as yours do. We tried
this rule on 102 known palettes and flags, with up to two combinations. Compared with squares that ignore the differences,
the average color difference became 3% smaller. We measured this with CIEDE2000 and half the weight for lightness, the
formula that agreed best with the judgment of 20 people in
[a study of similar palettes](https://eprints.whiterose.ac.uk/id/eprint/155650/).

The order of the sets is still a judgment. Of three rainbows that we made from three combinations each, one person liked the
one from the combinations 17, 22 and 53 best, and with these weights it comes first. By the formula of the study, four other
rainbows are closer. For this reason, `count="all"` returns every set that is nearly as close, up to 24.

A second, independent search on more than 300 requests found no set that is closer than the one from `match()`.

## What is judgment, not measurement

- Most limits for colormaps, for fills on the page and for marks on a map. The tables above say so.
- Which hues look related. The kinds of set and the relationships in `between=` depend on this. These limits come from
  Wada's own combinations and from the votes of one person.
- The order in which `suggest()` returns its sets. One person ranked 258 screens of five random sets. On screens that were
  not used to fit it, the order agrees with that person for 68 of 100 pairs. The person agreed with their own earlier answers
  about as often.
- The sets from which `palette()` starts for lines and points. One person made ten sets of five by hand. The same person then saw 24 sets, six
  times each, as bands, curves and scatter plots, and chose the best and the worst of four on each screen. The first set in
  `wada/chosen.py` was the best on all six of its screens. In scatter plots, sets with a very dark color did better than on lines. All four screens
  that were repeated got the same answers. The order of the colors within a set was not tested.
- The palette from which `palette()` starts for fills. One person preferred it. The order of its first colors was chosen by
  calculation, so that three groups are far apart for color-blind readers.
- The hue words, whose ranges come from Wada's own color names and from the xkcd color survey.

## What the checks do not cover

- **The effect of neighboring colors.** A color looks different on a dark page than on a white one, and next to another strong
  color. The checks know the page only through contrast.
- **Layout.** Overlapping labels and crowded legends are not found.
- **Very thin lines.** The checks assume lines of about 1 pt or more, although `check(fig)` warns about thinner ones.
- **Screens and printers.** Colors are compared as sRGB. Conversion to CMYK needs the profile of the printer.
