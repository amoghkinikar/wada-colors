"""from_photo() and palette_from_photo(), on pictures made here."""
import tempfile
import warnings
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import numpy as np

import wada
from wada import colormaps
from wada.color import chroma, lab_to_rgb, rgb_to_lab
from wada.photo import from_photo


def picture(*parts, size=60):
    """Stripes from top to bottom, each (hue in degrees, strength, darkest, palest), with noise in lightness."""
    rng, rows = np.random.default_rng(0), []
    for hue, strength, low, high in parts:
        L = rng.uniform(low, high, (size // len(parts), size))
        rows.append(np.stack([L, np.full_like(L, strength * np.cos(np.radians(hue))), np.full_like(L, strength * np.sin(np.radians(hue)))], -1))
    return lab_to_rgb(np.concatenate(rows)).clip(0, 255).round().astype("uint8")


def lab_of(cmap):
    return rgb_to_lab(colormaps._array(cmap))


def hue_at(cmap, place):
    a, b = lab_of(cmap)[int(place * 255), 1:]
    return np.degrees(np.arctan2(b, a)) % 360


def near(hue, wanted, by=30):
    return abs((hue - wanted + 180) % 360 - 180) < by


ROCK_AND_SKY = picture((250, .10, .6, .9), (50, .08, .25, .55))


def test_two_hues_do_not_become_grey():
    m = from_photo(ROCK_AND_SKY)
    assert m.N == 256 and m.type == "sequential" and not m.broken and not m.missed
    assert near(hue_at(m, .1), 50) and near(hue_at(m, .8), 250), (hue_at(m, .1), hue_at(m, .8))
    assert chroma(lab_of(m))[20:200].min() > .04


def test_grey_photo_gives_a_grey_map():
    noise = np.random.default_rng(1).integers(40, 230, (50, 50)).astype("uint8")
    for photo in (noise, np.full((30, 30, 3), 128, "uint8")):
        m = from_photo(photo)
        assert not m.broken and chroma(lab_of(m)).max() < .01


def test_along_takes_the_order_of_the_photo():
    down, up = from_photo(ROCK_AND_SKY, along="down"), from_photo(ROCK_AND_SKY, along="up")
    assert near(hue_at(down, .1), 250) and near(hue_at(down, .9), 50)
    assert near(hue_at(up, .1), 50) and near(hue_at(up, .9), 250)
    turned = ROCK_AND_SKY.transpose(1, 0, 2)
    assert np.allclose(colormaps._array(from_photo(turned, along="right")), colormaps._array(down), atol=8)


def test_crop_hues_and_lightness():
    assert near(hue_at(from_photo(ROCK_AND_SKY, crop=(0, 0, 1, .5)), .2), 250)
    assert near(hue_at(from_photo(ROCK_AND_SKY, hues="blue"), .2), 250)
    assert near(hue_at(from_photo(ROCK_AND_SKY, hues=(330, 90)), .9), 50)       # through 0
    L = lab_of(from_photo(ROCK_AND_SKY, lightness=(45, 97)))[[0, -1], 0]
    assert np.allclose(L, (.45, .97), atol=.02), L


def test_forms_of_a_photo():
    from PIL import Image
    want = colormaps._array(from_photo(ROCK_AND_SKY))
    alpha = np.dstack([ROCK_AND_SKY, np.zeros(ROCK_AND_SKY.shape[:2], "uint8")])
    with tempfile.TemporaryDirectory() as folder:
        file = Path(folder) / "rock.png"
        Image.fromarray(ROCK_AND_SKY).save(file)
        m = from_photo(str(file))
        assert m.name == "rock" and "rock" in m.source
        for photo in (file, ROCK_AND_SKY / 255, alpha, Image.fromarray(ROCK_AND_SKY)):
            assert np.allclose(colormaps._array(from_photo(photo)), want, atol=1)


def test_count_gives_different_maps():
    maps = from_photo(ROCK_AND_SKY, count=3)
    assert len(maps) == 3 and np.allclose(maps[0].colors, from_photo(ROCK_AND_SKY).colors)
    labs = [lab_of(m) for m in maps]
    assert all(np.linalg.norm(labs[i] - labs[j], axis=1).mean() > .04 for i, j in [(0, 1), (0, 2), (1, 2)])
    assert not any(m.broken for m in maps)
    with warnings.catch_warnings(record=True) as said:
        warnings.simplefilter("always")
        assert len(from_photo(np.full((30, 30, 3), 128, "uint8"), count=3)) == 1
    assert "only 1 of 3" in str(said[0].message)


def test_errors_say_what_to_do():
    for options, words in [({"along": "north"}, "down"), ({"crop": (.5, 0, .2, 1)}, "left, top"), ({"hues": "purple"}, "almost no pixels"),
                           ({"hues": 5}, "degrees"), ({"count": 0}, "1 or more"), ({"lightness": (90, 95)}, "apart")]:
        try:
            from_photo(ROCK_AND_SKY, **options)
        except ValueError as e:
            assert words in str(e), e
        else:
            raise AssertionError(options)
    for photo in (np.zeros((5, 5, 2)), np.full((5, 5, 3), 2.5)):
        try:
            from_photo(photo)
        except ValueError:
            continue
        raise AssertionError(photo.shape)


def test_a_failure_warns_unless_told_not_to():
    check, colormaps._broken = colormaps._broken, lambda *a, **k: ["even rate"]
    try:
        for strict in (True, False):
            with warnings.catch_warnings(record=True) as said:
                warnings.simplefilter("always")
                assert from_photo(ROCK_AND_SKY, strict=strict).broken == ("even rate",)
            assert len(said) == strict
    finally:
        colormaps._broken = check


GARDEN = picture((130, .12, .35, .75), (130, .10, .3, .7), (350, .12, .6, .85), (100, .16, .75, .9), (250, .10, .5, .9), size=100)


def test_palettes_from_a_photo_pass_the_check():
    for use in ("areas", "lines"):
        for page in ("white", "#191919"):
            for colors in ("photo", "wada"):
                p = wada.palette_from_photo(GARDEN, list("ABCDE"), use=use, background=page, colors=colors)
                report = wada.check(p, use=use, background=page)
                assert all(report.values()), (use, page, colors, report)
                assert colors == "photo" or set(p.values()) <= set(wada.colors.values())


def test_shades_of_a_small_accent_count_together():
    """Red flowers in sun and shade: no single shade covers enough, but the red does."""
    field = picture((130, .06, .35, .75), size=200)
    rng = np.random.default_rng(1)
    rows, cols = rng.integers(0, 200, (2, 200))
    field[rows, cols] = lab_to_rgb(np.stack([rng.uniform(.3, .65, 200), np.full(200, .17), np.full(200, .06)], 1)).clip(0, 255)
    for found in (wada.palette_from_photo(field, None), wada.palette_from_photo(field, 4)):
        lab = wada.color.hex_to_lab(found)
        assert any(near(np.degrees(np.arctan2(b, a)), 20) for L, a, b in lab if np.hypot(a, b) > .1), found


def test_a_photo_with_few_colors():
    snow = picture((250, .01, .5, .95))
    with warnings.catch_warnings(record=True) as said:
        warnings.simplefilter("always")
        p = wada.palette_from_photo(snow, 8)
    assert 1 < len(p) < 8 and f"only {len(p)} colors" in str(said[0].message)
    for wrong in (dict(groups=list("ABCDEFGH")), dict(groups=0), dict(groups=["A", "A"]), dict(count=0), dict(use="text"), dict(colors="mine")):
        try:
            wada.palette_from_photo(snow, **wrong)
        except ValueError:
            continue
        raise AssertionError(wrong)


if __name__ == "__main__":
    for name, test in list(globals().items()):
        if name.startswith("test_"):
            test()
            print("ok  ", name)
