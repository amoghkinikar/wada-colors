"""The legend of a cyclic map, as a wheel and as a bar, for maps of one and of two turns. The data are simulated."""
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

HERE = Path(__file__).parent
sys.path.insert(0, str(HERE.parents[1]))
import wada  # noqa: E402

MINE = ["#2d2b4d", "#2450a4", "#3a78e2", "#77a7f9", "#c6d6fd", "#a0a3d0", "#7775ad", "#554d7d", "#432532",
        "#8a3922", "#c85529", "#f18864", "#fdc6bb", "#cf9494", "#a4676c", "#6e4650", "#2d2b4d"]


def spiral(x, y, arms=3.2):
    """The phase in turns, 0 to 2, with a curve on which the two turns meet."""
    r = np.hypot(x, y)
    cut = np.pi + .55 * np.sin(4.2 * r) - .3 * r
    angle = (np.arctan2(y, x) - cut) % (2 * np.pi) + cut
    return (angle / 2 / np.pi + arms * r) % 2


y, x = np.mgrid[-1:1:300j, -1:1:300j]
flow = np.arctan2(np.sin(3 * x) + .4 * y, np.cos(3 * y) - .3)
wave = spiral(x, y) * 2 * np.pi
one = wada.heatmap(flow, period=2 * np.pi)
two = wada.heatmap(wave, period=4 * np.pi, cmap=wada.optimize(MINE))
fig, axes = plt.subplots(2, 3, figsize=(13, 7), layout="constrained")
for row, z, look, name in ((axes[0], flow, one, "One turn (2π)"), (axes[1], wave, two, "Two turns (4π)")):
    for ax, title in zip(row, ("wheel, the default", 'shape="bar"', 'zero="N", clockwise=True')):
        ax.set_title(f"{name}: {title}", fontsize=10)
        ax.set_axis_off()
        im = ax.imshow(z, origin="lower", **look)
        wada.legend(im, label="Phase", **({"shape": "bar"} if "bar" in title else {"zero": "N", "clockwise": True} if "zero" in title else {}))
fig.savefig(HERE / "legend.png", dpi=85)
report = wada.check(fig)
print("the figure passes" if all(report.values()) else report)
