"""match(): Wada's colors that come closest to yours, one by one or from whole combinations of his."""
import sys
import warnings
from itertools import combinations, permutations

import numpy as np

sys.path.insert(0, ".")
import wada  # noqa: E402
from wada.aims import DISTINCT  # noqa: E402
from wada.color import change, from_hex, hex_to_lab, look  # noqa: E402
from wada.sets import _rules  # noqa: E402

RAINBOW = {"red": "#e40303", "orange": "#ff8c00", "yellow": "#ffed00", "green": "#008026", "blue": "#004dff", "violet": "#750787"}
TRANS = ["#5bcefa", "#f5a9b8", "#ffffff", "#f5a9b8", "#5bcefa"]
POOL = list(wada.colors.values())
PLACE = {h: k for k, h in enumerate(POOL)}
MARGIN = np.min(list(_rules("#ffffff", "any", False, True, None, None, None, len(POOL)).pairs(np.array([from_hex(h) for h in POOL])).values()), 0)
sys_match = sys.modules["wada.match"]


def _cost(given, picks, whole=False):
    """What match() keeps low, computed on its own for sets of places in the pool, (sets, colors); infinite if one fails.
    In sets from combinations, the steps between the colors count as well."""
    ours, his = hex_to_lab(given), hex_to_lab(POOL)
    far = change(ours, his)
    cost = sum(far[i, picks[:, i]] ** sys_match.POWER for i in range(len(given)))
    for i, j in combinations(range(len(given)), 2):
        a, b = picks[:, i], picks[:, j]
        m = MARGIN[a, b]
        cost = cost + np.where(m < 1, np.inf, sys_match.PULL * np.maximum(0, sys_match.GOAL - m) ** 2)
        if whole:
            step = np.linalg.norm(look(his[a]) - look(his[b]), axis=1) - np.linalg.norm(look(ours[i]) - look(ours[j]))
            cost = cost + sys_match.STEPS / (len(given) - 1) * abs(step) ** sys_match.POWER
    return cost


def _cost_of(given, p, whole=False):
    values = lambda s: list(s.values()) if isinstance(s, dict) else list(s)
    return _cost(values(given), np.array([[PLACE[h] for h in values(p)]]), whole)[0]


def _some(rng, n):
    return ["#%02x%02x%02x" % tuple(rng.integers(0, 256, 3)) for _ in range(n)]


def test_one_by_one():
    p = wada.match(RAINBOW)
    assert list(p) == list(RAINBOW) and all(wada.check(p).values()) and p.broken == [] and p.combinations == p.spare == {}
    assert list(p.names.values()) == ["Spectrum Red", "Yellow Orange", "Yellow", "Dull Viridian Green", "Blue", "Red Violet"]
    assert all(wada.colors[p.names[k]] == h for k, h in p.items())
    assert p.changes[4].startswith("blue: #004dff -> Blue #006eb8 (") and 0 < p.moved["yellow"] < .1 < p.moved["blue"]
    p = wada.match(list(RAINBOW.values()))                                          # a list gives a list
    assert isinstance(p, list) and p.names[0] == "Spectrum Red" and set(p.moved) == set(range(6))
    assert wada.match("crimson").names == ["Carmine"]                               # and one color a list of one
    assert dict(wada.match(wada.get(154))) == dict(zip(wada.get(154).names, wada.get(154).colors))       # his own stay


def test_known_palettes():
    for name in ("tab10", "Set1", "Set2", "Dark2", "Accent", "Paired"):
        for use in ("areas", "lines"):
            p = wada.match(name, use=use)
            assert all(wada.check(p, use=use).values()) and max(p.moved.values()) < .25, (name, use)       # a list it gave is a set


def test_nothing_is_closer():
    """Against every pair and every triple of his colors, and every combination or pair of combinations."""
    rng, P = np.random.default_rng(3), len(POOL)
    whole = {n: [[PLACE[h] for h in c.colors] for c in wada.combinations.values() if len(c.colors) == n] for n in (2, 3, 4)}
    twos = np.array([a + b for a, b in combinations(whole[2], 2) if len({*a, *b}) == 4])
    together = np.zeros((P, P), bool)                                               # two colors of one combination
    for c in (c for n in whole for c in whole[n]):
        together[np.ix_(c, c)] = True
    for _ in range(1):
        for n in (2, 3):
            given = _some(rng, n)
            every = np.stack(np.meshgrid(*[np.arange(P)] * n, indexing="ij"), -1).reshape(-1, n)
            assert abs(_cost_of(given, wada.match(given)) - _cost(given, every).min()) < 1e-5
        spare = every[together[every[:, 0], every[:, 1]] | together[every[:, 0], every[:, 2]] | together[every[:, 1], every[:, 2]]]
        p = wada.match(given, combinations=2, spare=True)                           # three colors that two combinations have
        assert abs(_cost_of(given, p, True) - _cost(given, spare, True).min()) < 1e-5
        for n in (2, 3, 4):
            given = _some(rng, n)
            every = np.array([p for c in whole[n] for p in permutations(c)])
            p = wada.match(given, combinations=True, strict=False)
            assert abs(_cost_of(given, p, True) - _cost(given, every, True).min()) < 1e-5 or p.broken
        every = np.concatenate([every] + [twos[:, list(o)] for o in permutations(range(4))])                # from two as well
        p = wada.match(given, combinations=2)
        assert _cost_of(given, p, True) < _cost(given, every, True).min() + 1e-5


def test_whole_combinations():
    p = wada.match(RAINBOW, combinations=True)
    assert set(p.combinations) == {53, 333} and p.broken == [] and p.spare == {}
    assert set(p.names.values()) == {n for names in p.combinations.values() for n in names}                 # every color is used
    few = wada.match(RAINBOW, combinations=3, count=6)
    assert [len(q) for q in few] == [6] * 6 and len({frozenset(q.values()) for q in few}) == 6
    # the best one keeps the steps from red to green
    steps = lambda s: np.linalg.norm(np.diff(look(hex_to_lab(list(s))), axis=0), axis=1)[:3]
    assert all(abs(steps(few[0].values()) - steps(RAINBOW.values())).max() < abs(steps(q.values()) - steps(RAINBOW.values())).max()
               for q in few[1:])
    for q in few:
        assert set(q.values()) == {h for k in q.combinations for h in wada.get(k).colors} and all(wada.check(q).values())


def test_colors_to_spare():
    for given, most in ((RAINBOW, 2), (["#ff218c", "#ffd800", "#21b1ff"], 1), (["#004dff"], 1), (list(RAINBOW.values())[:5], 3)):
        p = wada.match(given, combinations=most, spare=True)
        have = {h for k in p.combinations for h in wada.get(k).colors}
        mine = list(p.values()) if isinstance(p, dict) else p
        assert set(mine) <= have and set(p.spare.values()) == have - set(mine) and len(p.combinations) <= most
        if len(given) > 1:
            q = wada.match(given, combinations=most, strict=False)
            assert _cost_of(given, p, True) <= _cost_of(given, q, True) + 1e-5
    assert wada.match(["#004dff"], combinations=True, spare=True) == wada.match(["#004dff"])
    hard = ["#8dbe3c", "#d1be76", "#7a93c2", "#e0281a", "#60a870", "#2e3d66", "#9c623e", "#2374f3"]
    sets = wada.match(hard, combinations=3, count=4, spare=True, use="areas")       # the second one was once left out
    assert [set(p.combinations) for p in sets[:2]] == [{141, 188, 257}] * 2


def test_all_that_are_nearly_as_close():
    import matplotlib.pyplot as plt
    values = lambda p: list(p.values()) if isinstance(p, dict) else list(p)
    for given, most in ((RAINBOW, 2), (TRANS, True), (["#004dff", "#ff8c00"], False)):
        sets = wada.match(given, combinations=most, count="all")
        assert sets[0] == wada.match(given, combinations=most) and not any(p.broken for p in sets)
        far = [np.mean(list(dict(zip(values(given), p.moved.values())).values())) for p in sets]        # equal colors count once
        assert len(sets) <= sys_match.MANY and max(far) <= far[0] + sys_match.NEAR + .001
        seen = [look(hex_to_lab(values(p))) for p in sets]
        assert all(np.linalg.norm(a - b, axis=1).max() >= DISTINCT for a, b in combinations(seen, 2))   # each looks different
        words = [t.get_text() for t in wada.show(sets).axes[0].texts]                                   # and is there to look at
        assert words[0] == "yours" and [w for w in words if w.isdigit()] == [str(k) for k in range(len(sets))]
        assert all("no. " + " + ".join(map(str, p.combinations)) in words for p in sets if p.combinations)
        plt.close("all")


def test_keep():
    p = wada.match({"White": "#ffffff", "Black": "#000000", "Purple": "#800080", "Grey": "#a3a3a3"}, combinations=True,
                   keep=["White", "Black"])
    assert p["White"] == "#ffffff" and p["Black"] == "#000000" and p.names["Black"] == "#000000" and p.names["White"] == "White"
    assert p.moved["Black"] == 0 and len(p.combinations) == 1 and all(wada.check(p).values())
    assert wada.match(["#ff0000", "#0000ff"], keep=[0, 1]) == ["#ff0000", "#0000ff"]
    assert wada.match(["#ff0000", "#0000ff"], keep="#0000ff")[1] == "#0000ff"


def test_what_is_drawn():
    given = {"Text": "#777777", "Line": "#ffd800", "Other": "#21b1ff"}
    use = {"Text": "text", "rest": "lines"}
    p = wada.match(given, use=use)
    assert all(wada.check(p, use=use).values()) and not all(wada.check(wada.match(given), use=use).values())
    pages = ["white", "#191919"]                                                    # one set that works on both
    p = wada.match(given, use="lines", background=pages)
    assert p.broken == [] and all(all(c.values()) for c in wada.check(p, use="lines", background=pages).values())
    for asked in (dict(grey=True, contrast=3), dict(avoid="viridis", use="lines"), dict(colorblind=False)):
        assert all(wada.check(wada.match(given, **asked), **asked).values()), asked


def test_if_no_set_passes():
    def said(*args, **kw):
        with warnings.catch_warnings(record=True) as w:
            warnings.simplefilter("always")
            p = wada.match(*args, **kw)
        return p, " ".join(str(x.message) for x in w)
    p, text = said(RAINBOW, use="text", contrast=7, background="#777777")
    assert p.broken == [r for r, ok in wada.check(p, use="text", contrast=7, background="#777777").items() if not ok]
    assert "optimize()" in text and "fewer colors" not in text
    p, text = said(["#ff0000", "#fe0000", "#0000ff"], keep=[0, 1])
    assert "`keep`" in text and p[:2] == ["#ff0000", "#fe0000"]
    p, text = said([wada.tint("#1f3f8f", s) for s in np.linspace(.1, 1, 12)], use="lines", grey=True)
    assert p.broken and "fewer colors" in text and len(p) == 12
    assert said([wada.tint("#1f3f8f", s) for s in np.linspace(.1, 1, 12)], use="lines", grey=True, strict=False)[1] == ""


def test_mistakes_are_explained():
    import matplotlib.pyplot as plt
    six = list(RAINBOW.values())
    fig, ax = plt.subplots()
    for k, c in enumerate(("tab:blue", "tab:green", "tab:red")):
        ax.plot([0, 1], [k, k + 1], color=c, label=f"line {k}")
    try:
        wada.match(fig)
        assert False
    except ValueError as e:                                                         # the call that it recommends works
        p = eval("wada." + str(e).split("figure: ")[1], {"wada": wada, "fig": fig})
        assert not p.broken and {"line 0", "line 1", "line 2"} <= set(p)
    for call, word in ((lambda: wada.match("viridis"), "at most 20"),
                       (lambda: wada.match(six, count=0), "count is"), (lambda: wada.match(six, count=True), "count is"),
                       (lambda: wada.match(six, count="every"), 'or "all"'),
                       (lambda: wada.match(six, combinations=1), "at least 2"), (lambda: wada.match(six, combinations=4), "from 1 to 3"),
                       (lambda: wada.match("tab20", combinations=True), "at most 3 together"), (lambda: wada.match(six, spare=True), "goes with"),
                       (lambda: wada.match("red", combinations=True), "find(include="), (lambda: wada.match(six, keep="green"), "not in the set")):
        try:
            call()
            assert False, word
        except ValueError as e:
            assert word in str(e), (word, str(e))
    plt.close("all")


if __name__ == "__main__":
    for name, test in list(globals().items()):
        if name.startswith("test_"):
            test()
            print("ok  ", name)
