# Working on wada

## Set up and test

```
pip install -e .
python tests/test_sets.py
```

Each file in `tests/` runs by itself in the same way. Run the files that your change touches, because the whole collection
takes several minutes.

| You changed | Run |
|---|---|
| `colormaps.py`, `level.py`, `heatmap.py`, `insert.py`, `legend.py` | `test_colormaps.py` |
| `sets.py`, `adjust.py`, `recolor.py`, `preview.py`, or what `check(fig)` reads | `test_sets.py` |
| `parts.py` | `test_parts.py` |
| `photo.py` | `test_photo.py` |
| `channels.py` | `test_channels.py` |
| `export.py` | `test_export.py` |
| `match.py`, or `change()` in `color.py` | `test_match.py` |
| `palette.py`, `sweep.py`, `touching.py` | `test_names.py`, `test_chosen.py` |
| `chosen.py`, `popular.py` | `test_chosen.py` |
| the checks of a map, or `examples/color_space.template.html` | `test_color_space.py`; it needs Node |
| `compose.py`, `exact.py`, `feel.py`, hue words | `test_compose.py` |
| a limit of `check()` in `limits.py`, or an aim of the functions that choose in `aims.py` | the four files above |
| `library.py`, `relations.py`, `roles.py`, the data | `test_library.py`, `test_relations.py`, `test_roles.py` |
| how a color may be written | `test_colors.py` |
| a public function, or any guide | `test_docs.py` |

Keep the collection small. For a bug that you fix, add a line to the test of that feature, and write a new test only for a new
feature. Do not write choices of taste into a test, such as the list of named maps or the number of picks, because they change.

## Documentation

- `README.md` is for people who meet wada for the first time.
- `AGENTS.md` is read into every session of a coding agent, so it has to stay short: at most 150 lines. Details belong on a
  page.
- The pages in `wada/docs/` are for both, and are installed with the package. Each page is listed in the README and in
  `AGENTS.md`.

`test_docs.py` runs every Python example in these files. It also checks the links, the length of `AGENTS.md`, and that the
signatures and limits match the code. After a change to a signature, update the list in `wada/docs/reference.md`.

## Change the colors and combinations

Do not edit the files in `wada/data/`, because they are generated.

1. Edit the lists in `source/`: `colors.txt`, `combinations.txt`, `months.txt` and `months_colors.txt`.
   `corrections.txt` has the colors that replace those of the dataset, and `picks.json` has the [picks](wada/docs/picks.md).
2. Run `python -m wada.build`. It stops and names the lines to correct if anything is wrong.
   `python -m wada.build picks` rebuilds only the picks.
3. After a change to `combinations.txt`, or to how colormaps are made, also run `python -m wada.build joined`. It takes
   about two minutes and stores the map with a border of each combination, so that nobody has to wait for it.

## Add a named map

```
from wada.build import add_map
add_map("name", colors, type="sequential", source="where it comes from")
```

Give the low values first. The map is written to `wada/data/maps.json`. It is refused if it breaks a check of its type, so
repair it first with `wada.optimize(colors, type)`. Its color bar is drawn in `wada/docs/bars/`.
Then add a row for it to the table in `wada/docs/heatmaps.md`.

## Trials and use cases

The repository on GitHub has only the parts of `analysis/` that the guides show, and no `usecases/`. The rest of these folders
stays on the author's computer, because it is large and includes data from other sources.

- `trials/` has plotting jobs from different fields for agents to solve, with the data ready. Use them to see whether a
  change to the library or its guides helps: `trials/README.md` explains how.
- `usecases/` has 18 simple graphs with the call that colors each one. `python usecases/run.py` tests the library on them.
- `judging/` has the blind trials behind the limits for lines, the kinds of set and the order of `suggest()`.
- `analysis/` has scripts that draw the figures behind design decisions.
