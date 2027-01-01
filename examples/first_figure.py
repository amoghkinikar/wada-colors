"""A first figure: an STM image, the curves measured on it, a series and a signed map.

Run: python examples/first_figure.py. The data is simulated.
"""
import matplotlib.pyplot as plt
import numpy as np
import wada

# ---------------------------------------------------------------- data, to be replaced by yours
x = np.linspace(-2, 2, 200)
X, Y = np.meshgrid(x, x)
topography = np.exp(-((X - .6) ** 2 + Y ** 2)) + np.exp(-((X + .6) ** 2 + Y ** 2)) + .05 * np.cos(9 * X) * np.cos(9 * Y)
bias = np.linspace(-1, 1, 300)
peak = lambda at, height, width=.1: height * np.exp(-((bias - at) / width) ** 2)
curve = {"center": 1.6 + peak(-.4, 1) + peak(.5, .5), "edge": .8 + peak(-.35, .4) + peak(.45, 1), "substrate": .2 * bias ** 2}
place = {"center": (0, 0), "edge": (1.3, 0), "substrate": (-1.5, -1.5)}
temperatures = [10, 30, 50, 70]
gap = {T: 1 - .9 * np.exp(-(bias / .35) ** 2) * (1 - T / 90) for T in temperatures}
wave = X * np.exp(-(X ** 2 + Y ** 2))

# ---------------------------------------------------------------- colors
fig, ((image, curves), (series, signed)) = plt.subplots(2, 2, figsize=(9, 7.5), layout="constrained")

# 1. Names: plan them once, next to the colormap they appear on. They are kept in paper.json.
p = wada.palette({"STS": ["center", "edge"], "substrate": "quiet"}, "paper.json", avoid="afmhot", use="lines")

image.imshow(topography, cmap="afmhot", extent=(-2, 2, -2, 2), origin="lower")
for name in curve:
    image.plot(*place[name], "o", ms=10, label=name)
    curves.plot(bias, curve[name], lw=2, label=name)
p.paint(image, curves)                          # the labels decide the colors
curves.legend()

# 2. An ordered series: the color comes from the number.
shade = wada.sweep(temperatures, "Scarlet")
for T in temperatures:
    series.plot(bias, gap[T], lw=2, color=shade(T))
plt.colorbar(shade.bar, ax=series, label="Temperature (K)", ticks=temperatures)

# 3. A heatmap: say what the data means, here that 0 is the middle.
m = signed.imshow(wave, extent=(-2, 2, -2, 2), origin="lower", **wada.heatmap(wave, center=0))
plt.colorbar(m, ax=signed, label="Wavefunction")

image.set_title("Places on the image")
curves.set(title="Curves measured there", xlabel="Bias (V)", yticks=[], ylim=(-.1, 3.5))
series.set(title="A series", xlabel="Bias (V)", yticks=[])
signed.set_title("A signed map")
print(p)
fig.savefig("first_figure.png", dpi=110)
