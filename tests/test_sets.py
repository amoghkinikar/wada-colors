"""Colors you already have: check, optimize, derived colors, previews, and any page color."""
import sys
import time
import warnings

import matplotlib.colors
import matplotlib.pyplot as plt
import numpy as np

sys.path.insert(0, ".")
import wada  # noqa: E402
from wada.color import chroma, contrast, hex_to_lab, to_hex  # noqa: E402
from wada.color import look as seen  # noqa: E402

PARTY = {"Labour": "Scarlet", "National": "#1f3f8f", "Lib Dems": "#f2c200", "Greens": "#2e9d4f",
         "Veldra First": "#8e44ad", "Regional": "#5bb8f0"}


def _hue(h):
    lab = hex_to_lab([h])[0]
    return np.degrees(np.arctan2(lab[2], lab[1]))


def test_check_a_set():
    assert all(wada.check(PARTY, background="white", use="lines").values())
    c = wada.check(PARTY | {"Veldra First": "#c8643c", "Lib Dems": "#ffe14d"}, background="white", use="lines")
    assert c["apart"] and not c["apart for color-blind readers"] and not c["readable as lines on the page"]
    assert c.worst["readable as lines on the page"][0] == "Lib Dems" and round(c.lightness["National"]) == 30
    assert "FAIL" in repr(c)
    assert not wada.check("tab10")["apart for color-blind readers"]                  # a short matplotlib list
    assert all(wada.check(wada.optimize("tab10", use="lines"), use="lines").values())           # and what comes back for one
    assert wada.check(["#000000", "#ffffff"], type="categorical", grey=True)["apart in grey"]
    assert "distinct, normal" in wada.check(["Scarlet", "Blue"])                      # a list is a map


def test_known_palettes():
    """Palettes that were tested with color-blind readers pass, and come back unchanged. The orange and green of tab10 do not."""
    from matplotlib import color_sequences
    known = {**{n: [to_hex(np.array(c) * 255) for c in color_sequences[n]] for n in ("petroff6", "petroff8", "petroff10")
                if n in color_sequences},                      # older versions of matplotlib do not have them
             "Tol bright": "4477AA EE6677 228833 CCBB44 66CCEE AA3377 BBBBBB", "Tol vibrant": "EE7733 0077BB 33BBEE EE3377 CC3311 009988 BBBBBB",
             "Tol muted": "CC6677 332288 DDCC77 117733 88CCEE 882255 44AA99 999933 AA4499", "IBM": "648FFF 785EF0 DC267F FE6100 FFB000",
             "seaborn colorblind": "0173B2 DE8F05 029E73 D55E00 CC78BC"}
    known = {name: ["#" + h.lower() for h in c.split()] if isinstance(c, str) else c for name, c in known.items()}
    for name, colors in known.items():
        for use in ("lines", "areas"):
            assert all(wada.check(colors, "categorical", use=use).values()), (name, use)
            assert not wada.optimize(colors, "categorical", use=use).changes, (name, use)
    okabe = ["#e69f00", "#56b4e9", "#009e73", "#f0e442", "#0072b2", "#d55e00", "#cc79a7", "#000000"]
    assert all(wada.check(okabe, "categorical", use="areas").values())
    lines = wada.check(okabe, "categorical", use="lines")                 # its yellow is too pale for a thin line, 1.3:1
    assert [rule for rule, ok in lines.items() if not ok] == ["readable as lines on the page"] and len(lines.failures["readable as lines on the page"]) == 1
    fixed = wada.optimize(okabe, "categorical", use="lines")
    assert not fixed.broken and [i for i, c in enumerate(fixed) if c != okabe[i]] == [3] and fixed.moved[3] < .1
    orange, green = "#ff7f0e", "#2ca02c"
    assert not wada.check([orange, green], "categorical")["apart for color-blind readers"]
    for bad, rule in ((["#1f77b4", "#2177b4"], "apart"), (["#ffff66", "#1f77b4"], "readable as lines on the page"),
                      (["#4c9a2a", "#c0692f"], "apart for color-blind readers")):
        assert not wada.check(bad, "categorical", use="lines")[rule], bad


def test_optimize_a_set():
    both = wada.optimize(PARTY, background=["white", "#16181d"], use="lines")
    for page, fixed in both.items():
        assert not fixed.broken and list(fixed) == list(PARTY), page
        assert not [r for r, ok in wada.check(dict(fixed), background=page, use="lines").items() if not ok]
        for name, h in fixed.items():                                                  # still recognizable
            turn = (_hue(h) - _hue(wada.library._background(PARTY[name]) if PARTY[name].startswith("#")
                                   else wada.color(PARTY[name])) + 180) % 360 - 180
            assert abs(turn) <= 21, (name, turn)
    assert both["#16181d"]["Lib Dems"] == "#f2c200"                                     # already fine on dark
    with warnings.catch_warnings(record=True) as w:
        warnings.simplefilter("always")
        clash = wada.optimize({"a": "#d93a2f", "b": "#db3c31", "c": "#2e9d4f"}, keep=["a", "b"])
    assert clash["a"] == "#d93a2f" and clash["b"] == "#db3c31" and "apart" in clash.broken
    assert any("both in `keep`" in str(x.message) for x in w)
    kept = wada.optimize(PARTY, use="lines", keep=["Labour", "National"])
    assert kept["Labour"] == wada.color("Scarlet") and kept["National"] == "#1f3f8f" and not kept.broken
    g = wada.optimize({"flooded": "Blue", "dry": "Yellow Ocher"}, grey=True, use="lines")
    assert not g.broken and abs(np.diff(wada.lightness(list(g.values())))[0]) >= 7
    tab = wada.optimize("tab10")
    assert isinstance(tab, list) and len(tab) == 10 and not tab.broken and max(tab.moved.values()) < .12
    same = wada.optimize({"a": "#000000", "b": "#ffffff"})
    assert dict(same) == {"a": "#000000", "b": "#ffffff"} and not same.changes
    for call in (lambda: wada.optimize(PARTY, keep="Nobody"), lambda: wada.optimize(PARTY, use="dots"),
                 lambda: wada.optimize("viridis", grey=True)):
        try:
            call()
        except ValueError as e:
            assert len(str(e)) > 15
        else:
            raise AssertionError("no error")


def test_tint_chooses_shares():
    """Both trial agents searched tint shares by hand. tint() with no share chooses them, one per color
    if it must: on the dark page no single share passes for these parties. All six parties and their
    states are more than color alone separates for color-blind readers."""
    parties = {"LAB": "#d93a2f", "NAT": "#1f3f8f", "LD": "#f2c200", "RU": "#5bb8f0"}
    for page in ("white", "#16181d"):
        with warnings.catch_warnings():
            warnings.simplefilter("error")
            held = wada.tint(parties, background=page)
        assert list(held) == list(parties)
        both = parties | {k + " held": v for k, v in held.items()}
        c = wada.check(both, background=page, use={k + " held": "areas" for k in parties} | {"rest": "any"})
        assert all(c.values()), (page, c)
    plan = {"Ink": "#111314", "Leonato": "#4f4086", "Don John": "#0093a5", "Others": "#d7d7d7"}
    pale = wada.tint("#ab2439", among=plan)                   # a strong color and a pale one of its hue
    assert all(wada.check(plan | {"Pedro": "#ab2439", "pale": pale},
                          use={"pale": "areas", "Others": "areas", "Ink": "text", "rest": "any"}).values())
    bands = wada.tint("#4e1d4c", levels=2)                    # nested bands, palest last
    assert len(bands) == 2 and wada.lightness("#4e1d4c") < wada.lightness(bands[0]) < wada.lightness(bands[1])
    assert all(wada.check({"F": "#4e1d4c", "a": bands[0], "b": bands[1]}, use="areas").values())
    taken = wada.tint("#d70706", list(wada.sets.SHARES))     # every tint it could choose is in use
    with warnings.catch_warnings(record=True) as said:
        warnings.simplefilter("always")
        wada.tint("#d70706", among=taken)
    assert any("no shares" in str(w.message) for w in said)
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        wada.tint("#d70706", among=taken, strict=False)


def test_figure_reads_what_is_drawn():
    """Hidden axes draw no background and no labels, so what is in them is seen on the figure; the second axes
    of twinx() is seen on the first."""
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    def read(hide):
        fig, ax = plt.subplots(facecolor="black")                     # the axes keep matplotlib's white and black
        ax.imshow(np.random.default_rng(0).random((8, 8)), cmap="meadow")
        ax.plot([1, 5], [1, 5], color="#f4c542")
        hide(ax)
        out = wada.check(fig)
        plt.close(fig)
        return out

    for hide in (lambda ax: ax.axis("off"), lambda ax: (ax.set_frame_on(False), ax.set(xticks=[], yticks=[]))):
        r = read(hide)
        assert r.page == "#000000" and r["map meadow: lightness direction"], r
        assert [h for h, _ in r.colors.values()] == ["#f4c542"], r.colors
    assert read(lambda ax: ax.set_title("A")).page == "#ffffff"       # shown axes are the page
    assert "text" not in [u for _, u in read(lambda ax: (ax.xaxis.set_visible(False), ax.yaxis.set_visible(False))).colors.values()]
    for hide in (False, True):                                        # 3D draws its background even so
        fig = plt.figure(facecolor="black")
        ax = fig.add_subplot(projection="3d")
        ax.plot([0, 1], [0, 1], [0, 1], color="#1f3f8f")
        if hide:
            ax.axis("off")
        for _ in range(2):                                            # the same before and after it is drawn
            r = wada.check(fig)
            assert r.page == "#ffffff" and ("text" in [u for _, u in r.colors.values()]) != hide, (hide, r)
            fig.canvas.draw()
    fig, ax = plt.subplots(facecolor="black")
    ax.plot([0, 1], color="#1f3f8f")
    ax.twinx().plot([1, 0], color="#23408c")                          # nearly the same blue
    r = wada.check(fig)
    assert r.page == "#ffffff" and not r["apart"], r
    plt.close("all")


def test_figure_labels_on_what_is_behind():
    """Labels around a white plot on a black figure are read on the black, and text in the color of what is behind it
    fails instead of passing as a gap. Pale labels there, right as they are, pass."""
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    rule, blue, pale = "readable as text on what is behind it", "#1f3f8f", "#eeeeee"

    def read(draw, ink, plot="white", page="black"):
        fig, ax = plt.subplots(facecolor=page)
        ax.set_facecolor(plot)
        ax.plot([1, 2], color="#f4c542" if plot == "black" else blue)
        ax.tick_params(colors=pale)
        draw(fig, ax, ink)
        out = wada.check(fig)
        plt.close(fig)
        return out

    around = {
        "ticks": lambda fig, ax, ink: ax.tick_params(colors=ink),
        "axis label": lambda fig, ax, ink: ax.set_xlabel("time", color=ink),
        "title": lambda fig, ax, ink: ax.set_title("A", color=ink),
        "beside the plot": lambda fig, ax, ink: ax.text(1.02, .5, "A", transform=ax.transAxes, color=ink),
        "right axis": lambda fig, ax, ink: ax.twinx().tick_params(colors=ink),
        "second scale": lambda fig, ax, ink: ax.secondary_xaxis("top").tick_params(colors=ink)}
    for name, draw in around.items():
        for ink in (pale, "black"):
            r = read(draw, ink)
            assert r.page == "#ffffff" and r[rule] == (ink == pale), (name, ink, r)          # one result, for the plot
            assert all(ok for k, ok in r.items() if k != rule), (name, ink, r)
        assert r.worst[rule][:2] == ("#000000", "#000000") and "#000000" in r.colors, (name, r)
        assert not read(draw, "black", plot="black")["readable as text on the page"], name
    inside = read(lambda fig, ax, ink: ax.set_title("A", y=.8, color=ink), "black")          # on the white plot
    assert all(inside.values()), inside
    for frame in (True, False):                       # a legend is read on its frame, if it has one
        r = read(lambda fig, ax, ink: ax.legend(ax.lines, ["A"], frameon=frame, facecolor="white", labelcolor=ink), "black", plot="black")
        assert all(r.values()) == frame, r
    r = read(lambda fig, ax, ink: fig.text(.5, .5, "A", color=ink), "white")                 # over the white plot
    assert not all(r.values()) and "FAIL" in repr(r), r
    z = np.random.default_rng(0).random((8, 8))
    for ink in (pale, "black"):                       # a colorbar is judged where its map is; row names beside a map
        fig, ax = plt.subplots(facecolor="black")
        ax.set_facecolor("black")
        ax.tick_params(colors=pale)
        bar = fig.colorbar(ax.imshow(z, **wada.heatmap(z, background="black")))
        bar.ax.tick_params(colors=pale)
        ax.text(-1.5, 3, "row", ha="right", color=ink)
        ax.text(3, 3, "7", color="black")             # on a cell: text_color()'s matter
        r = wada.check(fig)
        assert r.page == "#000000" and all(r.values()) == (ink == pale), (ink, r)
    fig, axes = plt.subplots(1, 2)                    # beside a map of many cells, which are not looked through
    axes[0].pcolormesh(np.random.default_rng(0).random((700, 700)), **wada.heatmap(z), rasterized=True)
    axes[1].plot([1, 2], color=blue)
    start = time.time()
    wada.check(fig)
    assert time.time() - start < 5, time.time() - start
    fig = plt.figure(facecolor="white")
    part = fig.subfigures(1, 2)[0]
    part.set_facecolor("black")
    part.subplots().plot([1, 2], color=blue)
    assert not wada.check(fig)[rule]
    plt.close("all")


def test_figure_reads_insets():
    """A plot inside a plot is read too, with the colors around it, and one inside that."""
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    def read(color, deeper=False, **inset):
        fig, ax = plt.subplots()
        ax.plot([1, 2], color="#1f3f8f")
        inner = ax.inset_axes([.5, .1, .45, .45], **inset)
        if deeper:
            inner = inner.inset_axes([.5, .1, .4, .4])
        inner.plot([1, 2], color=color)
        out = wada.check(fig)
        plt.close(fig)
        return out

    assert all(read("#d93a2f").values()) and "#d93a2f" in read("#d93a2f").colors
    for deeper in (False, True):
        assert not read("#fff3b0", deeper)["readable as lines on the page"]                  # pale yellow on white
        assert not read("#23408c", deeper)["apart"]                                          # nearly the same blue
    r = read("#1f2f4f", facecolor="#101820")          # on a page of its own: a result for each page, false if it fails
    assert set(r) == {"#ffffff", "#101820"} and r["#ffffff"] and not r["#101820"] and not all(r.values()), r


def test_check_a_figure():
    """The election agent split its final check in four, and preview() flagged nothing: check(fig)
    reads every color drawn, as what it is drawn as, and preview() marks what fails."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    fig, ax = plt.subplots()
    ax.plot([0, 1], [0, 1], color="#d93a2f", label="Labour")
    ax.plot([0, 1], [1, 0], color="#2e9d4f", label="Greens")
    ax.scatter([.5], [.5], color="#ffe14d", s=30, label="LD")
    ax.bar([2], [1], color="#5bb8f0", label="RU")
    ax.axhline(.5, color="white")                             # drawn in the page color: not a color
    ax.set_title("Seats", color="#1a1c20")
    r = wada.check(fig)
    assert r.colors["Labour"] == ("#d93a2f", "lines") and r.colors["RU"][1] == "areas", r.colors
    assert r.colors["LD"][1] == "lines" and "#ffffff" not in [h for h, _ in r.colors.values()]
    assert [h for h, u in r.colors.values() if u == "text"] == ["#1a1c20", "#000000"]                # the title and the ticks
    assert not r["readable as lines on the page"] and r.worst["readable as lines on the page"][0] == "LD"
    view = wada.preview(fig, views=("normal", "deutan"))
    assert view.axes[0].title.get_color() == "#c0002a" and "LD" in view.axes[0].get_title()
    assert any("FAIL" in t.get_text() for t in view.texts)
    z = np.random.default_rng(0).gamma(2, 3, (8, 8))
    fig2, ax2 = plt.subplots()
    ax2.imshow(z, **wada.heatmap(z))
    ax2.plot([1, 5], [1, 5], "o", color="#d93a2f", label="sites")
    ax2.text(0, 0, "7", color="white")                        # on a cell: text_color()'s matter
    r2 = wada.check(fig2)
    assert any(k.startswith("map ") for k in r2) and any(k.startswith("marks on map") for k in r2)
    assert "#ffffff" not in [h for h, _ in r2.colors.values()]
    fig3, ax3 = plt.subplots()                                # a colorbar's pointed ends repeat the map's
    fig3.colorbar(ax3.imshow(z, cmap="afmhot"), ax=ax3, extend="both")      # end colors: not marks on it
    assert not any(k.startswith("marks on map") for k in wada.check(fig3))
    fig4, ax4 = plt.subplots()                                # a full-color picture is not a heatmap,
    ax4.imshow(np.random.default_rng(1).integers(0, 255, (6, 8, 3)).astype(np.uint8))   # though matplotlib
    ax4.plot([0, 7], [0, 5], color="#1f3f8f")                 # gives it viridis
    assert not any(k.startswith("map") for k in wada.check(fig4))
    assert not any(k.startswith("map") for k in wada.check(wada.preview(fig3)))
    fig5, ax5 = plt.subplots()                        # land beneath a map is not on it; a line above is
    look = wada.heatmap(np.arange(48.), missing="none", strict=False)
    row = to_hex(np.array(look["cmap"](look["norm"](43))[:3]) * 255)
    ax5.fill([0, 7, 7, 0], [0, 0, 5, 5], color=row, zorder=0)
    ax5.imshow(np.where(np.arange(48).reshape(6, 8) % 3, np.arange(48).reshape(6, 8), np.nan), **look)
    assert not any(k.startswith("marks on map") for k in wada.check(fig5))
    ax5.plot([0, 7], [5, 5], color=row)
    assert any(k.startswith("marks on map") and not v for k, v in wada.check(fig5).items())
    plt.close("all")


def test_print_in_grey():
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        two = wada.suggest(2, background="white", grey=True, count=3)
        assert two and all(abs(np.diff(wada.lightness(list(c.colors)))[0]) >= 7 for c in two)
        assert not wada.suggest(5, background="white", grey=True, contrast=3, count=1)
    p = wada.palette({"Delivered": 1, "Shortfall": 1}, background="white", grey=True)
    assert abs(np.diff(wada.lightness([p["Delivered"], p["Shortfall"]]))[0]) >= 7


def test_heatmap_bins_avoid_small():
    z = np.random.default_rng(0).uniform(45, 80, (6, 6))
    h = wada.heatmap(z)
    assert h["norm"].vmin == z.min() and h["norm"].vmax == z.max()                     # a small table is whole
    big = np.random.default_rng(1).lognormal(0, 1, 5000)
    assert wada.heatmap(big)["norm"].vmax < big.max()
    b = wada.heatmap(np.random.default_rng(2).gamma(1, 5, (14, 21)), bins=[0, 1, 2, 5, 10, 20, 40, 80])
    assert b["cmap"].N == 7 and list(b["norm"].boundaries) == [0, 1, 2, 5, 10, 20, 40, 80]
    L = wada.lightness([b["cmap"](i)[:3] for i in range(7)])
    assert (np.diff(L) > 0).all()                                                        # dark to pale
    party = ["#d93a2f", "#1f3f8f", "#e8a600", "#0f8a5f", "#9550bf", "#4aa8e0"]
    assert wada.heatmap(z, avoid=party)["cmap"].name == wada.colormap("sequential", "Neutral Gray").name
    taken = matplotlib.colors.to_hex(h["cmap"](.5))     # a color of the usual map
    assert wada.heatmap(z, avoid=taken)["cmap"].name != h["cmap"].name


def test_contrast():
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        loose = wada.suggest(4, background="white", use="areas", count=5)
        firm = wada.suggest(4, background="white", use="areas", contrast=3, count=5)
        per = wada.suggest([2, 2], background="#191919", use="lines", contrast={0: 4.5}, count=2)
    assert min(contrast(c, "#ffffff") for s in loose for c in s.colors) < 3                  # the default is unchanged
    assert firm and min(contrast(c, "#ffffff") for s in firm for c in s.colors) >= 3
    assert per and all(contrast(c, "#191919") >= 4.5 for s in per for c in s.subsets[0])
    assert all(contrast(c, "#191919") >= 3 for s in per for c in s.subsets[1])
    c = wada.check(PARTY, use="areas", contrast=3)
    assert not c["3:1 contrast with the page"] and c.worst["3:1 contrast with the page"][0] == "Lib Dems"
    assert "readable as lines on the page" in wada.check(PARTY, use="lines")
    fixed = wada.optimize(PARTY, use="areas", contrast=3)
    assert not fixed.broken and all(contrast(h, "#ffffff") >= 3 for h in fixed.values())
    for call in (lambda: wada.suggest(3, contrast=.5), lambda: wada.suggest(3, contrast="3"),
                 lambda: wada.check("viridis", contrast=3), lambda: wada.palette(["a"], contrast=40)):
        try:
            call()
        except ValueError as e:
            assert len(str(e)) > 15
        else:
            raise AssertionError("no error")


def test_palette_quiet_and_order():
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        names = ["a", "b", "c", "d"]
        plain = wada.palette(names, background="white")
        renamed = wada.palette(["w", "x", "y", "z"], background="white")
        assert [plain[n] for n in names] == [renamed[n] for n in "wxyz"]          # by position, as documented
        dark = wada.palette(names, background="white", order="dark to light")
        assert np.all(np.diff(wada.lightness([dark[n] for n in names])) > 0)
        light = wada.palette(names, background="white", order="light to dark")
        assert np.all(np.diff(wada.lightness([light[n] for n in names])) < 0)
        q = wada.palette({**{n: 1 for n in names}, "Others": ("quiet", 2)}, background="white")
        greys = [q["Others", 0], q["Others", 1]]
        assert all(abs(wada.lightness(g) - 100) < 30 for g in greys)                 # pale, near the page
        assert all(wada.check({**{n: q[n] for n in names}, "o1": greys[0], "o2": greys[1]}).values())
        lines = wada.palette({"a": 1, "b": 1, "Others": "quiet"}, background="white", contrast=3)
        assert contrast(lines["Others"], "#ffffff") >= 3
        for use, need in (("lines", 2), ("text", 4.5)):  # a coastline or a border must still be read
            ctx = wada.palette({"a": 1, "b": 1, "Coast": "quiet"}, background="white", room=0, use={"Coast": use})
            assert need <= contrast(ctx["Coast"], "#ffffff") < need + .5, (use, ctx["Coast"])       # more only to keep clear of a and b
        assert contrast(wada.palette({"a": 1, "b": 1, "Coast": "quiet"}, background="white", room=0,
                                     use={"Coast": "areas"})["Coast"], "#ffffff") < 2
        far = lambda h: np.linalg.norm(seen(hex_to_lab([h])[0]) - seen(hex_to_lab(["#ffffff"])[0]))
        for plan in (q, lines):                       # context never stands out more than the data
            data = [h for f, m in plan.families.items() if f != "Others" for h in m.values()]
            assert all(far(g) < min(map(far, data)) for g in plan.families["Others"].values())
        crowded = {"Ours": "#d70706", "Theirs": "#1f3f8f", "Ours, held": "#f5988b", "Theirs, held": "#899cc2"}
        try:                                          # a second quiet grey would be louder than the held fills
            wada.palette({**crowded, "Grid": ("quiet", 3)}, background="white", room=0,
                         use={"Ours, held": "areas", "Theirs, held": "areas"})
            raise AssertionError("a quiet grey that stands out more than the data")
        except ValueError as e:
            assert "stand out from the page less" in str(e), e
        dark_page = wada.palette({"a": 1, "Others": "quiet"}, background="#191919")
        assert wada.lightness(dark_page["Others"]) < 50
    for call in (lambda: wada.palette(names, order="by hue"), lambda: wada.palette({"o": ("quiet", 0)}),
                 lambda: wada.palette({"o": "quiet"}, start={"o": "Scarlet"})):
        try:
            call()
        except ValueError as e:
            assert len(str(e)) > 15
        else:
            raise AssertionError("no error")


def test_palette_replace_and_members():
    """replace= plans one entry again and keeps the rest; the first member stands out most from the page."""
    import tempfile
    from pathlib import Path
    with warnings.catch_warnings(), tempfile.TemporaryDirectory() as d:
        warnings.simplefilter("ignore")
        f = Path(d) / "plan.json"
        plan = {"A": 1, "B": 1, "C": 1, "Pair": ["alone", "with others"], "Ink": "Black"}
        a = wada.palette(plan, f, room=0)
        b = wada.palette({**plan, "Pair": ["alone"], "Ink": "#000000"}, f, replace=["Pair", "Ink"], room=0)
        assert all(a[n] == b[n] for n in "ABC") and b["Ink"] == "#000000" and isinstance(b["Pair"], str)
        try:
            wada.palette(plan, f, replace=["Nobody"])
        except ValueError as e:
            assert "Nobody" in str(e)
        else:
            raise AssertionError("no error")
        for page, darkest_first in (("white", True), ("#191919", False)):
            p = wada.palette({"A": 2, "B": ["x", "y", "z"]}, background=page)
            for members in (p["A"], p["B"]):
                L = wada.lightness(list(members))
                assert np.all(np.diff(L) > 0) if darkest_first else np.all(np.diff(L) < 0), (page, members)


def test_second_trial_fixes():
    """What the replot trial found: each color judged as what it is, a floor per page, fills given to
    palette(), and optimize() that keeps a colored color colored."""
    from wada.color import chroma
    parties = {"Ours": "#d70706", "Theirs": "#1f3f8f"}
    held = {f"{k}, held": v for k, v in wada.tint(parties, .5).items()}
    fills = {k: "areas" for k in held}
    mixed = wada.check(parties | held | {"Ink": "#1a1c20"}, background="white",
                       use=fills | {"Ink": "text", "rest": "lines"})
    assert all(mixed.values()), mixed                         # pale fills need no contrast of lines, ink gets 4.5:1
    assert "readable as text on the page" in mixed and "stand out from the page" in mixed
    assert not all(wada.check(parties | held, background="white", use="lines", contrast=3).values())
    assert all(isinstance(w[-1], float) for w in mixed.worst.values())     # the margin is always last
    two = wada.check({"Ink": "#000000"}, background=["white", "#191919"], contrast=[3, 4.5], use="text")
    assert two["white"]["3:1 contrast with the page"] and not two["#191919"]["4.5:1 contrast with the page"]
    try:
        wada.check(parties, background=["white", "#191919"], contrast=[3])
    except ValueError:
        pass
    else:
        raise AssertionError("one contrast for two pages")

    data = {"Delivered": "#12354e", "Shortfall": "#ab2439", "Load lost": "#eb5324", "Ink": "#e8e8e8"}
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        dark = wada.optimize(data, background="#191919", use="lines", contrast=4.5, grey=True, keep=["Ink"])
    assert chroma(hex_to_lab([dark["Delivered"]]))[0] > .05, dark      # navy stays blue, not grey

    with warnings.catch_warnings(record=True) as w:
        warnings.simplefilter("always")
        wada.palette(parties | held, background="white", use=fills, room=0)
    assert not w, [str(x.message) for x in w]
    with warnings.catch_warnings(record=True) as w:
        warnings.simplefilter("always")
        wada.palette(parties | held | {"Ours, held": "#f7d4d4"}, background="white", room=0)       # 1.4:1: a fill by default
    assert not any("contrast with the page" in str(x.message) for x in w), [str(x.message) for x in w]
    with warnings.catch_warnings(record=True) as w:
        warnings.simplefilter("always")
        wada.palette(parties | held | {"Ours, held": "#f7d4d4"}, background="white", use="lines", room=0)
    assert any("'Ours, held' has less than 1.5:1 contrast" in str(x.message) for x in w), [str(x.message) for x in w]
    for bad in ({"Ours": "fills"}, {"Nobody": "areas"}):
        try:
            wada.palette(parties, background="white", use=bad, room=0)
        except ValueError:
            pass
        else:
            raise AssertionError(bad)


def _step(a, b):
    """The step in lightness between two colors, and the degrees between their hues."""
    lab = hex_to_lab([a, b])
    return lab[1, 0] - lab[0, 0], (_hue(b) - _hue(a) + 180) % 360 - 180


def test_families():
    """Members keep their order and most of the step between them, and turn together."""
    orbitals = {"f +": "#f68c50", "f -": "#fdd4bd", "c +": "#711e40", "c -": "#b984af", "Hop": "#4b888a", "Up": "#006eb8", "Down": "#cc1236"}
    for families in ({"f": ["f +", "f -"], "c": ["c +", "c -"]}, [["f +", "f -"], ["#711e40", "c -"]], ):
        got = wada.optimize(orbitals, use="lines", families=families)
        assert not got.broken
        for a, b in (("f +", "f -"), ("c +", "c -")):
            (was, apart), (now, turned) = _step(orbitals[a], orbitals[b]), _step(got[a], got[b])
            assert now >= .68 * was and abs(turned - apart) < 4, (a, was, now, apart, turned)
    kept = wada.optimize(orbitals, use="lines", families=["c +", "c -"], keep=["c +"])      # one family; a kept member holds
    assert kept["c +"] == "#711e40" and _step(kept["c +"], kept["c -"])[0] >= .68 * _step("#711e40", "#b984af")[0] and not kept.broken
    both = wada.optimize(orbitals, use="lines", families=[["f +", "f -"]], background=["white", "#191919"])
    assert all(_step(r["f +"], r["f -"])[0] > .1 for r in both.values())
    for families, said in ([["f +", "nobody"]], "nobody"), ([["f +", "f -"], ["f +", "c +"]], "twice"), (["f +", ["f -", "c +"]], "lists"):
        try:
            wada.optimize(orbitals, families=families)
            assert False
        except ValueError as e:
            assert said in str(e)


def test_fewest():
    """As few colors changed as can be, none too far, and nothing that passes is touched."""
    count = lambda got, was: sum(a != b for a, b in zip(got, was))
    tab = [matplotlib.colors.to_hex(c) for c in plt.get_cmap("tab10").colors]
    got = wada.optimize(tab, "categorical", use="areas", fewest=True)
    assert not got.broken and count(got, tab) <= 6 < count(wada.optimize(tab, "categorical", use="areas"), tab)
    assert max(got.moved.values()) <= .15
    german = ["#000000", "#e3000f", "#1aa037", "#ffef00", "#009ee0", "#be3075"]
    got = wada.optimize(german, "categorical", use="areas", fewest=True, keep=["#e3000f"])
    assert not got.broken and got[1] == "#e3000f" and count(got, german) <= 2
    assert not wada.optimize(["#000000", "#ffffff"], "categorical", fewest=True).changes


def _drawn():
    """A figure whose green and red look alike to some, with a band, labels on bars and a legend."""
    fig, (a, b) = plt.subplots(1, 2, figsize=(8, 3))
    colors = {"Control": "#1f77b4", "Drug A": "#ff7f0e", "Drug B": "#2ca02c", "Both": "#d62728"}
    for i, (name, c) in enumerate(colors.items()):
        a.plot([0, 1, 2], [i, i + 1, i], color=c, label=name, marker="o")
        a.fill_between([0, 1, 2], [i - .2, i + .8, i - .2], [i + .2, i + 1.2, i + .2], color=c, alpha=.3)
        b.bar(i, i + 1, color=c)
        b.text(i, .5, str(i + 1), color="white", ha="center", va="center")
    a.legend()
    return fig, a, b, colors


def test_optimize_a_figure():
    """Every color is changed where it is drawn, and the figure then passes."""
    fig, a, b, was = _drawn()
    assert not wada.check(fig)["apart for color-blind readers"]
    done = wada.optimize(fig)
    assert not done.broken and all(wada.check(fig).values()) and all(done.check.values()) and done.changes
    for i, name in enumerate(was):
        line, bar, handle = a.lines[i], b.patches[i], a.get_legend().get_lines()[i]
        assert {to_hex(np.array(matplotlib.colors.to_rgb(c)) * 255) for c in (line.get_color(), line.get_markerfacecolor(),
                bar.get_facecolor(), handle.get_color())} == {done[name]}, name
        shade = a.collections[i].get_facecolor()[0]
        assert abs(shade[3] - .3) < .01 and to_hex(shade[:3] * 255) == done[name]                       # a band follows its line
        assert contrast(matplotlib.colors.to_hex(b.texts[i].get_color()), done[name]) >= 4.5
    assert not wada.optimize(fig).changes                                  # a figure that passes stays as it is
    plt.close(fig)
    fig, a, b, was = _drawn()
    done = wada.optimize(fig, keep=["Both"], fewest=True)
    assert done["Both"] == was["Both"] and not done.broken and sum(done[k] != was[k] for k in was) <= 2
    for call in (lambda: wada.optimize(fig, use="lines"), lambda: wada.optimize(fig, keep="Nobody"), lambda: wada.optimize(plt.figure())):
        try:
            call()
            assert False
        except ValueError:
            pass
    plt.close("all")


def test_colors_are_compared_where_they_meet():
    """Colors that never share a plot need not differ, and a color in several plots gets one new color in all of them."""
    fig, (a, b) = plt.subplots(1, 2)
    a.plot([0, 1], color="#1f3f8f"), b.plot([0, 1], color="#23408c")         # nearly the same blue
    assert all(wada.check(fig).values())
    a.plot([1, 0], color="#23408c")
    assert not wada.check(fig)["apart"]
    fig, (a, b) = plt.subplots(1, 2)
    for ax, colors in ((a, ("C1", "C2")), (b, ("C1", "C0"))):
        for i, c in enumerate(colors):
            ax.plot([0, 1], [i, i + 1], color=c)
    done = wada.optimize(fig)
    assert done.changes and not done.broken and a.lines[0].get_color() == b.lines[0].get_color()
    fig, ax = plt.subplots()                                                 # lines that a colorbar explains are one thing
    scale = matplotlib.cm.ScalarMappable(matplotlib.colors.Normalize(0, 12), "viridis")
    for i in range(10):
        ax.plot([0, 1], [i, i + 1], color=scale.to_rgba(i))
    before = [line.get_color() for line in ax.lines]
    assert not wada.check(fig)["apart"]
    fig.colorbar(scale, ax=ax)
    assert all(wada.check(fig).values()) and not wada.optimize(fig).changes and [line.get_color() for line in ax.lines] == before
    plt.close("all")


def test_marks_are_judged_by_the_cells_beneath():
    """A mark on a map only has to differ from what it lies on, along four fifths of its length. White marks count like others."""
    def lost(draw):
        fig, ax = plt.subplots()
        ax.imshow(np.tile(np.linspace(0, 1, 40), (40, 1)), cmap="gray")      # black on the left, white on the right
        draw(ax)
        r = wada.check(fig)
        plt.close(fig)
        assert any(k.startswith("marks on map") for k in r)
        return any(k.startswith("marks on map") and not ok for k, ok in r.items())

    dot = lambda x, color: lost(lambda ax: ax.plot(x, 20, "o", color=color))
    assert not dot(3, "white") and dot(38, "white") and not dot(38, "black") and dot(1, "black") and dot(20, "#808080")
    across = lambda color, end=39: lost(lambda ax: ax.plot([0, end], [20, 20], color=color))
    assert not across("white") and not across("black") and across("black", 10)       # lost along a seventh, and along half


def test_lost_ink_turns_over():
    """A white mark that gets lost on a map becomes black, and a black one white. A grey one step darker would pass, but would
    be hard to see. With keep=, or where the other ink is taken, it does not."""
    def after(color, x=(38,), cmap="gray", other=None, **given):
        fig, ax = plt.subplots()
        ax.imshow(np.tile(np.linspace(0, 1, 40), (40, 1)), cmap=cmap)
        mark, = ax.plot(x, [20] * len(x), "x", ms=12, color=color)
        if other:
            ax.plot(x, [5] * len(x), "x", ms=12, color=other)
        done = wada.optimize(fig, strict=False, **given)
        plt.close(fig)
        return matplotlib.colors.to_hex(mark.get_color()), done

    assert after("white")[0] == "#000000" and after("black", (1,))[0] == "#ffffff" and after("#fafafa")[0] == "#000000"
    assert after("white", (3,), "jet")[0] == "#000000"                    # the repaired jet is pale where it was dark blue
    assert after("white", (3,))[0] == "#ffffff"                           # it can be seen, so it stays
    assert after("white", keep=["white"])[0] == "#ffffff"
    assert after("white", other="black")[0] not in ("#ffffff", "#000000")
    mark, done = after("white")
    assert done.moved[next(k for k, h in done.items() if h == mark)] == 1 and not done.broken


def test_only_what_is_drawn_counts():
    """The caps of error bars have a face that is never drawn, in matplotlib's default blue. The facets of a shaded surface are
    one thing, so they are not compared, and not repainted one by one."""
    fig, ax = plt.subplots()
    ax.bar([0, 1], [3, 4], color=["#0072b2", "#d55e00"], yerr=.3, capsize=4, ecolor="black")
    ax.plot([0, 1], [5, 5], "x", color="#009e73")
    found = wada.check(fig)
    assert all(found.values()) and "#1f77b4" not in [h for h, _ in found.colors.values()], found
    x, y = np.meshgrid(np.linspace(-2, 2, 6), np.linspace(-2, 2, 6))
    fig = plt.figure()
    ax = fig.add_subplot(projection="3d")
    surface = ax.plot_surface(x, y, np.exp(-x ** 2 - y ** 2), color="C0")
    before = np.array(surface.get_facecolor())
    assert all(wada.check(fig).values()) and not wada.optimize(fig).changes and np.allclose(surface.get_facecolor(), before)
    plt.close("all")


def test_optimize_figures_of_all_kinds():
    """Contours, colormaps with marks, several pages, scatter plots of one collection, 3D."""
    z = np.add.outer(np.sin(np.linspace(0, 3, 20)), np.cos(np.linspace(0, 4, 20)))
    fig, (a, b) = plt.subplots(1, 2)
    a.contour(z, colors="#2ca02c"), a.contour(z.T, colors="#d62728")
    im = b.imshow(z, cmap="jet")
    b.plot(5, 5, "o", color="#ff0000", label="site")
    done, _ = _said(lambda: wada.optimize(fig))
    assert not done.broken and im.get_cmap().name != "jet" and all(wada.check(im.get_cmap()).values())
    fig, (a, b) = plt.subplots(1, 2)                                       # light and dark, with one hue for a color
    b.set_facecolor("#191919")
    for ax in (a, b):
        ax.plot([0, 1], color="#1f3f8f", label="Navy"), ax.plot([1, 0], color="#d99a2b", label="Gold")
    done = wada.optimize(fig)
    assert not done.broken and isinstance(done.check, dict) and len(done.check) == 2
    assert matplotlib.colors.to_hex(a.lines[0].get_color()) == "#1f3f8f" != matplotlib.colors.to_hex(b.lines[0].get_color())
    assert matplotlib.colors.to_hex(a.xaxis.get_major_ticks()[1].label1.get_color()) == "#000000"
    fig, ax = plt.subplots()
    dots = ax.scatter(range(9), range(9), c=["#2ca02c", "#d62728", "#ff7f0e"] * 3, s=20)
    assert not wada.optimize(fig).broken and len(np.unique(dots.get_facecolor(), axis=0)) == 3
    fig = plt.figure()
    ax = fig.add_subplot(projection="3d")
    for i, c in enumerate(["#2ca02c", "#d62728", "#ff7f0e"]):
        ax.scatter([i, 1, 2], [0, i, 1], [1, 2, i], color=c, label=str(i), depthshade=False)
    assert not wada.optimize(fig).broken
    many = np.random.default_rng(0).random((90, 3))                        # colors that nothing names are shades of one thing
    dots = ax.scatter(*np.random.default_rng(0).random((3, 90)), c=many, depthshade=False)
    assert not wada.optimize(fig).changes and np.allclose(np.sort(dots.get_facecolor()[:, :3], 0), np.sort(many, 0))
    plt.close("all")


def test_see_through_lines():
    """A line or text drawn with alpha is judged as it shows, not as if solid. Its alpha never changes: a line gets a
    darker color, and what stays too pale even so is left as it is, and `broken` says it."""
    fig, ax = plt.subplots()
    ax.plot([0, 1], color="#1f3f8f", alpha=.2, label="pale")
    ax.text(.5, .5, "faint", color="black", alpha=.3)
    report = wada.check(fig)
    assert report.colors["pale"][0] == "#d2d9e9" and not report["readable as lines on the page"] and not report["readable as text on the page"]
    done = _said(lambda: wada.optimize(fig))[0]
    assert done.broken == ["readable as text on the page"] and wada.check(fig)["readable as lines on the page"]
    assert ax.lines[0].get_alpha() == .2 and ax.texts[0].get_alpha() == .3 and ax.texts[0].get_color() == "black"
    assert done.moved["pale"] < .2 and wada.lightness(done["pale"]) < wada.lightness("#1f3f8f")
    ax.lines[0].set(alpha=.1, color="#5bb8f0"), ax.texts[0].remove()        # hopeless at this alpha
    done = _said(lambda: wada.optimize(fig))[0]
    assert done.broken == ["readable as lines on the page"] and ax.lines[0].get_color() == "#5bb8f0" and ax.lines[0].get_alpha() == .1
    plt.close(fig)


def test_optimize_gives_up_strength_last():
    """Grey is equally far from every hue, so a search that weighs every change alike drifts there.
    Lost strength counts ten times as much: on four party colors on two pages with grey print, every
    color keeps more than 40% of its strength. When none can, it says so: six of
    tab10 with twice the difference in grey."""
    import matplotlib
    from wada.color import chroma
    parties = {"Labour": "#d93a2f", "National": "#1f3f8f", "Lib Dems": "#f2c200", "Greens": "#2e9d4f",
               "Veldra First": "#8e44ad", "Regional": "#5bb8f0"}
    four = {k: parties[k] for k in ["Labour", "National", "Lib Dems", "Greens"]}
    before = chroma(hex_to_lab(list(four.values())))
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        fixed = wada.optimize(four, background=["white", "#16181d"], use="lines", grey=True)
    for page, result in fixed.items():
        assert not result.broken, (page, result.broken)
        kept = chroma(hex_to_lab(list(result.values()))) / before
        assert kept.min() > .4, (page, dict(result), kept.round(2))
    dark = wada.optimize(parties, background="#16181d", use="lines")
    assert "quieter" not in " ".join(c for c in dark.changes if c.startswith("National")), dark.changes

    tab = [matplotlib.colors.to_hex(c) for c in matplotlib.colormaps["tab10"].colors]
    said = _said(lambda: wada.optimize(tab[:6], "categorical", background="#191919", use="lines", grey=2))[1]
    assert "almost none of its hue" in said and "grey=False" in said, said
    assert "rgb_to_lab" not in said, said                    # the search's near-black colors are not 0 to 1


def test_optimize_looks_beyond_a_kept_color():
    """A yellow that has to be dark must get past a red that stays. The search stopped at the first poor answer, black,
    though a brown passes. It is also never worse off with more freedom."""
    given = {"Arden": "#d93a2f", "Belmont": "#1f3f8f", "Corvo": "#f2c200", "Dunmore": "#2e9d4f"}
    strength = lambda h: float(chroma(hex_to_lab([h]))[0])
    far = {}
    for name, how in {"one page": {}, "more hue": dict(hue=45), "two pages": dict(background=["white", "#16181d"])}.items():
        got = wada.optimize(given, use="lines", contrast=3, keep=["Arden"], **how)
        for page, one in (got.items() if name == "two pages" else [("white", got)]):
            assert not one.broken and one["Arden"] == given["Arden"], (name, page, one)
            assert strength(one["Corvo"]) > .06 and max(one.moved.values()) < .65, (name, page, dict(one), one.moved)
        far[name] = sum(m ** 2 for m in got["white"].moved.values()) if name == "two pages" else sum(m ** 2 for m in got.moved.values())
    assert max(far.values()) < 1.2 * min(far.values()), far


def test_figure_contours_in_one_color():
    """contour(colors=ink) was read as a colormap of one color, whose classes all look alike."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    ink, z = "#111314", np.add.outer(np.arange(9.), np.arange(9.))

    def drawn(draw):
        fig, ax = plt.subplots()
        ax.tick_params(colors=ink)
        draw(ax)
        r = wada.check(fig)
        plt.close(fig)
        return r
    r = drawn(lambda ax: ax.contour(z, colors=ink))
    assert all(r.values()) and not r.maps and {h for h, _ in r.colors.values()} == {ink}, r
    r = drawn(lambda ax: ax.contour(z, levels=[4, 9], colors=["#d93a2f", "#ffe14d"]))          # lines like any other
    assert r.worst["readable as lines on the page"][0] == "#ffe14d" and not r["readable as lines on the page"], r
    assert not drawn(lambda ax: ax.contourf(z, colors="none", hatches=["/", "o"])).maps        # only a hatch
    assert drawn(lambda ax: ax.contourf(z, cmap="viridis")).maps and drawn(lambda ax: ax.contour(z, cmap="viridis")).maps
    assert drawn(lambda ax: ax.contourf(z, levels=[0, 5, 9, 16], colors=["#eeeeee", "#999999", "#333333"])).maps
    r = drawn(lambda ax: (ax.imshow(z, **wada.heatmap(z)), ax.contour(z, colors=ink)))         # marks on the map below
    assert any(k.startswith("marks on map") for k in r), r


def test_figure_labels_on_fills():
    """A label on a bar is read on the bar: black on yellow failed on a dark page, and white on a pale
    bar passed on a white one."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from wada.preview import ON_FILL
    dark, pale = "#1f3f8f", "#d8d8cd"

    def read(draw, page="white", ink="#111314"):
        fig, ax = plt.subplots(facecolor=page)
        ax.set_facecolor(page)
        ax.tick_params(colors=ink)
        draw(ax)
        r = wada.check(fig)
        plt.close(fig)
        return r
    r = read(lambda ax: (ax.bar([0], [1], color="#ffd12e"), ax.text(0, .5, "23", color="black")), "#191919", "#c4c4c4")
    assert r[ON_FILL] and r["readable as text on the page"] and "#000000" not in r.colors, r
    r = read(lambda ax: (ax.bar([0], [1], color=pale, label="West"), ax.text(0, .5, "23", color="white")))
    assert not r[ON_FILL] and r.worst[ON_FILL][:2] == ("#ffffff", "West"), r
    label = lambda kind, **more: lambda ax: ax.bar_label(ax.bar([0, 1], [3, 4], color=dark), label_type=kind, **more)
    assert read(label("center", color="white"))[ON_FILL] and not read(label("center", color="black"))[ON_FILL]
    assert ON_FILL not in read(label("edge", color="black"))                                   # above the bar: on the page
    assert not read(lambda ax: (ax.pie([1, 2], colors=[dark, pale], autopct="%d%%", textprops={"color": "white"})))[ON_FILL]
    stack = lambda ink: lambda ax: (ax.stackplot([0, 1, 2], [2] * 3, [2] * 3, colors=[dark, pale]), ax.text(1, 1, "low", color=ink))
    assert read(stack("white"))[ON_FILL] and not read(stack("black"))[ON_FILL]
    big = lambda ink: lambda ax: (ax.scatter([0, 1], [0, 1], s=3000, c=[dark, pale]), ax.text(1, 1, "B", color=ink, ha="center"))
    assert read(big("black"))[ON_FILL] and not read(big("white"))[ON_FILL]
    r = read(lambda ax: (ax.axvspan(0, .5, color=dark, alpha=.15), ax.text(.25, .5, "band", color="#111314")))
    assert r[ON_FILL] and r.worst[ON_FILL][-1] > 3, r                                          # as the band shows on the page
    assert ON_FILL not in read(lambda ax: (ax.fill([0, 1, .5], [0, 0, 1], color=dark), ax.text(.05, .9, "a", color="black")))
    assert ON_FILL not in read(lambda ax: (ax.bar([0], [1], color=dark, zorder=5), ax.text(0, .5, "a", color="black")))
    for page, where in (("white", "center"), ("#191919", "bottom")):        # the cells of a table, and the texts in them
        fig, ax = plt.subplots(facecolor=page)
        ax.axis("off")
        table = ax.table([["up", "down"], ["1", "2"]], colLabels=["A", "B"], colColours=["#dddddd"] * 2, loc=where,
                         cellColours=[["#d62728", "#2ca02c"], ["#f2f2f2"] * 2])
        r = wada.check(fig)
        assert {"#d62728", "#2ca02c"} <= {h for h, _ in r.colors.values()} and not r["apart for color-blind readers"], r
        table[1, 0].get_text().set_color("#701010")
        assert not wada.check(fig)[ON_FILL]
        wada.optimize(fig)
        assert all(wada.check(fig).values()), wada.check(fig)
        assert to_hex(np.array(table[1, 1].get_facecolor()[:3]) * 255) != "#2ca02c"
    fig, ax = plt.subplots()                                                   # arrowheads are colored by value, as their lines are
    z = np.random.default_rng(1).normal(size=(9, 9))
    ax.streamplot(np.arange(9), np.arange(9), z, z.T, color=z, density=.5)
    assert all(wada.check(fig).values()), wada.check(fig)
    fig, ax = plt.subplots()
    ax.bar([0], [1], color=pale, label="West")
    ax.text(0, .5, "23", color="white")
    view = wada.preview(fig, views=("normal", "grey"))
    assert "#ffffff is hard to read on West" in view.axes[0].get_title()
    plt.close("all")


def test_figure_outlines_on_a_map():
    """wada advises an outline for a mark that is lost on a map, and check(fig) failed the mark all the same."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.patheffects import Normal, SimpleLineShadow, Stroke, withStroke
    ink, hours = "#303030", np.linspace(0, 12.4, 400).reshape(20, 20)            # the map's darkest color, in row 9

    def seen(draw, grey=False):
        fig, ax = plt.subplots()
        ax.imshow(hours, **wada.heatmap(hours, period=12.42))
        ax.tick_params(colors=ink)
        draw(ax)
        r = wada.check(fig, grey=grey)
        plt.close(fig)
        return [r[k] for k in r if k.startswith("marks on map")]
    line = lambda *effects: lambda ax: ax.plot([0, 19], [9, 9], color=ink, lw=1.5, path_effects=list(effects))
    halo = withStroke(linewidth=4, foreground="white")
    assert seen(line()) == [False] and seen(line(halo)) == [True] and seen(line(halo), grey=True) == [True, True]
    assert seen(line(Stroke(linewidth=4, foreground="white"), Normal())) == [True]
    for useless in (withStroke(linewidth=1.6, foreground="white"), withStroke(linewidth=4, foreground=ink),        # too
                    withStroke(linewidth=4, foreground="white", alpha=.1), SimpleLineShadow()):     # thin, alike, faint
        assert seen(line(useless, Normal())) == [False], useless
    assert seen(lambda ax: ax.contour(hours, levels=[5.8], colors=ink).set_path_effects([halo])) == [True]
    assert seen(lambda ax: (line(halo)(ax), ax.plot([0, 19], [9, 9], color=ink))) == [False]         # one has none
    dots = lambda **edge: lambda ax: ax.scatter([3, 15], [9, 9], c=ink, **edge)
    assert seen(dots()) == [False] and seen(dots(edgecolor="white", lw=1.5)) == [True]
    assert seen(dots(edgecolor="white", lw=.2)) == [False] and seen(dots(edgecolor=["white", ink], lw=1.5)) == [False]
    assert seen(lambda ax: ax.plot([3, 15], [9, 9], "o", color=ink, mec="white", mew=1.5)) == [True]


def test_preview_titles_fit():
    """Titles on the left or right were not counted, so the top one was cut off; long ones covered the
    pictures above them, also when centered."""
    import matplotlib.pyplot as plt
    for style in ({}, {"axes.titlelocation": "left"}, {"figure.constrained_layout.use": True}):
        for views in (("normal", "deutan", "grey"),):
            with plt.rc_context(style):
                fig, ax = plt.subplots(figsize=(6, 4))
                for i, c in enumerate(["#f0f0ec", "#ffffe8", "#fafafa"]):
                    ax.bar(i, 1, color=c, label=f"pale {i}")
                seen = wada.preview(fig, views=views)
                seen.canvas.draw()
            titles = [t.get_window_extent() for a in seen.axes for t in (a.title, a._left_title, a._right_title)
                      if t.get_text()]
            pictures = [a.get_window_extent() for a in seen.axes if a.images]
            assert len(titles) == len(views) == len(pictures)
            assert max(t.y1 for t in titles) < seen.bbox.y1, style
            assert not any(t.overlaps(p) for t in titles for p in pictures), style
            plt.close("all")


def test_heatmap_avoid_grey():
    """One grey in `avoid` "took every hue", and the map came out grey, nearest of all to that grey."""
    z = np.random.default_rng(0).random((8, 8))
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        plain, signed = wada.heatmap(z)["cmap"].name, wada.heatmap(z - .5, center=0)["cmap"].name
        for grey in ("#d7d7d7", "#111314", ["#d7d7d7", "#666666", "Black"]):
            assert wada.heatmap(z, avoid=grey)["cmap"].name == plain, grey
            assert wada.heatmap(z - .5, center=0, avoid=grey)["cmap"].name == signed, grey
        for data in (["#d93a2f"], ["#1f3f8f", "#f2c200"], ["#dd4027", "#40456a", "#fcb315", "#709390"]):
            for k in ({}, {"center": .5}):
                assert wada.heatmap(z, avoid=data, **k)["cmap"].name == wada.heatmap(z, avoid=[*data, "#d7d7d7"], **k)["cmap"].name
    with warnings.catch_warnings(record=True) as said:
        warnings.simplefilter("always")
        wada.heatmap(z, avoid="#d7d7d7")
    assert "#d7d7d7 would be hard to see on some" in " ".join(str(w.message) for w in said)      # still said, if it is drawn there


def test_shape_tells_apart():
    """Text is compared with text and guides with nothing, as their shape tells them apart; a grey that
    fills is compared with every mark."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    teal, grey, dark, ink = "#78cdd0", "#d7d7d7", "#17171c", "#111314"
    judged = lambda colors, use: wada.check(colors, background="white", use=use)
    blind = "apart for color-blind readers"
    assert not judged({"Rail": teal, "Others": grey}, "areas")[blind]
    as_grid = judged({"Rail": teal, "Grid": grey}, {"Grid": "guides", "rest": "areas"})
    assert all(as_grid.values()) and "stand out from the page" in as_grid, as_grid
    assert not judged({"Data": dark, "Ink": ink}, {"Data": "areas", "Ink": "lines"})["apart"]
    assert all(judged({"Data": dark, "Ink": ink}, {"Data": "areas", "Ink": "text"}).values())
    assert not judged({"Note": dark, "Ink": ink}, "text")["apart"]                    # two inks are compared
    assert not judged({"Grid": "#fafafa"}, "guides")["stand out from the page"]       # it must still be seen
    assert wada.optimize({"Data": dark, "Ink": ink}, background="white", use={"Data": "areas", "Ink": "text"}) == {
        "Data": dark, "Ink": ink}
    for limits in (None, (0, 1)):                        # 0 to 1: the axes and the data share coordinates
        fig, ax = plt.subplots()
        ax.axhline(.5, color=dark)                       # a gridline drawn by hand
        ax.plot([0, 1], color=ink)
        if limits:
            ax.set(xlim=limits, ylim=limits)
        r = wada.check(fig)
        assert r["apart"] and r.colors[dark][1] == "guides" and ("readable as lines on the page" in r or
                                                                 r.colors[ink][1] == "text"), r
        ax.plot([1, 0], color=dark)                      # the same color as a data line
        assert not wada.check(fig)["apart"], limits
        ax.lines[-1].remove()
        ax.axhline(.4, color=dark, label="limit")        # a line with a label says something
        assert not wada.check(fig)["apart"], limits
        plt.close(fig)


def _said(f):
    with warnings.catch_warnings(record=True) as said:
        warnings.simplefilter("always")
        out = f()
    return out, " ".join(str(w.message) for w in said)


def test_classes_keep_their_distance_from_the_center():
    """The same distance from the center has the same strength, also when one side reaches farther."""
    z = np.random.default_rng(0).uniform(-2, 8, (30, 30))
    def strength(bins, *values, **options):
        look = _said(lambda: wada.heatmap(z, center=0, bins=bins, **options))[0]
        return [100 - x for x in wada.lightness([look["cmap"](look["norm"](v)) for v in values])]
    near, same, far = strength(range(-2, 9), -1.5, 1.5, 7.5)
    assert abs(near - same) < 3 and far > 3 * near
    loss, gain, most = strength([-5, 0, 10, 20, 40], -2.5, 5, 30)
    assert loss < gain < most
    a, b, c, d = strength([-40, -10, 0, 10, 40], -20, -5, 5, 20)                 # even sides are spread as before
    assert abs(a - d) < 3 and abs(b - c) < 3 and a > 2 * b
    a, b = strength([-20, -5, 0, 2], -10, 1.5)                                   # the other way round
    assert b < a / 3


def test_signed_classes_use_the_whole_map():
    """The classes beside a middle one were only half a step from its grey, so a small loss and a small gain
    looked alike from seven classes on, though the map holds nine; and with one class on each side, the
    upper one got half the strength of the lower."""
    z = np.linspace(-20, 20, 400).reshape(20, 20)
    for hues in ((), ("#cc1236", "#006eb8"), ("brown", "teal")):
        for bins in ([-20, 0, 20], [-20, -1, 1, 20], [-20, -5, -1, 1, 5, 20], [-20, -10, -5, -1, 1, 5, 10, 20],
                     [-20, -14, -9, -5, -1, 1, 5, 9, 14, 20]):
            look, said = _said(lambda: wada.heatmap(z, *hues, center=0, bins=bins))
            c = [look["cmap"](i)[:3] for i in range(len(bins) - 1)]
            assert "too close" not in said and all(wada.check(c, type="categorical").values()), (hues, bins)
            L = np.array(wada.lightness(c))
            assert (abs(L - L[::-1]) < 3).all(), (hues, bins, L)                # both sides equally strong
    many = [-20, -17, -14, -11, -8, -5, -1, 1, 5, 8, 11, 14, 17, 20]
    assert "holds about 9 bins" in _said(lambda: wada.heatmap(z, "brown", "teal", center=0, bins=many))[1]


def test_values_outside_the_classes():
    z = np.random.default_rng(0).uniform(-3, 8, (30, 30))
    look, said = _said(lambda: wada.heatmap(z, bins=[0, 1, 3, 5]))
    assert 'below 0 and above 5' in said and 'extend="both"' in said
    assert not _said(lambda: wada.heatmap(z, bins=[0, 1, 3, 5], extend="neither"))[1]
    color = lambda look, v: to_hex(np.array(look["cmap"](look["norm"](v))[:3]) * 255)
    for options in (dict(bins=[0, 1, 3, 5], extend="both"), dict(bins=[-np.inf, 0, 1, 3, 5, np.inf])):
        look, said = _said(lambda: wada.heatmap(z, **options))
        assert "outside" not in said and len({color(look, v) for v in (-2, .5, 2, 4, 7)}) == 5
        fig, ax = plt.subplots()
        bar = fig.colorbar(ax.imshow(z, **look))
        fig.canvas.draw()
        assert bar.extend == "both"
        plt.close(fig)
    look, said = _said(lambda: wada.heatmap(z, bins=[-4, 0, 1, 3, 5], extend="max"))
    assert not said or "outside" not in said
    assert look["cmap"].colorbar_extend == "max"
    for wrong in (dict(extend="up"), dict(bins=[0, 1, 2], extend="up"), dict(bins=[0, np.inf])):
        try:
            wada.heatmap(z, **wrong)
            assert False, wrong
        except ValueError:
            pass


def test_scale_for_data_that_is_mostly_one_value():
    r = np.random.default_rng(0)
    for share in (.021, .03, .1, .4):
        z, hit = np.zeros(20000), r.random(20000) < share
        z[hit] = r.gamma(4, .6, hit.sum()) + .3
        norm = _said(lambda: wada.heatmap(z.reshape(100, 200)))[0]["norm"]
        assert norm.vmin == 0 and (z[hit] >= norm.vmax).mean() < .05, share
        norm = _said(lambda: wada.heatmap(np.where(r.random(z.shape) < .5, z, -z), center=0))[0]["norm"]
        assert (z[hit] >= norm.vmax).mean() < .05, share
    z = r.normal(1.2, 2.6, (60, 60))
    assert not _said(lambda: wada.heatmap(z, center=0))[1]
    z[0, :2] = 13, 14
    look, said = _said(lambda: wada.heatmap(z, center=0))
    assert "they reach 14, beyond" in said and "ignore=0" in said
    assert not _said(lambda: wada.heatmap(z, center=0, ignore=0))[1]


def test_figure_lists_every_failure():
    fig, ax = plt.subplots()
    ax.bar([0, 1, 2], [3, 3, 3], color=["#f9c1ce", "#2c3fa0", "#5a2a82"])
    for x, ink in enumerate(["#d93a2f", "black", "black"]):
        ax.text(x, 1.5, "word", color=ink, ha="center")
    found = wada.check(fig)
    rule = "readable as text on its fill"
    assert [w[:2] for w in found.failures[rule]] == [("#000000", "#5a2a82"), ("#000000", "#2c3fa0"), ("#d93a2f", "#f9c1ce")]
    assert found.failures[rule][0] == found.worst[rule] and set(found.failures) == {k for k, ok in found.items() if not ok}
    for report in (repr(found), wada.preview(fig).texts[0].get_text()):
        assert report.count(f"FAIL  {rule}") == 3
    pairs = wada.check(["#4477aa", "#4a7ab0", "#4070a5"], type="categorical")
    assert len(pairs.failures["apart"]) == 3 and repr(pairs).count("FAIL  apart:") == 3
    assert not wada.check(["#111111", "#ffdd00"], type="categorical").failures
    plt.close("all")


def test_figure_see_through():
    fig, ax = plt.subplots()
    ax.plot([0, 1], color="#0b1240")
    found, said = _said(lambda: wada.check(fig, background="#191919"))
    assert found.page == "#ffffff" and "has a page of its own" in said
    assert not _said(lambda: wada.check(fig, background="white"))[1]
    fig.patch.set_alpha(0)
    ax.patch.set_alpha(0)
    found, said = _said(lambda: wada.check(fig, background="#191919"))
    assert found.page == "#191919" and not found["readable as lines on the page"] and not said
    assert wada.check(fig).page == "#ffffff"
    plt.close(fig)


def test_figure_groups_beside_a_heatmap():
    """A bar of groups in a color of the heatmap beside it, as in a clustered heatmap."""
    z = np.random.default_rng(0).normal(size=(20, 20))
    look = wada.heatmap(z, center=0)
    def said(colors, **more):
        fig, (top, ax) = plt.subplots(2, 1)
        top.pcolormesh([[0, 0, 1, 1]], cmap=matplotlib.colors.ListedColormap(colors))
        ax.imshow(z, **look | more)
        text = _said(lambda: wada.check(fig))[1]
        plt.close(fig)
        return text
    red = to_hex(np.array(look["cmap"](.9)[:3]) * 255)
    assert f"{red} looks like a color of the map" in said([red, "#777777"])
    clear = next(h for h in wada.colors.values() if wada.check([h], type="categorical", avoid=look["cmap"])["unlike the heatmap"])
    assert "looks like" not in (text := said([clear, "#777777"])), text


def test_panels_on_one_scale():
    """heatmap() takes panels of several sizes, and check(fig) says when panels share a map but not its scale."""
    rng = np.random.default_rng(0)
    panels = [rng.random((4, 5)), 3 * rng.random((6, 3)), 2 * rng.random((5, 5))]
    one = wada.heatmap(panels, ignore=0)
    assert one["norm"].vmin == min(p.min() for p in panels) and one["norm"].vmax == panels[1].max()

    def said(looks, bars):
        fig, axes = plt.subplots(1, 3)
        for ax, z, look in zip(axes, panels, looks):
            im = ax.imshow(z, **look)
            if bars == "each":
                fig.colorbar(im, ax=ax)
        if bars == "one":
            fig.colorbar(im, ax=axes)
        out = _said(lambda: wada.check(fig))[1]
        plt.close(fig)
        return "different scales" in out

    own = [wada.heatmap(z, ignore=0) for z in panels]
    assert said(own, None) and said(own, "one") and not said(own, "each")
    assert not said([one] * 3, None) and not said([one] * 3, "one")


def test_outlines_make_mixtures_readable():
    """A solid outline in the fill's own color lets readers follow it, so what the fills mix to no longer matters. A
    see-through or black outline, or an invisible one, does not."""
    def said(edge, lw=2, step=False):
        fig, ax = plt.subplots()
        x = np.arange(10)
        for y, c, n in ((0, "#e0301e", "A"), (1, "#1f5fd0", "B")):
            ax.fill_between(x, y, y + 2, facecolor=(c, .5), edgecolor=c if edge == "own" else (c, .5) if edge == "faint" else edge, lw=lw, label=n)
            if step:
                ax.add_patch(plt.Rectangle((0, y), 9, 2, fill=False, edgecolor=c))
        ax.fill_between(x, 6, 8, color="#887cb0", label="C")
        out = _said(lambda: wada.check(fig))[1]
        plt.close(fig)
        return "'A' and 'B' overlap" in out and "solid outline" in out
    assert not said("own") and not said("none", step=True)
    assert said("none") and said("black") and said("faint") and said("own", lw=0)


def test_see_through_colors_in_a_set():
    """check() judges a see-through color as it looks on the page, in every form; the page may be dark."""
    solid = wada.check({"A": "#ec9d97", "B": "#1f3f8f"}, use="areas")
    for half in ("#d93a2f80", ("#d93a2f", .502), (217 / 255, 58 / 255, 47 / 255, .502)):
        found, said = _said(lambda: wada.check({"A": half, "B": "#1f3f8f"}, use="areas"))
        assert "see-through" not in said and abs(found.worst["apart"][2] - solid.worst["apart"][2]) < .05, half
    pages = wada.check({"A": "#d93a2f80", "B": "#1f3f8f"}, background=["white", "#191919"], use="areas")
    assert pages["white"].lightness["A"] > 65 and pages["#191919"].lightness["A"] < 40
    assert not wada.check([("#d93a2f", .12), ("#1f3f8f", .12)], "categorical")["apart"]
    try:
        wada.check({"A": ("#d93a2f", 50)})
        raise AssertionError("an alpha of 50 was taken")
    except ValueError as e:
        assert "alpha" in str(e)


def test_optimize_see_through_colors():
    """optimize() repairs see-through colors as they look on the page, keeps every alpha, and says which alpha would
    be enough when none passes. What it returns passes check() as it is."""
    base = {"A": "#c8502d", "B": "#2a5fa5", "C": "#6d8b2c"}
    at = lambda a: {k: (v, a) for k, v in base.items()}
    for options in ({}, {"grey": True}):
        assert not all(wada.check(at(.5), use="areas", **options).values())
        done, said = _said(lambda: wada.optimize(at(.5), use="areas", **options))
        assert not said and not done.broken and all(c[7:] == "80" for c in done.values()), (options, said)
        assert all(wada.check(done, use="areas", **options).values()), options
        solid = wada.optimize(base, use="areas", **options)                   # half as solid, so up to twice as far
        assert max(done.moved.values()) <= max(solid.moved.values()) / .5, (done.moved, solid.moved)
    both = wada.optimize(at(.5), use="areas", background=["white", "#191919"])
    assert all(all(wada.check(both[p], use="areas", background=p).values()) for p in both)
    kept = wada.optimize([("#c8502d", .5), "#6d8b2c80", "#2a5fa5"], "categorical", use="areas", keep=[0])
    assert kept[0] == "#c8502d80" and kept[2] == "#2a5fa5" and all(wada.check(kept, "categorical", use="areas").values())
    mark = wada.optimize({"A": ("#3a7a8a", .6)}, avoid="viridis", use="lines")         # mixes with each cell
    assert mark["A"].endswith("99") and all(wada.check(mark, avoid="viridis", use="lines").values())
    faint, said = _said(lambda: wada.optimize(at(.12), use="areas"))
    enough = float(said.split("alpha of ")[1].split()[0])
    assert faint.broken and all(wada.check({k: (c[:7], enough) for k, c in faint.items()}, use="areas").values())


def test_warnings_compare_what_meets():
    """Two histograms overlapped in one panel, and the warning named a teal that only other panels had. Thin lines were
    counted over all panels too. Colors meet in one plot, in those that lie on it, or in a legend that names them."""
    x, third = np.arange(10), "#887cb0"

    def mixes(where, legend=()):
        fig, (left, right) = plt.subplots(1, 2)
        left.fill_between(x, 0, 2, color="#e0301e", alpha=.5, label="A")
        left.fill_between(x, 1, 3, color="#1f5fd0", alpha=.5, label="B")
        ax = {"beside": right, "same": left, "inset": left.inset_axes([.5, .6, .4, .3]), "twin": left.twinx()}[where]
        ax.fill_between(x, 6, 8, color=third, label="C")
        colors = {"A": "#e0301e", "B": "#1f5fd0", "C": third}
        if legend:
            fig.legend(handles=[plt.Rectangle((0, 0), 1, 1, color=colors[n], label=n) for n in legend])
        out = _said(lambda: wada.check(fig))[1]
        plt.close(fig)
        return "'A' and 'B' overlap" in out and "'C'" in out
    assert not mixes("beside") and mixes("same") and mixes("inset") and mixes("twin")
    assert mixes("beside", "ABC") and not mixes("beside", "AB") and not mixes("beside", "AC")

    def thin(panels, legend=False, colors=("#1c4286", "#a62c37"), page="white"):
        fig, axes = plt.subplots(1, 2)
        axes[1].set_facecolor(page)
        lines = [axes[k].plot([1, 2], [3, 4], color=c, lw=.4, label=c)[0] for k, c in zip(panels, colors)]
        if legend:
            fig.legend(handles=lines)
        out = _said(lambda: wada.check(fig))[1]
        plt.close(fig)
        return "pt thin" in out
    assert thin((0, 0)) and not thin((0, 1)) and thin((0, 1), legend=True)
    assert not thin((0, 1), legend=True, colors=("#d93a2f", "#d93a2f"), page="black")            # one color on two pages


def test_report_in_words():
    """Contrast is given as a ratio, and names= gives a figure's colors their names."""
    assert "1.3:1, needs 1.5:1" in repr(wada.check({"Lib Dems": "#ffe14d", "Navy": "#1f3f8f"}, use="lines"))
    p = wada.palette({"Treg": "#f7d4c0", "CD8": "#1f3f8f"}, use="areas", room=0)
    fig, ax = plt.subplots()
    ax.scatter([1, 2], [1, 2], c=[p["Treg"], p["CD8"]], s=20)
    for names in (p, p.colors):
        found = wada.check(fig, names=names)
        assert {"Treg", "CD8"} <= set(found.colors) and "Treg, 1.4:1, needs 1.5:1" in repr(found)
    assert "#f7d4c0" in wada.check(fig).colors
    plt.close(wada.preview(fig, names=p))
    plt.close(fig)
    said = _said(lambda: wada.optimize({"Lib Dems": "#ffe14d", "Navy": "#1f3f8f"}, keep=["Lib Dems"], use="lines"))[1]
    assert "only kept colors" in said and "Lib Dems" in said
    for call in (lambda: wada.check("figure.svg"), lambda: wada.preview("figure.pdf"), *(lambda f=f, a=a: f(a) for f in (
            wada.check, wada.optimize, wada.preview) for a in (plt.figure().subplots(), None))):
        try:
            call()
            assert False
        except ValueError as e:
            assert "figure" in str(e)


def test_shape_at_a_place():
    """The highest shape of a collection at a pixel is the one that matplotlib finds by testing every shape."""
    matplotlib.use("Agg")
    from types import SimpleNamespace
    from matplotlib.collections import EllipseCollection, PatchCollection
    from matplotlib.patches import Rectangle, Wedge
    from wada.preview import _Shapes
    rng = np.random.default_rng(0)
    x, y = rng.uniform(1, 10, (2, 300))
    fig, axes = plt.subplots(2, 4, figsize=(12, 6))
    ax = axes.flat
    ax[0].scatter(x, y, s=rng.uniform(5, 900, 300), marker="*")
    ax[1].scatter(x, y, s=60)
    ax[1].set(xscale="log", yscale="log")
    ax[2].fill_between(np.sort(x), y[:300], 2)
    ax[3].stackplot(np.sort(x), y, y[::-1])
    ax[4].add_collection(PatchCollection([Rectangle((a, b), .8, .5, angle=30) for a, b in zip(x, y)] + [Wedge((5, 5), 2, 0, 200)]))
    ax[5].add_collection(EllipseCollection(rng.uniform(.2, 2, 300), .4, rng.uniform(0, 180, 300), units="x", offsets=np.c_[x, y], transOffset=ax[5].transData)
                         if matplotlib.__version_info__ < (3, 6) else
                         EllipseCollection(rng.uniform(.2, 2, 300), .4, rng.uniform(0, 180, 300), units="x", offsets=np.c_[x, y], offset_transform=ax[5].transData))
    ax[6].hexbin(x, y, gridsize=8)
    ax[7].scatter([3, np.nan, 5], [3, 4, 5], s=2000)
    ax[4].set(xlim=(0, 11), ylim=(0, 11))
    ax[5].set(xlim=(0, 11), ylim=(0, 11))
    fig.draw_without_rendering()
    hits = 0
    for a in ax:
        for c in a.collections:
            c.set_pickradius(0)
            shapes = _Shapes(c)
            for p in rng.uniform([a.bbox.x0, a.bbox.y0], [a.bbox.x1, a.bbox.y1], (60, 2)):
                found, at = c.contains(SimpleNamespace(x=p[0], y=p[1]))
                assert shapes.top(*p) == (at["ind"][-1] if found else None), (type(c), p)
                hits += found
    assert hits > 100, hits
    plt.close(fig)


if __name__ == "__main__":
    for name, test in list(globals().items()):
        if name.startswith("test_"):
            test()
            print("ok  ", name)
