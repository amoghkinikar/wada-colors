"""Colors for merged channels: pictures of the same field from a microscope or a telescope, added up on black."""
import warnings
from itertools import combinations

import numpy as np

from . import limits as least
from .color import VISIONS, distance, from_hex, labs_seen, look, to_hex, to_linear

# The colors when nothing is fixed, for {colorblind: ...} and the number of channels. Blue and gold were chosen by eye, among
# pairs that pass every rule: magenta and green, #e140ff and #1ebf00, are further apart (2.4 against 1.9), but look harsh.
# A random search in ever smaller steps found the sets of three. Their sum is exactly white, each is bright enough, and the worst margin is as large as it gets: of _apart() and
# _hidden(), but of _apart() alone for three channels and color-blind readers, as no colors got
# _hidden() above 0.12 there in a search of thousands of sets. Four channels got to 0.17 for typical vision.
FOUND = {(True, 2): ["#2a78ff", "#d58700"], (False, 2): ["#2a78ff", "#d58700"],
         (True, 3): ["#0678a3", "#027b00", "#f70c5c"], (False, 3): ["#2743e5", "#007400", "#d8481a"]}
BRIGHT = 3                       # WCAG contrast with black, as 1.4.11 asks of anything drawn. Pure blue has 2.4
CUT = .175                       # percent of the pixels cut off at each end: 0.35% in all, as in Fiji's Enhance Contrast
SOFT = .02                       # stretch="asinh": the share of the range up to which brightness stays about linear
BLACK = "Background"
RULES = "distinct", "bright enough", "room for the overlap", "every mixture"


def _strengths(n):
    """Every single channel and overlap of n channels, as rows of 0 and 1, and black last."""
    sets = [s for r in range(1, n + 1) for s in combinations(range(n), r)]
    return np.array([[float(k in s) for k in range(n)] for s in sets + [()]])


def _limit(vision):
    return least.DISTINCT if vision == "normal" else least.DISTINCT_CVD


def _contrast(rgb):
    """WCAG contrast with black of colors from 0 to 1."""
    return (to_linear(rgb * 255) @ [.2126, .7152, .0722] + .05) / .05


def _apart(rgb, visions):
    """The margins of many sets of colors (sets, channels, 3), from 0 to 1: (visions, sets, pairs), and the pairs. Each
    compares two of the single channels, overlaps and black, at full and at half strength, whichever are closest."""
    mix = np.clip(np.einsum("sk,mkc->msc", _strengths(rgb.shape[1]), rgb), 0, 1) * 255
    pairs = list(combinations(range(mix.shape[1]), 2))
    i, j = np.array(pairs).T
    out = []
    for full, half in zip(labs_seen(mix, visions), labs_seen(mix / 2, visions)):
        full, half = look(full), look(half)
        out.append(np.min([distance(a[:, i], b[:, j]) for a in (full, half) for b in (full, half)], axis=0))
    return np.array(out) / np.array([_limit(v) for v in visions])[:, None, None], pairs


def _hidden(rgb, visions, steps=9):
    """How well each channel can be seen in any mixture: (visions, channels). The margin between the mixtures without it
    and those with at least half of it, for all strengths of the others."""
    n = len(rgb)
    s = np.stack(np.meshgrid(*[np.linspace(0, 1, steps)] * n, indexing="ij"), -1).reshape(-1, n)
    seen = [look(lab) for lab in labs_seen(np.clip(s @ rgb, 0, 1) * 255, visions)]
    return np.array([[distance(p[s[:, k] == 0][:, None], p[s[:, k] >= .5][None]).min() / _limit(v) for k in range(n)]
                     for p, v in zip(seen, visions)])


def _planned(fixed, n, visions):
    """The colors of n channels, some of them fixed ({place: rgb}): the free ones that keep the worst pair furthest apart."""
    free = [k for k in range(n) if k not in fixed]
    if not free:
        return np.array([fixed[k] for k in range(n)])
    grid = np.linspace(0, 1, 9 if len(free) > 1 else 16)
    one = np.stack(np.meshgrid(grid, grid, grid, indexing="ij"), -1).reshape(-1, 3)
    rest = np.clip(1 - sum(fixed.values()), 0, 1)[None]               # what makes the sum white is often best for the last one
    one = np.r_[one, rest] if len(free) == 1 else one
    one = one[_contrast(one) >= BRIGHT]
    at = np.stack(np.triu_indices(len(one), 1), 1) if len(free) > 1 else np.arange(len(one))[:, None]
    sets = np.empty((len(at), n, 3))
    sets[:, free] = one[at]
    for k, color in fixed.items():
        sets[:, k] = color
    over = np.maximum(sets.sum(1) - 1, 0).max(-1)
    sets = sets[over <= max(over.min(), 0) + 1e-6]                    # the overlap must not get lighter than the screen can show
    worst = np.concatenate([_apart(part, visions)[0].min((0, 2)) for part in np.array_split(sets, len(sets) // 5000 + 1)])
    if n > 2:                                                        # _hidden() fails for any three colors, so it cannot choose
        return sets[worst.argmax()]
    return max(sets[np.argsort(-worst)[:60]], key=lambda rgb: _hidden(rgb, visions).min())


class Channels:
    """What channels() returns.

    image       red, green and blue from 0 to 1, for ax.imshow(); None if only names were given
    colors      {name: hex code}, also for Fiji
    cmaps       {name: colormap from black to the color}, for one channel alone
    limits      {name: (black, full color)}, in the units of the data
    stretch     {name: the share of the range up to which brightness is about linear}, or None for a channel without a stretch
    clipped     {name: (share of pixels below, share above)} those limits
    margins     {(one, other): {kind of vision: margin}} for the single channels, their overlaps and the background; 1 is
                just enough. Blue-yellow blindness, "tritan", is measured but breaks no rule, as in the rest of wada
    hidden      {name: {kind of vision: margin}}: below 1, a mixture with this channel can look like one without it
    broken      the rules that fail, of "distinct", "bright enough", "room for the overlap" and "every mixture", which is not
                asked of three channels for color-blind readers, as no colors keep it
    """
    def __repr__(self):
        return f"Channels({', '.join(f'{k}: {v}' for k, v in self.colors.items())}; broken: {self.broken or 'nothing'})"

    def _values(self, name, at):
        """The values of the data at these strengths, from 0 for black to 1 for full color, as text."""
        (low, high), a, at = self.limits[name], self.stretch[name], np.asarray(at, float)
        at = at if a is None else a * np.sinh(at * np.arcsinh(1 / a))
        return [f"{float(f'{v:.3g}'):.6g}" for v in low + (high - low) * at]

    def legend(self, ax=None, cax=None, *, size=.3, location="right"):
        """Draw the key, beside the plot `ax` or in axes of your own, `cax`. Returns its axes. For two channels it is a
        square with a channel along each side, for three it is overlapping circles, each at full strength."""
        from .legend import _beside
        import matplotlib as mpl
        if cax is None and ax is None:
            import matplotlib.pyplot as plt
            cax = plt.figure(figsize=(2.4, 2.4), layout="constrained").add_subplot()
        if cax is None:
            cax = _beside(ax, ax, size, location)
        ink = ax.yaxis.label.get_color() if ax is not None else mpl.rcParams["axes.labelcolor"]
        names, rgb, t = list(self.colors), self._rgb, np.linspace(0, 1, 361)
        if len(names) == 2:
            x, y = np.meshgrid(t, t)
            cax.imshow(np.clip(np.stack([x, y], -1) @ rgb, 0, 1), origin="lower", extent=(0, 1, 0, 1))
            for k, put in zip(names, (cax.set_xticks, cax.set_yticks)):
                at = [0, 1] if self.stretch[k] is None or k not in self.limits else [0, .5, 1]       # with a stretch, half is not the middle
                put(at, self._values(k, at) if k in self.limits else ["none", "full"], color=ink)
            cax.yaxis.set(ticks_position="right", label_position="right")
            cax.tick_params(length=0)
            cax.get_xticklabels()[0].set_ha("left")
            cax.get_xticklabels()[-1].set_ha("right")
            cax.get_yticklabels()[0].set_va("bottom")
            cax.get_yticklabels()[-1].set_va("top")
            cax.set_xlabel(names[0], color=ink)
            cax.set_ylabel(names[1], color=ink)
            cax.spines[:].set_visible(False)
            return cax
        x, y = np.meshgrid(2 * t - 1, 2 * t - 1)
        turn = np.radians([90, 210, 330])
        inside = [np.clip((.54 - np.hypot(x - .4 * np.cos(a), y + .06 - .4 * np.sin(a))) * 180 + .5, 0, 1) for a in turn]
        cax.imshow(np.clip(np.stack(inside, -1) @ rgb, 0, 1), origin="lower", extent=(-1, 1, -1, 1))
        cax.set_axis_off()
        lower = "\n" if len(names[1] + names[2]) > 14 else ""        # long names go below each other
        for name, x, y, ha, va in ((names[0], 0, 1.04, "center", "bottom"), (names[1], -1, -1.04, "left", "top"),
                                   (lower + names[2], 1, -1.04, "right", "top")):
            cax.text(x, y, name, ha=ha, va=va, color=ink, fontsize=mpl.rcParams["axes.labelsize"])
        return cax


def _cut(name, values, given):
    """The limits of one channel: those given, or percentiles of its finite values."""
    if given is not None:
        low, high = map(float, given)
        if not low < high:
            raise ValueError(f"the limits of {name!r} are (black, full color), the lower one first, not {given!r}")
        return low, high
    known = values[np.isfinite(values)]
    if not known.size:
        raise ValueError(f"{name!r} has no values")
    low, high = np.percentile(known, [CUT, 100 - CUT])
    if low == high:                                                  # nearly all pixels are the same, as with a few bright spots
        low, high = known.min(), known.max()
    return float(low), float(high if high > low else low + 1)


def _stretched(share, a):
    """Strengths from 0 to 1 with the faint ones raised: about linear up to `a`, like a logarithm above it."""
    return share if a is None else np.arcsinh(share / a) / np.arcsinh(1 / a)


def channels(data, colors=None, limits=None, *, stretch=None, colorblind=True, strict=True):
    """Merge two or three channels of a microscope or a telescope, in colors that keep each channel and the overlaps apart.

        mix = wada.channels({"DNA": a, "Actin": b})
        ax.imshow(mix.image)
        mix.legend(ax)                                                      # what alone, and what the overlap look like
        ax2.imshow(a, cmap="gray", clim=mix.limits["DNA"])                  # each channel alone, best in grey
        wada.channels(["DNA", "Actin"]).colors                              # the colors alone, for use in Fiji

    data        {name: 2D array}, all of one shape; or a list of names. Values that are missing (NaN) are drawn black
    colors      colors to keep, for some channels or all: {"DNA": "azure"}, in any form that color() takes. The others
                are chosen to go with them
    limits      the values shown as black and as full color: {"DNA": (100, 4000)}, or one pair for all. Left out, 0.175%
                of the pixels are cut off at each end, as Fiji does; `clipped` says how many were. This also makes the noise of
                an empty channel bright. For pictures that are compared, use the same: channels(..., limits=mix.limits)
    stretch     "asinh" also shows what is faint beside something very bright, such as the arms of a galaxy beside its core, or a
                number from 0 to 1: the share of the range that stays about linear, .02 for "asinh". Less shows fainter
                things, and more noise. One for all, or {"X-rays": .01}. Say in the caption that brightness is stretched
    colorblind  False leaves color-blind readers out, and takes three colors that suit the others better
    strict      False keeps quiet about rules that break

    The pictures are added up as Fiji does, in the red, green and blue of the screen (sRGB). The colors add up to white at most,
    so nothing is cut off and an overlap keeps its hue. Two channels work for every reader. With three, color-blind
    readers can tell the channels and the overlaps apart at equal strength, but not in every mixture: no colors can do
    that, as their eyes compare two signals, not three, and `hidden` has the numbers. For the same reason nobody can read four.
    """
    pictures = {k: np.ma.filled(np.ma.asarray(v, float), np.nan) for k, v in data.items()} if hasattr(data, "items") else {}
    names = [data] if isinstance(data, str) else list(data)
    if any(np.ndim(k) for k in names):
        raise ValueError('the pictures need names: channels({"DNA": a, "Actin": b})')
    if len(set(names)) < len(names) or not names:
        raise ValueError("give each channel a name of its own")
    if len(names) < 2:
        raise ValueError('one channel needs no color, and shows most detail in grey: ax.imshow(a, cmap="gray")')
    if len(names) > 3:
        raise ValueError(f"{len(names)} channels cannot be merged so that the overlaps can be read: eyes compare three signals, "
                         "so with four channels different mixtures look the same. Merge the two or three that matter, and show each channel "
                         'in grey beside them: ax.imshow(a, cmap="gray")')
    shapes = {k: v.shape for k, v in pictures.items()}
    if any(len(s) != 2 for s in shapes.values()) or len(set(shapes.values())) > 1:
        raise ValueError("the channels are 2D arrays of one shape, not " + ", ".join(f"{k}: {s}" for k, s in shapes.items()))
    if limits is not None and not hasattr(limits, "items"):
        limits = dict.fromkeys(names, limits)
    colors, limits = dict(colors or {}), dict(limits or {})
    stretch = dict(stretch) if hasattr(stretch, "items") else dict.fromkeys(names, stretch)
    for given, what in ((colors, "colors"), (limits, "limits"), (stretch, "stretch")):
        if unknown := [k for k in given if k not in names]:
            raise ValueError(f"{what} names {', '.join(map(repr, unknown))}, but the channels are {', '.join(map(repr, names))}")

    stretch = {k: SOFT if stretch.get(k) == "asinh" else stretch.get(k) for k in names}
    if bad := [a for a in stretch.values() if a is not None and (isinstance(a, (str, bool)) or not 0 < a <= 1)]:
        raise ValueError(f'stretch is "asinh" or a number above 0 and up to 1, not {bad[0]!r}')

    from matplotlib.colors import LinearSegmentedColormap
    from .library import color
    visions = least.VISIONS if colorblind else VISIONS[:1]
    fixed = {names.index(k): from_hex(color(c)) / 255 for k, c in colors.items()}
    if fixed:
        hexes = [to_hex(c * 255) for c in _planned(fixed, len(names), visions)]
    else:
        hexes = FOUND[bool(colorblind), len(names)]
    rgb = np.array([from_hex(h) for h in hexes]) / 255

    mix = Channels()
    mix._rgb, mix.colors = rgb, dict(zip(names, hexes))
    mix.cmaps = {k: LinearSegmentedColormap.from_list(str(k), ["black", h]) for k, h in mix.colors.items()}
    mix.limits = {k: _cut(k, v, limits.get(k)) for k, v in pictures.items()} or limits
    mix.clipped, mix.image, mix.stretch = {}, None, stretch
    if pictures:
        image = np.zeros((*pictures[names[0]].shape, 3))
        for (k, v), c in zip(pictures.items(), rgb):
            low, high = mix.limits[k]
            mix.clipped[k] = float((v < low).mean()), float((v > high).mean())
            image += np.nan_to_num(_stretched(np.clip((v - low) / (high - low), 0, 1), stretch[k]))[..., None] * c
        mix.image = np.clip(image, 0, 1)

    said = [" + ".join(str(n) for n, there in zip(names, row) if there) or BLACK for row in _strengths(len(names))]
    margins, pairs = _apart(rgb[None], VISIONS)
    mix.margins = {(said[i], said[j]): {v: round(float(m), 2) for v, m in zip(VISIONS, margins[:, 0, p])}
                   for p, (i, j) in enumerate(pairs)}
    hidden = _hidden(rgb, VISIONS)
    mix.hidden = {k: {v: round(float(m), 2) for v, m in zip(VISIONS, hidden[:, i])} for i, k in enumerate(names)}
    close = [pair for pair, m in mix.margins.items() if min(m[v] for v in visions) < 1]
    dark = [k for k, c in zip(names, _contrast(rgb)) if c < BRIGHT]
    hopeless = colorblind and len(names) > 2                         # no three colors can do it, so the rule would only nag
    lost = [k for k, m in mix.hidden.items() if min(m[v] for v in visions) < 1 and not hopeless]
    fails = dict(zip(RULES, (close, dark, rgb.sum(0).max() > 1.005, lost)))
    mix.broken = [rule for rule, bad in fails.items() if bad]
    if strict and mix.broken:
        warnings.warn(_message(fails, bool(colors)), stacklevel=2)
    return mix


def _message(fails, chosen):
    """What breaks and what to do about it, as one text."""
    text = []
    if pairs := fails["distinct"]:
        text.append("hard to tell apart: " + "; ".join(f"{a} and {b}" for a, b in pairs[:3])
                    + (f"; and {len(pairs) - 3} more pairs" if len(pairs) > 3 else ""))
    if fails["bright enough"]:
        text.append(f"too dark on black: {', '.join(map(str, fails['bright enough']))}")
    if fails["room for the overlap"]:
        text.append("the colors add up to more than white, so bright overlaps are cut off and change their hue")
    if fails["every mixture"] and not fails["distinct"]:
        text.append("some mixtures without " + " or without ".join(map(str, fails["every mixture"])) + " look like mixtures with it")
    fix = "Leave out colors=, or fix fewer of them, to get colors that go together. " if chosen else ""
    return ("merged channels: " + ". Also, ".join(text) + ". " + fix + 'Show each channel in grey beside the merged picture: '
            'ax.imshow(a, cmap="gray", clim=mix.limits[name]). strict=False turns this message off')
