"""One colormap inside another, to highlight a range of values."""
import numpy as np

from . import aims, colormaps, limits
from .color import distance, lab_to_rgb, rgb_to_lab, see_as, strongest

GAINS = 1, 1.2, 1.45, 1.75, 2.1, 2.5, 3        # a highlight gets this much stronger until it can be seen
TRIED = "orange", "red", "purple", "blue", "teal", "green"      # colors to name in a warning, if one of them stands out


def _path(highlight, u):
    """The colors of a highlight at places `u` from 0 to 1, in OKLab: a map's, or one color everywhere."""
    from .library import _is_map, color, is_one
    from .color import from_hex
    if is_one(highlight) and not _is_map(highlight):
        return np.repeat(rgb_to_lab(from_hex(color(highlight)))[None], len(u), 0)
    lab = rgb_to_lab(colormaps._array(colormaps.as_cmap(highlight), 1025))
    return np.stack([np.interp(u, np.linspace(0, 1, 1025), lab[:, k]) for k in range(3)], 1)


def _put(base, highlight, low, high, blend, steady, gain=1):
    """The colors of a map with the highlight in it, `gain` times as strong as it was if that can be shown."""
    n = len(base)
    t = np.linspace(0, 1, n)
    inside = (t >= low) & (t <= high)
    u = np.clip((t - low) / (high - low), 0, 1)
    new = _path(highlight, u)
    ends = np.flatnonzero(inside)[[0, -1]]
    if (new[-1, 0] - new[0, 0]) * (base[ends[1], 0] - base[ends[0], 0]) < 0:       # it gets paler the same way as the map
        new = _path(highlight, 1 - u)
    if steady:                                                       # as strong as before, for the lightness it now has
        hue, L = np.arctan2(new[:, 2], new[:, 1]), base[:, 0]
        strong = np.minimum(np.hypot(new[:, 1], new[:, 2]) / np.maximum(strongest(new[:, 0], hue), 1e-9) * gain, .95) * strongest(L, hue)
        new = np.c_[L, strong * np.cos(hue), strong * np.sin(hue)]
    share = inside.astype(float)
    if blend and steady:
        edge = blend * (high - low)
        for from_edge, at in ((t - low, low > 0), (high - t, high < 1)):
            if at:
                share = np.minimum(share, np.clip(from_edge / edge, 0, 1))
        share = share * share * (3 - 2 * share)
    return base + (new - base) * share[:, None]


def _seen(old, new, ranges, visions=limits.VISIONS, by=limits):
    """{rule: (place, margin)}: whether the highlight in each range can be told from the map it is in, for each kind of
    color vision. The place is where it is seen least well, in its better half: a map may fade where it begins."""
    t = np.linspace(0, 1, len(old))
    out = {}
    for v in visions:
        need = by.DISTINCT if v == "normal" else by.DISTINCT_CVD
        far = distance(rgb_to_lab(see_as(old, v)), rgb_to_lab(see_as(new, v)))
        for low, high in ranges:
            at = np.flatnonzero((t >= low) & (t <= high))
            k = at[np.argsort(far[at])[len(at) // 2]]
            w = float(t[k]), float(far[k] / need)
            rule = f"highlight stands out, {v}"
            if rule not in out or w[1] < out[rule][1]:
                out[rule] = w
    return out


def insert(base, highlight, low=None, high=None, *, steady=True, blend=.12, colorblind=True, strict=True):
    """Put a colormap, or one color, inside another map, to highlight a range of values.

        look = wada.heatmap(z, cmap="gray", optimize=True)
        ax.imshow(z, **wada.insert(look, "hearth", 3, 5))         # values from 3 to 5 in the colors of hearth
        cmap = wada.insert("gray", "orange", .6, .8)              # a map alone: places on it, from 0 to 1

    base        the map: what heatmap() returned, and `low` and `high` are values of the data; or a colormap or its
                name, and they are places from 0 to 1. You get back the same kind. Quiet maps suit it best,
                such as "gray" or "lightning". For a second highlight, insert into the result
    highlight   a colormap, its name, a list of colors, or one color
    low, high   the range; if one is left out, it goes to that end of the map
    steady      the highlight brings its hues and keeps the lightness of the map, so that paler (or darker) still
                means more, and no false edges appear. False puts the colors in as they are: more detail
                in the range, but edges at both its ends, and lightness no longer follows the values
    blend       how much of the range, at each end, goes over from one map into the other; 0 for a sharp edge
    colorblind  False leaves color-blind readers out of the checks
    strict      False keeps quiet about rules that break

    A steady highlight is made stronger where it would stand out too little. One whose lightness runs the other way
    than the map's is turned round. The map's `broken` lists the rules that fail; check() has the margins. It judges a
    highlight as one: it has to stand out from the map it is in, and no color may be taken for one elsewhere, but it may
    begin abruptly.
    """
    import warnings
    from matplotlib.colors import BoundaryNorm, ListedColormap
    from .recolor import _with_extremes
    look = None
    if isinstance(base, dict):
        look, base = base, base["cmap"]
        norm = look["norm"]
        if isinstance(norm, BoundaryNorm):
            raise ValueError("insert() needs a smooth map, and this one has classes: make the look without bins")
        ends = [float(norm.vmin), float(norm.vmax)]
        given = [ends[i] if x is None else x for i, x in enumerate((low, high))]
        if given[1] <= ends[0] or given[0] >= ends[1]:
            raise ValueError(f"the range {given[0]:g} to {given[1]:g} is outside the map, which goes from {ends[0]:g} to {ends[1]:g}")
        low, high = (float(np.clip(norm(np.clip(x, *ends)), 0, 1)) for x in given)
    else:
        base = colormaps.as_cmap(base)
        low, high = given = 0. if low is None else float(low), 1. if high is None else float(high)
        if not (0 <= low <= 1 and 0 <= high <= 1):
            raise ValueError("low and high are places on the map, from 0 to 1. For values of the data, give what heatmap() "
                             "returned: insert(wada.heatmap(z, cmap=...), highlight, low, high)")
    if high - low < .02:
        raise ValueError("low has to be below high, by at least 2% of the map")
    if not 0 <= blend <= .5:
        raise ValueError(f"blend is a share of the range, from 0 to .5, not {blend}")
    old = colormaps._array(base, 1025)
    lab = rgb_to_lab(old)

    def colored(highlight, steady=True):
        for gain in GAINS if steady else GAINS[:1]:
            new = lab_to_rgb(_put(lab, highlight, low, high, blend, steady, gain)).round()
            if (seen := min(w[-1] for w in _seen(old, new, [(low, high)], aims.VISIONS, aims).values())) >= 1.05:
                break
        return new, seen

    new, _ = colored(highlight, steady)
    out = ListedColormap(new / 255, name=f"{base.name}_highlighted")
    out.base, out.inserted = getattr(base, "base", base), [*getattr(base, "inserted", []), (low, high)]
    if (turns := colormaps.turns_of(out.base)) > 1:
        out.turns = turns
    missing, beyond = base.get_bad(), [getattr(base, f"_rgba_{k}", None) for k in ("under", "over")]
    if missing[3]:
        from .color import to_hex
        from .heatmap import clearance, missing_color
        if clearance([to_hex(missing[:3] * 255)], new)[0] < aims.MISSING:       # the highlight took its color
            missing = missing_color(out)
    out = _with_extremes(out, {"bad": missing} | {k: c for k, c in zip(("under", "over"), beyond) if c is not None})
    report, before = (colormaps.check(m, colorblind=colorblind) for m in (out, base))
    out.broken = [rule for rule, ok in report.items() if not ok]
    asked = () if steady else ("lightness direction",)                      # what steady=False gives up
    fails = [rule for rule in out.broken if before.get(rule, True) and rule not in asked]
    if strict and fails:
        hidden = [rule for rule in fails if rule.startswith("highlight")]
        others = [rule for rule in fails if rule not in hidden]
        where = f"{base.name} from {given[0]:.3g} to {given[1]:.3g}"
        if hidden and not (good := [c for c in TRIED if colored(c)[1] >= 1]):
            pale = lab[(np.linspace(0, 1, len(lab)) >= low) & (np.linspace(0, 1, len(lab)) <= high), 0].mean() > .5
            hint = f"the map is too {'pale' if pale else 'dark'} there for any color to show clearly: a wider range, or steady=False"
        elif hidden:
            hint = f"{good[0]!r} would stand out"
        elif not steady:
            hint = "the highlight's palest or darkest colors are also elsewhere in the map: a highlight of stronger colors, or steady=True"
        else:
            hint = 'a map with fewer hues around it leaves it more room, such as "gray"'
        said = ([f"the highlight stands out too little in {where}" + ("" if "highlight stands out, normal" in hidden else " for color-blind readers")]
                if hidden else [])
        said += [f"with the highlight, {base.name} breaks {', '.join(others)}"] if others else []
        warnings.warn(f"{'; '.join(said)}. {hint[0].upper() if hint[0].isalpha() else hint[0]}{hint[1:]}", stacklevel=2)
    return out if look is None else {**look, "cmap": out}
