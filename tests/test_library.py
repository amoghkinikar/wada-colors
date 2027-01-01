"""Uses made-up combinations in a temporary folder, so it never touches the real data."""
import json
import tempfile
from pathlib import Path

import wada.build as b

SOURCE = Path(__file__).parent.parent / "source"


def build(text):
    d = Path(tempfile.mkdtemp())
    (d / "colors.txt").write_text((SOURCE / "colors.txt").read_text(encoding="utf-8"), encoding="utf-8")
    (d / "combinations.txt").write_text(text, encoding="utf-8")
    b.build(d, d / "library.json")
    return d / "library.json"


def test_bad_combinations_are_refused():
    for bad in ["1: Scarlet, Skarlet", "1: Scarlet", "Scarlet, Blue",
                "1: Scarlet, Blue\n1: Scarlet, Black", "1: Scarlet, Blue\n2: Blue, Scarlet"]:
        try:
            build(bad)
        except SystemExit as e:
            assert "combinations.txt line" in str(e)
        else:
            raise AssertionError(f"accepted {bad!r}")


def test_names_hex_and_lookup():
    data = json.loads(build("1: scarlet, #006eb8\n2. Hay\u2019s Russet, White, Deep Lyons Blue").read_text(encoding="utf-8"))
    assert data["combinations"][0]["names"] == ["Scarlet", "Blue"]
    assert data["combinations"][1]["names"][0] == "Hay's Russet"


def test_interface():
    path = build("1: Brown, Citron Yellow, Dull Violet Black\n2: Carmine, White, Blue\n"
                 "3: Salvia Blue, Deep Indigo, Neutral Gray\n4: Neutral Gray, Carmine, Warm Gray\n"
                 "5: Deep Indigo, Dull Violet Black")
    from wada import library as w
    real = w._DATA
    w._DATA = path
    w.colors, w.combinations = w._load()
    w._register()
    import matplotlib as mpl
    assert 1 in [c.id for c in w.find("sequential")]
    assert [c.id for c in w.find("diverging", include="white")] == [2]
    assert "sequential" in w.get(3).roles and "categorical" not in w.get(3).roles
    assert w.get(5).roles == ("sequential",)                # two darks that look alike
    assert [c.id for c in w.find("accent")] == [4]
    assert mpl.colormaps["wada_1_seq_r"].N == 256
    assert w.use(1) == w.get(1).colors
    assert len(set(w.distinct(6))) == 6
    assert w.color("Blue") in w.distinct(5, include="blue")
    w._DATA = real                                          # the real data again, for the other tests
    w.colors, w.combinations = w._load()
    w.colors = w.Colors(w.colors)


def test_several_sets_side_by_side():
    import matplotlib.pyplot as plt
    from matplotlib.colors import to_hex
    import wada
    from wada.library import _named, hexes
    palettes = [wada.palette({"A": 1, "B": 1}), wada.palette({"C": ("shades", 2)})]
    for sets in (wada.find("categorical", include="Blue")[:9], wada.suggest(4), [182, 20, 5], ["May 2", "Pick 12", 7],
                 [["red", "#00ff00"], {"Ours": "Blue"}], palettes):
        ax = wada.show(sets).axes[0]
        assert [to_hex(p.get_facecolor()) for p in ax.patches if p.get_fill()] == [h for s in sets for h in hexes(_named(s))]
        words = [t.get_text() for t in ax.texts]
        assert [w for w in words if w.isdigit()] == [str(k) for k in range(len(sets))], words       # sets[3] has the number 3
    words = [t.get_text() for t in wada.show([182, "May 2", ["#006eb8", "#00ff00"]]).axes[0].texts]
    assert {"no. 182", "May 2", "Blue", "#00ff00"} <= set(words), words                             # his colors have names
    for one in (["red", "Blue", (.1, .2, .3)], (1, 0, 0), 182, "May 2"):                            # a set by itself, as before
        assert len(wada.show(one).axes) > 1, one
    plt.close("all")


def test_show_draws_data_in_each_map():
    import warnings
    import matplotlib.pyplot as plt
    import numpy as np
    import wada
    z = np.random.default_rng(0).gamma(2, size=(40, 60))
    z[3, 4] = np.nan
    fig = wada.show(["orbit", wada.maps["reef"], "viridis"], data=z)
    drawn = [ax for ax in fig.axes if ax.images]
    assert [ax.get_title() for ax in drawn] == ["orbit", "1", "viridis"]                            # names, or places
    for ax, name in zip(drawn, ["orbit", "reef", "viridis"]):
        look, image = wada.heatmap(z, cmap=name), ax.images[0]
        assert image.get_clim() == (look["norm"].vmin, look["norm"].vmax)
        assert np.array_equal(image.to_rgba(z), plt.cm.ScalarMappable(**look).to_rgba(z))
        assert np.array_equal(image.get_array().filled(np.nan), z, equal_nan=True)
    low, high = wada.show("jellyfish", data=z - 2, center=0).axes[0].images[0].get_clim()
    assert low == -high                                                                             # goes on to heatmap()
    z[0, 0] = 1e6
    with warnings.catch_warnings(record=True) as said:
        warnings.simplefilter("always")
        wada.show(["orbit", "lagoon"], data=z)
    texts = [str(w.message) for w in said]
    assert sum("most extreme values" in t for t in texts) == 1, texts                               # once, not for each map
    assert any(t.startswith("lagoon: ") for t in texts), texts
    for wrong, options in ((ValueError, {"data": z[0]}), (TypeError, {"center": 0})):
        try:
            wada.show(["orbit"], **options)
        except wrong:
            continue
        raise AssertionError(f"no error for {options}")
    plt.close("all")


def test_show_suggests_maps_for_data():
    import matplotlib.pyplot as plt
    import numpy as np
    import wada
    from wada.library import LIKED
    even = np.linspace(0, 1, 2400).reshape(40, 60)

    def shown(z, **scale):
        fig = wada.show(data=z, **scale)
        plt.close(fig)
        return [ax.get_title() for ax in fig.axes if ax.images]
    low, high = shown(even ** 4), shown(1 - even ** 4)
    assert len(low) == len(high) == 8 and not set(low) & set(high)
    for names, z, rare in ((low, even ** 4, (.5, .95)), (high, 1 - even ** 4, (.05, .5))):
        for n in names:                                              # the picture is quieter than the colors of its rare values
            whole, few = (np.hypot(*wada.color.rgb_to_cam(wada.maps[n](v.ravel())[:, :3] * 255)[:, 1:].T).mean()
                          for v in (z, np.linspace(*rare, 50)))
            assert whole < few, (n, whole, few)
    assert shown(even) == shown(np.exp(9 * even), log=True) == list(LIKED)
    assert {wada.maps[n].type for n in shown(even - .5, center=0)} == {"diverging"}
    assert {wada.maps[n].type for n in shown(even, period=1)} == {"cyclic"}
    try:
        wada.show()
    except TypeError:
        return
    raise AssertionError("show() without anything")


def test_months():
    import wada
    data = json.loads((Path(wada.__file__).parent / "data" / "library.json").read_text(encoding="utf-8"))
    assert len(data["months"]) == 72 and len(data["combinations"]) == 348 and len(data["colors"]) == 159
    from wada.library import MONTHS
    assert list(wada.months) == [f"{m} {i}" for m in MONTHS for i in range(1, 7)]
    for m in wada.months.values():
        assert abs(sum(m.shares) - 1) < .01 and m.shares[0] > .5 and len(m.shares) == len(m.colors) == len(set(m.colors))
    assert wada.get(" may  2 ") is wada.months["May 2"] and wada.get("May 2").names[0] == "Dusky Madder Violet"
    assert list(wada.months("jun")) == [f"June {i}" for i in range(1, 7)]
    assert "September 3" in wada.months(main="Blue") and "September 3" in wada.months(main="blue", accent="green", n=5)
    assert len(wada.months.colors) == 14
    for bad in [lambda: wada.get("May 7"), lambda: wada.months("Mai"), lambda: wada.months(main="Skarlet")]:
        try:
            bad()
        except (KeyError, ValueError):
            pass
        else:
            raise AssertionError("accepted")


def test_bad_months_are_refused():
    d = Path(tempfile.mkdtemp())
    for bad in ["Mai 2: Scarlet 70, Blue 30", "May 2: Skarlet 70, Blue 30", "May 2: Scarlet 70, Blue 20",
                "May 2: Scarlet 30, Blue 70", "May 2: Scarlet, Blue", "May 2: Scarlet 70, Blue 30\nMay 2: Blue 70, Scarlet 30"]:
        (d / "months.txt").write_text(bad, encoding="utf-8")
        assert b.read_months(d / "months.txt", {"Scarlet": "#cb2f43", "Blue": "#006eb8"})[1], bad


def test_picks():
    import wada
    sets = json.loads((Path(wada.__file__).parents[1] / "source" / "picks.json").read_text(encoding="utf-8"))
    assert list(wada.picks) == [f"Pick {i}" for i in range(1, len(sets) + 1)]
    assert [list(c.colors) for c in wada.picks.values()] == [s["colors"] for s in sets]
    for c in wada.picks.values():                       # every set passed these when it was drawn
        assert len(c.colors) == 4 and all(wada.check(c, background="white", use="areas").values())
    assert wada.get(" pick  12 ") is wada.picks["Pick 12"] and wada.get("Pick 1").info["twice"]
    assert list(wada.picks(twice=True)) == [f"Pick {i}" for i in range(1, 49)]
    assert not set(wada.picks(hue="green")) & set(wada.picks(without="green"))
    assert len(wada.picks(hue="green")) + len(wada.picks(without="green")) == len(sets)
    assert set(wada.picks(background="black")) <= set(wada.picks()) and wada.picks(background="white")
    assert wada.use("Pick 3") == wada.get("Pick 3").colors
    assert all(isinstance(c.id, int) for c in wada.find())          # not Wada's, so find() keeps to his
    for bad in [lambda: wada.get("Pick 9999"), lambda: wada.picks(hue="Skarlet")]:
        try:
            bad()
        except (KeyError, ValueError):
            pass
        else:
            raise AssertionError("accepted")
    d = Path(tempfile.mkdtemp())
    for bad in ['[{"colors": ["#ffffff"]}]', '[{"colors": ["#ffffff", "#fff"]}]', '[{"colors": ["#ffffff", "#ffffff"]}]',
                '[{"colors": ["#ffffff", "#000000"]}, {"colors": ["#000000", "#ffffff"]}]']:
        (d / "picks.json").write_text(bad, encoding="utf-8")
        try:
            b.build_picks(d / "picks.json", d / "out.json")
        except SystemExit:
            assert not (d / "out.json").exists()
        else:
            raise AssertionError(bad)


def test_dataset_import():
    from wada.import_dataset import convert
    d = Path(tempfile.mkdtemp())
    (d / "dataset").mkdir()
    (d / "dataset" / "colors.json").write_text(json.dumps([
        {"name": "Red", "hex": "#A72144", "combinations": [1, 3]},
        {"name": "Cerulian Blue", "hex": "#0093a5", "combinations": [1]}]))
    convert(d)
    assert (d / "colors.txt").read_text() == "Red, #a72144\nCerulean Blue, #0093a5\n"
    assert (d / "combinations.txt").read_text() == "1: Red, Cerulean Blue\n3: Red\n"
    for text, good in (("Red, #782631\n", True), ("Skarlet, #782631\n", False)):      # corrected colors replace the dataset's
        for f in ("colors.txt", "combinations.txt"):
            (d / f).unlink(missing_ok=True)
        (d / "corrections.txt").write_text(text)
        try:
            convert(d)
        except SystemExit as e:
            assert not good and "Skarlet" in str(e) and not (d / "colors.txt").exists()
        else:
            assert good and (d / "colors.txt").read_text().startswith("Red, #782631\n")


if __name__ == "__main__":
    for name, test in list(globals().items()):
        if name.startswith("test_"):
            test()
            print("ok  ", name)
