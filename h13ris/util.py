"""Petits outils de calcul et de dessin."""
import math
import random

from PyQt6.QtCore import QPointF, QRectF, Qt
from PyQt6.QtGui import QColor, QFont, QPainterPath, QPen, QPolygonF

from .config import ITEMS


# --------------------------------------------------------------------------- #
# Petits outils
# --------------------------------------------------------------------------- #
def rnd(a, b):
    return random.uniform(a, b)


def hsl(h, s, l):
    return QColor.fromHslF((h % 360) / 360, s, l)


def mkpen(color, width):
    pen = QPen(QColor(color))
    pen.setWidthF(width)
    pen.setCapStyle(Qt.PenCapStyle.RoundCap)
    pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
    return pen


NO_PEN = Qt.PenStyle.NoPen
NO_BRUSH = Qt.BrushStyle.NoBrush


def dist2(ax, ay, bx, by):
    """Distance « de bureau » : la hauteur compte moins que la largeur."""
    return math.hypot(ax - bx, (ay - by) * 0.6)


def heart_path(x, y, s):
    p = QPainterPath(QPointF(x, y + s * 0.95))
    p.cubicTo(QPointF(x - s * 1.5, y - s * 0.05), QPointF(x - s * 0.7, y - s * 1.25),
              QPointF(x, y - s * 0.4))
    p.cubicTo(QPointF(x + s * 0.7, y - s * 1.25), QPointF(x + s * 1.5, y - s * 0.05),
              QPointF(x, y + s * 0.95))
    return p


def star_poly(x, y, r1, r2, n=5, rot=0.0):
    pts = []
    for k in range(n * 2):
        r = r1 if k % 2 == 0 else r2
        a = k * math.pi / n - math.pi / 2 + rot
        pts.append(QPointF(x + r * math.cos(a), y + r * math.sin(a)))
    return QPolygonF(pts)


def outlined_text(p, rect, text, fill, outline=QColor(40, 20, 50), w=1):
    p.setPen(outline)
    for dx, dy in ((-w, 0), (w, 0), (0, -w), (0, w), (-w, -w), (w, w)):
        p.drawText(rect.translated(dx, dy), Qt.AlignmentFlag.AlignCenter, text)
    p.setPen(fill)
    p.drawText(rect, Qt.AlignmentFlag.AlignCenter, text)


def roll_item():
    keys = list(ITEMS)
    return random.choices(keys, weights=[ITEMS[k]["w"] for k in keys])[0]


def draw_item_icon(p, kind, x, y, s=1.0, rot=0.0):
    """Icône d'objet (≈ 26 px), utilisée sur les pets, les coffres, les loots."""
    p.save()
    p.translate(x, y)
    p.rotate(rot)
    p.scale(s, s)
    if kind == "blaster":
        p.setPen(mkpen(QColor("#B85A1C"), 1.3))
        p.setBrush(QColor("#FF8A3D"))
        p.drawRoundedRect(QRectF(-12, -6, 22, 9), 3, 3)       # corps
        p.drawRoundedRect(QRectF(-9, 2, 6, 9), 2, 2)          # poignée
        p.setBrush(QColor("#3B6CFF"))
        p.drawRoundedRect(QRectF(8, -5, 7, 7), 2, 2)          # canon bleu
        p.setBrush(QColor("#FFD23F"))
        p.drawEllipse(QPointF(-3, -1.5), 2.2, 2.2)
    elif kind == "marteau":
        p.setPen(mkpen(QColor("#8A5A2B"), 1.3))
        p.setBrush(QColor("#C98A4B"))
        p.drawRoundedRect(QRectF(-2.5, -6, 5, 22), 2, 2)      # manche
        p.setPen(mkpen(QColor("#C9971F"), 1.3))
        p.setBrush(QColor("#FFD23F"))
        p.drawRoundedRect(QRectF(-12, -14, 24, 11), 4, 4)     # tête
        p.setPen(NO_PEN)
        p.setBrush(QColor(255, 255, 255, 120))
        p.drawEllipse(QPointF(-6, -11), 3, 1.6)
    elif kind == "bouclier":
        sh = QPainterPath(QPointF(0, -14))
        sh.cubicTo(QPointF(13, -14), QPointF(13, -8), QPointF(12, 0))
        sh.cubicTo(QPointF(11, 8), QPointF(5, 13), QPointF(0, 15))
        sh.cubicTo(QPointF(-5, 13), QPointF(-11, 8), QPointF(-12, 0))
        sh.cubicTo(QPointF(-13, -8), QPointF(-13, -14), QPointF(0, -14))
        p.setPen(mkpen(QColor("#1F3FA8"), 1.4))
        p.setBrush(QColor("#4A90FF"))
        p.drawPath(sh)
        f = QFont("Segoe UI", 8)
        f.setBold(True)
        p.setFont(f)
        p.setPen(QColor("#FFFFFF"))
        p.drawText(QRectF(-10, -9, 20, 16), Qt.AlignmentFlag.AlignCenter, "H")
    elif kind.startswith("potion"):
        liq = {"potion_sang": "#E0304A", "potion_vitesse": "#3DDC84",
               "potion_invisible": "#B39DFF", "potion_vol": "#7FD3FF"}[kind]
        fl = QPainterPath(QPointF(-3, -13))
        fl.lineTo(QPointF(3, -13))
        fl.lineTo(QPointF(3, -6))
        fl.cubicTo(QPointF(11, -2), QPointF(11, 12), QPointF(0, 13))
        fl.cubicTo(QPointF(-11, 12), QPointF(-11, -2), QPointF(-3, -6))
        fl.closeSubpath()
        p.setPen(mkpen(QColor("#6A5A80"), 1.3))
        p.setBrush(QColor(235, 240, 255, 200))
        p.drawPath(fl)
        p.save()
        p.setClipPath(fl)
        p.setPen(NO_PEN)
        p.setBrush(QColor(liq))
        p.drawRect(QRectF(-12, 1, 24, 14))
        p.setBrush(QColor(255, 255, 255, 110))
        p.drawEllipse(QPointF(-4, 6), 2, 3)
        p.restore()
        p.setPen(NO_PEN)
        p.setBrush(QColor("#C98A4B"))
        p.drawRoundedRect(QRectF(-4, -16, 8, 4), 1.5, 1.5)   # bouchon
    elif kind == "trottinette":
        p.setPen(mkpen(QColor("#1F7A99"), 1.4))
        p.setBrush(QColor("#5EE6FF"))
        p.drawRoundedRect(QRectF(-14, 2, 22, 4), 2, 2)        # plateau
        p.drawLine(QPointF(8, 4), QPointF(14, -12))            # guidon
        p.drawLine(QPointF(10, -12), QPointF(18, -12))
        p.setBrush(QColor("#2B2B3A"))
        p.drawEllipse(QPointF(-11, 8), 4, 4)
        p.drawEllipse(QPointF(9, 8), 4, 4)
    elif kind == "banane":
        b = QPainterPath(QPointF(-12, -2))
        b.cubicTo(QPointF(-8, 10), QPointF(8, 10), QPointF(13, -4))
        b.cubicTo(QPointF(8, 4), QPointF(-6, 5), QPointF(-12, -2))
        p.setPen(mkpen(QColor("#B39A1F"), 1.3))
        p.setBrush(QColor("#FFE24A"))
        p.drawPath(b)
        p.setPen(NO_PEN)
        p.setBrush(QColor("#6B4A1F"))
        p.drawEllipse(QPointF(12, -4), 1.6, 1.6)
    elif kind == "fumigene":
        p.setPen(mkpen(QColor("#4E5468"), 1.3))
        p.setBrush(QColor("#9AA0B4"))
        p.drawRoundedRect(QRectF(-8, -8, 16, 18), 5, 5)
        p.setPen(mkpen(QColor("#6B4A1F"), 1.5))
        p.drawLine(QPointF(0, -8), QPointF(4, -14))
        p.setPen(NO_PEN)
        p.setBrush(QColor("#FF8A3D"))
        p.drawEllipse(QPointF(4.5, -14.5), 2.2, 2.2)
    elif kind == "anneau":
        p.setPen(mkpen(QColor("#C9971F"), 2.6))
        p.setBrush(NO_BRUSH)
        p.drawEllipse(QPointF(0, 2), 8, 8)
        p.setPen(NO_PEN)
        p.setBrush(QColor("#FF7FA0"))
        p.drawPolygon(QPolygonF([QPointF(0, -12), QPointF(6, -6), QPointF(0, -2), QPointF(-6, -6)]))
        p.setBrush(QColor(255, 255, 255, 170))
        p.drawEllipse(QPointF(-2, -8), 1.6, 1.6)
    elif kind == "fleur":
        p.setPen(mkpen(QColor("#2F8F5B"), 2))
        p.drawLine(QPointF(0, 14), QPointF(0, -2))
        p.setPen(NO_PEN)
        p.setBrush(QColor("#3DDC84"))
        p.drawEllipse(QPointF(4, 6), 4, 2)
        for i in range(5):
            a = i * 2 * math.pi / 5
            p.setBrush(QColor("#FF7FA0"))
            p.drawEllipse(QPointF(math.cos(a) * 6, -4 + math.sin(a) * 6), 4, 4)
        p.setBrush(QColor("#FFD23F"))
        p.drawEllipse(QPointF(0, -4), 3, 3)
    elif kind == "biscuit":
        p.setPen(mkpen(QColor("#8A5A2B"), 1.2))
        p.setBrush(QColor("#E0B070"))
        p.drawEllipse(QPointF(0, 0), 10, 10)
        p.setPen(NO_PEN)
        p.setBrush(QColor("#5A3A1F"))
        for dx, dy in ((-4, -3), (3, -4), (1, 3), (-3, 4), (5, 1)):
            p.drawEllipse(QPointF(dx, dy), 1.6, 1.6)
    elif kind == "jetpack":
        p.setPen(mkpen(QColor("#4E5468"), 1.3))
        p.setBrush(QColor("#B9BFD2"))
        p.drawRoundedRect(QRectF(-9, -12, 18, 22), 5, 5)
        p.setBrush(QColor("#6F7590"))
        p.drawRoundedRect(QRectF(-8, 8, 6, 5), 1.5, 1.5)
        p.drawRoundedRect(QRectF(2, 8, 6, 5), 1.5, 1.5)
        p.setPen(NO_PEN)
        p.setBrush(QColor("#FF8A3D"))
        p.drawPolygon(QPolygonF([QPointF(-7, 13), QPointF(-3, 13), QPointF(-5, 19)]))
        p.drawPolygon(QPolygonF([QPointF(3, 13), QPointF(7, 13), QPointF(5, 19)]))
        p.setBrush(QColor("#FF5C8A"))
        p.drawEllipse(QPointF(0, -4), 3, 3)
    elif kind == "ballon":
        p.setPen(mkpen(QColor("#B0202F"), 1.2))
        p.setBrush(QColor("#FF5C6C"))
        p.drawEllipse(QPointF(0, -6), 10, 12)
        p.setPen(NO_PEN)
        p.setBrush(QColor(255, 255, 255, 150))
        p.drawEllipse(QPointF(-4, -10), 2.5, 3.5)
        p.setPen(mkpen(QColor("#B0202F"), 1.2))
        p.drawPolygon(QPolygonF([QPointF(-2, 6), QPointF(2, 6), QPointF(0, 8)]))
        p.setPen(mkpen(QColor("#6B4A1F"), 1.0))
        p.drawLine(QPointF(0, 8), QPointF(2, 16))
    elif kind == "fusee":
        p.setPen(mkpen(QColor("#5A5F75"), 1.2))
        p.setBrush(QColor("#F4F4F8"))
        p.drawRoundedRect(QRectF(-5, -10, 10, 20), 5, 5)
        p.setBrush(QColor("#E0304A"))
        p.drawPolygon(QPolygonF([QPointF(-5, -8), QPointF(0, -16), QPointF(5, -8)]))
        p.drawPolygon(QPolygonF([QPointF(-5, 6), QPointF(-10, 12), QPointF(-5, 10)]))
        p.drawPolygon(QPolygonF([QPointF(5, 6), QPointF(10, 12), QPointF(5, 10)]))
        p.setPen(NO_PEN)
        p.setBrush(QColor("#5EE6FF"))
        p.drawEllipse(QPointF(0, -3), 2.5, 2.5)
        p.setBrush(QColor("#FF8A3D"))
        p.drawPolygon(QPolygonF([QPointF(-3, 10), QPointF(3, 10), QPointF(0, 17)]))
    elif kind == "telephone":
        p.setPen(mkpen(QColor("#2A2D3A"), 1.4))
        p.setBrush(QColor("#3A3F52"))
        p.drawRoundedRect(QRectF(-6, -11, 12, 22), 3, 3)
        p.setPen(NO_PEN)
        p.setBrush(QColor("#9FD8FF"))
        p.drawRoundedRect(QRectF(-4.5, -8.5, 9, 15), 1.5, 1.5)
    elif kind == "carnet":
        p.setPen(mkpen(QColor("#8A3B5E"), 1.3))
        p.setBrush(QColor("#FF9ECF"))
        p.drawRoundedRect(QRectF(-9, -11, 18, 22), 2, 2)
        p.setPen(mkpen(QColor("#FFFFFF"), 1.2))
        p.drawLine(QPointF(-5, -3), QPointF(5, -3))
        p.drawLine(QPointF(-5, 2), QPointF(3, 2))
        p.setPen(NO_PEN)
        p.setBrush(QColor("#FFFFFF"))
        p.drawPath(heart_path(0, -7, 4))
    elif kind == "peluche":
        p.setPen(mkpen(QColor("#7A4E24"), 1.2))
        p.setBrush(QColor("#C98A4B"))
        for ex in (-7, 7):
            p.drawEllipse(QPointF(ex, -9), 4, 4)
        p.drawEllipse(QPointF(0, 0), 10, 10)
        p.setPen(NO_PEN)
        p.setBrush(QColor("#2A1A10"))
        for ex in (-3.5, 3.5):
            p.drawEllipse(QPointF(ex, -1), 1.3, 1.3)
        p.setBrush(QColor("#FF7FA0"))
        p.drawEllipse(QPointF(0, 3), 2.2, 1.5)
    p.restore()
