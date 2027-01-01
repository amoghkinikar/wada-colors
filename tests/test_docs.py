"""The guides stay true: their examples run, signatures and limits match the code, links lead somewhere, and AGENTS.md
stays short enough for agents to follow."""
import ast
import inspect
import os
import re
import sys
import tempfile
import warnings
from pathlib import Path

sys.path.insert(0, ".")
import numpy as np  # noqa: E402
import wada  # noqa: E402
from wada.color import distance, hex_to_lab  # noqa: E402

ROOT = Path(__file__).parent.parent
PAGES = {p.name: p for p in sorted((ROOT / "wada" / "docs").glob("*.md"))}
GUIDES = {"README.md": ROOT / "README.md", "AGENTS.md": ROOT / "AGENTS.md", "CONTRIBUTING.md": ROOT / "CONTRIBUTING.md", **PAGES}


def _text(name):
    return GUIDES[name].read_text(encoding="utf-8")


FENCED = re.compile(r"^```(\w*)\n(.*?)^```$", re.S | re.M)


def _blocks(name, kind="python"):
    return [code for language, code in FENCED.findall(_text(name)) if language == kind]


def _data():
    """What the examples assume: a figure, and data under the names that they use."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    import numpy as np
    rng = np.random.default_rng(0)
    at = np.array([(i % 5, i // 5) for i in range(15)], float).repeat(60, 0) + rng.uniform(-.42, .42, (900, 2))
    fig, ax = plt.subplots()
    old_fig, old = plt.subplots()
    for i, (name, c) in enumerate({"Control": "tab:blue", "Drug A": "tab:green", "Drug B": "tab:red"}.items()):
        old.plot([0, 1], [i, i + 1], color=c, label=name)
        old.fill_between([0, 1], [i, i + 1], [i + .5, i + 1.5], color=c, alpha=.2)
    old.legend()
    return dict(wada=wada, np=np, plt=plt, old_fig=old_fig, fig=fig, ax=ax, axes=plt.subplots(1, 3)[1], x=at[:, 0], y=at[:, 1],
                cluster=np.repeat([f"c{i}" for i in range(15)], 60), z=rng.random((8, 8)), z1=rng.random((4, 5)),
                z2=rng.random((6, 3)), z3=rng.random((5, 5)), change=rng.normal(0, 2.5, (30, 30)), height=rng.normal(0, 90, (30, 30)),
                phase=rng.uniform(0, 2 * np.pi, (8, 8)), amplitude=rng.uniform(0, 1, (8, 8)), rain=np.where(rng.random((40, 40)) < .3, 0, rng.lognormal(1, 1.5, (40, 40))),
                temperatures=[10, 30, 50, 70], bias=np.linspace(-1, 1, 9), curves={T: np.linspace(0, T, 9) for T in (10, 30, 50, 70)})


def _run(name, quiet=False):
    """Run every example of a guide, one after another. quiet=True: none may warn."""
    here, space = os.getcwd(), _data()
    with tempfile.TemporaryDirectory() as work, warnings.catch_warnings():
        warnings.simplefilter("error" if quiet else "ignore", UserWarning)
        os.chdir(work)
        space["plt"].imsave("beach.jpg", np.linspace([[0, .5, .6]], [[.9, .8, .5]], 80) * np.random.default_rng(0).uniform(.7, 1, (80, 90, 1)))
        try:
            for code in _blocks(name):
                try:
                    exec(compile(code, name, "exec"), space)
                except Exception as e:
                    raise AssertionError(f"{name}: {type(e).__name__}: {e}\n{code}") from e
        finally:
            os.chdir(here)
            space["plt"].close("all")
    return space


def _said(name, code):
    """The value that a comment in a guide gives for a line of code."""
    return ast.literal_eval(re.search(rf"^{re.escape(code)} +# (.+)$", _text(name), re.M)[1])


def test_readme_runs():
    space = _run("README.md")
    said = _blocks("README.md", "")[-1].splitlines()              # the report it shows is the real one
    assert said == str(wada.check(space["parties"], use="lines")).splitlines()[:len(said)]


def test_agents_runs():
    assert not _run("AGENTS.md", quiet=True)["fixed"].broken


def test_recipes_run():
    space = _run("recipes.md", quiet=True)
    assert all(wada.check(space["fixed"]["white"], use="lines").values())
    assert all(wada.check(space["states"], use="areas").values()) and len(space["states"]) == 10
    assert all(wada.check(space["groups"], use="areas").values())
    assert all(wada.check(space["status"], use="lines").values()) and not space["done"].broken
    assert space["closest"].names == ["Blue", "Yellow Orange", "White", "Deep Slate Green"] and list(space["pair"].combinations) == [140]


def test_palettes_runs():
    _run("palettes.md")


def test_own_colors_runs():
    space = _run("own-colors.md")
    assert _blocks("own-colors.md", "")[0].strip() == str(wada.check(space["parties"], use="lines")).strip()
    said = dict(re.findall(r'"([\w ]+)": "(#\w{6})"', re.search(r'^fixed\["#191919"\] .*$', _text("own-colors.md"), re.M).group()))
    now = space["fixed"]["#191919"]                                       # the last digit can differ from computer to computer
    assert len(said) == 3 and all(distance(*hex_to_lab([h, now[name]])) < .01 for name, h in said.items()), (said, now)
    assert not space["done"].broken
    p, one = space["p"], space["one"]
    for code, now in (('p = wada.match(ours, use="lines")', dict(p)), ("p.names", p.names), ("p.moved", p.moved),
                      ("one.combinations", one.combinations)):
        assert _said("own-colors.md", code) == now, (code, now)


def test_heatmaps_runs():
    _run("heatmaps.md")


def test_colormaps_runs():
    assert _run("colormaps.md")["two"].turns == 2


def test_other_pages_run():
    for name in set(PAGES) - {"recipes.md", "palettes.md", "own-colors.md", "heatmaps.md", "colormaps.md"}:
        _run(name)


def _signature(name):
    obj = getattr(wada, name)
    try:
        sig = inspect.signature(obj)
    except (TypeError, ValueError):
        return f"{name}(name)"                                    # wada.color: a module you can call
    return f"{name}{sig.replace(parameters=[p for p in sig.parameters.values() if not p.name.startswith('_')])}"


def test_signatures_match():
    listed = [line for line in _blocks("reference.md", "text")[0].splitlines() if line.strip()]
    public = [n for n in wada.__all__ if callable(getattr(wada, n)) and not inspect.isclass(getattr(wada, n))]
    assert [line.split("(")[0] for line in listed] == sorted(public), "the list of functions is out of date"
    for line in listed:
        assert line == _signature(line.split("(")[0]), f"reference.md: {line}\n    code: {_signature(line.split('(')[0])}"
    purposes = _text("reference.md").split("```text")[0]
    assert set(re.findall(r"`(\w+)`", purposes)) >= set(public), set(public) - set(re.findall(r"`(\w+)`", purposes))


def test_limits_match():
    """wada.LIMITS and the tables in methods.md say the same."""
    L, page = wada.LIMITS, _text("methods.md")
    values = {"apart": (.14, "0.14"), "apart for color-blind readers": (.09, "0.09"), "apart in grey": (.07, "7 L*"), "not touching": (.5, "half"),
              "stand out from the page": (.03, "0.03"), "readable as lines": (1.5, "1.5 on a light page, 2 on a dark one"),
              "readable as text": (4.5, "4.5"), "seen on the heatmap": (.2, "a fifth"), "lightness range": (.25, "25 L*"),
              "lightness direction": (.03, "3 L*"), "constant lightness": (.03, "3 L*"), "neutral middle": (.12, "0.12"), "even rate": (2, "from 0.3 to 2 times"),
              "distinct": (.05, "0.05"), "no seam": (.02, "0.02"), "clear border": (.10, "0.10")}
    assert set(L) == set(values) and L["readable as lines"]["on a dark page"] == 2 and L["even rate"]["at least"] == .3
    for rule, (value, words) in values.items():
        assert L[rule]["value"] == value and any(line.startswith(f"| {rule}") and words in line for line in page.splitlines()), rule


def test_named_maps_listed():
    """Each has a row in the table, with a color bar that shows the map as it is now."""
    from matplotlib.image import imread
    from wada.build import BARS
    for name, cmap in wada.maps.items():
        assert f"| `{name}` | ![{name}](bars/{name}.png) | {cmap.type} |" in _text("heatmaps.md"), name
        bar = imread(BARS / f"{name}.png")[0, :, :3]
        assert abs(bar - cmap(np.linspace(0, 1, len(bar)))[:, :3]).max() < .02, f"python -m wada.build bars: {name} has changed"
    assert {f.stem for f in BARS.iterdir()} == set(wada.maps)

    def steps(name):                                                # as many bins as heatmap() accepts without a warning
        for n in range(12, 2, -1):
            with warnings.catch_warnings(record=True) as said:
                warnings.simplefilter("always")
                wada.heatmap(np.linspace(0, n, 50), bins=list(range(n + 1)), cmap=name, background="black")
            if not any("too close" in str(w.message) for w in said):
                return n
    shown = {name: steps(name) for name, cmap in wada.maps.items() if cmap.type == "sequential"}
    assert {shown.pop(name) for name in ("opal", "winter_sky", "reef", "foxglove", "verdigris")} == {4}
    assert "Only `opal`, `winter_sky`, `reef`, `foxglove` and `verdigris` show 4" in _text("heatmaps.md")
    assert min(shown.values()) == 5 and max(shown.values()) == 7 and shown["marigold"] == shown["peony"] == 5, shown
    assert "show 5 to 7 steps" in _text("heatmaps.md") and 5 <= steps("viridis") <= 7


def _anchors(text):
    """The places that a link can lead to: GitHub's names for the headings."""
    heads = re.findall(r"^#+ (.+)$", FENCED.sub("", text), re.M)
    return {re.sub(r"[^\w\- ]", "", h.lower()).replace(" ", "-") for h in heads}


def test_links_lead_somewhere():
    for name, file in GUIDES.items():
        for link in re.findall(r"\]\(([^)]+)\)", re.sub(r"`[^`\n]*`(?!\])", "", FENCED.sub("", _text(name)))):
            if link.startswith("http"):
                continue
            path, _, place = link.partition("#")
            to = (file.parent / path).resolve() if path else file
            folder = to.relative_to(ROOT.resolve()).parts[:1]
            if folder in (("examples",), ("analysis",)) and not (ROOT / folder[0]).exists():      # left out of source archives
                continue
            assert to.exists(), f"{name}: {link}"
            assert not place or place in _anchors(to.read_text(encoding="utf-8")), f"{name}: no heading for {link}"


def test_agents_stays_short():
    """Agents follow a short file better, and some stop reading: Codex at 32 KiB. Details go on a page in wada/docs."""
    text = _text("AGENTS.md")
    assert text.count("\n") <= 150, f"{text.count(chr(10))} lines: move details to a page in wada/docs"
    assert len(text.encode()) <= 12_000, f"{len(text.encode())} bytes: move details to a page in wada/docs"
    for name, text in GUIDES.items():
        longest = max(len(line) for line in text.read_text(encoding="utf-8").splitlines())
        assert longest <= 420, f"{name}: a line of {longest} characters"


def test_pages_are_found():
    """Each page is named in both entry files and in the docstring that agents in other projects read."""
    for page in PAGES:
        assert f"wada/docs/{page}" in _text("README.md"), page
        assert f"wada/docs/{page}" in _text("AGENTS.md"), page
        if page not in ("wada-sets.md", "methods.md"):
            assert page in wada.__doc__, page
    assert str(ROOT / "wada" / "docs") in wada.__doc__
    assert '"docs/*.md"' in (ROOT / "pyproject.toml").read_text(encoding="utf-8")


if __name__ == "__main__":
    for name, test in list(globals().items()):
        if name.startswith("test_"):
            test()
            print("ok  ", name)
