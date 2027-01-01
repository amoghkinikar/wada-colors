"""examples/color_space.html has the color math of wada once more, in JavaScript. Node runs it here, and the answers are compared."""
import json
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

import matplotlib as mpl
import numpy as np

ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(ROOT))
import wada
from wada import colormaps as m
from wada.color import rgb_to_cam, rgb_to_lab

PAGE = ROOT / "examples" / "color_space.template.html"       # not in a source archive, see .gitattributes
RUN = """
const maps = JSON.parse(require("fs").readFileSync(process.argv[2])), out = {};
for (const [name, {rgb, type}] of Object.entries(maps)) {
  const lab = rgb.map(rgbToLab), closed = type == "cyclic", sampled = resample(lab, 64), points = fit(sampled, closed), t = performance.now();
  const made = build(points, {closed, straight: type == "sequential"}), took = performance.now() - t, c = made.lab.map(labToRgb);
  out[name] = {type: typeOf(rgb), check: check(rgb, type), lab: lab[77], cam: camOfLinear(rgb[77].map(linear)), uneven: uneven(rgb), bend: bend(rgb),
               made: {check: check(c, type), uneven: uneven(c), bend: bend(c), rgb: c, count: points.length, took, at: made.at}};
}
console.log(JSON.stringify(out));
"""


def _answers(maps):
    """What the page says about these maps, {name: (N, 3) from 0 to 1}, or None without Node or the page."""
    if not (node := shutil.which("node")) or not PAGE.exists():
        return None
    script = re.search(r'<script id="math">(.*?)</script>', PAGE.read_text(encoding="utf-8"), re.S)[1]
    with tempfile.TemporaryDirectory() as work:
        file, data = Path(work) / "run.js", Path(work) / "maps.json"
        file.write_text(script + RUN, encoding="utf-8")
        data.write_text(json.dumps({k: {"rgb": v.tolist(), "type": t} for k, (v, t) in maps.items()}), encoding="utf-8")
        done = subprocess.run([node, str(file), str(data)], capture_output=True, text=True, timeout=100)
    assert not done.returncode, done.stderr[-2000:]
    return json.loads(done.stdout)


def test_page_judges_as_wada():
    """Every map of wada and every smooth one of matplotlib: the same type, the same rules passed, the same numbers."""
    names = [n for n in mpl.colormaps if not n.endswith("_r") and mpl.colormaps[n].N >= 200]
    maps = {n: (m._array(n) / 255, getattr(wada.maps.get(n), "type", None) or m.type_of(m._array(n))) for n in names}
    if (said := _answers(maps)) is None:
        return print("skipped: no Node")
    for name, (rgb, type) in maps.items():
        got = said[name]
        assert got["type"] == m.type_of(rgb * 255), name
        assert got["check"] == dict(wada.check(rgb, type)), (name, got["check"], dict(wada.check(rgb, type)))
        assert np.allclose(got["lab"], rgb_to_lab(rgb[77] * 255), atol=1e-9) and np.allclose(got["cam"], rgb_to_cam(rgb[77] * 255), atol=1e-6), name
        assert abs(got["uneven"] - m._uneven(rgb * 255)) < 1e-6 and abs(got["bend"] - m._bend(rgb * 255)) < 1e-6, name


def test_maps_can_be_edited():
    """Each named map becomes a few points, and the map through them is close to it and passes the same checks."""
    maps = {n: (m._array(n) / 255, c.type) for n, c in wada.maps.items()}
    if (said := _answers(maps)) is None:
        return print("skipped: no Node")
    for name, (rgb, type) in maps.items():
        made = said[name]["made"]
        new = np.array(made["rgb"]) * 255
        far = np.linalg.norm(rgb_to_lab(new) - rgb_to_lab(rgb * 255), axis=1).max()
        assert far < .1 and made["count"] <= 9, (name, far, made["count"])
        assert all(wada.check(new / 255, type).values()), (name, wada.check(new / 255, type))
        if type == "sequential":
            assert made["bend"] < .5 and made["uneven"] < 1.5, (name, made["bend"], made["uneven"])


if __name__ == "__main__":
    for name, f in list(globals().items()):
        if name.startswith("test_"):
            f()
            print("ok  ", name)
