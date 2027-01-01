"""Many groups, of which only some lie next to each other, such as clusters of cells or regions of a map.

No palette holds 28 colors that are all easy to tell apart. But a reader compares a group mostly with those around
it, so only these need the full distance. The others may come closer to each other, as long as they are not alike.
"""
import numpy as np

NEAR = .04          # touching(): how far apart two groups may lie, as a share of the plot
SHARE = .02         # ... and how many points of each must be that near, as a share of the smaller group, as strays do not count
POINTS = 2000       # ... among at most this many points of each group


def read(touching):
    """{name: [names]} both ways, from {name: the names it touches}, pairs of names, or a palette."""
    if hasattr(touching, "touching"):
        touching = touching.touching
    one = isinstance(touching, str) or not hasattr(touching, "__iter__")
    pairs = None if one else [(a, b) for a, others in touching.items() for b in ([others] if isinstance(others, str) else others)
                              ] if isinstance(touching, dict) else list(touching)
    if one or any(isinstance(p, str) or len(p) != 2 for p in pairs):
        raise ValueError('touching says which groups lie next to each other, as pairs, [("T cells", "NK cells"), ...], or as '
                         '{"T cells": ["NK cells"], ...}; touching(x, y, labels) finds them from the points')
    out = {str(a): [] for a in touching} if isinstance(touching, dict) else {}
    for a, b in pairs:
        a, b = str(a), str(b)
        if a == b:
            raise ValueError(f"touching pairs {a!r} with itself")
        for k, other in ((a, b), (b, a)):
            if other not in out.setdefault(k, []):
                out[k].append(other)
    return out


def is_eased(touching, a, b):
    """Whether two names may have colors closer than the full distance: both are named in `touching`, and not as
    neighbors. A name that is not in it stays clear of all."""
    return a != b and a in touching and b in touching and b not in touching[a]


def eased(labels, touching):
    """is_eased() for every two labels, as a table. An unknown name in `touching` is an error."""
    touching, labels = read(touching), list(map(str, labels))
    if stray := [k for k in touching if k not in labels]:
        raise ValueError(f"touching names {stray[0]!r}, which is not among the colors: {', '.join(labels[:8])}"
                         f"{', ...' if len(labels) > 8 else ''}")
    return np.array([[is_eased(touching, a, b) for b in labels] for a in labels])


def _near(tree, box, points, near, enough):
    """Whether at least `enough` of the points lie that near to a point of the tree. Only those in its box, widened by `near`, can."""
    inside = points[((points >= box[0] - near) & (points <= box[1] + near)).all(1)]
    return len(inside) >= enough and np.isfinite(tree.query(inside, distance_upper_bound=near)[0]).sum() >= enough


def touching(x, y, labels, near=NEAR):
    """Which groups of points lie next to each other in a plot, for palette() and check().

        near = wada.touching(x, y, cluster)                  # {"T cells": ["NK cells", ...], ...}
        p = wada.palette(list(near), touching=near, use="areas")

    x, y, labels    one for each point. For a map of regions, the middle of every cell of a fine grid
    near            how close counts, as a share of the plot's width and height

    Groups touch when enough points of one lie that near to the other; a few strays do not count.
    """
    from scipy.spatial import cKDTree
    x, y, labels = (np.ravel(np.asarray(a)) for a in (x, y, labels))
    if not len(x) == len(y) == len(labels):
        raise ValueError(f"x, y and labels need one value for each point, not {len(x)}, {len(y)} and {len(labels)}")
    xy = np.column_stack([x, y]).astype(float)
    keep = np.isfinite(xy).all(1)
    xy, labels = xy[keep], labels[keep].astype(str)
    if not len(xy):
        raise ValueError("there are no points")
    low, high = np.percentile(xy, [.5, 99.5], axis=0)
    xy = xy / np.where(high > low, high - low, 1)
    rng, groups = np.random.default_rng(0), {}
    for name in dict.fromkeys(labels.tolist()):
        mine = xy[labels == name]
        groups[name] = mine if len(mine) <= POINTS else rng.choice(mine, POINTS, replace=False)
    trees = {k: cKDTree(v) for k, v in groups.items()}
    boxes = {k: (v.min(0), v.max(0)) for k, v in groups.items()}
    out, names = {k: [] for k in groups}, list(groups)
    for i, a in enumerate(names):
        for b in names[:i]:
            least = min(len(groups[a]), len(groups[b]))
            enough = max(SHARE * least, min(3, least))
            if all(_near(trees[k], boxes[k], groups[m], near, enough) for k, m in ((a, b), (b, a))):      # on both sides: one stray can be near many points
                out[a].append(b)
                out[b].append(a)
    return out
