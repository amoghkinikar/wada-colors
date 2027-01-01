"""What the functions that choose colors aim for: palette(), suggest(), colormap(), heatmap(), tint() and sweep().

They are free to choose, so they ask for more than a reader needs: a clearer difference, more contrast, and maps that
run evenly over nearly all of the lightness there is. check() and optimize() judge colors that somebody has already
chosen, by the smaller numbers in limits.py. Whatever reaches these aims passes there as well.
"""
import numpy as np

from .color import VISIONS, chroma, distance, look, pairwise, rgb_to_cam, rgb_to_lab, see_as
from .limits import EASED, GREY, SEAM, TEXT_CONTRAST          # these are the same

# Separate colors; see limits.py for what each number is
DISTINCT = .14
DISTINCT_CVD = .10               # each color-vision deficiency, blue-yellow blindness too: a step and a half
MARK = "line"                    # lines are compared by weights of their own: next to a dot of 10 pixels, a line of
                                 # 1.8 pt needs 1.5 times the difference in lightness (Szafir 2018)
FROM_PAGE = None                 # as far from the page as from another color
LINE_CONTRAST = 2                # about 1.4 times what one reader needed, for other eyes, print and projectors
LINE_CONTRAST_DARK = 3
MISSING = .8                     # heatmap(): the color for missing values keeps this share of DISTINCT from the map.
                                 # The full distance forces a strong color on most maps with two hues, which draws the
                                 # eye to the gaps

# Colormaps
UNSEEN = .015                    # lightness may dip by this much
FULL_RANGE = .6                  # from the darkest to the palest color of each side of a map with two; viridis has .73
TRAVEL = 3.5 * DISTINCT          # how far a one-way map goes through color, in look() units, for the reader who sees least of
                                 # it: room for four colors that are clearly apart. Lightness and hue both count, so a map
                                 # may start light if its hue changes. autumn has .39 and shows three, summer .55, viridis 1.02
RATE = 1.6                       # no step is more than this many times the mean, in OKLab and in CAM16-UCS
STEADY, STALL = 1.6, .45         # lightness alone, which carries the fine detail, is never faster or slower than this
UNEVEN = .05                     # the lightness ranges of two sides differ by at most this
ORDER = .02                      # of three places, the outer two look at most this much closer than one of them and
                                 # the middle one
STANDOUT = .05                   # color strength peaks at most this much above its surroundings; good maps: .02 to .05
TRUE = .08                       # a map stays at least this close to the colors it came from
# A one-way map shades as colors do in nature: yellow is at its strongest when pale, blue and purple when dark, so on
# the way from pale to dark the hue moves away from yellow. viridis and magma do; pale blue to dark khaki does not, and
# looks muddy with rings of unrelated colors
YELLOW = 105                     # its hue in OKLab, in degrees
BACK, BACK_RELATED = 30, 45      # degrees the hue may move back toward yellow; more in a map from colors of one family
PAST = 40                        # and go on past the opposite of yellow, into purple; viridis goes about 35
RUSH = 60                        # degrees it may turn within a fifth of the map, or every peak gets a ring of another
                                 # hue, as with orange through pink to blue. viridis, magma and YlGnBu turn 50 to 54,
                                 # turbo 103


def missed(rgb, type, visions=VISIONS, focus=None):
    """The aims that a map made by wada, (n, 3) sRGB, misses. `focus` excuses the peak of strength that it asks for."""
    from . import colormaps as m
    half = len(rgb) // 2
    if type == "isoluminant" or type == "cyclic" and m._flat_ring(rgb):             # for typical vision only, see level.py
        return m._broken(rgb, type) + ["enough steps"] * (travel(rgb, visions[:1]) < TRAVEL)
    if type == "joined":
        sides = [rule for side in (rgb[:half], rgb[half:]) for rule in missed(side, "sequential", visions, focus)]
        return list(dict.fromkeys(sides + [rule for rule, w in m._border(rgb, visions).items() if w[-1] < 1]))
    out = {"no seam": type != "cyclic" or distance(*rgb_to_lab(rgb[[0, -1]])) <= SEAM}
    if type == "cyclic":
        rgb = m._turned(rgb, m._start(rgb_to_lab(rgb)[:, 0]))
    lab, some, few = rgb_to_lab(rgb), rgb_to_lab(m._pick(rgb, 65)), rgb_to_lab(m._pick(rgb, 41))
    middle = None if type == "cyclic" else m._middle(few, UNSEEN)
    if type == "sequential":
        ways, turn = [some[:, 0]], None
    elif type == "cyclic":
        ways, turn = [np.tile(some[:-1, 0], 2)], int(abs(few[:, 0] - few[0, 0]).argmax())
    else:
        ways, turn = [few[:, 0], some[:, 0]], None if middle is None else int(middle * 40 + .5)
        out["middle"] = middle is not None and m._middle(some, UNSEEN) is not None
    least, most = {"sequential": (1, 1), "diverging": (2, 2), "cyclic": (4, 5)}[type]
    out["lightness direction"] = out.pop("middle", True) and all(m._direction(L, least, most, UNSEEN)[1] >= 1 for L in ways)
    out["order"] = all(_in_order(few[a:b + 1]) for a, b in ([(0, 40)] if turn is None else [(0, turn), (turn, 40)]))
    cam = rgb_to_cam(rgb)
    ring, steps = (np.r_[x[:-1], x[:5]] for x in (lab, cam)) if type == "cyclic" else (some, rgb_to_cam(m._pick(rgb, 65)))
    k = 4 if type == "cyclic" else 1
    out["even rate"] = all(_fastest(distance(x[k:], x[:-k])) <= RATE for x in (ring, steps))
    out |= {rule: w[-1] >= 1 for rule, w in m._distinct(m._pick(rgb, 41), type, visions, middle).items()}
    n, c = len(lab), int(abs(lab[:, 0] - lab[0, 0]).argmax())
    sides = [lab] if type == "sequential" else [lab[:c + 1], lab[c:]]
    ranges = [np.ptp(side[:, 0]) for side in sides]
    if type == "sequential":
        out["enough steps"] = travel(rgb, visions) >= TRAVEL
    else:
        out["full range"] = min(ranges) >= FULL_RANGE
    longer = [side for side in sides if len(side) >= 5]
    out["steady lightness"] = all(_fastest(_rates(side[:, 0])) <= STEADY and slowest(side[:, 0]) >= STALL for side in longer)
    out["sides match"] = abs(ranges[0] - ranges[-1]) <= UNEVEN
    out["no color stands out"] = focus is not None or all(_peak(side) <= STANDOUT for side in longer)
    return [rule for rule, ok in out.items() if not ok]


def travel(rgb, visions=VISIONS):
    """How far a map goes through color, in ten steps so that small wiggles do not count, for the vision that sees least."""
    from .colormaps import _pick
    few = _pick(rgb, 11)
    seen = [look(rgb_to_lab(see_as(few, v))) for v in visions]
    return float(min(np.linalg.norm(np.diff(x, axis=0), axis=1).sum() for x in seen))


def alone(side, spare=.003):
    """The aims that one side of a two-sided map, as lab, misses by itself, by more than `spare`: with and without its last
    row, as it depends on the other side to which of the two the middle belongs."""
    both = side, side[:-1]
    out = {"full range": np.ptp(side[:, 0]) >= FULL_RANGE - spare,
           "steady lightness": min(_fastest(_rates(x[:, 0])) for x in both) <= STEADY + spare and max(slowest(x[:, 0]) for x in both) >= STALL - spare,
           "no color stands out": min(map(_peak, both)) <= STANDOUT + spare}
    return [rule for rule, ok in out.items() if not ok]


def natural(rgb, back=BACK):
    """Whether a one-way map shades as colors do in nature; see YELLOW. The hue is followed around the circle,
    where there is enough color to see one, and must not turn too fast."""
    from .colormaps import _rush
    lab = rgb_to_lab(rgb)
    if _rush(lab) > RUSH:
        return False
    if lab[0, 0] < lab[-1, 0]:
        lab = lab[::-1]
    lab = lab[chroma(lab) > .04]
    if len(lab) < 5:
        return True
    h = np.degrees(np.unwrap(np.arctan2(lab[:, 2], lab[:, 1]))) - YELLOW
    far = abs(h - 360 * np.round(h[0] / 360))
    return bool((np.maximum.accumulate(far) - far).max() <= back and far.max() <= 180 + PAST)


def _fastest(steps):
    return steps.max() / steps.mean() if steps.mean() > 0 else np.inf


def _rates(L):
    """How much lightness changes over each sixteenth of a side."""
    k = max(1, len(L) // 16)
    return abs(L[k:] - L[:-k])


def slowest(L):
    """The rate where lightness nearly stops between two faster places, over its mean rate, or over the fastest it gets
    on the slower side of that place, if that is less. So a map that only starts or ends slowly, as many do next to
    black, does not count as stalling."""
    rate = _rates(L)
    if len(rate) < 3 or not rate.mean() > 0:
        return 1.
    around = np.minimum(np.maximum.accumulate(rate), np.maximum.accumulate(rate[::-1])[::-1])
    return float((rate / np.maximum(np.minimum(around, rate.mean()), 1e-9)).min())


def _in_order(lab):
    """Whether colors farther apart on this stretch look farther apart, but for ORDER."""
    if len(lab) < 3:
        return True
    D = pairwise(lab)
    i, j, k = np.ogrid[:len(D), :len(D), :len(D)]
    return np.where((i < j) & (j < k), D[:, None, :] - np.maximum(D[:, :, None], D[None]), 9.).min() >= -ORDER


def _peak(lab, window=.2):
    """How far color strength peaks above its surroundings."""
    c, k = chroma(lab), int(window * len(lab))
    return (c[k:-k] - (c[:-2 * k] + c[2 * k:]) / 2).max()
