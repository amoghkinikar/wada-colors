"""The search behind optimize() for a set of colors: the smallest change after which every rule passes, and then a
little more room for the colors that had to change, see wider().

Each color that may move has a turn of hue, the same on every page, and a lightness and a strength for each
page. The cost is how far the colors move, and the rules are constraints: every margin must reach 1. Such
problems have many local answers, as each of two colors that are too close can become the lighter one, so
the search starts from several places and keeps the best answer. How each margin changes with each color is
measured for all colors at once, which makes this fast enough to do.
"""
import warnings
from functools import wraps

import numpy as np

from .color import _lab_to_linear, from_linear, look, rgb_to_lab, strongest

HUE_COST = 3         # a turn of hue counts this many times more than the same change in lightness
MUTE_COST = 10       # lost strength counts this many times more than other changes of the same size:
                     # otherwise grey, equally far from every hue, is the cheap way to tell colors apart
MARGINS = 1.03, 1.05, 1.08       # aim a little past each limit, so that rounding to hex codes cannot undo it, and further if it does
GOAL = 1.7           # a margin of 1 is only just enough, so in the end the colors that had to change move apart, towards
PULL = .04           # this margin for each pair, as far as that costs little: the square of what is missing counts this
                     # much against the square of how far a color moves. The closest pair then ends at about 1.5
STILL = .002         # a smaller move is only the solver's rounding: this color did not have to change
HUED = .05           # a color keeps at least this much strength, or its own if less, so its hue stays visible
GREY = .02           # weaker than this is a grey: its hue is an accident of rounding
STEP = .7            # colors of one family keep at least this share of each step in lightness between them
CUSP = .02, .07      # so far from a very strong color, in lightness and in turn, the limits of a screen are read from their table again
STARTS = 24          # starting points, besides the colors themselves
PATIENCE = 7         # so many starts in a row without a better answer end the search, or one for each color if more
SPREAD = .07         # how far, in lightness, a start lies from the best answer so far
FAR = .14            # a color that moved further looks like another one, so that the search looks for a better answer elsewhere
LEVELS = .2, .35, .5, .65, .8, .95       # lightnesses to which one color at a time is sent, past colors that it cannot cross
SENT = 6             # so many of these are tried, or one for each color if more: those that miss the least, then cost the least
STALLED = 50         # so many evaluations without a better answer end one start
NEAR = 1.6, 2.2      # only margins below this are given to the solver at first; all are checked afterwards. By turns, as
                     # which one finds the better answer differs from set to set
H = 1e-5             # the step for slopes
UNITS = .3, .5       # the solver's units: a turn of hue costs little in a pale color, but is counted as if it cost at least
                     # this much for each radian; and strength is measured in halves, as look() counts it double


def lch(lab):
    return np.stack([lab[:, 0], np.hypot(lab[:, 1], lab[:, 2]), np.arctan2(lab[:, 2], lab[:, 1])], 1)


def from_lch(lch):
    return np.stack([lch[:, 0], lch[:, 1] * np.cos(lch[:, 2]), lch[:, 1] * np.sin(lch[:, 2])], 1)


def _near_black_ok(f):
    """The search visits near-black colors, whose 0-255 values look like matplotlib's 0 to 1 to rgb_to_lab(). That
    warning is for people passing colors, not for the search."""
    @wraps(f)
    def run(*args, **options):
        with warnings.catch_warnings():
            warnings.filterwarnings("ignore", message="rgb_to_lab takes")
            return f(*args, **options)
    return run


class _Stalled(Exception):
    """One start has stopped getting better."""


class Search:
    """The colors `lab`, on the page of each of `rules`. `fixed` marks those that stay as they are, `hue` is the
    largest turn in degrees, and `families` lists the places of colors whose hues turn together and whose
    order and steps in lightness stay. `pull` is for wider()."""

    def __init__(self, lab, rules, fixed, hue, families=(), pull=0):
        self.lab, self.rules, self.fixed = lab, rules, np.asarray(fixed, bool)
        self.hue, self.families, self.pull = hue, families, pull
        self.base, self.free = lch(lab), np.flatnonzero(~self.fixed)
        self.n, self.F, self.P = len(lab), len(self.free), len(rules)
        self.over = np.maximum(0, self.base[:, 1] - .999 * strongest(self.base[:, 0], self.base[:, 2]))        # see _shades()
        self.still = self._shades(np.arange(self.n), 0, self.base[:, 0], self.base[:, 1])
        self.weak = self.base[:, 1] < GREY
        self.each = 1 + 2 * self.P                                        # numbers for one color
        turn, base, free = np.radians(np.where(self.weak, 0, hue)), self.base, self.free
        floor = np.where(self.weak, 0, np.minimum(base[:, 1], HUED))      # a blue stays a blue on every page
        bounds = [b for f in free for b in [(-turn[f], turn[f])] + [(0., 1.), (floor[f], .37)] * self.P]
        self.low, self.high = np.array(bounds, float).reshape(-1, 2).T
        self.start = np.column_stack([np.zeros(self.F)] + [base[free, i] for _ in rules for i in (0, 1)])
        # the solver works with x / unit, in which a step of one costs about the same in any direction
        self.unit = np.column_stack([1 / np.maximum(2 * HUE_COST * base[free, 1], UNITS[0])] + [np.ones(self.F), np.full(self.F, UNITS[1])] * self.P).ravel()
        self.who = np.concatenate([free, np.repeat(free, 3)])             # whose color each row is, see _slopes()
        self.seat = np.full(self.n, -1)
        self.seat[free] = np.arange(self.F)
        a, b = np.triu_indices(self.n, 1)
        moves = ~(self.fixed[a] & self.fixed[b])                          # two kept colors are left as they are
        a, b = a[moves], b[moves]
        self.a, self.b = np.where(self.fixed[a], b, a), np.where(self.fixed[a], a, b)            # `a` can always move
        self._ties(families)
        self.asked, self.margin = {}, MARGINS[0]

    def _ties(self, families):
        """What families hold, as rows on x: equal turns of hue, `same` @ x = 0, and steps in lightness that keep
        their direction and most of their size, `steps` @ x >= `least`."""
        same, steps, least = [], [], []
        row = lambda i, at, value, out: out.__setitem__(self.seat[i] * self.each + at, value) if self.seat[i] >= 0 else None
        for family in families:
            hued = [i for i in family if not self.weak[i]]
            for i, j in ((i, j) for i, j in zip(hued, hued[1:]) if not (self.fixed[i] and self.fixed[j])):
                r = np.zeros(self.F * self.each)
                row(i, 0, 1, r), row(j, 0, -1, r)
                same.append(r)
            order = sorted(family, key=lambda i: self.base[i, 0])
            for i, j in ((i, j) for i, j in zip(order, order[1:]) if not (self.fixed[i] and self.fixed[j])):       # j is lighter
                for k in range(self.P):
                    r, held = np.zeros(self.F * self.each), 0.
                    for c, sign in ((j, 1), (i, -1)):
                        row(c, 1 + 2 * k, sign, r)
                        held += sign * self.base[c, 0] * self.fixed[c]
                    steps.append(r)
                    least.append(STEP * (self.base[j, 0] - self.base[i, 0]) - held)
        blank = np.zeros((0, self.F * self.each))
        self.same, self.steps, self.least = np.array(same or blank), np.array(steps or blank), np.array(least)

    # -------------------------------------------------------- colors and what they cost

    def _shades(self, who, turn, L, C):
        """The colors `who`, turned by `turn` and given this lightness and strength, within what a screen shows. A pure
        blue or yellow is a little stronger than strongest() can tell from its table, so near its own place it may be."""
        L, hue = np.clip(L, 0, 1), self.base[who, 2] + turn
        near = np.maximum(0, 1 - abs(L - self.base[who, 0]) / CUSP[0] - abs(turn) / CUSP[1])
        C = np.clip(C, 0, .999 * strongest(L, hue) + self.over[who] * near)
        return from_linear(_lab_to_linear(from_lch(np.stack([L, C, hue], 1))))

    def colors(self, x):
        """All colors on each page, 0 to 255."""
        x, out = x.reshape(self.F, self.each), []
        for k in range(self.P):
            rgb = self.still.copy()
            rgb[self.free] = self._shades(self.free, x[:, 0], x[:, 1 + 2 * k], x[:, 2 + 2 * k])
            out.append(rgb)
        return out

    @_near_black_ok
    def far(self, who, rgb):
        """How far each color is from where it was; a turn of hue counts more."""
        new = rgb_to_lab(rgb)
        arc = (lch(new)[:, 2] - self.base[who, 2] + np.pi) % (2 * np.pi) - np.pi
        return np.hypot(np.linalg.norm(look(new) - look(self.lab[who]), axis=1), (HUE_COST - 1) * 2 * self.base[who, 1] * abs(arc))

    def _cost(self, who, rgb, tint):
        """What each color's move costs. Strength lost counts more; so does strength that a grey gains, as the
        hue it has is an accident of rounding, unless `tint` allows it."""
        gained = lch(rgb_to_lab(rgb))[:, 1] - self.base[who, 1]
        paid = np.where(gained < 0, True, self.weak[who] & (not tint))
        return self.far(who, rgb) ** 2 + (MUTE_COST - 1) * np.where(paid, 2 * gained, 0) ** 2         # look units

    def _slopes(self, x, tint):
        """(cost, its slopes, margins, their slopes) at x. Each free color is tried three more times on each page:
        turned, lighter or darker, and quieter by a hair."""
        X, F = x.reshape(self.F, self.each), self.F
        cost, dcost, margins, slopes = 0., np.zeros(len(x)), [], []
        for k, rules in enumerate(self.rules):
            now = np.column_stack([X[:, 0], X[:, 1 + 2 * k], X[:, 2 + 2 * k]])
            tried = np.repeat(now, 3, 0)
            step = np.column_stack([np.full(F, H), np.where(now[:, 1] > .5, -H, H), np.where(now[:, 2] > 2 * H, -H, H)]).ravel()
            tried[np.arange(3 * F), np.tile([0, 1, 2], F)] += step
            rgb = self.still.copy()
            rows = self._shades(self.who, *np.concatenate([now, tried]).T)
            rgb[self.free] = rows[:F]
            place = (np.repeat(np.arange(F), 3) * self.each + np.tile([0, 1 + 2 * k, 2 + 2 * k], F))    # of each try in x
            paid = self._cost(self.who, rows, tint)
            cost += paid[:F].sum()
            np.add.at(dcost, place, (paid[F:] - np.repeat(paid[:F], 3)) / step)
            sa, sb = self.seat[self.a], self.seat[self.b]
            for m in rules.pairs(rgb, rows, self.who, split=True).values():
                ok = np.isfinite(m[sa, self.b])
                if not ok.any():
                    continue
                a, b, sat, sbt = self.a[ok], self.b[ok], sa[ok], sb[ok]
                base, J = m[sat, b], np.zeros((ok.sum(), len(x)))
                r = np.arange(len(a))
                for p in range(3):
                    t = 3 * sat + p
                    J[r, place[t]] += (m[F + t, b] - base) / step[t]
                    also = sbt >= 0
                    t = 3 * sbt[also] + p
                    J[r[also], place[t]] += (m[F + t, a[also]] - base[also]) / step[t]
                if self.pull:
                    gap = np.maximum(0, GOAL - base)
                    cost += self.pull * (gap ** 2).sum()
                    dcost -= 2 * self.pull * gap @ J
                margins.append(base)
                slopes.append(J)
            for m in rules.singles(rows, False, self.who, split=True).values():
                ok = np.flatnonzero(np.isfinite(m[:F]))
                if not len(ok):
                    continue
                J = np.zeros((len(ok), len(x)))
                for p in range(3):
                    J[np.arange(len(ok)), place[3 * ok + p]] = (m[F + 3 * ok + p] - m[ok]) / step[3 * ok + p]
                margins.append(m[ok])
                slopes.append(J)
        if not margins:
            return cost, dcost, np.ones(1) * 9, np.zeros((1, len(x)))
        return cost, dcost, np.concatenate(margins), np.concatenate(slopes)

    def at(self, x, tint=False):
        """_slopes() at x, remembered for the last place: the solver asks for its parts one by one."""
        key = x.tobytes(), tint
        if self.asked.get("key") != key:
            self.asked = {"key": key, "is": self._slopes(x, tint)}
        return self.asked["is"]

    def passes(self, x):
        """Whether every rule passes with the colors rounded to hex codes."""
        for rules, rgb in zip(self.rules, self.colors(x)):
            rgb = rgb.round()
            if any((m[self.a, self.b] < 1).any() for m in rules.pairs(rgb).values()) or any(
                    (m[self.free] < 1).any() for m in rules.singles(rgb, report=False).values()):
                return False
        return True

    def moved(self, x):
        """How far each color moved, on the page where it moved most."""
        return np.max([self.far(np.arange(self.n), rgb) for rgb in self.colors(x)], 0)

    # -------------------------------------------------------- the search

    def short(self, x, tint=False):
        """How much is missing in all, 0 if every rule passes, also once rounded to hex codes, and the families hold."""
        out = np.maximum(0, self.margin - 1e-3 - self.at(x, tint)[2]).sum()
        if len(self.steps):
            out += np.maximum(0, self.least - self.steps @ x - 1e-6).sum()
        if len(self.same):
            out += np.maximum(0, abs(self.same @ x) - 1e-6).sum()
        return float(out)

    def rank(self, x, tint=False):
        return self.short(x, tint), float(self.at(x, tint)[0])

    def _descend(self, x, tint, near=NEAR[0]):
        """The local answer reached from x, as (rank, x)."""
        from scipy.optimize import minimize
        best, since = [(np.inf, np.inf), x], [0]

        def seen(x):
            got = self.at(x, tint)
            if got is not seen.last:                                      # a new place
                seen.last, rank = got, self.rank(x, tint)
                if rank[0] < best[0][0] - 1e-4 or rank[0] <= best[0][0] and rank[1] < best[0][1] * (1 - 1e-4):
                    since[0] = 0
                since[0] += 1
                if rank < best[0]:
                    best[:] = rank, x.copy()
                if since[0] > STALLED:
                    raise _Stalled
            return got
        seen.last = None
        near = np.flatnonzero(self.at(x, tint)[2] < near)
        unit = self.unit
        for _ in range(4):
            held = [{"type": "ineq", "fun": lambda y: seen(y * unit)[2][near] - self.margin,
                     "jac": lambda y: seen(y * unit)[3][near] * unit}] if len(near) else []
            if len(self.steps):
                held.append({"type": "ineq", "fun": lambda y: self.steps @ (y * unit) - self.least, "jac": lambda y: self.steps * unit})
            if len(self.same):
                held.append({"type": "eq", "fun": lambda y: self.same @ (y * unit), "jac": lambda y: self.same * unit})
            try:
                x = unit * minimize(lambda y: seen(y * unit)[0], x / unit, jac=lambda y: seen(y * unit)[1] * unit, method="SLSQP",
                                    constraints=held, bounds=np.column_stack([self.low / unit, self.high / unit]),
                                    options={"maxiter": 200, "ftol": 1e-7}).x
                x = np.clip(x, self.low, self.high)
                seen(x)
            except _Stalled:
                x = best[1]
            since[0] = 0
            missed = np.setdiff1d(np.flatnonzero(self.at(x, tint)[2] < self.margin - 1e-3), near)
            if not len(missed):
                break
            near = np.union1d(near, missed)
        return tuple(best)

    def _starts(self, best):
        """Places to start from, one after the other: the lightnesses spread out, keeping their order, and the best
        answer so far with each color made lighter or darker. `best` says what that is."""
        rng = np.random.default_rng(0)
        order = np.argsort(self.base[self.free, 0])
        for t in range(STARTS):
            x = self.start.copy()
            if self.F == 1:                                               # one color: from dark to light, as the search
                x[:, 1::2] = (t + .5) / STARTS                            # cannot step over a kept color on its way
            elif t % 2:
                spread = np.empty(self.F)
                spread[order] = np.linspace(rng.uniform(0, .25), rng.uniform(.75, 1), self.F)
                mix = rng.uniform(.1, 1)
                x[:, 1::2] = (1 - mix) * x[:, 1::2] + mix * spread[:, None]
            else:
                x = best().reshape(self.F, self.each).copy()
                x[:, 1::2] = np.clip(x[:, 1::2] + rng.normal(0, SPREAD, (self.F, 1)), .02, .98)
            yield np.clip(x.ravel(), self.low, self.high)

    def _alone(self, tint):
        """Starts for several pages: the answer of each page by itself, put together. Only the hues link the pages, and
        each page is a much smaller problem."""
        parts = [Search(self.lab, [rules], self.fixed, self.hue, self.families).run(tint)[1].reshape(self.F, 3) for rules in self.rules]
        for turn in [np.mean([p[:, 0] for p in parts], 0)] + [p[:, 0] for p in parts]:
            yield np.column_stack([turn] + [p[:, 1:] for p in parts]).ravel()

    def _sent(self, tint):
        """Starts with one color made much lighter or darker and the others as they were. The solver moves in small
        steps, so it cannot take a yellow past a red that stays, though the brown beyond may be the only answer."""
        out = []
        for i in range(self.F):
            for k in range(self.P):
                for level in LEVELS:
                    if abs(level - self.start[i, 1 + 2 * k]) > SPREAD:
                        x = self.start.copy()
                        x[i, 1 + 2 * k] = level
                        out.append(x.ravel())
        return sorted(out, key=lambda x: self.rank(x, tint))[:max(SENT, self.F)]

    def _home(self, best, tint):
        """The best answer, with one color after the other put back to where it was: some moved only on the way there."""
        for i in np.argsort(-self.moved(best[1])[self.free]):
            x = best[1].reshape(self.F, self.each).copy()
            x[i] = self.start[i]
            best = min(best, self._descend(x.ravel(), tint), key=lambda b: b[0])
        return best

    def run(self, tint=False, thorough=True, first=None):
        """The best answer found, as ((what is missing, cost), x). Not `thorough`: only from the colors themselves and
        from `first`, an answer of a problem like this one."""
        best = min((self._descend(x, tint, near) for x, near in [(self.start.ravel(), NEAR[0]), (self.start.ravel(), NEAR[1])]
                    + ([(np.clip(first, self.low, self.high), NEAR[0])] if first is not None else [])), key=lambda b: b[0])
        if not thorough:
            return self._settle(best, tint)
        idle = 0
        for t, x in enumerate(self._starts(lambda: best[1])):
            got = self._descend(x, tint, NEAR[t % 4 > 1])
            better = got[0][0] < best[0][0] or got[0][0] == best[0][0] and got[0][1] < best[0][1] * .995
            idle = 0 if better else idle + 1
            best = min(best, got, key=lambda b: b[0])
            if idle >= max(PATIENCE, self.F) and self.F > 1 and not best[0][0]:
                break
        if self.F > 1 and (best[0][0] or self.moved(best[1]).max() > FAR):      # a poor answer: look further away
            for x in [*(self._alone(tint) if self.P > 1 else ()), *self._sent(tint)]:
                best = min(best, self._descend(x, tint), key=lambda b: b[0])
            best = self._home(best, tint)
        return self._settle(best, tint)

    def _settle(self, best, tint):
        """The same answer, a little further past the limits if rounding to hex codes breaks a rule."""
        if best[0][0] or self.passes(best[1]):
            return best
        for self.margin in MARGINS[1:]:
            got = self._descend(best[1], tint)
            if self.passes(got[1]):
                break
        self.margin = MARGINS[0]
        return got if self.passes(got[1]) else best


def _groups(search, families):
    """The colors that may move, in groups that do not affect each other: a text is compared with other texts only,
    so it is found by itself."""
    rgbs = search.colors(search.start.ravel())
    linked = np.any([np.isfinite(m) for r, rgb in zip(search.rules, rgbs) for m in r.pairs(rgb).values()], 0)
    for family in families:
        linked[np.ix_(family, family)] = True
    linked[search.fixed] = linked[:, search.fixed] = False
    left, out = set(search.free.tolist()), []
    while left:
        group, new = set(), {left.pop()}
        while new:
            group |= new
            new = set(np.flatnonzero(linked[sorted(new)].any(0)).tolist()) - group
        left -= group
        out.append(sorted(group))
    return out


@_near_black_ok
def closest(lab, rules, fixed, hue, families=(), thorough=True, first=None):
    """(search, x) for the smallest change found after which the colors that are not `fixed` pass, or come closest to
    it. `first` is an answer for all colors, one row each, to start from as well."""
    search = Search(lab, rules, fixed, hue, families)
    if not search.F or search.passes(search.start.ravel()):
        return search, search.start.ravel()
    out = search.start.copy()
    for group in _groups(search, families):
        part = Search(lab, rules, ~np.isin(np.arange(search.n), group), hue, families)
        x = part.start.ravel()
        if part.passes(x):
            continue
        here = None if first is None else first[part.free].ravel()
        x = part.run(False, thorough, here)[1]
        if part.weak[part.free].any() and not part.passes(x):             # a grey becomes a color only if nothing else passes
            tinted = part.run(True, thorough, here)[1]
            x = tinted if part.passes(tinted) else x
        out[search.seat[part.free]] = x.reshape(part.F, part.each)
    return search, out.ravel()


@_near_black_ok
def wider(lab, rules, fixed, hue, families, search, x):
    """The answer `x` of closest() or fewest(), with more room between the colors that it changed and all others, see GOAL.
    What it left as it was stays."""
    part = Search(lab, rules, np.asarray(fixed, bool) | (search.moved(x) < STILL), hue, families, PULL)
    if not part.F or not search.passes(x):
        return x
    at, out = search.seat[part.free], search.start.copy()
    tinted = any((lch(rgb_to_lab(rgb))[part.weak & ~part.fixed, 1] > GREY).any() for rgb in search.colors(x))
    out[at] = part.run(tinted, False, x.reshape(out.shape)[at].ravel())[1].reshape(part.F, part.each)
    return out.ravel() if search.passes(out.ravel()) else x


TRIES = 40           # combinations of colors tried in the end, for one that is smaller still
FURTHER = 1.5        # with fewer colors changed, each may move this many times further than before


@_near_black_ok
def fewest(lab, rules, fixed, hue, families, search, x, clear):
    """closest() with as few colors changed as it can find, from its answer `x` with all of them free to move. No color
    then moves further than `clear`, or than FURTHER times what the furthest moved before."""
    from itertools import combinations
    n, fixed = search.n, np.asarray(fixed, bool)
    if not search.F or not search.passes(x):
        return search, x
    rows = np.zeros((n, search.each))
    rows[:, 1:] = np.tile(search.base[:, :2], search.P)
    rows[search.free] = x.reshape(search.F, search.each)
    moved = search.moved(x)
    cap = max(clear, FURTHER * moved.max())
    clash, must = np.zeros((n, n), bool), np.zeros(n, bool)               # what fails as the colors were given
    for r, rgb in zip(rules, search.colors(search.start.ravel())):
        clash |= np.any([m < 1 for m in r.pairs(rgb.round()).values()], 0)
        must |= np.any([m < 1 for m in r.singles(rgb.round(), report=False).values()] or [must], 0)
    clash[np.ix_(fixed, fixed)] = False
    np.fill_diagonal(clash, False)
    must &= ~fixed

    def attempt(may, thorough=False):
        """The answer when only `may` may change, or None if it does not pass or a color moves too far."""
        still = np.setdiff1d(np.arange(n), may)
        if must[still].any() or clash[np.ix_(still, still)].any():        # what fails now would still fail
            return None
        s, got = closest(lab, rules, ~np.isin(np.arange(n), may), hue, families, thorough, rows)
        far = s.moved(got)
        return (s, got, (far ** 2).sum()) if s.passes(got) and far.max() <= cap else None

    may, best = list(search.free), (search, x)
    for i in np.argsort(moved):                                           # give up the smallest changes first
        if i in may and (got := attempt([j for j in may if j != i])):
            may.remove(i)
            best = got[:2]
    left, found = TRIES, None
    for size in range(max(1, must.sum()), len(may)):
        for some in sorted(combinations(search.free, size), key=lambda c: -moved[list(c)].sum()) if size <= 4 else ():
            still = np.setdiff1d(np.arange(n), some)
            if must[still].any() or clash[np.ix_(still, still)].any():
                continue
            if left == 0:
                break
            left -= 1
            if (got := attempt(list(some))) and (found is None or got[2] < found[2]):
                may, found = list(some), got
        if found or left == 0:
            break
    best = found[:2] if found else best
    if len(may) < search.F and (last := attempt(may, thorough=True)):
        best = last[:2]
    return best
