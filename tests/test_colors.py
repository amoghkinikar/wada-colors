"""One reader for colors: every function takes a color in every form, and gives the same answer for each."""
import sys
import tempfile
import warnings
from pathlib import Path

import matplotlib as mpl
import numpy as np

sys.path.insert(0, ".")
import wada  # noqa: E402
from wada import compose, library  # noqa: E402

RED = "#d62728"
FORMS = {"capitals": "#D62728", "tuple": (214 / 255, 39 / 255, 40 / 255), "list": [214 / 255, 39 / 255, 40 / 255],
         "array": np.array([214, 39, 40]) / 255, "with alpha": (214 / 255, 39 / 255, 40 / 255, 1.), "#rrggbbaa": "#d62728ff",
         "rgb()": "rgb(214, 39, 40)", "matplotlib": "tab:red"}
INK = {"hex": "#191970", "tuple": (25 / 255, 25 / 255, 112 / 255), "array": np.array([25, 25, 112]) / 255,
       "matplotlib": "midnightblue"}                                                    # a page must be dark or light
BLUE, GREEN = "#1f3f8f", "#2e9d4f"
Z = np.random.default_rng(0).random((12, 12))


def sets(*a, **k):
    return [c.colors for c in wada.suggest(*a, count=2, **k)]


def plan(families, **k):
    return wada.palette(families, room=0, **k).colors


def judged(*a, **k):
    out = wada.check(*a, **k)
    return dict(out), out.worst


PLACES = {                                  # every argument that takes a color; a new one belongs here too
    "color": lambda c: wada.color(c),
    "colors near": lambda c: wada.colors(near=c),
    "distinct include": lambda c: wada.distinct(4, include=c),
    "distinct include, several": lambda c: wada.distinct(4, include=[c, BLUE]),
    "use": lambda c: wada.use([c, BLUE]),
    "show": lambda c: [line.get_color() for line in wada.show([c, BLUE]).axes[0].lines],
    "colormap": lambda c: wada.colormap("sequential", c, strict=False),
    "colormap, group": lambda c: wada.colormap("sequential", [c, "Carmine"], strict=False),
    "colormap, two sides": lambda c: wada.colormap("diverging", c, BLUE, strict=False),
    "heatmap": lambda c: wada.heatmap(Z, c, strict=False)["cmap"],
    "heatmap avoid": lambda c: wada.heatmap(Z, avoid=c)["cmap"],
    "heatmap avoid, one in a list": lambda c: wada.heatmap(Z, avoid=[c])["cmap"],
    "heatmap avoid, several": lambda c: wada.heatmap(Z, avoid=[c, BLUE, c])["cmap"],
    "heatmap avoid, by name": lambda c: wada.heatmap(Z, avoid={"A": c})["cmap"],
    "heatmap cmap": lambda c: wada.heatmap(Z, cmap=[c, "#ffffff"])["cmap"],
    "heatmap missing": lambda c: wada.heatmap(Z, missing=c)["cmap"].get_bad(),
    "sweep": lambda c: wada.sweep([1, 2, 3], c, strict=False).colors,
    "sweep avoid": lambda c: wada.sweep([1, 2, 3], avoid=c, strict=False).colors,
    "suggest include": lambda c: sets(3, include=c),
    "suggest subset": lambda c: sets([c, 1]),
    "suggest subset, several": lambda c: sets([[c, BLUE], 1]),
    "suggest shades": lambda c: sets([("shades", 2, c), 1], colors={0: "near", "rest": "wada"}),
    "suggest by name": lambda c: sets({"A": c, "B": 1}),
    "suggest avoid": lambda c: sets(2, avoid=[c, BLUE]),
    "suggest colors": lambda c: sets(2, colors=[c, BLUE, GREEN]),
    "palette": lambda c: plan({"A": c, "B": 1}),
    "palette, several": lambda c: plan({"A": [c, BLUE], "B": 1}),
    "palette, members": lambda c: plan({"A": {"x": c, "y": BLUE}, "B": 1}),
    "palette start": lambda c: plan({"A": 2, "B": 1}, start={"A": c}),
    "palette avoid": lambda c: plan({"A": 1, "B": 1}, avoid=c),
    "palette colors": lambda c: plan({"A": 1, "B": 1}, colors=[c, BLUE, GREEN]),
    "check": lambda c: judged({"A": c, "B": BLUE}),
    "check, list": lambda c: [m[-1] for m in judged([c, BLUE], "categorical")[1].values()],
    "check avoid": lambda c: judged({"B": BLUE}, avoid=[c, GREEN]),
    "optimize": lambda c: wada.optimize({"A": c, "B": BLUE}, strict=False),
    "optimize keep": lambda c: wada.optimize([RED, "#e02030"], "categorical", keep=c, strict=False),
    "optimize avoid": lambda c: wada.optimize({"B": BLUE}, avoid=c, strict=False),
    "lightness": lambda c: wada.lightness(c),
    "lightness, several": lambda c: wada.lightness([c, BLUE]),
    "text_color": lambda c: wada.text_color(c),
    "text_color dark": lambda c: wada.text_color("#f5f5f5", dark=c),
    "text_color light": lambda c: wada.text_color("#05050a", light=c),
    "tint": lambda c: wada.tint(c),
    "tint, a share": lambda c: wada.tint([c, BLUE], .5),
    "tint among": lambda c: wada.tint(BLUE, among=c),
    "tint among, several": lambda c: wada.tint(BLUE, among={"A": c}),
}
PAGES = {
    "distinct": lambda c: wada.distinct(3, background=c),
    "find": lambda c: [s.id for s in wada.find("categorical", background=c)],
    "cmap of a combination": lambda c: wada.get(1).cmap("diverging", background=c, strict=False),
    "colormap": lambda c: wada.colormap("sequential", background=c, strict=False),
    "heatmap": lambda c: wada.heatmap(Z, background=c, strict=False)["cmap"],
    "sweep": lambda c: wada.sweep([1, 2, 3], background=c, strict=False).colors,
    "suggest": lambda c: sets(2, background=c),
    "palette": lambda c: plan({"A": 1}, background=c),
    "check": lambda c: judged({"B": "#f2c200"}, background=c),
    "check, several pages": lambda c: list(wada.check({"B": "#f2c200"}, background=[c, "white"]).values()),
    "tint": lambda c: wada.tint(BLUE, .5, background=c),
}


def same(a, b):
    if isinstance(a, mpl.colors.Colormap):
        a, b = (m(np.linspace(0, 1, 32)) for m in (a, b))
    return np.allclose(a, b) if isinstance(a, np.ndarray) else a == b


def quiet(call, *a):
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        return call(*a)


def error(call):
    try:
        quiet(call)
    except ValueError as e:
        return str(e)
    raise AssertionError("no error")


def test_every_place_takes_every_form():
    import matplotlib.pyplot as plt
    turn = list(FORMS)
    for k, (place, call) in enumerate(PLACES.items()):
        want = quiet(call, RED)
        for form in {"tuple", turn[k % len(turn)]}:
            assert same(want, quiet(call, FORMS[form])), (place, form)
        plt.close("all")
    mpl.rcdefaults()
    for place, call in PAGES.items():
        want = quiet(call, INK["hex"])
        for form, c in list(INK.items())[1:]:
            assert same(want, quiet(call, c)), (place, form)


def test_one_color():
    for form, c in FORMS.items():
        assert wada.color(c) == RED, form
    assert wada.color("Scarlet") == wada.color("scarlet") == wada.color(" SCARLET ") == "#aa2e31"
    assert wada.color("blue") == wada.colors["Blue"] != "#0000ff"                       # his names come first
    assert wada.color("0.5") == "#808080" and wada.color("#f00") == "#ff0000"
    assert wada.color("C1") == mpl.colors.to_hex("C1")
    for c, word in (("Scarlett", "Similar: Scarlet"), ("#12345", "3 or 6 digits"), ((214, 39, 40), "rgb(214, 39, 40)"),
                    ("none", "draws nothing"), ((.1, .2), "not a color"), (None, "not a color"), (5, "not a color"),
                    ("rgb(300, 0, 0)", "0 to 1"), ((float("nan"), 0, 0), "0 to 1")):
        assert word in error(lambda: wada.color(c)), c
    assert "'#191919'" in error(lambda: wada.suggest(2, background="not a color"))
    with warnings.catch_warnings(record=True) as w:
        warnings.simplefilter("always")
        assert wada.color((*FORMS["tuple"], .5)) == RED and "see-through" in str(w[0].message)


def test_wadas_own():
    """Where only his colors will do, they can be written in any form, and others are refused by name."""
    h = wada.colors["Blue"]
    for c in ("Blue", h.upper(), mpl.colors.to_rgb(h)):
        assert wada.find("categorical", include=c) == wada.find("categorical", include="blue")
        assert wada.join(c, "Carmine") == wada.join("Blue", "Carmine")
    assert "The closest" in error(lambda: wada.find(include=RED)) and "The closest" in error(lambda: wada.join(RED, "Blue"))


def test_many_colors():
    """Several colors at once: a list, a dict, a Combination, a palette, matplotlib's lists."""
    p = wada.palette({"A": RED, "B": {"x": BLUE, "y": GREEN}}, room=0)
    assert p.colors == {"A": RED, "B x": BLUE, "B y": GREEN} and all(p[n] == h for n, h in p.colors.items())
    ways = [[RED, BLUE, GREEN], (RED, BLUE, GREEN), {"a": RED, "b": BLUE, "c": GREEN}, p,
            mpl.colors.ListedColormap([RED, BLUE, GREEN]), np.array([mpl.colors.to_rgb(c) for c in (RED, BLUE, GREEN)])]
    assert all(library.hexes(w) == (RED, BLUE, GREEN) for w in ways)
    assert library.hexes(wada.get(1)) == wada.get(1).colors
    assert len({quiet(lambda: wada.tint("#8a3ffc", among=w)) for w in ways}) == 1
    assert dict(wada.check(p)) == dict(wada.check(p.colors)) and wada.check(p).worst == wada.check(p.colors).worst


def test_color_or_colormap():
    """`avoid` takes both. A name is one of Wada's colors first, then a colormap, then another color."""
    kinds = lambda avoid: [is_map for is_map, _ in compose._seen(avoid)]
    file = Path(tempfile.mkdtemp()) / "map.txt"
    np.savetxt(file, mpl.colormaps["afmhot"](np.linspace(0, 1, 256))[:, :3])
    table = np.loadtxt(file)
    assert [kinds(x) for x in ("Blue", "gray", "crimson", "afmhot", file, str(file))] == [[False], [True], [False]] + [[True]] * 3
    assert kinds(table) == kinds(table.tolist()) == kinds((table * 255).round()) == [True]
    assert kinds(["afmhot", "Blue", FORMS["tuple"]]) == [True, False, False]
    assert kinds(table[::32]) == [False] * 8                                                # few enough to be colors
    assert all(w in error(lambda: wada.heatmap(Z, avoid="Scarlett")) for w in ("Similar: Scarlet", "no colormap"))


def test_names_or_colors():
    """A list of words names the members of a family; with a color that can be nothing else, it is colors."""
    def said(what):
        with warnings.catch_warnings(record=True) as w:
            warnings.simplefilter("always")
            p = wada.palette({"A": what, "B": 1}, room=0)
        return p.families["A"], [str(x.message) for x in w if "read as names" in str(x.message)]

    family, warned = said(["Scarlet", "Carmine"])
    assert list(family) == ["Scarlet", "Carmine"] and len(warned) == 1
    family, warned = said(ast := {"Scarlet": "Scarlet", "Carmine": "Carmine"})              # what the warning asks for
    assert family == {n: wada.color(n) for n in ast} and not warned
    for names in (["#1", "#2"], ["C0", "C1"], ["0.5", "1"], ["red", "other"]):
        family, warned = said(names)
        assert list(family) == names and not warned, names
    for colors in ([RED, "Blue"], ["tab:red", "Blue"], [FORMS["tuple"], "Blue"], ["rgb(214, 39, 40)", "Blue"]):
        family, warned = said(colors)
        assert list(family.values()) == [RED, wada.color("Blue")] and not warned, colors


if __name__ == "__main__":
    mpl.use("Agg")
    for name, test in list(globals().items()):
        if name.startswith("test"):
            test()
            print("ok  ", name, flush=True)
