"""sweep(), palette(), avoid= and colormaps from elsewhere."""
import json
import os
import tempfile
import warnings
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib as mpl
import matplotlib.pyplot as plt
import numpy as np
import wada
from matplotlib.colors import LinearSegmentedColormap, to_hex
from wada.color import chroma, contrast, from_hex, hex_to_lab
from wada.colormaps import _array
from wada.relations import related
from wada.roles import clearance


def quiet(call, *a, **k):
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        return call(*a, **k)


def fails(call, *words):
    try:
        quiet(call)
    except (ValueError, KeyError) as e:
        assert all(w in str(e) for w in words), (words, str(e))
    else:
        raise AssertionError(f"no error about {words}")


def clear(colors, cmap):
    return clearance(colors, _array(cmap)).min() >= .97


def temp():
    return os.path.join(tempfile.mkdtemp(), "paper.json")


# ---- avoid

def test_colormaps_from_elsewhere():
    rgb = mpl.colormaps["afmhot"](np.linspace(0, 1, 256))
    file = Path(tempfile.mkdtemp()) / "map.txt"
    np.savetxt(file, rgb[:, :3])
    np.savetxt(file.with_suffix(".csv"), (rgb[:, :3] * 255).round(), delimiter=",", fmt="%d")
    forms = [mpl.colormaps["afmhot"], rgb, rgb[:, :3], (rgb * 255).round().astype(int), rgb.tolist(), file, str(file),
             file.with_suffix(".csv"), [to_hex(c) for c in rgb],
             ["rgb({}, {}, {})".format(*(c[:3] * 255).round().astype(int)) for c in rgb]]
    want, pick = wada.check("afmhot"), wada.suggest(2, avoid="afmhot", count=1)[0].colors
    for f in forms:
        assert np.abs(_array(f) - _array("afmhot")).max() <= 1.01
        assert wada.check(f) == want
        assert wada.heatmap([1, 2, 3], cmap=f)["cmap"].N == 256
        assert wada.suggest(2, avoid=f, count=1)[0].colors == pick
    own = LinearSegmentedColormap.from_list("own", ["black", "#804000", "white"])
    assert clear(wada.sweep([1, 2, 3], avoid=own).colors, own)
    pair, name = {"A": "red", "B": "green"}, ["A", "B"]                       # an empty list: nothing to stay clear of
    assert wada.palette(name, avoid=[]).colors == wada.palette(name).colors and wada.match(pair, avoid=[]) == wada.match(pair)
    assert wada.check(pair, avoid=[]) == wada.check(pair) and wada.optimize(pair, avoid=[]) == wada.optimize(pair)
    assert wada.optimize({"A": ("red", .5)}, avoid=[], use="lines") == wada.optimize({"A": ("red", .5)}, use="lines")
    assert wada.sweep([1, 2, 3], avoid=[]).colors == wada.sweep([1, 2, 3]).colors
    assert wada.suggest(2, avoid=[], count=1)[0].colors == wada.suggest(2, count=1)[0].colors
    for name in mpl.colormaps:
        if not name.startswith("wada"):
            assert len(_array(name)) == 256
    fails(lambda: wada.check("virdis"), "viridis")
    fails(lambda: wada.heatmap([1, 2, 3], focus=(8, 9)), "within the limits")
    fails(lambda: wada.sweep([1, 2, 3], center=np.nan), "center must be a number")
    fails(lambda: wada.check(np.full((5, 3), 300)), "255")
    fails(lambda: wada.check(np.zeros(5)), "row")


# ---- sweep

def test_sweep():
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        for n in (1, 2, 3, 5):
            for page, white in (("white", True), ("black", False)):
                s = wada.sweep(range(n), background=page)
                light = hex_to_lab(list(s.colors))[:, 0]
                assert min(contrast(h, "#ffffff" if white else "#000000") for h in s.colors) >= 3
                assert (np.diff(light) < 0).all() if white else (np.diff(light) > 0).all()
        s = wada.sweep([40, 10, 20], "Scarlet")
    assert s.colors == (s(40), s(10), s(20)) and s.groups == ((wada.color("Scarlet"),),)
    light = [hex_to_lab([s(v)])[0, 0] for v in (10, 20, 40)]
    assert light[1] - light[2] > 1.7 * (light[0] - light[1])            # spacing follows the values
    r = wada.sweep([10, 20, 40], "Scarlet", reverse=True)
    assert hex_to_lab([r(10)])[0, 0] < hex_to_lab([r(40)])[0, 0]
    for c in list(wada.colors.values())[::9]:
        assert min(contrast(h, "#ffffff") for h in quiet(wada.sweep, range(6), c).colors) >= 3


def test_sweep_around_a_center():
    s = quiet(wada.sweep, range(-50, 51, 10), center=0)
    lab = hex_to_lab(list(s.colors))
    assert chroma(lab)[5] < .02 and contrast(s(0), "#ffffff") >= 3
    assert np.allclose(lab[:5, 0], lab[:5:-1, 0], atol=.02)              # +30 and -30 equally dark
    assert not related(s(-50), s(50))
    with warnings.catch_warnings(record=True) as said:                  # green and brown ends
        warnings.simplefilter("always")
        wada.sweep([0, 1], "#437742", "#7c4226", center=.5)
    assert "look alike to some color-blind readers" in str(said[0].message)
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        for other in ("Blue", "Peacock Blue", "Violet"):                # the advice in that warning
            two = wada.sweep([0, 1], "Orange", other, center=.5)
            assert clearance([two(0)], np.array([from_hex(two(1))]), mark="line")[0] >= 1
    one = quiet(wada.sweep, [0, 10, 20, 40], "Blue", "Scarlet", center=0)
    assert chroma(hex_to_lab([one(0)]))[0] < .02


def test_sweep_around_a_center_passes_check():
    """Its colorbar is judged as shades for lines, not as a heatmap, but two sides that look alike still fail."""
    values = [-2, -1, 0, 1, 2]
    for background in ("white", "black"):
        for seed in range(5):
            shade = wada.sweep(values, center=0, background=background, seed=seed)
            report = wada.check(shade.cmap)
            assert all(report.values()) and "sides differ" in report, (background, seed, report)
            assert not wada.check(shade.cmap, "diverging")["lightness range"]      # as a heatmap it would be too mild
    fig, ax = plt.subplots()
    shade = wada.sweep(values, center=0)
    for v in values:
        ax.plot([0, 1], [v, v + 1], color=shade(v), lw=3)
    fig.colorbar(shade.bar, ax=ax)
    assert all(wada.check(fig).values()), wada.check(fig)
    assert not wada.optimize(fig).changes
    plt.close(fig)
    same = wada.sweep(values, "Blue", "Blue", center=0, strict=False)
    assert not wada.check(same.cmap)["sides differ"]


def test_sweep_avoids_a_heatmap_and_speaks_up():
    assert clear(wada.sweep(range(5), avoid="afmhot").colors, "afmhot")
    for name in ("viridis", "cividis"):                  # lines are told from a map as lines, as check() does
        r = wada.check(wada.sweep([1, 2, 3, 4], avoid=name).colors, type="categorical", avoid=name, use="lines")
        assert r["unlike the heatmap"], (name, r.worst)
    for call, words in ((lambda: wada.sweep(range(9)), "hard to tell"), (lambda: wada.sweep([1, 2, 4, 900]), "log=True"),
                        (lambda: wada.sweep([1, 2, 3], "Orange", avoid="afmhot"), "heatmap")):
        with warnings.catch_warnings(record=True) as said:
            warnings.simplefilter("always")
            call()
        assert any(words in str(w.message) for w in said), words
        with warnings.catch_warnings():
            warnings.simplefilter("error")
            wada.sweep(range(9), strict=False)
    s = wada.sweep([10, 20])
    for bad in (lambda: s(30), lambda: s(np.nan)):
        fails(bad, "outside")
    fails(lambda: wada.sweep(["a", "b"]), "palette")
    fails(lambda: wada.palette(3), "name the things")
    fails(lambda: wada.palette(["A"], seed="x"), "whole number")
    fails(lambda: s([10, 20]), "one value at a time")
    fails(lambda: wada.sweep([0, 1], log=True), "positive")
    fails(lambda: wada.sweep([]), "at least one")
    fig, ax = plt.subplots()
    fig.colorbar(s.bar, ax=ax)
    fig.canvas.draw()
    plt.close(fig)


# ---- palette

def test_palette_keeps_its_colors():
    file = temp()
    first = {"STS": ["center", "edge"], "ESR": 3, "Reference": "Black"}
    p = quiet(wada.palette, first, file, avoid="afmhot")
    old, raw = p.families, Path(file).read_text()
    assert wada.palette(first, file, avoid="afmhot").families == old and Path(file).read_text() == raw
    assert wada.palette(file).families == wada.palette(file=file).families == old
    assert p["Reference"] == wada.color("Black") and p["center"] == p["STS", 0] == p["STS", "center"] == p["STS"][0]
    assert p.reserved
    more = quiet(wada.palette, {"Rabi": 2}, file, avoid="afmhot")         # later, from another script
    assert {k: v for k, v in more.families.items() if k != "Rabi"} == old and len(more["Rabi"]) == 2
    every = [h for m in more.families.values() for h in m.values()]
    d = wada.roles.separation(every)
    assert d["normal"] >= .10 and min(d[v] for v in ("deutan", "protan", "tritan")) >= .05
    assert clear([h for h in every if h != wada.color("Black")], "afmhot")
    assert json.loads(Path(file).read_text())["colors"]["Rabi"]["1"] == more["Rabi"][0]
    assert more["center"] in repr(more)


def test_palette_grows():
    file = temp()
    a = quiet(wada.palette, {"A": 2, "B": 1}, file, seed=2)
    b = quiet(wada.palette, {"A": 3}, file)
    assert b["A"][:2] == a["A"] and len(b["A"]) == 3 and b["B"] == a["B"]
    c = quiet(wada.palette, {"A": ["low", "mid", "high"]}, file)          # members get names
    assert c["A"] == b["A"] and c["mid"] == b["A", 1]


def test_palette_in_the_order_of_the_call():
    """blue, orange, teal, ink, light = palette({...}).colors.values() made the control black and the text purple: colors
    that were given came first, and quiet greys last."""
    ask = {"Grid": "quiet", "Control": 1, "Ink": "Black", "Dose": ("shades", ["low", "high"]), "Other": 1}
    flat, use = ["Grid", "Control", "Ink", "Dose low", "Dose high", "Other"], {"Ink": "text", "Grid": "guides", "rest": "areas"}
    p = quiet(wada.palette, ask, use=use, room=0, background=["white", "#191919"])
    for q in (p, p.on("#191919")):
        assert list(q.colors) == flat and list(q.families) == list(ask) and list(q.colors.values()) == [q[n] for n in flat]
        assert [line.split("  ")[0] for line in repr(q).splitlines()[:6]] == [n.replace("Dose ", "Dose, ") for n in flat]
    file = temp()                                        # with a file, the call decides too
    quiet(wada.palette, {"Control": 1, "Dose": ("shades", ["high", "low"]), "Ink": "Black"}, file, use="areas", room=0)
    first, raw = wada.palette(file), Path(file).read_text()
    assert list(first.colors) == ["Control", "Dose high", "Dose low", "Ink"]              # the file: as they were added
    again = wada.palette({"Ink": "Black", "Dose": ("shades", ["low", "high"])}, file, room=0)
    assert list(again.colors) == ["Ink", "Dose low", "Dose high", "Control"] and again.colors == first.colors
    assert again["Dose"] == (first["low"], first["high"]) and again["Dose", 0] == first["low"]
    assert Path(file).read_text() == raw                 # another order alone does not change the file
    more = quiet(wada.palette, {"Vehicle": 1, "Control": 1, "Dose": ("shades", ["low", "mid", "high"])}, file, room=0)
    assert list(more.colors) == ["Vehicle", "Control", "Dose low", "Dose mid", "Dose high", "Ink"]
    assert {n: h for n, h in more.colors.items() if n in first.colors} == first.colors
    more.rename({"Control": "Placebo", "mid": "middle"})
    assert list(more.colors) == ["Vehicle", "Placebo", "Dose low", "Dose middle", "Dose high", "Ink"]
    assert list(wada.palette(file).colors) == ["Placebo", "Dose high", "Dose low", "Dose middle", "Ink", "Vehicle"]


def test_palette_says_no():
    file = temp()
    quiet(wada.palette, ["Ours", "Baseline"], file)
    p = wada.palette(file=file)
    fails(lambda: p["Baselin"], "Baseline")
    before = Path(file).read_text()
    fails(lambda: wada.palette([f"m{i}" for i in range(12)], file), "labels or patterns")
    assert Path(file).read_text() == before
    fails(lambda: wada.palette(["Ours"], file, background="black"), "background")
    fails(lambda: wada.palette(file=file + "x"), "no file")
    fails(lambda: wada.palette({"A": 0}), "needs a number")
    fails(lambda: wada.palette({"A": 2}, start={"B": "Scarlet"}), "start")
    q = quiet(wada.palette, {"A": ["x", "y"], "B": ["x", "y"]})
    fails(lambda: q["x"], "several")
    assert q["A x"] == q["A", "x"] != q["B, x"]
    with warnings.catch_warnings(record=True) as said:
        warnings.simplefilter("always")
        wada.palette(list("abcdefg"), use="lines", contrast=4.5)     # seven dark lines fill a white page
    assert any("room" in str(w.message) for w in said)


def test_palette_never_disagrees_with_its_file():
    file = temp()
    quiet(wada.palette, {"A": "Scarlet", "B": 2}, file, background="black", avoid="viridis", colorblind=False)
    raw = Path(file).read_text()
    assert wada.palette({"A": "Scarlet", "B": 2}, file).families          # leaving options out means: as in the file
    assert wada.palette({"B": 2}, file, avoid=mpl.colormaps["viridis"](np.linspace(0, 1, 200))).families
    fails(lambda: wada.palette({"A": "Blue"}, file), "never change")
    fails(lambda: wada.palette({"B": 2}, file, start={"B": "Blue"}), "never change")
    fails(lambda: wada.palette(["a"], file), "'A'")                       # a typo must not become a new name
    fails(lambda: wada.palette(["A"], file, avoid="gray"), "avoid")
    assert Path(file).read_text() == raw


def test_palette_comments_and_relaxes():
    with warnings.catch_warnings(record=True) as said:
        warnings.simplefilter("always")
        wada.palette({"A": "#111314", "B": "Yellow"}, avoid="afmhot", use="lines", room=0)
    said = " ".join(str(w.message) for w in said)
    assert "'A' also appears in the heatmap" in said and "'B' has less than 1.5:1 contrast" in said
    for ours, heard in (("#2a788e", True), ("#eb5324", False)):         # given colors are judged as check() does
        with warnings.catch_warnings(record=True) as said:
            warnings.simplefilter("always")
            wada.palette({"Ours": ours}, avoid="viridis", use="lines", room=0)
        assert any("also appears in the heatmap" in str(w.message) for w in said) == heard, ours
    for b, heard in (("#c05a60", True), ("#ae5224", False)):
        with warnings.catch_warnings(record=True) as said:
            warnings.simplefilter("always")
            wada.palette({"A": "#d46d7a", "B": b}, use="lines", room=0)
        assert any("hard to tell from another color" in str(w.message) for w in said) == heard, b
    with warnings.catch_warnings(record=True) as said:  # ink added after suggest(): say to give it there
        warnings.simplefilter("always")
        wada.palette({"Data": "#17171c", "Ink": "#111314"}, background="white", room=0)
    assert "give 'Ink' to it too" in " ".join(str(w.message) for w in said)
    with warnings.catch_warnings():                     # as text its shape tells it apart
        warnings.simplefilter("error")
        wada.palette({"Data": "#17171c", "Ink": "#111314"}, background="white", room=0, use={"Ink": "text"})
    six = [f"m{i}" for i in range(6)]
    fails(lambda: wada.palette(six, avoid="afmhot", use="lines", room=0), "strict=False")
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        assert len(wada.palette(six, avoid="afmhot", use="lines", room=0, strict=False).families) == 6


def test_paint():
    p = quiet(wada.palette, {"STS": ["center", "edge"], "Reference": "Black", "Fit": 1}, avoid="afmhot")
    fig, (a, b) = plt.subplots(1, 2)
    a.imshow(np.zeros((4, 4)), cmap="afmhot")
    spot, = a.plot(1, 1, "o", label="center")
    dots = a.scatter([2], [2], label="edge")
    line, = b.plot([1, 2], label="center")
    plain, = b.plot([2, 1], color="#123456")
    bars = b.bar([1, 2], [1, 2], label="edge")
    err = b.errorbar([1, 2], [1, 2], yerr=.1, label="Reference")
    band = b.fill_between([1, 2], 0, 1, alpha=.3, label="Fit")
    step = b.hist([1, 2, 2], histtype="step", label="STS edge")[2][0]
    b.legend()
    p.paint(a, b)
    same = lambda c, name: to_hex(c) == p[name]
    assert same(spot.get_color(), "center") and same(line.get_color(), "center") and to_hex(spot.get_markeredgecolor()) == "#ffffff"
    assert same(dots.get_facecolor()[0], "edge") and all(same(q.get_facecolor(), "edge") for q in bars)
    assert same(err[0].get_color(), "Reference") and same(err[2][0].get_color()[0], "Reference")
    assert same(band.get_facecolor()[0], "Fit") and band.get_facecolor()[0][3] == .3
    assert same(step.get_edgecolor(), "edge") and plain.get_color() == "#123456"
    legend = {t.get_text(): h for h, t in zip(b.get_legend().legend_handles, b.get_legend().get_texts())}
    assert same(legend["center"].get_color(), "center") and same(legend["edge"].get_facecolor(), "edge")
    fig.canvas.draw()
    b.plot([1, 1], label="centre")
    line.set_color("#abcdef")
    fails(lambda: p.paint(a, b), "centre", "center")
    assert line.get_color() == "#abcdef"                                  # nothing was changed
    plt.close(fig)


def test_palette_takes_what_suggest_does():
    """palette() read a pair from suggest() as two names, and refused relationships and hues."""
    pair = ("#8b835b", "#f8ed43")
    assert quiet(wada.palette, {"A": pair}, background="white", use="areas")["A"] == pair
    assert quiet(wada.palette, {"A": {"low": pair[1], "high": pair[0]}}, background="white", use="areas")["high"] == pair[0]
    shades = quiet(wada.palette, {"A": ("shades", 3, "Scarlet")}, background="white", use="areas")["A"]
    assert len(shades) == 3 and wada.color("Scarlet") in shades
    three = {"Gain": 1, "Loss": 1, "Rest": 1}
    asked = dict(background="white", colors={"Gain": "blue"},
                 between={("Gain", "Loss"): "complementary", "rest": "different hue"})
    p = quiet(wada.palette, three, room=0, **asked)
    # one answer from both, but for the order: suggest() shows first what was liked best, palette() what is clearest
    assert {f: p[f] for f in three} == wada.suggest(three, count=1, _liked=False, **asked)[0].subsets
    hue = {f: np.degrees(np.arctan2(*hex_to_lab([p[f]])[0, [2, 1]])) for f in p.families}
    assert p["Gain"] in wada.colors(hue="blue").values()
    assert abs((hue["Gain"] - hue["Loss"] + 180) % 360 - 180) >= 118, hue             # 120, as suggest() has it
    q = quiet(wada.palette, {"Map": 1, "Page": "#fde725"}, background="white", use="areas", avoid={"Map": "viridis"}, room=0)
    assert all(wada.check({"Map": q["Map"]}, avoid="viridis", use="areas").values())
    fails(lambda: wada.palette({"A": 1, "B": 1}, between={("A", "C"): "complementary"}), "'C'")
    fails(lambda: wada.palette({"A": 1, "B": "quiet"}, between={("A", "B"): "complementary"}), "quiet")
    fails(lambda: wada.palette({"A": 1, "B": 1}, colors={"A": "bluey"}), "bluey")


def test_palette_for_two_pages():
    """One plan for a light and a dark page: the same names, each color with the same hue, kept when names are added."""
    import json
    import tempfile
    from pathlib import Path
    from wada.color import chroma, hex_to_lab
    from wada.compose import loudness
    dark, pages = "#191919", ["white", "#191919"]
    file = Path(tempfile.mkdtemp()) / "two.json"
    ask = dict(use={"Ink": "text", "Grid": "guides", "rest": "lines"})
    names = {"UK": 1, "US": 1, "Japan": 1, "Ink": "Black", "Grid": "quiet"}

    def passes(p, use):
        return all(all(wada.check(p.on(page), background=page, use=use).values()) for page in p.pages)

    def hue_kept(p):
        a, b = (hex_to_lab(list(q.colors.values())) for q in (p, p.on(dark)))
        strong = (chroma(a) > .05) & (chroma(b) > .05)
        turn = np.degrees(np.arctan2(a[:, 2], a[:, 1]) - np.arctan2(b[:, 2], b[:, 1]))[strong]
        return (abs((turn + 180) % 360 - 180) < 23).all()

    p = wada.palette(names, file, background=pages, **ask)
    assert p.pages == ("white", dark) and passes(p, ask["use"]) and hue_kept(p) and list(p.colors) == list(p.on(dark).colors)
    assert p.on("white") is p and wada.lightness(p.on(dark)["Ink"]) > 90 and wada.lightness(p.on(dark)["Grid"]) < 40
    more = wada.palette(names | {"New": 1}, file, background=pages, room=0, **ask)
    assert passes(more, ask["use"]) and hue_kept(more)
    for page in pages:                                               # nothing that was there has moved
        assert all(more.on(page)[n] == p.on(page)[n] for n in names)
    again = wada.palette(names | {"New": 1}, file, room=0, **ask)    # the file knows its pages
    assert again.on(dark).colors == more.on(dark).colors == wada.palette(file, background=dark).colors
    assert again.colors == wada.palette(file).colors and f"on {dark}: {more.on(dark)['UK']}" in repr(more)
    new = wada.palette(names | {"New": 1}, file, room=0, replace=["UK"], seed=3, **ask)
    assert passes(new, ask["use"]) and all(new.on(q)[n] == more.on(q)[n] for q in pages for n in ("US", "Japan", "New", "Ink"))

    one = Path(tempfile.mkdtemp()) / "one.json"                      # a page added to a plan that had one
    a = wada.palette({"Trains": 2, "Roads": ["cars", "vans"], "Others": "quiet"}, one, use="areas", room=0)
    assert "pages" not in json.loads(one.read_text(encoding="utf-8")) and a.pages == ("white",)
    b = wada.palette({"Trains": 2, "Roads": ["cars", "vans"], "Others": "quiet"}, one, use="areas", room=0, background=[dark, "white"])
    assert b.colors == a.colors and passes(b, "areas") and b.on(dark)["cars"] and b.on(dark)["Others"] != b["Others"]
    for seed in (1,):                           # no grey fits among the colors there, so the greys come first
        two = Path(tempfile.mkdtemp()) / "two.json"
        families = {"A": 2, "B": 1, "Others": ("quiet", 2)}
        a = wada.palette(families, two, use="areas", room=0, seed=seed)
        b = wada.palette(families, two, use="areas", room=0, background=pages)
        greys, rest = b.on(dark)["Others"], [h for n in ("A", "B") for h in np.atleast_1d(b.on(dark)[n])]
        assert b.colors == a.colors and passes(b, "areas") and hue_kept(b)
        assert wada.check(b.on(dark), background=dark, use="areas")["stand out from the page"]
        assert max(loudness(list(greys), "#191919")) < min(loudness(rest, "#191919"))
    c = wada.palette({"Labour": "#d93a2f", "National": "#1f3f8f"}, background=pages, use="lines", room=0)
    assert c["National"] == "#1f3f8f" != c.on(dark)["National"] and passes(c, "lines")      # yours are kept on the first
    for wrong in (lambda: c.on("#ff0000"), lambda: wada.palette(one, background="#ff0000"),
                  lambda: wada.palette({"A": 1}, background=pages, avoid={"A": "afmhot"})):
        try:
            wrong()
            assert False
        except ValueError:
            pass


def test_palette_for_many_groups():
    """28 groups get colors when only those that touch must be easy to tell apart."""
    import tempfile
    from pathlib import Path
    import matplotlib.pyplot as plt
    from matplotlib.patheffects import withStroke
    names = [f"c{i}" for i in range(28)]
    at = np.array([(i % 7, i // 7) for i in range(28)], float)               # a grid of clusters
    rng = np.random.default_rng(0)
    xy, label = at.repeat(80, 0) + rng.uniform(-.42, .42, (28 * 80, 2)), np.repeat(names, 80)
    near = wada.touching(*xy.T, label)
    assert list(near) == names and "c1" in near["c0"] and "c0" in near["c1"] and "c20" not in near["c0"]
    stray = np.vstack([xy, [[0, 0]]]), np.append(label, "c27")                # one point far from its group
    assert "c0" not in wada.touching(*stray[0].T, stray[1])["c27"]
    pages = ["white", "#191919"]
    file = Path(tempfile.mkdtemp()) / "many.json"
    p = wada.palette(names, file, touching=near, use="areas", background=pages)
    for page in pages:
        assert all(wada.check(p.on(page), background=page, use="areas", touching=near).values())
        assert not all(wada.check(p.on(page), background=page, use="areas").values())       # too many without it
    assert p.touching == near and wada.palette(file)["c3"] == p["c3"] and p.reserved == ()

    fig, axes = plt.subplots(1, 2)                                          # each page with its own colors
    for ax, page in zip(axes, pages):
        ax.set_facecolor(page)
        ax.scatter(*at.T, s=200, lw=0, c=[p.on(page)[n] for n in names])
        ax.axis("off")
        ax.patch.set_visible(True)
        ax.text(0, 0, "c0", color="black", path_effects=[withStroke(linewidth=3, foreground="white")])
    ax.set_axis_on()
    found = wada.check(fig, touching=p)
    assert all(v for r in (found.values() if "apart" not in found else [found]) for k, v in r.items() if "apart" in k or "alike" in k)
    plt.close(fig)

    more = wada.palette([*names, "new"], file, touching={"new": ["c0", "c1"], "c0": ["new"], "c1": ["new"]}, use="areas")
    assert all(more[n] == p[n] for n in names) and set(more.touching["c0"]) == {*near["c0"], "new"}
    mixed = wada.palette({**dict.fromkeys(names, 1), "Ink": "Black", "Rest": "quiet"}, touching=near,
                         use={"Ink": "text", "rest": "areas"})
    assert all(wada.check(mixed, use={"Ink": "text", "rest": "areas"}, touching=near).values())

    ring = {"A": ["B"], "B": ["A"], "C": []}                                # groups that met later
    two = Path(tempfile.mkdtemp()) / "two.json"
    wada.palette({"A": "#1f3f8f", "B": "#d93a2f", "C": "#2a4a98"}, two, touching=ring, use="areas", strict=False)
    with warnings.catch_warnings(record=True) as w:
        warnings.simplefilter("always")
        wada.palette(["A", "C"], two, touching=[("A", "C")], use="areas")
    assert any("now touch" in str(x.message) for x in w)

    for wrong, said in ((dict(), "touching=wada.touching"), (dict(touching=[("c0", "zz")]), "'zz'"), (dict(touching="c0"), "pairs"),
                        (dict(touching=near, order="dark to light"), "order")):
        try:
            wada.palette(names, use="areas", **wrong)
            assert False
        except ValueError as e:
            assert said in str(e), e
    try:
        wada.palette(names[:12], use="areas")
        assert False
    except ValueError as e:
        assert 'It works with between="any"' in str(e) and "19" in str(e)
    assert all(wada.check(wada.palette(names[:12], use="areas", between="any", room=0), use="areas").values())


def test_rename():
    import tempfile
    from pathlib import Path
    file = Path(tempfile.mkdtemp()) / "cells.json"
    p = wada.palette({"CD8": 1, "B": ["naive", "memory"], "Rest": "quiet"}, file, background=["white", "black"], room=0,
                     use="areas", touching=[("CD8", "B")])
    before = p["CD8"], p.on("black")["naive"], p["Rest"], p["memory"]
    p.rename({"CD8": "CD8 T cells", "naive": "young", "Rest": "Others"})
    q = wada.palette(file)
    assert before == (q["CD8 T cells"], q.on("black")["young"], q["Others"], q["memory"]) and q.touching["B"] == ["CD8 T cells"]
    assert wada.palette({"CD8 T cells": 1, "Others": "quiet"}, file, use="areas")["Others"] == before[2]
    assert json.loads(file.read_text(encoding="utf-8"))["made with"] == f"wada-colors {wada.__version__}"
    for names, error in (({"CD8": "x"}, KeyError), ({"B": "Others"}, ValueError), ({"young": "memory"}, ValueError)):
        try:
            q.rename(names)
            assert False
        except error:
            assert wada.palette(file).colors == q.colors              # and nothing was changed


if __name__ == "__main__":
    for name, test in list(globals().items()):
        if name.startswith("test_"):
            test()
            print("ok  ", name)
