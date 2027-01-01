"""The figures of the guides to heatmaps and colormaps, wada/docs/heatmaps.md and colormaps.md. All data is simulated.

    python examples/heatmaps.py               # all of them
    python examples/heatmaps.py heatmaps_sweep
"""
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.patheffects as effects
import matplotlib.pyplot as plt
import numpy as np
from scipy.ndimage import gaussian_filter
import wada
from named_maps import save

SIDE = np.linspace(-3, 3, 240)
X, Y = np.meshgrid(SIDE, SIDE)
BOX = dict(extent=(-3, 3, -3, 3), origin="lower")


def hills(*parts):
    """Gauss curves, each as (x, y, height, width)."""
    return sum(h * np.exp(-((X - a) ** 2 + (Y - b) ** 2) / w ** 2) for a, b, h, w in parts)


def rough(seed, width):
    z = gaussian_filter(np.random.default_rng(seed).normal(size=X.shape), width, mode="wrap")
    return (z - z.min()) / np.ptp(z)


def place(ax, title):
    ax.set(title=title, xlabel="x (km)", ylabel="y (km)", xticks=[-3, 0, 3], yticks=[-3, 0, 3])


def kinds():
    fig, axes = plt.subplots(2, 3, figsize=(14.5, 11.6), layout="constrained")
    amount = hills((-1, .6, 8, 1.3), (1.4, -1, 5, 1.1)) + .6 * rough(1, 6)
    change = hills((-1.1, .8, 3, 1.2), (1.2, -.9, -3, 1.2))
    phase = np.arctan2(Y - .4, X + .8) - np.arctan2(Y + .6, X - 1)
    height = 900 * rough(3, 22) - 380
    rain = 60 * rough(5, 16) ** 3
    counts = 10 ** (4 * rough(8, 18))
    for ax, z, look, title, label in (
            (axes[0, 0], amount, wada.heatmap(amount, "blue", focus=(2.8, 3.3)), "One range: focus=(2.8, 3.3)", "Amount (g)"),
            (axes[0, 1], change, wada.heatmap(change, center=0), "Around a reference: center=0", "Change (K)"),
            (axes[0, 2], phase, wada.heatmap(phase, period=2 * np.pi), "A cycle: period=2 * np.pi", "Phase (rad)"),
            (axes[1, 0], height, wada.heatmap(height, border=0), "A real border: border=0", "Height (m)"),
            (axes[1, 1], rain, wada.heatmap(rain, cmap=wada.colormap("sequential", "blue").reversed(), bins=[0, 1, 2, 5, 10, 20], extend="max"), "Classes: bins=[...]", "Rain (mm)"),
            (axes[1, 2], counts, wada.heatmap(counts, log=True), "Decades: log=True", "Counts")):
        fig.colorbar(ax.imshow(z, **BOX, **look), ax=ax, location="bottom", label=label)
        place(ax, title)
    return fig


def marks():
    fig, axes = plt.subplots(1, 3, figsize=(14.5, 5.4), layout="constrained")
    z = hills((-1.2, .6, 8, 1.5), (1.5, -1, 6, 1.3)) + 1.5 * rough(2, 8)
    look = wada.heatmap(z, cmap="azurite")
    same = plt.get_cmap("azurite")(.45)
    t = np.linspace(-2.6, 2.6, 200)
    path = t, .9 * np.sin(1.3 * t)
    clear = wada.palette({"Track": 1}, avoid=look["cmap"], use="lines", room=0, seed=1)["Track"]
    outline = [effects.withStroke(linewidth=3.5, foreground="white")]
    for ax, title, color, extra in ((axes[0], "A color of the map", same, {}), (axes[1], "A color from avoid=", clear, {}),
                                    (axes[2], "Any color with an outline", same, {"path_effects": outline})):
        ax.imshow(z, **BOX, **look)
        ax.plot(*path, color=color, lw=3.5, **extra)
        place(ax, title)
        ax.set(xlim=(-3, 3), ylim=(-3, 3))
    return fig


def sweep():
    fig, axes = plt.subplots(1, 3, figsize=(15.5, 5.6), layout="constrained")
    x, warm = np.linspace(0, 10, 300), [10, 30, 50, 70, 90]
    curve = lambda T: np.exp(-((x - 3 - T / 30) / (1 + T / 60)) ** 2) * (1 - T / 220)
    shade = wada.sweep(warm, "Scarlet")
    for ax, color, title in ((axes[0], lambda T: plt.get_cmap("viridis")((T - 10) / 80), "Colors taken from viridis"),
                             (axes[1], shade, "Colors from sweep()")):
        for T in warm:
            ax.plot(x, curve(T), color=color(T), lw=3)
        ax.set(title=title, xlabel="Energy (meV)", ylabel="Signal", xlim=(0, 10), ylim=(0, 1.1), xticks=[0, 5, 10], yticks=[0, .5, 1])
    fig.colorbar(shade.bar, ax=axes[1], label="Temperature (K)", location="bottom")
    fields = [-2, -1, 0, 1, 2]
    signed = wada.sweep(fields, center=0)
    for b in fields:
        axes[2].plot(x, .5 + .18 * b * np.sin(x / 1.6) * np.exp(-x / 9) + .04 * b, color=signed(b), lw=3)
    axes[2].set(title="Signed values: center=0", xlabel="Time (ps)", ylabel="Signal", xlim=(0, 10), ylim=(0, 1), xticks=[0, 5, 10], yticks=[0, .5, 1])
    fig.colorbar(signed.bar, ax=axes[2], label="Field (T)", location="bottom")
    return fig


def hue_only():
    """Relief as shading and temperature as color: lightness is free for the shading only if the map leaves it alone."""
    fig, axes = plt.subplots(1, 3, figsize=(14.5, 6.2), layout="constrained")
    height = 4 * rough(4, 20) + .7 * rough(9, 7)
    down, right = np.gradient(height, SIDE, SIDE)
    light = np.clip(.62 - .16 * right + .16 * down, 0, 1)
    warmth = np.clip(.5 + .16 * X + .13 * np.sin(1.4 * Y), 0, 1)
    axes[0].imshow(light, cmap="gray", vmin=0, vmax=1, **BOX)
    place(axes[0], "The relief alone")
    for ax, name in zip(axes[1:], ("lagoon", "azurite")):
        ax.imshow(plt.get_cmap(name)(warmth)[..., :3] * np.clip(.3 + .85 * light, 0, 1)[..., None], **BOX)
        place(ax, f"Temperature on it, in {name}")
        fig.colorbar(plt.cm.ScalarMappable(plt.Normalize(0, 20), name), ax=ax, location="bottom", label="Temperature (°C)")
    return fig


FIGURES = {"heatmaps_kinds": kinds, "heatmaps_marks": marks, "heatmaps_sweep": sweep, "colormaps_hue_only": hue_only}
if __name__ == "__main__":
    for name in sys.argv[1:] or FIGURES:
        save(FIGURES[name](), name)
