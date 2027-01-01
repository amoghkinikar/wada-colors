"""Color math: conversions, contrast, and how colors look to readers with each color-vision deficiency.

Colors are arrays of shape (..., 3). "lab" means OKLab with lightness on the
CIE L* scale, where black to white is 1. "rgb" is sRGB from 0 to 255.
"""
from functools import lru_cache

import numpy as np


def from_hex(h):
    h = h.lstrip("#")
    if len(h) == 3:
        h = "".join(c * 2 for c in h)
    return np.array([int(h[i:i + 2], 16) for i in (0, 2, 4)], float)


def to_hex(rgb):
    rgb = np.floor(np.clip(rgb, 0, 255) + 0.5).astype(int)
    return "#" + "".join(f"{v:02x}" for v in rgb)


def to_linear(rgb):
    v = np.asarray(rgb, float) / 255
    return np.where(v <= 0.04045, v / 12.92, (np.maximum(v, 0.04045) / 1.055 + 0.055 / 1.055) ** 2.4)


def from_linear(lin):
    v = np.clip(lin, 0, 1)
    return 255 * np.where(v <= 0.0031308, 12.92 * v, 1.055 * v ** (1 / 2.4) - 0.055)


_TO_LMS = np.array([[.4122214708, .5363325363, .0514459929],
                    [.2119034982, .6806995451, .1073969566],
                    [.0883024619, .2817188376, .6299787005]])
_TO_LAB = np.array([[.2104542553, .793617785, -.0040720468],
                    [1.9779984951, -2.428592205, .4505937099],
                    [.0259040371, .7827717662, -.808675766]])
_FROM_LAB = np.array([[1, .3963377774, .2158037573],
                      [1, -.1055613458, -.0638541728],
                      [1, -.0894841775, -1.291485548]])
_FROM_LMS = np.array([[4.0767416621, -3.3077115913, .2309699292],
                      [-1.2684380046, 2.6097574011, -.3413193965],
                      [-.0041960863, -.7034186147, 1.707614701]])


def rgb_to_lab(rgb):
    """OKLab, lightness on the CIE L* scale, of sRGB colors from 0 to 255. A fourth column, alpha,
    is ignored. For colors in any other form, such as matplotlib's 0 to 1, use wada.lightness()
    or wada.check()."""
    rgb = np.asarray(rgb, float)
    if rgb.shape[-1] == 4:
        rgb = rgb[..., :3]
    if rgb.size > 3 and rgb.max() <= 1 and (rgb % 1).any():
        import warnings
        warnings.warn("rgb_to_lab takes red, green and blue from 0 to 255, and these look like 0 to 1, "
                      "as in matplotlib; multiply them by 255", stacklevel=2)
    return _linear_to_lab(to_linear(rgb))


def _linear_to_lab(lin):
    lab = np.cbrt(lin @ _TO_LMS.T) @ _TO_LAB.T
    L = lab[..., 0]
    lab[..., 0] = np.where(L > 6 / 29, 1.16 * L - .16, 24389 / 2700 * L ** 3)
    return lab


def _lab_to_linear(lab):
    lab = np.array(lab, float)
    S = np.maximum(0, lab[..., 0])
    lab[..., 0] = np.where(S > .08, (S + .16) / 1.16, np.cbrt(S * 2700 / 24389))
    return (lab @ _FROM_LAB.T) ** 3 @ _FROM_LMS.T


def lab_to_rgb(lab):
    """Colors the screen cannot show lose chroma, never lightness or hue."""
    lab = np.atleast_2d(np.array(lab, float))
    lab[..., 0] = np.clip(lab[..., 0], 0, 1)

    inside = _lab_to_linear(lab)
    out = ((inside < -.0006) | (inside > 1.0006)).any(-1)
    if out.any():                                        # only the colors that do not fit are searched
        some = lab[out]

        def scaled(scale):
            return _lab_to_linear(some * np.stack([np.ones_like(scale), scale, scale], -1))
        lo, hi = np.zeros(len(some)), np.ones(len(some))
        for _ in range(14):
            mid = (lo + hi) / 2
            c = scaled(mid)
            good = ((c >= -.0006) & (c <= 1.0006)).all(-1)
            lo, hi = np.where(good, mid, lo), np.where(good, hi, mid)
        inside[out] = scaled(lo)
    return from_linear(inside)


# CAM16-UCS (Li et al. 2017) for a screen on a grey surround: how different colors look, used to
# space the steps of colormaps. OKLab draws their paths, as it keeps a hue steady.
_TO_XYZ = np.array([[41.24564, 35.75761, 18.04375], [21.26729, 71.5152, 7.2175], [1.93339, 11.9192, 95.03041]])
_TO_CONES = np.array([[.401288, .650173, -.051461], [-.250268, 1.204414, .045854], [-.002079, .048952, .953127]])


def rgb_to_cam(rgb):
    """CAM16-UCS coordinates of sRGB colors. Black to white is 100."""
    light, behind = 64 / np.pi * .2, 20                     # 64 lux, middle grey around the color
    k = 1 / (5 * light + 1)
    adapt = .2 * k ** 4 * 5 * light + .1 * (1 - k ** 4) ** 2 * (5 * light) ** (1 / 3)
    n = behind / 100
    base, z = .725 * n ** -.2, 1.48 + n ** .5
    white = _TO_CONES @ _TO_XYZ.sum(1)
    degree = np.clip(1 - np.exp((-light - 42) / 92) / 3.6, 0, 1)
    gain = degree * 100 / white + 1 - degree

    def respond(cones):
        y = (adapt * abs(cones) / 100) ** .42
        return np.sign(cones) * 400 * y / (y + 27.13)

    r, g, b = np.moveaxis(respond(to_linear(rgb) @ _TO_XYZ.T @ _TO_CONES.T * gain), -1, 0)
    full = (respond(white * gain) @ [2, 1, .05]) * base
    J = 100 * (np.maximum(2 * r + g + b / 20, 0) * base / full) ** (.69 * z)
    x, y = r - 12 * g / 11 + b / 11, (r + g - 2 * b) / 9
    h = np.arctan2(y, x)
    t = 50000 / 13 * base * .25 * (np.cos(h + 2) + 3.8) * np.hypot(x, y) / (r + g + 1.05 * b + .305)
    strength = t ** .9 * (J / 100) ** .5 * (1.64 - .29 ** n) ** .73 * adapt ** .25
    strength = np.log1p(.0228 * strength) / .0228
    return np.stack([1.7 * J / (1 + .007 * J), strength * np.cos(h), strength * np.sin(h)], -1)


@lru_cache(1)
def _limits():
    """The strongest chroma a screen can show, for 101 lightnesses and 181 hues."""
    L, h = np.meshgrid(np.linspace(0, 1, 101), np.radians(np.arange(0, 361, 2)), indexing="ij")
    low, high = np.zeros_like(L), np.full_like(L, .4)
    for _ in range(14):
        mid = (low + high) / 2
        c = _lab_to_linear(np.stack([L, mid * np.cos(h), mid * np.sin(h)], -1))
        ok = ((c >= -.0006) & (c <= 1.0006)).all(-1)
        low, high = np.where(ok, mid, low), np.where(ok, high, mid)
    return low


def strongest(L, hue):
    """The strongest chroma a screen can show at a lightness and a hue in radians."""
    x, y = np.clip(L, 0, 1) * 100, np.degrees(hue) % 360 / 2
    i, j = np.minimum(x.astype(int), 99), np.minimum(y.astype(int), 179)
    u, v, top = x - i, y - j, _limits()
    return ((1 - u) * (1 - v) * top[i, j] + u * (1 - v) * top[i + 1, j]
            + (1 - u) * v * top[i, j + 1] + u * v * top[i + 1, j + 1])


def hex_to_lab(colors):
    return rgb_to_lab(np.array([from_hex(h) for h in colors]))


# How much lightness and the two color axes count when two colors are compared. OKLab's own color
# axes are too short for this by a factor of two (Ottosson 2021 and 2024, on the COMBVD and
# OSA-UCS data). With it, distances agree with CAM16-UCS, the best of 17 formulas on 28 sets of
# human judgments (Luo et al. 2023), up to 5% instead of 21%. Thin lines are harder to tell apart
# than points, above all by lightness (Szafir 2018; 1.8 pt lines read at 40 cm).
LOOK = {None: (1, 2, 2), "line": (.67, 1.8, 1.8)}


def look(lab, mark=None):
    """Lab colors scaled so that the distance between two says how different they look."""
    return np.asarray(lab) * LOOK[mark]


def distance(a, b):
    return np.linalg.norm(np.asarray(a) - np.asarray(b), axis=-1)


TURN = 2             # what a turn of hue counts in change(), against as large a change in lightness or strength. Of 1 to 6, this gives
                     # the smallest change by CIEDE2000, for known palettes and for all colors of a screen


def change(old, new):
    """How much it changes each color of `old` to put each of `new` in its place, both in lab: (old, new). A distance
    between look() colors in which hue counts more, as a purple that is a little weaker is still purple, and a blue is
    not."""
    old, new = np.asarray(old)[:, None], np.asarray(new)[None]
    turn = (np.arctan2(new[..., 2], new[..., 1]) - np.arctan2(old[..., 2], old[..., 1]) + np.pi) % (2 * np.pi) - np.pi
    return np.hypot(distance(look(old), look(new)), (TURN - 1) * 2 * chroma(old) * abs(turn))


def pairwise(lab):
    return distance(lab[:, None], lab[None])


def chroma(lab):
    return np.hypot(lab[..., 1], lab[..., 2])


# Full severity, on linear RGB. Red-green: Machado, Oliveira & Fernandes (2009).
# Blue-yellow: Brettel, Vienot & Mollon (1997), one matrix per side of a plane through grey.
_CVD = {
    "deutan": [[.367322, .860646, -.227968], [.280085, .672501, .047413], [-.01182, .04294, .968881]],
    "protan": [[.152286, 1.052583, -.204868], [.114503, .786281, .099216], [-.003882, -.048116, 1.051998]],
    "tritan": [[1.01277, .13548, -.14826], [-.01243, .86812, .14431], [.07589, .805, .11911]],
    "tritan2": [[.93678, .18979, -.12657], [.06154, .81526, .1232], [-.37562, 1.12767, .24796]],
}
_CVD = {k: np.array(v) for k, v in _CVD.items()}
VISIONS = ("normal", "deutan", "protan", "tritan")


def see_as(rgb, vision):
    """Simulate how a color looks with a color-vision deficiency, or in "grey"."""
    if vision == "normal":
        return np.asarray(rgb, float)
    if vision == "grey":
        return lab_to_rgb(rgb_to_lab(rgb) * [1, 0, 0])
    return from_linear(_simulated(to_linear(rgb), vision))


def _simulated(lin, vision):
    out = lin @ _CVD[vision].T
    if vision == "tritan":
        other = lin @ [.03901, -.02788, -.01113] < 0
        out = np.where(other[..., None], lin @ _CVD["tritan2"].T, out)
    return out


def labs_seen(rgb, visions):
    """rgb_to_lab(see_as(rgb, v)) for each kind of vision `v`. All at once is faster."""
    lin = to_linear(rgb)
    return [_linear_to_lab(lin if v == "normal" else np.clip(_simulated(lin, v), 0, 1)) for v in visions]


def is_light(hexcode):
    """True for a page on which dark colors stand out, as on white."""
    return bool(rgb_to_lab(from_hex(hexcode))[0] > .5)


def contrast(a, b):
    """WCAG contrast ratio between two hex colors, from 1 to 21."""
    Y = [to_linear(from_hex(h)) @ [.2126, .7152, .0722] for h in (a, b)]
    return float((max(Y) + .05) / (min(Y) + .05))
