"""Terrain : écrans (sols) et hauts des fenêtres (plateformes)."""
import random

from PyQt6.QtGui import QGuiApplication

from .config import MAX_HOP
from .util import dist2, rnd


# --------------------------------------------------------------------------- #
# Terrain : chaque écran est un segment de sol (son bord bas, sans la barre
# des tâches). Les pets marchent d'un segment à l'autre, tombent sur un sol
# plus bas, sautent sur un sol plus haut (≤ MAX_HOP), et creusent un tunnel
# pour rejoindre un segment inaccessible à pied.
# --------------------------------------------------------------------------- #
class Seg:
    __slots__ = ("x0", "x1", "yb", "top", "name", "idx", "hwnd", "wx", "host")

    def __init__(self, x0, x1, yb, top, name="", idx=0, hwnd=None, wx=0.0, host=None):
        self.x0, self.x1, self.yb, self.top, self.name, self.idx = x0, x1, yb, top, name, idx
        self.hwnd, self.wx, self.host = hwnd, wx, host      # haut d'une fenêtre : hwnd, bord gauche, écran

    @property
    def is_window(self):
        return self.hwnd is not None

    @property
    def width(self):
        return self.x1 - self.x0

    def contains(self, cx, m=0):
        return self.x0 + m <= cx <= self.x1 - m

    def __repr__(self):
        return "Seg(%d..%d, %s %d)" % (self.x0, self.x1, "fenêtre" if self.hwnd is not None else "sol", self.yb)


class Terrain:
    MARGIN = 36              # le corps (±34 px) reste sur l'écran

    PLAT_MIN = 150           # largeur visible minimale d'un haut de fenêtre pour y marcher
    PLAT_HEAD = 110          # place au-dessus de la fenêtre (le corps doit rester sur l'écran)
    PLAT_MAX = 16

    def __init__(self, fake=None):
        self.segs = []
        self.plats = []          # hauts des fenêtres ouvertes (plateformes mobiles)
        self.reach = {}
        self.refresh(fake)

    def floors(self):
        return self.segs + self.plats if self.plats else self.segs

    def set_windows(self, rects):
        """rects : [(hwnd, gauche, haut, droite, bas), ...] de la plus haute à la plus basse (ordre Z).

        Garde la partie visible la plus large du bord haut de chaque fenêtre (non recouverte par
        une fenêtre au-dessus), si elle est assez large et qu'il y a de la place au-dessus."""
        plats, above = [], []
        for hwnd, l, t, r, b in rects:
            host = None
            for sg in self.segs:
                if sg.x0 <= (l + r) / 2 <= sg.x1 and sg.top <= t <= sg.yb:
                    host = sg
                    break
            ok = (host is not None and t >= host.top + self.PLAT_HEAD and t <= host.yb - 60)
            if ok:
                spans = [(max(l, host.x0), min(r, host.x1))]
                for (al, at, ar, ab) in above:                # retirer ce qui est caché
                    if at <= t + 2 <= ab:
                        nxt = []
                        for x0, x1 in spans:
                            if ar <= x0 or al >= x1:
                                nxt.append((x0, x1))
                                continue
                            if al > x0:
                                nxt.append((x0, al))
                            if ar < x1:
                                nxt.append((ar, x1))
                        spans = nxt
                if spans:
                    x0, x1 = max(spans, key=lambda sp: sp[1] - sp[0])
                    if x1 - x0 >= self.PLAT_MIN:
                        plats.append(Seg(x0, x1, t, host.top, "fenêtre", idx=-1 - len(plats),
                                         hwnd=hwnd, wx=l, host=host.idx))
            above.append((l, t, r, b))
            if len(plats) >= self.PLAT_MAX:
                break
        self.plats = plats
        return plats

    def plat_for(self, hwnd):
        for pl in self.plats:
            if pl.hwnd == hwnd:
                return pl
        return None

    def refresh(self, fake=None):
        segs = []
        if fake:
            segs = list(fake)
        else:
            prim = QGuiApplication.primaryScreen()
            screens = [prim] + [s for s in QGuiApplication.screens() if s is not prim] if prim else []
            for s in screens:
                g = s.availableGeometry()
                segs.append(Seg(g.x(), g.x() + g.width(), g.y() + g.height(), g.y(), s.name()))
        if not segs:
            segs = [Seg(0, 1920, 1040, 0, "?")]
        for i, s in enumerate(segs):
            s.idx = i
        self.segs = segs
        self.x0 = min(s.x0 for s in segs)
        self.x1 = max(s.x1 for s in segs)
        self.max_yb = max(s.yb for s in segs)
        self.min_top = min(s.top for s in segs)
        # accessibilité à pied (chute ou saut vers un voisin horizontal)
        adj = {s.idx: set() for s in segs}
        for a in segs:
            for b in segs:
                if a is b:
                    continue
                touching = abs(a.x1 - b.x0) < 12 or abs(b.x1 - a.x0) < 12
                if touching and (b.yb >= a.yb or a.yb - b.yb <= MAX_HOP):
                    adj[a.idx].add(b.idx)
        self.reach = {}
        for a in segs:
            seen, stack = {a.idx}, [a.idx]
            while stack:
                cur = stack.pop()
                for nb in adj[cur]:
                    if nb not in seen:
                        seen.add(nb)
                        stack.append(nb)
            self.reach[a.idx] = seen

    def signature(self):
        return tuple((s.x0, s.x1, s.yb) for s in self.segs)

    # ---- requêtes ----
    def ground_at(self, cx, fy, tol=3):
        """Sol le plus proche sous (ou au niveau de) des pieds en (cx, fy)."""
        best = None
        for s in self.floors():
            if s.x0 <= cx <= s.x1 and s.yb >= fy - tol and (best is None or s.yb < best.yb):
                best = s
        return best

    def ledge_at(self, cx, fy, tol=3):
        """Sol plus haut, atteignable d'un saut, contenant cx."""
        best = None
        for s in self.floors():
            if s.x0 <= cx <= s.x1 and fy - MAX_HOP <= s.yb < fy - tol and (best is None or s.yb > best.yb):
                best = s
        return best

    def seg_near(self, cx, fy):
        """Segment contenant cx dont le sol est le plus proche de fy (sinon le plus proche)."""
        best, bd = None, None
        for s in self.segs:
            dx = 0 if s.x0 <= cx <= s.x1 else min(abs(cx - s.x0), abs(cx - s.x1))
            d = dx * 2 + abs(s.yb - fy)
            if bd is None or d < bd:
                best, bd = s, d
        return best

    def sky(self, cx, fy):
        """(plafond, sol) de l'écran qui contient le point (cx, fy), pour voler."""
        cands = [s for s in self.segs if s.x0 <= cx <= s.x1]
        inside = [s for s in cands if s.top <= fy <= s.yb]
        if inside:
            s = min(inside, key=lambda s: s.yb)
            return s.top, s.yb
        if cands:
            s = min(cands, key=lambda s: min(abs(s.top - fy), abs(s.yb - fy)))
            return s.top, s.yb
        return self.min_top, self.max_yb

    def hunter_free_seg(self, threats, exclude=None):
        """Un écran sans menace (pondéré par l'éloignement), ou None."""
        pool = []
        for s in self.segs:
            if s is exclude:
                continue
            dmin = min((dist2((s.x0 + s.x1) / 2, s.yb, tx, ty) for tx, ty in threats), default=9999)
            if all(not (s.x0 <= tx <= s.x1 and abs(ty - s.yb) < 60) for tx, ty in threats):
                pool.append((s, 200 + dmin))
        if not pool:
            return None
        return random.choices([s for s, _ in pool], weights=[wt for _, wt in pool])[0]

    def reachable(self, a, b):
        if a is None or b is None:
            return True
        if a.host is not None:                                 # du haut d'une fenêtre : on saute en bas
            a = self.segs[a.host] if a.host < len(self.segs) else None
            if a is None:
                return True
        if b.host is not None:
            b = self.segs[b.host] if b.host < len(self.segs) else None
            if b is None:
                return True
        return b.idx in self.reach.get(a.idx, {a.idx})

    def clamp_x(self, cx, seg=None):
        if seg is not None:
            return max(seg.x0 + self.MARGIN, min(seg.x1 - self.MARGIN, cx))
        return max(self.x0 + self.MARGIN, min(self.x1 - self.MARGIN, cx))

    def random_seg(self, exclude=None):
        pool = [s for s in self.segs if s is not exclude] or self.segs
        return random.choices(pool, weights=[max(200, s.width) for s in pool])[0]

    def random_x(self, seg=None, margin=90):
        seg = seg or self.random_seg()
        m = min(margin, seg.width / 3)
        return rnd(seg.x0 + m, seg.x1 - m)

    def room(self, seg, cx, direction):
        """Espace disponible à pied dans une direction avant un mur."""
        if seg is None:
            return 0
        edge = seg.x1 - self.MARGIN if direction > 0 else seg.x0 + self.MARGIN
        room = abs(edge - cx)
        nb = self.ground_at(edge + direction * 20, seg.yb) or self.ledge_at(edge + direction * 20, seg.yb)
        if nb is not None and nb is not seg:
            room += nb.width * 0.8
        return room

    def farthest_point(self, threats, prefer=None):
        """Point du terrain le plus éloigné des menaces [(x, y), ...]."""
        best, bs = None, -1
        for s in self.segs:
            n = max(2, int(s.width / 160))
            m = min(150, s.width / 4)
            for i in range(n + 1):
                x = s.x0 + m + (s.width - 2 * m) * i / n
                score = min((dist2(x, s.yb, tx, ty) for tx, ty in threats), default=9999)
                if prefer is not None and s is prefer:
                    score += 120                      # léger bonus : rester à pied
                if score > bs:
                    best, bs = (x, s), score
        return best
