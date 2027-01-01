"""The picture at the top of the README: eight kinds of figures in colors from wada. All data is simulated.

    python examples/gallery.py
"""
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from scipy.ndimage import gaussian_filter, map_coordinates
import wada

N = 420
fig, axes = plt.subplots(2, 4, figsize=(11, 6.4), layout="constrained")
axes = axes.ravel()


def noise(width, seed):
    z = gaussian_filter(np.random.default_rng(seed).normal(size=(N, N)), width, mode="wrap")
    return (z - z.mean()) / z.std()


def stirred(z, far, width):
    i, j = np.mgrid[:N, :N]
    return map_coordinates(z, [i + far * noise(width, 11), j + far * noise(width, 12)], order=1, mode="wrap")


def picture(ax, z, cmap, title, label=None, limits=(None, None)):
    image = ax.imshow(z, cmap=cmap, origin="lower", extent=(0, 10, 0, 10), vmin=limits[0], vmax=limits[1])
    ax.set(title=title, xlabel="x (mm)", ylabel="y (mm)", xticks=[0, 5, 10], yticks=[0, 5, 10])
    fig.colorbar(image, ax=ax, location="bottom", label=label or cmap)


swirls = stirred(stirred(noise(26, 2), 22, 30), 16, 16)
picture(axes[0], swirls, "sunset", "Values")

# Groups: each name stands where its band has the most room
seasons = ["Spring", "Summer", "Autumn", "Winter"]
p = wada.palette({s: 1 for s in seasons}, use="areas", room=0)
t = np.linspace(0, 12, 200)
bands = [1.5 + .6 * np.sin(.8 * t + 1.4 * i) + .25 * np.sin(1.9 * t + i) for i in range(4)]
edges = np.cumsum([0 * t, *bands], 0)
axes[1].stackplot(t, bands, colors=[p[s] for s in seasons], ec="white", lw=1)
for low, high, s in zip(edges, edges[1:], seasons):
    k = max(range(32, 168), key=lambda k: high[k - 28:k + 28].min() - low[k - 28:k + 28].max())
    axes[1].text(t[k], (high[k - 28:k + 28].min() + low[k - 28:k + 28].max()) / 2, s, ha="center", va="center",
                 color=wada.text_color(p[s]), fontsize=8.5)
axes[1].set(title="Groups", xlabel="Year", ylabel="Rainfall (dm)", xlim=(0, 12), ylim=(0, 8), xticks=[0, 4, 8, 12],
            yticks=[0, 2, 4, 6, 8])

y, x = np.mgrid[-1:1:N * 1j, -1:1:N * 1j]
turns = sum(s * np.arctan2(y - v, x - u) for s, u, v in ((1, -.45, .3), (-1, .4, .45), (1, .35, -.4), (-1, -.35, -.45)))
picture(axes[2], np.degrees(np.angle(np.exp(1j * turns))), "anemone", "Angles", "anemone (°)", (-180, 180))

temperatures = np.arange(4, 26, 3)
shade = wada.sweep(temperatures)
for T in temperatures:
    axes[3].plot(t, np.exp(-(t - 6) ** 2 / (.35 * T)) * (26 - T) / 12 + .09 * T, color=shade(T), lw=1.8)
fig.colorbar(shade.bar, ax=axes[3], location="bottom", label="Temperature (K)")
axes[3].set(title="Ordered lines", xlabel="Energy (eV)", ylabel="Signal", xlim=(0, 12), xticks=[0, 4, 8, 12], yticks=[0, 1, 2])

picture(axes[4], noise(20, 21) + .7 * noise(9, 22), "kingfisher", "Above and below zero", limits=(-3.4, 3.4))
folds = stirred(noise(14, 31), 14, 20)
picture(axes[5], np.sign(folds) * abs(folds) ** .6, "jellyfish", "Dark at zero", limits=(-1.8, 1.8))

p, random = wada.palette({k: 1 for k in "ABCDE"}, use="points", room=0), np.random.default_rng(3)
for i, k in enumerate("ABCDE"):
    c, s = np.cos(1.26 * i), np.sin(1.26 * i)
    points = random.normal(size=(120, 2)) * (.7, .35) @ np.array([[c, -s], [s, c]]) + (2.2 * c, 2.2 * s)
    axes[6].scatter(*points.T, s=9, color=p[k], lw=0)
    axes[6].text(4.5 * c, 4.4 * s, k, ha="center", va="center")
axes[6].set(title="Points", xlabel="Component 1", ylabel="Component 2", xlim=(-5, 5), ylim=(-5, 5), xticks=[-4, 0, 4],
            yticks=[-4, 0, 4])

picture(axes[7], swirls[::-1], "pearl", "Without a dark end")

report = wada.check(fig)
assert all(report.values()), report
try:                                # figset, a separate library, only sets the spacing and the fonts
    import figset
    fig, _ = figset.typeset(fig)
except ImportError:
    pass
fig.savefig(Path(__file__).with_suffix(".png"), dpi=220, facecolor="white", bbox_inches=fig.bbox_inches.padded(.15))
