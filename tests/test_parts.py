"""join({value: map}): several maps in one, each for its own range of values."""
import pickle
import sys
import warnings

sys.path.insert(0, ".")
import matplotlib  # noqa: E402

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import wada  # noqa: E402

TERRAIN = {-450: ("alpenglow", 0, .75), 0: ("grove", 1, .2), 850: ("snowline", .3, 1), 2200: None}


def _error(call):
    try:
        call()
    except ValueError as e:
        return str(e)
    raise AssertionError("no error")


def _told(call):
    with warnings.catch_warnings(record=True) as said:
        warnings.simplefilter("always")
        out = call()
    return out, " ".join(str(w.message) for w in said)


def test_values_get_the_colors_of_their_part():
    look, said = _told(lambda: wada.join(TERRAIN))
    cmap, norm = look["cmap"], look["norm"]
    assert not said and not cmap.broken
    color = lambda v: np.array(cmap(norm(v)))[..., :3]
    for value, name, place in ((-450, "alpenglow", 0), (-225, "alpenglow", .375), (0, "grove", 1), (1, "grove", 1), (425, "grove", .6),
                               (2200, "snowline", 1)):
        assert np.abs(color(value) - plt.colormaps[name](float(place))[:3]).max() < .02, value
    assert np.abs(color(-1) - color(1)).max() > .2                          # a clear shoreline
    assert np.allclose(color(-9000), color(-450)) and np.allclose(color(9000), color(2200))


def test_scale():
    norm = wada.join(TERRAIN, widths=[2, 1, 1])["norm"]
    assert np.allclose(norm([-450, -225, 0, 850, 2200]), [0, .25, .5, .75, 1])
    values = np.linspace(-450, 2200, 50)
    assert np.allclose(norm.inverse(norm(values)), values)
    assert norm([np.nan, 0]).mask.tolist() == [True, False]
    under = wada.join(TERRAIN)["cmap"].with_extremes(under="red")
    assert under(norm(-9000))[:3] == (1, 0, 0)


def test_in_a_figure():
    fig, ax = plt.subplots()
    look = wada.join(TERRAIN)
    bar = fig.colorbar(ax.imshow(np.linspace(-450, 2200, 400).reshape(20, 20), **look), ticks=look["norm"].borders)
    fig.canvas.draw()
    assert list(bar.get_ticks()) == [-450, 0, 850, 2200]
    assert np.allclose(np.diff([norm for norm in look["norm"](bar.get_ticks())]), 1 / 3, atol=.002)
    report = wada.check(fig)
    assert all(report.values()), report
    pickle.loads(pickle.dumps(fig))
    plt.close(fig)


def test_colors_that_come_back():
    """Neighbors may flow into each other, but a color may not come back further away."""
    look, said = _told(lambda: wada.join({0: "snowline", 1000: "snowline", 3000: None}))
    assert "look alike." in said and any(r.startswith("distinct") for r in look["cmap"].broken)
    assert not _told(lambda: wada.join({0: "snowline", 1000: "snowline", 3000: None}, strict=False))[1]
    _, said = _told(lambda: wada.join({-450: "azurite", 0: ("passionfruit", .8, .1), 2200: None}))
    assert "to color-blind readers" in said
    _, said = _told(lambda: wada.join({0: "jet", 1000: "grove", 2000: None}))
    assert "the map from 0 on breaks" in said


def test_check_judges_the_whole():
    report = wada.check(wada.join(TERRAIN)["cmap"])
    assert report.type == "parts" and all(report.values()) and "distinct, protan" in report.worst
    assert "several maps" in _error(lambda: wada.optimize(wada.join(TERRAIN)["cmap"]))


def test_errors():
    assert "None where the last one ends" in _error(lambda: wada.join({0: "grove", 5: "dusk"}))
    assert "from low to high" in _error(lambda: wada.join({5: "grove", 0: "dusk", 9: None}))
    assert "one number above 0 for each of the 2" in _error(lambda: wada.join({0: "grove", 5: "dusk", 9: None}, widths=[1]))
    assert "widths=" in _error(lambda: wada.join("dusk", "grove", widths=[1, 2]))
    assert "between 0 and 1" in _error(lambda: wada.join({0: ("grove", 0, 7), 9: None}))
    assert "say where each begins" in _error(lambda: wada.join("dusk", "grove", "fjord"))


if __name__ == "__main__":
    for name, test in list(globals().items()):
        if name.startswith("test_"):
            test()
            print("ok  ", name)
