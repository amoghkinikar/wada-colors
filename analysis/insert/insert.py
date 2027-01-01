"""One map inside another, to highlight a range of values, and as readers without green cones see it. The data are simulated."""
import sys
import warnings
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.colors import ListedColormap

HERE = Path(__file__).parent
sys.path.insert(0, str(HERE.parents[1]))
import wada  # noqa: E402
from wada.color import see_as  # noqa: E402

y, x = np.mgrid[-3:3:260j, -3:3:260j]
r = np.random.default_rng(3)
z = sum(a * np.exp(-((x - p)**2 + (y - q)**2) / s)
        for a, p, q, s in zip(r.uniform(.4, 1, 9), *r.uniform(-2.6, 2.6, (2, 9)), r.uniform(.5, 2.5, 9)))
z = 10 * (z - z.min()) / np.ptp(z)
grey = wada.heatmap(z, cmap="gray", optimize=True, ignore=0)
cases = {"the map alone": grey, 'insert(look, "orange", 5, 7)': wada.insert(grey, "orange", 5, 7),
         'insert(look, "hearth", 4.5, 7.5)': wada.insert(grey, "hearth", 4.5, 7.5),
         "the same, steady=False": wada.insert(grey, "hearth", 4.5, 7.5, steady=False, strict=False),
         'viridis with "hearth", 4 to 6': wada.insert(wada.heatmap(z, cmap="viridis", ignore=0), "hearth", 4, 6)}
fig, axes = plt.subplots(2, 5, figsize=(16, 6.6), layout="constrained")
for (title, look), (ax, blind) in zip(cases.items(), axes.T):
    colors = look["cmap"](np.linspace(0, 1, 1025))[:, :3]
    seen = ListedColormap(np.clip(see_as(colors * 255, "deutan") / 255, 0, 1))
    for a, cmap, said in ((ax, look["cmap"], title), (blind, seen, "without green cones")):
        a.set_title(said, fontsize=10)
        a.set_axis_off()
        fig.colorbar(a.imshow(z, cmap=cmap, norm=look["norm"]), ax=a, location="bottom", fraction=.06, pad=.02)
    print(f"{title}: {getattr(look['cmap'], 'broken', []) or 'passes'}")
fig.savefig(HERE / "insert.png", dpi=75)
