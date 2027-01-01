"""Write source/colors.txt and source/combinations.txt from the open dataset.

    python -m wada.import_dataset

Reads source/dataset/colors.json, from
https://github.com/mattdesl/dictionary-of-colour-combinations (MIT), which is never
changed. There, each color lists the numbers of the combinations it appears in.

source/corrections.txt, one "Name, #hex" per line, replaces colors of the dataset that are clearly off from
Wada's own prints of 1933 to 1935. The dataset has them from the inks of a modern reprint.
"""
import json
from collections import defaultdict

from .build import ROOT, read_colors

# Dataset name -> our name. Only spelling and punctuation; every other name is kept.
SPELLING = {
    "Antwarp Blue": "Antwerp Blue",
    "Artemesia Green": "Artemisia Green",
    "Calamine BLue": "Calamine Blue",
    "Cerulian Blue": "Cerulean Blue",
    "Deep Violet / Plumbeous": "Deep Violet Plumbeous",
    "Eugenia Red | A": "Eugenia Red A",
    "Eugenia Red | B": "Eugenia Red B",
    "Grayish Lavender - A": "Grayish Lavender A",
    "Grayish Lavender - B": "Grayish Lavender B",
    "Krongbergs Green": "Kronbergs Green",
    "Ochre Red": "Ocher Red",            # as in Olive Ocher and Yellow Ocher
    "Pomegranite Purple": "Pomegranate Purple",
    "Sulpher Yellow": "Sulphur Yellow",
    "Veronia Purple": "Vernonia Purple",
}


def convert(source=ROOT / "source"):
    colors_out, combos_out = source / "colors.txt", source / "combinations.txt"
    for out in (colors_out, combos_out):
        if out.exists():
            raise SystemExit(f"{out} already exists. Move it away first.")
    fixed = source / "corrections.txt"
    fixed, errors = read_colors(fixed) if fixed.exists() else ({}, [])
    colors, combos = [], defaultdict(list)
    for c in json.loads((source / "dataset" / "colors.json").read_text(encoding="utf-8")):
        name = SPELLING.get(c["name"], c["name"])
        colors.append(f"{name}, {fixed.pop(name, c['hex'].lower())}\n")
        for number in c["combinations"]:
            combos[number].append(name)
    if errors or fixed:
        raise SystemExit("\n".join(errors + [f"corrections.txt: no color called {n!r}" for n in fixed]))
    colors_out.write_text("".join(colors), encoding="utf-8")
    combos_out.write_text("".join(f"{k}: {', '.join(v)}\n" for k, v in sorted(combos.items())),
                          encoding="utf-8")
    print(f"{len(colors)} colors and {len(combos)} combinations written")


if __name__ == "__main__":
    convert()
