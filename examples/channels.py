"""The pictures of the recipe for merged channels: a galaxy in X-rays and visible light, and simulated cells in blue and
gold against red and green.

    python examples/channels.py
"""
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from scipy.ndimage import gaussian_filter
import wada
from wada.color import see_as
from named_maps import save

N = 420


def cells(seed=4):
    """Nuclei and filaments of five cells, with the noise of a camera."""
    r = np.random.default_rng(seed)
    y, x = np.mgrid[:N, :N]
    nuclei, filaments = np.zeros((2, N, N))
    texture = gaussian_filter(r.normal(size=(N, N)), 5)
    texture /= texture.std()
    for cx, cy in ((115, 125), (300, 95), (215, 275), (350, 320), (75, 335)):
        t = r.uniform(0, np.pi)
        u, v = (x - cx) * np.cos(t) + (y - cy) * np.sin(t), (y - cy) * np.cos(t) - (x - cx) * np.sin(t)
        nuclei = np.maximum(nuclei, r.uniform(.65, 1) * (1 + .18 * texture) / (1 + np.exp((np.hypot(u / 40, v / 29) - 1) * 18)))
        main = r.uniform(0, np.pi)
        for _ in range(26):
            a, off, half, bend = main + r.normal(0, .28), r.uniform(-62, 62), r.uniform(50, 95), r.uniform(-.0022, .0022)
            s = np.linspace(-half, half, 700)
            px = cx + s * np.cos(a) - (off + bend * s * s) * np.sin(a)
            py = cy + s * np.sin(a) + (off + bend * s * s) * np.cos(a)
            k = (px > 0) & (px < N - 1) & (py > 0) & (py < N - 1)
            np.add.at(filaments, (py[k].astype(int), px[k].astype(int)), r.uniform(.4, 1))
    filaments = gaussian_filter(filaments, 1.5)
    filaments /= np.percentile(filaments, 99.5)
    return [r.poisson(np.clip(210 * z + 4, 0, None)) + r.normal(0, 1.5, (N, N)) for z in (nuclei, filaments)]


def galaxy():
    """The galaxy M51, from two telescopes in space. data/README.md says where the pictures come from."""
    visible, xrays = (np.rot90(plt.imread(Path(__file__).parent / "data" / "sky" / f"m51_{k}.jpg").astype(float)) for k in ("visible", "xray"))
    data = {"Visible light": visible, "X-rays": xrays}
    mix = wada.channels(data)
    red_green = wada.channels(data, {"Visible light": "#00ff00", "X-rays": "#ff0000"}, strict=False)
    seen = lambda m: see_as(m.image * 255, "deutan") / 255
    fig, axes = plt.subplots(2, 3, figsize=(15, 8), layout="constrained")
    pictures = {**data, "Merged": mix.image, "Merged, color-blind view": seen(mix), "Red and green, color-blind view": seen(red_green)}
    for ax, (title, z) in zip([axes[0, 0], axes[0, 1], *axes[1]], pictures.items()):
        ax.imshow(z, cmap="gray")
        ax.set(title=title, xticks=[], yticks=[])
    mix.legend(cax=axes[0, 2])
    axes[0, 2].set_title("Key")
    save(fig, "galaxy")


if __name__ == "__main__":
    galaxy()
    data = dict(zip(["Nuclei", "Filaments"], cells()))
    pairs = {"Colors from wada": wada.channels(data),
             "Red and green": wada.channels(data, {"Nuclei": "#ff0000", "Filaments": "#00ff00"}, strict=False)}
    fig, axes = plt.subplots(2, 3, figsize=(12, 8.4), layout="constrained")
    for row, (title, mix) in zip(axes, pairs.items()):
        row[0].imshow(mix.image)
        row[1].imshow(see_as(mix.image * 255, "deutan") / 255)
        for ax, said in zip(row, (title, "For a color-blind reader")):
            ax.set(title=said, xticks=[], yticks=[])
        mix.legend(cax=row[2])
        row[2].set_title("Key")
    save(fig, "channels")
