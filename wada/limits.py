"""The limits by which check() and optimize() judge, and the same as data, with their sources: wada.LIMITS.

Each is the least that a reader needs. What the functions that choose colors ask for beyond that is in aims.py.
The checks divide what they measure by its limit, so a margin of 1 is just enough and 2 is twice the limit.
"""
from . import color

VISIONS = color.VISIONS[:3]      # typical vision and both kinds of red-green blindness. Blue-yellow blindness is far
                                 # rarer: a limit for it would fail good palettes, such as Tol's bright one, for almost
                                 # nobody

# Separate colors, by the distance between look() colors
DISTINCT = .14                   # two colors, typical vision
DISTINCT_CVD = .09               # two colors, each kind of red-green blindness
MARK = None                      # lines are compared by the same weights as fills, see color.LOOK
FROM_PAGE = .03                  # a fill, an axis or a gridline and the page
EASED = .5                       # touching=: two groups that do not touch keep this share of the distance
GREY = .07                       # grey=True: lightness alone; grey=2 asks for twice as much
# ... and by their contrast with the page
LINE_CONTRAST = 1.495            # 1.5, but matplotlib's lightgrey, common for lines in the background, has 1.496
LINE_CONTRAST_DARK = 2
TEXT_CONTRAST = 4.5
LOST = .2                        # a mark on a heatmap may look like the cells beneath it along this share of its length

# Colormaps
LIGHT_RANGE = .25                # from the darkest to the palest color of a one-way or a two-sided map
LEVEL = .03                      # how much the lightness of an isoluminant map may vary
UNSEEN = .03                     # lightness may dip by this much on its way
MIDDLE = .15                     # how far from its middle a two-sided map may turn
NEUTRAL = .12                    # how strong its color may be there
FASTEST, SLOWEST = 2, .3         # the rate of color change, as a multiple of its mean
ALIKE = .05                      # two places that are a fifth of the map apart
SEAM = .02                       # the ends of a cyclic map
JUMP = .10                       # the border between two joined maps

_LAB = "OKLab with lightness on the CIE L* scale from 0 to 1"
_SCALE = f"look units: {_LAB} and both color axes doubled, so that hue and strength count as much as they are seen"
_LOOK = "our own look at pictures"

LIMITS = {
    "apart": {
        "value": DISTINCT, "unit": _SCALE,
        "meaning": "two colors can be told apart: two just-noticeable steps for dots of 10 pixels read at 40 cm",
        "source": "the model for dots in Szafir 2018, https://par.nsf.gov/servlets/purl/10074616",
        "oklab_x100": (7, 12),
        "note": "in OKLab x100, 7 for a difference in hue or strength, 12 for one in lightness"},
    "apart for color-blind readers": {
        "value": DISTINCT_CVD, "unit": _SCALE,
        "meaning": "the same for deuteranopia and protanopia, each at full strength",
        "source": "our own comparison of known palettes: the pairs that people warn about end at 0.086, and the closest pairs "
                  "in palettes made for color-blind readers begin at 0.093. The simulation is by Machado et al. 2009, "
                  "https://www.inf.ufrgs.br/~oliveira/pubs_files/CVD_Simulation/CVD_Simulation.html",
        "oklab_x100": (4.5, 7.8),
        "note": "Okabe-Ito, IBM, Petroff's three palettes and Tol's bright, vibrant and muted ones keep this distance"},
    "apart in grey": {
        "value": GREY, "unit": "lightness, CIE L* from 0 to 1 (0.07 is 7 L*)",
        "meaning": "grey=True: colors differ in lightness alone, for black-and-white print; grey=2 doubles it",
        "source": "one just-noticeable step in lightness, from the same model as \"apart\""},
    "not touching": {
        "value": EASED, "unit": "share of the \"apart\" limits",
        "meaning": "touching=: two groups that do not lie next to each other keep this share of the distance, so labels are needed",
        "source": "our own choice; for typical vision one just-noticeable step"},
    "stand out from the page": {
        "value": FROM_PAGE, "unit": _SCALE,
        "meaning": "use=\"areas\" and use=\"guides\": a fill, an axis or a gridline can be seen on the page",
        "source": f"{_LOOK}: #f5f5f5, at 0.035, can be seen on white, and #fafafa, at 0.017, cannot"},
    "readable as lines": {
        "value": 1.5, "on a dark page": LINE_CONTRAST_DARK, "unit": "WCAG contrast ratio with the page",
        "meaning": "thin lines and small markers can be seen on the page; contrast= replaces it",
        "source": "one reader saw every line of 1 to 1.5 pt easily from 1.5 on white and from 2 on #191919. Readers of scatter "
                  "plots also became slower for dots lighter than L* 84.6, which is 1.5 on white: Petroff 2021, "
                  "https://arxiv.org/abs/2107.02270. WCAG 2.1, 1.4.11, asks 3 on any page: contrast=3"},
    "readable as text": {
        "value": TEXT_CONTRAST, "unit": "WCAG contrast ratio with the page",
        "meaning": "text can be read on the page; also what text_color() checks",
        "source": "WCAG 2.1, 1.4.3, https://www.w3.org/WAI/WCAG21/Understanding/contrast-minimum.html"},
    "seen on the heatmap": {
        "value": LOST, "unit": "share of a mark's length",
        "meaning": "in a figure: at most this much of a line, a dot's edge or a contour looks like the cells beneath it",
        "source": _LOOK},
    "lightness range": {
        "value": LIGHT_RANGE, "unit": "lightness, CIE L* from 0 to 1",
        "meaning": "one-way and two-sided maps: shapes and fine detail are seen by lightness",
        "source": "our own choice"},
    "constant lightness": {
        "value": LEVEL, "unit": "lightness, CIE L* from 0 to 1",
        "meaning": "isoluminant maps: lightness stays the same, so that only the hue follows the values",
        "source": f"{_LOOK}: a dip of 0.03 begins to show in a grey map"},
    "lightness direction": {
        "value": UNSEEN, "unit": "lightness, CIE L* from 0 to 1",
        "meaning": "lightness runs one way, or turns once near the middle of a two-sided map and at most twice on a "
                   "circle; a dip may be this large",
        "source": f"{_LOOK}: a dip of 0.03 begins to show in a grey map"},
    "neutral middle": {
        "value": NEUTRAL, "unit": f"color strength: chroma in {_LAB}",
        "meaning": "a two-sided map has little color in its middle, so that the middle value belongs to neither side",
        "source": "our own measurement: the pale yellow of ColorBrewer's RdYlGn and Spectral has 0.08, the most of 25 common "
                  "two-sided maps is 0.09, and the greens in the middle of rainbow and jet have 0.15 and 0.21"},
    "even rate": {
        "value": FASTEST, "at least": SLOWEST, "unit": "rate of color change as a multiple of its mean",
        "meaning": "a sixteenth of the map changes at most this fast, which would look like an edge, and an eighth at least "
                   "that fast, as a flat stretch looks like a ring",
        "source": f"{_LOOK}: at twice the mean an edge was soft, at 2.5 times it was clear; a ring was clear from 0.3 downward"},
    "distinct": {
        "value": ALIKE, "unit": _LAB,
        "meaning": "two places a fifth of the map apart differ, for each kind of vision; also the two sides of a joined map",
        "source": "our own choice. Of ColorBrewer's two-sided maps it fails the three that ColorBrewer does not call safe for "
                  "color-blind readers, https://raw.githubusercontent.com/axismaps/colorbrewer/master/colorbrewer_schemes.js"},
    "no seam": {
        "value": SEAM, "unit": _LAB,
        "meaning": "a cyclic map ends in the color it starts with",
        "source": "our own choice"},
    "clear border": {
        "value": JUMP, "unit": _LAB,
        "meaning": "the two sides of a joined map are this far apart where they meet",
        "source": "our own choice"},
}
