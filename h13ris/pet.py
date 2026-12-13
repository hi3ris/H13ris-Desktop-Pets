"""Un pet (Hybris, Iblis) : physique, animation, rendu, souris."""
import math
import random
import time
import webbrowser

from PyQt6.QtCore import QPointF, QRectF, Qt
from PyQt6.QtGui import (QColor, QCursor, QFont, QFontMetrics, QLinearGradient, QPainter, QPainterPath,
    QPolygonF, QRadialGradient)
from PyQt6.QtWidgets import QWidget

from .config import (ECO_PARTICLES, FLIGHT, FLIGHT_ITEMS, FLY_LINES, GRAVITY, GROUND, H, HIT_WORDS, HUNT,
    INK, ITEMS, PET_LINES, SKINS, W, WALK_SPEED)
from .util import NO_BRUSH, NO_PEN, draw_item_icon, heart_path, hsl, mkpen, outlined_text, rnd, star_poly


# --------------------------------------------------------------------------- #
# Un pet
# --------------------------------------------------------------------------- #
class Pet(QWidget):
    def __init__(self, name, world, skin=None, size=1.0):
        super().__init__(None, Qt.WindowType.FramelessWindowHint
                         | Qt.WindowType.WindowStaysOnTopHint
                         | Qt.WindowType.Tool
                         | Qt.WindowType.NoDropShadowWindowHint)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
        self.setFixedSize(W, H)
        self.setWindowTitle(name)

        self.name, self.world = name, world
        sk = skin or SKINS[name]
        self.sk = sk
        self.size = size
        self.is_kid = False
        self.eye_k = 1.0
        self.cry_t = 0.0
        self.accessory = None
        self.stage = "adulte"                   # les fondateurs sont des adultes (immortels)
        # vie de famille (fondateurs compris)
        self.hunger, self.social = 80.0, 80.0
        self.persona = []
        self.duty = None
        self.work_t = self.study_t = 0.0
        self.helping = None
        self.hw_day = None
        self.fam_cd = 0.0
        # fan meeting : objet de fan tenu en main (lightstick, téléphone, selfie)
        self.fan_prop, self.fan_hue, self.fan_stick = None, 300.0, "rond"
        self.is_idol = False
        self.ad_url = None                      # lien d'un message sponsorisé en cours
        self.c_body = hsl(*sk["body"])
        self.c_light = self.c_body.lighter(128)
        self.c_shade = self.c_body.darker(118)
        self.c_line = self.c_body.darker(165)
        self.c_belly = hsl(*sk["belly"])
        self.c_horn, self.c_horn_line = QColor(sk["horn"]), QColor(sk["horn_line"])
        self.c_blush = QColor(sk["blush"])
        self.c_iris_top, self.c_iris_bot = QColor(sk["iris_top"]), QColor(sk["iris_bot"])
        self.partner = None

        # physique / états : fall, drag, idle, walk, sleep, ko, tunnel, ride, ghost, gone
        self.x = self.y = self.vx = self.vy = 0.0
        self.facing = 1
        self.state, self.timer = "fall", 0.0
        self.target_x, self.speed = 0.0, WALK_SPEED
        self.airborne = False
        self.busy = False
        self.seg = None
        self.blocked = False
        self.vel = 0.0
        self._last_cx = None
        # anim
        self.t = rnd(0, 10)
        self.breath_T = rnd(3.0, 4.2)
        self.walk_phase = 0.0
        self.blink, self.next_blink, self.double_blink = 0.0, rnd(2, 5), False
        self.squash = 1.0
        self.look = QPointF(0, 0)
        self.tilt = self.tilt_target = self.tilt_hold = 0.0
        self.tail_a = self.tail_v = 0.0
        self.arm_up = self.hugging = False
        self.spark = 0.0
        self.expr, self.expr_t = None, 0.0     # happy / wink / pout / surprised
        self.dizzy = 0.0
        self.bubble, self.bubble_t, self.talk_t = None, 0.0, 0.0
        self.land_msg = None
        self.particles = []
        # bataille / chasse
        self.hp, self.hp_show = 100.0, 0.0
        self.hurt = self.attack_t = 0.0
        self.mood = None                        # war / hunt / scared
        self.berserk = False                    # guerre totale : aura de rage
        self.role = None                        # hunter / prey / None
        self.pending_ko = False
        self.floaters = []
        self.cloud_t = 0.0
        self.shake = 0.0
        # humeur
        self.stamina = 100.0
        self.energy = rnd(70, 100)
        self.fun = rnd(50, 90)
        # objets
        self.item, self.ammo = None, 0
        self.shield = 0
        self.veh_t = self.speed_t = self.invis_t = self.smoke_t = 0.0
        self.show_item_t = 0.0
        self.show_item = None
        self.camo = False
        self.still_t = 0.0
        self.opening, self.open_phase = None, None
        self.open_t = self.loot_wait = 0.0
        # tunnel / fantôme / portage
        self.tunnel = None
        self.tunnel_cd = 0.0
        self.fly_t, self.fly_kind = 0.0, None
        self.fly_speed = self.fly_vspeed = self.fly_alt = 0.0
        self.was_flying = False
        self.ghost_t = 0.0
        self.gone = False
        self.ride_on = None
        self.rider = None
        self.ai = {}
        # souris
        self.drag_off = None
        self.press_pos = None
        self.moved = False
        self.drag_hist = []
        self.clicks = []

    # ---------- helpers ----------
    def cx(self):
        return self.x + W / 2

    def feet(self):
        return self.y + GROUND

    def grounded(self):
        return (not self.airborne and self.fly_t <= 0
                and self.state not in ("fall", "drag", "tunnel", "ghost", "gone", "ride"))

    def flying(self):
        return self.fly_t > 0 and self.state in ("idle", "walk")

    def active(self):
        return self.state not in ("ghost", "gone")

    def moving(self):
        return self.state in ("walk", "fall", "drag") or self.airborne or abs(self.vel) > 20

    def hidden(self):
        return (self.camo or self.invis_t > 0 or self.smoke_t > 0
                or self.state in ("tunnel", "ghost", "gone"))

    def alpha(self):
        if self.state == "ghost":
            return 0.55 * min(1.0, self.ghost_t / 1.0)
        if self.invis_t > 0:
            return 0.22
        if self.camo:
            return 0.42
        if self.smoke_t > 0:
            return 0.6
        return 1.0

    def say(self, text, dur=2.6):
        self.bubble, self.bubble_t = text, dur
        self.talk_t = min(1.2, dur * 0.45)

    def set_expr(self, e, dur):
        self.expr, self.expr_t = e, dur

    def go_idle(self, dur=None):
        self.state = "idle"
        self.timer = dur if dur is not None else rnd(1.5, 4)

    def walk_to(self, target_cx, speed=WALK_SPEED):
        if self.state not in ("idle", "walk"):
            return False
        self.target_x = self.world.terrain.clamp_x(target_cx)
        self.speed = speed
        self.state = "walk"
        self.blocked = False
        return True

    def go_to(self, x, seg=None, speed=WALK_SPEED):
        """Marche jusqu'à x (sur seg) ; creuse un tunnel si c'est inaccessible à pied."""
        T = self.world.terrain
        if self.state not in ("idle", "walk"):
            return False
        if self.fly_t > 0:                                   # en vol : tout droit
            return self.walk_to(x, speed)
        if seg is None:
            seg = T.seg_near(x, self.feet())
        cur = self.seg or T.ground_at(self.cx(), self.feet()) or T.seg_near(self.cx(), self.feet())
        if seg is not None and not T.reachable(cur, seg):
            if self.tunnel_cd <= 0 and not self.airborne:
                self.tunnel_to(T.clamp_x(x, seg), seg)
                return True
            return False
        return self.walk_to(T.clamp_x(x, seg) if seg else x, speed)

    def speed_now(self):
        m = 1.0
        if self.veh_t > 0:
            m *= 2.3
        if self.speed_t > 0:
            m *= 1.7
        if self.speed > 120 and self.stamina <= 0.5:
            m *= 0.55
        if self.rider is not None:
            m *= 0.8
        return self.speed * m

    def sleep(self, dur=None):
        if self.state not in ("idle", "walk") or self.fly_t > 0:
            return
        self.state, self.timer = "sleep", dur if dur else rnd(12, 30)

    def wake(self, msg="Hein ? Quoi ?"):
        if self.state == "sleep":
            self.go_idle(2)
            if msg:
                self.say(msg, 1.8)
            self.set_expr("surprised", 0.6)
            self.hop(260)

    def hop(self, v=380):
        if self.grounded():
            self.airborne, self.vy, self.squash = True, -v, 1.16
            self.tail_v -= 4

    def launch(self, vx, vy):
        if self.state in ("ghost", "gone", "tunnel"):
            return
        if self.ride_on is not None:
            self.dismount(False)
        self.state, self.vx, self.vy, self.airborne = "fall", vx, vy, False
        self.camo = False

    def face(self, other):
        self.facing = 1 if other.cx() > self.cx() else -1

    def emit(self, kind, n, x=None, y=None, spread=12):
        x = W / 2 if x is None else x
        y = GROUND - 50 if y is None else y
        if getattr(self.world, "eco", False):              # mode éco : moitié moins, plafonnées
            n = min((n + 1) // 2, ECO_PARTICLES - len(self.particles))
        for _ in range(n):
            pt = dict(k=kind, x=x + rnd(-spread, spread), y=y + rnd(-spread / 2, spread / 2),
                      age=0.0, s=rnd(0.8, 1.2), ph=rnd(0, 6))
            if kind == "heart":
                pt.update(vx=rnd(-25, 25), vy=rnd(-70, -45), life=rnd(1.0, 1.5))
            elif kind == "dust":
                pt.update(vx=rnd(-55, 55), vy=rnd(-18, -4), life=rnd(0.35, 0.55))
            elif kind == "smoke":
                pt.update(vx=rnd(-30, 30), vy=rnd(-40, -15), life=rnd(1.0, 1.6))
            elif kind == "sparkle":
                pt.update(vx=rnd(-90, 90), vy=rnd(-140, -40), life=rnd(0.4, 0.7))
            elif kind == "snow":
                pt.update(vx=rnd(-110, 110), vy=rnd(-160, -40), life=rnd(0.5, 0.8))
            elif kind == "feather":
                pt.update(vx=rnd(-60, 60), vy=rnd(-90, -30), life=rnd(0.9, 1.4))
            elif kind == "note":
                pt.update(vx=rnd(-20, 20), vy=rnd(-60, -35), life=rnd(1.0, 1.6))
            elif kind == "flash":
                pt.update(vx=0, vy=0, life=0.25)
            elif kind == "flame":
                pt.update(vx=rnd(-30, 30), vy=rnd(60, 140), life=rnd(0.25, 0.45))
            elif kind == "tear":
                pt.update(vx=rnd(-40, 40), vy=rnd(-60, -20), life=rnd(0.5, 0.8))
            self.particles.append(pt)

    def snapshot(self):
        """État publié aux autres instances."""
        return dict(n=self.name, x=round(self.cx()), y=round(self.feet()), vx=round(self.vel),
                    st=self.state, hp=round(self.hp), hid=self.hidden(), gone=self.gone,
                    f=self.facing, it=self.item, veh=self.veh_t > 0, sh=self.shield,
                    fly=self.fly_kind if self.fly_t > 0 else None)

    # ---------- objets ----------
    def give_item(self, kind):
        info = ITEMS.get(kind)
        if not info:
            return
        self.show_item_t = 1.6
        self.show_item = kind
        self.opening, self.open_phase = None, None
        self.emit("sparkle", 6, y=GROUND - 90)
        k = info["kind"]
        if k == "potion":
            if kind == "potion_sang" and self.hp < 95:
                self.drink(kind)
            elif kind == "potion_vitesse":
                self.drink(kind)
            elif kind in ("potion_invisible", "potion_vol") and self.role != "prey":
                self.drink(kind)
            else:
                self.item, self.ammo = kind, 1
        elif k == "flight":
            self.item, self.ammo = kind, 1
            self.say(info["label"] + " !", 1.4)
            if self.role is None:                            # en paix : pour le plaisir
                if self.state == "sleep":
                    self.wake("Oh ?")
                self.use_item()
        elif k == "shield":
            self.shield = 3
            self.say("BlueShield actif !", 1.8)
        elif k == "vehicle":
            self.veh_t = 28.0
            self.say("Vroum !", 1.5)
            self.set_expr("happy", 1.5)
        else:
            self.item, self.ammo = kind, info.get("uses", 1)
            self.say(info["label"] + " !", 1.6)

    def drink(self, kind):
        if kind == "potion_sang":
            self.hp = 100.0
            self.hp_show = 3
            self.emit("heart", 6, y=GROUND - 85)
            self.say("Miam, plein de vie !", 1.6)
        elif kind == "potion_vitesse":
            self.speed_t = 15.0
            self.emit("sparkle", 6, y=GROUND - 60)
            self.say("Turbo !", 1.4)
        elif kind == "potion_invisible":
            self.invis_t = 9.0
            self.say("Pouf, invisible.", 1.4)
        elif kind == "potion_vol":
            self.start_fly(kind)
        self.set_expr("happy", 1.4)

    def use_item(self):
        """Utilise l'objet en main (potion, banane, fumigène). Renvoie True si utilisé."""
        if not self.item:
            return False
        kind = self.item
        if kind.startswith("potion"):
            self.drink(kind)
        elif kind == "banane":
            self.world.drop_trap("banane", self.cx() - self.facing * 46, self.feet(), self)
            self.say("Glisse là-dessus !", 1.4)
        elif kind == "fumigene":
            self.smoke_t = 6.0
            self.emit("smoke", 14, y=GROUND - 40, spread=30)
            self.say("Fumigène !", 1.2)
        elif kind in FLIGHT_ITEMS:
            if not self.start_fly(kind):
                return False
        else:
            return False
        self.item, self.ammo = None, 0
        return True

    def consume_use(self):
        self.ammo -= 1
        if self.ammo <= 0:
            self.say("Plus de munitions !" if self.item == "blaster" else "Cassé...", 1.4)
            self.item, self.ammo = None, 0

    def slip(self):
        if not self.grounded():
            return
        self.launch(self.facing * 170, -340)
        self.dizzy = 2.2
        self.set_expr("surprised", 1.0)
        self.say("Ouups !", 1.4)

    # ---------- tunnel / fantôme / portage ----------
    def tunnel_to(self, x, seg):
        if self.state in ("ghost", "gone", "drag", "ride") or self.fly_t > 0:
            return
        if self.rider is not None:
            self.rider.dismount(True)
        self.state = "tunnel"
        self.tunnel = dict(ph="dig", t=0.0, x=x, seg=seg)
        self.tunnel_cd = 6.0
        self.camo = False
        self.airborne, self.vy = False, 0.0
        if random.random() < 0.5:
            self.say(random.choice(HUNT["tunnel"]), 1.1)

    def tunnel_tick(self, dt):
        tn = self.tunnel
        if tn is None:
            self.go_idle(0.3)
            return
        tn["t"] += dt
        if tn["ph"] == "dig":
            self.squash = 0.62
            if random.random() < dt * 12:
                self.emit("dust", 1, y=GROUND - 2, spread=22)
            if tn["t"] > 0.7:
                tn["ph"], tn["t"] = "under", 0.0
                self.hide()
        elif tn["ph"] == "under":
            if tn["t"] > 0.9:
                seg = tn["seg"]
                self.x = self.world.terrain.clamp_x(tn["x"], seg) - W / 2
                self.y = seg.yb - GROUND
                self.seg = seg
                self.tunnel = None
                self.go_idle(0.4)
                self.setVisible(self.world.visible and not self.world.paused)
                self.emit("dust", 5, y=GROUND - 2, spread=20)
                self.hop(320)

    def die(self, line=None):
        if self.state in ("ghost", "gone"):
            return
        if self.rider is not None:
            self.rider.dismount(True)
        if self.ride_on is not None:
            self.dismount(False)
        self.state, self.ghost_t = "ghost", 3.2
        self.hp, self.item, self.ammo, self.shield = 0.0, None, 0, 0
        self.veh_t = self.invis_t = self.smoke_t = 0.0
        self.fly_t, self.fly_kind, self.was_flying = 0.0, None, False
        self.camo, self.airborne, self.cloud_t = False, False, 0.0
        self.say(line or random.choice(HUNT["prey_dead"]), 2.2)
        self.emit("sparkle", 6, y=GROUND - 60)

    def ghost_tick(self, dt):
        self.ghost_t -= dt
        self.y -= 26 * dt
        self.x += math.sin(self.t * 3) * 10 * dt
        if self.ghost_t <= 0:
            self.state, self.gone = "gone", True
            self.hide()

    def respawn(self, x, seg):
        self.gone = False
        self.state = "idle"
        self.timer = 1.0
        self.hp, self.hp_show = 100.0, 2.0
        self.x, self.y, self.seg = x - W / 2, seg.yb - GROUND, seg
        self.vx = self.vy = 0.0
        self.airborne, self.camo = False, False
        self.setVisible(self.world.visible and not self.world.paused)
        self.emit("sparkle", 8, y=GROUND - 60)
        self.say(random.choice(HUNT["respawn"]), 1.8)
        self.hop(320)

    # ---------- vol ----------
    def start_fly(self, kind):
        if self.state not in ("idle", "walk") or self.airborne or kind not in FLIGHT:
            return False
        if self.rider is not None:
            self.rider.dismount(True)
        dur, sp, vs, alt = FLIGHT[kind]
        self.fly_kind, self.fly_t = kind, dur
        self.fly_speed, self.fly_vspeed = sp, vs
        floor = self.seg.yb if self.seg else self.feet()
        self.fly_alt = floor - rnd(*alt)
        self.was_flying = True
        self.camo, self.airborne, self.vy = False, False, 0.0
        self.tail_v -= 3
        self.emit("sparkle", 5, y=GROUND - 60)
        self.say(FLY_LINES.get(kind, "Je vole !"), 1.4)
        if kind == "fusee":
            self.walk_to(self.cx() + self.facing * 4000, sp)
        return True

    def end_flight(self, popped=False):
        kind = self.fly_kind
        self.fly_t, self.fly_kind, self.was_flying = 0.0, None, False
        if self.state in ("idle", "walk"):
            self.airborne, self.vy = True, 0.0
        if popped or kind == "ballon":
            self.say("Pop !", 1.2)
            self.emit("sparkle", 6, y=GROUND - 120)
            self.set_expr("surprised", 1.2)
        elif kind == "fusee":
            self.emit("smoke", 4, y=GROUND - 40)
        else:
            self.say(random.choice(["Plus de jus !", "Atterrissage...", "Oups."]), 1.3)

    def fly_tick(self, dt):
        T = self.world.terrain
        fy = self.feet()
        top, floor = T.sky(self.cx(), fy)
        alt = max(top + 120, min(floor - 40, self.fly_alt))
        dy = alt - fy
        vs = self.fly_vspeed * dt
        self.y += max(-vs, min(vs, dy))
        if self.state == "walk":
            dx = self.target_x - self.cx()
            step = self.fly_speed * (1.4 if self.speed_t > 0 else 1.0) * dt
            if abs(dx) <= step:
                self.x += dx
                self.go_idle()
            else:
                self.facing = 1 if dx > 0 else -1
                self.x += self.facing * step
                self.walk_phase += dt * 5
        if self.fly_kind == "ballon":
            self.x += math.sin(self.t * 0.7) * 25 * dt
        self.x = T.clamp_x(self.cx()) - W / 2
        self.seg = T.seg_near(self.cx(), floor)
        self.airborne, self.vy = False, 0.0
        if self.fly_kind in ("jetpack", "fusee") and random.random() < dt * 45:
            self.emit("flame", 1, x=W / 2 - self.facing * (30 if self.fly_kind == "jetpack" else 38),
                      y=GROUND - 30, spread=4)

    def mount(self, carrier):
        if not (self.grounded() and carrier.grounded()) or carrier.rider or self.rider:
            return False
        self.ride_on, carrier.rider = carrier, self
        self.state, self.airborne, self.camo = "ride", False, False
        self.set_expr("happy", 3)
        return True

    def dismount(self, gentle=True):
        c = self.ride_on
        if c is None:
            return
        c.rider, self.ride_on = None, None
        if gentle:
            self.launch(c.facing * -120, -300)
        else:
            self.state, self.airborne = "fall", False

    def ride_tick(self, dt):
        c = self.ride_on
        if c is None or c.state in ("fall", "drag", "ko", "ghost", "gone", "tunnel"):
            self.dismount(True)
            return
        bob = abs(math.sin(c.walk_phase)) * 3 if c.state == "walk" else 0
        self.x = c.x + c.facing * 3
        self.y = c.y - 57 - bob - (13 if c.veh_t > 0 else 0)
        self.facing = c.facing
        self.seg = c.seg

    # ---------- simulation ----------
    def tick_timers(self, dt):
        self.next_blink -= dt
        if self.next_blink <= 0:
            self.blink = 0.15
            if not self.double_blink and random.random() < 0.18:
                self.next_blink, self.double_blink = 0.28, True
            else:
                self.next_blink, self.double_blink = rnd(2.0, 6.0), False
        self.blink = max(0.0, self.blink - dt)
        for attr in ("spark", "talk_t", "hurt", "attack_t", "hp_show", "dizzy", "veh_t",
                     "speed_t", "invis_t", "smoke_t", "tunnel_cd", "open_t", "loot_wait",
                     "show_item_t", "fly_t", "cry_t"):
            setattr(self, attr, max(0.0, getattr(self, attr) - dt))
        if self.expr:
            self.expr_t -= dt
            if self.expr_t <= 0:
                self.expr = None
        for f in self.floaters:
            f[1] += dt
        self.floaters = [f for f in self.floaters if f[1] < 1.0]
        if self.smoke_t > 0 and random.random() < dt * 6:
            self.emit("smoke", 1, y=GROUND - 40, spread=26)
        self.tick_particles(dt)
        if self.bubble:
            self.bubble_t -= dt
            if self.bubble_t <= 0:
                self.bubble = None
        # humeur / endurance
        running = self.state == "walk" and self.speed > 120 and not self.airborne
        drain = -6 if self.role == "prey" else -11                 # l'adrénaline des fuyards
        self.stamina = max(0.0, min(100.0, self.stamina + (drain if running else 7) * dt))
        self.energy = max(0.0, min(100.0, self.energy + (1.2 if self.state == "sleep" else -0.05) * dt))
        self.fun = max(0.0, min(100.0, self.fun - 0.05 * dt))

    def tick(self, dt):
        self.t += dt
        self.tick_timers(dt)
        st = self.state
        if st == "gone":
            return
        if st == "ghost":
            self.ghost_tick(dt)
            self.move(int(self.x), int(self.y))
            self.update()
            return
        T = self.world.terrain
        if st == "ride":
            self.ride_tick(dt)
        elif st == "tunnel":
            self.tunnel_tick(dt)
        elif st == "drag":
            pass
        elif self.fly_t > 0 and st in ("idle", "walk"):
            self.fly_tick(dt)
            if st == "idle":
                self.timer -= dt
                if self.timer <= 0 and not self.busy and self.dizzy <= 0:
                    self.world.decide(self)
        else:
            if self.was_flying:
                self.end_flight()
            if st == "fall" or self.airborne:
                self.fly(dt)
            else:
                seg = self.seg
                if seg is None or not seg.contains(self.cx()) or abs(seg.yb - self.feet()) > 4:
                    seg = T.ground_at(self.cx(), self.feet()) or T.seg_near(self.cx(), self.feet())
                self.seg = seg
                self.y = seg.yb - GROUND
            st = self.state
            if st == "walk":
                self.walk_step(dt)
            elif st == "idle":
                self.timer -= dt
                if self.timer <= 0 and not self.busy and self.dizzy <= 0 and not self.airborne:
                    self.world.decide(self)
            elif st == "sleep":
                self.timer -= dt
                if self.timer <= 0:
                    self.wake("Bien dormi !" if random.random() < 0.3 else None)

        # immobilité (camouflage) et vitesse estimée
        if self.moving() or self.state not in ("idle", "sleep"):
            self.still_t = 0.0
            if self.state in ("walk", "fall", "drag") and self.camo:
                self.camo = False
        else:
            self.still_t += dt
        if dt > 0:
            v = (self.cx() - self._last_cx) / dt if self._last_cx is not None else 0.0
            self.vel += (max(-600.0, min(600.0, v)) - self.vel) * min(1.0, dt * 6)
        self._last_cx = self.cx()

        # inclinaison de tête curieuse au repos
        if self.state == "idle" and not self.busy:
            self.tilt_hold -= dt
            if self.tilt_hold <= 0:
                if self.tilt_target == 0 and random.random() < 0.35:
                    self.tilt_target = random.choice((-1, 1)) * rnd(8, 13)
                    self.tilt_hold = rnd(0.9, 2.2)
                else:
                    self.tilt_target, self.tilt_hold = 0.0, rnd(2, 5)
        else:
            self.tilt_target = 0.0
        self.tilt += (self.tilt_target - self.tilt) * min(1.0, dt * 7)

        # queue sur ressort amorti
        moving = self.state in ("walk", "fall") or self.airborne
        target = 0.35 if (self.state == "walk" and self.speed > 120) else 0.15 if moving else 0.0
        if self.state == "drag":
            target = -0.5 + math.sin(self.t * 5) * 0.4
        self.tail_v += (140 * (target - self.tail_a) - 9 * self.tail_v) * dt
        self.tail_a += self.tail_v * dt
        self.squash += (1.0 - self.squash) * min(1.0, dt * 9)

        # regard : curseur s'il est proche, sinon le partenaire
        cur = QCursor.pos()
        hx, hy = self.cx(), self.y + GROUND - 40
        dx, dy = cur.x() - hx, cur.y() - hy
        d = math.hypot(dx, dy)
        if d > 260 and self.partner:
            dx, dy = self.partner.cx() - hx, 0
            d = abs(dx) or 1
        d = d or 1
        tx, ty = dx / d * 1.9, dy / d * 1.6
        k = min(1.0, dt * 8)
        self.look = QPointF(self.look.x() + (tx - self.look.x()) * k,
                            self.look.y() + (ty - self.look.y()) * k)

        self.move(int(self.x), int(self.y))
        self.update()

    def fly(self, dt):
        T = self.world.terrain
        M = T.MARGIN
        prev_fy = self.feet()
        self.vy += GRAVITY * dt
        if self.state == "fall":
            old_x = self.x
            self.x += self.vx * dt
            cx = self.cx()
            if cx < T.x0 + M:
                self.x, self.vx = T.x0 + M - W / 2, abs(self.vx) * 0.5
            elif cx > T.x1 - M:
                self.x, self.vx = T.x1 - M - W / 2, -abs(self.vx) * 0.5
            elif T.ground_at(self.cx(), prev_fy) is None and T.ground_at(old_x + W / 2, prev_fy) is not None:
                self.x, self.vx = old_x, -self.vx * 0.5          # mur entre deux écrans
        self.y += self.vy * dt
        fy = self.feet()
        g = T.ground_at(self.cx(), prev_fy)
        if g is not None and self.vy >= 0 and fy >= g.yb:
            self.y = g.yb - GROUND
            self.seg = g
            self.on_land(self.vy)
        elif g is None and fy > T.max_yb + 200:
            self.respawn_nearby()

    def on_land(self, impact):
        self.emit("dust", 4 if impact > 500 else 2, y=GROUND - 2, spread=16)
        self.tail_v += 5
        if self.state == "fall":
            if impact > 650:
                self.vy, self.vx, self.squash = -impact * 0.35, self.vx * 0.7, 0.72
                if impact > 1100 and not self.pending_ko:
                    self.dizzy = 2.4
            else:
                self.vx = self.vy = 0.0
                self.squash = 0.74
                if self.pending_ko:
                    self.pending_ko = False
                    self.state = "ko"
                else:
                    self.go_idle(rnd(1.5, 3) + self.dizzy)
                    if self.land_msg:
                        self.say("Tout tourne..." if self.dizzy > 0 else self.land_msg, 2.2)
                        self.land_msg = None
        else:
            self.vy, self.airborne, self.squash = 0.0, False, 0.8

    def respawn_nearby(self):
        T = self.world.terrain
        seg = self.seg or T.seg_near(self.cx(), self.feet())
        self.x = T.random_x(seg) - W / 2
        self.y = seg.yb - GROUND
        self.seg = seg
        self.vx = self.vy = 0.0
        self.airborne = False
        self.go_idle(1.5)
        self.emit("dust", 5, y=GROUND - 2, spread=20)
        self.say("Oups !", 1.4)

    def walk_step(self, dt):
        T = self.world.terrain
        M = T.MARGIN
        sp = self.speed_now()
        dx = self.target_x - self.cx()
        step = sp * dt
        if abs(dx) <= step:
            self.x += dx
            self.go_idle()
            return
        d = 1 if dx > 0 else -1
        self.facing = d
        new_cx = self.cx() + d * step
        fy = self.feet()
        seg = self.seg
        if seg is not None and seg.contains(new_cx, M):
            self.x += d * step
        elif self.airborne:
            if T.ground_at(new_cx, fy) is not None or T.ledge_at(new_cx, fy) is not None:
                self.x += d * step
        else:
            g = T.ground_at(new_cx, fy)
            if g is not None:
                self.x += d * step
                if g.yb > fy + 3:                          # sol plus bas : on tombe
                    self.airborne, self.vy = True, 0.0
                    if random.random() < 0.3:
                        self.say("Wooo !", 1.0)
                else:
                    self.seg = g
            else:
                led = T.ledge_at(new_cx, fy)
                if led is not None:                        # sol plus haut : grand saut
                    self.vy = -(math.sqrt(2 * GRAVITY * (fy - led.yb)) + 90)
                    self.airborne, self.squash = True, 1.2
                    self.x += d * step
                    if random.random() < 0.5:
                        self.say("Hop !", 1.0)
                else:                                      # mur
                    self.x = T.clamp_x(self.cx(), seg) - W / 2
                    self.blocked = True
                    self.go_idle(rnd(0.4, 1.2))
                    return
        self.walk_phase += dt * sp / 8

    def tick_particles(self, dt):
        keep = []
        for pt in self.particles:
            pt["age"] += dt
            if pt["age"] >= pt["life"]:
                continue
            k = pt["k"]
            if k in ("heart", "note"):
                pt["x"] += (pt["vx"] + math.sin(pt["age"] * 6 + pt["ph"]) * 25) * dt
                pt["y"] += pt["vy"] * dt
            elif k in ("dust", "smoke"):
                pt["vx"] *= (1 - 3 * dt)
                pt["x"] += pt["vx"] * dt
                pt["y"] += pt["vy"] * dt
            elif k == "feather":
                pt["vy"] += 90 * dt
                pt["x"] += (pt["vx"] + math.sin(pt["age"] * 7 + pt["ph"]) * 40) * dt
                pt["y"] += pt["vy"] * dt
            elif k == "flash":
                pass
            elif k == "flame":
                pt["x"] += pt["vx"] * dt
                pt["y"] += pt["vy"] * dt
            else:
                pt["vy"] += 420 * dt
                pt["x"] += pt["vx"] * dt
                pt["y"] += pt["vy"] * dt
            keep.append(pt)
        self.particles = keep[-70:]

    # ---------- souris ----------
    def mousePressEvent(self, e):
        if self.state in ("ghost", "gone", "tunnel"):
            return
        if e.button() == Qt.MouseButton.LeftButton:
            self.world.cancel_duo()
            if self.ride_on is not None:
                self.dismount(True)
            if self.rider is not None:
                self.rider.dismount(True)
            g = e.globalPosition()
            self.press_pos = g
            self.drag_off = g - QPointF(self.x, self.y)
            self.moved = False
            self.drag_hist = [(time.monotonic(), g)]
        elif e.button() == Qt.MouseButton.RightButton:
            self.world.menu.popup(e.globalPosition().toPoint())

    def mouseMoveEvent(self, e):
        if self.drag_off is None:
            return
        g = e.globalPosition()
        if not self.moved and (g - self.press_pos).manhattanLength() > 6:
            self.moved = True
            self.fly_t, self.fly_kind, self.was_flying = 0.0, None, False
            self.state, self.airborne, self.camo = "drag", False, False
            self.set_expr("surprised", 30)
            if random.random() < 0.5:
                self.say(random.choice(["Hééé !", "Pose-moi !", "Wiii !"]), 1.5)
        if self.moved:
            pos = g - self.drag_off
            self.x, self.y = pos.x(), pos.y()
            now = time.monotonic()
            self.drag_hist.append((now, g))
            self.drag_hist = [h for h in self.drag_hist if now - h[0] < 0.1]

    def mouseReleaseEvent(self, e):
        if self.drag_off is None:
            return
        if self.moved:
            vx = vy = 0.0
            if len(self.drag_hist) >= 2:
                (t0, p0), (t1, p1) = self.drag_hist[0], self.drag_hist[-1]
                dt = max(t1 - t0, 1e-3)
                vx, vy = (p1.x() - p0.x()) / dt, (p1.y() - p0.y()) / dt
            v = math.hypot(vx, vy)
            if v > 1600:
                vx, vy = vx / v * 1600, vy / v * 1600
            self.set_expr(None, 0)
            self.state = "idle"
            self.launch(vx, vy)
            self.land_msg = "Wooo !" if v > 700 else "Atterrissage OK."
        else:
            self.pet()
        self.drag_off = None

    def pet(self):
        if self.ad_url and self.bubble:           # clic sur un message sponsorisé
            url, self.ad_url = self.ad_url, None
            webbrowser.open(url)
            self.set_expr("happy", 1.4)
            return
        if self.state == "sleep":
            self.wake()
            return
        now = time.monotonic()
        self.clicks = [c for c in self.clicks if now - c < 3] + [now]
        if len(self.clicks) >= 4:
            self.clicks = []
            self.set_expr("pout", 2.4)
            self.say("Arrête !", 1.8)
            self.hop(200)
            return
        self.set_expr("happy", 1.4)
        self.emit("heart", 3, y=GROUND - 80)
        self.fun = min(100.0, self.fun + 4)
        self.hop(260)
        if random.random() < 0.5:
            self.say(random.choice(PET_LINES), 1.6)

    # ---------- rendu ----------
    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        self.paint_all(p)
        p.end()

    def face_mode(self):
        st = self.state
        if st == "ghost":
            return "ghost"
        if st == "ko" or self.dizzy > 0:
            return "dizzy"
        if st == "sleep":
            return "sleep"
        if self.hurt > 0:
            return "hurt"
        if self.cry_t > 0:
            return "cry"
        if self.expr:
            return self.expr
        if self.hugging or st == "ride":
            return "happy"
        if self.mood in ("war", "hunt"):
            return "war"
        if self.mood == "scared":
            return "scared"
        return "open"

    def paint_all(self, p, bubble=True):
        cx = W / 2
        st = self.state
        walking = st == "walk" and not self.airborne
        shx = shy = 0.0
        if self.shake > 0:
            shx, shy = rnd(-2.5, 2.5), rnd(-1.5, 1.5)
        p.setOpacity(self.alpha())

        if self.cloud_t > 0 and bubble:
            self.draw_cloud(p, cx)
            self.draw_particles(p)
            self.draw_floaters(p, cx)
            return

        # ombre douce
        h = max(0.0, (self.seg.yb if self.seg else self.feet()) - self.feet())
        if st not in ("drag", "ghost", "ride") and h < 80:
            p.setPen(NO_PEN)
            p.setBrush(QColor(0, 0, 0, int(55 * (1 - h / 80))))
            p.drawEllipse(QPointF(cx, GROUND - 1), 30 * (1 - h / 200), 5)

        sleeping = st == "sleep"
        br = math.sin(self.t * 2 * math.pi / self.breath_T) * (0.035 if sleeping else 0.022)
        sy = self.squash * (1 + br)
        rot, bob = self.tilt, 0.0
        if walking:
            if self.veh_t > 0:
                rot += -6 + math.sin(self.t * 25) * 1.5      # vibrations de trottinette
            else:
                rot += math.sin(self.walk_phase) * 7          # dandinement
                bob = abs(math.sin(self.walk_phase)) * 3
        if st == "drag":
            sy *= 1.07
        if st == "ko":
            sy *= 0.88
            rot += math.sin(self.t * 3) * 5
        if self.dizzy > 0:
            rot += math.sin(self.t * 7) * 5
        if st == "ghost":
            rot += math.sin(self.t * 2) * 6
        flying = self.fly_t > 0
        if flying:
            bob = math.sin(self.t * 3) * 4
            if self.fly_kind == "fusee":
                rot += -28
            elif walking:
                rot += -9
        sx = 1 / sy
        sx *= self.size
        sy *= self.size

        if self.berserk and st not in ("ko", "ghost"):             # aura de rage (guerre totale)
            pulse = 0.5 + 0.5 * math.sin(self.t * 9)
            r = (48 + 6 * pulse) * self.size
            g = QRadialGradient(QPointF(cx, GROUND - 38 * self.size), r)
            g.setColorAt(0.0, QColor(255, 60, 30, int(90 + 50 * pulse)))
            g.setColorAt(0.6, QColor(255, 30, 20, int(45 + 30 * pulse)))
            g.setColorAt(1.0, QColor(255, 0, 0, 0))
            p.setPen(NO_PEN)
            p.setBrush(g)
            p.drawEllipse(QPointF(cx + shx, GROUND - 38 * self.size + shy), r * 1.05, r)
        p.save()
        p.translate(cx + shx, GROUND - bob + shy)
        if st == "drag":
            p.translate(0, -74)
            p.rotate(math.sin(self.t * 5) * 9)
            p.translate(0, 74)
        else:
            p.rotate(rot * self.facing)
        p.scale(self.facing * sx, sy)
        if st == "ghost":
            self.draw_ghost(p)
        else:
            self.draw_character(p)
        p.restore()

        # symboles manga (hors silhouette)
        fm = self.face_mode()
        top = GROUND - 70 * sy - bob - (13 if self.veh_t > 0 else 0)
        if fm in ("war", "pout"):
            self.draw_vein(p, cx - 26 * self.facing, top + 2)
        if st == "drag":
            f = QFont("Segoe UI", 15)
            f.setBold(True)
            p.setFont(f)
            outlined_text(p, QRectF(cx + 20, top - 38, 24, 26), "!", QColor("#FFD23F"))
        if fm == "dizzy":
            self.draw_stars(p, cx, top - 6)
        if fm in ("hurt", "scared") or (self.mood == "war" and self.hp < 40 and st != "ko") \
                or (self.speed > 120 and self.stamina < 15 and walking):
            self.draw_sweat(p, cx + 30 * self.facing, top + 14)
        if sleeping:
            self.draw_zzz(p, cx)
        if self.show_item_t > 0:
            a = 1 - self.show_item_t / 1.6
            p.setOpacity(min(1.0, (1.6 - self.show_item_t) * 4) * min(1.0, self.show_item_t * 2))
            draw_item_icon(p, self.show_item, cx, top - 26 - a * 22, 0.9)
            p.setOpacity(self.alpha())
        self.draw_particles(p)
        hp_on = bubble and st not in ("ko", "ghost") and (self.mood in ("war", "hunt", "scared")
                                                          or self.hp_show > 0 or self.hp < 100)
        if hp_on:
            self.draw_hearts_hp(p, cx, top)
        if bubble:
            self.draw_floaters(p, cx)
            self.draw_bubble(p, cx, (12 if hp_on else 0) + (13 if self.veh_t > 0 else 0)
                             + (62 if self.fly_kind == "ballon" else 0) - int((1 - self.size) * 75))

    # ---- personnage (coordonnées locales : pieds en (0,0), regard vers +x) ----
    def draw_character(self, p):
        t, st = self.t, self.state
        walking = st == "walk" and not self.airborne
        ph = self.walk_phase
        fm = self.face_mode()
        veh = self.veh_t > 0

        flying = self.fly_t > 0
        if veh and not flying:
            self.draw_scooter(p, walking)
            p.translate(0, -13)
        if flying:
            self.draw_flight_gear(p)
        self.draw_tail(p)

        # petites jambes
        if not veh or flying:
            p.setPen(NO_PEN)
            p.setBrush(self.c_shade)
            for i, lx in enumerate((-13, 13)):
                lift, dx = 0.0, 0.0
                if walking and not flying:
                    lift = max(0.0, math.sin(ph + i * math.pi)) * 4
                elif st in ("drag", "ride") or flying:
                    lift = -5
                    dx = math.sin(t * 6 + i * 2.2) * 2.5
                p.drawEllipse(QPointF(lx + dx, -5 - lift), 8, 6)

        self.draw_horns(p)

        # corps : blob un peu plus large que haut, dégradé doux
        body = QRectF(-34, -69, 68, 63)
        g = QRadialGradient(QPointF(-12, -52), 62)
        g.setColorAt(0.0, self.c_light)
        g.setColorAt(0.55, self.c_body)
        g.setColorAt(1.0, self.c_shade)
        p.setPen(mkpen(self.c_line, 2.0))
        p.setBrush(g)
        p.drawRoundedRect(body, 30, 29)
        if self.hurt > 0:
            p.setPen(NO_PEN)
            p.setBrush(QColor(255, 255, 255, int(110 * min(1, self.hurt / 0.2))))
            p.drawRoundedRect(body, 30, 29)
        p.setPen(NO_PEN)
        p.setBrush(self.c_belly)
        p.drawEllipse(QPointF(2, -15), 16, 7.5)
        p.setBrush(QColor(255, 255, 255, 80))
        p.drawEllipse(QPointF(-17, -58), 6.5, 3.8)
        p.drawEllipse(QPointF(-9, -62), 2.2, 1.6)
        # marque discrète (redressée pour ne jamais être en miroir)
        p.save()
        p.scale(self.facing, 1)
        f = QFont("Segoe UI", 6)
        f.setBold(True)
        p.setFont(f)
        mc = QColor(self.c_body.darker(135))
        mc.setAlpha(170)
        p.setPen(mc)
        p.drawText(QRectF(2 * self.facing - 12, -20, 24, 11), Qt.AlignmentFlag.AlignCenter,
                   self.sk["mark"])
        p.restore()

        self.draw_hat(p)

        # joues roses
        blush = QColor(self.c_blush)
        big = fm in ("happy", "pout", "war", "wink")
        blush.setAlpha(170 if big else 100)
        p.setPen(NO_PEN)
        p.setBrush(blush)
        for bx in (-23, 24):
            p.drawEllipse(QPointF(bx, -27), 7 if big else 5.5, 4 if big else 3.2)

        self.draw_eyes(p, fm)
        self.draw_mouth(p, fm)
        if self.is_kid:
            self.draw_accessory(p)
        elif self.duty in ("work", "help") and self.state == "idle":
            self.draw_laptop(p)

        # bras (petits moignons)
        p.setPen(NO_PEN)
        p.setBrush(self.c_body.darker(108))
        swing = math.sin(ph) * 2.5 if walking else 0
        if st == "drag":
            p.drawEllipse(QPointF(-32, -54), 5, 6.5)
            p.drawEllipse(QPointF(33, -54), 5, 6.5)
        elif self.rider is not None:
            p.drawEllipse(QPointF(-26, -64), 5, 6.5)
            p.drawEllipse(QPointF(27, -64), 5, 6.5)
        elif self.hugging:
            p.drawEllipse(QPointF(39, -30), 6.5, 5)
        elif veh:
            p.drawEllipse(QPointF(-33, -30), 5, 5)
            p.drawEllipse(QPointF(38, -40), 5.5, 5)
        elif self.attack_t > 0 or self.open_t > 0:
            p.drawEllipse(QPointF(-33, -24), 5, 5)
            p.drawEllipse(QPointF(41, -34), 6.5, 5)
        elif self.arm_up:
            p.drawEllipse(QPointF(-33, -24), 5, 5)
            p.drawEllipse(QPointF(31, -60), 5, 6.5)
        else:
            p.drawEllipse(QPointF(-34, -24 + swing), 5, 5)
            p.drawEllipse(QPointF(34, -24 - swing), 5, 5)

        self.draw_held(p)
        if self.fan_prop:
            from .fanmeet import draw_fan_prop     # import tardif (fanmeet dépend de pet)
            draw_fan_prop(self, p)

        if self.spark > 0:
            p.setPen(mkpen(QColor("#FFD23F"), 2.2))
            r0, r1 = 5, 5 + 10 * (1 - self.spark / 0.5)
            for k in range(6):
                a = k * math.pi / 3
                p.drawLine(QPointF(34 + r0 * math.cos(a), -70 + r0 * math.sin(a)),
                           QPointF(34 + r1 * math.cos(a), -70 + r1 * math.sin(a)))
            p.setPen(NO_PEN)

    def draw_accessory(self, p):
        acc, t = self.accessory, self.t
        if self.stage == "ado":                                  # lunettes de soleil
            p.setPen(mkpen(INK, 1.6))
            p.setBrush(QColor(30, 20, 40, 215))
            for ex in (-12, 13):
                p.drawRoundedRect(QRectF(ex - 8, -42, 16, 11), 4, 4)
            p.drawLine(QPointF(-4, -37), QPointF(5, -37))
            p.setPen(NO_PEN)
            p.setBrush(QColor(255, 255, 255, 90))
            p.drawEllipse(QPointF(-15, -40), 3, 1.6)
        elif acc == "noeud":                                     # nœud sur la tête
            p.setPen(mkpen(QColor("#C93A63"), 1.2))
            p.setBrush(QColor("#FF7FA0"))
            p.drawPolygon(QPolygonF([QPointF(-18, -72), QPointF(-30, -80), QPointF(-30, -64)]))
            p.drawPolygon(QPolygonF([QPointF(-18, -72), QPointF(-6, -80), QPointF(-6, -64)]))
            p.drawEllipse(QPointF(-18, -72), 3.5, 3.5)
        elif acc == "helice":                                    # casquette à hélice
            p.setPen(mkpen(QColor("#1F7A99"), 1.3))
            p.setBrush(QColor("#5EE6FF"))
            p.drawRoundedRect(QRectF(-14, -78, 28, 11), 6, 6)
            p.drawLine(QPointF(0, -78), QPointF(0, -84))
            p.setBrush(QColor("#FFD23F"))
            w = 12 * math.cos(t * 12)
            p.drawRoundedRect(QRectF(-w, -87, 2 * w if w else 1, 4), 2, 2)
        elif acc == "lunettes":                                  # lunettes rondes
            p.setPen(mkpen(QColor("#6A5A80"), 1.6))
            p.setBrush(NO_BRUSH)
            for ex in (-12, 13):
                p.drawEllipse(QPointF(ex, -36), 10, 10)
            p.drawLine(QPointF(-2, -36), QPointF(3, -36))

    def draw_laptop(self, p):
        t = self.t
        p.setPen(mkpen(QColor("#3A3F52"), 1.3))
        p.setBrush(QColor("#5A6078"))
        p.drawRoundedRect(QRectF(26, -12, 26, 4), 1, 1)
        p.setBrush(QColor("#1E2233"))
        p.drawRoundedRect(QRectF(28, -30, 22, 18), 2, 2)
        p.setPen(NO_PEN)
        p.setBrush(QColor("#3DDC84") if int(t * 3) % 2 else QColor("#5EE6FF"))
        for i in range(3):
            p.drawRect(QRectF(31, -27 + i * 4, 6 + (i * 5 + int(t * 4)) % 12, 2))

    def draw_flight_gear(self, p):
        t, k = self.t, self.fly_kind
        if k == "potion_vol":                                   # petites ailes
            for sg in (-1, 1):
                p.save()
                p.translate(sg * 22, -56)
                p.rotate(sg * (-20 + math.sin(t * 14) * 28))
                p.setPen(mkpen(QColor("#B9C6E8"), 1.3))
                p.setBrush(QColor(240, 245, 255, 220))
                wing = QPainterPath(QPointF(0, 0))
                wing.cubicTo(QPointF(sg * 14, -26), QPointF(sg * 40, -22), QPointF(sg * 34, -4))
                wing.cubicTo(QPointF(sg * 26, -8), QPointF(sg * 14, -2), QPointF(0, 0))
                p.drawPath(wing)
                p.restore()
        elif k == "jetpack":                                    # sac à dos réacteur
            p.setPen(mkpen(QColor("#4E5468"), 1.4))
            p.setBrush(QColor("#B9BFD2"))
            p.drawRoundedRect(QRectF(-44, -58, 14, 28), 5, 5)
            p.setBrush(QColor("#6F7590"))
            p.drawRoundedRect(QRectF(-42, -31, 10, 5), 1.5, 1.5)
            p.setPen(NO_PEN)
            p.setBrush(QColor("#FF8A3D"))
            f = 6 + math.sin(t * 40) * 3
            p.drawPolygon(QPolygonF([QPointF(-41, -26), QPointF(-33, -26), QPointF(-37, -26 + f + 6)]))
        elif k == "ballon":                                     # ballon + ficelle
            col = QColor("#FF5C6C") if self.name == "Hybris" else QColor("#5EE6FF")
            p.setPen(mkpen(QColor("#6B4A1F"), 1.2))
            p.drawLine(QPointF(2, -68), QPointF(1 + math.sin(t * 2) * 3, -96))
            p.setPen(mkpen(col.darker(140), 1.4))
            p.setBrush(col)
            p.drawEllipse(QPointF(1 + math.sin(t * 2) * 3, -122), 22, 26)
            p.setPen(NO_PEN)
            p.setBrush(QColor(255, 255, 255, 140))
            p.drawEllipse(QPointF(-7 + math.sin(t * 2) * 3, -132), 6, 8)
        elif k == "fusee":                                      # traînée de fusée
            p.setPen(NO_PEN)
            for i in range(4):
                c = QColor("#FF8A3D" if i % 2 else "#FFD23F")
                c.setAlpha(200 - i * 40)
                p.setBrush(c)
                p.drawEllipse(QPointF(-40 - i * 12, -34 + math.sin(t * 30 + i) * 3), 9 - i * 1.5, 6 - i)

    def draw_ghost(self, p):
        t = self.t
        col = QColor("#CBD3EE")
        p.setPen(mkpen(QColor("#8F9BC4"), 2))
        p.setBrush(col)
        body = QPainterPath(QPointF(-32, -40))
        body.cubicTo(QPointF(-32, -80), QPointF(32, -80), QPointF(32, -40))
        body.lineTo(QPointF(32, -8))
        for i in range(4):
            x0 = 32 - i * 16
            body.quadTo(QPointF(x0 - 8, -8 + (6 if i % 2 == 0 else -4) + math.sin(t * 6 + i) * 3),
                        QPointF(x0 - 16, -8))
        body.closeSubpath()
        p.drawPath(body)
        p.setPen(mkpen(self.c_horn_line, 1.2))
        p.setBrush(self.c_horn)
        for sg in (-1, 1):
            p.drawEllipse(QPointF(sg * 16, -76), 5, 7)
        p.setPen(mkpen(INK, 2.4))
        for ex in (-11, 12):
            p.drawLine(QPointF(ex - 4, -54), QPointF(ex + 4, -46))
            p.drawLine(QPointF(ex - 4, -46), QPointF(ex + 4, -54))
        p.setBrush(NO_BRUSH)
        m = QPainterPath(QPointF(-4, -34))
        m.quadTo(QPointF(1, -30), QPointF(6, -34))
        p.drawPath(m)

    def draw_scooter(self, p, moving):
        p.setPen(mkpen(QColor("#1F7A99"), 2))
        p.setBrush(QColor("#5EE6FF"))
        p.drawRoundedRect(QRectF(-30, -7, 54, 6), 3, 3)                # plateau
        p.drawLine(QPointF(22, -6), QPointF(36, -46))                    # guidon
        p.setPen(mkpen(QColor("#1F7A99"), 3.5))
        p.drawLine(QPointF(30, -46), QPointF(44, -46))
        for wx in (-24, 20):
            p.setPen(mkpen(QColor("#1B1B28"), 1.5))
            p.setBrush(QColor("#2B2B3A"))
            p.drawEllipse(QPointF(wx, -1), 7, 7)
            p.setPen(mkpen(QColor("#9AA0B4"), 1.5))
            a = self.t * (18 if moving else 0)
            p.drawLine(QPointF(wx + 5 * math.cos(a), -1 + 5 * math.sin(a)),
                       QPointF(wx - 5 * math.cos(a), -1 - 5 * math.sin(a)))
        if moving and random.random() < 0.3:
            self.emit("dust", 1, x=W / 2 - self.facing * 40, y=GROUND - 3, spread=6)

    def draw_hat(self, p):
        if self.role == "hunter":                                    # casquette de la Garde
            p.setPen(mkpen(QColor("#1F3FA8"), 1.4))
            p.setBrush(QColor("#3B6CFF"))
            p.drawRoundedRect(QRectF(-17, -80, 34, 13), 6, 6)
            p.drawRoundedRect(QRectF(10, -71, 17, 4.5), 2, 2)
            p.setPen(NO_PEN)
            p.setBrush(QColor("#FFD23F"))
            p.drawPolygon(star_poly(0, -74, 4, 1.7))
        elif self.role == "prey":                                    # bandana d'intrus
            p.setPen(mkpen(QColor("#9E1E3A"), 1.2))
            p.setBrush(QColor("#E0304A"))
            p.drawRoundedRect(QRectF(-24, -70, 48, 7), 3, 3)
            p.drawPolygon(QPolygonF([QPointF(-24, -66), QPointF(-36, -60), QPointF(-27, -62)]))
            p.drawPolygon(QPolygonF([QPointF(-24, -66), QPointF(-34, -72), QPointF(-27, -68)]))

    def draw_held(self, p):
        if self.shield > 0:
            draw_item_icon(p, "bouclier", 34, -40, 1.05)
        if self.item and self.state not in ("drag",):
            rot = -25 if self.item == "marteau" else 0
            if self.attack_t > 0 and self.item == "marteau":
                rot = -100 + 90 * (1 - self.attack_t / 0.3)
            draw_item_icon(p, self.item, 42, -32, 0.85, rot)

    def draw_tail(self, p):
        wig = math.sin(self.t * (1.3 if self.state == "sleep" else 3.0)) * 0.12
        phi = 0.95 + self.tail_a + wig
        bx, by = -27.0, -15.0
        tip = QPointF(bx - 25 * math.cos(phi), by - 25 * math.sin(phi))
        ctrl = QPointF(bx - 20 * math.cos(phi - 0.9), by - 20 * math.sin(phi - 0.9) + 4)
        path = QPainterPath(QPointF(bx, by))
        path.quadTo(ctrl, tip)
        p.setPen(mkpen(self.c_line, 5.5))
        p.setBrush(NO_BRUSH)
        p.drawPath(path)
        p.setPen(mkpen(self.c_body.darker(112), 3.2))
        p.drawPath(path)
        ang = math.degrees(math.atan2(tip.y() - ctrl.y(), tip.x() - ctrl.x()))
        p.save()
        p.translate(tip)
        p.rotate(ang + 90)
        p.setPen(mkpen(self.c_horn_line, 1.3))
        p.setBrush(self.c_horn)
        if self.sk["tail_tip"] == "heart":
            p.drawPath(heart_path(0, 1, 5.2))
        else:
            drop = QPainterPath(QPointF(0, 3))
            drop.cubicTo(QPointF(-7, -2), QPointF(-4, -10), QPointF(0, -10))
            drop.cubicTo(QPointF(4, -10), QPointF(7, -2), QPointF(0, 3))
            p.drawPath(drop)
        p.restore()

    def draw_horns(self, p):
        p.setPen(mkpen(self.c_horn_line, 1.4))
        p.setBrush(self.c_horn)
        for sg in (-1, 1):
            o = 2
            if self.sk["horn_shape"] == "crescent":
                hp = QPainterPath(QPointF(sg * 9 + o, -62))
                hp.quadTo(QPointF(sg * 12 + o, -79), QPointF(sg * 25 + o, -81))
                hp.quadTo(QPointF(sg * 19 + o, -73), QPointF(sg * 21 + o, -64))
                hp.closeSubpath()
                p.drawPath(hp)
                p.drawEllipse(QPointF(sg * 24.5 + o, -80.5), 1.8, 1.8)
            else:
                hp = QPainterPath(QPointF(sg * 8 + o, -63))
                hp.quadTo(QPointF(sg * 10 + o, -78), QPointF(sg * 15.5 + o, -78))
                hp.quadTo(QPointF(sg * 21 + o, -77), QPointF(sg * 22 + o, -63))
                hp.closeSubpath()
                p.drawPath(hp)

    def draw_eyes(self, p, fm):
        ey = -36 + (2 if self.is_kid else 0)
        k = self.eye_k
        lx, ly = self.look.x() * self.facing, self.look.y()
        if fm == "pout":
            lx, ly = -1.6, 0.4
        closed = self.blink > 0 and fm in ("open", "war", "pout", "scared")
        for i, ex in enumerate((-12, 13)):
            d = 1 if i == 0 else -1
            mode = fm
            if fm == "wink":
                mode = "happy" if i == 1 else "open"
            if closed:
                mode = "closed"
            if mode == "cry":
                p.setPen(mkpen(INK, 2.4))
                p.setBrush(NO_BRUSH)
                c = QPainterPath(QPointF(ex - 6, ey - 2))
                c.quadTo(QPointF(ex, ey + 3), QPointF(ex + 6, ey - 2))
                p.drawPath(c)
                p.setPen(NO_PEN)
                p.setBrush(QColor("#7FD3FF"))
                for j in range(2):
                    ty = ey + 4 + ((self.t * 40 + j * 9 + i * 5) % 18)
                    p.drawEllipse(QPointF(ex + d * 6, ty), 2.2, 3.2)
            elif mode in ("closed", "sleep"):
                p.setPen(mkpen(INK, 2.3))
                p.setBrush(NO_BRUSH)
                c = QPainterPath(QPointF(ex - 6, ey))
                c.quadTo(QPointF(ex, ey + 4.5), QPointF(ex + 6, ey))
                p.drawPath(c)
            elif mode == "happy":
                p.setPen(mkpen(INK, 2.5))
                p.setBrush(NO_BRUSH)
                c = QPainterPath(QPointF(ex - 6, ey + 2))
                c.quadTo(QPointF(ex, ey - 7), QPointF(ex + 6, ey + 2))
                p.drawPath(c)
            elif mode == "hurt":
                p.setPen(mkpen(INK, 2.4))
                p.setBrush(NO_BRUSH)
                p.drawPolyline(QPolygonF([QPointF(ex - d * 5, ey - 4.5), QPointF(ex + d * 4, ey),
                                          QPointF(ex - d * 5, ey + 4.5)]))
            elif mode == "dizzy":
                p.setPen(mkpen(INK, 1.7))
                p.setBrush(NO_BRUSH)
                sp = QPainterPath()
                a0 = self.t * 8 * d
                for k in range(34):
                    a = k * 0.32
                    r = 0.4 + a * 0.62
                    pt = QPointF(ex + r * math.cos(a + a0), ey + r * math.sin(a + a0))
                    if k == 0:
                        sp.moveTo(pt)
                    else:
                        sp.lineTo(pt)
                p.drawPath(sp)
            else:
                small = mode in ("surprised", "scared")
                p.setPen(NO_PEN)
                p.setBrush(QColor("#FBFAFF"))
                p.drawEllipse(QPointF(ex, ey), 7.4 * k, (9.2 if small else 8.8) * k)
                ix, iy = ex + lx, ey + ly + 0.6
                irx, iry = (3.6 * k, 4.6 * k) if small else (5.9 * k, 7.3 * k)
                gr = QLinearGradient(QPointF(0, iy - iry), QPointF(0, iy + iry))
                gr.setColorAt(0.0, self.c_iris_top)
                gr.setColorAt(0.55, self.c_iris_top)
                gr.setColorAt(1.0, self.c_iris_bot)
                p.setBrush(gr)
                p.drawEllipse(QPointF(ix, iy), irx, iry)
                p.setBrush(QColor(8, 6, 20))
                p.drawEllipse(QPointF(ix, iy - 0.5), irx * 0.45, iry * 0.45)
                p.setBrush(QColor(255, 255, 255))
                p.drawEllipse(QPointF(ix - irx * 0.38, iy - iry * 0.42), irx * 0.36, irx * 0.36)
                p.drawEllipse(QPointF(ix + irx * 0.42, iy + iry * 0.38), irx * 0.17, irx * 0.17)
                if mode in ("war", "pout"):
                    p.save()
                    clip = QPainterPath()
                    clip.addEllipse(QPointF(ex, ey), 7.6, 9.0)
                    p.setClipPath(clip)
                    p.setBrush(self.c_body.darker(104))
                    if mode == "war":
                        poly = [QPointF(ex - d * 9, ey - 12), QPointF(ex + d * 9, ey - 12),
                                QPointF(ex + d * 9, ey - 3.5), QPointF(ex - d * 9, ey - 8)]
                    else:
                        poly = [QPointF(ex - 9, ey - 12), QPointF(ex + 9, ey - 12),
                                QPointF(ex + 9, ey - 3), QPointF(ex - 9, ey - 3)]
                    p.drawPolygon(QPolygonF(poly))
                    p.setPen(mkpen(INK, 1.8))
                    p.drawLine(poly[3], poly[2])
                    p.restore()
                    p.setPen(NO_PEN)

    def draw_mouth(self, p, fm):
        my = -24.5
        st = self.state
        pink = QColor("#FF7FA0")
        if fm == "cry":
            p.setPen(mkpen(INK, 1.6))
            p.setBrush(INK)
            m = QPainterPath(QPointF(-5, my - 2))
            m.quadTo(QPointF(1, my + 8), QPointF(7, my - 2))
            m.quadTo(QPointF(1, my + 1), QPointF(-5, my - 2))
            p.drawPath(m)
            return
        if self.stage == "bébé" and self.talk_t <= 0 and fm in ("open", "sleep", "happy"):
            p.setPen(mkpen(QColor("#C96A9E"), 1.4))            # tétine
            p.setBrush(QColor("#FFB3D9"))
            p.drawEllipse(QPointF(1, my + 1), 5.5, 3.6)
            p.setBrush(QColor("#FF8FC8"))
            p.drawEllipse(QPointF(1, my + 1), 2.0, 2.0)
            return
        if st == "drag" or fm == "surprised":
            p.setPen(NO_PEN)
            p.setBrush(INK)
            p.drawEllipse(QPointF(1, my + 0.5), 2.6, 3.2)
        elif self.talk_t > 0 and fm not in ("dizzy", "hurt"):
            o = 1.2 + abs(math.sin(self.t * 15)) * 2.4
            p.setPen(NO_PEN)
            p.setBrush(INK)
            p.drawEllipse(QPointF(1, my), 3.4, o)
            p.setBrush(pink)
            p.drawEllipse(QPointF(1, my + o * 0.45), 2.0, o * 0.45)
        elif fm in ("dizzy", "hurt", "scared"):
            p.setPen(mkpen(INK, 1.8))
            p.setBrush(NO_BRUSH)
            m = QPainterPath(QPointF(-4.5, my))
            for i in range(1, 5):
                m.lineTo(QPointF(-4.5 + i * 2.8, my + (-2 if i % 2 else 0)))
            p.drawPath(m)
        elif fm == "sleep":
            self.draw_w(p, my, 0.7)
        elif fm == "happy":
            m = QPainterPath(QPointF(-5, my - 1.5))
            m.quadTo(QPointF(1, my + 9), QPointF(7, my - 1.5))
            m.closeSubpath()
            p.setPen(mkpen(INK, 1.4))
            p.setBrush(INK)
            p.drawPath(m)
            p.setPen(NO_PEN)
            p.setBrush(pink)
            p.drawEllipse(QPointF(1, my + 3.2), 2.8, 1.6)
        elif fm in ("pout", "war"):
            p.setPen(mkpen(INK, 1.9))
            p.setBrush(NO_BRUSH)
            m = QPainterPath(QPointF(-3.5, my + 1))
            m.quadTo(QPointF(1, my - 2.5), QPointF(5.5, my + 1))
            p.drawPath(m)
        elif fm == "wink":
            self.draw_w(p, my, 1.0)
            p.setPen(NO_PEN)
            p.setBrush(pink)
            p.drawRoundedRect(QRectF(-1.5, my + 0.5, 5, 5.5), 2.5, 2.5)
        else:
            self.draw_w(p, my, 1.0)
            if self.name == "Iblis":
                p.setPen(NO_PEN)
                p.setBrush(QColor("#FFFFFF"))
                p.drawPolygon(QPolygonF([QPointF(2.6, my + 0.2), QPointF(5.2, my - 0.4),
                                         QPointF(4.1, my + 3.0)]))

    @staticmethod
    def draw_w(p, my, s):
        p.setPen(mkpen(INK, 1.8))
        p.setBrush(NO_BRUSH)
        m = QPainterPath(QPointF(-4.5 * s + 1, my - 1))
        m.quadTo(QPointF(-2.2 * s + 1, my + 3 * s), QPointF(1, my - 0.2))
        m.quadTo(QPointF(2.2 * s + 1, my + 3 * s), QPointF(4.5 * s + 1, my - 1))
        p.drawPath(m)

    # ---- symboles et effets ----
    def draw_vein(self, p, x, y):
        s = 1 + math.sin(self.t * 9) * 0.12
        p.setPen(mkpen(QColor("#FF4F6D"), 2.1))
        p.setBrush(NO_BRUSH)
        for q in range(4):
            p.save()
            p.translate(x, y)
            p.rotate(q * 90)
            p.scale(s, s)
            v = QPainterPath(QPointF(1.8, 6))
            v.quadTo(QPointF(1.8, 1.8), QPointF(6, 1.8))
            p.drawPath(v)
            p.restore()

    def draw_sweat(self, p, x, y):
        p.setPen(mkpen(QColor("#4AA8E0"), 1.2))
        p.setBrush(QColor("#BDE8FF"))
        d = QPainterPath(QPointF(x, y - 7))
        d.quadTo(QPointF(x + 5.5, y + 1.5), QPointF(x, y + 4))
        d.quadTo(QPointF(x - 5.5, y + 1.5), QPointF(x, y - 7))
        p.drawPath(d)

    def draw_stars(self, p, x, y):
        p.setPen(mkpen(QColor("#C9971F"), 1))
        p.setBrush(QColor("#FFD23F"))
        for i in range(3):
            a = self.t * 4 + i * 2.09
            p.drawPolygon(star_poly(x + math.cos(a) * 22, y + math.sin(a) * 6, 5.5, 2.4))

    def draw_zzz(self, p, cx):
        f = QFont("Segoe UI")
        f.setBold(True)
        for i in range(3):
            ph = (self.t * 0.45 + i / 3) % 1
            f.setPointSizeF(7 + ph * 6)
            p.setFont(f)
            p.setPen(QColor(235, 235, 250, int(230 * (1 - ph))))
            p.drawText(QPointF(cx + 22 + ph * 16 + math.sin(self.t * 2 + i) * 3,
                               GROUND - 76 - ph * 40), "z")

    def draw_particles(self, p):
        for pt in self.particles:
            a = 1 - pt["age"] / pt["life"]
            k, x, y, s = pt["k"], pt["x"], pt["y"], pt["s"]
            p.setPen(NO_PEN)
            if k == "heart":
                c = QColor("#FF6FA5")
                c.setAlpha(int(255 * min(1, a * 1.6)))
                p.setBrush(c)
                p.drawPath(heart_path(x, y, 4.5 * s))
            elif k == "note":
                f = QFont("Segoe UI", int(11 * s))
                f.setBold(True)
                p.setFont(f)
                p.setPen(QColor(120, 90, 200, int(255 * a)))
                p.drawText(QPointF(x, y), "♪" if int(pt["ph"]) % 2 else "♫")
            elif k == "dust":
                p.setBrush(QColor(245, 242, 250, int(170 * a)))
                r = (3 + (1 - a) * 6) * s
                p.drawEllipse(QPointF(x, y), r, r * 0.8)
            elif k == "smoke":
                p.setBrush(QColor(150, 155, 175, int(150 * a)))
                r = (6 + (1 - a) * 14) * s
                p.drawEllipse(QPointF(x, y), r, r * 0.85)
            elif k == "sparkle":
                c = QColor("#FFE066")
                c.setAlpha(int(255 * a))
                p.setBrush(c)
                p.drawPolygon(star_poly(x, y, 4.5 * s, 1.4 * s, 4, pt["age"] * 5))
            elif k == "snow":
                p.setBrush(QColor(255, 255, 255, int(240 * a)))
                p.drawEllipse(QPointF(x, y), 2.4 * s, 2.4 * s)
            elif k == "feather":
                p.save()
                p.translate(x, y)
                p.rotate(math.sin(pt["age"] * 6 + pt["ph"]) * 40)
                p.setBrush(QColor(255, 225, 238, int(240 * a)))
                p.drawEllipse(QPointF(0, 0), 5 * s, 2 * s)
                p.restore()
            elif k == "flash":
                p.setBrush(QColor(255, 255, 255, int(200 * a)))
                p.drawRect(QRectF(0, 0, W, H))
            elif k == "flame":
                c = QColor("#FFD23F" if a > 0.5 else "#FF8A3D")
                c.setAlpha(int(230 * a))
                p.setBrush(c)
                p.drawEllipse(QPointF(x, y), 4 * s * a + 1, 4 * s * a + 1)
            elif k == "tear":
                c = QColor("#7FD3FF")
                c.setAlpha(int(230 * a))
                p.setBrush(c)
                p.drawEllipse(QPointF(x, y), 2.2 * s, 3 * s)

    def draw_hearts_hp(self, p, cx, top):
        y = top - 22
        n, s, gap = 5, 4.0, 11
        x0 = cx - gap * (n - 1) / 2
        for i in range(n):
            f = max(0.0, min(1.0, self.hp / 20 - i))
            x = x0 + i * gap
            path = heart_path(x, y, s)
            p.setPen(mkpen(QColor(60, 30, 60, 170), 1.2))
            p.setBrush(QColor(40, 30, 50, 110))
            p.drawPath(path)
            if f > 0.25:
                p.save()
                p.setClipRect(QRectF(x - s * 2, y - s * 2, s * 4 * (1 if f >= 0.75 else 0.5), s * 4))
                p.setPen(NO_PEN)
                p.setBrush(QColor("#FF5C8A"))
                p.drawPath(path)
                p.setBrush(QColor(255, 255, 255, 150))
                p.drawEllipse(QPointF(x - s * 0.55, y - s * 0.35), 1.1, 1.1)
                p.restore()
        if self.shield > 0:
            p.setPen(NO_PEN)
            for i in range(self.shield):
                p.setBrush(QColor("#4A90FF"))
                p.drawEllipse(QPointF(cx + 34 + i * 7, y), 2.6, 2.6)

    def draw_floaters(self, p, cx):
        for text, age in self.floaters:
            a = max(0.0, 1 - age)
            pop = 1 + max(0.0, 0.35 - age) * 1.5
            f = QFont("Segoe UI", int(12 * pop))
            f.setWeight(QFont.Weight.Black)
            p.setFont(f)
            y = GROUND - 118 - age * 30
            fill = QColor("#FFD23F")
            fill.setAlpha(int(255 * a))
            outlined_text(p, QRectF(cx - 70, y - 14, 140, 28), text, fill,
                          QColor(60, 20, 60, int(255 * a)), 1)

    def draw_cloud(self, p, cx):
        t = self.t
        cy = GROUND - 40
        blobs = [(0, -8, 27), (-24, 2, 20), (24, 2, 20), (-13, -26, 18), (15, -26, 18),
                 (-30, -16, 14), (31, -16, 14), (0, 14, 18), (-16, 16, 13), (17, 16, 13)]
        for j in range(2):
            idx = int(t * 5) + j * 7
            rng = random.Random(idx)
            ang = rng.uniform(0, 2 * math.pi)
            kind = rng.choice(["horn_h", "horn_i", "tail_h", "tail_i",
                               "arm_h", "arm_i", "pillow", "snow"])
            ox, oy = cx + math.cos(ang) * 36, cy + math.sin(ang) * 26
            self.draw_poke(p, kind, ox, oy, math.degrees(ang) + 90)
        p.setPen(NO_PEN)
        p.setBrush(QColor("#CFCBE0"))
        for i, (dx, dy, r) in enumerate(blobs):
            j = math.sin(t * 30 + i * 1.7) * 3
            p.drawEllipse(QPointF(cx + dx + j, cy + dy - j * 0.6), r + 2, r + 2)
        p.setBrush(QColor("#F6F4FC"))
        for i, (dx, dy, r) in enumerate(blobs):
            j = math.sin(t * 30 + i * 1.7) * 3
            p.drawEllipse(QPointF(cx + dx + j, cy + dy - j * 0.6), r, r)
        self.draw_stars(p, cx, cy - 44)
        f = QFont("Segoe UI", 11)
        f.setWeight(QFont.Weight.Black)
        p.setFont(f)
        k = int(t / 0.45)
        rng = random.Random(k * 13)
        outlined_text(p, QRectF(cx - 60 + rng.uniform(-30, 30), cy - 72 + rng.uniform(-6, 6), 120, 24),
                      HIT_WORDS[k % len(HIT_WORDS)], QColor("#FFD23F"))

    def draw_poke(self, p, kind, x, y, rot):
        pets = {pp.name: pp for pp in self.world.pets}
        hy, ib = pets["Hybris"], pets["Iblis"]
        p.save()
        p.translate(x, y)
        p.rotate(rot)
        if kind.startswith("horn"):
            src = hy if kind == "horn_h" else ib
            p.setPen(mkpen(src.c_horn_line, 1.3))
            p.setBrush(src.c_horn)
            hp = QPainterPath(QPointF(-5, 4))
            hp.quadTo(QPointF(-3, -12), QPointF(2, -13))
            hp.quadTo(QPointF(6, -8), QPointF(5, 4))
            hp.closeSubpath()
            p.drawPath(hp)
        elif kind.startswith("tail"):
            src = hy if kind == "tail_h" else ib
            p.setPen(mkpen(src.c_line, 3.5))
            p.drawLine(QPointF(0, 6), QPointF(0, -8))
            p.setPen(mkpen(src.c_horn_line, 1.2))
            p.setBrush(src.c_horn)
            p.drawPath(heart_path(0, -12, 5))
        elif kind.startswith("arm"):
            src = hy if kind == "arm_h" else ib
            p.setPen(mkpen(src.c_line, 1.4))
            p.setBrush(src.c_body)
            p.drawEllipse(QPointF(0, -5), 6, 8)
        elif kind == "pillow":
            p.setPen(mkpen(QColor("#E58DB0"), 1.3))
            p.setBrush(QColor("#FFD3E6"))
            p.drawRoundedRect(QRectF(-10, -16, 20, 15), 6, 6)
        else:
            p.setPen(mkpen(QColor("#9CC9EA"), 1.2))
            p.setBrush(QColor("#FFFFFF"))
            p.drawEllipse(QPointF(0, -8), 7, 7)
        p.restore()

    def draw_bubble(self, p, cx, lift=0):
        if not self.bubble:
            return
        alpha = min(1.0, self.bubble_t / 0.3)
        f = QFont("Segoe UI", 9)
        f.setWeight(QFont.Weight.DemiBold)
        p.setFont(f)
        fm = QFontMetrics(f)
        bw = min(W - 6, fm.horizontalAdvance(self.bubble) + 24)
        bh = fm.height() + 12
        top = max(2, GROUND - 100 - bh - lift - (16 if self.is_idol else 0))
        rect = QRectF(cx - bw / 2, top, bw, bh)
        path = QPainterPath()
        path.addRoundedRect(rect, bh / 2, bh / 2)
        tail = QPainterPath()
        tail.addPolygon(QPolygonF([QPointF(cx - 6, top + bh - 1), QPointF(cx + 5, top + bh - 1),
                                   QPointF(cx - 1 + 6 * self.facing, top + bh + 7)]))
        path = path.united(tail)
        p.setOpacity(1.0)
        p.setPen(mkpen(QColor(90, 60, 110, int(90 * alpha)), 1.2))
        p.setBrush(QColor(255, 252, 255, int(245 * alpha)))
        p.drawPath(path)
        p.setPen(QColor(50, 30, 60, int(255 * alpha)))
        text = fm.elidedText(self.bubble, Qt.TextElideMode.ElideRight, int(bw - 14))
        p.drawText(rect, Qt.AlignmentFlag.AlignCenter, text)
