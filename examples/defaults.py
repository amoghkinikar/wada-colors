"""The comparison in the README: one figure with matplotlib's default colors, after wada.optimize(), and in colors that wada
chose. It is simulated in the style of a photoemission paper: a made-up model with five d orbitals gives a measured
spectrum, the calculated bands with the density of states, and a map of the Fermi surface.

    python examples/defaults.py
"""
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.colors import to_hex, to_rgb
import wada
from wada.color import see_as
from named_maps import save

ORBITALS = ["$d_{xy}$", "$d_{xz}$", "$d_{yz}$", "$d_{z^2}$", "$d_{x^2-y^2}$"]
LEVELS = np.array([-1.1, -.35, -.2, .75, 1.5])                       # eV
HOPS_X = np.array([.34, .42, .10, -.22, -.40])
HOPS_Y = np.array([.34, .10, .42, -.22, -.40])
DIAGONAL = np.array([.10, -.06, -.06, .08, .12])
MIXING = {(0, 1): .16, (0, 2): .16, (1, 2): .22, (1, 3): .24, (2, 3): .20, (3, 4): .30, (0, 4): .12, (1, 4): .14, (2, 4): .14}
CORNERS = [(0, 0), (np.pi, 0), (np.pi, np.pi), (0, 0)]               # Γ, X, M, Γ
ENERGY = np.linspace(-2.9, 3.4, 500)


def bands(kx, ky):
    """Energies (k, band) and how much of each orbital is in them (k, orbital, band)."""
    h = np.zeros((kx.size, 5, 5))
    for i in range(5):
        h[:, i, i] = LEVELS[i] - 2 * HOPS_X[i] * np.cos(kx) - 2 * HOPS_Y[i] * np.cos(ky) - 4 * DIAGONAL[i] * np.cos(kx) * np.cos(ky)
    for (i, j), v in MIXING.items():
        h[:, i, j] = h[:, j, i] = v * (np.sin(kx) * np.sin(ky) if (i + j) % 2 else np.cos(kx) - np.cos(ky))
    e, states = np.linalg.eigh(h)
    return e, states ** 2


def path(n=700):
    """k along the lines between the corners, with the distance travelled from 0 to 1, and where the corners are."""
    steps = [np.hypot(b[0] - a[0], b[1] - a[1]) for a, b in zip(CORNERS, CORNERS[1:])]
    at = np.r_[0, np.cumsum(steps)] / sum(steps)
    s = np.linspace(0, 1, n)
    return s, *(np.interp(s, at, [c[i] for c in CORNERS]) for i in (0, 1)), at


def states(n=160, width=.045):
    """The density of states of each orbital: (orbital, energy)."""
    k = (np.arange(n) + .5) / n * np.pi
    e, share = bands(*(a.ravel() for a in np.meshgrid(k, k)))
    edges = np.linspace(-3.5, 4, 1501)
    count = np.array([np.histogram(e, edges, weights=share[:, i])[0] for i in range(5)])
    at = (edges[1:] + edges[:-1]) / 2
    blur = np.exp(-((ENERGY[:, None] - at) / width) ** 2 / 2)
    return count @ blur.T


def spectrum(kx, ky, energy, width=.09, sign=(1, 1, 1, 1, 1)):
    """What photoemission sees at these k and energies: every band as a peak, weighted by its orbitals."""
    e, share = bands(kx, ky)
    weight = np.einsum("i,kib->kb", np.array(sign, float), share)
    return np.einsum("kb,ekb->ek", weight, width / ((np.asarray(energy)[:, None, None] - e) ** 2 + width ** 2))


S, KX, KY, AT = path()
BANDS, SHARE = bands(KX, KY)
STATES = states()
MEASURED = spectrum(KX, KY, ENERGY) * (1 + .12 * np.random.default_rng(1).normal(size=(ENERGY.size, KX.size)))
K = np.linspace(-np.pi, np.pi, 260)
SURFACE = spectrum(*(a.ravel() for a in np.meshgrid(K, K)), [0], .07, (0, 1, -1, 0, 0)).reshape(K.size, K.size)


LABELS = [(.03, 2.88), (.03, 1.66), (.50, 1.36), (.17, .36), (.15, -2.45)]
NAMED = ["$d_{x^2-y^2}$", "$d_{z^2}$", "$d_{yz}$", "$d_{xz}$", "$d_{xy}$"]


def draw_bands(ax, colors):
    """The bands, colored by their main orbital and thicker the purer they are, and the density of states beside them."""
    main = SHARE.argmax(1)
    for i, name in enumerate(ORBITALS):
        k, band = np.nonzero(main == i)
        ax.scatter(S[k], BANDS[k, band], s=2 + 16 * SHARE[k, i, band] ** 2, color=colors[name], lw=0, zorder=3)
    x = 1.06 + np.vstack([np.zeros(ENERGY.size), np.cumsum(STATES, axis=0)]) / STATES.sum(0).max() * .5
    for name, left, right in zip(ORBITALS, x, x[1:]):
        ax.fill_betweenx(ENERGY, left, right, color=colors[name], lw=0, label=name)
    for name, (kx, y) in zip(NAMED, LABELS):
        ax.text(kx, y, name, ha="center" if kx == .5 else "left", va="center")
    ax.axhline(0, color="black", lw=.8, ls="--", zorder=1)
    ax.vlines([*AT[1:], 1.06], -2.9, 3.1, color="black", lw=.8, zorder=1)
    ax.set(xlim=(0, 1.6), ylim=(-2.9, 3.1), ylabel="Energy (eV)")
    ax.set_xticks([*AT, 1.31], ["Γ", "X", "M", "Γ", "DOS"])


def draw(axes, colors, look, two_sided):
    """The measured spectrum, the bands, the same as color-blind readers see them, and the difference of two orbitals."""
    fig = axes[0].figure
    im = axes[0].imshow(MEASURED, extent=(0, 1, ENERGY[0], ENERGY[-1]), origin="lower", aspect="auto", **look)
    fig.colorbar(im, ax=axes[0], location="bottom", label="Intensity")
    axes[0].set(ylabel="Energy (eV)", ylim=(-2.9, 3.1))
    axes[0].set_xticks(AT, ["Γ", "X", "M", "Γ"])
    draw_bands(axes[1], colors)
    if len(axes) == 4:
        draw_bands(axes[2], color_blind(colors))
    im = axes[-1].imshow(SURFACE, extent=(-1, 1, -1, 1), origin="lower", **two_sided)
    fig.colorbar(im, ax=axes[-1], location="bottom", label="$d_{xz}$ minus $d_{yz}$")
    axes[-1].set(xlabel=r"$k_x$ (π/a)", ylabel=r"$k_y$ (π/a)", xticks=[-1, 0, 1], yticks=[-1, 0, 1])


def color_blind(colors):
    """The same colors as seen with protanopia, one of the two kinds of red-green color blindness."""
    return {name: to_hex(see_as(np.array([to_rgb(c)]) * 255, "protan")[0] / 255) for name, c in colors.items()}


if __name__ == "__main__":
    top = {"vmin": 0, "vmax": np.percentile(MEASURED, 99)}
    end = 1.001 * np.abs(SURFACE).max()
    both = {"vmin": -end, "vmax": end}
    default = {k: to_hex(c) for k, c in zip(ORBITALS, plt.rcParams["axes.prop_cycle"].by_key()["color"])}

    plain, axes = plt.subplots(1, 3, figsize=(15, 5))
    draw(axes, default, top, both)
    print(wada.check(plain))
    repaired = wada.optimize(plain)                                # the figure itself now has these colors
    print(repaired.changes, repaired.broken)
    maps = [{"cmap": ax.images[0].get_cmap()} for ax in (axes[0], axes[2])]

    chosen = wada.palette(ORBITALS, use="lines", room=0)
    ours = [wada.heatmap(MEASURED, cmap="arcade", limits=(0, top["vmax"])), wada.heatmap(SURFACE, cmap="kingfisher", center=0, limits=(-end, end))]
    versions = {"Matplotlib's defaults": (default, top, both),
                "After wada.optimize(fig)": ({k: repaired[k] for k in ORBITALS}, top | maps[0], both | maps[1]),
                "Chosen by wada": ({k: chosen[k] for k in ORBITALS}, *ours)}
    fig, axes = plt.subplots(3, 4, figsize=(20, 17), layout="constrained")
    for row, (title, version) in zip(axes, versions.items()):
        draw(row, *version)
        for ax, said in zip(row, (title, "Calculated bands", "Bands, color-blind view", "Fermi surface")):
            ax.set_title(said)
    save(fig, "defaults")
