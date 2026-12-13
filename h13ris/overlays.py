"""Fenêtres « décor » (projectiles, coffres, objets) et décor du village."""
import math
import random

from PyQt6.QtCore import QPointF, QRectF, Qt
from PyQt6.QtGui import QColor, QFont, QPainter, QPainterPath, QPolygonF, QRadialGradient
from PyQt6.QtWidgets import QWidget

from .config import PROP, SHOT
from .util import NO_BRUSH, NO_PEN, draw_item_icon, hsl, mkpen, rnd, star_poly


# --------------------------------------------------------------------------- #
# Fenêtres « décor » : projectiles, coffres, pièges, loots.
# Toutes transparentes aux clics.
# --------------------------------------------------------------------------- #
class Overlay(QWidget):
    def __init__(self, size):
        super().__init__(None, Qt.WindowType.FramelessWindowHint
                         | Qt.WindowType.WindowStaysOnTopHint
                         | Qt.WindowType.Tool
                         | Qt.WindowType.WindowTransparentForInput
                         | Qt.WindowType.NoDropShadowWindowHint)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.setFixedSize(size, size)

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        self.paint(p)
        p.end()

    def paint(self, p):
        pass

    def kill(self):
        self.hide()
        self.deleteLater()


class Shot(Overlay):
    """Projectile : boule de neige (Hybris), oreiller (Iblis) ou fléchette Nerf."""

    def __init__(self, owner, target, x, y, vx, vy, g, dmg, kind=None):
        super().__init__(SHOT)
        self.owner, self.target = owner, target
        self.x, self.y, self.vx, self.vy, self.g, self.dmg = x, y, vx, vy, g, dmg
        self.kind = kind or ("pillow" if owner.name == "Iblis" else "snow")
        self.dodge = g == 0 and random.random() < 0.35
        self.t = 0.0
        self.spin = rnd(-400, 400) if self.kind == "pillow" else 0
        self.step(0)
        self.show()

    def step(self, dt):
        self.t += dt
        self.vy += self.g * dt
        self.x += self.vx * dt
        self.y += self.vy * dt
        self.move(int(self.x - SHOT / 2), int(self.y - SHOT / 2))
        self.update()

    def paint(self, p):
        c = SHOT / 2
        v = math.hypot(self.vx, self.vy) or 1
        ux, uy = -self.vx / v, -self.vy / v
        p.setPen(NO_PEN)
        for k in range(3):                                   # petite traînée
            d = 12 + k * 6
            col = (QColor(255, 220, 235, 120 - k * 35) if self.kind == "pillow"
                   else QColor(220, 240, 255, 130 - k * 38))
            p.setBrush(col)
            p.drawEllipse(QPointF(c + ux * d, c + uy * d), 4 - k, 4 - k)
        p.save()
        p.translate(c, c)
        if self.kind == "pillow":
            p.rotate(self.t * self.spin)
            p.setPen(mkpen(QColor("#E58DB0"), 1.5))
            p.setBrush(QColor("#FFD6E8"))
            p.drawRoundedRect(QRectF(-12, -9, 24, 18), 7, 7)
            p.setPen(mkpen(QColor("#F2A9C8"), 1.1))
            p.drawLine(QPointF(-7, 0), QPointF(7, 0))
            p.setPen(NO_PEN)
            p.setBrush(QColor("#E58DB0"))
            for sx, sy in ((-12, -9), (12, -9), (-12, 9), (12, 9)):
                p.drawEllipse(QPointF(sx, sy), 2, 2)
        elif self.kind == "dart":
            p.rotate(math.degrees(math.atan2(self.vy, self.vx)))
            p.setPen(mkpen(QColor("#B85A1C"), 1.3))
            p.setBrush(QColor("#FF8A3D"))
            p.drawRoundedRect(QRectF(-12, -4, 20, 8), 3, 3)
            p.setBrush(QColor("#3B6CFF"))
            p.drawEllipse(QPointF(10, 0), 5, 5)
        else:
            g = QRadialGradient(QPointF(-3, -3), 12)
            g.setColorAt(0, QColor("#FFFFFF"))
            g.setColorAt(0.7, QColor("#EAF6FF"))
            g.setColorAt(1, QColor("#B8DDF7"))
            p.setPen(mkpen(QColor("#9CC9EA"), 1.2))
            p.setBrush(g)
            p.drawEllipse(QPointF(0, 0), 10, 10)
            p.setPen(NO_PEN)
            p.setBrush(QColor("#FFE066"))
            p.drawPolygon(star_poly(6, -7, 3.5, 1.1, 4, self.t * 6))
        p.restore()


class Prop(Overlay):
    """Coffre, peau de banane ou loot qui s'envole. Posé au sol en (x, y)."""

    def __init__(self, kind, x, y, item=None, hue=300.0, label=""):
        super().__init__(PROP if kind not in WIDE_PROPS else PROP * 2)
        self.kind, self.x, self.y, self.item = kind, x, y, item
        self.hue = hue
        self.label = label
        self.flowers = 0
        self.crack = 0.0                       # œuf : avancement de l'éclosion
        self.t = rnd(0, 6)
        self.open_t = 0.0                      # > 0 : animation d'ouverture
        self.opened = False
        self.age = 0.0
        w = self.width()
        self.move(int(x - w / 2), int(y - w + 8))
        self.show()

    def place(self, x, y):
        self.x, self.y = x, y
        w = self.width()
        self.move(int(x - w / 2), int(y - w + 8))

    def step(self, dt):
        self.t += dt
        self.age += dt
        if self.opened:
            self.open_t += dt
        self.update()

    def paint(self, p):
        w = self.width()
        cx, gy = w / 2, w - 8
        if self.kind == "chest":
            self.paint_chest(p, cx, gy)
        elif self.kind == "egg":
            self.paint_egg(p, cx, gy)
        elif self.kind in DECOR_PAINTERS:
            DECOR_PAINTERS[self.kind](self, p, cx, gy)
        elif self.kind == "banane":
            p.setPen(NO_PEN)
            p.setBrush(QColor(0, 0, 0, 45))
            p.drawEllipse(QPointF(cx, gy - 1), 16, 4)
            draw_item_icon(p, "banane", cx, gy - 7, 1.4)
        elif self.kind == "loot":
            a = max(0.0, 1 - self.age / 1.4)
            p.setOpacity(min(1.0, a * 2))
            draw_item_icon(p, self.item, cx, gy - 30 - self.age * 26, 1.3)
            p.setOpacity(1.0)
            p.setPen(NO_PEN)
            for i in range(5):
                ang = self.age * 3 + i * 1.26
                c = QColor("#FFE066")
                c.setAlpha(int(255 * a))
                p.setBrush(c)
                p.drawPolygon(star_poly(cx + math.cos(ang) * (18 + self.age * 20),
                                        gy - 30 - self.age * 10 + math.sin(ang) * 10, 4, 1.4, 4))

    def paint_egg(self, p, cx, gy):
        t = self.t
        p.setPen(NO_PEN)
        p.setBrush(QColor(0, 0, 0, 50))
        p.drawEllipse(QPointF(cx, gy - 1), 18, 4)
        spot = hsl(self.hue, 0.5, 0.72)
        line = QColor("#D9C3A5")
        shell = QColor("#FFF6E8")
        if self.opened:                                          # éclosion : les deux moitiés
            k = min(1.0, self.open_t / 0.5)
            p.save()
            p.translate(cx, gy)
            p.setPen(mkpen(line, 1.5))
            p.setBrush(shell)
            half = QPainterPath(QPointF(-16, -18))
            half.lineTo(QPointF(-12, -10))
            half.lineTo(QPointF(-6, -18))
            half.lineTo(QPointF(0, -10))
            half.lineTo(QPointF(6, -18))
            half.lineTo(QPointF(12, -10))
            half.lineTo(QPointF(16, -18))
            half.quadTo(QPointF(16, 2), QPointF(0, 2))
            half.quadTo(QPointF(-16, 2), QPointF(-16, -18))
            p.drawPath(half)
            p.translate(-10 * k, -46 - 40 * k)
            p.rotate(-35 * k)
            p.drawEllipse(QPointF(0, 0), 15, 13)
            p.restore()
            p.setPen(NO_PEN)
            for i in range(6):
                ang = self.open_t * 4 + i * 1.05
                c = QColor("#FFE066")
                c.setAlpha(int(255 * max(0.0, 1 - self.open_t / 1.2)))
                p.setBrush(c)
                p.drawPolygon(star_poly(cx + math.cos(ang) * (16 + self.open_t * 30),
                                        gy - 24 + math.sin(ang) * 12 - self.open_t * 10, 4, 1.4, 4))
            return
        wob = math.sin(t * 7) * (3 + self.crack * 9) if self.crack > 0.3 else math.sin(t * 2) * 2
        p.save()
        p.translate(cx, gy)
        p.rotate(wob)
        p.setPen(mkpen(line, 1.6))
        p.setBrush(shell)
        egg = QPainterPath(QPointF(0, 0))
        egg.cubicTo(QPointF(-22, 0), QPointF(-18, -40), QPointF(0, -46))
        egg.cubicTo(QPointF(18, -40), QPointF(22, 0), QPointF(0, 0))
        p.drawPath(egg)
        p.setPen(NO_PEN)
        p.setBrush(spot)
        for sx, sy, r in ((-7, -28, 4), (6, -18, 3.5), (2, -36, 2.6), (-4, -10, 2.8)):
            p.drawEllipse(QPointF(sx, sy), r, r * 0.8)
        p.setBrush(QColor(255, 255, 255, 120))
        p.drawEllipse(QPointF(-7, -36), 4, 6)
        if self.crack > 0.5:                                     # fissures
            p.setPen(mkpen(QColor("#8A7A5A"), 1.3))
            n = 1 + int((self.crack - 0.5) * 8)
            for i in range(min(n, 4)):
                x0, y0 = -10 + i * 7, -22 - (i % 2) * 6
                p.drawPolyline(QPolygonF([QPointF(x0, y0), QPointF(x0 + 3, y0 - 5),
                                          QPointF(x0 + 5, y0 + 2), QPointF(x0 + 9, y0 - 3)]))
        p.restore()

    def paint_chest(self, p, cx, gy):
        t = self.t
        # ombre + corps
        p.setPen(NO_PEN)
        p.setBrush(QColor(0, 0, 0, 55))
        p.drawEllipse(QPointF(cx, gy - 1), 24, 5)
        bob = 0 if self.opened else abs(math.sin(t * 2.5)) * 1.5
        p.save()
        p.translate(cx, gy - bob)
        wood, dark, gold = QColor("#C98A4B"), QColor("#7A4E24"), QColor("#FFD23F")
        p.setPen(mkpen(dark, 1.6))
        p.setBrush(wood)
        p.drawRoundedRect(QRectF(-22, -22, 44, 22), 4, 4)                     # coffre
        p.setPen(mkpen(dark, 1.2))
        for x in (-12, 12):
            p.drawLine(QPointF(x, -22), QPointF(x, 0))
        if self.opened:                                                        # lueur
            k = min(1.0, self.open_t / 0.4)
            g = QRadialGradient(QPointF(0, -20), 30)
            g.setColorAt(0, QColor(255, 240, 150, int(230 * k)))
            g.setColorAt(1, QColor(255, 240, 150, 0))
            p.setPen(NO_PEN)
            p.setBrush(g)
            p.drawEllipse(QPointF(0, -20), 34, 26)
        # couvercle (tourne autour de l'arrière)
        p.save()
        p.translate(0, -22)
        if self.opened:
            p.rotate(-min(1.0, self.open_t / 0.35) * 105)
        lid = QPainterPath(QPointF(-22, 0))
        lid.lineTo(QPointF(22, 0))
        lid.lineTo(QPointF(22, -8))
        lid.quadTo(QPointF(0, -22), QPointF(-22, -8))
        lid.closeSubpath()
        p.setPen(mkpen(dark, 1.6))
        p.setBrush(wood.lighter(108))
        p.drawPath(lid)
        p.setPen(mkpen(dark, 1.2))
        for x in (-12, 12):
            p.drawLine(QPointF(x, 0), QPointF(x, -13))
        p.restore()
        p.setPen(mkpen(QColor("#B8901F"), 1.2))                                # serrure
        p.setBrush(gold)
        p.drawRoundedRect(QRectF(-5, -26, 10, 9), 2, 2)
        p.setBrush(dark)
        p.setPen(NO_PEN)
        p.drawEllipse(QPointF(0, -22), 1.6, 1.6)
        p.restore()
        if not self.opened and int(t * 1.3) % 3 == 0:                          # petite étincelle
            ph = (t * 1.3) % 1
            c = QColor("#FFE066")
            c.setAlpha(int(255 * (1 - ph)))
            p.setBrush(c)
            p.drawPolygon(star_poly(cx + 18, gy - 34 - ph * 8, 4 + ph * 2, 1.4, 4, ph * 3))


# --------------------------------------------------------------------------- #
# Décor du village : maison, école, bureau, gâteau, arche de mariage, tombe,
# gribouillis, cadeau. Dessinés au sol en (x, y).
# --------------------------------------------------------------------------- #
WIDE_PROPS = ("maison", "ecole", "arche", "banniere")


def _shadow(p, cx, gy, rx=22):
    p.setPen(NO_PEN)
    p.setBrush(QColor(0, 0, 0, 45))
    p.drawEllipse(QPointF(cx, gy - 1), rx, 4)


def paint_maison(pr, p, cx, gy):
    _shadow(p, cx, gy, 44)
    p.setPen(mkpen(QColor("#7A4E24"), 1.6))
    p.setBrush(QColor("#F3DFC4"))
    p.drawRoundedRect(QRectF(cx - 42, gy - 44, 84, 44), 4, 4)               # murs
    p.setBrush(QColor("#E0304A"))
    p.drawPolygon(QPolygonF([QPointF(cx - 50, gy - 44), QPointF(cx, gy - 82), QPointF(cx + 50, gy - 44)]))
    p.setBrush(QColor("#8A5A2B"))
    p.drawRoundedRect(QRectF(cx - 10, gy - 30, 20, 30), 3, 3)               # porte
    p.setPen(NO_PEN)
    p.setBrush(QColor("#FFD23F"))
    p.drawEllipse(QPointF(cx + 5, gy - 15), 1.8, 1.8)
    p.setPen(mkpen(QColor("#7A4E24"), 1.3))
    p.setBrush(QColor("#BDE8FF"))
    for wx in (cx - 28, cx + 28):                                            # fenêtres
        p.drawRoundedRect(QRectF(wx - 8, gy - 36, 16, 12), 2, 2)
        p.drawLine(QPointF(wx, gy - 36), QPointF(wx, gy - 24))
    p.setPen(mkpen(QColor("#7A4E24"), 1.3))
    p.setBrush(QColor("#9AA0B4"))
    p.drawRect(QRectF(cx + 24, gy - 78, 8, 16))                              # cheminée
    if int(pr.t) % 2 == 0:
        p.setPen(NO_PEN)
        for i in range(3):
            c = QColor(220, 220, 235, 120 - i * 35)
            p.setBrush(c)
            p.drawEllipse(QPointF(cx + 28 + i * 4 + math.sin(pr.t + i) * 2, gy - 84 - i * 8), 4 + i * 1.5, 4 + i * 1.5)
    f = QFont("Segoe UI", 7)
    f.setBold(True)
    p.setFont(f)
    p.setPen(QColor("#7A4E24"))
    p.drawText(QRectF(cx - 40, gy - 10, 80, 10), Qt.AlignmentFlag.AlignCenter, pr.label or "H13ris & Cie")


def paint_ecole(pr, p, cx, gy):
    _shadow(p, cx, gy, 30)
    p.setPen(mkpen(QColor("#7A4E24"), 1.6))
    p.setBrush(QColor("#8A5A2B"))
    p.drawRect(QRectF(cx - 2, gy - 40, 4, 40))                               # poteau
    p.setBrush(QColor("#2B5FB3"))
    p.drawRoundedRect(QRectF(cx - 34, gy - 66, 68, 30), 4, 4)                # panneau
    p.setPen(NO_PEN)
    p.setBrush(QColor("#FFD23F"))
    p.drawPolygon(QPolygonF([QPointF(cx - 30, gy - 66), QPointF(cx, gy - 80), QPointF(cx + 30, gy - 66)]))
    f = QFont("Segoe UI", 8)
    f.setBold(True)
    p.setFont(f)
    p.setPen(QColor("#FFFFFF"))
    p.drawText(QRectF(cx - 34, gy - 66, 68, 30), Qt.AlignmentFlag.AlignCenter, "ÉCOLE")
    p.setPen(mkpen(QColor("#1F7A99"), 1.2))                                  # petit tableau
    p.setBrush(QColor("#2F6B4F"))
    p.drawRoundedRect(QRectF(cx + 24, gy - 30, 30, 22), 2, 2)
    p.setPen(mkpen(QColor("#FFFFFF"), 1.0))
    p.drawText(QRectF(cx + 24, gy - 30, 30, 22), Qt.AlignmentFlag.AlignCenter, "2+2")


def paint_bureau(pr, p, cx, gy):
    _shadow(p, cx, gy, 30)
    p.setPen(mkpen(QColor("#7A4E24"), 1.4))
    p.setBrush(QColor("#C98A4B"))
    p.drawRoundedRect(QRectF(cx - 30, gy - 30, 60, 6), 2, 2)                # plateau
    p.drawRect(QRectF(cx - 26, gy - 24, 4, 24))
    p.drawRect(QRectF(cx + 22, gy - 24, 4, 24))
    p.setPen(mkpen(QColor("#3A3F52"), 1.3))
    p.setBrush(QColor("#1E2233"))
    p.drawRoundedRect(QRectF(cx - 16, gy - 54, 32, 22), 2, 2)                # écran
    p.setBrush(QColor("#5A6078"))
    p.drawRect(QRectF(cx - 3, gy - 32, 6, 3))
    p.setPen(NO_PEN)
    for i in range(4):                                                       # lignes de logs
        p.setBrush(QColor("#3DDC84") if (i + int(pr.t * 2)) % 3 else QColor("#FF5C8A"))
        p.drawRect(QRectF(cx - 12, gy - 50 + i * 4.5, 6 + (i * 7 + int(pr.t * 5)) % 16, 2))
    p.setBrush(QColor("#E0304A"))
    p.drawEllipse(QPointF(cx + 24, gy - 36), 3.5, 3.5)                       # mug
    p.setPen(mkpen(QColor("#E0304A"), 1.2))
    p.setBrush(NO_BRUSH)
    p.drawArc(QRectF(cx + 26, gy - 39, 5, 6), -90 * 16, 180 * 16)


def paint_gateau(pr, p, cx, gy):
    _shadow(p, cx, gy, 20)
    p.setPen(mkpen(QColor("#B0607A"), 1.3))
    p.setBrush(QColor("#FFC1D9"))
    p.drawRoundedRect(QRectF(cx - 20, gy - 18, 40, 18), 4, 4)
    p.setBrush(QColor("#FFF1F6"))
    p.drawRoundedRect(QRectF(cx - 20, gy - 20, 40, 6), 3, 3)
    p.setBrush(QColor("#FFD6E8"))
    p.drawRoundedRect(QRectF(cx - 13, gy - 30, 26, 12), 3, 3)
    p.setPen(NO_PEN)
    for i, bx in enumerate((cx - 8, cx, cx + 8)):                            # bougies
        p.setBrush(QColor("#5EE6FF") if i % 2 else QColor("#FFD23F"))
        p.drawRect(QRectF(bx - 1.5, gy - 40, 3, 10))
        p.setBrush(QColor("#FF8A3D"))
        p.drawEllipse(QPointF(bx, gy - 43 + math.sin(pr.t * 12 + i) * 0.8), 2, 3)
    p.setBrush(QColor("#E0304A"))
    p.drawEllipse(QPointF(cx - 12, gy - 16), 2, 2)
    p.drawEllipse(QPointF(cx + 10, gy - 12), 2, 2)


def paint_arche(pr, p, cx, gy):
    _shadow(p, cx, gy, 40)
    p.setPen(mkpen(QColor("#F6DB8C"), 5))
    p.setBrush(NO_BRUSH)
    p.drawArc(QRectF(cx - 46, gy - 100, 92, 120), 0, 180 * 16)
    p.setPen(NO_PEN)
    for i in range(14):
        a = math.pi * i / 13
        fx, fy = cx + 46 * math.cos(a), gy - 40 - 60 * math.sin(a)
        p.setBrush(QColor(["#FF7FA0", "#FFD23F", "#7FD3FF", "#B39DFF"][i % 4]))
        p.drawEllipse(QPointF(fx, fy), 5, 5)
        p.setBrush(QColor("#FFFFFF"))
        p.drawEllipse(QPointF(fx, fy), 1.6, 1.6)
    if pr.opened:                                                            # confettis
        for i in range(10):
            ph = (pr.open_t * 0.6 + i * 0.1) % 1
            c = QColor(["#FF7FA0", "#FFD23F", "#7FD3FF", "#3DDC84"][i % 4])
            c.setAlpha(int(230 * (1 - ph)))
            p.setBrush(c)
            p.drawRect(QRectF(cx - 40 + i * 8 + math.sin(pr.t * 5 + i) * 6, gy - 100 + ph * 90, 4, 4))


def paint_tombe(pr, p, cx, gy):
    _shadow(p, cx, gy, 16)
    p.setPen(mkpen(QColor("#6A6E86"), 1.4))
    p.setBrush(QColor("#B9BFD2"))
    p.drawRoundedRect(QRectF(cx - 14, gy - 36, 28, 36), 8, 8)
    p.setPen(NO_PEN)
    p.setBrush(QColor("#8F96AE"))
    p.drawRect(QRectF(cx - 18, gy - 4, 36, 4))
    f = QFont("Segoe UI", 6)
    f.setBold(True)
    p.setFont(f)
    p.setPen(QColor("#3A3F52"))
    p.drawText(QRectF(cx - 14, gy - 32, 28, 10), Qt.AlignmentFlag.AlignCenter, (pr.label or "")[:7])
    p.setPen(QColor("#6A6E86"))
    p.drawText(QRectF(cx - 14, gy - 22, 28, 10), Qt.AlignmentFlag.AlignCenter, "☾")
    p.setPen(NO_PEN)
    for i in range(min(4, pr.flowers)):                                     # fleurs
        fx = cx - 12 + i * 8
        p.setBrush(QColor("#3DDC84"))
        p.drawRect(QRectF(fx - 0.7, gy - 8, 1.4, 8))
        p.setBrush(QColor(["#FF7FA0", "#FFD23F", "#7FD3FF", "#B39DFF"][i % 4]))
        p.drawEllipse(QPointF(fx, gy - 9), 3, 3)
    p.setBrush(QColor("#FFD23F"))                                            # petite étoile
    p.drawPolygon(star_poly(cx + 16, gy - 42 + math.sin(pr.t * 2) * 2, 3.5, 1.4))


def paint_gribouillis(pr, p, cx, gy):
    p.setPen(mkpen(QColor("#FF7FA0"), 2.2))
    p.setBrush(NO_BRUSH)
    rng = random.Random(int(pr.hue))
    path = QPainterPath(QPointF(cx - 24, gy - 8))
    for i in range(7):
        path.quadTo(QPointF(cx - 24 + i * 8 + rng.uniform(-6, 6), gy - 22 + rng.uniform(-6, 6)),
                    QPointF(cx - 20 + i * 7, gy - 6 + rng.uniform(-6, 2)))
    p.drawPath(path)
    p.setPen(mkpen(QColor("#5EE6FF"), 2.0))
    p.drawEllipse(QPointF(cx + 12, gy - 16), 7, 7)
    p.drawLine(QPointF(cx + 9, gy - 17), QPointF(cx + 11, gy - 17))
    p.drawLine(QPointF(cx + 13, gy - 17), QPointF(cx + 15, gy - 17))
    p.drawArc(QRectF(cx + 8, gy - 16, 8, 5), 0, -180 * 16)


def paint_cadeau(pr, p, cx, gy):
    _shadow(p, cx, gy, 14)
    bob = abs(math.sin(pr.t * 3)) * 2
    p.setPen(mkpen(QColor("#B0607A"), 1.3))
    p.setBrush(QColor("#FF7FA0"))
    p.drawRoundedRect(QRectF(cx - 12, gy - 20 - bob, 24, 20), 3, 3)
    p.setPen(NO_PEN)
    p.setBrush(QColor("#FFD23F"))
    p.drawRect(QRectF(cx - 2, gy - 20 - bob, 4, 20))
    p.drawRect(QRectF(cx - 12, gy - 12 - bob, 24, 4))
    p.setPen(mkpen(QColor("#C9971F"), 1.2))
    p.setBrush(NO_BRUSH)
    p.drawEllipse(QPointF(cx - 4, gy - 24 - bob), 4, 3)
    p.drawEllipse(QPointF(cx + 4, gy - 24 - bob), 4, 3)


DECOR_PAINTERS = dict(maison=paint_maison, ecole=paint_ecole, bureau=paint_bureau, gateau=paint_gateau,
                      arche=paint_arche, tombe=paint_tombe, gribouillis=paint_gribouillis, cadeau=paint_cadeau)
