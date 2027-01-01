"""How colors feel: warm or cool, heavy or light, active or passive, hard or soft.

The models of Ou, Luo, Woodcock and Wright, "A study of colour emotion and colour preference", Color Research
and Application 29 (2004): Part I (232-240), 31 observers, 14 British and 17 Chinese, rated 20 colors on ten
scales, and four scales were fitted to CIELAB, with the three factors that the ten share; Part II (292-298), 190
pairs, found that a pair feels as the mean of its two colors ("additivity") on every scale but like-dislike; Part
III (381-389) fitted how much a single color is liked. The numbers are on the observers' scale of z scores: 0 is
the middle of the 20 colors, and one unit is about one standard deviation of them. The equations are as published,
but for warm-cool, measured here from grey: the published model plus 0.5. It puts every grey at -0.5, a little cool,
so a dull brown, warmer than grey by its hue, came out cool; a grey has no hue to feel warm or cool by.
CIELAB is for a sRGB screen, white D65 as L* 100.

The mean over a set of more than two colors carries Part II's additivity further than it was tested.
"""
import numpy as np

from .color import from_hex, to_linear
from .library import of_hue

# word: (its opposite, the model). Each model is positive for the word, negative for its opposite.
SCALES = {"warm": "cool", "heavy": "light", "active": "passive", "hard": "soft"}
OPPOSITE = {**SCALES, **{v: k for k, v in SCALES.items()}}
FACTORS = ("activity", "weight", "heat")
_WHITE = np.array([95.047, 100, 108.883])                 # D65
_TO_XYZ = np.array([[41.24564, 35.75761, 18.04375], [21.26729, 71.5152, 7.2175], [1.93339, 11.9192, 95.03041]])


def cielab(hexes):
    """CIE L*, a*, b*, C* and hue angle in degrees of sRGB colors, as columns."""
    xyz = to_linear(np.array([from_hex(h) for h in hexes], float)) @ _TO_XYZ.T / _WHITE
    f = np.where(xyz > (6 / 29) ** 3, np.cbrt(xyz), xyz / (3 * (6 / 29) ** 2) + 4 / 29)
    L, a, b = 116 * f[:, 1] - 16, 500 * (f[:, 0] - f[:, 1]), 200 * (f[:, 1] - f[:, 2])
    return np.stack([L, a, b, np.hypot(a, b), np.degrees(np.arctan2(b, a)) % 360], 1)


def scales(hexes):
    """{"warm", "heavy", "active", "hard": a value for each color}: Part I's four models, and their R²; warm-cool
    from grey, where the model has -0.5."""
    L, a, b, C, h = cielab(hexes).T
    C = np.maximum(C, 1)          # hard-soft jumps at C* 0, where C*^0.02 is 0; 1 is as grey as a screen shows
    return {"warm": .02 * C ** 1.07 * np.cos(np.radians(h - 50)),                   # R² .74, from grey
            "heavy": -2.1 + .05 * (100 - L),                                         # .76
            "active": -1.1 + .03 * np.hypot(C, L - 50),                               # .75
            "hard": 11.1 + .03 * (100 - L) - 11.4 * C ** .02}                         # .73


def factors(hexes):
    """{"activity", "weight", "heat": a value for each color}: the three factors of Part I, fitted to CIELAB; heat,
    the same model as warm-cool, from grey."""
    L, a, b, C, h = cielab(hexes).T
    return {"activity": -2.1 + .06 * np.sqrt((L - 50) ** 2 + (a - 3) ** 2 + ((b - 17) / 1.4) ** 2),     # R² .93
            "weight": -1.8 + .04 * (100 - L) + .45 * np.cos(np.radians(h - 100)),                  # .73
            "heat": .02 * np.maximum(C, 1) ** 1.07 * np.cos(np.radians(h - 50))}                   # .74


def liked(hexes):
    """How much each color is liked, alone (Part III, Eq. 6, R² .70): the farther from a mid-lightness yellow, L* 50,
    a* -8, b* 30, the more. It does not hold for colors together: Part III found that their feel foretells at most
    45% of how much a pair is liked."""
    L, a, b, _, _ = cielab(hexes).T
    return -.65 + .03 * np.sqrt((L - 50) ** 2 + ((a + 8) / 2) ** 2 + ((b - 30) / 1.7) ** 2)


def words(said):
    """The words of a feel, such as "soft", "light and soft" or ["warm", "active"], as a list."""
    out = said.split(" and ") if isinstance(said, str) else list(said)
    out = [w.strip() for w in out]
    if bad := [w for w in out if w not in OPPOSITE]:
        raise ValueError(f"a feel is one or more of {', '.join(OPPOSITE)}, joined by \" and \", not {bad[0]!r}")
    if clash := [w for w in out if OPPOSITE[w] in out]:
        raise ValueError(f"{clash[0]} and {OPPOSITE[clash[0]]} are opposites")
    return out


LEAN = .25          # a color takes part in a feel when it is at least this far toward each of its words


def leans(hexes, said):
    """Which colors lean toward every word of the feel, by LEAN at least: in a warm set every color is warm, as
    a mean alone lets one very warm color carry a cool one. A warm or a cool color also has a hue of that word, as
    colors(hue="warm") reads it: red to yellow, browns too, or green to violet. The model's cosine reaches further, to
    yellow-greens and magentas, which are neither."""
    each, said = scales(hexes), words(said)
    out = np.all([(each[w] if w in SCALES else -each[OPPOSITE[w]]) >= LEAN for w in said], axis=0)
    for w in {"warm", "cool"} & set(said):
        out &= of_hue(hexes, w)
    return out


def toward(hexes, said):
    """For each color, how far it goes toward the feel asked for: the sum of its scales, each with the sign of the
    word, so that a set's mean is how far the set goes."""
    each = scales(hexes)
    return sum(each[w] if w in SCALES else -each[OPPOSITE[w]] for w in words(said))


class Feel(dict):
    """How a set feels: {"warm", "heavy", "active", "hard": the mean of its colors}, each positive for the word
    and negative for its opposite (cool, light, passive, soft). Also:

        .each       {color: {scale: value}}, by name where the colors have names
        .factors    {"activity", "weight", "heat": the mean}, Part I's three factors
        .liked      {color: how much it is liked alone}; Part III found no model for colors together
        .words      the set in words: the side of each scale it is on by at least .25, the strongest first
    """

    def __repr__(self):
        return f"Feel({', '.join(f'{k}={v:+.2f}' for k, v in self.items())}; {' '.join(self.words) or 'neutral'})"


def feel(colors):
    """How a set of colors feels, by the color-emotion models of Ou, Luo, Woodcock and Wright (2004), fitted on what
    31 British and Chinese observers said of 20 colors and 190 pairs:

        warm     0.02 C*^1.07 cos(h - 50°)                  warm or cool, from grey; R² .74
        heavy    -2.1 + 0.05 (100 - L*)                       heavy or light; .76
        active   -1.1 + 0.03 [C*² + (L* - 50)²]^½              active or passive; .75
        hard     11.1 + 0.03 (100 - L*) - 11.4 C*^0.02         hard or soft; .73

    in CIELAB. Each is positive for its word and negative for the opposite; 0 is the middle of their 20 colors and 1
    about one standard deviation. Warm-cool is measured from grey, as a grey has no hue to feel warm or cool by: the
    published model has -0.5 more, which made a dull brown cool. A set feels as the mean of its colors, as they found
    for pairs (Part II).

        wada.feel(["#1f3f8f", "#d93a2f"])          # Feel(warm=+0.65, heavy=+0.94, active=+0.85, hard=+0.54; ...)
        wada.feel(p).each, wada.feel(p).liked

    To ask for a feel: suggest(4, feel="light and soft"), palette(..., feel="warm"). Every color they choose then
    leans that way, by LEAN at least, and a warm or cool one has a warm or cool hue (see leans()); the sets that go
    furthest come first, and no rule is loosened.
    """
    from .sets import read
    names, hexes = read(colors)
    each, fact = scales(hexes), factors(hexes)
    keys = names or hexes
    out = Feel({k: float(v.mean()) for k, v in each.items()})
    out.each = {k: {s: float(v[i]) for s, v in each.items()} for i, k in enumerate(keys)}
    out.factors = {k: float(v.mean()) for k, v in fact.items()}
    out.liked = {k: float(v) for k, v in zip(keys, liked(hexes))}
    out.words = [k if v > 0 else SCALES[k] for k, v in sorted(out.items(), key=lambda kv: -abs(kv[1])) if abs(v) >= .25]
    return out
