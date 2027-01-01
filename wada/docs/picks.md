# Picks: sets of four colors from blind trials

Back to [Wada's sets](wada-sets.md).

`wada.picks` has 221 sets of four colors that one person picked in blind trials. They are not Wada's. Each
color was drawn at random from all that a screen can show, and each set passes the checks as fills on white, also for
color-blind readers.

```python
wada.picks(twice=True)                                     # the 48 that were picked both times
wada.picks(without="green or teal")                        # without a hue; hue= keeps the sets that have one
wada.picks(background="white")                             # sets whose colors also work as lines
wada.get("Pick 1").colors
```

They show the taste of one person, who disliked green and teal and liked a dark color, a wide range of lightness and hues
that are close together. `find()` and `suggest()` do not return them.

## Picked both times

![48 strips of four colors, numbered 1 to 48](../../examples/picks_1.webp)

*Picks 1 to 48, for `wada.get("Pick 12")`.*

## Picked once

![84 strips of four colors, numbered 49 to 132](../../examples/picks_2.webp)

![89 strips of four colors, numbered 133 to 221](../../examples/picks_3.webp)
