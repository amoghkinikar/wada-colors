"""Two pictures of the guides: a colormap of matplotlib before and after wada.optimize(), on measured data, as most readers
see it and as readers with red-green color blindness do.

    python examples/ocean.py       # ocean_currents.png for the README, ocean_temperature.png for the page on colormaps

The data comes from drifting buoys: see data/README.md for the source and the license.
"""
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.colors import ListedColormap
import wada

HERE = Path(__file__).parent
NAME = "gist_ncar"
NO_DATA = "#8b8984"         # land, and sea where no buoy has been


def values(name, unit):
    z = np.load(HERE / "data" / "drifters.npz")[name]
    return np.where(z == -32768, np.nan, z / unit)


def as_seen(cmap, vision):
    """The colormap as readers with this kind of vision see it."""
    rgb = cmap(np.linspace(0, 1, 256))[:, :3] * 255
    return ListedColormap(np.clip(wada.color.see_as(rgb, vision) / 255, 0, 1))


def draw(z, limits, label, box, ticks, height):
    maps = {f"matplotlib's {NAME}": matplotlib.colormaps[NAME], f'wada.optimize("{NAME}")': wada.optimize(NAME)}
    fig, axes = plt.subplots(2, 2, figsize=(11, height), layout="constrained")
    for row, (vision, view) in zip(axes, [("normal", "typical color vision"), ("deutan", "red-green color blindness")]):
        for ax, (title, cmap) in zip(row, maps.items()):
            image = ax.imshow(z, cmap=as_seen(cmap, vision), vmin=limits[0], vmax=limits[1], origin="lower",
                              extent=(-180, 180, -73, 85), interpolation="bicubic")
            ax.set(xlim=box[:2], ylim=box[2:], xticks=ticks[0], yticks=ticks[1], facecolor=NO_DATA,
                   xlabel="Longitude (°)", ylabel="Latitude (°)", title=f"{title}, {view}")
            bar = fig.colorbar(image, ax=ax, location="bottom", label=label)
            bar.ax.xaxis.set_major_formatter(lambda v, _: str(round(v)))
    return fig


def save(fig, name):
    """figset, a separate library, only sets the spacing and the fonts. Without it, the colors are the same."""
    try:
        import figset
        fig, _ = figset.typeset(fig)
    except ImportError:
        pass
    fig.savefig(HERE / name, dpi=220, facecolor="white", bbox_inches=fig.bbox_inches.padded(.15))


save(draw(values("speed", 10), (0, 80), "Speed of the current (cm/s)", (-180, -76, -12, 16),
          ([-160, -140, -120, -100, -80], [-10, 0, 10]), 6), "ocean_currents.png")
save(draw(values("temperature", 100), (-2, 30), "Sea temperature (°C)", (-180, 180, -62, 78),
          ([-120, -60, 0, 60, 120], [-60, -30, 0, 30, 60]), 7.4), "ocean_temperature.png")
