"""Colormaps and named colors as files for other programs."""
import json
import re
import struct
from pathlib import Path

import numpy as np

KINDS = {".lut": "Fiji and ImageJ", ".pal": "Origin", ".json": "ParaView", ".tex": "LaTeX", ".gpl": "GIMP and Inkscape",
         ".csv": "MATLAB and others", "gwyddion": "Gwyddion"}


def _read(what):
    """(name, the names of separate colors or None, red, green and blue from 0 to 255, the values of the data or None)"""
    from . import colormaps, library
    from .color import from_hex
    norm = None
    if isinstance(what, dict) and "cmap" in what:                       # what heatmap() returned
        what, norm = what["cmap"], what.get("norm")
    colors = what if isinstance(what, dict) else getattr(what, "colors", None) if hasattr(what, "families") else None
    if isinstance(what, library.Combination):
        colors = dict(zip(what.names, what.colors))
    if isinstance(colors, dict):
        return "colors", list(colors), np.array([from_hex(library.color(c)) for c in colors.values()]), None
    cmap, places = colormaps.as_cmap(what), np.linspace(0, 1, 256)
    values = None if norm is None or getattr(norm, "boundaries", None) is not None else np.asarray(norm.inverse(places), float)
    return cmap.name, None, colormaps._array(cmap, 256), values


def export(what, file, kind=None):
    """Write a colormap, or named colors, to a file that another program reads. Returns its path.

        wada.export("reef", "reef.lut")                           # Fiji and ImageJ
        wada.export(wada.palette({"A": 1, "B": 1}), "paper.tex")   # \\definecolor{A}{HTML}{...}

    what    a colormap or its name, what heatmap() or join() returned, a palette, a combination or {name: color}
    file    its ending says for which program:
            .lut   Fiji and ImageJ: in the folder luts, or File > Open. Only for a colormap
            .pal   Origin: Color Manager > Import from Files, or in the folder Palettes of the User Files
            .json  ParaView: Import in its list of color presets. Only for a colormap
            .tex   LaTeX: \\input it in the preamble; a map needs the package pgfplots, colors need xcolor
            .gpl   GIMP and Inkscape
            .csv   red, green and blue from 0 to 1; in MATLAB, colormap(readmatrix("reef.csv")) for a map
    kind    "gwyddion" writes a gradient for Gwyddion, whose files have no ending: put it in the folder
            gwyddion/gradients in your home folder (.gwyddion/gradients on Linux) and start Gwyddion again

    A colormap is written as 256 colors. The files have no colors for missing values, and only ParaView's has the values of
    the data. A file with the same name is replaced.
    """
    file = Path(file)
    kind = kind or file.suffix.lower()
    if kind not in KINDS:
        raise ValueError(f"no format for {file.name!r}. The ending says which one: "
                         + ", ".join(f"{k} for {v}" for k, v in KINDS.items() if k[0] == ".") + '; or kind="gwyddion"')
    name, names, rgb, values = _read(what)
    if names and kind in (".lut", ".json", "gwyddion"):
        raise ValueError(f"{KINDS[kind]} takes a colormap here, not separate colors. Named colors can go to .tex, .gpl, .csv or .pal")
    if not names and kind != "gwyddion" or name == "colormap":
        name = file.stem
    if kind == ".tex" and names and len(set(map(_plain, names))) < len(names):
        raise ValueError("two names are the same in LaTeX, which takes only letters, digits, spaces and hyphens: rename one")
    whole = rgb.round().astype(np.uint8)
    share = rgb / 255
    if kind == ".lut":                                                   # 256 times red, then green, then blue
        file.write_bytes(whole.T.tobytes())
        return file
    if kind == ".pal":                                                   # a Microsoft palette, like the ones that come with Origin
        data = struct.pack("<HH", 0x300, len(whole)) + np.c_[whole, np.zeros(len(whole), np.uint8)].tobytes()
        file.write_bytes(b"RIFF" + struct.pack("<I", len(data) + 12) + b"PAL data" + struct.pack("<I", len(data)) + data)
        return file
    if kind == "gwyddion":
        text = "Gwyddion resource GwyGradient\n" + "".join(
            f"{x:.6g} {r:.6g} {g:.6g} {b:.6g} 1\n" for x, (r, g, b) in zip(np.linspace(0, 1, 256), share))
    elif kind == ".json":
        at = np.linspace(0, 1, 256) if values is None else values
        points = np.c_[at, share].round(6).ravel().tolist()
        text = json.dumps([{"Name": name, "ColorSpace": "RGB", "RGBPoints": points}])
    elif kind == ".gpl":
        text = f"GIMP Palette\nName: {name if not names else file.stem}\nColumns: {8 if names else 16}\n#\n" + "".join(
            f"{r:3d} {g:3d} {b:3d}\t{n}\n" for (r, g, b), n in zip(whole, names or range(1, 257)))
    elif kind == ".csv":
        text = "".join((f'"{n}",' if names else "") + ",".join(f"{x:.5f}" for x in row) + "\n" for n, row in zip(names or whole, share))
    elif names:
        text = "".join(f"\\definecolor{{{_plain(n)}}}{{HTML}}{{{r:02X}{g:02X}{b:02X}}}\n" for n, (r, g, b) in zip(names, whole))
    else:
        text = f"\\pgfplotsset{{colormap={{{_plain(name)}}}{{\n" + "".join(f"  rgb255=({r},{g},{b})\n" for r, g, b in whole) + "}}\n"
    file.write_text(text, encoding="utf-8", newline="")
    return file


def _plain(name):
    """A name that LaTeX takes: letters, digits, spaces and hyphens."""
    return re.sub(r"[^A-Za-z0-9 -]+", "-", str(name)).strip(" -") or "color"
