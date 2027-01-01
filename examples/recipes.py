"""The overview at the top of the recipes, wada/docs/recipes.md: eight of them, drawn with their own code. The data is simulated.

    python examples/recipes.py
"""
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from scipy.ndimage import gaussian_filter
import wada
from named_maps import save

RNG = np.random.default_rng(7)
BOX = dict(extent=(0, 10, 0, 10), origin="lower")


def smooth(width, n=160):
    z = gaussian_filter(RNG.normal(size=(n, n)), width, mode="wrap")
    return (z - z.min()) / np.ptp(z)


def stress(ax):
    p = wada.palette({"Focus": 1, "Others": "quiet"}, colors={"Focus": "blue"}, use="lines", room=0)
    x = np.linspace(0, 10, 200)
    for k in range(9):
        focus = k == 5
        ax.plot(x, 1 + .9 * k + .6 * np.sin(x * (.6 + .07 * k) + 2 * k), color=p["Focus" if focus else "Others"], lw=4 if focus else 2, zorder=3 if focus else 1)
    ax.set(title="One group to stress", xlabel="Time (s)", ylabel="Signal", xlim=(0, 10), ylim=(0, 10), xticks=[0, 5, 10], yticks=[0, 5, 10])


def factors(ax):
    alloys = {a: ("shades", [f"{a}, annealed", f"{a}, as cast"]) for a in ("A", "B", "C")}
    p = wada.palette(alloys, use="areas", room=0)
    for k, a in enumerate(alloys):
        for side, state, y in ((-.2, "annealed", 8 - k), (.2, "as cast", 5 - .8 * k)):
            ax.bar(k + side, y, width=.38, color=p[f"{a}, {state}"])
    ax.set(title="Two factors", ylabel="Hardness (GPa)", ylim=(0, 10), yticks=[0, 5, 10])
    ax.set_xticks(range(3), ["Alloy A", "Alloy B", "Alloy C"])


def volcano(ax):
    p = wada.palette({"Up": 1, "Down": 1, "Not significant": "quiet"}, colors={"Up": "red", "Down": "blue"}, use="points", room=0)
    x = RNG.normal(0, 1.4, 1500)
    y = np.abs(x) * RNG.gamma(2.2, .7, 1500) + RNG.exponential(.35, 1500)
    group = np.where(y < 2.5, "Not significant", np.where(x > 1, "Up", np.where(x < -1, "Down", "Not significant")))
    for name in ("Not significant", "Up", "Down"):
        ax.scatter(x[group == name], y[group == name], color=p[name], s=12, linewidths=0)
    ax.set(title="Volcano plot", xlabel="Change (log2)", ylabel="−log10 p", xlim=(-5, 5), ylim=(0, 14), xticks=[-5, 0, 5], yticks=[0, 7, 14])


def districts(ax):
    given = {"Party A": "#d93a2f", "Party B": "#1f3f8f", "Party C": "#f2c200"}
    won = wada.optimize(given, use="areas")
    p = wada.palette({**won, "Not known": "quiet"}, use="areas", room=0)
    leading = wada.tint(won, among=p)
    names = list(given)
    for i in range(8):
        for j in range(8):
            name = names[int(np.argmin([(i - 1) ** 2 + (j - 6) ** 2, (i - 6) ** 2 + (j - 5) ** 2, (i - 4) ** 2 + j ** 2 + 3]))]
            draw = RNG.random()
            ax.add_patch(plt.Rectangle((i, j), 1, 1, facecolor=p["Not known"] if draw < .1 else leading[name] if draw < .45 else p[name], edgecolor="white", lw=1))
    ax.set(title="Election map", xlabel="x (km)", ylabel="y (km)", xlim=(0, 8), ylim=(0, 8), xticks=[0, 4, 8], yticks=[0, 4, 8], aspect="equal")


def numbers(ax):
    z = np.exp(-np.abs(np.subtract.outer(range(5), range(5))) / 1.8)
    look = wada.heatmap(z)
    ax.imshow(z, **look)
    for (row, column), value in np.ndenumerate(z):
        fill = look["cmap"](look["norm"](value))
        ax.text(column, row, f"{value:.1f}", ha="center", va="center", color=wada.text_color(fill), fontsize=12)
    ax.set(title="Numbers on cells", xlabel="Sensor", ylabel="Sensor", xticks=range(5), yticks=range(5))
    ax.set_xticklabels(range(1, 6))
    ax.set_yticklabels(range(1, 6))


def change(ax):
    z = 14 * smooth(14) - 7
    z[(np.hypot(*np.mgrid[-120:40, -125:35]) < 18)] = np.nan
    look = wada.heatmap(z, "brown", "teal", center=0, bins=[-5, -1, 1, 5], extend="both", missing="#c8c8c8")
    ax.figure.colorbar(ax.imshow(z, **BOX, **look), ax=ax, location="bottom", label="Change (mm)")
    ax.set(title="Change around zero")


def rainfall(ax):
    rain = 80 * smooth(9) ** 3.2
    look = wada.heatmap(rain, cmap=wada.colormap("sequential", "blue").reversed(), bins=[.1, 1, 5, 20, 50], extend="both")
    ax.figure.colorbar(ax.imshow(rain, **BOX, **look), ax=ax, location="bottom", label="Rain (mm)")
    ax.set(title="Rainfall in classes")


def highlight(ax):
    z = smooth(12)
    look = wada.insert(wada.heatmap(z, cmap="gray"), "orange", .5, .62)
    ax.figure.colorbar(ax.imshow(z, **BOX, **look), ax=ax, location="bottom", label="Density (g/cm³)")
    ax.set(title="A range to highlight")


def draw():
    fig, axes = plt.subplots(2, 4, figsize=(19, 10.6), layout="constrained")
    for ax, panel in zip(axes.flat, (stress, factors, volcano, districts, numbers, change, rainfall, highlight)):
        panel(ax)
    for ax in axes[1, 1:]:
        ax.set(xlabel="x (km)", ylabel="y (km)", xticks=[0, 5, 10], yticks=[0, 5, 10])
    return fig


if __name__ == "__main__":
    save(draw(), "recipes")
