"""export(): each file is read back as the program that it is for would read it."""
import json
import re
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, ".")
import numpy as np  # noqa: E402
from wada.export import KINDS, export  # noqa: E402
import wada  # noqa: E402
from wada import colormaps as m  # noqa: E402

WORK = Path(tempfile.mkdtemp())
REEF = m._array("reef").round()


def _error(call):
    try:
        call()
    except ValueError as e:
        return str(e)
    raise AssertionError("no error")


def test_maps():
    raw = export("reef", WORK / "reef.lut").read_bytes()
    assert len(raw) == 768 and np.array_equal(np.frombuffer(raw, np.uint8).reshape(3, 256).T, REEF)
    raw = export("reef", WORK / "reef.pal").read_bytes()
    assert raw[:4] == b"RIFF" and raw[8:16] == b"PAL data" and np.frombuffer(raw[4:8], "<u4")[0] == len(raw) - 8
    assert np.array_equal(np.frombuffer(raw[24:], np.uint8).reshape(256, 4)[:, :3], REEF)
    lines = export("reef", WORK / "Reef", kind="gwyddion").read_text().splitlines()
    rows = np.array([list(map(float, x.split())) for x in lines[1:]])
    assert lines[0] == "Gwyddion resource GwyGradient" and rows.shape == (256, 5) and rows[0, 0] == 0 and rows[-1, 0] == 1
    assert np.allclose(rows[:, 1:4] * 255, m._array("reef"), atol=.001) and (rows[:, 4] == 1).all()
    assert np.allclose(np.loadtxt(export("reef", WORK / "reef.csv"), delimiter=",") * 255, m._array("reef"), atol=.01)
    text = export("reef", WORK / "my_reef.tex").read_text()
    assert text.startswith("\\pgfplotsset{colormap={my-reef}{") and text.count("rgb255=(") == 256 and text.count("{") == text.count("}")
    assert export("reef", WORK / "reef.gpl").read_text().startswith("GIMP Palette\nName: reef\n")


def test_values_for_paraview():
    read = lambda what: json.loads(export(what, WORK / "a.json").read_text())[0]
    points = np.reshape(read("reef")["RGBPoints"], (-1, 4))
    assert points.shape == (256, 4) and points[[0, -1], 0].tolist() == [0, 1] and points[:, 1:].max() <= 1
    look = wada.join({-450: ("alpenglow", 0, .75), 0: ("grove", 1, .2), 850: ("snowline", .3, 1), 2200: None})
    points = np.reshape(read(look)["RGBPoints"], (-1, 4))
    assert points[[0, -1], 0].tolist() == [-450, 2200] and (np.diff(points[:, 0]) > 0).all()
    assert np.reshape(read(wada.heatmap(np.arange(1, 1001.), log=True))["RGBPoints"], (-1, 4))[0, 0] > 0


def test_named_colors():
    p = wada.palette({"Treated": 1, "Drug_A (5%)": 1}, use="areas", room=0)
    text = export(p, WORK / "p.tex").read_text()
    assert re.findall(r"\\definecolor\{(.*?)\}\{HTML\}\{(.{6})\}", text) == [
        ("Treated", p["Treated"][1:].upper()), ("Drug-A -5", p["Drug_A (5%)"][1:].upper())]
    assert "Treated" in export(p, WORK / "p.gpl").read_text() and "GIMP" in export(wada.get(1), WORK / "c.gpl").read_text()
    assert export({"A": "Scarlet"}, WORK / "p.csv").read_text().startswith('"A",0.')
    assert "not separate colors" in _error(lambda: export(p, WORK / "p.lut"))


def test_errors():
    said = _error(lambda: export("reef", WORK / "reef.xyz"))
    assert all(k in said for k in KINDS)


if __name__ == "__main__":
    for name, test in list(globals().items()):
        if name.startswith("test_"):
            test()
            print("ok  ", name)
