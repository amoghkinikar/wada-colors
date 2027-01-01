
import wada
from wada.relations import hue_limit, kind, related


def test_related():
    c = wada.color
    assert related("#12354e", c("Light Glaucous Blue"))                    # dark colors tolerate a wider gap
    assert not related(c("Blue"), c("Yellow"))
    assert not related(c("English Red"), c("Cerulean Blue"))
    assert not related(c("Black"), c("White"))
    assert hue_limit("#222244", "#442222") > hue_limit("#ddddff", "#ffdddd")


def test_join():
    assert wada.join("English Red", "Cerulean Blue").id == 1
    new = wada.join(1, 2)
    assert new.id is None and len(new.colors) == 4 and new.roles
    assert wada.join(1, "English Red").id == 1
    seq = wada.join(119, "Dark Tyrian Blue", "Olympic Blue")
    assert seq.kind == "homologous" and seq.cmap("sequential").N == 256


def test_suggest():
    his = {frozenset(c.colors) for c in wada.combinations.values()}
    for kind, n in (("homologous", 3), ("paired", 4), ("separate", 4), ("one apart", 3)):
        got = wada.suggest(kind, n, count=5)
        assert len(got) == 5
        for c in got:
            assert c.kind == kind and c.info["colorblind"] and len(set(c.colors)) == n
            assert frozenset(c.colors) not in his
    assert all("Scarlet" in c.names for c in wada.suggest("separate", 3, include="scarlet", count=3))
    assert all("white" in c.info["lines_on"] for c in wada.suggest("separate", 3, background="white", use="lines", count=3))


if __name__ == "__main__":
    for name, test in list(globals().items()):
        if name.startswith("test_"):
            test()
            print("ok  ", name)
