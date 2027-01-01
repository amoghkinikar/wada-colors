"""Two cyclic maps for two regions of one figure, such as the phase inside and outside a domain. The same angle has the same
lightness in both, and no color of one can be taken for one of the other. Writes the two maps and a picture that compares them
with two ordinary cyclic maps."""
import sys, warnings
from pathlib import Path
HERE = Path(__file__).resolve().parent; sys.path.insert(0, str(HERE.parents[1])); warnings.simplefilter("ignore")
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt, numpy as np
from matplotlib.colors import ListedColormap
import wada
from wada import colormaps as m
from wada.color import lab_to_rgb, see_as, strongest

ENDS = .2, .86                                                       # OKLab lightness, dark at angle 0 and pale half way round
SIDES = {"tide": ((260, .95), (305, .4)), "ember": ((40, .95), (10, .4))}       # hue in degrees and share of the strongest color, up and down


def loop(up, down, n=256):
    t = np.arange(n) / n; L = ENDS[0] + (ENDS[1] - ENDS[0]) * (1 - abs(2 * t - 1)); legs = []
    for hue, share in (up, down):
        h = np.radians(hue); C = share * strongest(L, np.full(n, h)); legs.append(np.c_[C * np.cos(h), C * np.sin(h)])
    w = np.clip(np.sin(2 * np.pi * t) * 1.6, -1, 1)[:, None] * .5 + .5; ab = m._smooth_ring(legs[0] * w + legs[1] * (1 - w), 8)
    ab *= np.minimum(1, .98 * strongest(L, np.arctan2(ab[:, 1], ab[:, 0])) / np.maximum(np.hypot(*ab.T), 1e-9))[:, None]
    x = np.c_[L, ab]; return lab_to_rgb(m._even(np.vstack([x, x[:1]]), "cyclic")).round()


def scene(n=300):
    y, x = np.mgrid[-1:1:n * 1j, -1.3:1.3:int(n * 1.3) * 1j]; inside = np.hypot(x, y * 1.05) + .09 * np.cos(5 * np.arctan2(y, x)) < .68
    vortices = (np.arctan2(y - .12, x - .25) - np.arctan2(y + .15, x + .3) + 2.2 * x) / 2 / np.pi
    return inside, np.where(inside, vortices, (np.arctan2(y, x) + 3.5 * np.hypot(x, y)) / 2 / np.pi) % 1


if __name__ == "__main__":
    maps = {k: ListedColormap(loop(*v) / 255, name=k) for k, v in SIDES.items()}
    text = ['"""Two cyclic colormaps for two regions of one figure. After importing this file: cmap="tide" and cmap="ember"."""',
            "import matplotlib as mpl", "from matplotlib.colors import ListedColormap", "", "MAPS = {"]
    text += [f'    "{k}": "{"".join("%02x%02x%02x" % tuple(int(round(v * 255)) for v in c[:3]) for c in x.colors)}",' for k, x in maps.items()]
    text += ["}", "for _name, _hex in MAPS.items():",
             "    _m = ListedColormap([\"#\" + _hex[i:i + 6] for i in range(0, len(_hex), 6)], name=_name)",
             "    for _x in (_m, _m.reversed()):", "        if _x.name not in mpl.colormaps:", "            mpl.colormaps.register(_x)", ""]
    (HERE / "pair_colormaps.py").write_text("\n".join(text), encoding="utf-8")
    sys.path.insert(0, str(HERE)); import pair_colormaps
    inside, angle = scene(); views = {"normal": "typical vision", "deutan": "without green cones", "protan": "without red cones", "tritan": "without blue cones"}
    f, ax = plt.subplots(2, 4, figsize=(14, 6.6), layout="constrained")
    for i, (a, b) in enumerate((("twilight", "solstice"), ("tide", "ember"))):
        both = wada.join(a, b); r = wada.check(both); print(a, "+", b, "| fails:", list(both.broken), "| apart", r.worst["sides differ"][-1])
        rgb = both(np.where(inside, angle, 1 + angle) / 2)[..., :3] * 255; bar = both(np.linspace(0, 1, rgb.shape[1]))[None, :, :3].repeat(20, 0) * 255
        bar[:, rgb.shape[1] // 2 - 4:rgb.shape[1] // 2 + 4] = 255; whole = np.concatenate([rgb, np.full((8, *rgb.shape[1:]), 255.), bar])
        for k, (v, title) in enumerate(views.items()):
            ax[i, k].imshow(see_as(whole, v).round().astype(np.uint8)); ax[i, k].axis("off"); ax[i, k].set_title(title if k else f"{a} inside, {b} outside", fontsize=11)
    f.savefig(HERE / "pair.png", dpi=80)
