"""Whether any set keeps every rule, and which is the clearest, for certain: a search that leaves nothing out.

compose._search() finds sets by chance. That is quick when many exist, but it cannot tell when none does. Here the colors are
put in slot by slot, and a branch is left as soon as its slots cannot be filled: colors that exclude each other are gathered in
groups, and k slots that trade places need k groups. Sorted by hue, unrelated hues fall into few groups, so that most requests
that fit nothing are settled in a few milliseconds. A set of colors is a whole number with one bit for each.
"""
import numpy as np


class Unsure(Exception):
    """The search was given up before the end."""


def _bits(row):
    return int.from_bytes(np.packbits(row, bitorder="little").tobytes(), "little")


class Exact:
    """All sets of one plan. A closest pair clearer than `cap` counts as that."""

    def __init__(self, plan, cap):
        p = plan.p
        self.plan, self.cap, self.n = plan, cap, len(p.L)
        some = next(iter(plan.tables.values()))[0] if plan.tables else np.ones((self.n, self.n), bool)
        hue = np.where(p.C < .02, 1000 + p.L, p.H)            # greys last
        self.orders = [np.argsort(hue, kind="stable"), np.argsort(-some.sum(1), kind="stable")]
        self.places = [np.argsort(o) for o in self.orders]
        self.tables, self.rows, self.even = {}, {}, {}

    def _rows(self, name, clash, least, above, order, turned):
        """For each color of the first slot, the colors that may stand in the second."""
        key = name, clash, least, above, order, turned
        if key not in self.rows:
            ok, margin = self.tables[name]
            ok = ok & (margin > least if above else margin >= least)
            if not clash:
                ok &= ~self.plan.p.clash
            o = self.orders[order]
            ok = (ok.T if turned else ok)[np.ix_(o, o)]
            packed = np.packbits(ok, axis=1, bitorder="little")
            self.rows[key] = [int.from_bytes(r.tobytes(), "little") for r in packed]
        return self.rows[key]

    def _symmetric(self, name):
        if name not in self.even:
            self.even[name] = all(np.array_equal(x, x.T) for x in self.tables[name])
        return self.even[name]

    def _groups(self, dom, rule):
        """Slots that can trade places."""
        k, left, out = len(dom), list(range(len(dom))), []
        looks = [d.tobytes() for d in dom]

        def trade(s, t):
            between = rule.get((s, t))
            return between is not None and not between[1] and self._symmetric(between[0]) and all(       # without a rule, both may have one color
                rule.get((s, u), (0, 0)) == rule.get((t, u), (0, 0)) for u in range(k) if u not in (s, t))
        while left:
            group = [left[0]]
            for t in left[1:]:
                if looks[t] == looks[group[0]] and all(trade(s, t) for s in group):
                    group.append(t)
            out.append(group)
            left = [s for s in left if s not in group]
        return out

    def find(self, dom, tables, least=1, above=False, clash=True, whole=None, nodes=((400, 400), (4000, 4000))):
        """A set whose closest pair is at least that clear (or clearer, with `above`), as one color for each slot; None if there
        is none. `clash` allows green beside purple, and `whole` says whether a whole set is allowed. The orders take turns, each
        time for more steps; then Unsure."""
        if above and least >= self.cap:
            return None
        rule = {}                                              # {(slot, slot): (table, whether it is turned)}
        for (s, t), table in tables.items():
            self.tables[id(table)] = table
            rule[s, t], rule[t, s] = (id(table), False), (id(table), not self._symmetric(id(table)))
        groups = self._groups(dom, rule)
        for limits in nodes:
            for order, limit in enumerate(limits):
                try:
                    return self._through(dom, groups, rule, least, above, clash, whole, order, limit)
                except Unsure:
                    pass
        raise Unsure

    def _through(self, dom, groups, rule, least, above, clash, whole, order, limit):
        G, first, o = len(groups), [g[0] for g in groups], self.orders[order]
        at = [[None] * G for _ in groups]                      # at[g][h][a]: what a color a in group g leaves for group h
        for g in range(G):
            for h in range(G):
                if g != h or len(groups[g]) > 1:
                    q = rule.get((first[g], first[h]) if g != h else (groups[g][0], groups[g][1]))
                    at[g][h] = q and self._rows(q[0], clash, least, above, order, q[1])
        left_to_see = [limit]

        def groups_of(D, rows, r, most):
            """The colors that must be tried: without them there are not r that go together. It ends at `most` of them."""
            tried, left, c = [], D, 0
            while left and len(tried) < most:
                c += 1
                Q = left
                while Q:
                    low = Q & -Q
                    v = low.bit_length() - 1
                    left ^= low
                    Q = (Q ^ low) & ~rows[v]
                    if c >= r:
                        tried.append(v)
            return tried

        def go(doms, need, chosen):
            left_to_see[0] -= 1
            if left_to_see[0] < 0:
                raise Unsure
            fewest, pick = None, None
            for g in range(G):
                r = need[g]
                if not r:
                    continue
                D, tried = doms[g], None
                count = D.bit_count()
                if count < r:
                    return None
                if r > 1 and at[g][g] is not None:
                    tried = groups_of(D, at[g][g], r, self.n + 1 if fewest is None else fewest)
                    count = len(tried)
                if not count:
                    return None
                if fewest is None or count < fewest:
                    fewest, pick = count, (g, tried)
            if pick is None:
                x, places = np.zeros(len(dom), int), [list(g) for g in groups]
                for g, v in chosen:
                    x[places[g].pop()] = o[v]
                return x if whole is None or whole(x) else None
            g, tried = pick
            if tried is None:
                D, tried = doms[g], []
                while D:
                    low = D & -D
                    tried.append(low.bit_length() - 1)
                    D ^= low
            doms = list(doms)
            for v in reversed(tried):
                doms[g] &= ~(1 << v)
                new = [0] * G
                for h in range(G):
                    if need[h] - (h == g):
                        new[h] = doms[h] & at[g][h][v] if at[g][h] is not None else doms[h]
                        if not new[h]:
                            break
                else:
                    less = list(need)
                    less[g] -= 1
                    found = go(new, less, [*chosen, (g, v)])
                    if found is not None:
                        return found
            return None

        return go([_bits(dom[s][o]) for s in first], [len(g) for g in groups], [])

