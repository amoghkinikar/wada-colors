"""The sets that were chosen by eye for lines and points, the known palettes, and what palette() makes of them."""
import sys
import tempfile
import warnings
from contextlib import contextmanager
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import wada
from wada.chosen import BEST, CHOSEN, NAME, SECOND
from wada.color import contrast
from wada.popular import CHANGED, POPULAR


@contextmanager
def raises(error):
    try:
        yield
    except error:
        return
    raise AssertionError(f"no {error.__name__}")


def names(n):
    return [f"n{i}" for i in range(n)]


def colors(*args, **options):
    """The colors, without any warning."""
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        return tuple(wada.palette(*args, **{"room": 0} | options).colors.values())


def test_the_chosen_sets():
    assert set(NAME) <= set(wada.colors.values())
    for use, sets in CHOSEN.items():
        assert sets[:2] == (BEST, SECOND)
        for s in sets:
            assert len({NAME[h] for h in s}) == 5, s
            assert all(wada.check(dict(zip("abcde", s)), use=use).values()), s


def test_palette_starts_from_them():
    for use, sets in CHOSEN.items():
        for n in range(1, 6):
            assert colors(names(n), use=use) == BEST[:n]
        for seed, s in enumerate(sets):
            assert colors(names(5), use=use, seed=seed) == s
    p = wada.palette(names(3), use="lines")                              # what is kept for later goes on in the same set
    assert tuple(p.colors.values()) == BEST[:3] and p.reserved[0][0] == BEST[3]


def test_more_than_five():
    for use in CHOSEN:
        for n in (6, 7, 8):
            c = colors(names(n), use=use)
            assert c[:5] == BEST and len({NAME[h] for h in c}) == n, c    # still another name for each
            assert all(wada.check(dict(zip(names(n), c)), use=use).values())


def test_a_hue_fixed_by_custom():
    for hue in ("teal", "green", "red", "purple"):
        c = colors({"A": 1, "Flooded": 1}, colors={"Flooded": hue}, use="lines")
        assert NAME[c[1]] == hue and any(set(c) <= set(s) for s in CHOSEN["lines"]), (hue, c)


def test_requests_that_none_fits():
    """These are calculated, as before, and pass the checks."""
    for options in ({"background": "#191919"}, {"grey": True}, {"avoid": "viridis"}, {"between": "complementary"}, {"colors": "any"}):
        ask = {"use": "lines", **options}
        c = colors(names(2), **ask)
        assert all(wada.check(dict(zip("ab", c)), **{k: v for k, v in ask.items() if k not in ("between", "colors")}).values()), options
    c = colors(names(4), use="lines", contrast=3)
    assert min(contrast(h, "#ffffff") for h in c) >= 3


def test_fills_start_from_a_known_palette():
    usual = POPULAR["observable"]
    assert colors(names(10)) == usual and colors(names(3), use="areas") == usual[:3]
    c = colors({**dict.fromkeys(names(4), 1), "Others": "quiet"}, use="areas")
    assert c[:4] == usual[:4] and all(wada.check(dict(zip("abcde", c)), use="areas").values())
    c = colors({"A": 1, "B": 1, "Mine": "#1f3f8f"}, use="areas")
    assert c == ("#efb118", "#5ab097", "#1f3f8f")                        # no second blue
    for options in ({"colors": {"n0": "blue"}}, {"between": "complementary"}, {"background": "#191919"}, {"style": "wada"}, {"seed": 1}):
        assert not set(colors(names(2), use="areas", **options)) & set(usual), options        # Wada's colors, as before


def test_styles():
    for style, published in POPULAR.items():
        n = len(published)
        assert colors(names(n), use="areas", style=style) == published
        assert all(wada.check(dict(zip(names(n), published)), use="areas").values()), style
        assert set(CHANGED.get(style, {})) <= set(published)
        n = 7
        assert all(wada.check(dict(zip(names(n), colors(names(n), use="lines", style=style))), use="lines").values()), style
    assert colors(names(2), style="Tab10", colors={"n0": "red"})[0] == "#bc000b"
    assert "#f0e442" not in colors(names(7), use="lines", style="Okabe-Ito")                  # too pale for a line
    for wrong in ({"style": "Set2"}, {"style": "tol", "between": "complementary"}, {"style": "tol", "grey": True}):
        with raises(ValueError):
            wada.palette(names(2), **wrong)
    with raises(ValueError):
        wada.palette(names(8), style="tol")                                                   # it has seven


def test_a_file_keeps_its_style():
    folder = Path(tempfile.mkdtemp())
    file = str(folder / "paper.json")
    colors(names(2), file, use="areas", style="tab10")
    assert colors(names(5), file, use="areas") == POPULAR["tab10"][:5]
    with raises(ValueError):
        wada.palette(names(6), file, style="tol")
    file = str(folder / "older.json")                                    # one with Wada's colors goes on with them
    colors(names(2), file, use="areas", style="wada")
    assert not set(colors(names(3), file, use="areas")) & set(POPULAR["observable"])


if __name__ == "__main__":
    for name, test in list(globals().items()):
        if name.startswith("test_"):
            test()
            print("ok  ", name)
