"""Turn the pasted lists in source/ into wada/data/library.json.

    python -m wada.build              the data
    python -m wada.build joined       the joined maps of the combinations, in wada/data/joined.json (2 minutes)
    python -m wada.build bars         the color bars of the named maps, in wada/docs/bars

source/colors.txt         one color per line:        Name, #hex
source/combinations.txt   one combination per line:  12: Name, Name, Name
                          (hex codes work in place of names)
source/months.txt         the same for the months, main color first, each with its share of the area in percent:
                          May 2: Name 70, Name 15, Name 15
source/months_colors.txt  colors named only there, one per line as in colors.txt
source/picks.json     sets picked in blind trials, not Wada's: a list of
                          {"colors": [hex, ...], "twice": ..., "rank": ..., "screen": ...}, numbered in that order.
                          `python -m wada.build picks` rebuilds only these, in wada/data/picks.json
"""
import json
import re
from pathlib import Path

import numpy as np

from . import roles

ROOT = Path(__file__).parent.parent
OUT = Path(__file__).parent / "data" / "library.json"
BARS = Path(__file__).parent / "docs" / "bars"        # a picture of each named map, for the table in docs/heatmaps.md
HEX = re.compile(r"#[0-9a-f]{6}")


def _lines(path):
    for n, line in enumerate(path.read_text(encoding="utf-8-sig").splitlines(), 1):
        if line.strip():
            yield f"{path.name} line {n}", line.strip()


def _key(name):
    return " ".join(name.replace("\u2019", "'").lower().split())


def read_colors(path):
    colors, errors = {}, []
    for where, line in _lines(path):
        name, _, value = (s.strip() for s in line.rpartition(","))
        value = value.lower()
        if not name or not HEX.fullmatch(value):
            errors.append(f"{where}: expected 'Name, #hex', got {line!r}")
        elif _key(name) in map(_key, colors):
            errors.append(f"{where}: {name!r} is listed twice")
        elif value in colors.values():
            errors.append(f"{where}: {value} is already used by another color")
        else:
            colors[name] = value
    return colors, errors


def read_combinations(path, colors):
    lookup = {_key(n): n for n in colors} | {h: n for n, h in colors.items()}
    combos, errors, seen = {}, [], {}
    for where, line in _lines(path):
        m = re.fullmatch(r"(\d+)\s*[:.,\t]\s*(.+)", line)
        if not m:
            errors.append(f"{where}: expected '12: Name, Name', got {line!r}")
            continue
        number, parts = int(m[1]), [p.strip() for p in m[2].split(",")]
        unknown = [p for p in parts if _key(p) not in lookup]
        names = [lookup[_key(p)] for p in parts if _key(p) in lookup]
        same = frozenset(names)
        if unknown:
            errors.append(f"{where}: no color called {', '.join(map(repr, unknown))}")
        elif len(names) < 2 or len(same) < len(names):
            errors.append(f"{where}: needs at least two different colors")
        elif number in combos:
            errors.append(f"{where}: combination {number} is listed twice")
        elif same in seen:
            errors.append(f"{where}: same colors as combination {seen[same]}")
        else:
            combos[number], seen[same] = names, number
    return combos, errors


def read_months(path, colors):
    """{"May 2": (names, shares)}, with shares that add up to 1."""
    from .library import MONTHS
    lookup, out, errors = {_key(n): n for n in colors}, {}, []
    for where, line in _lines(path):
        m = re.fullmatch(r"(\w+) ([1-6]):\s*(.+)", line)
        parts = [re.fullmatch(r"(.+?)\s+([\d.]+)", p.strip()) for p in m[3].split(",")] if m else []
        if not m or m[1] not in MONTHS or not all(parts):
            errors.append(f"{where}: expected 'May 2: Name 70, Name 30', got {line!r}")
            continue
        unknown = [p[1] for p in parts if _key(p[1]) not in lookup]
        share = [float(p[2]) for p in parts]
        if unknown:
            errors.append(f"{where}: no color called {', '.join(map(repr, unknown))}")
        elif len({_key(p[1]) for p in parts}) < max(len(parts), 2):
            errors.append(f"{where}: needs at least two different colors")
        elif abs(sum(share) - 100) > 2 or share[0] != max(share):
            errors.append(f"{where}: shares add up to 100, and the main color, with the largest, comes first")
        elif f"{m[1]} {m[2]}" in out:
            errors.append(f"{where}: {m[1]} {m[2]} is listed twice")
        else:
            out[f"{m[1]} {m[2]}"] = [lookup[_key(p[1])] for p in parts], [round(s / sum(share), 3) for s in share]
    return out, errors


def build(source=ROOT / "source", out=OUT):
    colors, errors = read_colors(source / "colors.txt")
    path = source / "combinations.txt"
    combos = {}
    if path.exists():
        combos, more = read_combinations(path, colors)
        errors += more
    months, extra = {}, {}
    if (source / "months_colors.txt").exists():
        extra, more = read_colors(source / "months_colors.txt")
        errors += more + [f"months_colors.txt: {n!r} is already in colors.txt" for n in extra if _key(n) in map(_key, colors)]
    every = {**extra, **colors}
    if (source / "months.txt").exists():
        months, more = read_months(source / "months.txt", every)
        errors += more
    if errors:
        raise SystemExit("Nothing was written. Fix these first:\n  " + "\n  ".join(errors))
    made = []
    for number, names in sorted(combos.items()):
        info = roles.describe([colors[n] for n in names])
        made.append({"id": number, "names": names, **info})
    by_month = [{"id": k, "names": names, "shares": shares, **roles.describe([every[n] for n in names])}
                for k, (names, shares) in months.items()]
    out.write_text(json.dumps({"colors": colors, "combinations": made} | ({"month_colors": extra, "months": by_month} if months else {}),
                              ensure_ascii=False), encoding="utf-8")
    count = lambda k: sum(bool(c[k]) for c in made)
    print(f"{len(colors)} colors, {len(made)} combinations" + (f" and {len(months)} for the months" if months else ""))
    for k in ("categorical", "colorblind", "sequential", "diverging", "cyclic", "accent"):
        print(f"  {k:12} {count(k)}")
    if (source / "picks.json").exists():
        build_picks(source / "picks.json", out.parent / "picks.json")


def build_picks(source=ROOT / "source" / "picks.json", out=OUT.parent / "picks.json"):
    """The sets picked in blind trials, kept apart from Wada's: "Pick 1" is the first in the list.
    Each is described as his combinations are; its colormaps are made when first asked for."""
    sets = json.loads(source.read_text(encoding="utf-8-sig"))
    errors, seen = [], {}
    for i, s in enumerate(sets, 1):
        c = [str(h).lower() for h in s.get("colors", ())] if isinstance(s, dict) else []
        if len(c) < 2 or not all(HEX.fullmatch(h) for h in c) or len(set(c)) < len(c):
            errors.append(f"{source.name} set {i}: needs two or more different hex codes, got {s!r}")
        elif frozenset(c) in seen:
            errors.append(f"{source.name} set {i}: same colors as set {seen[frozenset(c)]}")
        else:
            seen[frozenset(c)] = i
    if errors:
        raise SystemExit("Nothing was written. Fix these first:\n  " + "\n  ".join(errors))
    made = [{"id": f"Pick {i}", "colors": [h.lower() for h in s["colors"]],
             **{k: s[k] for k in ("twice", "rank", "screen") if k in s}, **roles.describe([h.lower() for h in s["colors"]], maps=False)}
            for i, s in enumerate(sets, 1)]
    out.write_text(json.dumps(made, ensure_ascii=False), encoding="utf-8")
    print(f"{len(made)} picks, {sum(m['colorblind'] for m in made)} of them clear for color-blind readers")


def build_joined(out=OUT.parent / "joined.json"):
    """The joined map of each combination on a white page, by its colors, so that colormap("joined") and heatmap(border=) need not
    make it. A combination that is not in the file gets its map when it is asked for."""
    from . import library
    made = {" ".join(c.colors): roles._map(c.colors, "joined") for c in library.combinations.values()}
    out.write_text(json.dumps(made), encoding="utf-8")
    print(f"{sum(map(bool, made.values()))} of {len(made)} combinations make a joined map")


def draw_bars(names=None):
    """Draw the color bar of each named map, low values on the left."""
    from matplotlib.image import imsave
    from . import library
    from .colormaps import _array
    BARS.mkdir(exist_ok=True)
    for name in names or library.maps:
        imsave(BARS / f"{name}.png", (_array(library.maps[name], 240)[None] / 255).repeat(20, 0))


def _finer(rgb, ring=False):
    """The smoothest map that rounds to the same hex codes. Hex codes have 256 levels, so that the steps of a map of 256 colors
    are uneven by rounding alone; the largest is then up to 4 times the average.

    rgb     whole numbers from 0 to 255, one row for each color
    ring    True for a cyclic map, whose last color is followed by its first"""
    from scipy.optimize import lsq_linear
    if ring and (np.asarray(rgb[0]) == rgb[-1]).all():          # the first color is there twice, and both stay equal
        once = _finer(rgb[:-1], ring)
        return np.vstack([once, once[:1]])
    bends = np.eye(len(rgb))
    for _ in range(2):
        bends = np.roll(bends, -1, 0) - bends if ring else np.diff(bends, axis=0)
    room = .495                                                 # less than half a level, so that five decimals round the same way
    return np.stack([y + lsq_linear(bends, -bends @ y, (np.maximum(-room, -y - 1e-9), np.minimum(room, 255 - y + 1e-9))).x
                     for y in np.asarray(rgb, float).T], 1).clip(0, 255)


def _write_maps(saved, file):
    """One line for each map, as its colors take 256 rows."""
    lines = (f" {json.dumps(name)}: {json.dumps(m, ensure_ascii=False)}" for name, m in saved.items())
    file.write_text("{\n" + ",\n".join(lines) + "\n}\n", encoding="utf-8", newline="\n")


def add_map(name, colors, type="sequential", source="", replace=False, file=None):
    """Add a named map to wada, such as add_map("lightning", hexes, source="colors of the sea"):
    `wada.maps[name]`, and in matplotlib cmap=name and name + "_r", now and at every import of wada.

    colors      low values first: a list of hex codes, or anything check() takes, sampled at 256
                places. The file has red, green and blue from 0 to 1 with five decimals. Colors of
                whole levels, such as hex codes, are smoothed between the levels: they still round
                to the same hex codes
    type        "sequential", "diverging", "cyclic" or "isoluminant"
    source      where it comes from and what was done to it, in a few words
    replace     True to change a named map of ours; a name matplotlib already has is refused

    It must pass every check of its type, as the maps wada makes do; wada.optimize(colors, type)
    repairs one that does not, as little as needed."""
    import matplotlib as mpl
    from . import library
    from .color import from_hex
    from .colormaps import _array, check
    TYPES = (*library.MAPS, "isoluminant")
    file = Path(file or library._MAPS)
    saved = json.loads(file.read_text(encoding="utf-8")) if file.exists() else {}
    if not re.fullmatch(r"[a-z][a-z0-9_]*", name) or name.endswith("_r"):
        raise ValueError(f"{name!r}: a map's name is lowercase letters, digits and _, and does not end in _r")
    if name in saved and not replace:
        raise ValueError(f"{name!r} is already a named map. replace=True changes it")
    if name not in saved and (name in mpl.colormaps or name + "_r" in mpl.colormaps):
        raise ValueError(f"matplotlib or wada already has a map called {name!r}. Choose another name")
    if type not in TYPES:
        raise ValueError(f"type must be one of {', '.join(TYPES)}, not {type!r}")
    if isinstance(colors, (list, tuple)) and all(isinstance(c, str) and HEX.fullmatch(c.lower()) for c in colors):
        rgb = np.array([from_hex(c.lower()) for c in colors], float)
    else:
        rgb = _array(colors)
    if len(rgb) > 2 and np.allclose(rgb, rgb.round(), atol=1e-6):
        rgb = _finer(rgb.round(), type == "cyclic")
    rows = (rgb / 255).round(5)
    if failed := [rule for rule, ok in check(rows, type).items() if not ok]:
        raise ValueError(f"{name!r} breaks {', '.join(failed)}. wada.optimize(colors, {type!r}) repairs a map "
                         "as little as needed; add what it returns")
    saved[name] = {"type": type, "source": source, "colors": rows.tolist()}
    _write_maps(saved, file)
    if file == library._MAPS:                                   # usable at once, without a new import
        from matplotlib.colors import ListedColormap
        m = library.maps[name] = ListedColormap(rows, name=name)
        m.type, m.source = type, source
        for cmap in (m, m.reversed()):
            mpl.colormaps.register(cmap, force=True)
        draw_bars([name])
    return file


if __name__ == "__main__":
    import sys
    {"picks": build_picks, "joined": build_joined, "bars": draw_bars}.get("".join(sys.argv[1:]), build)()
