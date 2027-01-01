"""Choose, check and repair the colors of matplotlib figures, so that every reader can tell them apart.

    p = wada.palette({"A": 1, "B": 1, "Others": "quiet"}, use="areas")     colors for named things: p["A"]
    shade = wada.sweep(values)                                             lines with an order: shade(value)
    ax.imshow(z, **wada.heatmap(z, center=0))                              values as color
    wada.tint(color), wada.text_color(fill)                                paler states, and text on a fill
    wada.check(colors), wada.optimize(colors)                              what fails, and the repair; also for a figure
    wada.from_photo("beach.jpg")                                           a colormap from the colors of a photo
    wada.palette_from_photo("beach.jpg", 6)                                colors for groups from a photo
    wada.channels({"DNA": a, "Actin": b})                                  merged channels of a microscope or telescope
    wada.match(colors)                                                     the closest of Wada's own colors or combinations
    wada.preview(fig).savefig("check.png")                                 the figure as color-blind readers see it

Say what the colors are for: use="areas" for fills, "lines", "text" or "guides". Put every color of a figure in one plan,
also greys and black. A figure is done when every rule in wada.check(fig) passes and you have looked at the preview.

The guide is in <docs>
    recipes.md      code for common figures: start here
    palettes.md     named things          own-colors.md   colors and figures that you already have
    heatmaps.md     values as color       colormaps.md    making and repairing colormaps, cyclic maps
    gallery.md      every named colormap on the same picture
    combinations.md, months.md, picks.md            pictures of all sets of colors, with their numbers
    warnings.md     what to do for each message           reference.md    every function, and what it returns
"""
__version__ = "0.1.0"           # before the imports, as palette() writes it in its files
from pathlib import Path as _Path

from .library import (Combination, color, colors, combinations, distinct, find,
                      get, join, maps, months, picks, show, use)
from .colormaps import check, colormap, optimize
from .compose import suggest
from .sweep import sweep
from .palette import palette
from .heatmap import heatmap
from .legend import legend
from .insert import insert
from .match import match
from .limits import LIMITS
from .preview import preview
from .export import export
from .channels import channels
from .photo import from_photo, palette_from_photo
from .sets import lightness, text_color, tint
from .touching import touching
from .feel import feel


def _callable_color_module():
    """`wada.color("Scarlet")` gives a hex code, and `wada.color` is also the module of color math,
    so `wada.color.see_as` and `from wada import color` work as well."""
    import sys
    import types
    from . import library

    class ColorModule(types.ModuleType):
        def __call__(self, name):
            return library.color(name)

    module = sys.modules[__name__ + ".color"]
    module.__class__ = ColorModule
    return module


color = _callable_color_module()
__doc__ = __doc__.replace("<docs>", str(_Path(__file__).parent / "docs"))        # so that an agent in another project finds it

__all__ = ["LIMITS", "Combination", "channels", "check", "color", "colormap", "colors", "combinations", "distinct", "export", "feel",
           "find", "from_photo", "get", "heatmap", "insert", "join", "legend", "lightness", "maps", "match", "months", "optimize", "palette", "palette_from_photo", "picks", "preview",
           "show", "suggest", "sweep", "text_color", "tint", "touching", "use"]
