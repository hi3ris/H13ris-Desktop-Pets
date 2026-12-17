"""Jouets : friandises et balle."""
import math
import random
import time

from PyQt6.QtCore import QPointF, QRectF, Qt
from PyQt6.QtGui import QColor, QCursor, QPainter, QPainterPath, QPolygonF, QRadialGradient
from PyQt6.QtWidgets import QWidget

from .config import GRAVITY, GROUND, RUN_SPEED, W
from .util import NO_PEN, mkpen, rnd
from .overlays import Overlay


# --------------------------------------------------------------------------- #
# Jouets : friandises à donner, balle à lancer (attrape-la, lance-la : ils courent)
# --------------------------------------------------------------------------- #
BALL_R = 15
BALL_BOX = 48
BALL_PLAY = 30.0          # s pendant lesquels la balle les intéresse après un lancer
SNACK_BOX = 44
SNACKS = ("cookie", "donut", "part_gateau", "bonbon")
FEED_LINES = ["Miam !", "Trop bon !", "Encore !", "*crunch crunch*", "Merci H13ris !", "Délicieux !"]
BALL_LINES = ["Balle !!", "À moi !", "Je l'ai !", "Passe !", "BUT !", "Lance encore !"]


class Ball(QWidget):
    """Balle de plage : on l'attrape et on la lance à la souris ; elle rebondit sur les écrans et les fenêtres."""

    def __init__(self, world, x, y, vx=0.0, vy=0.0):
        super().__init__(None, Qt.WindowType.FramelessWindowHint
                         | Qt.WindowType.WindowStaysOnTopHint
                         | Qt.WindowType.Tool
                         | Qt.WindowType.NoDropShadowWindowHint)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
        self.setFixedSize(BALL_BOX, BALL_BOX)
        self.setCursor(Qt.CursorShape.OpenHandCursor)
        self.world = world
        self.x, self.y, self.vx, self.vy = x, y, vx, vy
        self.spin = 0.0
        self.on_ground = False
        self.drag_off = None
        self.hist = []
        self.idle_t = 0.0
        self.place()
        if world.visible and not world.paused:
            self.show()

    def bottom(self):
        return self.y + BALL_R

    def place(self):
        self.move(int(self.x - BALL_BOX / 2), int(self.y - BALL_BOX / 2))
        self.update()

    def kick(self, vx, vy):
        self.vx, self.vy, self.on_ground = vx, vy, False

    def step(self, dt):
        if self.drag_off is not None or dt <= 0:
            return
        T = self.world.terrain
        prev_b = self.bottom()
        if not self.on_ground or T.ground_at(self.x, prev_b, tol=2) is None \
                or abs(T.ground_at(self.x, prev_b, tol=2).yb - prev_b) > 2:
            self.on_ground = False
            self.vy += GRAVITY * 0.75 * dt
        self.x += self.vx * dt
        self.y += self.vy * dt
        lo, hi = T.x0 + BALL_R, T.x1 - BALL_R
        if self.x < lo or self.x > hi:
            self.x = max(lo, min(hi, self.x))
            self.vx = -self.vx * 0.7
        top = T.sky(self.x, self.y)[0]
        if self.y - BALL_R < top:
            self.y, self.vy = top + BALL_R, abs(self.vy) * 0.5
        g = T.ground_at(self.x, prev_b)
        if g is not None and self.vy >= 0 and self.bottom() >= g.yb:
            self.y = g.yb - BALL_R
            if self.vy > 140:
                self.vy = -self.vy * 0.62
                self.vx *= 0.9
            else:
                self.vy, self.on_ground = 0.0, True
        elif g is None and self.y > T.max_yb + 300:
            seg = T.segs[0]
            self.x, self.y, self.vx, self.vy = (seg.x0 + seg.x1) / 2, seg.top + 60, 0.0, 0.0
        if self.on_ground:
            self.vx *= max(0.0, 1 - 1.4 * dt)
            if abs(self.vx) < 6:
                self.vx = 0.0
        self.spin += self.vx * dt / BALL_R
        self.idle_t = self.idle_t + dt if (self.on_ground and self.vx == 0) else 0.0
        self.place()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        c = BALL_BOX / 2
        p.setPen(NO_PEN)
        p.setBrush(QColor(0, 0, 0, 40))
        p.drawEllipse(QPointF(c, c + BALL_R - 1), BALL_R * 0.8, 3)
        p.save()
        p.translate(c, c)
        p.rotate(math.degrees(self.spin))
        cols = ["#FF5A5F", "#FFD23F", "#3EC1F3", "#7BE07B", "#FF5A5F", "#B58CFF"]
        r = BALL_R
        for i, col in enumerate(cols):                         # quartiers de couleur
            path = QPainterPath()
            path.moveTo(0, 0)
            path.arcTo(QRectF(-r, -r, 2 * r, 2 * r), i * 60, 60)
            path.closeSubpath()
            p.setBrush(QColor(col))
            p.drawPath(path)
        p.setBrush(QColor("#FFFFFF"))
        p.drawEllipse(QPointF(0, 0), 4.2, 4.2)
        p.restore()
        g = QRadialGradient(QPointF(c - 5, c - 6), r * 1.2)
        g.setColorAt(0, QColor(255, 255, 255, 150))
        g.setColorAt(0.45, QColor(255, 255, 255, 0))
        g.setColorAt(1, QColor(40, 20, 60, 60))
        p.setBrush(g)
        p.setPen(mkpen(QColor("#5B3A70"), 1.2))
        p.drawEllipse(QPointF(c, c), r, r)
        p.end()

    # ---------- souris : attraper / lancer ----------
    def mousePressEvent(self, e):
        if e.button() == Qt.MouseButton.LeftButton:
            g = e.globalPosition()
            self.drag_off = g - QPointF(self.x, self.y)
            self.hist = [(time.monotonic(), g)]
            self.vx = self.vy = 0.0
            self.setCursor(Qt.CursorShape.ClosedHandCursor)
        elif e.button() == Qt.MouseButton.RightButton:
            self.world.menu.popup(e.globalPosition().toPoint())

    def mouseMoveEvent(self, e):
        if self.drag_off is None:
            return
        g = e.globalPosition()
        pos = g - self.drag_off
        self.x, self.y = pos.x(), pos.y()
        now = time.monotonic()
        self.hist = [h for h in self.hist if now - h[0] < 0.1] + [(now, g)]
        self.place()

    def mouseReleaseEvent(self, e):
        if self.drag_off is None:
            return
        self.drag_off = None
        self.setCursor(Qt.CursorShape.OpenHandCursor)
        vx = vy = 0.0
        if len(self.hist) >= 2:
            (t0, p0), (t1, p1) = self.hist[0], self.hist[-1]
            d = max(t1 - t0, 1e-3)
            vx, vy = (p1.x() - p0.x()) / d, (p1.y() - p0.y()) / d
        v = math.hypot(vx, vy)
        if v > 1800:
            vx, vy = vx / v * 1800, vy / v * 1800
        self.kick(vx, vy)
        self.world.toys.on_throw()

    def kill(self):
        self.hide()
        self.deleteLater()


class Snack(Overlay):
    """Friandise qui tombe du curseur et attend d'être mangée."""

    def __init__(self, kind, x, y):
        super().__init__(SNACK_BOX)
        self.kind, self.x, self.y = kind, x, y
        self.vy = 0.0
        self.landed = False
        self.seg = None
        self.age = 0.0
        self.eater = None
        self.rot = rnd(-20, 20)
        self.place()
        self.show()

    def place(self):
        self.move(int(self.x - SNACK_BOX / 2), int(self.y - SNACK_BOX + 6))
        self.update()

    def step(self, dt, T):
        self.age += dt
        if self.landed:
            return
        prev = self.y
        self.vy += GRAVITY * 0.6 * dt
        self.y += self.vy * dt
        g = T.ground_at(self.x, prev)
        if g is not None and self.y >= g.yb:
            self.y, self.vy, self.landed, self.seg = g.yb, 0.0, True, g
            self.rot = 0.0
        elif g is None and self.y > T.max_yb + 200:
            seg = T.seg_near(self.x, T.max_yb)
            self.y, self.landed, self.seg = seg.yb, True, seg
        self.place()

    def paint(self, p):
        c = SNACK_BOX / 2
        p.translate(c, SNACK_BOX - 14)
        p.rotate(self.rot)
        p.setPen(NO_PEN)
        p.setBrush(QColor(0, 0, 0, 40))
        p.drawEllipse(QPointF(0, 8), 13, 3)
        k = self.kind
        if k == "cookie":
            p.setPen(mkpen(QColor("#9A6131"), 1.4))
            p.setBrush(QColor("#E0A869"))
            p.drawEllipse(QPointF(0, 0), 13, 11)
            p.setPen(NO_PEN)
            p.setBrush(QColor("#4A2A16"))
            for dx, dy in ((-5, -3), (4, -4), (0, 3), (6, 3), (-6, 4)):
                p.drawEllipse(QPointF(dx, dy), 1.9, 1.9)
        elif k == "donut":
            p.setPen(mkpen(QColor("#B07A3E"), 1.3))
            p.setBrush(QColor("#E9B26B"))
            p.drawEllipse(QPointF(0, 0), 14, 10)
            p.setBrush(QColor("#FF8FC8"))
            p.setPen(NO_PEN)
            p.drawEllipse(QPointF(0, -1.5), 11.5, 7.5)
            p.setBrush(QColor(255, 255, 255, 0))
            p.setPen(mkpen(QColor("#B07A3E"), 1.2))
            p.setBrush(QColor("#7A4A22"))
            p.drawEllipse(QPointF(0, -1), 3.6, 2.4)
            p.setPen(NO_PEN)
            for i, col in enumerate(("#FFFFFF", "#7BE07B", "#3EC1F3", "#FFD23F")):
                a = i * 1.6 + 0.4
                p.setBrush(QColor(col))
                p.drawRoundedRect(QRectF(math.cos(a) * 7.5 - 1.5, math.sin(a) * 4.5 - 1.5 - 1, 3.2, 1.6), 0.8, 0.8)
        elif k == "part_gateau":
            poly = QPolygonF([QPointF(-13, 6), QPointF(13, 6), QPointF(13, -4), QPointF(-13, -10)])
            p.setPen(mkpen(QColor("#A8667A"), 1.3))
            p.setBrush(QColor("#FFE4EC"))
            p.drawPolygon(poly)
            p.setBrush(QColor("#FF7AA8"))
            p.drawRect(QRectF(-13, -1, 26, 3))
            p.setPen(NO_PEN)
            p.setBrush(QColor("#E0303F"))
            p.drawEllipse(QPointF(-6, -11), 3.2, 3.2)
        else:
            p.setPen(mkpen(QColor("#7A2DB0"), 1.2))
            p.setBrush(QColor("#B58CFF"))
            p.drawEllipse(QPointF(0, 0), 8, 8)
            p.setBrush(QColor("#E2D2FF"))
            p.drawPolygon(QPolygonF([QPointF(-8, 0), QPointF(-15, -5), QPointF(-15, 5)]))
            p.drawPolygon(QPolygonF([QPointF(8, 0), QPointF(15, -5), QPointF(15, 5)]))
            p.setPen(mkpen(QColor("#FFFFFF"), 1.6))
            p.drawArc(QRectF(-4, -4, 8, 8), 30 * 16, 120 * 16)


class Toys:
    def __init__(self, world):
        self.w = world
        self.ball = None
        self.snacks = []
        self.play_t = 0.0
        self.chasers = []
        self.steer_t = 0.0
        self.fed = 0

    # ---------- qui peut jouer ? ----------
    def free(self, p):
        w = self.w
        return (p.active() and p.state in ("idle", "walk") and p.fly_t <= 0 and not p.busy
                and p.duty is None and p.opening is None and p.ride_on is None and p.rider is None
                and not p.is_idol and w.role is None and not w.war.active
                and (p not in w.pets or w.duo is None) and not w.fanmeet.active)

    def players(self):
        return [p for p in self.w.pets + self.w.family.alive()
                if self.free(p) and getattr(p, "stage", "adulte") != "bébé"]

    def nudge(self, cands, n):
        """Réveille l'attention des n plus proches (décision au prochain pas)."""
        for p in cands[:n]:
            if p.state == "sleep":
                p.wake(None)
            if p.state == "idle":
                p.timer = min(p.timer, rnd(0.05, 0.4))

    # ---------- friandises ----------
    def feed(self, n=1, at_cursor=True):
        T = self.w.terrain
        cur = QCursor.pos()
        made = []
        for i in range(n):
            if at_cursor and n == 1:
                x, y = cur.x(), cur.y()
            else:
                target = random.choice(self.w.pets)
                x = T.clamp_x(target.cx() + rnd(-260, 260))
                top, _ = T.sky(x, target.feet())
                y = top + rnd(10, 80)
            s = Snack(random.choice(SNACKS), x, y)
            s.setVisible(self.w.visible and not self.w.paused)
            self.snacks.append(s)
            made.append(s)
        for p in self.w.pets:
            if p.active() and p.state in ("idle", "walk") and random.random() < 0.6:
                p.say(random.choice(["Oh ! À manger !", "C'est pour moi ?", "Miam en vue !"]), 1.6)
                break
        return made

    def eat(self, p, s):
        s.eater = None
        if s in self.snacks:
            self.snacks.remove(s)
        s.kill()
        p.hunger = min(100.0, getattr(p, "hunger", 80.0) + 35)
        p.energy = min(100.0, p.energy + 8)
        p.fun = min(100.0, p.fun + 6)
        p.face_snack = None
        p.set_expr("happy", 2.0)
        p.emit("heart", 2, y=GROUND - 80)
        p.emit("dust", 3, x=W / 2 + 16 * p.facing, y=GROUND - 30, spread=8)
        p.say(random.choice(FEED_LINES), 1.8)
        p.go_idle(rnd(1.2, 2.0))
        self.fed += 1
        if p in self.w.pets:
            self.w.bond = min(100.0, self.w.bond + 0.5)

    # ---------- balle ----------
    def throw_ball(self, at_cursor=True):
        T = self.w.terrain
        if at_cursor:
            cur = QCursor.pos()
            x, y = cur.x(), cur.y()
        else:
            p = random.choice(self.w.pets)
            x, y = p.cx(), p.feet() - 160
        vx, vy = random.choice((-1, 1)) * rnd(250, 520), -rnd(250, 500)
        if self.ball is None:
            self.ball = Ball(self.w, T.clamp_x(x), y, vx, vy)
        else:
            self.ball.x, self.ball.y = T.clamp_x(x), y
            self.ball.kick(vx, vy)
            self.ball.setVisible(self.w.visible and not self.w.paused)
        self.on_throw()
        return self.ball

    def put_away(self):
        if self.ball is not None:
            self.ball.kill()
            self.ball = None
        self.chasers, self.play_t = [], 0.0

    def on_throw(self):
        self.play_t = BALL_PLAY
        b = self.ball
        cands = sorted(self.players(), key=lambda q: abs(q.cx() - b.x))
        self.nudge(cands, 3)
        if cands and random.random() < 0.7:
            cands[0].say(random.choice(BALL_LINES[:3]), 1.2)

    # ---------- cerveau ----------
    def decide(self, p):
        """Appelé quand p cherche quoi faire : friandise ou balle ? (True = occupé)."""
        if not self.free(p) or getattr(p, "stage", "adulte") == "bébé":
            return False
        T = self.w.terrain
        free_snacks = [s for s in self.snacks if s.landed and (s.eater is None or s.eater is p)]
        if free_snacks:
            s = min(free_snacks, key=lambda s: abs(s.x - p.cx()) + abs(s.y - p.feet()))
            s.eater = p                                         # on a toujours faim d'une friandise
            if abs(s.x - p.cx()) < 24 and abs(s.y - p.feet()) < 8:
                self.eat(p, s)
            else:
                p.go_to(s.x, s.seg, RUN_SPEED * 0.8)
            return True
        b = self.ball
        if b is not None and self.play_t > 0 and p.fun < 99.5 and (p in self.chasers or len(self.chasers) < 3):
            if p not in self.chasers:
                self.chasers.append(p)
            seg = T.ground_at(b.x, b.bottom()) or T.seg_near(b.x, b.bottom())
            p.go_to(b.x, seg, RUN_SPEED)
            return True
        return False

    def tick(self, dt):
        w = self.w
        T = w.terrain
        for s in list(self.snacks):
            s.step(dt, T)
            if s.landed and s.age > 1.2 and s.eater is None:
                cands = sorted(self.players(), key=lambda q: abs(q.cx() - s.x))
                self.nudge(cands, 1)
            e = s.eater
            if e is not None:
                if not self.free(e):
                    s.eater = None
                elif s.landed and abs(s.x - e.cx()) < 26 and abs(s.y - e.feet()) < 8:
                    self.eat(e, s)
            if s.age > 600 and s in self.snacks:                   # oubliée : elle disparaît
                self.snacks.remove(s)
                s.kill()
        b = self.ball
        if b is None:
            return
        b.step(dt)
        if b.drag_off is not None:
            return
        self.play_t = max(0.0, self.play_t - dt)
        self.chasers = [p for p in self.chasers if self.free(p)] if self.play_t > 0 else []
        self.steer_t -= dt
        for p in self.chasers:
            near_x = abs(p.cx() - b.x) < 40
            near_y = -60 < p.feet() - b.bottom() < 30
            if near_x and near_y and p.grounded():
                # tir ! vers le centre de l'écran ou vers un autre joueur
                others = [q for q in self.chasers if q is not p]
                if others and random.random() < 0.6:
                    q = random.choice(others)
                    dirn = 1 if q.cx() > p.cx() else -1
                else:
                    seg = p.seg or T.seg_near(p.cx(), p.feet())
                    dirn = 1 if (seg.x0 + seg.x1) / 2 > p.cx() else -1
                    if random.random() < 0.3:
                        dirn = -dirn
                p.facing = dirn
                b.kick(dirn * rnd(320, 720), -rnd(260, 620))
                p.attack_t = 0.3
                p.hop(200)
                p.fun = min(100.0, p.fun + 5)
                p.stamina = max(0.0, p.stamina - 4)
                if random.random() < 0.35:
                    p.say(random.choice(BALL_LINES), 1.2)
                self.play_t = max(self.play_t, 6.0)
                if p.stamina < 20 or p.fun > 97:                     # il a assez joué
                    self.chasers.remove(p)
                    p.go_idle(rnd(3, 6))
                    p.say("Pause !", 1.4)
                break
        if self.steer_t <= 0:
            self.steer_t = 0.3
            seg = T.ground_at(b.x, b.bottom()) or T.seg_near(b.x, b.bottom())
            for p in self.chasers:
                if p.state in ("idle", "walk") and p.grounded():
                    p.go_to(b.x + (b.vx * 0.25), seg, RUN_SPEED)

    def set_visible(self, on):
        for s in self.snacks:
            s.setVisible(on)
        if self.ball is not None:
            self.ball.setVisible(on)

    def clear(self):
        self.put_away()
        for s in self.snacks:
            s.kill()
        self.snacks = []
