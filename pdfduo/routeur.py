"""Tracé automatique des liaisons à angles droits, sans court-circuit (1.3.5).

Une liaison ne passe jamais le long d'un autre fil, ne tourne pas dessus, ne touche pas ses bouts ni les bornes d'un autre
appareil : elle peut seulement le croiser à angle droit. Elle contourne aussi les appareils quand c'est possible.
Deux fils reliés à la même borne (même potentiel) ont le droit de se toucher."""
import heapq
import math

NEAR = 4.2           # points : un fil plus près que cela d'une borne semble raccordé dessus
EPS = 0.6            # points : en dessous, deux lignes sont considérées comme confondues


def _polys(items):
    out = []
    for w in items:
        if w.typ == "wire":
            o = w.pos()
            pts = [(x + o.x(), y + o.y()) for x, y in w.d.get("pts") or []]
            if len(pts) >= 2:
                out.append((w, pts))
    return out


def _touch(q, a, b):
    """Le point q est-il sur le segment [a, b] (bouts compris) ?"""
    dx, dy = b[0] - a[0], b[1] - a[1]
    L2 = dx * dx + dy * dy
    k = 0 if L2 < 1e-9 else max(0, min(1, ((q[0] - a[0]) * dx + (q[1] - a[1]) * dy) / L2))
    return math.hypot(q[0] - a[0] - k * dx, q[1] - a[1] - k * dy) < EPS


class Plan:
    """Ce qui entoure la liaison à tracer : fils d'un autre potentiel, bornes et appareils."""

    def __init__(self, items, a, b, conns, ignore=(), mine=()):
        self.H, self.V, self.D, self.own = [], [], [], []
        self.mine = [(p, q) for p, q in zip(mine, mine[1:])]        # début du même fil, déjà tracé (outil Fil)
        polys = [(w, P) for w, P in _polys(items) if w not in ignore]
        same = set()                                    # fils au même potentiel que les deux bornes reliées
        pts, keys = [a, b] + list(mine[:1]), {tuple(c) for c in conns if c}
        grow = True
        while grow:
            grow = False
            for k, (w, P) in enumerate(polys):
                if k in same:
                    continue
                ends = [tuple(w.d[e]) for e in ("ca", "cb") if w.d.get(e)]
                if any(e in keys for e in ends) \
                        or any(_touch(q, P[i], P[i + 1]) for q in pts for i in range(len(P) - 1)) \
                        or any(_touch(e, Q[i], Q[i + 1]) for j in same for Q in [polys[j][1]]
                               for e in (P[0], P[-1]) for i in range(len(Q) - 1)):
                    same.add(k)
                    keys.update(ends)
                    pts += [P[0], P[-1]]
                    grow = True
        for k, (w, P) in enumerate(polys):
            for p, q in zip(P, P[1:]):
                if abs(p[0] - q[0]) < EPS and abs(p[1] - q[1]) < EPS:
                    continue
                if k in same:
                    self.own.append((p, q))
                elif abs(p[1] - q[1]) < EPS:
                    self.H.append(((p[1] + q[1]) / 2, min(p[0], q[0]), max(p[0], q[0])))
                elif abs(p[0] - q[0]) < EPS:
                    self.V.append(((p[0] + q[0]) / 2, min(p[1], q[1]), max(p[1], q[1])))
                else:
                    self.D.append((p, q))
        self.pins, self.bodies = [], []
        for it in items:
            if it.typ not in ("symbol", "node"):
                continue
            ps = [(q.x(), q.y()) for q in it.pins_scene()]
            if it.typ == "symbol" and getattr(it.sym(), "passant", False):
                continue                                 # plaque d'essai : les fils passent au-dessus
            uid = it.d.get("uid")
            for i, q in enumerate(ps):
                if (uid, i) in keys or any(abs(q[0] - e[0]) < EPS and abs(q[1] - e[1]) < EPS for e in (a, b)):
                    continue
                self.pins.append(q)
            r = it.mapRectToScene(it.local_rect())
            m = 1.2                                      # on a le droit de longer le bord
            if r.width() > 2 * m + 1 and r.height() > 2 * m + 1:
                self.bodies.append((r.left() + m, r.top() + m, r.right() - m, r.bottom() - m))

    # ------------------------------------------------------------ jugement d'un segment droit
    def segment(self, p, q):
        """(interdit, coût supplémentaire) du segment p → q."""
        cost = 0.0
        if abs(p[1] - q[1]) < 1e-6:
            along, across, c, lo, hi = self.H, self.V, p[1], min(p[0], q[0]), max(p[0], q[0])
            ax = 0
        else:
            along, across, c, lo, hi = self.V, self.H, p[0], min(p[1], q[1]), max(p[1], q[1])
            ax = 1
        for y, s, e in along:                            # le long d'un autre fil, ou bout contre bout
            if abs(y - c) < EPS and e >= lo - EPS and s <= hi + EPS:
                return True, 0
            if abs(y - c) < 3 and min(e, hi) - max(s, lo) > 3:
                cost += 4 if abs(y - c) >= 2 else 12     # trop près d'un fil parallèle : peu lisible
        for x, s, e in across:
            if lo - EPS <= x <= hi + EPS and s - EPS <= c <= e + EPS:
                if c < s + EPS or c > e - EPS:           # sur le bout ou le coude de l'autre fil
                    return True, 0
                if x < lo + EPS or x > hi - EPS:         # on s'arrête ou on tourne dessus : ce serait une jonction
                    return True, 0
                cost += 1.2                              # simple croisement
        for a, b in self.D:
            if min(a[0], b[0]) < max(p[0], q[0]) + EPS and max(a[0], b[0]) > min(p[0], q[0]) - EPS \
                    and min(a[1], b[1]) < max(p[1], q[1]) + EPS and max(a[1], b[1]) > min(p[1], q[1]) - EPS:
                cost += 1.5
        for x in self.pins:                              # borne d'un autre appareil
            if abs(x[1 - ax] - c) < EPS and lo - EPS <= x[ax] <= hi + EPS:
                return True, 0
        cost += 9 * self.near_pin(ax, c, lo, hi)
        for b in self.bodies:
            blo, bhi = b[ax], b[ax + 2]
            if b[1 - ax] < c < b[3 - ax] and blo < hi and bhi > lo:
                cost += 6 + (min(bhi, hi) - max(blo, lo)) * 0.8
        for a, b in self.own:                            # même potentiel : permis, mais on évite de repasser dessus
            if abs(a[1 - ax] - c) < EPS and abs(b[1 - ax] - c) < EPS:
                o = min(max(a[ax], b[ax]), hi) - max(min(a[ax], b[ax]), lo)
                if o > EPS:
                    cost += 1 + o * 0.15
        bad, c2 = self.back(p, q, ax, c, lo, hi)
        return bad, cost + c2

    def back(self, p, q, ax, c, lo, hi):
        """Le fil en cours ne revient pas sur lui-même et évite de se recouper."""
        cost = 0.0
        for a, b in self.mine:
            if abs(a[1 - ax] - c) < EPS and abs(b[1 - ax] - c) < EPS:
                if min(max(a[ax], b[ax]), hi) - max(min(a[ax], b[ax]), lo) > EPS:
                    return True, 0
            elif abs(a[ax] - b[ax]) < EPS and lo + EPS < a[ax] < hi - EPS \
                    and min(a[1 - ax], b[1 - ax]) - EPS <= c <= max(a[1 - ax], b[1 - ax]) + EPS:
                cost += 5
        return False, cost

    def crosses(self, pts):
        """Ce tracé passe-t-il sur un appareil ou trop près d'une borne étrangère ?"""
        n = 0.0
        for p, q in zip(pts, pts[1:]):
            ax = 0 if abs(p[1] - q[1]) < 1e-6 else 1
            c, lo, hi = p[1 - ax], min(p[ax], q[ax]), max(p[ax], q[ax])
            n += sum(min(b[ax + 2], hi) - max(b[ax], lo) for b in self.bodies
                     if b[1 - ax] < c < b[3 - ax] and b[ax] < hi and b[ax + 2] > lo)
            if self.near_pin(ax, c, lo, hi):
                return True
        return n > 25

    def near_pin(self, ax, c, lo, hi):
        """Nombre de bornes d'autres appareils frôlées (sur le papier, elles sembleraient raccordées)."""
        return sum(1 for x in self.pins if abs(x[1 - ax] - c) < NEAR and lo - NEAR < x[ax] < hi + NEAR)

    def path(self, pts):
        tot = 0.0
        for p, q in zip(pts, pts[1:]):
            if abs(p[0] - q[0]) < 1e-6 and abs(p[1] - q[1]) < 1e-6:
                continue
            bad, c = self.segment(p, q)
            if bad:
                return True, 0
            tot += c
        return False, tot


def outward(item, idx):
    """Sens de sortie d'une borne (dx, dy), ou None si elle est au centre du dessin."""
    pins = item.pins_scene()
    if idx >= len(pins):
        return None
    s = item.sym() if item.typ == "symbol" else None
    spot = s.label_spot(*item.sym_pins()[idx]) if getattr(s, "photo_box", None) else None
    if spot:                                             # carte en photo : toute la rangée sort du même côté
        v = item.transform().map(*map(float, spot[1]))
        o = item.transform().map(0.0, 0.0)
        dx, dy = v[0] - o[0], v[1] - o[1]
        return ((1 if dx > 0 else -1), 0) if abs(dx) >= abs(dy) else (0, (1 if dy > 0 else -1))
    c = item.mapToScene(item.local_rect().center())
    dx, dy = pins[idx].x() - c.x(), pins[idx].y() - c.y()
    if abs(dx) < EPS and abs(dy) < EPS:
        return None
    r = item.mapRectToScene(item.local_rect())           # bord le plus proche de la borne
    q = pins[idx]
    d = [(abs(q.x() - r.left()), (-1, 0)), (abs(q.x() - r.right()), (1, 0)),
         (abs(q.y() - r.top()), (0, -1)), (abs(q.y() - r.bottom()), (0, 1))]
    m = min(x[0] for x in d)
    best = [v for x, v in d if x < m + 0.3]
    if len(best) == 1 or m > 0.3 * min(r.width(), r.height()):
        if m < 0.3 * min(r.width(), r.height()):
            return best[0]
    return ((1 if dx > 0 else -1), 0) if abs(dx) >= abs(dy) else (0, (1 if dy > 0 else -1))


def _clean(pts):
    out = []
    for p in pts:
        if out and abs(out[-1][0] - p[0]) < 1e-6 and abs(out[-1][1] - p[1]) < 1e-6:
            continue
        if len(out) >= 2 and ((abs(out[-2][0] - out[-1][0]) < 1e-6 and abs(out[-1][0] - p[0]) < 1e-6)
                              or (abs(out[-2][1] - out[-1][1]) < 1e-6 and abs(out[-1][1] - p[1]) < 1e-6)):
            out[-1] = p
        else:
            out.append(p)
    return out


def _leaves(pts, da, db):
    """Le tracé sort-il des deux bornes vers l'extérieur ?"""
    def ok(p, q, d):
        return d is None or (q[0] - p[0]) * d[0] + (q[1] - p[1]) * d[1] > 0
    return len(pts) >= 2 and ok(pts[0], pts[1], da) and ok(pts[-1], pts[-2], db)


def tracer(items, a, da, b, db, conns, g, ignore=(), mine=(), quick=False):
    """Meilleur tracé de a vers b : (points, propre). propre = False si aucun passage sans contact n'a été trouvé."""
    plan = Plan(items, a, b, conns, ignore, mine)

    def snap(v):
        return round(v / g) * g
    # 1. tracés simples et habituels (droit, un coude, Z avec le palier au milieu puis de plus en plus loin)
    cand = []
    if abs(a[0] - b[0]) < 0.01 or abs(a[1] - b[1]) < 0.01:
        cand.append([a, b])
    ha = da is None or da[1] == 0
    hb = db is None or db[1] == 0
    va = da is None or da[0] == 0
    vb = db is None or db[0] == 0
    if ha and vb:
        cand.append([a, (b[0], a[1]), b])
    if va and hb:
        cand.append([a, (a[0], b[1]), b])
    n = 14
    if va and vb:
        ym = snap((a[1] + b[1]) / 2)
        for k in range(n):
            for s in ((1, -1) if k else (1,)):
                y = ym + s * k * g
                cand.append([a, (a[0], y), (b[0], y), b])
    if ha and hb:
        xm = snap((a[0] + b[0]) / 2)
        for k in range(n):
            for s in ((1, -1) if k else (1,)):
                x = xm + s * k * g
                cand.append([a, (x, a[1]), (x, b[1]), b])
    best, bc = None, None
    for k, pts in enumerate(cand):
        pts = _clean(pts)
        if not _leaves(pts, da, db):
            continue
        bad, c = plan.path(pts)
        if bad:
            continue
        L = sum(abs(p[0] - q[0]) + abs(p[1] - q[1]) for p, q in zip(pts, pts[1:]))
        c += L / g * 0.35 + (len(pts) - 2) * 1.0 + k * 0.02
        if bc is None or c < bc:
            best, bc = pts, c
        if bad is False and c < 1e-9:
            break
    if best is not None and plan.path(best)[1] < 5:
        return best, True
    # 2. recherche du meilleur chemin en contournant les obstacles ; de plus en plus loin si ce n'est pas encore propre
    def total(pts):
        L = sum(abs(p[0] - q[0]) + abs(p[1] - q[1]) for p, q in zip(pts, pts[1:]))
        return plan.path(pts)[1] + L / g * 0.35 + len(pts) - 2
    for margin in (8,) if quick else (8, 26):
        pts = _search(plan, a, da, b, db, g, margin)
        if pts is not None:
            c = total(pts)
            if bc is None or c < bc:
                best, bc = pts, c
        if best is not None and not plan.crosses(best):
            break
    return best, best is not None


DIRS = ((1, 0), (0, 1), (-1, 0), (0, -1))


def _search(plan, a, da, b, db, g, margin):
    while g < 4.9:                                       # grille très fine : on avance de plusieurs pas
        g *= 2
    x0, x1 = min(a[0], b[0]) - margin * g, max(a[0], b[0]) + margin * g
    y0, y1 = min(a[1], b[1]) - margin * g, max(a[1], b[1]) + margin * g
    while (x1 - x0) / g * (y1 - y0) / g > 16000:
        g *= 2

    def axis(lo, hi, extra):
        v = [k * g for k in range(math.ceil(lo / g), math.floor(hi / g) + 1)]
        v = [x for x in v if all(abs(x - e) > 2.4 for e in extra)] + list(extra)
        return sorted(set(v))
    xs, ys = axis(x0, x1, {a[0], b[0]}), axis(y0, y1, {a[1], b[1]})
    ia, ja, ib, jb = xs.index(a[0]), ys.index(a[1]), xs.index(b[0]), ys.index(b[1])
    cache = {}

    def step(i, j, k):
        key = (i, j, k)
        r = cache.get(key)
        if r is None:
            i2, j2 = i + DIRS[k][0], j + DIRS[k][1]
            if not (0 <= i2 < len(xs) and 0 <= j2 < len(ys)):
                r = (True, 0, 0)
            else:
                r = _edge(plan, (xs[i], ys[j]), (xs[i2], ys[j2])) + (abs(xs[i2] - xs[i]) + abs(ys[j2] - ys[j]),)
            cache[key] = r
        return r

    nodes = {}

    def bend_ok(i, j):
        r = nodes.get((i, j))
        if r is None:
            r = nodes[(i, j)] = not _on_wire(plan, (xs[i], ys[j]))
        return r
    start = [k for k in range(4) if da is None or DIRS[k] == da] or [0, 1, 2, 3]
    goal = [k for k in range(4) if db is None or (-DIRS[k][0], -DIRS[k][1]) == db]
    heap, seen, prev = [], {}, {}
    for k in start:
        heap.append((0.0, 0.0, ia, ja, k))
        seen[(ia, ja, k)] = 0.0
    heapq.heapify(heap)
    while heap:
        _, c, i, j, k = heapq.heappop(heap)
        if c > seen.get((i, j, k), 1e18) + 1e-9:
            continue
        if (i, j) == (ib, jb) and k in goal:
            pts, s = [], (i, j, k)
            while s is not None:
                pts.append((xs[s[0]], ys[s[1]]))
                s = prev.get(s)
            return _clean(pts[::-1])
        for k2 in range(4):
            if (k2 + 2) % 4 == k:
                continue
            turn = k2 != k
            if turn and ((i, j) == (ia, ja) or not bend_ok(i, j)):
                continue
            bad, extra, L = step(i, j, k2)
            if bad:
                continue
            n = (i + DIRS[k2][0], j + DIRS[k2][1], k2)
            nc = c + L / g + extra + (3.0 if turn else 0)
            if nc < seen.get(n, 1e18) - 1e-9:
                seen[n] = nc
                prev[n] = (i, j, k)
                h = (abs(xs[n[0]] - b[0]) + abs(ys[n[1]] - b[1])) / g
                heapq.heappush(heap, (nc + h, nc, *n))
    return None


def _on_wire(plan, q):
    return any(abs(q[1] - y) < EPS and s - EPS <= q[0] <= e + EPS for y, s, e in plan.H) \
        or any(abs(q[0] - x) < EPS and s - EPS <= q[1] <= e + EPS for x, s, e in plan.V)


def _edge(plan, p, q):
    """Comme Plan.segment, mais pour un petit pas : traverser un fil pile sur un nœud de la grille est permis
    (l'interdiction de tourner à cet endroit est vérifiée à part)."""
    if abs(p[1] - q[1]) < 1e-6:
        along, across, c, lo, hi, ax = plan.H, plan.V, p[1], min(p[0], q[0]), max(p[0], q[0]), 0
    else:
        along, across, c, lo, hi, ax = plan.V, plan.H, p[0], min(p[1], q[1]), max(p[1], q[1]), 1
    cost = 0.0
    for y, s, e in along:
        d = abs(y - c)
        if d < EPS and e >= lo - EPS and s <= hi + EPS:
            return True, 0
        if d < 3 and min(e, hi) - max(s, lo) > 1:
            cost += 1.5 if d >= 2 else 5
    for x, s, e in across:
        if lo - EPS <= x <= hi + EPS and s - EPS <= c <= e + EPS:
            if c < s + EPS or c > e - EPS:
                return True, 0
            cost += 0.8
    for x in plan.pins:
        if abs(x[1 - ax] - c) < EPS and lo - EPS <= x[ax] <= hi + EPS:
            return True, 0
    cost += 5 * plan.near_pin(ax, c, lo, hi)
    for a, b in plan.D:
        if min(a[0], b[0]) < max(p[0], q[0]) and max(a[0], b[0]) > min(p[0], q[0]) \
                and min(a[1], b[1]) < max(p[1], q[1]) and max(a[1], b[1]) > min(p[1], q[1]):
            cost += 1.0
    for b in plan.bodies:
        if b[1 - ax] < c < b[3 - ax] and b[ax] < hi and b[ax + 2] > lo:
            cost += 6
    for a, b in plan.own:
        if abs(a[1 - ax] - c) < EPS and abs(b[1 - ax] - c) < EPS \
                and min(max(a[ax], b[ax]), hi) - max(min(a[ax], b[ax]), lo) > EPS:
            cost += 0.8
    bad, c2 = plan.back(p, q, ax, c, lo, hi)
    return bad, cost + c2


def sur_un_fil(items, q, tol):
    """Point le plus proche sur un fil existant : (point, fil) ou (None, None)."""
    best, bd = (None, None), tol
    for w, P in _polys(items):
        if w.d.get("route") == "curve":
            continue
        for a, b in zip(P, P[1:]):
            dx, dy = b[0] - a[0], b[1] - a[1]
            L2 = dx * dx + dy * dy
            if L2 < 1e-9:
                continue
            k = max(0, min(1, ((q[0] - a[0]) * dx + (q[1] - a[1]) * dy) / L2))
            m = (a[0] + k * dx, a[1] + k * dy)
            d = math.hypot(q[0] - m[0], q[1] - m[1])
            if d < bd:
                best, bd = (m, w), d
    return best


def conflit(items, wire, others=None):
    """Ce fil touche-t-il un fil d'un autre potentiel (chevauchement, coude ou bout posé dessus) ?"""
    P = [(x + wire.pos().x(), y + wire.pos().y()) for x, y in wire.d["pts"]]
    plan = Plan(items, P[0], P[-1], [wire.d.get("ca"), wire.d.get("cb")], (wire,))
    plan.pins, plan.bodies = [], []
    ortho = all(abs(p[0] - q[0]) < EPS or abs(p[1] - q[1]) < EPS for p, q in zip(P, P[1:]))
    return ortho and plan.path(_square(P))[0]


def _square(P):
    """Redresse les écarts d'arrondi pour que chaque segment soit exactement horizontal ou vertical."""
    out = [P[0]]
    for q in P[1:]:
        p = out[-1]
        out.append((q[0], p[1]) if abs(q[1] - p[1]) < EPS else (p[0], q[1]) if abs(q[0] - p[0]) < EPS else q)
    return out
