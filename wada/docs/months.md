# The combinations for the months

Back to [Wada's sets](wada-sets.md).

In 1935 Wada drew six combinations for each month. Each has one main color on 56 to 78% of the area and two to six accents.
They suit a cover, a poster or a slide.

```python
wada.months("May")                                             # {"May 1": ..., "May 6": ...}
wada.months(main="blue", accent="orange")                      # by hue, or by one of Wada's colors
m = wada.get("May 2")
m.colors, m.names, m.shares                                    # the main color is first, and the shares add up to 1
```

They were made to look good, not to be told apart. In 41 of the 72, some readers confuse two of the
colors. Run `wada.check(m, use="areas")` before you color data with one. `find()` and `suggest()` do not return these combinations.

![Six strips of color for each month, with one wide main color and narrow accents](../../examples/months.webp)

*The six combinations of each month, for `wada.get("May 2")`. The width of each color is its share of the area.*
