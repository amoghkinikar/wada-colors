"""The overview in the README: one rock section, and what palette(), heatmap(), check() and optimize() do with it. The circles show
the same place as a reader with red-green color blindness sees it. Grains, minerals and stress are simulated.

    python examples/overview.py               # about half a minute
"""
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.colors import to_hex, to_rgb
from matplotlib.patches import Circle, FancyBboxPatch
from scipy import fft, ndimage
import wada
from wada.color import see_as
from named_maps import save

MINERALS = ["Quartz", "Feldspar", "Olivine", "Garnet"]
N, GRAINS, SIZE = 384, 62, 4.0                          # pixels, grains, mm
LENS = (2.0, 2.0, 1.2)
VIEW = dict(xlabel="x (mm)", ylabel="y (mm)", xticks=[0, 1, 2, 3, 4], yticks=[1, 2, 3], xlim=(0, 4), ylim=(.42, 3.58))
GIVEN = {"Quartz": "#f2c200", "Feldspar": "#1f3f8f", "Olivine": "#2e9d4f", "Garnet": "#d93a2f"}      # the green and the red are hard to tell apart


def rock(seed=4, minerals=0):
    """(grain, mineral) at every pixel. Grain growth by threshold dynamics: blur every grain, then each pixel goes to the
    strongest. Boundaries become smooth and meet in threes, as in real rock."""
    rng = np.random.default_rng(seed)
    points = rng.random((GRAINS, 2)) * N
    y, x = np.mgrid[:N, :N]
    d = [np.hypot((x - a + N / 2) % N - N / 2, (y - b + N / 2) % N - N / 2) for a, b in points]
    grain = np.argmin(d, 0)
    k = np.fft.fftfreq(N)[:, None] ** 2 + np.fft.rfftfreq(N)[None] ** 2
    blur = np.exp(-2 * np.pi ** 2 * 7 ** 2 * k)
    for _ in range(14):
        soft = fft.irfft2(fft.rfft2(np.eye(GRAINS, dtype=np.float32)[grain].transpose(2, 0, 1), workers=4) * blur, (N, N), workers=4)
        grain = np.argmax(soft, 0)
    # neighbors get different minerals where possible, so that almost every boundary is one between minerals
    touch = np.zeros((GRAINS, GRAINS), bool)
    for axis in (0, 1):
        touch[grain.ravel(), np.roll(grain, 3, axis).ravel()] = True
    touch |= touch.T
    np.fill_diagonal(touch, False)
    area = np.bincount(grain.ravel(), minlength=GRAINS)
    rng = np.random.default_rng(minerals)
    mineral = rng.integers(0, 4, GRAINS)
    for _ in range(12):
        for g in rng.permutation(GRAINS):
            mineral[g] = -1
            near = np.bincount(mineral[touch[g] & (mineral >= 0)], minlength=4)
            mineral[g] = np.argmin(10 * near + np.bincount(mineral[mineral >= 0], area[mineral >= 0], 4) / area.sum() * 8 + rng.random(4))
    # smooth edges for the picture: the soft pictures of the minerals, three times finer
    fine = [ndimage.zoom(sum(soft[g] for g in np.flatnonzero(mineral == m)), 3, order=1, mode="grid-wrap", grid_mode=True) for m in range(4)]
    return grain, np.argmax(fine, 0), rng.random(GRAINS) * np.pi


def stress(grain, angle):
    """Mean stress that stays after cooling, in MPa: every crystal shrinks more along one axis than across it, and its neighbors
    hold it back. Plane strain with the same elastic constants everywhere, solved with Fourier transforms."""
    E, nu, strain = 80e3, .2, 1.2e-3
    mu, lam = E / 2 / (1 + nu), E * nu / (1 + nu) / (1 - 2 * nu)
    a = angle[grain]
    e = np.array([strain * np.cos(2 * a), -strain * np.cos(2 * a), strain * np.sin(2 * a)])          # xx, yy, xy
    k = np.fft.fftfreq(N)
    kx, ky = k[None], k[:, None]
    k2 = kx ** 2 + ky ** 2
    k2[0, 0] = 1
    nx, ny = kx / np.sqrt(k2), ky / np.sqrt(k2)
    s = 2 * mu * np.fft.fft2(e)                                                             # stress of the free shrinkage
    fx, fy = s[0] * nx + s[2] * ny, s[2] * nx + s[1] * ny
    along = (fx * nx + fy * ny)
    trace = along / (lam + 2 * mu)                                                          # change of area
    sxx = (lam + mu) * trace                                                                # half the trace of the stress
    return ndimage.gaussian_filter(np.real(np.fft.ifft2(sxx)), 1.2, mode="wrap")


def seen(colors):
    return {name: to_hex(np.clip(see_as(np.array([to_rgb(c)]) * 255, "deutan")[0] / 255, 0, 1)) for name, c in ((m, colors[m]) for m in MINERALS)}


def places(mineral):
    """For each mineral the place of its label: in the middle of its widest grain outside the circle."""
    n = len(mineral)
    y, x = (np.mgrid[:n, :n] + .5) * SIZE / n
    free = np.hypot(x - LENS[0], y - LENS[1]) > LENS[2] + .08
    free &= (y > VIEW["ylim"][0]) & (y < VIEW["ylim"][1]) & (abs(x - 2) < 1.98)
    found = []
    for m in range(4):
        inside = np.pad((mineral == m) & free, 1)[:, :]
        # labels are wider than high, so distances across count less
        depth = ndimage.distance_transform_edt(inside, sampling=(2.2, 1))[1:-1, 1:-1]
        found.append(np.unravel_index(np.argmax(depth), depth.shape))
    return [(x[at], y[at]) for at in found]


def tag(ax, x, y, text, wide, high=.2):
    """Words in a white box. The box is a patch of its own, so that figset sees that the words stand on white."""
    ax.add_patch(FancyBboxPatch((x - wide / 2, y - high / 2), wide, high, boxstyle=f"round,pad=0,rounding_size={high / 4}", fc="white", ec="black", lw=1.2, zorder=4))
    ax.text(x, y - high * .04, text, ha="center", va="center", color="black", zorder=5)


def grains(ax, mineral, colors, title):
    picture = lambda c: ax.imshow(np.array([to_rgb(c[m]) for m in MINERALS])[mineral], extent=(0, SIZE, 0, SIZE), origin="lower", interpolation="antialiased")
    picture(colors)
    picture(seen(colors)).set_clip_path(Circle(LENS[:2], LENS[2], transform=ax.transData))
    ax.add_patch(Circle(LENS[:2], LENS[2], fill=False, ec="white", lw=4))
    ax.add_patch(Circle(LENS[:2], LENS[2], fill=False, ec="black", lw=1.6))
    tag(ax, LENS[0], LENS[1] - LENS[2], "Color-blind view", 1.12)
    for name, (x, y) in zip(MINERALS, places(mineral)):
        ax.text(x, y, name, ha="center", va="center", color=wada.text_color(colors[name]))
    ax.set(title=title, **VIEW)


def draw():
    grain, mineral, angle = rock(4, 1)
    z = stress(grain, angle)
    plan = wada.palette(["Quartz", "Feldspar", "Garnet", "Olivine"], use="areas", room=0)
    report, fixed, look = wada.check(GIVEN, use="areas"), wada.optimize(GIVEN, use="areas"), wada.heatmap(z, center=0, seed=1)
    (one, other, margin), = report.failures["apart for color-blind readers"]
    print(report, fixed.changes, wada.check(fixed, use="areas"), sep="\n")
    fig, axes = plt.subplots(2, 2, figsize=(11, 10), layout="constrained")
    grains(axes[0, 0], mineral, plan, "palette() chooses colors")
    ax, half = axes[0, 1], N // 2
    default = ax.imshow(z[:, :half], extent=(0, SIZE / 2, 0, SIZE), origin="lower", interpolation="bicubic", vmin=z.min(), vmax=z.max())
    chosen = ax.imshow(z[:, half:], extent=(SIZE / 2, SIZE, 0, SIZE), origin="lower", interpolation="bicubic", **look)
    ax.axvline(SIZE / 2, color="white", lw=3)
    tag(ax, 1, .68, "Default map", .85)
    tag(ax, 3, .68, "wada", .5)
    ax.set(title="heatmap() makes zero pale", **VIEW)
    fig.colorbar(default, ax=ax, location="bottom", label="Stress (MPa), default map")
    fig.colorbar(chosen, ax=ax, location="bottom", label="Stress (MPa), wada")
    grains(axes[1, 0], mineral, GIVEN, f"check(): {one.lower()} and {other.lower()} look alike")
    grains(axes[1, 1], mineral, fixed, "optimize() repairs them")
    return fig


if __name__ == "__main__":
    save(draw(), "overview")
