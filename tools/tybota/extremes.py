"""Put nodes on extremes without changing the outline (pure Python, runs inside or outside Glyphs).

The tybota command only reports and previews; writing to a font is done by the caller.

A path is a list of nodes [x, y, t, smooth] with t in 'o' (offcurve), 'c' (curve), 'l' (line),
in Glyphs order (a curve node is preceded by its two offcurves). Closed paths only.

For every missing extreme:
- if the nearer end of the segment is a smooth node between two curves, and that node is not
  itself on an extreme, the node is moved onto the extreme (the designer's way on the italic c):
  the far side is split exactly, the near side is refitted with fixed tangents;
- otherwise a node is added at the extreme (exact split).
"""
import math

TOL = 0.5        # ignore extremes that overshoot the segment ends by less than this
FIT_MAX = 1.5    # largest allowed deviation of a refitted curve, in units


def cub(p0, p1, p2, p3, t):
    s = 1 - t
    return (s**3 * p0[0] + 3 * s * s * t * p1[0] + 3 * s * t * t * p2[0] + t**3 * p3[0],
            s**3 * p0[1] + 3 * s * s * t * p1[1] + 3 * s * t * t * p2[1] + t**3 * p3[1])


def dcub(p0, p1, p2, p3, t):
    s = 1 - t
    return (3 * s * s * (p1[0] - p0[0]) + 6 * s * t * (p2[0] - p1[0]) + 3 * t * t * (p3[0] - p2[0]),
            3 * s * s * (p1[1] - p0[1]) + 6 * s * t * (p2[1] - p1[1]) + 3 * t * t * (p3[1] - p2[1]))


def split(p0, p1, p2, p3, t):
    lerp = lambda a, b: (a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t)
    a, b, c = lerp(p0, p1), lerp(p1, p2), lerp(p2, p3)
    d, e = lerp(a, b), lerp(b, c)
    f = lerp(d, e)
    return (p0, a, d, f), (f, e, c, p3)


def droots(a, b, c, d):
    A = -a + 3 * b - 3 * c + d
    B = 2 * (a - 2 * b + c)
    C = b - a
    if abs(A) < 1e-9:
        return [-C / B] if abs(B) > 1e-9 else []
    disc = B * B - 4 * A * C
    if disc < 0:
        return []
    s = math.sqrt(disc)
    return [(-B + s) / (2 * A), (-B - s) / (2 * A)]


def unit(v):
    l = math.hypot(*v)
    return (v[0] / l, v[1] / l) if l > 1e-9 else None


def segments(nodes):
    """[(end index, (p0,p1,p2,p3))] for the curve segments of a closed path."""
    n = len(nodes)
    out = []
    for i, nd in enumerate(nodes):
        if nd[2] == 'c':
            pts = [tuple(nodes[(i - k) % n][:2]) for k in (3, 2, 1, 0)]
            out.append((i, tuple(pts)))
    return out


def find_issue(nodes, skip=()):
    best = None
    for i, P in segments(nodes):
        for ax in (0, 1):
            if (P, ax) in skip:
                continue
            v = [p[ax] for p in P]
            for t in droots(*v):
                if 0.001 < t < 0.999:
                    e = cub(*P, t)[ax]
                    if (e - v[0]) * (e - v[3]) > 0:
                        over = min(abs(e - v[0]), abs(e - v[3]))
                        if over >= TOL and (best is None or over > best[3]):
                            best = (i, ax, t, over)
    return best


def is_extreme_node(nodes, j):
    n = len(nodes)
    p = nodes[j]
    for k in ((j - 1) % n, (j + 1) % n):
        h = nodes[k]
        if h[2] == 'o':
            if abs(h[0] - p[0]) < 0.5 or abs(h[1] - p[1]) < 0.5:
                return True
    return False


def fit(samples, A, tA, E, tE):
    """Cubic from A to E with fixed unit tangents, least squares to samples (Schneider)."""
    d = [0.0]
    for k in range(1, len(samples)):
        d.append(d[-1] + math.dist(samples[k], samples[k - 1]))
    us = [x / d[-1] for x in d]
    best = None
    for it in range(6):
        C11 = C12 = C22 = X1 = X2 = 0.0
        for P, u in zip(samples, us):
            s = 1 - u
            b0, b1, b2, b3 = s**3, 3 * s * s * u, 3 * s * u * u, u**3
            a1 = (tA[0] * b1, tA[1] * b1)
            a2 = (tE[0] * b2, tE[1] * b2)
            C11 += a1[0] * a1[0] + a1[1] * a1[1]
            C12 += a1[0] * a2[0] + a1[1] * a2[1]
            C22 += a2[0] * a2[0] + a2[1] * a2[1]
            r = (P[0] - (A[0] * (b0 + b1) + E[0] * (b2 + b3)), P[1] - (A[1] * (b0 + b1) + E[1] * (b2 + b3)))
            X1 += r[0] * a1[0] + r[1] * a1[1]
            X2 += r[0] * a2[0] + r[1] * a2[1]
        det = C11 * C22 - C12 * C12
        if abs(det) < 1e-9:
            return None
        al1 = (X1 * C22 - X2 * C12) / det
        al2 = (C11 * X2 - C12 * X1) / det
        if al1 <= 0 or al2 <= 0:
            return None
        Q = (A, (A[0] + tA[0] * al1, A[1] + tA[1] * al1), (E[0] + tE[0] * al2, E[1] + tE[1] * al2), E)
        err = max(math.dist(P, cub(*Q, u)) for P, u in zip(samples, us))
        if best is None or err < best[1]:
            best = (Q, err)
        # Newton reparameterisation
        nu = []
        for P, u in zip(samples, us):
            B = cub(*Q, u)
            d1 = dcub(*Q, u)
            q2 = [(3 * (Q[k + 1][0] - Q[k][0]), 3 * (Q[k + 1][1] - Q[k][1])) for k in range(3)]
            dd = (2 * ((1 - u) * (q2[1][0] - q2[0][0]) + u * (q2[2][0] - q2[1][0])),
                  2 * ((1 - u) * (q2[1][1] - q2[0][1]) + u * (q2[2][1] - q2[1][1])))
            num = (B[0] - P[0]) * d1[0] + (B[1] - P[1]) * d1[1]
            den = d1[0] ** 2 + d1[1] ** 2 + (B[0] - P[0]) * dd[0] + (B[1] - P[1]) * dd[1]
            nu.append(min(1, max(0, u - num / den)) if abs(den) > 1e-9 else u)
        us = nu
    # check against the samples by distance to the fitted curve, not by parameter
    fine = [cub(*best[0], k / 200) for k in range(201)]
    err = max(min(math.dist(P, F) for F in fine) for P in samples)
    return best[0], err


def snap(v, ax):
    """Tangent at an x-extreme is vertical (ax=0), at a y-extreme horizontal (ax=1)."""
    if ax == 0:
        return (0.0, 1.0 if v[1] > 0 else -1.0)
    return (1.0 if v[0] > 0 else -1.0, 0.0)


def fix_one(nodes, issue):
    """Return (new nodes, action, deviation)."""
    n = len(nodes)
    i, ax, t, over = issue
    P = [tuple(nodes[(i - k) % n][:2]) for k in (3, 2, 1, 0)]
    left, right = split(*P, t)
    E = left[3]
    j = i if t >= 0.5 else (i - 3) % n        # the nearer end node
    nd = nodes[j]
    movable = (nd[2] == 'c' and nd[3] and nodes[(j - 1) % n][2] == 'o' and nodes[(j + 1) % n][2] == 'o'
               and not is_extreme_node(nodes, j))
    if movable:
        if j == i:
            # far side: the following segment from j; refit [E .. j .. next] as one curve
            k = (j + 3) % n
            Q = [tuple(nodes[(j + m) % n][:2]) for m in range(4)]
            samples = [cub(*right, u / 20) for u in range(21)] + [cub(*Q, u / 20) for u in range(1, 21)]
            tE = snap(dcub(*P, t), ax)
            tB = unit((Q[2][0] - Q[3][0], Q[2][1] - Q[3][1])) or unit((Q[1][0] - Q[3][0], Q[1][1] - Q[3][1]))
            r = fit(samples, E, tE, Q[3], tB) if tB else None
            if r and r[1] <= FIT_MAX:
                F, err = r
                new = [list(x) for x in nodes]
                new[(i - 2) % n][:2] = left[1]
                new[(i - 1) % n][:2] = left[2]
                new[i][:2] = E
                new[(j + 1) % n][:2] = F[1]
                new[(j + 2) % n][:2] = F[2]
                return new, 'moved', err
        else:
            # node at segment start: refit [prev .. j .. E] as one curve, keep the right part exact
            Q = [tuple(nodes[(j - m) % n][:2]) for m in (3, 2, 1, 0)]
            samples = [cub(*Q, u / 20) for u in range(21)] + [cub(*left, u / 20) for u in range(1, 21)]
            tE = snap((-dcub(*P, t)[0], -dcub(*P, t)[1]), ax)
            tA = unit((Q[1][0] - Q[0][0], Q[1][1] - Q[0][1])) or unit((Q[2][0] - Q[0][0], Q[2][1] - Q[0][1]))
            r = fit(samples, Q[0], tA, E, tE) if tA else None
            if r and r[1] <= FIT_MAX:
                F, err = r
                new = [list(x) for x in nodes]
                new[(j - 2) % n][:2] = F[1]
                new[(j - 1) % n][:2] = F[2]
                new[j][:2] = E
                new[(i - 2) % n][:2] = right[1]
                new[(i - 1) % n][:2] = right[2]
                return new, 'moved', err
    merged = merge_flat(nodes, i, ax, t, j)
    if merged:
        return merged
    if over < ADD_MIN:
        return None, 'left', 0.0
    # add a node at the extreme
    # the segment's two offcurves (a, b) become the left handles; E and the right handles go after b
    new = [list(x) for x in nodes]
    a, b = (i - 2) % n, (i - 1) % n
    new[a] = [left[1][0], left[1][1], 'o', False]
    new[b] = [left[2][0], left[2][1], 'o', False]
    ins = [[E[0], E[1], 'c', True], [right[1][0], right[1][1], 'o', False],
           [right[2][0], right[2][1], 'o', False]]
    return new[:b + 1] + ins + new[b + 1:], 'added', 0.0


FLAT_MAX = 60    # a straight piece between two smooth curve nodes shorter than this is a slanted "flat"
FIT_MERGE = 3.0  # a merged flat spans two curves and a line, so it gets a little more room
ADD_MIN = 3.0    # do not add nodes for extremes smaller than this (serif brackets after slanting)


def merge_flat(nodes, i, ax, t, j):
    """Node j is smooth with a short line on one side and a smooth curve node at the line's other
    end: replace the two nodes by one node on the extreme (the slanted flat of an upright round)."""
    n = len(nodes)
    if n < 10 or not nodes[j][3]:
        return None
    prv, nxt = nodes[(j - 1) % n], nodes[(j + 1) % n]
    if prv[2] == 'o' and nxt[2] == 'l':
        n1, n2 = j, (j + 1) % n
    elif prv[2] != 'o' and nodes[j][2] == 'l':
        n1, n2 = (j - 1) % n, j
    else:
        return None
    a, b = nodes[n1], nodes[n2]
    if not (a[2] == 'c' and a[3] and b[2] == 'l' and b[3]):
        return None
    if nodes[(n2 + 1) % n][2] != 'o' or nodes[(n1 - 1) % n][2] != 'o':
        return None
    if math.dist(a[:2], b[:2]) > FLAT_MAX:
        return None
    if is_extreme_node(nodes, n1) or is_extreme_node(nodes, n2):
        return None
    # rotate so that n1 sits in the middle, edit without wrap-around, rotate back
    off = (n1 - n // 2) % n
    R = [list(x) for x in nodes[off:] + nodes[:off]]
    p = n // 2
    A = tuple(R[p - 3][:2]); C1 = [tuple(R[p - k][:2]) for k in (3, 2, 1, 0)]
    C2 = [tuple(R[p + 1 + k][:2]) for k in range(4)]
    B = C2[3]
    seg = [tuple(nodes[(i - k) % n][:2]) for k in (3, 2, 1, 0)]
    E = cub(*seg, t)
    d = dcub(*seg, t)
    line = [(C1[3][0] + (C2[0][0] - C1[3][0]) * k / 10, C1[3][1] + (C2[0][1] - C1[3][1]) * k / 10) for k in range(1, 10)]
    if tuple(seg) == tuple(C1):
        L, Rt = split(*C1, t)
        part2 = [cub(*Rt, u / 20) for u in range(21)] + line + [cub(*C2, u / 20) for u in range(21)]
        tB = unit((C2[2][0] - B[0], C2[2][1] - B[1]))
        r = fit(part2, E, snap(d, ax), B, tB) if tB else None
        if not r or r[1] > FIT_MERGE:
            return None
        F, err = r
        newmid = [[L[1][0], L[1][1], 'o', False], [L[2][0], L[2][1], 'o', False], [E[0], E[1], 'c', True],
                  [F[1][0], F[1][1], 'o', False], [F[2][0], F[2][1], 'o', False]]
    elif tuple(seg) == tuple(C2):
        L, Rt = split(*C2, t)
        part1 = [cub(*C1, u / 20) for u in range(21)] + line + [cub(*L, u / 20) for u in range(21)]
        tA = unit((C1[1][0] - A[0], C1[1][1] - A[1]))
        r = fit(part1, A, tA, E, snap((-d[0], -d[1]), ax)) if tA else None
        if not r or r[1] > FIT_MERGE:
            return None
        F, err = r
        newmid = [[F[1][0], F[1][1], 'o', False], [F[2][0], F[2][1], 'o', False], [E[0], E[1], 'c', True],
                  [Rt[1][0], Rt[1][1], 'o', False], [Rt[2][0], Rt[2][1], 'o', False]]
    else:
        return None
    # R[p-2..p+3] = h, h, N1, N2, h, h  ->  5 nodes
    R2 = R[:p - 2] + newmid + R[p + 4:]
    # original first node sits at R index (n - off) % n
    k0 = (n - off) % n
    if k0 >= p + 4:
        k0 -= 1
    elif k0 >= p - 2:
        k0 = p
    return R2[k0:] + R2[:k0], 'merged', err


def round_path(nodes):
    """Round to integers, keeping handles of extreme nodes exactly horizontal or vertical."""
    n = len(nodes)
    out = [[round(x), round(y), t, s] for x, y, t, s in nodes]
    for j, nd in enumerate(nodes):
        if nd[2] == 'o':
            continue
        for k in ((j - 1) % n, (j + 1) % n):
            h = nodes[k]
            if h[2] != 'o':
                continue
            if abs(h[0] - nd[0]) < 0.5:
                out[k][0] = out[j][0]
            elif abs(h[1] - nd[1]) < 0.5:
                out[k][1] = out[j][1]
    return out


def fix_path(nodes, limit=100):
    log = []
    cur = [list(x) for x in nodes]
    skip = set()
    for _ in range(limit):
        iss = find_issue(round_path(cur), skip)
        if iss is None:
            break
        nxt, action, err = fix_one(round_path(cur), iss)
        log.append((action, 'xy'[iss[1]], round(iss[3], 1), round(err, 2)))
        if nxt is None:
            skip.add(seg_key(round_path(cur), iss))
            continue
        cur = nxt
    cur = round_path(cur)
    return cur, log, find_issue(cur, skip)


def seg_key(nodes, iss):
    n = len(nodes)
    return (tuple(tuple(nodes[(iss[0] - k) % n][:2]) for k in (3, 2, 1, 0)), iss[1])


def report(font):
    """{glyph: [(action, axis, overshoot)]} for the master the Font was opened with."""
    out = {}
    for name in font.G:
        layer = font.layer(name)
        if not layer:
            continue
        for s in layer.get("shapes", []):
            if "nodes" in s and s.get("closed") == 1:
                nodes = [[a[0], a[1], a[2][0], a[2].endswith("s")] for a in s["nodes"]]
                _, log, _ = fix_path(nodes)
                if log:
                    out.setdefault(name, []).extend((a, ax, ov) for a, ax, ov, _ in log)
    return out
