"""How an earlier version of wada blended picked colors, so that our checks can be tested against its verdicts."""
import numpy as np

from wada.color import distance, hex_to_lab, lab_to_rgb, rgb_to_lab


def _path(labs, pos, t):
    return np.stack([np.interp(t, pos, labs[:, i]) for i in range(3)], -1)


def _place(labs, p0, p1):
    d = np.hypot(*(labs[1:, 1:] - labs[:-1, 1:]).T) + .01
    return p0 + (p1 - p0) * np.r_[0, d.cumsum()] / d.sum()


def ramp(colors, mode="picked", n=256):
    """picked: even visible rate. linear: steady lightness. diverging: also equal sides."""
    labs = hex_to_lab(colors)
    t = np.linspace(0, 1, n)
    L = labs[:, 0]
    if mode == "picked":
        P = np.r_[0, (distance(labs[1:], labs[:-1]) + .004).cumsum()]
        P /= P[-1]
        u = np.linspace(0, 1, 257)
        seen = rgb_to_lab(lab_to_rgb(_path(labs, P, u)))
        cum = np.r_[0, (distance(seen[1:], seen[:-1]) + 1e-5).cumsum()]
        return lab_to_rgb(_path(labs, P, np.interp(t, cum / cum[-1], u)))
    if mode == "linear":
        out = _path(labs, _place(labs, 0, 1), t)
        out[:, 0] = L[0] + (L[-1] - L[0]) * t
    else:
        end = (L[0] + L[-1]) / 2
        c = 1 + int(np.abs(L[1:-1] - end).argmax())
        out = _path(labs, np.r_[_place(labs[:c + 1], 0, .5), _place(labs[c:], .5, 1)[1:]], t)
        out[:, 0] = np.interp(t, [0, .5, 1], [end, L[c], end])
    return lab_to_rgb(out)
