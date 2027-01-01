"""The first picture of the README: a Clifford attractor in the colormap arcade.

Two formulas are applied to a point again and again. The color shows how often each place is visited, on a logarithmic scale.

    python examples/attractor.py              # takes about half a minute
"""
from pathlib import Path

import numpy as np
from PIL import Image
import wada

A, B, C, D = 1.7, 1.7, .6, 1.2
WIDTH, HEIGHT = 1600, 800
FINER = 2                        # counted on a grid this much finer, then averaged, so that the edges are smooth


def visits(points=400_000, steps=450, seed=0):
    """How often each cell of the grid is visited. y runs to the right and x upward."""
    w, h = WIDTH * FINER, HEIGHT * FINER
    x, y = np.random.default_rng(seed).uniform(-1, 1, (2, points))
    count = np.zeros(w * h)
    for step in range(steps):
        x, y = np.sin(A * y) + C * np.cos(A * x), np.sin(B * x) + D * np.cos(B * y)
        if step >= 20:                                               # by then every point is on the attractor
            row, column = ((1.78 - x) / 3.44 * h).astype(int), ((y + 2.44) / 4.88 * w).astype(int)
            count += np.bincount(row * w + column, minlength=w * h)
    return count.reshape(HEIGHT, FINER, WIDTH, FINER).sum((1, 3))


if __name__ == "__main__":
    n = visits()
    bright = np.log1p(60 * n / np.percentile(n[n > 0], 99.7)) / np.log1p(60)
    picture = wada.maps["arcade"](np.clip(bright, 0, 1), bytes=True)[..., :3]
    Image.fromarray(picture).save(Path(__file__).parent / "attractor.webp", quality=88, method=6)
