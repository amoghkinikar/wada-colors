import json
import warnings
from pathlib import Path

import matplotlib as mpl
import numpy as np
import wada
from earlier_version import ramp
from wada import aims
from wada import colormaps as m
from wada.color import chroma, distance, from_hex, hex_to_lab, lab_to_rgb, look, rgb_to_lab, to_hex
from wada.roles import DISTINCT, DISTINCT_CVD

REF = json.loads((Path(__file__).parent / "earlier_version_reference.json").read_text())


def good(cmap, type=None):
    return [k for k, ok in wada.check(cmap, type).items() if not ok]


def test_aims_match_the_earlier_version():
    """What colormap() asks of the maps it makes includes every rule of an earlier version."""
    for r in REF:
        theirs = np.array([from_hex(h) for h in r["ramp"]])
        assert np.abs(ramp(r["stops"], r["mode"], 9) - theirs).max() <= 1.01, r
        rgb = ramp(r["stops"], r["mode"], 321)              # holds both sampling grids exactly
        lab = rgb_to_lab(m._pick(rgb, 65))
        two = m._middle(lab, aims.UNSEEN) is not None
        missed = aims.missed(rgb, "diverging" if two else "sequential")
        steps = m._steps(lab)                               # the earlier version measures the rate in OKLab alone
        assert [np.ptp(lab[:, 0]) >= .25 and "lightness direction" not in missed, "order" not in missed,
                steps.max() / steps.mean() < aims.RATE, *(f"distinct, {v}" not in missed for v in aims.VISIONS)] == r["checks"], r
        assert two == r["diverging"], r


NEWER = [name for name in ("berlin", "vanimo") if name in mpl.colormaps]            # matplotlib has both since 3.10, or none


def test_known_maps():
    """Maps that people recommend pass, whichever way they run and on any page. Rainbows and stripes do not."""
    for name in ("viridis", "cividis", "magma", "Blues", "YlOrRd", "gray", "hot", "RdBu", "coolwarm", *NEWER[:1], "twilight"):
        for way in (name, name + "_r"):
            for page in (None, "white", "black", "#808080"):
                assert all(wada.check(way, background=page).values()), (way, page)
    for rule, names in {"lightness direction": ("jet", "rainbow", "turbo", "hsv", "gist_rainbow", "nipy_spectral", "prism", "flag"),
                        "distinct, deutan": ("RdYlGn", "RdGy", "hsv", "prism", "flag")}.items():
        for name in names:
            assert rule in good(name) and good(name) == good(name + "_r"), (name, rule)


def test_every_registered_map_is_good():
    count = dict.fromkeys(("seq", "div", "cyc"), 0)
    for c in wada.combinations.values():
        for t in ("sequential", "diverging", "cyclic"):
            if c.info[t]:
                cmap = mpl.colormaps[f"wada_{c.id}_{t[:3]}"]
                assert not good(cmap, t), (c.id, t, good(cmap, t))
                lab = rgb_to_lab(m._array(cmap))
                used = hex_to_lab([h for g in c.info[t]["groups"] for h in g])
                assert distance(used[:, None], lab[None]).min(1).max() < .085
                if t == "sequential":                       # low values are dark
                    assert lab[0, 0] < .3 and lab[-1, 0] > .9
                elif t == "diverging":                      # and around a center, values far from it
                    assert lab[-1, 0] < .3 < lab[128, 0]
                count[t[:3]] += 1
    assert all(v > 40 for v in count.values()), count


def test_chosen_one_way_maps_shade_as_in_nature():
    natural = aims.natural
    for name in ("viridis", "magma", "YlGnBu", "Blues", "YlOrRd"):
        assert natural(m._array(m.as_cmap(name))), name
    muddy = wada.colormap("sequential", ["#78cdd0", "#c3a12f"], strict=False)     # pale blue to dark khaki
    assert not natural(m._array(muddy), aims.BACK_RELATED)
    assert natural(m._array(muddy)) == natural(m._array(muddy)[::-1])             # the same for either direction
    rush = lambda name: m._rush(rgb_to_lab(m._array(m.as_cmap(name))))
    assert max(map(rush, ("viridis", "magma", "inferno", "plasma", "YlGnBu"))) < aims.RUSH < rush("turbo")
    assert not natural(m._array(m.as_cmap(["#fdf3e0", "#f37420", "#c05ac0", "#1a56b0", "#1c0a5e"])))     # a ring of pink
    for c in wada.combinations.values():
        if c.info["sequential"]:
            assert natural(m._array(c.cmap("sequential")), aims.BACK_RELATED), c.id
    z = np.random.default_rng(0).random((20, 20))
    for page in ("white", "black"):
        for seed in range(6):
            assert natural(m._array(wada.heatmap(z, seed=seed, background=page)["cmap"]), aims.BACK_RELATED), (page, seed)
    # Red and sea green have no one-way map; the message says what they do have, and asking by name still works
    assert "sequential" not in wada.get(17).roles and "wada_17_seq" not in mpl.colormaps
    try:
        wada.get(7).cmap("sequential")
        raise AssertionError("no error")
    except ValueError as e:
        assert "do not shade into each other" in str(e), e
    assert wada.colormap("sequential", list(wada.get(17).colors)).N == 256


def test_start_from_colors_and_groups():
    red, blues = wada.color("Scarlet"), (wada.color("Deep Indigo"), wada.color("Blue"))
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        assert wada.colormap("sequential", "Scarlet").groups == ((red,),)
        assert wada.colormap("diverging", ["Deep Indigo", "Blue"], "Scarlet").groups == (blues, (red,))
        assert wada.colormap("sequential", "#8844aa").groups == (("#8844aa",),)
        for t in ("diverging", "cyclic", "joined"):         # the second group is found for you
            made = wada.colormap(t, "Blue", count=3)
            assert len(made) == 3 and all(x.groups[0] == blues[1:] and not good(x, t) for x in made), t
        more = wada.colormap("sequential", "Scarlet", count=3)
        assert len(more) == 3 and all(red in x.groups[0] for x in more)
        assert len(wada.colormap("diverging", wada.get(154)).groups) == 2
        assert wada.colormap("diverging", 154).groups == wada.colormap("diverging", wada.get(154)).groups
    with warnings.catch_warnings(record=True) as said:      # your own choice is kept, with a warning
        warnings.simplefilter("always")
        x = wada.colormap("diverging", "Scarlet", "Carmine")
        assert x.groups == ((red,), (wada.color("Carmine"),)) and "breaks" in str(said[0].message)


def test_checks_can_be_ignored():
    with warnings.catch_warnings():
        warnings.simplefilter("error")                      # strict=False stays silent too
        x = wada.colormap("cyclic", "Old Rose", colorblind=False)
        assert not x.broken and all("distinct" in k for k in good(x))
        z = wada.colormap("diverging", "Scarlet", "Carmine", strict=False)
        assert set(z.broken) == set(good(z, "diverging"))
        flat = next(c for c in wada.combinations.values() if not c.info["diverging"] and len(c.families) > 1)
        assert flat.cmap("diverging", strict=False).broken
        assert wada.heatmap(10 ** np.linspace(0, 5, 99), "Scarlet", strict=False)["cmap"].type == "sequential"
        wada.heatmap(np.arange(1, 9), "Scarlet", "Carmine", center=0, strict=False)
        assert not any(k.broken for k in wada.colormap("diverging", strict=False, count=3))     # good ones first


def test_heatmaps_can_be_pickled():
    """Also a cycle: its scale was a class inside a function, and a figure with it could not be copied."""
    import pickle
    z = np.linspace(-3, 3, 50)
    for options in (dict(), dict(center=0), dict(period=2 * np.pi), dict(border=0), dict(bins=[-1, 0, 1], extend="both"), dict(limits=(-1, 1), extend="both")):
        look = wada.heatmap(z, **options)
        again = pickle.loads(pickle.dumps(look))
        assert np.array_equal(look["cmap"](look["norm"](z)), again["cmap"](again["norm"](z))), options


def test_ticks_of_a_cycle():
    """The ticks of its colorbar rise along the bar and stay within the period: 200 stood at -160."""
    import matplotlib.pyplot as plt
    for z, period in ((np.linspace(-180, 180, 100), 360), (np.linspace(0, 24, 100), 24)):
        fig, ax = plt.subplots()
        bar = fig.colorbar(ax.imshow(z.reshape(10, 10), **wada.heatmap(z, period=period)))
        ticks = bar.ax.get_yticks()
        at = bar.ax.transData.transform(np.c_[np.zeros(len(ticks)), ticks])[:, 1]
        assert (np.diff(at) > 0).all() and np.allclose(np.diff(at), np.diff(at)[0]), (period, ticks, at)
        plt.close(fig)


def test_colors_beyond_the_limits():
    """Each end can have a color of its own that is not in the map, on the page, at the other end or for missing values."""
    from wada.roles import clearance
    z = np.random.default_rng(0).uniform(-3, 8, (40, 40))
    hexes = lambda c: [to_hex(np.array(x[:3]) * 255) for x in (c.get_under(), c.get_over(), c.get_bad())]

    def said(**options):
        with warnings.catch_warnings(record=True) as w:
            warnings.simplefilter("always")
            return wada.heatmap(z, **options), " ".join(str(x.message) for x in w)
    for name in ("lightning", "opal", "jellyfish", "kingfisher", "lantana"):
        for page in ("white", "black"):
            c = wada.heatmap(z, cmap=name, limits=(0, 5), extend="both", background=page, colorblind=wada.maps[name].type != "isoluminant")["cmap"]
            under, over, missing = hexes(c)
            blind = wada.maps[name].type != "isoluminant"
            assert min(clearance([under, over], m._array(name), blind)) >= 1, (name, page)
            assert min(clearance([under], np.array([from_hex(h) for h in (over, missing, wada.library._background(page))]), blind)) >= 1, (name, page)
            assert c.colorbar_extend == "both"
    look, text = said(cmap="kelp", limits=(0, 5))                            # without extend, the end colors, and it says so
    assert (look["norm"].vmin, look["norm"].vmax) == (0, 5) and "27% of the values are below" in text and 'extend="both"' in text, text
    assert hexes(look["cmap"])[:2] == [to_hex(m._array("kelp")[k]) for k in (0, -1)]
    assert not said(cmap="kelp", limits=(0, 5), extend="neither")[1] and not said(cmap="kelp", limits=(-3, 8))[1]
    assert said(limits=(0, None))[0]["norm"].vmin == 0 and said(center=0, limits=(None, 4))[0]["norm"].vmin == -4
    assert said(border=0, limits=(-2, 5), extend="both")[0]["norm"].vmax == 5
    look, text = said(cmap="fjord", limits=(0, 5), under="navy", over="Scarlet")
    assert hexes(look["cmap"])[:2] == ["#000080", wada.color("Scarlet")] and not text, text
    assert "can be taken for" in said(cmap="kelp", limits=(0, 5), under="#331900", extend="both")[1]
    look = said(bins=[0, 1, 3, 5], under="navy")[0]
    assert hexes(look["cmap"])[0] == "#000080" and look["cmap"].N == 3 and look["cmap"].colorbar_extend == "both"
    assert "#000080" == hexes(wada.insert(said(cmap="fjord", limits=(0, 5), under="navy", extend="both")[0], "orange", 2, 3)["cmap"])[0]
    for wrong in (dict(limits=(5, 0)), dict(limits=3), dict(limits=(0, 5), ignore=1), dict(limits=(0, 5), bins=[0, 1, 5]), dict(limits=(0, 1), log=True),
                  dict(center=0, limits=(-2, 5)), dict(border=0, limits=(1, 5)), dict(period=9, extend="both"), dict(extend="max", under="navy")):
        try:
            said(**wrong)
        except ValueError:
            continue
        assert False, wrong


def test_heatmap_limits():
    rng = np.random.default_rng(0)
    z = rng.normal(size=(60, 60)) + 1
    z[0, 0], z[5, 5] = 500, np.nan
    h = wada.heatmap(z, center=0)
    assert h["cmap"].type == "diverging" and h["norm"].vmin == -h["norm"].vmax and h["norm"].vmax < 6
    assert h["cmap"].colorbar_extend == "max"
    assert wada.heatmap(z)["norm"].vmax < 6 and wada.heatmap(z)["cmap"].colorbar_extend == "both"
    assert wada.heatmap(z, ignore=0)["norm"].vmax == 500
    bad = h["cmap"](np.ma.masked_invalid(z))[5, 5, :3] * 255
    assert distance(rgb_to_lab(bad), rgb_to_lab(m._array(h["cmap"]))).min() >= .05
    w = wada.heatmap(rng.uniform(-np.pi, np.pi, 500), period=2 * np.pi)
    assert w["cmap"].type == "cyclic" and np.isclose(w["norm"].vmin, -np.pi)
    assert np.allclose(w["norm"](np.array([1., 1 + 2 * np.pi, 1 - 2 * np.pi])), w["norm"](1.))
    b = wada.heatmap(np.linspace(-11, 4, 200), border=0)
    low, high = b["cmap"](b["norm"](np.array([-.01, 0])))[:, :3] * 255
    assert distance(rgb_to_lab(low), rgb_to_lab(high)) > .1
    assert wada.heatmap(z, "Scarlet", center=0)["cmap"].groups[0] == (wada.color("Scarlet"),)
    assert wada.heatmap(z, cmap="viridis")["cmap"].name == "viridis"
    assert mpl.colormaps["viridis"].colorbar_extend is False        # matplotlib's own stays as it was
    assert wada.heatmap(np.ones(5))["norm"].vmin < 1
    f = wada.heatmap(np.linspace(0, 10, 100), focus=(5, 7), ignore=0)["cmap"].focus
    assert np.allclose(f, (.5, .7))


def test_missing_is_quiet_and_not_in_the_map():
    from wada.color import see_as
    pick, share = (wada.heatmap.__globals__[k] for k in ("missing_color", "MISSING"))
    for t, most in (("sequential", .02), ("diverging", .06), ("cyclic", .08)):
        strength = []
        for cmap in wada.colormap(t, count=15):
            x = from_hex(pick(cmap))[None]
            strength.append(chroma(rgb_to_lab(x))[0])
            for v in m.VISIONS:
                far = distance(look(rgb_to_lab(see_as(x, v))), look(rgb_to_lab(see_as(m._array(cmap), v)))).min()
                assert far >= share * (DISTINCT if v == "normal" else DISTINCT_CVD), (t, cmap.groups, v)
        assert np.median(strength) <= most, (t, np.median(strength))
    for name in ("afmhot", "viridis", "magma", "RdBu_r", "coolwarm"):
        assert chroma(rgb_to_lab(from_hex(pick(name))[None]))[0] < .03, name
    see_through = wada.heatmap(np.arange(12.), missing="none", strict=False)["cmap"]
    assert see_through.get_bad()[3] == 0                 # empty cells show what is beneath


def largest_step(name, parts):
    """The largest of so many equal parts of a map, compared with their average."""
    from wada.color import rgb_to_cam
    steps = np.linalg.norm(np.diff(rgb_to_cam(m._array(name, parts + 1)), axis=0), axis=1)
    return steps.max() / steps.mean()


def test_named_maps_are_uniform():
    """The guide says that no part of a named map is more than 1.5 times the average, 1.1 for viridis and over 2 for jet."""
    for parts in (32, 85):
        assert not {name: largest_step(name, parts) for name in wada.maps if largest_step(name, parts) > 1.5}
        assert round(largest_step("viridis", parts), 1) == 1.1 and largest_step("jet", parts) > 2


def test_linear():
    """Lightness climbs in a straight line in every sequential map, as the guide says, and linear=True does it for others."""
    import matplotlib.pyplot as plt
    bends = {name: m._bend(m._array(name)) for name, cmap in wada.maps.items() if cmap.type == "sequential"}
    assert bends.pop("moonrise") <= 2 and max(bends.values()) <= 1, bends
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        for name in ("cividis", "YlGn", "magma"):
            old, new = m._array(name), wada.optimize(name, linear=True)
            rgb = m._array(new)
            assert m._bend(old) > .5 and m._bend(rgb) < .2 and new.changes == ["lightness made straight"], name
            assert not new.broken and set(aims.missed(rgb.round(), "sequential")) <= set(aims.missed(old.round(), "sequential")), name
            assert distance(rgb_to_lab(old[[0, -1]]), rgb_to_lab(rgb[[0, -1]])).max() < .01, name          # the ends stay
            assert m._uneven(rgb) <= 1.5, name
        assert not wada.optimize("harvest", linear=True).changes and not wada.optimize("viridis").changes
        for name in ("jet", "hot"):                                # after a repair, and in a map whose steps are uneven already
            assert m._bend(m._array(wada.optimize(name, linear=True))) < .2, name
        fig, axes = plt.subplots(1, 2)
        images = [ax.imshow(np.arange(12.).reshape(3, 4), cmap=name) for ax, name in zip(axes, ("cividis", "RdBu"))]
        wada.optimize(fig, linear=True)
        assert m._bend(m._array(images[0].get_cmap())) < .2 and images[1].get_cmap().name == "RdBu"
        plt.close(fig)
    for thing in ("RdBu", "twilight", "tab10"):
        try:
            wada.optimize(thing, linear=True)
            raise AssertionError(thing)
        except ValueError as e:
            assert "linear is for" in str(e), e


def test_maps_are_finer_than_hex_codes():
    """add_map() smooths hex codes between their levels, and they still round to the same codes."""
    import tempfile
    from wada.build import add_map
    for name in ("winter_sky", "solstice"):
        codes = [to_hex(c) for c in m._array(name)]
        with tempfile.TemporaryDirectory() as work:
            file = add_map("copy", codes, wada.maps[name].type, file=Path(work) / "maps.json")
            rows = np.array(json.loads(file.read_text(encoding="utf-8"))["copy"]["colors"])
        assert [to_hex(c) for c in rows * 255] == codes, name
        assert largest_step(rows, 255) < .85 * largest_step(np.array([from_hex(c) for c in codes]) / 255, 255), name


def test_named_maps():
    """Named maps pass every check of their type, are registered with _r, and add_map() keeps it so."""
    import tempfile
    from wada.build import add_map
    for name, cmap in wada.maps.items():
        assert all(wada.check(cmap, cmap.type).values()), name
        assert not aims.missed(m._array(cmap).round(), cmap.type), name              # as on a screen, like the maps that wada makes
        assert mpl.colormaps[name].name == name and mpl.colormaps[name + "_r"].name == name + "_r"
        assert cmap.source, name
    for name, cmap in wada.maps.items():
        lab = rgb_to_lab(m._array(name))
        if cmap.type == "sequential":
            assert lab[0, 0] < lab[-1, 0], name                   # dark values first, as the guides say
        elif cmap.type == "cyclic":
            assert distance(lab[0], lab[-1]) < m.SEAM, name
        elif cmap.type == "isoluminant":
            assert np.ptp(lab[:, 0]) < .01, name
        else:
            assert lab[128, 0] < .25 if name == "jellyfish" else lab[128, 0] > .9, name       # dark or pale in the middle
    assert wada.heatmap(np.arange(12.), cmap="lightning")["cmap"].name.startswith("lightning")
    with tempfile.TemporaryDirectory() as work:
        file = Path(work) / "maps.json"
        for call, says in ((lambda: add_map("viridis", "lightning", file=file), "already has a map"),
                           (lambda: add_map("lightning", "lightning", file=wada.library._MAPS), "replace=True"),
                           (lambda: add_map("jet_copy", "jet", file=file), "wada.optimize"),
                           (lambda: add_map("Two Words", "gray", file=file), "lowercase")):
            try:
                call()
                raise AssertionError(says)
            except ValueError as e:
                assert says in str(e), e
        add_map("grey_even", wada.optimize("gray"), source="a test", file=file)
        assert list(json.loads(file.read_text(encoding="utf-8"))) == ["grey_even"]
    assert "grey_even" not in wada.maps                            # another file leaves wada's own alone


def test_light_maps():
    """lightness= sets both ends of a one-way map."""
    for groups, page in ((("Scarlet",), "white"), (("Blue",), "black"), ((), "white")):
        cmap = wada.colormap("sequential", *groups, lightness=(45, 97), background=page)
        L = rgb_to_lab(m._array(cmap))[:, 0]
        assert abs(L.min() - .45) < .01 and abs(L.max() - .97) < .01 and L[0] < L[-1], (groups, page)
        assert all(wada.check(cmap).values()) and not cmap.broken
    for type, lightness in (("sequential", (60, 70)), ("sequential", 65), ("sequential", (97, 45)), ("diverging", (45, 97)), ("isoluminant", (45, 97))):
        try:
            wada.colormap(type, "Scarlet", lightness=lightness)
        except ValueError as e:
            assert "lightness" in str(e), e
        else:
            raise AssertionError((type, lightness))


def test_isoluminant_maps():
    """One lightness, judged for typical vision only, which the report says. check() knows the type, and optimize() keeps it."""
    import matplotlib.pyplot as plt
    maps = [wada.colormap("isoluminant", ["Violet", "Golden Yellow"]), wada.colormap("isoluminant", ["Deep Lyons Blue", "Green", "Lemon Yellow"], lightness=60),
            *wada.colormap("isoluminant", count=3)]
    assert len(maps) == 5 and abs(rgb_to_lab(m._array(maps[1]))[:, 0].mean() - .6) < .01
    for cmap in maps:
        report = wada.check(cmap)
        assert report.type == "isoluminant" and all(report.values()) and "lightness range" not in report, report
        assert "distinct, normal" in report and "distinct, deutan" not in report and "by hue alone" in repr(report)
        assert np.ptp(rgb_to_lab(m._array(cmap))[:, 0]) < .01 and not cmap.broken
    lab = rgb_to_lab(m._array("lantana"))
    lab[:, 0] += .03 * np.sin(np.linspace(0, 9, len(lab)))              # lightness that wavers
    uneven = mpl.colors.ListedColormap(lab_to_rgb(lab) / 255, name="uneven")
    assert not wada.check(uneven)["constant lightness"]
    fixed = wada.optimize(uneven)
    assert all(wada.check(fixed).values()) and fixed.type == "isoluminant" and fixed.moved < .1, (fixed.changes, fixed.moved)
    with warnings.catch_warnings(record=True) as said:
        warnings.simplefilter("always")
        assert "distinct, normal" in wada.colormap("isoluminant", ["Scarlet", "Orange"]).broken
    assert any("Golden Yellow" in str(w.message) for w in said)
    fig, ax = plt.subplots()
    ax.imshow(np.arange(12.).reshape(3, 4), cmap="lagoon")
    for use in (lambda **k: wada.colormap("isoluminant", ["Violet", "Golden Yellow"], **k), lambda **k: wada.heatmap(np.arange(12.), cmap="lagoon", **k),
                lambda **k: wada.check(fig, **k)):
        for asked, times in ((True, 1), (False, 0)):                    # color-blind readers may not be able to read it
            with warnings.catch_warnings(record=True) as said:
                warnings.simplefilter("always")
                use(colorblind=asked)
            assert sum("by hue alone" in str(w.message) for w in said) == times, [str(w.message) for w in said]
    plt.close(fig)
    for call in (lambda: wada.colormap("isoluminant", "Blue"), lambda: wada.colormap("isoluminant", "Blue", "Yellow"),
                 lambda: wada.optimize("lantana", vivid=True)):
        try:
            call()
        except ValueError as e:
            assert "isoluminant" in str(e), e
        else:
            raise AssertionError("no error")


def test_a_ring_of_one_lightness():
    """A cyclic map of one lightness is judged for typical vision only, with a warning. Others still have to suit color-blind readers."""
    import matplotlib.pyplot as plt
    report, lab = wada.check("ceedee"), rgb_to_lab(m._array("ceedee"))
    assert report.type == "cyclic" and all(report.values()) and "constant lightness" in report and "distinct, deutan" not in report, report
    assert "by hue alone" in repr(report) and "distinct, deutan" in wada.check("anemone") and not wada.check("hsv")["distinct, deutan"]
    assert np.ptp(lab[:, 0]) < .01 and wada.optimize("ceedee").changes == []
    for size, fixed_flat in ((.02, True), (.05, False)):                    # nearly flat, and with waves of lightness
        waves = lab + np.c_[size * np.sin(np.linspace(0, 6 * np.pi, len(lab))), np.zeros((len(lab), 2))]
        uneven = mpl.colors.ListedColormap(lab_to_rgb(waves).clip(0, 255) / 255, name="uneven")
        fixed = wada.optimize(uneven)
        assert not all(wada.check(uneven).values()) and all(wada.check(fixed).values()) and m._flat_ring(m._array(fixed)) == fixed_flat
        assert ("one lightness all round, for typical vision only" in fixed.changes) == fixed_flat, fixed.changes
    fig, ax = plt.subplots()
    phase = np.linspace(0, 359, 30).reshape(5, 6)
    ax.imshow(phase, **wada.heatmap(phase, cmap="ceedee", period=360, colorblind=False))
    for use in (lambda **k: wada.heatmap(phase, cmap="ceedee", period=360, **k), lambda **k: wada.check(fig, **k)):
        for asked, times in ((True, 1), (False, 0)):
            with warnings.catch_warnings(record=True) as said:
                warnings.simplefilter("always")
                use(colorblind=asked)
            assert sum("by hue alone" in str(w.message) and "anemone" in str(w.message) for w in said) == times, [str(w.message) for w in said]
    plt.close(fig)


def test_a_page_too_grey_for_a_map():
    """Known at once, without trying every combination; strict=False gives the best try."""
    z = np.random.default_rng(0).random((12, 12))
    for center in (None, .5):
        try:
            wada.heatmap(z, center=center, background="#808080")
            raise AssertionError("no error")
        except ValueError as e:
            assert "on a page this grey" in str(e), e
        L = rgb_to_lab(m._array(wada.heatmap(z, center=center, background="#808080", strict=False)["cmap"]))[:, 0]
        assert .25 < np.ptp(L) < aims.FULL_RANGE


def test_heatmap_speaks_up():
    for call, words in ((lambda: wada.heatmap(10 ** np.linspace(0, 5, 400)), "log=True"),
                        (lambda: wada.heatmap(np.arange(1, 9), center=0), "one side"),
                        (lambda: wada.heatmap([0, 1, 2], log=True), "zero or negative")):
        with warnings.catch_warnings(record=True) as said:
            warnings.simplefilter("always")
            call()
        assert any(words in str(w.message) for w in said), words
    for call in (lambda: wada.heatmap([1, 2], center=0, period=1), lambda: wada.heatmap([np.nan]),
                 lambda: wada.heatmap([1, 2], border=5), lambda: wada.colormap("rainbow"),
                 lambda: wada.heatmap([1, 2], center=np.nan), lambda: wada.heatmap([1, 2], period=np.nan),
                 lambda: wada.colormap("cyclic", "Yellow"),             # no partner passes
                 lambda: wada.colormap("sequential", "Scarlet", "Blue"), lambda: wada.colormap(focus=(.8, .2)),
                 lambda: wada.heatmap([1, 2], "Scarlet", cmap="viridis"), lambda: wada.heatmap([-1], log=True)):
        try:
            call()
        except ValueError as e:
            assert len(str(e)) > 15
        else:
            raise AssertionError("no error")


def test_optimize():
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        same = wada.optimize("viridis")
        assert not same.changes and same.moved == 0 and np.allclose(m._array(same), m._array("viridis"))
        for name in ("afmhot", "coolwarm", "seismic", *NEWER[:1], "gray_r", "spring"):         # these are fine as they are
            assert wada.optimize(name).moved == 0, name
        for name in ("jet", "RdYlGn", "turbo", "Wistia", "gist_earth", "hsv"):
            fixed = wada.optimize(name)
            assert not fixed.broken and not good(fixed, fixed.type) and fixed.changes, name
        assert wada.optimize("RdBu", vivid=True).changes[-1] == "colors made stronger"
        h = wada.heatmap(np.random.default_rng(0).normal(size=(9, 9)), cmap="gnuplot2", optimize=True)
        assert h["cmap"].name == "gnuplot2_optimized"


def test_smooth():
    """smooth=True rounds sharp turns and makes lightness steady, in maps that pass. The example is a red to pink map made by
    hand, whose lightness nearly stops between two faster places."""
    stops = ["#2f0702", "#430701", "#580700", "#6e0500", "#840800", "#9a0d00", "#b01200", "#c71900", "#d7350c",
             "#e64d18", "#f46222", "#fd744e", "#ff837e", "#fe989f", "#e8adb1", "#e8c2c5", "#ebd6da", "#edeaee"]
    t, at = np.linspace(0, 1, 256), np.linspace(0, 1, len(stops))
    rose = [to_hex(c) for c in m.lab_to_rgb(np.stack([np.interp(t, at, x) for x in hex_to_lab(stops).T], 1))]

    def turn(lab, w=6):                                            # the sharpest, in degrees
        v = look(lab)[w:] - look(lab)[:-w]
        v = v / np.linalg.norm(v, axis=1)[:, None]
        return np.degrees(np.arccos(np.clip((v[w:] * v[:-w]).sum(1), -1, 1))).max()

    assert "steady lightness" in aims.missed(m._array(m.as_cmap(rose)), "sequential")          # no map of ours is like this
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        smooth = wada.optimize(rose, smooth=True)
        assert not wada.optimize(rose).changes and not smooth.broken and smooth.moved < .05
        old, new = hex_to_lab(rose), rgb_to_lab(m._array(smooth))
        assert aims.slowest(old[:, 0]) < aims.STALL and aims.slowest(new[:, 0]) > .55
        assert turn(new) < .6 * turn(old) and np.ptp(new[:, 0]) > np.ptp(old[:, 0]) - .02
        for name, share in (("harvest", .75), ("cividis", .6)):    # as hex codes, these pass, and turn sharply, harvest less so
            codes = [to_hex(c) for c in m._array(name)]
            lab = hex_to_lab(codes)
            assert not good(codes) and not wada.optimize(codes).changes
            better = wada.optimize(codes, smooth=True)
            assert not better.broken and "bends rounded" in better.changes and better.moved < .05
            assert turn(rgb_to_lab(m._array(better))) < share * turn(lab), name
        for name in ("RdBu", "twilight"):                          # on both sides of a two-sided map
            assert not wada.optimize(name, smooth=True).broken
        assert wada.optimize("viridis", vivid=True, smooth=True).changes[-1] == "colors made stronger"
    # a map that only starts slowly, next to black, does not stall
    assert aims.slowest(np.linspace(0, 1, 256) ** 2) > .95 and aims.slowest(np.ones(256)) == 1


def test_cyclic_on_the_full_circle():
    """A cyclic map is as good wherever it starts, and a repair leaves its hues in their places instead of making its
    first color the darkest one."""
    def turned(x, k):
        x = np.roll(x[:-1], k, 0)
        return np.vstack([x, x[:1]])

    with warnings.catch_warnings():
        warnings.simplefilter("error")
        for name in ("twilight", "solstice"):
            x = m._array(m.as_cmap(name))
            for k in (0, 40, 64, 170):
                assert all(wada.check(turned(x, k) / 255, "cyclic").values()), (name, k)
        x = m._array(m.as_cmap("solstice"))
        low = lambda k: m._judged(turned(x, k), "cyclic")["distinct, deutan"][:2]
        places = {round((p - k / 255) % 1, 1) % 1 for k in (0, 51) for p in low(k)}
        assert len(places) == 2, places                                     # places are told on the map as it was given
        coral = m._array(m.as_cmap(["#d7613c", "#cb92b4", "#b0aee8", "#bbc0f3", "#ebdde7", "#f4bca4", "#d7613c"]))
        assert not all(wada.check(coral / 255, "cyclic").values())
        for options in ({}, {"vivid": True}):
            fixed = wada.optimize(coral / 255, "cyclic", **options)
            a, b = rgb_to_lab(coral), rgb_to_lab(m._array(fixed))
            C = np.minimum(chroma(a), chroma(b))
            drift = np.degrees(abs((np.arctan2(a[:, 2], a[:, 1]) - np.arctan2(b[:, 2], b[:, 1]) + np.pi) % (2 * np.pi) - np.pi))
            assert not fixed.broken and (drift * C).sum() / C.sum() < 2, (options, (drift * C).sum() / C.sum())
            assert drift[C > .04].max() < 10 and .4 < b[0, 0] < .75          # coral stays coral, not a dark rust
        assert wada.optimize(coral / 255, "cyclic").moved < .02              # it only has to be spaced more evenly


def test_join_two_maps():
    """Two finished maps become one, for two parts of a figure. Loops are judged as loops, and no color may be in both."""
    tide = m.as_cmap(
             ["#242960", "#1e3c88", "#0e4eb5", "#0f61de", "#2d7af7", "#5794fa", "#7fadfa", "#a9c2f6", "#cdd4f7",
              "#c0bae0", "#b29fce", "#a085c0", "#8d6cb2", "#77579a", "#5f467f", "#43386d", "#242960"])
    ember = m.as_cmap(
             ["#501f18", "#702a15", "#92340c", "#b5420f", "#d95115", "#f66933", "#fa8c66", "#f7ad97", "#f7c9c0",
              "#e0b1b1", "#d0979e", "#c47c87", "#ae6671", "#93545f", "#79444c", "#633234", "#501f18"])
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        both = wada.join(tide, ember)
    report = wada.check(both)                                               # known as joined without being told
    assert not both.broken and all(report.values()) and report.type == "joined" and both.N == 512
    assert "no seam" in report and "clear border" not in report
    assert np.allclose(both.colors[:256] * 255, m._array(tide)) and both.parts == (tide, ember)
    with warnings.catch_warnings(record=True) as told:
        warnings.simplefilter("always")
        ordinary = wada.join("twilight", "solstice")                        # each uses both sides of the color circle
    assert "sides differ" in ordinary.broken and "one side of the color circle" in str(told[0].message)
    one_way = wada.colormap("joined", seed=2)
    x = m._array(one_way)
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        again = wada.join(m.as_cmap(x[:128] / 255), m.as_cmap(x[128:] / 255))
    assert "sides differ" not in again.broken and "clear border" in wada.check(again)
    for wrong, words in ((lambda: wada.optimize(both), "optimize each"), (lambda: wada.join("solstice", "Scarlet"), "mix")):
        try:
            wrong()
        except ValueError as e:
            assert words in str(e)
        else:
            raise AssertionError(words)
    assert wada.join(1, 2).id is None                                       # colors join as before


def _raises(words, call, *args, **options):
    try:
        call(*args, **options)
    except ValueError as e:
        assert words in str(e), e
    else:
        raise AssertionError(words)


BLUE_AND_ORANGE = ["#2d2b4d", "#2450a4", "#3a78e2", "#77a7f9", "#c6d6fd", "#a0a3d0", "#7775ad", "#554d7d", "#432532",
                   "#8a3922", "#c85529", "#f18864", "#fdc6bb", "#cf9494", "#a4676c", "#6e4650", "#2d2b4d"]
EIGHT = ["black", "red", "white", "blue", "black", "violet", "green", "orange", "black"]


def test_several_turns():
    """A map of your own may go round more than once in its cycle, for values that repeat after two turns or more."""
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        for name in ("twilight", "twilight_shifted", "hsv", "solstice", "jellyfish_circle"):
            assert m.turns_of(m.as_cmap(name)) == 1, name
        three = ["#111111", "#dd3333", "#eeeeee", "#dd3333", "#111111", "#2288ff", "#eeeeee", "#2288ff", "#111111", "#22aa22", "#eeeeee",
                 "#22aa22", "#111111"]
        assert m.turns_of(m.as_cmap(EIGHT)) == 2 and m.turns_of(m.as_cmap(three)) == 3
        two = wada.optimize(BLUE_AND_ORANGE)
        report = wada.check(two)
        assert not two.broken and all(report.values()) and two.turns == report.turns == 2 and "2 turns" in repr(report)
        x = m._array(two, 511)
        for k in range(0, 510, 30):                                         # it may start anywhere
            r = np.roll(x[:-1], k, 0)
            assert all(wada.check(np.vstack([r, r[:1]]) / 255).values()), k
        eight = wada.optimize(EIGHT, colorblind=False)
        assert not eight.broken and eight.turns == 2
        a, b = rgb_to_lab(m._array(m.as_cmap(EIGHT), 511)), rgb_to_lab(m._array(eight, 511))
        C = np.minimum(chroma(a), chroma(b))
        drift = np.degrees(abs((np.arctan2(a[:, 2], a[:, 1]) - np.arctan2(b[:, 2], b[:, 1]) + np.pi) % (2 * np.pi) - np.pi))
        assert (drift * C).sum() / C.sum() < 25                             # the colors stay about where they were
        white = ["#f4f0ea", "#c85529", "#401a0a", "#a4577a", "#f4f0ea", "#3a78e2", "#101a40", "#3f8a80", "#f4f0ea"]
        pale = wada.optimize(white, colorblind=False)                       # turns that meet in white still do
        assert not pale.broken and pale.turns == 2 and pale.moved < .14 and rgb_to_lab(m._array(pale))[0, 0] > .85
    again = np.vstack([m._array(m.as_cmap("twilight"))[:-1], m._array(m.as_cmap("twilight"))]) / 255
    report = wada.check(again, turns=2)
    assert not report["distinct, normal"] and report["even rate"]           # both turns have the same colors
    with warnings.catch_warnings(record=True) as told:
        warnings.simplefilter("always")
        assert wada.optimize(EIGHT).broken                                  # red and orange, blue and violet
    assert "one side of the color circle" in str(told[-1].message).replace("to one side", "one side")
    z = np.linspace(0, 4 * np.pi, 50).reshape(5, 10)
    look = wada.heatmap(z, period=4 * np.pi, cmap=two)
    assert look["cmap"].turns == 2 and look["norm"].vmax == 4 * np.pi
    _raises("go round once", wada.heatmap, z, period=4 * np.pi, turns=2)
    _raises("goes with period", wada.heatmap, z, turns=2)
    _raises("cyclic maps", wada.check, "viridis", "sequential", turns=2)


def test_legend():
    """A cyclic map gets a color wheel, a spiral for several turns, or a straight bar; the checks take each for a colorbar."""
    import matplotlib.pyplot as plt
    y, x = np.mgrid[-1:1:30j, -1:1:30j]
    angle = np.arctan2(y, x)
    said = lambda ax: {t.get_text() for t in ax.texts}
    two = wada.optimize(BLUE_AND_ORANGE)
    cases = [(angle, {}, 2 * np.pi, {}, {"0", "π/2", "±π", "−π/2"}),
             (np.degrees(angle) % 360, {}, 360, {"zero": "N", "clockwise": True}, {"0°", "90°", "180°", "270°"}),
             (angle * 12 / np.pi % 24, {}, 24, {}, {"0", "6", "12", "18"}),
             (angle * 2 + 2 * np.pi, {"cmap": two}, 4 * np.pi, {}, {"0, 2π", "π/2, 5π/2", "π, 3π", "3π/2, 7π/2"})]
    for z, options, period, wheel, words in cases:
        fig, ax = plt.subplots(layout="constrained")
        im = ax.imshow(z, **wada.heatmap(z, period=period, **options))
        key = wada.legend(im, label="Phase", **wheel)
        assert words <= said(key) and key.get_title() == "Phase", said(key)
        mesh, = key.collections
        corners = mesh.get_coordinates()
        a, inner = np.arctan2(*corners.mean(0)[:, ::-1].T), np.hypot(*corners[0].T)
        assert (np.ptp(inner) > .1) == (period == 4 * np.pi)                # a spiral, that starts inside
        if period == 2 * np.pi:                                             # a direction points to its own color
            at = [int(abs(np.exp(1j * a) - np.exp(1j * w)).argmin()) for w in (0, 1, -2)]
            values = np.asarray(mesh.get_array()).ravel()
            assert np.allclose(values[at], (0, 1, -2), atol=.05)
            assert abs(corners.mean(0)[at[0]] - (corners.mean(0)[at[0]][0], 0)).max() < .05
            im.set_cmap("twilight")
            assert mesh.get_cmap().name == "twilight"                       # it follows its plot
        assert all(wada.check(fig).values())
        wada.preview(fig)
        fig, ax = plt.subplots()
        bar = wada.legend(ax.imshow(z, **wada.heatmap(z, period=period, **options)), shape="bar", label="Phase")
        ticks = {t.get_text() for t in bar.get_yticklabels()}
        assert {w for each in words for w in each.split(", ")} - {"±π"} <= ticks and bar.get_ylabel() == "Phase", ticks
        plt.close("all")
    fig, ax = plt.subplots()
    own = ax.inset_axes([.7, .7, .3, .3])
    assert wada.legend(ax.scatter(x, y, c=angle, **wada.heatmap(angle, period=2 * np.pi)), cax=own) is own
    assert len(wada.legend("twilight").figure.axes) == 1 and len(wada.legend(wada.heatmap(angle, period=2 * np.pi)).figure.axes) == 1
    _raises("not cyclic", wada.legend, "viridis")
    _raises("shape", wada.legend, "twilight", shape="round")
    plt.close("all")


def test_insert():
    """A map or a color inside another highlights a range: it can be seen there by everyone, and lightness still follows the values."""
    grey = m.as_cmap("gray")
    x = lambda c: rgb_to_lab(m._array(c, 1025))
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        for base, highlight, low, high in ((grey, "hearth", .45, .75), (grey, "orange", .5, .7), ("viridis", "hearth", .4, .6),
                                           ("lightning", "orange", .4, .7)):
            new = wada.insert(base, highlight, low, high)
            report = wada.check(new)
            assert not new.broken and all(report.values()), (highlight, new.broken)
            assert report.worst["highlight stands out, deutan"][-1] >= 1
            old, t = x(m.as_cmap(base)), np.linspace(0, 1, 1025)
            assert abs(x(new)[:, 0] - old[:, 0]).max() < .02                # lightness as it was
            outside = (t < low - .002) | (t > high + .002)
            assert distance(x(new)[outside], old[outside]).max() < .02      # and the rest is as it was
        z = np.linspace(0, 10, 200).reshape(10, 20)
        look = wada.heatmap(z, cmap=grey, ignore=0)
        new = wada.insert(look, "orange", 5, 7)                             # values of the data
        assert new["norm"] is look["norm"] and np.allclose(new["cmap"].inserted, (.5, .7)) and "inserted" not in vars(look["cmap"])
        bad = rgb_to_lab(np.array(new["cmap"].get_bad()[:3])[None] * 255)
        assert distance(bad, x(new["cmap"])).min() > .05                    # missing data keep a color of their own
        assert wada.insert(look, "orange", 6, strict=False)["cmap"].inserted[0][1] == 1   # to the end of the map
        mpl.colormaps.register(new["cmap"], name="with_a_highlight", force=True)
        assert wada.check("with_a_highlight") == wada.check(new["cmap"]) and all(wada.check("with_a_highlight").values())
        mpl.colormaps.unregister("with_a_highlight")
        assert len(wada.insert(wada.insert(grey, "purple", .3, .45), "orange", .5, .7).inserted) == 2
        dark = x(wada.insert("gray_r", "hearth", .2, .6))
        assert np.diff(dark[:, 0]).max() < .02                              # turned round to go the way of the map
        as_it_is = wada.insert(grey, ["#7a1f3d", "#e8894a"], .4, .6, steady=False, strict=False)
        assert distance(x(as_it_is)[[415, 610]], rgb_to_lab(np.array([from_hex("#7a1f3d"), from_hex("#e8894a")]))).max() < .05
    with warnings.catch_warnings(record=True) as told:
        warnings.simplefilter("always")
        wada.insert("viridis", "teal", .4, .6)
        wada.insert(grey, "orange", .95, 1)
        wada.insert(grey, wada.optimize("jet"), .3, .8)                     # its teal is a grey to some color-blind readers
    assert "'orange' would stand out" in str(told[0].message) and "too pale" in str(told[1].message)
    assert "too little" in str(told[2].message)
    _raises("places on the map", wada.insert, "gray", "orange", 3, 5)
    _raises("outside the map", wada.insert, look, "orange", 90, 100)
    _raises("below", wada.insert, "gray", "orange", .8, .5)
    _raises("classes", wada.insert, wada.heatmap(z, bins=[0, 3, 6, 10]), "orange", 3, 6)
    _raises("optimize the map", wada.optimize, new["cmap"])


def _span(cmap):
    """How far the hue turns from one end of a map to the other, in degrees, where there is enough color to see one."""
    lab = rgb_to_lab(m._array(m.as_cmap(cmap)))
    h = np.unwrap(np.arctan2(lab[:, 2], lab[:, 1])[chroma(lab) > .04])
    return np.degrees(h[-1] - h[0])


def test_keep_hues():
    """A repair keeps the hues of a rainbow, in their order; with keep_hues=False, they come closer together."""
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        for name in ("jet", "nipy_spectral"):
            fixed = wada.optimize(name)
            assert not fixed.broken and .75 < _span(fixed) / _span(name) < 1.1, (name, _span(name), _span(fixed))
        near = wada.optimize("jet", keep_hues=False)
        assert not near.broken and .3 < _span(near) / _span("jet") < .55 and "closer together" in " ".join(near.changes)
        look = wada.heatmap(np.random.default_rng(0).normal(size=(9, 9)), cmap="jet", optimize=True, ignore=0)
        assert np.allclose(m._array(look["cmap"]), m._array(wada.optimize("jet")), atol=1.5)
    try:
        wada.optimize("tab10", keep_hues=False)
        assert False
    except ValueError as e:
        assert "keep_hues is for a colormap" in str(e)


def test_optimize_keeps_what_the_map_has():
    """A repaired map still looks like itself: it keeps most of its range of lightness and of its color, RdYlGn runs from
    red through yellow to green, and a map from black to white still does. `moved` is how far one place moved at most."""
    lab = lambda cmap: rgb_to_lab(m._array(m.as_cmap(cmap)))
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        for name in ("turbo", "gist_earth", "RdYlGn"):
            fixed = wada.optimize(name)
            old, new = lab(name), lab(fixed)
            assert not fixed.broken and np.ptp(new[:, 0]) > .85 * np.ptp(old[:, 0]) and chroma(new).mean() > .6 * chroma(old).mean(), name
            assert abs(distance(old, new).max() - fixed.moved) < .001, name
            assert name == "turbo" or fixed.moved < .16, (name, fixed.moved)
        red, yellow, green = np.degrees(np.arctan2(*lab(wada.optimize("RdYlGn"))[[20, 118, 235]][:, 2:0:-1].T)) % 360
        assert red < 40 and 90 < yellow < 125 and 130 < green < 200
    for call in (lambda: wada.optimize("flag"), lambda: wada.optimize("tab10", "sequential"),     # not one path
                 lambda: wada.optimize("viridis", "cyclic"), lambda: wada.optimize("viridis", "rainbow"),
                 lambda: wada.heatmap([1, 2], optimize=True)):
        try:
            call()
        except ValueError as e:
            assert len(str(e)) > 15
        else:
            raise AssertionError("no error")


def test_a_middle_is_nearly_grey():
    """A two-sided map has a nearly grey middle, so jet and rainbow are none. Repaired as one, their color fades toward the
    middle and both ends stay dark."""
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        for name in ("jet", "rainbow"):
            assert not wada.check(name, "diverging")["neutral middle"], name
            fixed = wada.optimize(name, "diverging")
            new = rgb_to_lab(m._array(fixed))
            assert not fixed.broken and all(wada.check(fixed, "diverging").values()) and "middle" in " ".join(fixed.changes), name
            assert chroma(new)[118:138].max() < .13 and new[128, 0] > .85 and new[[0, -1], 0].max() < .6, name
        for name in ("RdYlBu", "RdYlGn", "Spectral", "BrBG", "coolwarm", *NEWER[1:]):                 # pale yellow will do
            assert wada.check(name, "diverging")["neutral middle"], name


def test_second_trial_heatmaps():
    """What the replot trial found: classes too close, clipped extremes, marks lost on cells or in grey."""
    def said(call):
        with warnings.catch_warnings(record=True) as w:
            warnings.simplefilter("always")
            out = call()
        return out, " | ".join(str(x.message) for x in w)

    z = np.random.default_rng(1).normal(0, 1, (20, 30))
    assert not said(lambda: wada.heatmap(z))[1]                              # nothing clipped worth saying
    z[0, :12] = 40
    assert "ignore=0" in said(lambda: wada.heatmap(z))[1]
    assert "most extreme" not in said(lambda: wada.heatmap(z, ignore=0))[1]
    g = np.random.default_rng(1).gamma(2, 3, (20, 30))
    edges = lambda n: list(np.quantile(g, np.linspace(0, 1, n + 1)))
    assert "too close to tell apart" in said(lambda: wada.heatmap(g, bins=edges(9)))[1]
    assert not said(lambda: wada.heatmap(g, bins=edges(5)))[1]
    assert "hard to see on some of its cells" in said(
        lambda: wada.heatmap(g, avoid=["#ffffff", "#d70706"], background="#191919", ignore=0))[1]
    look = wada.heatmap(g, ignore=0)
    marks = wada.check({"Short": "#d70706", "Ink": "#111314"}, avoid=look["cmap"], grey=True, background="white")
    assert "unlike the heatmap in grey" in marks and not marks["unlike the heatmap in grey"]
    fixed, text = said(lambda: wada.optimize({"Short": "#d70706", "Ink": "#111314"}, avoid=look["cmap"],
                                             grey=True, background="white", keep=["Ink"]))
    assert "unlike the heatmap in grey" in fixed.broken and "outline" in text


def test_margins():
    """check() of a colormap says where each rule is met least well, and by how much."""
    import matplotlib as mpl
    for name in ("viridis", "jet", "hsv", "flag", "RdYlGn", "twilight", "gray", "lagoon", "ceedee"):
        for type in (None, *m.TYPES):                    # also a type that does not fit: this crashed
            c = wada.check(name, type, background="white")
            assert list(c.worst) == list(c), name
            for rule, w in c.worst.items():
                assert (w[-1] >= 1) == c[rule] and w[-1] >= 0, (name, type, rule, w)
                assert len(w) in (2, 3) and all(0 <= x <= 1 for x in w[:-1]), (name, type, rule, w)
    jet = wada.check("jet")
    assert jet.type == "sequential" and "FAIL  lightness direction: at 0.64 of the map" in repr(jet)   # where jet starts to darken
    assert wada.check("viridis").worst["lightness direction"][-1] == np.inf  # nothing against it
    # the number behind a margin: lightness from white to black is 1, and the limit is .25
    assert wada.check(["#000000", "#ffffff"], "sequential").worst["lightness range"] == (0, 1, 4)
    # a kink put into a smooth map is found where it was put
    for at in (.3, .7):
        t = np.linspace(0, 1, 256)
        L = .2 + .7 * t - .08 * np.exp(-((t - at) / .02) ** 2)
        c = wada.check(np.repeat(m.lab_to_rgb(np.c_[L, 0 * t, 0 * t])[:, :1] / 255, 3, 1), "sequential")
        assert not c["lightness direction"] and abs(c.worst["lightness direction"][0] - at) < .06
        assert not c["even rate"] and abs(c.worst["even rate"][0] - at) < .08
    import matplotlib.pyplot as plt
    fig, ax = plt.subplots()
    ax.imshow(np.random.default_rng(0).random((6, 6)), cmap="jet")
    seen = wada.check(fig)
    assert set(seen.worst) == set(seen) and seen.worst["map jet: even rate"] == jet.worst["even rate"]
    assert "map jet: lightness direction: at" in "".join(t.get_text() for t in wada.preview(fig).texts)
    plt.close("all")
    try:
        wada.optimize("viridis", "diverging")
        assert False
    except ValueError as e:
        assert "no middle" in str(e)


def test_avoid_looks_through_every_map():
    """Only 12 maps were tried, and then heatmap() said that no map keeps clear, or gave a grey one."""
    from wada.heatmap import _clear_of
    z = np.random.default_rng(0).normal(size=(20, 20))
    for avoid, options in ((["#17becf"], {"center": 0}), (["#ff7f0e"], {"period": 6}), (["#2ca02c", "#9467bd"], {})):
        with warnings.catch_warnings(record=True) as told:
            warnings.simplefilter("always")
            look = wada.heatmap(z, avoid=avoid, **options)["cmap"]
        assert not any("shares colors" in str(w.message) or "every hue" in str(w.message) for w in told), avoid
        assert _clear_of(look, [from_hex(h) for h in avoid], True) >= 1 and not good(look), avoid
        assert chroma(rgb_to_lab(m._array(look))).max() > .04                # and it has a hue


def test_check_knows_a_border():
    """A map from heatmap(border=) has a jump on purpose, so check(), check(fig) and optimize() judge each side by itself."""
    import matplotlib.pyplot as plt
    z = np.linspace(-400, 500, 400).reshape(20, 20)
    for seed in range(4):
        cmap = wada.heatmap(z, border=0, seed=seed)["cmap"]
        report = wada.check(cmap)
        assert report.type == "joined" and all(report.values()), report
        assert wada.optimize(cmap).changes == []
    fig, ax = plt.subplots()
    fig.colorbar(ax.imshow(z, **wada.heatmap(z, border=0)), ax=ax)
    assert all(wada.check(fig).values()), wada.check(fig)
    assert not wada.optimize(fig).changes
    plt.close(fig)
    from matplotlib.colors import ListedColormap
    assert not all(wada.check(ListedColormap(cmap(np.arange(cmap.N)))).values())       # the same colors from elsewhere


def test_joined_maps_on_file():
    """Each combination has its joined map on file, or that it makes none, just as it would be made now."""
    from wada import library, roles
    combos = list(library.combinations.values())
    assert set(m._joined()) == {" ".join(c.colors) for c in combos}, "run python -m wada.build joined"
    for c in combos[5::70]:
        assert json.loads(json.dumps(roles._map(c.colors, "joined"))) == m._joined()[" ".join(c.colors)], c.id


def test_default_heatmap_is_lightning():
    """It runs from dark to light on every page, and every wish for other colors still gets a made map."""
    z = np.linspace(0, 1, 100).reshape(10, 10)
    name = lambda **how: wada.heatmap(z, **how)["cmap"].name
    assert name() == name(background="#f4f1ea") == name(log=False, limits=(0, .5), extend="max") == "lightning"
    assert name(background="black") == name(background="#191919") == "lightning"
    for how in ({"seed": 1}, {"soft": True}, {"focus": (.2, .4)}, {"center": .5}, {"avoid": wada.maps["lightning"]}):
        assert "lightning" not in name(**how), how
    assert "lightning" not in wada.heatmap(z, "Blue")["cmap"].name


def test_made_heatmaps_run_from_dark_to_light():
    """Also when the page is light, and `focus` still means the values that were named."""
    z = np.linspace(0, 1, 100).reshape(10, 10)
    for page in ("white", "black"):
        for colors, how in (((), {}), ((), {"seed": 1}), (("Scarlet",), {}), (("Scarlet",), {"soft": True}), ((), {"avoid": wada.maps["lightning"]}),
                            (("Scarlet",), {"bins": [0, .3, .6, 1]}), (("Scarlet",), {"focus": (.1, .4)})):
            cmap = wada.heatmap(z, *colors, background=page, ignore=0, **how)["cmap"]
            first, last = wada.lightness([mpl.colors.to_hex(c) for c in cmap([0., 1.])])
            assert first < last, (page, colors, how)
        made = wada.colormap("sequential", "Scarlet", background=page)
        assert np.array_equal(made(np.arange(256)), wada.heatmap(z, "Scarlet", background=page)["cmap"](np.arange(256))), page
    for focus in ((.1, .4), (.4, .6), (.6, .9)):
        cmap = wada.heatmap(z, "Scarlet", focus=focus, ignore=0)["cmap"]
        assert np.allclose(cmap.focus, focus)
        strength = np.ptp(cmap(np.linspace(0, 1, 101))[:, :3], axis=1)
        assert focus[0] - .05 <= strength.argmax() / 100 <= focus[1] + .05


if __name__ == "__main__":
    for name, test in list(globals().items()):
        if name.startswith("test_"):
            test()
            print("ok  ", name)
