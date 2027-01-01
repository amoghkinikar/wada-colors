"""The pictures of the page wada/docs/gallery.md: every named map on the same picture, some of them on others, their
lightness, colors beyond the limits of a heatmap, joined maps and maps from photos.

    python examples/named_maps.py              # all of them
    python examples/named_maps.py photos_1     # only this one

data/README.md says where the pictures come from.
"""
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.cbook as cbook
import matplotlib.pyplot as plt
import numpy as np
import wada
from wada.color import rgb_to_cam

HERE = Path(__file__).parent
DATA = HERE / "data"
SIZE = 133.8, 132.4         # of the pollen picture, in µm
PHOTOS = {"photos_1": {"sunflower": ("Sunflower pollen", ["sunset", "arcade", "marigold", "tulip"]),
                       "frost": ("Frost", ["aurora", "winter_sky", "nacreous", "fjord"]),
                       "saturn": ("Clouds on Saturn", ["lantern", "mammatus", "orbit", "passionfruit"])},
          "photos_2": {"lily": ("Lily pollen", ["azurite", "pearl", "heather", "kelp"]),
                       "tycho": ("Tycho crater", ["canyon", "moonrise", "dusk", "estuary"]),
                       "graphene": ("Graphene", ["hearth", "meadow", "lichen", "reducing_flame"])}}


def photo(name):
    """A grey picture as numbers from 0 to 1, without its most extreme values."""
    z = plt.imread(DATA / "photos" / f"{name}.png").astype(float)
    low, high = np.percentile(z, [.5, 99.5])
    return np.clip((z - low) / (high - low), 0, 1)


def draw(ax, z, cmap, **options):
    image = ax.imshow(z, cmap=cmap, vmin=0, vmax=1, **options)
    ax.figure.colorbar(image, ax=ax, location="bottom", label=cmap)


def of(*types):
    """The names of these types of maps, in this order. One-way maps go from the darkest start to the lightest."""
    start = lambda name: min(wada.lightness([matplotlib.colors.to_hex(c) for c in matplotlib.colormaps[name]([0., 1.])]))
    names = [name for type in types for name, cmap in wada.maps.items() if cmap.type == type]
    return sorted(names, key=start) if types == ("sequential",) else names


def pollen(part):
    """20 sequential maps on one picture."""
    names = of("sequential")[20 * part - 20:20 * part]
    fig, axes = plt.subplots(4, 5, figsize=(18, 18), layout="constrained", sharex=True, sharey=True)
    for ax, name in zip(axes.flat, names):
        draw(ax, photo("morning_glory"), name, extent=(0, SIZE[0], 0, SIZE[1]))
        ax.set(xticks=[0, 50, 100], yticks=[0, 50, 100])
    for ax in axes.flat[len(names):]:
        ax.remove()
    for ax in axes[(len(names) - 1) // 5]:
        ax.set_xlabel("x (µm)")
    for ax in axes[:, 0]:
        ax.set_ylabel("y (µm)")
    return fig


def photos(rows):
    fig, axes = plt.subplots(3, 5, figsize=(18, 11.5), layout="constrained")
    for row, (name, (title, maps)) in zip(axes, rows.items()):
        for ax, cmap in zip(row, ["gray", *maps]):
            draw(ax, photo(name), cmap)
            ax.set(xticks=[], yticks=[], title=title)
    return fig


def two_sided():
    """The maps with two sides and those of one lightness, on a signal that goes above and below zero."""
    signal = np.cos(np.radians(np.load(DATA / "spirals.npz")["phase"].astype(float)))
    names = of("diverging", "isoluminant")
    fig, axes = plt.subplots(1, len(names), figsize=(18, 4.4), layout="constrained")
    for ax, name in zip(axes, names, strict=True):
        image = ax.imshow(signal, cmap=name, vmin=-1, vmax=1)
        ax.set(xticks=[], yticks=[], title="Spiral waves")
        fig.colorbar(image, ax=ax, location="bottom", label=name)
    return fig


def cyclic():
    phase = np.load(DATA / "spirals.npz")["phase"]
    names = of("cyclic")
    fig, axes = plt.subplots(1, len(names), figsize=(18, 5), layout="constrained")
    for ax, name in zip(axes, names, strict=True):
        image = ax.imshow(phase, **wada.heatmap(phase, cmap=name, period=360, strict=False), interpolation="nearest")
        ax.set(xticks=[], yticks=[], title="Spiral waves")
        fig.colorbar(image, ax=ax, location="bottom", label=f"{name} (°)")
    return fig


def phase_amplitude():
    """A wave with two vortices of opposite sense: the phase as color and the amplitude as brightness."""
    y, x = np.mgrid[-2:2:600j, -2:2:600j]
    w = x + 1j * y
    wave = (w - .75 - .3j) * np.conj(w + .75 + .2j) * np.exp(1.4j * x)
    amplitude, turn = abs(wave) / np.sqrt(abs(wave) ** 2 + .45), np.angle(wave) / (2 * np.pi) % 1
    fig, axes = plt.subplots(1, 2, figsize=(11, 6.4), layout="constrained")
    for ax, name in zip(axes, ["anemone", "ceedee"]):
        ax.imshow(matplotlib.colormaps[name](turn)[..., :3] * amplitude[..., None], extent=(-2, 2, -2, 2), origin="lower")
        ax.set(xlabel="x", ylabel="y", xticks=[-2, 0, 2], yticks=[-2, 0, 2])
        scale = plt.cm.ScalarMappable(plt.Normalize(0, 360), name)
        fig.colorbar(scale, ax=ax, location="bottom", label=f"Phase (°), {name}", ticks=[0, 90, 180, 270, 360])
    return fig


def lightness():
    """The lightness of every map from its low end to its high end, after a figure in matplotlib's guide to colormaps."""
    x, names = np.linspace(0, 1, 256), [*of("sequential"), *of("diverging", "cyclic", "isoluminant")]
    fig, axes = plt.subplots(5, 10, figsize=(21, 12.5), layout="constrained", sharey=True)
    for ax, name in zip(axes.flat, names):
        J = rgb_to_cam(matplotlib.colormaps[name](x)[:, :3] * 255)[:, 0]
        ax.scatter(x, J, c=x, cmap=name, s=110, linewidths=0)
        ax.set(xlabel=name, xlim=(-.15, 1.15), ylim=(-5, 110), xticks=[], yticks=[0, 50, 100])
    for ax in axes.flat[len(names):]:
        ax.remove()
    for ax in axes[:, 0]:
        ax.set_ylabel("Lightness J′")
    return fig


def beyond_limits():
    height = np.load(DATA / "reef.npz")["height"]
    fig, axes = plt.subplots(1, 3, figsize=(17, 6.6), layout="constrained")
    for ax, (cmap, extend) in zip(axes, [("kelp", "neither"), ("kelp", "both"), ("azurite", "both")]):
        look = wada.heatmap(height, cmap=cmap, limits=(-70, 0), extend=extend)
        image = ax.imshow(height, **look, extent=(145.25, 145.9, -15.05, -14.35), aspect=1 / np.cos(np.radians(14.7)))
        ax.set(xlabel="Longitude (°)", ylabel="Latitude (°)", title=f'{cmap}, extend="{extend}"')
        fig.colorbar(image, ax=ax, location="bottom", label="Height (m)")
    return fig


def joined():
    """The coast around Vancouver Island, from the sample data that matplotlib brings along, in one map and in three."""
    with cbook.get_sample_data("topobathy.npz") as data:
        height, x, y = data["topo"], data["longitude"] - 360, data["latitude"]
    parts = wada.join({-450: ("alpenglow", 0, .75), 0: ("grove", 1, .2), 850: ("snowline", .3, 1), 2200: None})
    fig, axes = plt.subplots(1, 2, figsize=(12, 6.6), layout="constrained")
    for ax, look, title in zip(axes, [wada.heatmap(height, cmap="alpenglow", limits=(-450, 2200)), parts], ["One map", "Three maps joined"]):
        image = ax.imshow(height, **look, extent=(x[0], x[-1], y[0], y[-1]), origin="lower", aspect=1 / np.cos(np.radians(49)))
        ax.set(xlabel="Longitude (°)", ylabel="Latitude (°)", title=title)
        fig.colorbar(image, ax=ax, location="bottom", label="Height (m)", ticks=parts["norm"].borders)
    return fig


def from_photos():
    """Two photos, and three maps from the colors of each."""
    fig, axes = plt.subplots(2, 4, figsize=(15, 8), layout="constrained")
    for row, name in zip(axes, ["iris", "hot_spring"]):
        file = DATA / "photos" / f"{name}.jpg"
        row[0].imshow(plt.imread(file))
        row[0].set(xticks=[], yticks=[], title="Photo")
        for ax, k, cmap in zip(row[1:], range(3), wada.from_photo(file, count=3)):
            image = ax.imshow(photo("morning_glory"), cmap=cmap, vmin=0, vmax=1)
            ax.set(xticks=[], yticks=[], title=f"Map {k}")
            fig.colorbar(image, ax=ax, location="bottom", ticks=[0, 1])
    return fig


def save(fig, name):
    """figset, a separate library, only sets the spacing and the fonts. Without it, the colors are the same."""
    try:
        import figset
        fig, _ = figset.typeset(fig)
    except ImportError:
        pass
    fig.savefig(HERE / f"{name}.webp", dpi=200, facecolor="white", bbox_inches=fig.bbox_inches.padded(.15), pil_kwargs={"quality": 88})


FIGURES = {"pollen_1": lambda: pollen(1), "pollen_2": lambda: pollen(2), "photos_1": lambda: photos(PHOTOS["photos_1"]),
           "photos_2": lambda: photos(PHOTOS["photos_2"]), "two_sided": two_sided, "cyclic": cyclic, "phase_amplitude": phase_amplitude, "lightness": lightness,
           "beyond_limits": beyond_limits, "joined": joined, "from_photos": from_photos}
if __name__ == "__main__":
    for name in sys.argv[1:] or FIGURES:
        save(FIGURES[name](), name)
