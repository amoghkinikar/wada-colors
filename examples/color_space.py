"""An interactive page with every named map as a path in OKLab, on which you can also make a map of your own.

    python examples/color_space.py

It writes examples/color_space.html, one file that needs nothing else, from examples/color_space.template.html.
"""
import base64
import io
import json
import sys
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
from PIL import Image

HERE = Path(__file__).parent
sys.path.insert(0, str(HERE.parent))
import wada  # noqa: E402
from wada.color import rgb_to_lab, see_as, to_hex  # noqa: E402


def data():
    """64 colors of every map, as they look with each kind of color vision, and their places in OKLab, times 10000."""
    out = []
    for name, cmap in sorted(wada.maps.items()):
        rgb = np.array(cmap.colors)[np.linspace(0, len(cmap.colors) - 1, 64).round().astype(int), :3] * 255
        seen = {view: rgb if view == "normal" else see_as(rgb, view).clip(0, 255) for view in ("normal", "deutan", "protan")}
        out.append({"name": name, "type": cmap.type} | {view: "".join(to_hex(c)[1:] for c in colors) for view, colors in seen.items()}
                   | {"lab": {view: (rgb_to_lab(colors) * 1e4).round().astype(int).ravel().tolist() for view, colors in seen.items()}})
    return out


def photo():
    """The pollen of the gallery, small and in grey, as part of the page."""
    z = plt.imread(HERE / "data" / "photos" / "morning_glory.png").astype(float)
    low, high = np.percentile(z, [.5, 99.5])
    z = (np.clip((z - low) / (high - low), 0, 1) * 255).astype(np.uint8)
    tall = z.shape[1] * 3 // 4                                  # 4 to 3, as on the page
    top, out = (z.shape[0] - tall) // 2, io.BytesIO()
    Image.fromarray(z[top:top + tall]).resize((240, 180), Image.LANCZOS).save(out, "WEBP", quality=80)
    return "data:image/webp;base64," + base64.b64encode(out.getvalue()).decode()


if __name__ == "__main__":
    file = HERE / "color_space.html"
    page = (HERE / "color_space.template.html").read_text(encoding="utf-8")
    page = page.replace("/*DATA*/", json.dumps(data(), separators=(",", ":"))).replace("/*PHOTO*/", photo())
    file.write_text(page, encoding="utf-8", newline="\n")
    print(file, round(file.stat().st_size / 1000), "kB")
