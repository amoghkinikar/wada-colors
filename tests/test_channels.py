"""Run with: python tests/test_channels.py"""
import warnings

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

import wada
from wada.channels import channels
from wada.color import from_hex

THREE = ["DNA", "Actin", "Vesicles"]
RNG = np.random.default_rng(0)


def _pictures(n=60):
    y, x = np.mgrid[:n, :n]
    cell = 900 * np.exp(-((x - 25) ** 2 + (y - 30) ** 2) / 150) + RNG.normal(100, 5, (n, n))
    stripes = 300 * (np.sin(x / 2 + y / 5) > .5) + RNG.normal(50, 5, (n, n))
    dots = 500. * (RNG.random((n, n)) > .97) + RNG.normal(20, 3, (n, n))
    return dict(zip(THREE, (cell, stripes, dots)))


def _said(*args, **options):
    with warnings.catch_warnings(record=True) as said:
        warnings.simplefilter("always")
        mix = channels(*args, **options)
    return mix, " ".join(str(w.message) for w in said)


def _worst(mix, visions=("normal", "deutan", "protan")):
    return min(m[v] for m in mix.margins.values() for v in visions)


def _raises(words, *args, **options):
    try:
        channels(*args, **options)
    except ValueError as error:
        assert words in str(error), error
    else:
        raise AssertionError(f"no error with {words!r}")


def test_two_channels_work_for_every_reader():
    mix, said = _said(["A", "B"])
    assert not said and not mix.broken and mix.image is None and mix.limits == {}
    assert _worst(mix, ("normal", "deutan", "protan", "tritan")) > 1.9
    assert min(m for h in mix.hidden.values() for m in h.values()) > 1.2


def test_three_channels_say_what_cannot_work():
    mix, said = _said(THREE)
    assert not mix.broken and not said and _worst(mix) >= 1                 # what no colors can do is no warning, but it is told:
    assert min(m["deutan"] for m in mix.hidden.values()) < 1 and "not in every mixture" in channels.__doc__
    assert not _said(THREE, strict=False)[1]
    others, said = _said(THREE, colorblind=False)
    assert not others.broken and not said and _worst(others, ["normal"]) > 1.6
    _raises("four", ["A", "B", "C", "D"])


def test_red_and_green_fail_and_magenta_and_green_pass():
    bad, said = _said(["A", "B"], {"A": "#ff0000", "B": "#00ff00"})
    assert "distinct" in bad.broken and "hard to tell apart" in said
    good, said = _said(["A", "B"], {"A": "#ff00ff", "B": "#00ff00"})
    assert not good.broken and not said


def test_a_fixed_color_stays_and_the_other_goes_with_it():
    for name in "blue", "orange", "tab:blue", "lime":
        mix, said = _said(["A", "B"], {"A": name})
        assert mix.colors["A"] == wada.color(name) and not mix.broken and not said, (name, said)
    for hopeless, rule in (("#ffffff", "room for the overlap"), ("#0000ff", "bright enough")):
        mix, said = _said(["A", "B"], {"B": hopeless})
        assert rule in mix.broken and said and mix.colors["B"] == hopeless
    assert _said(THREE, {"Actin": "green"})[0].colors["Actin"] == wada.color("green")


def test_the_picture_is_the_sum():
    a, b = np.array([[0., 1], [0, 1]]), np.array([[0., 0], [1, 1]])
    mix = channels({"A": a, "B": b}, limits=(0, 1))
    one, other = (from_hex(h) / 255 for h in mix.colors.values())
    assert np.allclose(mix.image, [[0 * one, one], [other, one + other]])
    assert np.allclose(mix.cmaps["A"](1.)[:3], one) and np.allclose(mix.cmaps["A"](0.)[:3], 0)


def test_limits():
    data = _pictures()
    mix = channels(data, limits={"DNA": (100, 500)}, strict=False)
    assert mix.limits["DNA"] == (100, 500) and mix.clipped["DNA"][1] > .02
    assert all(share < .005 for share in mix.clipped["Actin"])
    again = channels(data, limits=mix.limits, colors=mix.colors, strict=False)
    assert np.array_equal(again.image, mix.image)
    few = np.zeros((100, 100))
    few[3, 3] = 7
    assert channels({"A": few, "B": few * 0}).image[3, 3].max() > .8                 # a few bright pixels are not lost
    holes = data["DNA"].copy()
    holes[0, 0] = np.nan
    assert not channels({"A": holes, "B": holes}).image[0, 0].any()
    masked = np.ma.masked_greater(np.arange(400).reshape(20, 20), 300)
    assert channels({"A": masked, "B": masked}).limits["A"][1] <= 300


def test_a_stretch_shows_what_is_faint():
    a = np.outer(np.geomspace(1, 10000, 50), np.ones(50))
    data, limits = {"A": a, "B": a.T}, (0, 10000)
    plain, bright = (channels(data, limits=limits, stretch=s) for s in (None, "asinh"))
    strength = lambda mix, value: mix.image[np.abs(a[:, 0] - value).argmin(), 0, 0] / mix.image[-1, 0, 0]
    assert strength(plain, 200) < .03 and .15 < strength(bright, 200) < .3 and np.allclose(bright.image[-1, 0], plain.image[-1, 0], atol=.02)
    assert (np.diff(bright.image[:, 0, 0]) > 0).all() and bright.colors == plain.colors
    only = channels(data, limits=limits, stretch={"A": .01})
    assert only.stretch == {"A": .01, "B": None}
    ax = only.legend()
    middle = float(ax.get_xticklabels()[1].get_text())                     # the key has the values of the data
    assert abs(np.arcsinh(middle / 100) / np.arcsinh(100) - .5) < .01 and len(ax.get_yticks()) == 2
    plt.close("all")
    _raises("stretch is", data, stretch="log")
    _raises("the channels are", data, stretch={"C": .1})


def test_wrong_input():
    a = np.zeros((4, 4))
    _raises("one shape", {"A": a, "B": np.zeros((4, 5))})
    _raises("one shape", {"A": np.zeros((4, 4, 3)), "B": np.zeros((4, 4, 3))})
    _raises("the channels are", ["A", "B"], colors={"C": "red"})
    _raises("lower one first", {"A": a, "B": a}, limits=(5, 1))
    _raises("one channel", ["A"])
    _raises("name of its own", ["A", "A"])
    _raises("need names", [a, a])


def test_legend():
    data = _pictures()
    for names in THREE[:2], THREE:
        mix = channels({k: data[k] for k in names}, strict=False)
        fig, ax = plt.subplots(layout="constrained")
        ax.imshow(mix.image)
        key = mix.legend(ax)
        fig.canvas.draw()
        said = {t.get_text() for t in key.texts} | {key.get_xlabel(), key.get_ylabel()}
        assert set(names) <= said
        picture = key.images[0].get_array()
        assert np.allclose(picture[picture.sum(-1).argmax() // 361, picture.sum(-1).argmax() % 361], 1)          # all together: white
        own = mix.legend(cax=ax.inset_axes([.7, .7, .3, .3]))
        assert own.images and mix.legend().figure is not fig
        ax.imshow(data["DNA"], cmap="gray", clim=mix.limits["DNA"])
        assert ax.images[-1].get_clim() == mix.limits["DNA"]
        wada.preview(fig)
        plt.close("all")


if __name__ == "__main__":
    for name, test in list(globals().items()):
        if name.startswith("test_"):
            test()
            print("ok  ", name)
