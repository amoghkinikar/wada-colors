"""Wada's colors that come closest to yours: one of his 159 for each, or whole combinations of his.

Of all sets that pass check(), match() gives the one that changes your colors least, by change() in color.py. Two colors
that are only just apart count as a small change too, and so do steps between the colors that become longer or shorter, if
the set comes from combinations. Sets are put together one color or one combination at a time, and a beginning that must end
up further away than a set that is already found is left out, so nothing closer is missed.
"""
import warnings
from itertools import combinations as _pairs

import numpy as np

from . import library
from .adjust import GOAL
from .aims import DISTINCT
from .color import change, distance, from_hex, hex_to_lab, look
from .sets import ColorList, ColorSet, _pages, _per_color, _per_page, _place, _rules, _say, read

POWER = 1.5          # changes are added up to this power. A plain sum gives up one color for the sake of the others, such as an
                     # orange for a green, and squares look only at the furthest
STEPS = .5           # sets from combinations are further from yours, so that their look as a whole counts too: what the steps from
                     # a color to the others change by, on average, counts this much against the change of the color itself
PULL = .05           # and what is missing to a margin of GOAL, squared, this much. It is less than in adjust.py, because here the
                     # closest colors are what is asked for
BREAKS = .35, 1.5    # if no set passes: what a broken rule counts, as much as a change of 0.5, and what is missing to its limit
FEW = 20             # colors at most: more than these cannot all be told apart
LARGEST = 4          # colors in the largest of his combinations
MOST = 3             # combinations that are put together at most
NEAR = .1            # count="all": the colors may be this much further from yours, on average, than in the closest set. At most
MANY, LOTS = 24, 500 # so many sets, each clearly unlike those before it in at least one color, from so many of the closest
WIDTH = 64, 1500     # beginnings that cheapest() follows: first a few, which give a bound, then all that may still be better
BATCH = 4000         # so many groups of combinations are looked at together, the most promising first,
TRIES = 15           # and so many times at most


def match(colors, combinations=False, count=None, *, spare=False, use="any", background="white", grey=False, avoid=None,
          contrast=None, keep=(), colorblind=True, strict=True):
    """Wada's colors that come closest to yours, chosen together so that they pass check():

        wada.match({"Ours": "#004dff", "Theirs": "#ff8c00"}, use="lines")      one of his 159 colors for each
        wada.match("tab10").names                                              what he called them
        wada.match(colors, combinations=True)                                  the colors of one of his combinations
        sets = wada.match(colors, combinations=2, count="all")                 every set that is nearly as close:
        wada.show(sets)                                                        look at them, and take the one you like

    Takes separate colors as optimize() does, {name: color}, a list, a palette or a list of matplotlib's, 20 at most, and
    gives the same names or a list back. Equal colors stay equal, although check() finds them too close.

    combinations  True: from his combinations, which have two to four colors, as few of them as have enough. 2 or 3: from
                  up to so many, which may come closer. All colors of a combination are used
    spare         True: a combination may also have colors that you do not need, so that the others come closer
    count         gives a list of so many sets, the closest first. "all": the sets whose colors are on average at most 0.1
                  further from yours than in the closest one, and that look different from each other, 24 at most
    keep          names, or places in a list, of colors to leave exactly as they are, such as white or the color of a brand.
                  The others stay apart from them, and they need not be in a combination
    use, background, contrast, grey, avoid, colorblind
                  as in check(). With a list of pages, the set works on all of them
    strict        False: no warning if no set passes. The closest comes back either way

    With combinations, a set is chosen as a whole: it also counts how well the steps between your colors are kept.

    The set has `names`, what Wada called each color; `moved`, how far each is from yours, where 0.14 is clearly another
    color; `changes`, the same in words; `combinations`, {number: names of its colors}; `spare`, {name: hex code} of the
    colors that are left over; `broken`, the rules that it does not meet; and `given`, your own colors.
    """
    from matplotlib.figure import Figure
    if isinstance(colors, Figure):
        raise ValueError("match() takes colors, not a figure. For the colors of a figure: "
                         "match({name: c for name, (c, use) in wada.check(fig).colors.items()})")
    every = isinstance(count, str) and count == "all"
    if count is not None and not every and (isinstance(count, bool) or not isinstance(count, (int, np.integer)) or count < 1):
        raise ValueError(f'count is how many sets to give, such as 8 or "all", not {count!r}')
    asked = _Asked(colors, keep, use, background, grey, avoid, contrast, colorblind)
    sets = asked.near(combinations, spare) if every else asked.sets(combinations, spare, count or 1)
    out = [asked.result(*found) for found in sets]
    if strict and out[0].broken:
        warnings.warn(asked.advice(out[0]), stacklevel=2)
    return out if count else out[0]


class _Asked:
    """Your colors, and what each of Wada's would change and break in their place."""

    def __init__(self, colors, keep, use, background, grey, avoid, contrast, colorblind):
        self.names, self.hexes = read(colors)
        self.called, self.pool = list(library.colors), list(library.colors.values())
        n, P = len(self.hexes), len(self.pool)
        if n > FEW:
            raise ValueError(f"match() takes at most {FEW} separate colors, such as {{name: color}} or \"tab10\", not {n}. "
                             "wada.colors(near=color, n=1) gives the closest one for a single color")
        self.labels = self.names or list(range(n))
        one = library.is_one(keep) and not all(isinstance(k, int) for k in keep)              # (1, 0, 2) are places
        keep = [_place(k, self.labels, self.hexes) for k in ([keep] if one or isinstance(keep, (str, int)) else keep)]
        if bad := [k for k in keep if k not in self.labels]:
            raise ValueError(f"keep names a color that is not in the set: {bad[0]!r}")
        self.kept = {self.hexes[self.labels.index(k)] for k in keep}
        self.free = [h for h in dict.fromkeys(self.hexes) if h not in self.kept]              # equal colors stay equal

        # The margins of all his colors in every kind of place, by what is drawn there, and of the colors that stay
        pages, many = _pages(background)
        floors = _per_page(contrast, pages, many)
        self.rules = [_rules(p, use, grey, colorblind, avoid, f, self.names, n) for p, f in zip(pages, floors)]
        places = list(zip(_per_color(use, self.names, n, "any", "use"),
                          *(_per_color(f, self.names, n, None, "contrast") for f in floors)))
        kinds, stay = list(dict.fromkeys(places)), [k for k in range(n) if self.hexes[k] in self.kept]
        rows = [(h, kind) for kind in kinds for h in self.pool] + [(self.hexes[k], places[k]) for k in stay]
        rgb = np.array([from_hex(h) for h, _ in rows])
        apart, alone = np.full((len(rows),) * 2, np.inf), np.full(len(rows), np.inf)
        for p, page in enumerate(pages):
            rules = _rules(page, {r: kind[0] for r, (_, kind) in enumerate(rows)}, grey, colorblind, avoid,
                           {r: kind[1 + p] for r, (_, kind) in enumerate(rows)}, None, len(rows))
            apart = np.min([apart, *rules.pairs(rgb).values()], 0)
            alone = np.min([alone, *rules.singles(rgb, report=False).values()], 0)
        alone = np.minimum(alone, apart[:, P * len(kinds):].min(1, initial=np.inf))
        of = lambda table, k: table[k * P:(k + 1) * P]
        self.apart = {(a, b): of(of(apart, a).T, b).T for a in range(len(kinds)) for b in range(len(kinds))}
        self.kinds = [tuple(sorted({kinds.index(places[k]) for k in range(n) if self.hexes[k] == h})) for h in self.free]
        self.alone = np.array([np.min([of(alone, k) for k in ks], 0) for ks in self.kinds]).reshape(-1, P)
        self.far = change(hex_to_lab(self.free), hex_to_lab(self.pool)) if self.free else np.zeros((0, P))
        self.most, ours, his = 0, look(hex_to_lab([*self.free, *sorted(self.kept)])), look(hex_to_lab(self.pool))
        self.steps, self.his = distance(ours[:, None], ours), distance(his[:, None], his)
        self.stay = distance(his[:, None], ours[len(self.free):])                              # his to those that stay

    def prices(self, soft):
        """(price, clash): what each color of his costs in the place of each of yours, and what two of them cost together,
        as a function of the two places. Infinite if a rule fails, or only more if `soft`."""
        fails = lambda m: BREAKS[0] + BREAKS[1] * (1 - m) if soft else np.inf
        made, n = {}, len(self.free)
        share = STEPS / max(1, len(self.steps) - 1) if self.most else 0                       # for each of the other colors

        def clash(i, j):
            key = self.kinds[i], self.kinds[j]
            if key not in made:
                m = np.min([self.apart[a, b] for a in key[0] for b in key[1]], 0)
                made[key] = np.where(m < 1, fails(m), PULL * np.maximum(0, GOAL - m) ** 2)
            if share and (i, j) not in made:
                made[i, j] = made[key] + share * abs(self.his - self.steps[i, j]) ** POWER
            return made[i, j] if share else made[key]
        stay = (abs(self.stay - self.steps[:n, None, n:]) ** POWER).sum(2)                     # the steps to the colors that stay
        return self.far ** POWER + share * stay + np.where(self.alone < 1, fails(self.alone), 0), clash

    def sets(self, combinations, spare, count):
        """The closest sets, the closest first: (places in the pool, numbers of combinations)."""
        n = len(self.free)
        if spare and not combinations:
            raise ValueError("spare=True goes with combinations=True, 2 or 3")
        if combinations and n:
            need = -(-n // LARGEST)
            if combinations is not True and not (isinstance(combinations, (int, np.integer)) and 1 <= combinations <= MOST):
                raise ValueError(f"combinations is True, or how many may be put together, from 1 to {MOST}, not {combinations!r}")
            self.most = need if combinations is True else int(combinations)
            if need > min(self.most, MOST):
                raise ValueError(f"{n} colors need at least {need} of his combinations, as each has at most {LARGEST}"
                                 + (f", and match() puts at most {MOST} together" if need > MOST else ""))
            if n == 1 and not spare:
                closest = self.called[int(self.far[0].argmin())]
                raise ValueError(f"no combination has just one color: find(include={closest!r}) gives those with the closest of his")
        ids = list(library.combinations)
        self.members = [{self.pool.index(h) for h in library.combinations[k].colors} for k in ids]
        self.of = [[g for g, m in enumerate(self.members) if c in m] for c in range(len(self.pool))]
        for soft in (False, True):                                        # sets that pass, or else those that fail least
            price, clash = self.prices(soft)
            order, best = _order(price, clash), _Best(count)
            if spare or not self.most:                                    # the closest of all, if so few combinations have them
                for width in WIDTH:
                    best.fill(s for s in cheapest(price[None], clash, order, width, best.bound)
                              if not self.most or next(self.groups(s[1]), None))
            if self.most and len(best) < count:
                self.whole(price, clash, order, self.members, best)
                if spare:                                                 # what is left over does not count: take any part of each
                    parts = {frozenset(p) for m in self.members for k in range(1, len(m) + 1) for p in _pairs(sorted(m), k)}
                    self.whole(price, clash, order, parts, best, apart=True)
            if best:
                return [(picks, [ids[g] for g in sorted(min(self.groups(picks, not spare), key=self.size))] if self.most else [])
                        for _, picks in best.first()]

    def near(self, combinations, spare):
        """The sets that are nearly as close as the closest, each unlike those before it, as sets() gives them."""
        out, found = [], self.sets(combinations, spare, LOTS)
        far = lambda picks: np.mean([self.far[i, c] for i, c in enumerate(picks)] or [0])
        unlike = lambda picks, other: max((self.his[a, b] for a, b in zip(picks, other)), default=0) >= DISTINCT
        for picks, numbers in found:
            if far(picks) <= far(found[0][0]) + NEAR and all(unlike(picks, other) for other, _ in out):
                out.append((picks, numbers))
        return out[:MANY]

    def groups(self, picks, all_used=False):
        """The groups of up to `most` combinations that have all of these colors, and no others if `all_used`."""
        def go(left, chosen):
            if not left:
                if not all_used or self.size(chosen)[0] == len(picks):
                    yield chosen
            elif len(left) <= LARGEST * (self.most - len(chosen)):
                for g in self.of[left[0]]:
                    yield from go([c for c in left if c not in self.members[g]], (*chosen, g))
        return go(list(picks), ())

    def size(self, group):
        """How many colors a group of combinations has, and how many combinations: the smallest is taken."""
        return len(set().union(*(self.members[g] for g in group))), len(group), sorted(group)

    def whole(self, price, clash, order, parts, best, apart=False):
        """Add to `best` what groups of up to `most` of these parts give, sets of his colors of which each color is used.
        `apart`: only groups whose parts have no color in common, which is enough if parts of the parts are there too."""
        n, P = price.shape
        floor = price.min(1)                                              # what each of your colors costs at least,
        if not np.isfinite(floor).all():
            return
        extra = (price - floor[:, None]).min(0)                           # how much more each of his does, wherever it goes,
        both = np.zeros((P, P))                                           # and what two of his cost together at least
        if n > 1:
            both = np.min([clash(i, j) for i in range(n) for j in range(n) if i != j], 0)
            np.fill_diagonal(both, 0)
        never, both = ~np.isfinite(both), np.where(np.isfinite(both), both, 0).astype("float32")
        parts = [p for p in sorted(map(sorted, parts), key=lambda p: (-len(p), p))             # the largest first
                 if len(p) <= n and np.isfinite(extra[p]).all() and not never[np.ix_(p, p)].any()]
        if not parts:
            return
        has = np.array([np.isin(np.arange(P), p) for p in parts]).astype("float32")
        meet, near = has @ never @ has.T == 0, np.array([price[:, p].min(1) for p in parts])
        extra = np.where(np.isfinite(extra), extra, 0).astype("float32")
        size, more, within = has.sum(1), has @ extra, ((has @ both) * has).sum(1) / 2

        def promising(low):
            """Places in `low`, what each costs at least, in batches, the lowest first, while they may still be better."""
            ready = np.argsort(low, kind="stable")[:BATCH * TRIES]
            for lo in range(0, len(ready), BATCH):
                some = ready[lo:lo + BATCH]
                some = some[low[some] < best.bound]
                if not len(some):
                    return
                yield some

        def grow(groups, low, total, left):
            """Search these groups that have `total` colors and cost at least `low`, then those with up to `left` parts more."""
            full = total == n
            ready, least = groups[full], np.maximum(low[full], near[groups[full]].min(1).sum(1))
            for some in promising(least):
                own = np.nonzero(has[ready[some]].max(1))[1].reshape(-1, n)                    # the colors of each group
                best.fill(cheapest(price[:, own].transpose(1, 0, 2), clash, order, 10 * BATCH, best.bound, own, both))
            if not left:
                return
            groups, low, total = groups[~full], low[~full], total[~full]
            for some in promising(low):
                for have in np.unique(total[some]):                       # those that have equally many colors, and the parts
                    these = some[total[some] == have]                     # that can still make them n
                    fit = np.flatnonzero((have + left * size >= n) & (size <= (n - have if apart else n)))
                    g, union, add = groups[these], has[groups[these]].max(1), has[fit].T
                    shared = union @ add
                    new = have + size[fit] - shared
                    cost = (union @ both * (1 - union) - union * extra) @ add       # new colors cost something with the old ones
                    cost += low[these][:, None] + (more + within)[fit] - within[fit] * (shared > 0)
                    a, b = np.nonzero((cost < best.bound) & (fit > g[:, -1:]) & (new + (left - 1) * size[fit] >= n) & (
                        shared == 0 if apart else (new > np.maximum(have, size[fit])) & (new <= n)) & meet[:, fit][g].all(1))
                    grow(np.column_stack([g[a], fit[b]]), cost[a, b], new[a, b], left - 1)
        grow(np.arange(len(has))[:, None], floor.sum() + more + within, size, self.most - 1)

    def failing(self, codes):
        """{rule: the places of the colors that break it, in pairs or alone}, on any page. Equal colors are not compared."""
        rgb, out = np.array([from_hex(c) for c in codes]), {}
        differ = np.triu([[a != b for b in self.hexes] for a in self.hexes])
        for rules in self.rules:
            for rule, m in rules.pairs(rgb).items():
                out.setdefault(rule, []).extend(map(tuple, np.argwhere((m < 1) & differ)))
            for rule, m in rules.singles(rgb).items():
                out.setdefault(rule, []).extend((k,) for k in np.flatnonzero(m < 1))
        return {rule: who for rule, who in out.items() if who}

    def result(self, picks, numbers):
        """The set as it was given, with Wada's colors."""
        new = dict(zip(self.free, (self.pool[c] for c in picks)))
        far = {h: float(self.far[i, c]) for i, (h, c) in enumerate(zip(self.free, picks))}
        codes, name = [new.get(h, h) for h in self.hexes], dict(zip(self.pool, self.called))
        out = ColorSet(zip(self.names, codes)) if self.names else ColorList(codes)
        names = [name.get(c, c) for c in codes]                                               # a kept color may not be his
        out.names = dict(zip(self.names, names)) if self.names else names
        out.given = dict(zip(self.names, self.hexes)) if self.names else self.hexes
        out.moved = {k: round(far.get(h, 0.), 3) for k, h in zip(self.labels, self.hexes)}
        out.changes = [_say(k, a, b, name.get(b)) for k, a, b in zip(self.labels, self.hexes, codes) if a != b]
        out.combinations = {k: library.combinations[k].names for k in numbers}
        out.spare = {k: library.colors[k] for c in out.combinations.values() for k in c if library.colors[k] not in codes}
        out.broken = list(self.failing(codes))
        return out

    def advice(self, result):
        """What to say of a set that breaks rules."""
        failing = self.failing(list(result.values()) if self.names else result)
        rules, who = ", ".join(failing), {k for places in failing.values() for place in places for k in place}
        if all(self.hexes[k] in self.kept for k in who):
            return (f"{' and '.join(str(self.labels[k]) for k in sorted(who))} {'break' if len(who) > 1 else 'breaks'} {rules}, "
                    "and match() never changes the colors in `keep`")
        alone = lambda k: self.hexes[k] in self.free and self.alone[self.free.index(self.hexes[k])].max() >= 1     # would pass
        help = ["fewer colors"] * any(len(place) > 1 or alone(place[0]) for places in failing.values() for place in places)
        help += ["more combinations"] * (0 < self.most < MOST) + ["optimize(), which makes colors of its own,"]
        return f"no set of Wada's colors passes: the closest one breaks {rules}. It may help to try {' or '.join(help).rstrip(',')}"


class _Best(dict):
    """The `count` cheapest sets, {their colors: (cost, picks)}. The same colors in another order are not another set."""

    def __init__(self, count):
        super().__init__()
        self.count = count

    @property
    def bound(self):
        """What a set must cost less than to be among them."""
        return self.first()[-1][0] if len(self) >= self.count else np.inf

    def first(self):
        return sorted(self.values(), key=lambda s: s[0])[:self.count]

    def fill(self, found):
        """Add sets, (cost, picks), that come the cheapest first."""
        for cost, picks in found:
            if cost >= self.bound:
                break
            picks = tuple(map(int, picks))
            if cost < self.get(frozenset(picks), (np.inf,))[0]:
                self[frozenset(picks)] = float(cost), picks


def _order(price, clash):
    """The rows of `price` that get in the way of others first, so that beginnings that lead nowhere end early."""
    n, lowest = len(price), price.min(1, initial=np.inf)
    if not np.isfinite(lowest).all():
        return np.arange(n)
    trouble = lambda i, j: (price[i][:, None] + price[j] + clash(i, j)).min() - lowest[i] - lowest[j]
    return np.argsort([-sum(trouble(i, j) for j in range(n) if j != i) for i in range(n)], kind="stable")


def cheapest(tables, clash, order, width, bound=np.inf, own=None, both=None):
    """The cheapest ways to give each row of a table one of its columns, (cost, columns), the cheapest first.

    tables   (tables, rows, columns), what each column costs in each row
    clash    clash(i, j) is what two columns cost together, in rows i and j
    order    the rows, in the order in which they are decided. The `width` most promising beginnings go on each time, so
             the answer is exact unless more of them may still cost less than `bound`
    own      (tables, columns): the colors that the columns of each table are, if it has only some; each is then used once
    both     what two colors cost together at least, in any rows. It goes with `own`
    """
    cost, picks = np.zeros(len(tables)), np.zeros((len(tables), len(order)), int)
    table, now = np.arange(len(tables)), tables.astype("float32")          # `now`: what each column would add
    if own is not None:                                                    # what is still to come at least, from the pairs of
        with_others = both[own[:, :, None], own[:, None]].sum(2)           # columns that are left: cost + `now` + `pairs`
        pairs = with_others.sum(1) / 2
    open = lambda guess: np.flatnonzero(np.isfinite(guess) & (guess <= bound + 1e-6))
    for step, i in enumerate(order):
        rest = order[step + 1:]
        guess = (cost + now[:, rest].min(2).sum(1))[:, None] + now[:, i]                       # at least so much in the end
        guess = guess if own is None else guess + pairs[:, None]
        at = open(guess)
        if len(at) > 4 * width:
            at = at[np.argpartition(guess.ravel()[at], 4 * width)[:4 * width]]
        s, c = np.unravel_index(at, guess.shape)
        cost, picks, now, table = cost[s] + now[s, i, c], picks[s], now[s], table[s]
        picks[:, i] = c if own is None else own[table, c]
        for j in rest:
            now[:, j] += clash(i, j)[c] if own is None else clash(i, j)[picks[:, i, None], own[table]]
        guess = cost
        if own is not None:
            now[np.arange(len(s)), :, c] = np.inf
            pairs, with_others = pairs[s] - with_others[s, c], with_others[s] - both[picks[:, i, None], own[table]]
            guess = guess + pairs
        guess = guess + now[:, rest].min(2).sum(1)
        left = open(guess)
        left = left[np.argsort(guess[left], kind="stable")[:width]]
        cost, picks, now, table = cost[left], picks[left], now[left], table[left]
        if own is not None:
            pairs, with_others = pairs[left], with_others[left]
    return zip(cost, picks)
