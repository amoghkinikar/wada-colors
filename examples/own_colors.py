"""The figures of the guide to colors that you already have, wada/docs/own-colors.md. All data is simulated.

    python examples/own_colors.py             # all of them
    python examples/own_colors.py own_colors_tint
"""
import sys
import warnings

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.colors import to_hex, to_rgb
import wada
from wada.color import see_as
from named_maps import HERE, save

PARTIES = {"Labour": "#d93a2f", "National": "#1f3f8f", "Lib Dems": "#f2c200", "Greens": "#2e9d4f"}


def seen(color):
    """A color as readers with green blindness see it."""
    return to_hex(np.clip(see_as(np.array([to_rgb(color)]) * 255, "deutan")[0] / 255, 0, 1))


def repair():
    fig, axes = plt.subplots(2, 3, figsize=(14, 8.4), layout="constrained")
    x = np.linspace(0, 10, 200)
    curves = {"National": 7.6 + .9 * np.sin(x / 1.7), "Labour": 4.6 + 1.1 * np.sin(x * .9), "Greens": 3.9 - 1.1 * np.sin(x * .9 + .5),
              "Lib Dems": 1.2 + .5 * np.sin(x * .8 + 1)}
    for column, (title, colors) in enumerate({"Your colors": PARTIES, "After optimize()": wada.optimize(PARTIES, use="lines"),
                                              "After match()": wada.match(PARTIES, use="lines")}.items()):
        for ax, look, name in ((axes[0, column], str, title), (axes[1, column], seen, "The same with color blindness")):
            for party, y in curves.items():
                ax.plot(x, y, color=look(colors[party]), lw=4)
            ax.set(title=name, xlabel="Time (s)", ylabel="Signal", xlim=(0, 10), ylim=(0, 10), xticks=[0, 5, 10], yticks=[0, 5, 10])
    return fig


def old_figure():
    """A figure as many are made: jet, matplotlib's red and green, and numbers in black on dark bars."""
    fig, axes = plt.subplots(1, 3, figsize=(15, 4.9), layout="constrained")
    x, y = np.meshgrid(np.linspace(-3, 3, 200), np.linspace(-3, 3, 200))
    z = 3 * np.exp(-((x + 1) ** 2 + (y - .6) ** 2) / 1.6) + 2 * np.exp(-((x - 1.3) ** 2 + (y + .9) ** 2) / 1.2)
    image = axes[0].imshow(z, cmap="jet", vmin=0, vmax=3, extent=(-3, 3, -3, 3), origin="lower")
    fig.colorbar(image, ax=axes[0], location="bottom", label="Intensity")
    axes[0].set(xlabel="x (mm)", ylabel="y (mm)", xticks=[-3, 0, 3], yticks=[-3, 0, 3], title="Map")
    t = np.linspace(0, 10, 200)
    for k, (name, color) in enumerate({"Sample A": "tab:green", "Sample B": "tab:red", "Sample C": "tab:brown"}.items()):
        axes[1].plot(t, (k + 1) / 4 + .1 * np.sin(t + 2 * k), color=color, lw=3, label=name)
        axes[2].bar(k, 9 - 2 * k, color=color, label=name)
        axes[2].text(k, 4.5 - k, f"{9 - 2 * k}", color="black", ha="center", va="center", fontsize=14)
    axes[1].set(xlabel="Time (s)", ylabel="Signal", xlim=(0, 10), ylim=(0, 1), xticks=[0, 5, 10], yticks=[0, .5, 1], title="Lines")
    axes[2].set(ylabel="Yield (%)", ylim=(0, 10), yticks=[0, 5, 10], title="Bars")
    axes[2].set_xticks(range(3), ["A", "B", "C"])
    return fig


def after():
    fig = old_figure()
    print(wada.optimize(fig).changes)
    return fig


def tint():
    fig, axes = plt.subplots(1, 3, figsize=(15, 4.8), layout="constrained")
    x = np.linspace(0, 10, 200)
    line = "#1f3f8f"
    band50, band95 = wada.tint(line, levels=2)
    y = 2 + np.sin(x / 1.8)
    axes[0].fill_between(x, y - .9, y + .9, color=band95, lw=0)
    axes[0].fill_between(x, y - .4, y + .4, color=band50, lw=0)
    axes[0].plot(x, y, color=line, lw=3)
    axes[0].set(title="Two bands with levels=2", xlabel="Time (s)", ylabel="Signal", xlim=(0, 10), ylim=(0, 4), xticks=[0, 5, 10], yticks=[0, 2, 4])
    ours = {name: PARTIES[name] for name in ("Labour", "National", "Lib Dems")}
    pale = wada.tint(ours)
    for k, name in enumerate(ours):
        axes[1].bar(k, 5 - k, color=ours[name], width=.75)
        axes[1].bar(k, 3 - k / 2, bottom=5 - k, color=pale[name], width=.75)
        axes[2].bar(k, 9 - 1.6 * k, color=ours[name], width=.75)
        axes[2].text(k, (9 - 1.6 * k) / 2, f"{9 - 1.6 * k:.1f}", color=wada.text_color(ours[name]), ha="center", va="center", fontsize=14)
    axes[1].set(title="Two states of each color", ylabel="Hours", ylim=(0, 10), yticks=[0, 5, 10])
    axes[2].set(title="Numbers in text_color()", ylabel="Yield (%)", ylim=(0, 10), yticks=[0, 5, 10])
    for ax in axes[1:]:
        ax.set_xticks(range(3), ["A", "B", "C"])
    return fig


def preview():
    fig, ax = plt.subplots(figsize=(4.6, 3.6), layout="constrained")
    t = np.linspace(0, 10, 200)
    for k, (name, color) in enumerate({"Sample A": "tab:green", "Sample B": "tab:red", "Sample C": "tab:blue"}.items()):
        ax.plot(t, (k + 1) / 4 + .1 * np.sin(t + 2 * k), color=color, lw=3, label=name)
    ax.set(xlabel="Time (s)", ylabel="Signal", xlim=(0, 10), ylim=(0, 1), xticks=[0, 5, 10], yticks=[0, .5, 1])
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        shown = wada.preview(fig, views=("normal", "deutan", "grey"))
    shown.savefig(HERE / "own_colors_preview.webp", dpi=115, facecolor="white", pil_kwargs={"quality": 90})


FIGURES = {"own_colors_repair": repair, "own_colors_before": old_figure, "own_colors_after": after, "own_colors_tint": tint}
if __name__ == "__main__":
    for name in sys.argv[1:] or [*FIGURES, "own_colors_preview"]:
        preview() if name == "own_colors_preview" else save(FIGURES[name](), name)
