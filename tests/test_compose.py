import json
import warnings
from itertools import combinations

import numpy as np
import wada
from wada.color import chroma, hex_to_lab
from wada.relations import _hue, _hue_gap, related

PLANS = [                                            # what, options
    ([1] * 5, {}),
    ([2, 2, 2], {}),
    ([2] * 5, {}),
    ([4, 1], {"between": "complementary"}),
    ([("shades", 4), 1], {"between": "complementary"}),
    ([1, ("shades", 4)], {"between": "complementary"}),
    ([("shades", 3), ("shades", 3)], {"between": "complementary"}),
    ([("shades", 2), ("shades", 2), 1], {"between": {(0, 1): "neighboring", (0, 2): "complementary"}}),
    ([("shades", 2), ("shades", 2)], {"between": ("same hue", "lighter")}),
    ([1, ("greys", 3)], {"between": "stronger"}),
    ([1, 1, 1], {"between": "evenly spaced"}),
    ([1, ("shades", 2), ("shades", 2)], {"between": "different hue"}),
    ([("paired", 4), ("greys", 1)], {}),
    ([("separate", 3), ("shades", 2)], {"between": "darker"}),
]


def look(hexes):
    lab = hex_to_lab(hexes)
    return lab[:, 0], chroma(lab), float(_hue(lab.sum(0)))


def check(relation, a, b, count):
    (la, ca, ha), (lb, cb, hb) = look(a), look(b)
    gap = _hue_gap(ha, hb)
    if relation in ("complementary", "neighboring", "same hue", "evenly spaced", "unrelated", "different hue") and min(ca.max(), cb.max()) < .02:
        return True
    return {"unrelated": not any(related(x, y) for x in a for y in b),
            "complementary": gap >= 119, "neighboring": 29 <= gap <= 91, "different hue": gap >= 29, "same hue": gap <= 21,
            "evenly spaced": gap >= 269 / count, "lighter": la.min() > lb.max(), "darker": la.max() < lb.min(),
            "stronger": ca.min() > cb.max(), "quieter": ca.max() < cb.min()}[relation]


def test_plans():
    for what, options in PLANS:
        with warnings.catch_warnings():
            warnings.simplefilter("error")
            got = wada.suggest(what, count=3, **options)
        assert len(got) == 3, what
        for c in got:
            assert len(set(c.colors)) == len(c.colors) and c.info["colorblind"], (what, c)
            assert set(c.colors) <= set(wada.colors.values())
            sizes = [s if isinstance(s, int) else s[1] for s in what]
            assert [len(s) for s in c.subsets] == sizes
            between = options.get("between", "unrelated")
            for i, j in combinations(range(len(what)), 2):
                names = between.get((i, j), "unrelated") if isinstance(between, dict) else between
                for name in (names,) if isinstance(names, str) else names:
                    assert check(name, c.subsets[i], c.subsets[j], len(what)), (what, name, c)


def _differ(sets, given=()):
    """No two sets share more than half of their new colors, matched one to one in any order."""
    from scipy.optimize import linear_sum_assignment
    from wada.color import look as seen
    from wada.roles import DISTINCT
    for a, b in combinations(sets, 2):
        A, B = (seen(hex_to_lab([c for c in s.colors if c not in given])) for s in (a, b))
        same = np.linalg.norm(A[:, None] - B[None], axis=-1) < DISTINCT
        r, c = linear_sum_assignment(~same)
        if same[r, c].sum() > len(A) // 2:
            return False
    return True


def test_variety():
    """Sets differ in at least half of their new colors; a crowded request gives fewer, with a warning."""
    assert _differ(wada.suggest(4, background="white"))
    with warnings.catch_warnings(record=True) as w:
        warnings.simplefilter("always")
        crowded = wada.suggest(4, background="#d9d9d9", contrast=3)             # a grey page leaves little contrast
    strict = [c for c in crowded if not c.loosened]
    assert 1 <= len(strict) < len(crowded) and len(crowded) >= 6 and _differ(crowded)
    assert crowded[:len(strict)] == strict                          # sets that meet it in full come first
    assert any("look different" in str(x.message) and ".loosened" in str(x.message) for x in w)
    for c in crowded[len(strict):]:                                 # only contrast is loosened, and by a third at most
        need = float(c.loosened.split(" instead")[0].split()[-1].split(":")[0])
        assert 2 <= need < 3
        assert all(wada.check(list(c.colors), type="categorical", background="#d9d9d9", contrast=need).values())
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        assert not any(c.loosened for c in wada.suggest(5, background="white", use="areas"))   # nothing to loosen
        assert wada.suggest(6, background="white", use="lines") == []                         # nothing met: none


def test_fixed_meanings():
    """Colors that are fixed by custom, such as red and blue for spins, leave room for others."""
    given = [["Blue"], ["Carmine"], ["Black", "Deep Violet Plumbeous"]]
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        got = wada.suggest([*given, ("shades", 2), ("shades", 2)], between="different hue", background="white")
    assert len(got) >= 2 and _differ(got, {c for g in given for c in map(wada.color, g)})
    for c in got:
        assert c.subsets[:2] == ((wada.color("Blue"),), (wada.color("Carmine"),))
        for s in c.subsets[3:]:
            assert all(_hue_gap(look(s)[2], look(spin)[2]) >= 30 for spin in c.subsets[:2])
    for c in wada.suggest([*given, ("shades", 2), ("shades", 2)],
                          between={(4, 3): "complementary", "rest": "different hue"}):
        assert _hue_gap(look(c.subsets[3])[2], look(c.subsets[4])[2]) >= 119
        assert all(_hue_gap(look(s)[2], look(spin)[2]) >= 30 for s in c.subsets[3:] for spin in c.subsets[:2])


def test_use_avoid_and_same_lightness():
    from wada.color import hex_to_lab
    spins = [["Blue"], ["Carmine"], ("shades", 2), ("shades", 2), ("shades", 2)]
    rest = {(2, 3): ("complementary", "same lightness"), (2, 4): "same lightness", (3, 4): "same lightness",
            "rest": "different hue"}
    for c in wada.suggest(spins, between=rest, count=3):
        L = [hex_to_lab(list(s))[:, 0] for s in c.subsets[2:]]
        assert all(abs(np.sort(a) - np.sort(b)).max() <= .035 + 1e-9 for a in L for b in L)
    plain = wada.suggest(5, background="white", between="different hue", count=1)[0]
    thin = wada.suggest(5, background="white", between="different hue", use="lines", count=1)[0]
    gap = lambda c, mark: min(np.linalg.norm(look_of(a, mark) - look_of(b, mark))
                               for i, a in enumerate(c.colors) for b in c.colors[i + 1:])
    assert gap(thin, "line") >= .14 > 0 and len(plain.colors) == 5
    marked = wada.suggest([2, 1], avoid={0: "afmhot"}, background="white", count=2)
    assert len(marked) == 2
    for name in ("viridis", "magma", "Blues"):       # as check() judges them: lines as lines, fills as fills
        for use in ("lines", "areas"):
            with warnings.catch_warnings():
                warnings.simplefilter("ignore")
                got = wada.suggest([1, ["Black"]], avoid={0: name}, background="white", use=use)
            assert got, (name, use)
            for c in got:
                r = wada.check({"mark": c.colors[0]}, avoid=name, use=use)
                assert r["unlike the heatmap"], (name, use, c.colors, r.worst)


def look_of(h, mark):
    from wada.color import hex_to_lab, look
    return look(hex_to_lab([h])[0], mark)


def test_subset_classes():
    for c in wada.suggest([("shades", 4), ("greys", 2), ("paired", 4)], count=3):
        shades, greys, paired = c.subsets
        light, _, _ = look(shades)
        assert (np.diff(light) >= .079).all() and len({shades[0], *shades}) == 4
        assert look(greys)[1].max() < .02
        assert [len(f) for f in wada.relations.families(paired)[0]] == [2, 2]


def test_starting_colors():
    red, blue = wada.color("Scarlet"), wada.color("Cerulean Blue")
    for c in wada.suggest([("shades", 3, "Scarlet"), ("shades", 2, "#1775a3")], count=3):
        assert red in c.subsets[0] and blue in c.subsets[1]
    for c in wada.suggest([2, 2], include=["Scarlet", "Cerulean Blue"], count=3):
        assert red in c.colors and blue in c.colors
    for c in wada.suggest([("shades", 3, "#8844aa"), 1], between="complementary", count=3):
        assert "#8844aa" in c.subsets[0]                     # not one of Wada's


def test_ready_made_groups():
    mine = [wada.color("Scarlet"), wada.color("Cerulean Blue")]          # unrelated, and kept anyway
    for c in wada.suggest([["Scarlet", "Cerulean Blue"], 2], count=3):
        assert list(c.subsets[0]) == mine and len(c.subsets[1]) == 2
        assert check("unrelated", *c.subsets, 2)
    for c in wada.suggest(["Scarlet", ("shades", 3)], between="complementary", count=3):
        assert c.subsets[0] == (mine[0],) and check("complementary", *c.subsets, 2)
    book = wada.get(154)
    for c in wada.suggest([book, ("greys", 1)], count=2):
        assert c.subsets[0] == book.colors
    pair = wada.Combination(None, ("Scarlet", "Cerulean Blue"), tuple(mine), {})
    assert all(set(mine) <= set(c.colors) for c in wada.suggest([2, 2], include=pair, count=2))


def test_other_colors():
    his = set(wada.colors.values())
    new = 0
    for c in wada.suggest([("shades", 4), 1], between="complementary", colors="near", count=4):
        assert set(c.subsets[0]) & his                       # the family starts from one of his colors
        for name, h in zip(c.names, c.colors):
            assert (h in his) != name.startswith("near ")
            new += h not in his
    assert new
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        sets = {c: wada.suggest(4, colors=c, background="white", use="lines", count=8) for c in ("near", "any")}
    assert all(set(s.colors) & his for s in sets["near"])    # of separate colors, one is his; the rest can be new
    assert any(not set(s.colors) <= his for s in sets["near"])
    assert any(not set(s.colors) & his for s in sets["any"])
    for s in sets["any"]:                                # every rule holds for new colors as well
        assert all(wada.check(list(s.colors), type="categorical", background="white", use="lines").values()), s.colors
        assert all(n == h if h not in his and not n.startswith("near ") else n != h for n, h in zip(s.names, s.colors))
    assert wada.suggest(8, colors="any", background="white", use="areas", count=1)           # one more than his allow
    one = wada.suggest([2, 1, 1], colors={0: "any", "rest": "wada"}, background="white", use="areas", count=4)
    assert one and all(set(s.subsets[1] + s.subsets[2]) <= his for s in one) and any(not set(s.subsets[0]) <= his for s in one)
    mine = ["#1b9e77", "#d95f02", "#7570b3", "#e7298a", "#66a61e", "#e6ab02"]
    assert all(set(c.colors) <= set(mine) for c in wada.suggest([1, 1, 1], colors=mine, count=1, colorblind=False))


def test_mistakes_are_explained():
    for call in (lambda: wada.suggest("paired"), lambda: wada.suggest("pairs", 4), lambda: wada.suggest("paired", 3),
                 lambda: wada.suggest([2, 2], 4), lambda: wada.suggest(0), lambda: wada.suggest([]), lambda: wada.suggest([2, 2], between="opposite"),
                 lambda: wada.suggest([2, 2, 2], between="complementary"), lambda: wada.suggest([2, 2], between={(0, 2): "any"}),
                 lambda: wada.suggest([2, 2], colors="pantone"), lambda: wada.suggest([2, ("shades", 2, "Scarlet", 4)]),
                 lambda: wada.suggest([["Scarlet", "Blue"]]), lambda: wada.suggest([["Scarlet"], "quiet"]),
                 lambda: wada.suggest([2, ("quiet", 1, "Scarlet")]), lambda: wada.suggest([2, "quiet"], between={(0, 1): "lighter"}),
                 lambda: wada.suggest({"a": 1, "b": 1}, use={"c": "text"}), lambda: wada.suggest({"a": 1, "b": 0})):
        try:
            call()
        except ValueError as e:
            assert len(str(e)) > 20
        else:
            raise AssertionError("no error")
    for request, said in ((15, "The most that fits is 7 of the 15 colors asked for. It works with"),   # plain counts
                          ({"Gain": 4, "Loss": 4, "Mid": 4, "Rest": 4}, "of the 16 colors asked for ('")):  # and by name
        with warnings.catch_warnings(record=True) as w:
            warnings.simplefilter("always")
            assert wada.suggest(request, background="white") == []
        assert any(said in str(x.message) for x in w), [str(x.message) for x in w]
    with warnings.catch_warnings(record=True) as w:                                                    # both fit, but not in order
        warnings.simplefilter("always")
        assert wada.suggest(2, colors="warm", background="#191919", ordered=True) == []
    assert str(w[0].message).startswith("no set found. It works with") and "no `ordered`" in str(w[0].message), str(w[0].message)


def test_hue_words():
    """A hue fixed by custom, the color left to choose: Wada's colors by hue sectors set by his names."""
    blue, warm = wada.colors(hue="blue"), wada.colors(hue="warm")
    assert "Antwerp Blue" in blue and "Blue" in blue and "Scarlet" not in blue
    assert "Orange" in wada.colors(hue="orange") and "Yellow" in wada.colors(hue="yellow") and "Yellow" in warm
    assert "Khaki" in wada.colors(hue="brown or yellow") and "Scarlet" in warm and "Blue" not in warm
    assert "Spectrum Red" not in wada.colors(hue="brown") and "Fawn" not in wada.colors(hue="pink")
    assert set(wada.colors(hue="grey")) & {"Neutral Gray", "White"}
    nearest = wada.colors(hue="blue", near="#000080", n=3)
    assert len(nearest) == 3 and set(nearest) <= set(blue)
    sets = wada.suggest([1, 1], between="complementary", colors={0: "blue", 1: "brown or yellow"},
                        background="white", use="lines", count=3)
    for s in sets:
        assert s.colors[0] in blue.values() and s.colors[1] in wada.colors(hue="brown or yellow").values()
    for bad in ("bluey", "blue or bluey"):          # "bluish" is an ISCC-NBS word
        try:
            wada.colors(hue=bad)
        except ValueError:
            pass
        else:
            raise AssertionError(bad)


def test_descriptors():
    """Descriptors before a hue word, or alone: ranges of lightness and chroma, the same for every hue."""
    from wada import library
    lc = lambda hexes: (hex_to_lab(list(hexes))[:, 0], chroma(hex_to_lab(list(hexes))))
    pale = wada.colors(hue="pale blue")
    L, C = lc(pale.values())
    assert "Pale King's Blue" in pale and (L >= .7).all() and (C < .1).all() and set(pale) <= set(wada.colors(hue="blue"))
    assert "Blue" in wada.colors(hue="bright blue") and "Blue" not in pale
    for word, (lo, hi, weak, strong) in {"bright": (0, 1.01, .12, 1), "muted": (0, 1.01, library.HUED, .07),
                                         "dark grey": (0, .45, 0, library.HUED), "deep": (0, .5, .08, 1)}.items():
        L, C = lc(wada.colors(hue=word).values())
        assert len(L) and (L >= lo).all() and (L < hi).all() and (C >= weak).all() and (C < strong).all(), word
    both = wada.colors(hue="dark red or deep purple")
    assert set(wada.colors(hue="dark red")) | set(wada.colors(hue="deep purple")) == set(both)
    assert not library.is_hue("Dark Citrine") and wada.color("Dark Citrine")          # his names stay names
    assert "Fawn" in wada.colors(hue="light brown") and "Old Rose" in wada.colors(hue="dark pink")   # names overlap:
    assert "Vistoris Lake" in set(wada.colors(hue="muted red")) & set(wada.colors(hue="brown"))     # a muted red is a brown
    assert "Red" not in wada.colors(hue="brown")                                                    # a strong one is not
    assert not {"Sepia", "Olive", "Lincoln Green"} & set(wada.colors(hue="yellow"))   # his names: dark yellows are olive
    assert {"Olive", "Lincoln Green"} <= set(wada.colors(hue="olive")) and "Lincoln Green" in wada.colors(hue="green")
    assert wada.colors(hue="pale cyan") == wada.colors(hue="pale teal")          # one hue, two words
    assert "Khaki" in wada.colors(hue="dark yellow") and "Burnt Sienna" in wada.colors(hue="dark orange")
    for bad, said in {"bright grey": "strength", "dark light blue": "different colors", "pale bluey": "descriptor",
                      "vivid blackish": "ISCC-NBS", "light navy": "light navy"}.items():
        try:
            wada.colors(hue=bad)
        except ValueError as e:
            assert said in str(e), (bad, str(e))
        else:
            raise AssertionError(bad)
    assert library.faint(["#f8b6ba"], "light red")[0] < library.faint(["#f8b6ba"], "red")[0]     # a light red: no pink
    try:
        wada.suggest([1, 1], colors={0: "bright teal", "rest": "wada"}, background="white")
    except ValueError as e:
        assert '"near bright teal"' in str(e)
    else:
        raise AssertionError("Wada has no bright teal")
    teals = [s.colors[0] for s in wada.suggest([1, 1], colors={0: "any bright teal", "rest": "wada"}, background="white", count=3)]
    assert teals and library.of_hue(teals, "bright teal").all()
    p = wada.palette({"A": 1, "B": 1}, colors={"A": "pale blue", "B": "dark red"}, room=0)
    assert library.of_hue([p["A"]], "pale blue").all() and library.of_hue([p["B"]], "dark red").all()


def test_iscc_names():
    """ISCC-NBS names, and their words, are read their way: each centroid is in its own block."""
    from wada import library
    names, centroids = library._iscc()
    blocks = json.loads(library._ISCC.read_text())["centroids"]
    shown = [b for b in blocks if b["hex"]]
    assert len(blocks) == 267 and len(shown) == 260
    for b in shown:
        if set(b["name"].split()) & library.ISCC_OWN:              # read the ISCC-NBS way, not as wada's own words
            assert library.of_hue([b["hex"]], b["name"]).all(), b["name"]
    assert "Violet" == next(iter(wada.colors(hue="violet")))     # his color of that name first
    assert set(wada.colors(hue="vivid purplish blue")) <= set(wada.colors(hue="vivid blue") or wada.colors(hue="vivid"))
    assert library.faint(["#1f3f8f"], "strong blue")[0] == 0


def test_color_words():
    """Words fitted to the xkcd survey, his color of that name first, and words for a kind of set."""
    from wada import library
    assert list(wada.colors(hue="khaki"))[0] == "Khaki" and list(wada.colors(hue="slate"))[0] == "Slate Color"
    assert wada.colors(hue="navy blue") == wada.colors(hue="navy") and "navy blue" in wada.colors.words["navy"]
    L = hex_to_lab(list(wada.colors(hue="navy").values()))[:, 0]
    assert (L < .35).all() and len(L)
    assert library.unusual([wada.colors["Khaki"]], "khaki")[0] < .02             # his Khaki is the plainest
    for word, (lo, hi, weak, strong) in {w: (*library.DESCRIPTORS[w][0], *library.DESCRIPTORS[w][1])
                                         for w in ("pastel", "neon", "dusty")}.items():
        L, C = (lambda lab: (lab[:, 0], chroma(lab)))(hex_to_lab(list(wada.colors(hue=word).values())))
        assert len(L) and (L >= lo).all() and (L < hi).all() and (C >= weak).all() and (C < strong).all(), word
    assert "Sepia" in wada.colors(hue="earthy") and "Blue" not in wada.colors(hue="earthy")
    assert "Blue" in wada.colors(hue="jewel") and not set(wada.colors(hue="jewel")) & set(wada.colors(hue="pale"))
    sets = wada.suggest(3, colors="near navy or khaki or earthy", background="white", count=2)
    assert sets and all(library.of_hue(s.colors, "navy or khaki or earthy").all() for s in sets)


def test_feel():
    """Ou and Luo's color emotions: known values, the words, and sets that come first for a feel."""
    from wada.feel import cielab, leans, scales
    assert np.allclose(cielab(["#ff0000"])[0][:3], [53.24, 80.09, 67.20], atol=.02)
    s = scales(["#d93a2f", "#1f3f8f", "#f4c2c2", "#000000"])
    assert s["warm"][0] > 0 > s["warm"][1] and s["heavy"][3] > s["heavy"][2] and s["hard"][2] < 0 < s["hard"][3]
    f = wada.feel(["#f4c2c2", "#c2d4f4"])
    assert {"light", "soft"} <= set(f.words) and f["heavy"] < 0
    for bad in ("warm and cool", "sweet"):
        try:
            wada.suggest(3, feel=bad)
        except ValueError:
            pass
        else:
            raise AssertionError(bad)
    page = dict(background="white", count=3)
    plain = wada.feel(wada.suggest(4, **page)[0])
    for said, scale, sign in (("soft", "hard", -1), ("warm", "warm", 1), ("cool", "warm", -1), ("heavy", "heavy", 1)):
        sets = wada.suggest(4, feel=said, **page)        # warm: four unrelated hues cannot all be warm
        assert sets and all(leans(s.colors, said).all() for s in sets), said          # every color, not the mean
        assert sign * (wada.feel(sets[0])[scale] - plain[scale]) > .5, said
    assert not leans(["#c0a9b3", "#808080"], "cool").any()     # a greyish pink and a grey are not cool
    browns = ["#72523f", "#644338", "#8d5a41", "#816646"]       # dull browns, which the published zero made cool
    assert leans(browns, "warm").all() and "warm" in wada.feel(browns).words and abs(scales(["#808080"])["warm"][0]) < .05
    assert leans(["#fff200", "#f8ed43"], "warm").all() and not leans(["#7b7b59"], "warm").any()   # yellows; an olive not
    assert not leans(["#c7d14f"], "warm").any() and not leans(["#c7d14f"], "cool").any()     # a yellow-green: neither
    p = wada.palette({"A": 1, "B": 1, "C": 1, "Others": "quiet"}, feel="warm", room=0)
    assert leans([p[k] for k in "ABC"], "warm").all()


def test_any_hue():
    """"any blue" and "near blue" give blues beyond Wada's, and not one blue in every set."""
    from wada.library import of_hue
    his = set(wada.library.colors.values())
    page = dict(background="white", use="areas")
    for word in ("any blue", "near blue", "blue"):
        blues = [s.colors[0] for s in wada.suggest([1, 1], colors={0: word, "rest": "wada"}, **page)]
        assert of_hue(blues, "blue").all() and max(map(blues.count, blues)) <= 3, (word, blues)
        assert set(blues) <= his if word == "blue" else set(blues) - his, (word, blues)
    sets = wada.suggest([("shades", 3), 1], colors={0: "any teal", "rest": "wada"}, background="white", use="lines")
    assert sets[0].loosened is None and of_hue(list(sets[0].subsets[0]), "teal").all()
    p = wada.palette({"Loss": 1, "Gain": 1}, colors={"Loss": "any red", "Gain": "any blue"}, use="areas", room=0)
    assert of_hue([p["Loss"]], "red").all() and of_hue([p["Gain"]], "blue").all()
    with warnings.catch_warnings(record=True) as told:
        warnings.simplefilter("always")
        assert not wada.suggest([("shades", 3), 1], colors={0: "teal", "rest": "wada"}, background="white", use="lines", contrast=3)
    assert "any teal" in str(told[0].message)
    try:
        wada.suggest(2, colors="any bluey")
    except ValueError as e:
        assert "any blue" in str(e)
    else:
        raise AssertionError("an unknown hue word passed")


def test_review():
    """What a review of suggest() found, so that it stays mended."""
    from wada.color import contrast
    from wada.compose import _pool
    page = dict(background="white")
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        for what, use in (({"Ink": "Black", "A": 1, "B": 1}, {"Ink": "text"}), ({"G": 1, "A": 1, "B": 1}, {"G": "areas"})):
            for c in wada.suggest(what, use=use, _loosen=False, **page):           # the page still counts for A and B,
                ab = [c.subsets[n] for n in "AB"]                                   # as fills
                assert wada.check(ab, type="categorical", background="white", use="areas")["stand out from the page"]
        for starts in (["#1c4286", "#006eb8", "#97acc8"], ["#1c4286", "#97acc8"]):         # the order of your colors
            some = [wada.suggest([("shades", 4, s)], colors="any", use="areas", **page) for s in (starts, starts[::-1])]
            assert some[0] and [c.colors for c in some[0]] == [c.colors for c in some[1]]
        blues = ("shades", 3, ["#051230", "#5a82b3"])                              # every place with every quiet grey
        assert wada.suggest([2, 1, blues, "quiet"], use="lines", **page)
        p = _pool(("wada",))
        clash = [p.clash[(i := [p.hexes.index(h) for h in c.colors])][:, i].any() for c in wada.suggest(6, count=20, use="areas", **page)]
        assert clash == sorted(clash) and not clash[0]                             # green with purple last
        assert wada.suggest([1, 1], colors={0: "red", 1: "blue"}, use="areas", **page)[0].colors[0] in ("#cc1236", "#aa2e31", "#e31f26")
        brown = wada.suggest([1, 1], colors={0: "brown", "rest": "wada"}, use="areas", **page)[0].colors[0]
        assert chroma(hex_to_lab([brown]))[0] < .13                                # not an orange
        greys = wada.suggest(1, colors="grey", use="areas", **page)                # greys without any tint as well
        assert chroma(hex_to_lab(list(greys[0].colors)))[0] < .02
        mine = ["#111111", "#888888", "#d93a2f", "#1f3f8f", "#f2c200"]
        assert {"#111111", "#888888"} & {h for c in wada.suggest(3, colors=mine, use="areas", **page) for h in c.colors}
        steps = {"A": ("shades", ["strong", "mid", "pale"], "#5a82b3")}            # the first stands out most
        for got in (wada.suggest(steps, background="#191919", use="areas", colors="near")[0].subsets["A"],
                    wada.palette(steps, background="#191919", use="areas", room=0)):
            light = [hex_to_lab([got[k]])[0, 0] for k in ("strong", "mid", "pale")]
            assert light == sorted(light, reverse=True)
    assert len(wada.suggest(np.int64(3), contrast=np.float32(3), count=np.int32(2), **page)) == 2


def _loud(hexes, page="white"):
    from wada import library
    from wada.compose import loudness
    return loudness(list(hexes), library._background(page))


def test_quiet_greys_in_suggest():
    """A set left no room for a quiet grey, which only palette() could add, and often could not."""
    for what, page in (([2, 2, "quiet"], "white"), ([2, 2, 2, 2, "quiet"], "white"), ([2, 2, 2, ("quiet", 2)], "#191919"),
                       ([1] * 6 + ["quiet"], "white"), ([1, "quiet"], "white")):
        sets = wada.suggest(what, background=page, use="areas", count=4)
        assert sets, what
        for s in sets:
            *data, greys = s.subsets
            data = [c for part in data for c in part]
            assert all(wada.check([*data, *greys], type="categorical", background=page, use="areas").values()), s.subsets
            assert max(_loud(greys, page)) < min(_loud(data, page)), s.subsets        # context never outshouts the data
            assert all(chroma(hex_to_lab([g]))[0] < 1 for g in greys)
    grid = wada.suggest([2, 2, "quiet"], background="white", use={2: "guides", "rest": "areas"}, count=2)
    assert len(grid) == 2
    assert len(wada.suggest(1, background="white")[0].colors) == 1


def test_requests_by_names():
    """The same request, written the same way, works in suggest() and in palette()."""
    what = {"Gain": 2, "Loss": ["small", "large"], "Ink": "Black", "Others": "quiet"}
    options = {"background": "white", "use": {"Ink": "text", "rest": "areas"}, "colors": {"Gain": "blue"},
               "between": {("Gain", "Loss"): "complementary"}}
    sets = wada.suggest(what, **options)
    assert sets
    for s in sets[:3]:
        got = s.subsets
        assert list(got) == list(what) and len(got["Gain"]) == 2 and list(got["Loss"]) == ["small", "large"]
        assert got["Ink"] == wada.color("Black") and isinstance(got["Others"], str)
        kept = wada.palette(got, background="white", use=options["use"], room=0)
        assert kept["Gain"] == got["Gain"] and kept["small"] == got["Loss"]["small"], got
        assert kept["Ink"] == got["Ink"] and kept["Others"] == got["Others"]
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        loose = [s for s in wada.suggest({f"f{k}": 1 for k in range(4)}, background="#d9d9d9", use="lines", contrast=3, count=12) if s.loosened]
    assert loose and all(list(s.subsets) == [f"f{k}" for k in range(4)] for s in loose)


def test_exact_search():
    """It finds a set exactly when there is one, and the clearest of all: compared with trying every set."""
    from itertools import product
    from types import SimpleNamespace
    from wada.exact import Exact
    rng, fits = np.random.default_rng(0), 0
    for k in range(60):
        n, slots, alike = 8, 3 + k % 2, k % 3 > 0                          # with slots that can trade places, and without
        clash = np.triu(rng.random((n, n)) < .15, 1)
        clash = clash | clash.T
        dom = np.tile(rng.random(n) < .9, (slots, 1)) if alike else rng.random((slots, n)) < .8
        table = lambda: (ok := np.triu(rng.random((n, n)) < .45, 1), margin := rng.uniform(1, 3, (n, n)).round(1)) and (ok | ok.T, np.triu(margin) + np.triu(margin, 1).T)
        one, pairs = table(), list(combinations(range(slots), 2))
        tables = {q: one if alike else table() for q in pairs}
        plan = SimpleNamespace(p=SimpleNamespace(L=rng.random(n), C=rng.random(n) * .2, H=rng.random(n) * 360, clash=clash), tables=tables)
        for allowed in (True, False):
            sets = [x for x in product(range(n), repeat=slots) if all(dom[s, c] for s, c in enumerate(x)) and
                    all(tables[s, t][0][x[s], x[t]] and (allowed or not clash[x[s], x[t]]) for s, t in pairs)]
            clear = lambda x: min(tables[s, t][1][x[s], x[t]] for s, t in pairs)
            exact, found = Exact(plan, cap=9), []
            while (x := exact.find(dom, tables, *((clear(found[-1]), True) if found else ()), clash=allowed)) is not None:
                assert tuple(x) in sets
                found.append(tuple(x))
            assert bool(found) == bool(sets) and (not sets or clear(found[-1]) == max(map(clear, sets)))
            fits += bool(sets)
    assert 20 < fits < 100, fits                                           # both answers came up often


def test_what_cannot_be_done_is_known():
    """One color too many is refused by proof, without the search by chance, and it says how many fit."""
    from wada import compose
    search, compose._search = compose._search, None
    try:
        for n, use in ((6, "lines"), (8, "areas")):
            with warnings.catch_warnings(record=True) as said:
                warnings.simplefilter("always")
                assert wada.suggest({f"g{k}": 1 for k in range(n)}, use=use) == []
            assert f"The most that fits is {n - 1} of the {n} colors" in str(said[0].message) and 'between="any"' in str(said[0].message)
    finally:
        compose._search = search


if __name__ == "__main__":
    for name, test in list(globals().items()):
        if name.startswith("test_"):
            test()
            print("ok  ", name)
