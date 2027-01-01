"""A sequential colormap, or a palette for groups, from the colors of a photo."""
from pathlib import Path

import numpy as np

from . import aims, colormaps, library, limits
from .color import VISIONS, chroma, contrast, distance, from_hex, hex_to_lab, lab_to_rgb, look, rgb_to_lab, see_as, strongest, to_hex
from .roles import clearance, line_contrast

SIZE = 160                       # a photo is reduced to this many pixels along its longer side: enough for its colors
STEPS, HUES = 41, 90             # places on the map and hues, 4 degrees each, among which the path is searched
FASTEST = 3                      # hues the path may move by from one place to the next
TURN = .05                       # what each of these moves costs. A place in the photo's main hue there earns 1
RARE = .5, 0, .3, .7, .9         # how much hues that are rarer in the photo gain, tried in turn: 0 leaves them out, 1 makes all count equally
COLORED = .02                    # OKLab chroma below which a pixel has no hue, and the share of such pixels a colored photo has
DARK, PALE = (.24, .40), (.90, .965)   # where a map starts and ends by default, as the photo does within these
STRONG = .85                     # of the pixels near a place on the path, this quantile gives its color strength
CALMER = (9, 1), (14, 1), (20, .9), (28, .8), (36, .65)     # smoothing and strength, tried in turn until no aim is missed
APART = .08                      # maps to choose from differ by at least this much on average, in look() units
WAYS = "down", "up", "right", "left"


def _pixels(photo, crop, along, size=SIZE):
    """The colors of a photo in OKLab, and where each is `along` it, from 0 to 1."""
    from PIL import Image
    if isinstance(photo, np.ndarray):
        a = photo
        if a.ndim not in (2, 3) or a.ndim == 3 and a.shape[2] not in (3, 4) or 0 in a.shape:
            raise ValueError(f"a photo as an array has the shape (height, width, 3), not {a.shape}")
        a = a[..., :3] if a.ndim == 3 else np.repeat(a[..., None], 3, 2)
        if a.dtype.kind == "f":
            if not (np.isfinite(a).all() and a.min() >= 0 and a.max() <= 1):
                raise ValueError("a photo of decimal numbers has values from 0 to 1. Give whole numbers for 0 to 255")
            a = a * 255
        elif a.min() < 0 or a.max() > 255:
            raise ValueError("a photo of whole numbers has values from 0 to 255")
        photo = Image.fromarray(a.round().astype("uint8"))
    elif not isinstance(photo, Image.Image):
        with Image.open(photo) as file:
            file.draft("RGB", (4 * size, 4 * size))              # a large JPEG is read at a smaller size
            photo = file.convert("RGB")
    photo = photo.convert("RGB")
    if crop is not None:
        if np.shape(crop) != (4,) or not (0 <= crop[0] < crop[2] <= 1 and 0 <= crop[1] < crop[3] <= 1):
            raise ValueError(f"crop is (left, top, right, bottom) as parts of the photo from 0 to 1, not {crop!r}")
        w, h = photo.size
        left, top = int(crop[0] * w), int(crop[1] * h)
        photo = photo.crop((left, top, max(left + 1, round(crop[2] * w)), max(top + 1, round(crop[3] * h))))
    photo.thumbnail((size, size))
    lab = rgb_to_lab(np.asarray(photo, float))
    y, x = (np.linspace(0, 1, n) for n in lab.shape[:2])
    at = np.broadcast_to(x if along in ("left", "right") else y[:, None], lab.shape[:2]).ravel()
    return lab.reshape(-1, 3), 1 - at if along in ("up", "left") else at


def _kept(lab, hues):
    """Which pixels have the hues asked for, in words or as (from, to) in degrees."""
    if isinstance(hues, str):
        return library.of_hue([to_hex(c) for c in lab_to_rgb(lab)], hues)
    if np.shape(hues) != (2,):
        raise ValueError(f'hues is a hue in words, such as "blue or green", or (from, to) in degrees, not {hues!r}')
    a, b = hues
    return (chroma(lab) >= COLORED) & ((np.degrees(np.arctan2(lab[:, 2], lab[:, 1])) - a) % 360 <= (b - a) % 360)


def _hues(at, lab, x, rare):
    """The hue at each place of `x`: the path that stays closest to the photo's main hues there without turning more
    than it has to. It follows one hue, then another: an average of the two would be a grey that the photo does not have."""
    C, hue = chroma(lab), np.degrees(np.arctan2(lab[:, 2], lab[:, 1])) % 360
    near = np.exp(-.5 * ((x[:, None] - at) / .045 / np.ptp(x)) ** 2) * np.where(C >= COLORED, C, 0) ** 1.5
    bins = np.arange(HUES) * 360 / HUES
    seen = near @ np.exp(-.5 * (((hue[:, None] - bins + 180) % 360 - 180) / 9) ** 2)       # places by hues
    seen /= (seen.sum(0) + .02 * seen.sum(0).max()) ** rare
    top = seen.max(1, keepdims=True)
    seen /= top + .1 * top.mean() + 1e-12
    moves = np.arange(-FASTEST, FASTEST + 1)
    best, back = seen[0], []
    for row in seen[1:]:
        come = np.stack([np.roll(best, m) - TURN * abs(m) for m in moves])
        back.append(come.argmax(0))
        best = come.max(0) + row
    path = [int(best.argmax())]
    for k in back[::-1]:
        path.append((path[-1] - moves[k[path[-1]]]) % HUES)
    return np.unwrap(np.radians(np.array(path[::-1]) * 360 / HUES))


def _strengths(at, lab, x, hue):
    """How strong the photo's colors of about the path's hue are at each place; between places where it has none, in between."""
    C, h = chroma(lab), np.arctan2(lab[:, 2], lab[:, 1])
    w = np.exp(-.5 * ((x[:, None] - at) / .05 / np.ptp(x)) ** 2) * (abs((h - hue[:, None] + np.pi) % (2 * np.pi) - np.pi) < .6) * (C >= COLORED)
    total, order = w.sum(1), C.argsort()
    ok = total > .03 * total.max()
    share = np.cumsum(w[ok][:, order], 1) / total[ok, None]
    return np.interp(x, x[ok], C[order][(share < STRONG).sum(1).clip(max=len(C) - 1)])


def _drawn(L, hue, strength, width, share):
    """The path as 256 colors that a screen can show, evenly spaced."""
    t = np.linspace(0, 1, colormaps.N)
    hue, s = (np.interp(t, np.linspace(0, 1, STEPS), v) for v in (hue, strength))
    hue, s = colormaps._smooth(np.c_[hue, s], width).T
    L = L[0] + (L[1] - L[0]) * t
    most = strongest(L, hue)
    k = width // 2
    most = np.array([most[max(0, i - k):i + k + 1].min() for i in range(len(t))])         # clipped colors would leave an edge
    s = colormaps._smooth(np.minimum(s * share, .94 * most)[:, None], k)[:, 0].clip(0)
    return lab_to_rgb(colormaps._even(np.c_[L, s * np.cos(hue), s * np.sin(hue)], "sequential")).round()


def _made(at, lab, x, L, visions, rare=RARE[0]):
    """The map and the aims it misses: the first of CALMER that misses none, else the one that misses the fewest."""
    if (chroma(lab) >= COLORED).mean() < COLORED:                 # a grey photo: grey, with the tint it has, if any
        a, b = lab[:, 1:].mean(0)
        hue, strength = np.full(STEPS, np.arctan2(b, a)), np.full(STEPS, np.hypot(a, b))
    else:
        hue = _hues(at, lab, x, rare)
        strength = _strengths(at, lab, x, hue)
    best = None
    for width, share in CALMER:
        rgb = _drawn(L, hue, strength, width, share)
        missed = aims.missed(rgb, "sequential", visions)
        if best is None or len(missed) < len(best[1]):
            best = rgb, missed
        if not missed:
            break
    return best


def _unlike(rgb, lab):
    """How far the photo's colors are from the closest ones of a map, on average. Strong colors count more, and
    lightness counts half, as the map changes it anyway."""
    some, few = lab[::max(1, len(lab) // 2000)] * [.5, 2, 2], rgb_to_lab(rgb[::8]) * [.5, 2, 2]
    return np.average(distance(some[:, None], few[None]).min(1).clip(max=.25), weights=chroma(some) + 1e-6)


def _choices(at, lab, x, L, visions, turned):
    """Other maps of the same photo, as (colors, aims missed): with one main hue each and, unless a direction is asked
    for, along each direction."""
    C, hue = chroma(lab), np.degrees(np.arctan2(lab[:, 2], lab[:, 1]))
    for middle in range(0, 360, 45):
        part = (abs((hue - middle + 180) % 360 - 180) < 30) & (C >= COLORED)
        if part.mean() >= COLORED:
            yield _made(at[part], lab[part], x, L, visions)
    for at, lab in turned():
        yield _made(at, lab, np.linspace(0, 1, STEPS), L, visions)


def from_photo(photo, *, crop=None, hues=None, along=None, lightness=None, count=None, colorblind=True, strict=True):
    """A sequential colormap from the colors of a photo, dark first.

        cmap = wada.from_photo("beach.jpg")
        cmap = wada.from_photo("beach.jpg", crop=(.5, .4, 1, 1), along="down")      # from deep water at the top to sand
        maps = wada.from_photo("beach.jpg", count=4)                                # different maps to choose from

    photo       a file, a PIL image, or an array of red, green and blue: whole numbers to 255, or decimals to 1
    crop        the part to use, (left, top, right, bottom) from 0 to 1
    hues        use only these: words such as "blue or green", or (from, to) in OKLab degrees; (330, 50) goes through 0
    along       None gives each lightness the main hue that the photo has there. "down", "up", "right" or "left" takes the
                colors in their order across the photo instead: "down" puts the colors at the top at the dark end
    lightness   (darkest, palest) from 0 to 100, as in colormap(). By default as in the photo, but never near black, and
                the pale end is always light
    count       a list of up to this many maps that differ clearly, the one you get without `count` first
    colorblind  False drops the checks for color-blind readers
    strict      False keeps quiet if a map breaks a rule

    The map moves from one main hue of the photo to the next, and does not average them into grey. Lightness rises steadily, so
    a color may be paler or darker than in the photo. A grey photo gives a grey map. `broken` lists the rules of
    check() that the map breaks, `missed` the stricter aims of colormap() that it misses, and `source` names the photo.
    """
    import warnings
    from matplotlib.colors import ListedColormap
    if along not in (None, *WAYS):
        raise ValueError(f"along must be one of {', '.join(WAYS)}, or None for the order of lightness, not {along!r}")
    if count is not None and (not isinstance(count, (int, np.integer)) or count < 1):
        raise ValueError(f"count is how many maps you want, 1 or more, not {count!r}")
    span, visions = colormaps._span("sequential", lightness), VISIONS if colorblind else VISIONS[:1]

    def read(along):
        lab, at = _pixels(photo, crop, along)
        if hues is not None:
            kept = _kept(lab, hues)
            if kept.mean() < .002:
                raise ValueError(f"the photo has almost no pixels with the hues {hues!r}. Leave out hues, or crop to where they are")
            lab, at = lab[kept], at[kept]
        return (at if along else lab[:, 0]), lab

    at, lab = read(along)
    low, high = np.quantile(lab[:, 0], [.03, .98])
    L = span or (float(np.clip(low, *DARK)), float(np.clip(high, *PALE)))
    x = np.linspace(*((0, 1) if along else L), STEPS)
    tried = sorted((_made(at, lab, x, L, visions, rare) for rare in RARE), key=lambda m: (len(m[1]), _unlike(m[0], lab)))
    found = tried[:1]                                            # the one that shows most of the photo's colors
    if count is not None and count > 1:
        seen = lambda rgb: look(rgb_to_lab(rgb))
        others = _choices(at, lab, x, L, visions, lambda: () if along else map(read, WAYS))
        spare = [m for m in [*tried[1:], *others] if not m[1]]
        while spare and len(found) < count:                      # each time the one that differs most from those there are
            far = [min(distance(seen(m[0]), seen(f[0])).mean() for f in found) for m in spare]
            if max(far) < APART:
                break
            found.append(spare.pop(int(np.argmax(far))))
        if len(found) < count and strict:
            warnings.warn(f"found only {len(found)} of {count} clearly different maps in this photo; another crop may have more", stacklevel=2)
    name = getattr(photo, "filename", "") if not isinstance(photo, (str, Path)) else photo
    name, out = Path(name or "photo").stem, []
    for k, (rgb, missed) in enumerate(found):
        cmap = ListedColormap(rgb / 255, name=name + f"_{k + 1}" * (count is not None))
        if colormaps._broken(rgb, "sequential", visions):
            fixed = colormaps.optimize(cmap, "sequential", colorblind=colorblind, strict=False)
            cmap, missed = ListedColormap(fixed.colors, name=cmap.name), aims.missed(colormaps._array(fixed), "sequential", visions)
        cmap.type, cmap.source, cmap.missed = "sequential", f"the photo {name}", tuple(missed)
        cmap.broken = tuple(colormaps._broken(colormaps._array(cmap), "sequential", visions))
        if cmap.broken and strict:
            warnings.warn(f"the map from {name} breaks {', '.join(cmap.broken)}. A wider lightness=, such as (25, 96), or another "
                          "crop may solve it", stacklevel=2)
        out.append(cmap)
    return out if count is not None else out[0]


# Palettes, in three steps: find the colors of the photo, choose some of them, and let optimize() move those apart. The
# numbers were set by eye on 21 photos of landscapes, towns, paintings and statues
FINE = 400                       # small flowers and windows keep their color at this size, and mix with what is around them at SIZE
COMMON, ACCENTS = 20, 10         # how many colors are found because they are common, and how many because their hue is not there yet
NEAR = .045                      # OKLab colors closer than this count as one
LEAST = .0004                    # the share of the photo that a color must cover
BY_HUE = .5, 1.8, 1.8            # to compare hues: lightness counts less
SHADES = .25, 1.8, 1.8           # the light and dark shades of a small red flower count together, as they do for the eye
ACCENT = .055                    # accents closer than this, in these units, are one
REACH = .22                      # a color of the palette stands for those of the photo up to this far away, in units of BY_HUE
EASY = .55, .8                   # chosen colors keep this part of the distance that check() asks for: optimize() does the rest
FARTHEST = .115                  # but not if a color would move farther than this from the photo: rather give fewer colors
DARK_ONES, DIM = 2, .45          # more colors darker than this look heavy
BLACK = .22                      # darker colors are never chosen
TWIN, SHARED = .07, .5           # of two sets to choose from, at most half of the colors are this close to one of the other


def _found(lab):
    """(OKLab colors, share of the photo) of the separate colors of a photo: first the common ones, however dull, each time the
    most common one that is not there yet, then hues that are still missing."""
    from scipy.spatial import cKDTree
    boxes, which, n = np.unique(np.round(lab / .015).astype(int), axis=0, return_inverse=True, return_counts=True)
    x = np.stack([np.bincount(which.ravel(), lab[:, k]) / n for k in range(3)], 1)
    tree, C, left, out = cKDTree(x), chroma(x), n.astype(float), []
    core, around = ([np.array(q) for q in tree.query_ball_point(x, r)] for r in (NEAR / 2, NEAR))
    least = max(4, LEAST * len(lab))

    def typical(q, w):
        return x[q][np.linalg.norm(x[q] - np.average(x[q], axis=0, weights=w), axis=1).argmin()]

    free = np.ones(len(x), bool)
    while len(out) < COMMON:
        mass = np.where(free, [left[q].sum() for q in core], 0)
        k = mass.argmax()
        if mass[k] < least and out:
            break
        out.append(typical(core[k], left[core[k]] + 1e-9))
        left[around[k]] = 0
        free &= np.linalg.norm(x - out[-1], axis=1) >= NEAR
        free[k] = False
    shades = [np.array(q) for q in cKDTree(x * SHADES).query_ball_point(x * SHADES, ACCENT)]
    mass, free = np.array([n[q].sum() for q in shades]), C >= .04
    free &= mass >= 1.5 * least
    while len(out) < COMMON + ACCENTS:
        far = np.linalg.norm((x[:, None] - np.array(out)) * BY_HUE, axis=2).min(1)
        value = np.where(free & (far >= ACCENT), mass ** .25 * np.minimum(far, .3) * np.minimum(C, .2) ** .4, 0)
        k = value.argmax()
        if value[k] <= 0:
            break
        color = typical(shades[k], n[shades[k]] * C[shades[k]] ** 2)
        free[k] = False
        if np.linalg.norm((np.array(out) - color) * BY_HUE, axis=1).min() >= ACCENT:
            out.append(color)
            free[shades[k]] = False
    out = np.array(out)
    return out, np.bincount(cKDTree(out).query(lab)[1], minlength=len(out)) / len(lab)


def _same_hue(lab):
    """How much each two colors look like one hue, from 0 to 1. All greys are one hue."""
    C, hue = chroma(lab), np.degrees(np.arctan2(lab[:, 2], lab[:, 1]))
    colored, turn = np.clip((C - .02) / .03, 0, 1), (hue[:, None] - hue + 180) % 360 - 180
    return colored[:, None] * colored * np.exp(-(turn / 32) ** 2) + (1 - colored[:, None]) * (1 - colored)


def _chosen(lab, share, size, use, page, colorblind, easy, used, dull_too=False):
    """The places of up to `size` of these colors. They show most of the photo and as many of its hues as possible, are not
    dull, and are nearly far enough apart. `used` has a row for each earlier set: 1 for the colors that are like one of it."""
    hexes, L, C = [to_hex(c) for c in lab_to_rgb(lab)], lab[:, 0], chroma(lab)
    fits = clearance(hexes, np.array([from_hex(page)]), colorblind, by=limits) >= easy
    if use != "areas":
        fits &= np.array([contrast(h, page) for h in hexes]) >= 1 + easy * (line_contrast(page, limits) - 1)
    dull = (L < .56) & (lab[:, 2] > .035) & (lab[:, 1] < .07) | (L < .27) | (C < .02) & (L < .45)       # olive, near-black
    keep = np.flatnonzero(fits & (L >= BLACK) & (dull_too | ~dull))
    if not len(keep):
        return []
    lab, L, C, share, used = lab[keep], L[keep], C[keep], share[keep], used[:, keep]
    rgb, apart = np.array([from_hex(hexes[i]) for i in keep]), np.inf
    for v in limits.VISIONS if colorblind else limits.VISIONS[:1]:
        seen = look(rgb_to_lab(see_as(rgb, v)), "line" if use == "lines" else None)
        apart = np.minimum(apart, distance(seen[:, None], seen[None]) / (limits.DISTINCT if v == "normal" else limits.DISTINCT_CVD))
    ok, one_hue = apart >= easy, _same_hue(lab)
    alike = one_hue * (.5 + .5 * np.exp(-((L[:, None] - L) / .22) ** 2))         # a light and a dark blue less than two light ones
    np.fill_diagonal(alike, 0)
    weight = share ** .4 * (.04 + C)
    weight /= (alike @ weight + weight) ** .6
    shown = np.maximum(REACH - distance(lab[:, None] * BY_HUE, lab[None] * BY_HUE), 0) / REACH * weight / weight.sum()
    hue = share ** .15 * np.clip(C - .02, 0, .1)                                 # each hue counts about the same, large or small
    hue = hue / np.maximum(one_hue @ hue, 1e-9)
    hues = one_hue * hue / max(hue.sum(), 1e-9)

    def score(s):
        return (2 * shown[s].max(0).sum() + 1.2 * hues[s].max(0).sum() + 3 * np.minimum(C[s], .17).mean() + .3 * min(np.ptp(L[s]), .55)
                - .45 * alike[np.ix_(s, s)].sum() / len(s) - .1 * max(0, (L[s] < DIM).sum() - DARK_ONES) - 3 * used[:, s].mean(1).max(initial=0))

    def free(s):
        return np.flatnonzero(ok[:, s].all(1)).tolist()

    best, alone = [], [score([i]) for i in range(len(L))]
    for i in np.argsort(alone, kind="stable")[::-1][:12].tolist():
        s = [i]
        while len(s) < size and (more := free(s)):
            s.append(max(more, key=lambda i: score([*s, i])))
        for _ in range(3):                                       # exchange one color at a time while that helps
            before = s
            for k in range(len(s)):
                rest = s[:k] + s[k + 1:]
                s = max([s, *([*rest, i] for i in free(rest))], key=score)
            if s is before:
                break
        best = max(best, s, key=lambda s: (len(s), score(s) if s else 0))
    return [int(keep[i]) for i in _in_order(best, L, C)]


def _a_palette(lab, share, size, colors, use, page, colorblind, used):
    """(places among the found colors, hex codes): as many colors as can be told apart without leaving the photo."""
    from .match import match
    while size:
        most = 0
        for easy in EASY:
            s = max((_chosen(lab, share, size, use, page, colorblind, easy, used, dull) for dull in (False, True)), key=len)
            most = max(most, len(s))
            if len(s) < size:
                continue
            given = {str(i): to_hex(c) for i, c in zip(s, lab_to_rgb(lab[s]))}
            how = dict(use=use, background=page, colorblind=colorblind, strict=False)
            fixed = colormaps.optimize(given, **how)
            if fixed.broken or distance(hex_to_lab(list(fixed.values())), lab[s]).max() > FARTHEST:
                continue
            if colors == "wada":
                fixed = match(dict(fixed), **how)
                if fixed.broken:
                    continue
            return s, list(fixed.values())
        size = min(size - 1, most)
    return [], []


def _in_order(s, L, C):
    """One dark, one strong and one pale color first, so that a part of the palette looks good as well, then the strongest."""
    out = [min(s, key=lambda i: L[i])]
    for by in (C, L):
        rest = [i for i in s if i not in out]
        if rest:
            out.append(max(rest, key=lambda i: by[i]))
    return out + sorted((i for i in s if i not in out), key=lambda i: -C[i])


def palette_from_photo(photo, groups=6, *, crop=None, count=None, colors="photo", use="areas", background="white", colorblind=True):
    """Colors for separate groups from a photo: they show what the photo has, and can be told apart.

        wada.palette_from_photo("beach.jpg")                                     # six hex codes
        p = wada.palette_from_photo("beach.jpg", ["Sand", "Clay", "Silt"])       # p["Sand"]
        sets = wada.palette_from_photo("beach.jpg", 5, count=4)                  # different sets, for wada.show(sets)
        wada.palette_from_photo("beach.jpg", None)                               # every color found, without choosing

    photo       a file, a PIL image, or an array of red, green and blue, as for from_photo()
    groups      how many colors, or the names of the groups. None gives all colors that were found, up to 30, unchanged
    crop        the part to use, (left, top, right, bottom) from 0 to 1
    count       a list of up to this many sets that differ clearly, the best first
    colors      "photo" for the photo's own colors, "wada" for the closest of Wada's
    use         "areas" for fills, "lines" or "points"
    background  the color of the page
    colorblind  False: color-blind readers need not be able to tell the colors apart

    First it finds up to 30 colors: the common ones, however dull, and then small accents with other hues. Of these it chooses
    the ones that show most of the photo and its hues. optimize() then moves them apart where they are too close, so a color
    can differ a little from the photo. A photo with few colors gives fewer than you ask for, with a warning, or an error if
    you gave names. The first colors are usually a dark, a strong and a pale one. For a colormap, see from_photo().
    """
    import warnings
    names = None if groups is None or isinstance(groups, (int, np.integer)) else [groups] if isinstance(groups, str) else list(groups)
    size = groups if names is None else len(names)
    if size is not None and (size < 1 or names is not None and len(set(names)) < size):
        raise ValueError(f"groups is how many colors you want, or a list of different names, not {groups!r}")
    for word, value, allowed in (("colors", colors, ("photo", "wada")), ("use", use, ("areas", "lines", "points"))):
        if value not in allowed:
            raise ValueError(f"{word} is one of {', '.join(map(repr, allowed))}, not {value!r}")
    if count is not None and (not isinstance(count, (int, np.integer)) or count < 1):
        raise ValueError(f"count is how many sets you want, 1 or more, not {count!r}")
    page = library._background(background)
    lab, share = _found(_pixels(photo, crop, None, FINE)[0])
    if size is None:
        return [to_hex(c) for c in lab_to_rgb(lab)]
    found, used = [], np.zeros((0, len(lab)))
    while len(found) < (count or 1):
        s, palette = _a_palette(lab, share, size, colors, use, page, colorblind, used)
        if not s or found and (len(s) < len(found[0]) or used[:, s].mean(1).max() > SHARED):
            break
        found.append(palette)
        used = np.vstack([used, distance(lab[:, None], lab[None, s]).min(1) < TWIN])
    have = len(found[0]) if found else 0
    if have < size:
        message = f"the photo gives only {have} colors that can be told apart, not {size}. Try another crop"
        if names is not None or not have:
            raise ValueError(message + ", or ask for fewer groups")
        warnings.warn(message, stacklevel=2)
    elif count and len(found) < count:
        warnings.warn(f"found only {len(found)} of {count} clearly different sets in this photo; another crop may have more", stacklevel=2)
    if names is not None:
        found = [dict(zip(names, s)) for s in found]
    return found if count is not None else found[0]
