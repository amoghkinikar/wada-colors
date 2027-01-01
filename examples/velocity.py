"""The velocity of a turbulent flow in two dimensions, in one picture: the color shows the direction, and the brightness the speed.

    python examples/velocity.py               # takes about half a minute

The flow is our own simulation: eddies in a square whose opposite sides meet, which merge into larger ones as they slow down.
"""
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from scipy import fft
import wada

N, FINER = 256, 2                # the grid of the simulation, and how much finer the picture is
STEPS, DT = 1200, .005


def flow(seed=3):
    """(u, v): the velocity to the right and upward, divided by its root mean square. The equation is that of Navier and Stokes for
    the vorticity, solved with Fourier transforms; only the smallest eddies feel friction."""
    k = np.fft.fftfreq(N, 1 / N)
    kx, ky = k[None, :N // 2 + 1].copy(), k[:, None]
    kx[0, -1] = N // 2
    k2 = kx ** 2 + ky ** 2
    inverse = np.divide(1, k2, out=np.zeros_like(k2), where=k2 > 0)
    kept = (abs(kx) < N / 3) & (abs(ky) < N / 3)
    friction = np.exp(-DT / 2 * 40 * (k2 / (N / 3) ** 2) ** 4)

    def change(w):
        real = lambda x: fft.irfft2(x, (N, N), workers=4)
        u, v = real(1j * ky * inverse * w), real(-1j * kx * inverse * w)
        return -(kept * fft.rfft2(u * real(1j * kx * w) + v * real(1j * ky * w), workers=4))

    noise = np.fft.rfft2(np.random.default_rng(seed).normal(size=(N, N)))
    w = noise * kept * np.sqrt(k2) * np.exp(-((np.sqrt(k2) - 7) / 2) ** 2)          # eddies of about a seventh of the square
    w *= 1 / np.sqrt(np.mean(np.fft.irfft2(w * np.sqrt(inverse), (N, N)) ** 2))     # so that the typical speed is 1
    for _ in range(STEPS):                                                          # Runge and Kutta, fourth order
        a = change(w)
        b = change(friction * (w + DT / 2 * a))
        c = change(friction * w + DT / 2 * b)
        d = change(friction ** 2 * w + DT * friction * c)
        w = friction ** 2 * w + DT / 6 * (friction ** 2 * a + 2 * friction * (b + c) + d)
    fine = np.zeros((N * FINER, N * FINER // 2 + 1), complex)
    half = N // 2
    fine[:half, :half], fine[-half:, :half] = w[:half, :half], w[-half:, :half]
    ky, kx = np.fft.fftfreq(N * FINER, 1 / N / FINER)[:, None], np.arange(N * FINER // 2 + 1)[None]
    fine /= np.maximum(kx ** 2 + ky ** 2, 1)
    u, v = np.fft.irfft2(1j * ky * fine), np.fft.irfft2(-1j * kx * fine)
    return np.array([u, v]) / np.sqrt(np.mean(u ** 2 + v ** 2))


def colors(u, v, fastest):
    """Red, green and blue from 0 to 1: the direction picks the color, and the speed its brightness, from black to full.
    With the square root, slow parts do not get lost in black."""
    turn = np.arctan2(v, u) / (2 * np.pi) % 1                                       # 0 to the right, 1/4 upward
    return wada.maps["ceedee"](turn)[..., :3] * np.sqrt(np.clip(np.hypot(u, v) / fastest, 0, 1))[..., None]


def key(ax, fastest):
    """Every velocity in its color: the center stands still, and the rim is as fast as the scale goes."""
    u, v = np.meshgrid(np.linspace(-fastest, fastest, 400), np.linspace(-fastest, fastest, 400))
    disc = np.dstack([colors(u, v, fastest), np.clip((fastest - np.hypot(u, v)) / fastest * 200, 0, 1)])
    ax.imshow(disc, extent=(-fastest, fastest) * 2, origin="lower")
    ax.set(xlabel="u / U, to the right", ylabel="v / U, upward", xticks=[-2, 0, 2], yticks=[-2, 0, 2], title="The color of each velocity")


def draw():
    u, v = flow()
    speed, size = np.hypot(u, v), (0, 1, 0, 1)
    fastest = 2.5
    print(f"{np.mean(speed > fastest):.1%} of the picture is faster than the scale; the fastest is {speed.max():.2f}")
    fig, axes = plt.subplots(1, 3, figsize=(16.5, 6.4), layout="constrained")
    look = wada.heatmap(speed, cmap="opal", limits=(0, fastest), extend="neither")
    image = axes[0].imshow(speed, **look, extent=size, origin="lower")
    fig.colorbar(image, ax=axes[0], location="bottom", label="Speed / U")
    at = np.arange(12, N * FINER, 24)
    axes[0].quiver((at + .5) / N / FINER, (at + .5) / N / FINER, u[np.ix_(at, at)], v[np.ix_(at, at)], color="black", scale=48, width=.0035)
    axes[1].imshow(colors(u, v, fastest), extent=size, origin="lower")
    for ax, title in zip(axes, ["Speed, with arrows", "Direction and speed"]):
        ax.set(xlabel="x / L", ylabel="y / L", xticks=[0, .5, 1], yticks=[0, .5, 1], title=title)
    key(axes[2], fastest)
    return fig


if __name__ == "__main__":
    from named_maps import save
    save(draw(), "velocity")
