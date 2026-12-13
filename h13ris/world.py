"""Le monde : boucle, cerveau du duo, coffres, chasse, menu ; point d'entrée main()."""
import math
import os
import random
import signal
import sys

from PyQt6.QtCore import QElapsedTimer, Qt, QTimer
from PyQt6.QtGui import QActionGroup, QCursor, QIcon, QPainter, QPixmap
from PyQt6.QtWidgets import QApplication, QMenu, QSystemTrayIcon

from .config import (APP_VERSION, ATTACKS, AUTHOR, BIRTH_BOND, DEBATES, DEFAULT_ECO, DEFAULT_MODE,
    DUO_CHATS, ECO_DOZE, ECO_FPS_ACTIVE, ECO_FPS_IDLE, ECO_FPS_SLEEP, ECO_IDLE, ECO_LINK_HZ, ECO_MODES,
    ECO_POWER_CHECK, FLIGHT_ITEMS, FPS_ACTIVE, FPS_SLEEP, GRAVITY, GROUND, H, HIT_WORDS, HUNT, ITEMS,
    KID_LINES, LINK_HZ, MAX_HOP, MODES, PREY_SPEED, RUN_SPEED, SOLO_LINES, W, WALK_SPEED, WAR_TAUNTS,
    WEAPONS, WIN_LINES)
from .util import dist2, rnd, roll_item
from .system import (ERRORS, app_settings, autostart_get, autostart_set, foreground_is_fullscreen,
    input_idle_seconds, on_battery, window_rects)
from .terrain import Seg, Terrain
from .pet import Pet
from .overlays import Prop, Shot
from .link import Link, RemotePet
from .family import Family
from .backups import Backups, open_path
from .fanmeet import FanMeet
from .online import Online
from .toys import Toys
from .war import TotalWar


# --------------------------------------------------------------------------- #
# Le monde : boucle unique, cerveau du duo, coffres, liaison, chasse.
# --------------------------------------------------------------------------- #
class World:
    def __init__(self, app, headless=False, fake_terrain=None):
        self.app = app
        self.headless = headless
        self.terrain = Terrain(fake_terrain)
        self.fake_terrain = fake_terrain
        self.pets = [Pet("Hybris", self), Pet("Iblis", self)]
        a, b = self.pets
        a.partner, b.partner = b, a
        self.duo = None
        self.visible = True
        self.paused = False
        self.dead = False
        self.shots = []
        self.props = {}
        self.chests = {}
        self.drops = {}
        self.chest_timer = rnd(40, 90)
        self.next_id = 1
        self.opened = 0
        self.score = {"Hybris": 0, "Iblis": 0}
        self.bond = 60.0
        self.settings = app_settings()
        self.mode = self.settings.value("mode", DEFAULT_MODE)
        if self.mode not in MODES:
            self.mode = DEFAULT_MODE
        self.hunt_enabled = self.settings.value("hunt", True, type=bool)
        self.eco_pref = self.settings.value("eco", DEFAULT_ECO)
        if self.eco_pref not in ECO_MODES:
            self.eco_pref = DEFAULT_ECO
        self.on_batt = on_battery() if not headless else False
        self.eco = self.eco_pref == "on" or (self.eco_pref == "auto" and self.on_batt)
        self.power_check = ECO_POWER_CHECK
        self.dozed = False
        self.autostart_msg = None
        if sys.platform == "win32" and not headless:
            if not self.settings.value("autostart_init", False, type=bool):
                if autostart_set(True):
                    self.autostart_msg = "Je reviendrai à chaque démarrage !"
                self.settings.setValue("autostart_init", True)
            elif autostart_get():
                autostart_set(True)
        self.now = 0.0
        self.last_bubble = -999.0
        self.last_war = 0.0
        self.freeze = 0.0
        self.fs_check = 0.0
        self.terrain_check = 5.0
        self.greet_cd = 0.0
        self.last_cursor, self.cursor_still = QCursor.pos(), 0.0
        # liaison / chasse
        self.link = Link()
        self.link_acc = 0.0
        self.remote = []
        self.arbiter = self.link.iid
        self.role = None
        self.peer_roles = {}
        self.hunt = dict(phase=None, t=0.0, last_seen=None, kills=0)
        self.respawn_q = []
        self.quit_t = None
        self.tray = None
        # famille et communauté (vit dans l'instance arbitre, la plus ancienne)
        self.next_int = 0
        self.family = Family(self)
        self.fanmeet = FanMeet(self)
        self.toys = Toys(self)
        self.war = TotalWar(self)
        self.backups = Backups(self)
        # hauts des fenêtres ouvertes = plateformes
        self.win_walk = self.settings.value("windows", True, type=bool)
        self.window_source = window_rects
        self.win_check = 1.0
        self.climb_cd = rnd(20, 40)

        # point d'apparition : l'écran principal, ou loin des autres instances
        home, base = self.terrain.segs[0], None
        self.link.poll()
        others = [(pd.get("x", 0), pd.get("y", 0)) for pr in self.link.peers.values()
                  for pd in pr["state"].get("pets", [])]
        if others:
            far = self.terrain.farthest_point(others)
            if far:
                base, home = far
        if base is None:
            base = home.x0 + home.width * 0.5
        for pet, off, msg in ((a, -60, "Coucou H13ris !"), (b, 60, "On est où là ?")):
            pet.x = self.terrain.clamp_x(base + off, home) - W / 2
            pet.y = max(home.top + 20, home.yb - GROUND - 260)
            pet.seg = home
            pet.land_msg = msg
            pet.show()
        if self.autostart_msg:
            b.land_msg = self.autostart_msg
        self.online = Online(self)
        live = [(self.link.born, self.link.iid)] + [(pr["state"].get("born", 0), iid)
                                                    for iid, pr in self.link.peers.items()]
        self.arbiter = min(live)[1]
        if self.is_arbiter():
            self.family.activate()

        self.menu = self.build_menu()
        if not headless and QSystemTrayIcon.isSystemTrayAvailable():
            self.tray = QSystemTrayIcon(self.make_icon(a), app)
            self.tray.setToolTip("H13ris — Hybris & Iblis")
            self.tray.setContextMenu(self.menu)
            self.tray.activated.connect(self.on_tray)
            self.tray.show()

        self.clock = QElapsedTimer()
        self.clock.start()
        self.timer = QTimer()
        self.timer.timeout.connect(self.step)
        self.interval = 1000 // FPS_ACTIVE
        if not headless:
            self.timer.start(self.interval)
            app.aboutToQuit.connect(self.shutdown)

    @property
    def cfg(self):
        return MODES[self.mode]

    def is_arbiter(self):
        return self.arbiter == self.link.iid

    def new_id(self):
        self.next_id += 1
        return "%s-%d" % (self.link.iid, self.next_id)

    def pet_by_name(self, n):
        for p in self.everyone():
            if p.name == n:
                return p
        return None

    def everyone(self):
        return self.pets + self.family.people + self.fanmeet.idols

    @property
    def kids(self):
        return self.family.alive()

    def new_id_int(self):
        self.next_int += 1
        return self.next_int

    def shutdown(self):
        if self.family.active:
            self.family.save()
        for pr in self.props.values():
            pr.hide()
        self.family.set_visible(False)
        self.fanmeet.end(quiet=True)
        self.toys.clear()
        self.link.close()

    # ---------- boucle ----------
    def step(self):
        # en mode éco les images sont plus espacées : la simulation avance par pas de 0,1 s au plus
        dt = min(self.clock.restart() / 1000.0, 0.3 if self.eco else 0.1)
        self.now += dt
        self.eco_tick(dt)
        self.fs_check -= dt
        if self.fs_check <= 0:
            self.fs_check = 1.5
            fs = foreground_is_fullscreen()
            if fs and not self.paused:
                self.paused = True
                self.cancel_duo()
                for p in self.everyone():
                    p.hide()
                for pr in self.props.values():
                    pr.hide()
                self.family.set_visible(False)
                self.fanmeet.set_visible(False)
                self.toys.set_visible(False)
            elif not fs and self.paused:
                self.paused = False
                for p in self.everyone():
                    p.setVisible(self.visible and not p.gone)
                self.ensure_props()
                self.toys.set_visible(self.visible)
        fps_active, fps_sleep = (ECO_FPS_ACTIVE, ECO_FPS_SLEEP) if self.eco else (FPS_ACTIVE, FPS_SLEEP)
        if self.eco and self.user_idle() >= ECO_IDLE:
            fps_active = ECO_FPS_IDLE
        want = 500 if self.paused else 1000 // (
            fps_sleep if all(p.state == "sleep" or not p.active() for p in self.everyone())
            and not self.shots and self.family.scene is None and self.toys.ball is None else fps_active)
        if want != self.interval:
            self.interval = want
            self.timer.setInterval(want)
        if self.paused:
            self.link_tick(dt)                      # rester visible pour les autres
            return
        self.terrain_check -= dt
        if self.terrain_check <= 0:
            self.terrain_check = 5.0
            self.update_tray_tip()
            if self.fake_terrain is None:
                sig = self.terrain.signature()
                self.terrain.refresh()
                if self.terrain.signature() != sig:
                    for p in self.pets:
                        p.seg = None
        cur = QCursor.pos()
        if cur != self.last_cursor:
            self.last_cursor, self.cursor_still = cur, 0.0
        else:
            self.cursor_still += dt
        while dt > 0.1:
            self.advance(0.1)
            dt -= 0.1
        self.advance(dt)

    # ---------- hauts des fenêtres ----------
    def windows_tick(self, dt):
        T = self.terrain
        if not self.win_walk or self.paused:
            if T.plats:
                self.apply_windows([])
            return
        self.win_check -= dt
        if self.win_check > 0:
            return
        riders = any(p.seg is not None and p.seg.is_window for p in self.everyone())
        self.win_check = 0.2 if riders else (1.5 if self.eco else 0.8)
        try:
            rects = self.window_source()
        except Exception:
            rects = []
        self.apply_windows(rects)

    def apply_windows(self, rects):
        """Met à jour les plateformes ; ceux qui sont dessus suivent leur fenêtre, ou tombent si elle part."""
        T = self.terrain
        T.set_windows(rects)
        for p in self.everyone():
            old = p.seg
            if old is None or not old.is_window:
                continue
            new = T.plat_for(old.hwnd)
            if p.state in ("fall", "drag", "tunnel", "ghost", "gone", "ride") or p.airborne or p.fly_t > 0:
                p.seg = new
                continue
            if new is None:                                    # fenêtre fermée, réduite ou cachée
                p.seg = None
                if p.state == "sleep":
                    p.wake(None)
                p.airborne, p.vy = True, 0.0
                if random.random() < 0.5:
                    p.say(random.choice(["Ma fenêtre !", "Wooo !", "Hé, je tombe !"]), 1.4)
                continue
            dx, dy = new.wx - old.wx, new.yb - old.yb
            p.x += dx
            p.y += dy
            p.seg = new
            if p.state == "walk":
                p.target_x += dx
            if abs(dy) > 60 or abs(dx) > 120:
                if random.random() < 0.3:
                    p.say(random.choice(["Wouh, ça bouge !", "Ascenseur !", "Doucement !"]), 1.4)
            if not new.contains(p.cx(), 4):                    # le bord a été recouvert : on glisse
                p.seg = None
                p.airborne, p.vy = True, 0.0

    def window_decide(self, p):
        """En paix : grimper sur une fenêtre proche, ou en redescendre (True si une action est lancée)."""
        T = self.terrain
        if not T.plats or not p.grounded() or p.state != "idle" or p.size < 0.6:
            return False
        if p.seg is not None and p.seg.is_window:
            if random.random() < 0.35:                         # redescendre par un bord
                seg = p.seg
                edge = seg.x1 + 70 if (p.cx() - seg.x0) > (seg.x1 - p.cx()) else seg.x0 - 70
                if p.walk_to(edge, WALK_SPEED * 1.2) and random.random() < 0.4:
                    p.say(random.choice(["Je descends !", "Saut !", "À plus là-haut."]), 1.2)
                return True
            return False
        if self.climb_cd > 0 or random.random() > 0.45:
            return False
        fy = p.feet()
        cands = [pl for pl in T.plats if 70 < fy - pl.yb <= MAX_HOP - 20
                 and pl.x0 - 380 < p.cx() < pl.x1 + 380]
        if not cands:
            return False
        pl = random.choice(cands)
        self.climb_cd = rnd(25, 70)
        return self.jump_onto(p, pl)

    def jump_onto(self, p, pl):
        m = min(60, pl.width / 3)
        tx = max(pl.x0 + m, min(pl.x1 - m, p.cx() + rnd(-80, 80)))
        h = p.feet() - pl.yb
        v0 = math.sqrt(2 * GRAVITY * h) + 120
        t_up = v0 / GRAVITY
        t_down = math.sqrt(max(0.0, 2 * (v0 * v0 / (2 * GRAVITY) - h) / GRAVITY))
        vx = (tx - p.cx()) / (t_up + t_down)
        if abs(vx) > 700:
            return False
        p.facing = 1 if vx >= 0 else -1
        p.squash = 1.2
        p.launch(vx, -v0)
        p.land_msg = random.choice(["Vue imprenable !", "Je suis sur ta fenêtre !", "Le roi du monde !",
                                    "Atterrissage OK.", "Coucou d'en haut !"])
        if random.random() < 0.5:
            p.say("Hop là-haut !", 1.0)
        return True

    def set_win_walk(self, on):
        self.win_walk = bool(on)
        self.settings.setValue("windows", self.win_walk)
        self.win_check = 0.0

    def sync_war_act(self):
        act = getattr(self, "war_act", None)
        if act is not None:
            act.blockSignals(True)
            act.setChecked(self.war.active)
            act.blockSignals(False)

    # ---------- mode éco ----------
    def user_idle(self):
        idle = input_idle_seconds()
        return self.cursor_still if idle is None else idle

    def eco_tick(self, dt):
        if not self.headless:
            self.power_check -= dt
            if self.power_check <= 0:
                self.power_check = ECO_POWER_CHECK
                self.on_batt = on_battery()
        want = self.eco_pref == "on" or (self.eco_pref == "auto" and self.on_batt)
        if want != self.eco:
            self.eco = want
            if self.visible and not self.paused:
                p = random.choice(self.pets)
                p.say("Mode éco : on fait des économies !" if want else "Fin du mode éco, à fond !", 2.4)
        if not self.eco:
            self.dozed = False
            return
        idle = self.user_idle()
        if idle >= ECO_DOZE:
            # personne devant l'écran : le duo fait la sieste (images très espacées)
            if (self.role is None and self.duo is None and not self.family.demo
                    and not self.fanmeet.active and self.family.scene is None):
                for p in self.pets:
                    if p.state in ("idle", "walk") and p.grounded() and not p.busy and not p.duty:
                        p.sleep(rnd(90, 180))
                        self.dozed = True
        elif self.dozed and idle < 2:
            self.dozed = False
            for p in self.pets:
                p.wake("Te revoilà !")

    def set_eco(self, k):
        self.eco_pref = k
        self.settings.setValue("eco", k)
        if not self.headless:
            self.on_batt = on_battery()
        self.eco_tick(0.0)

    def advance(self, dt):
        pdt = dt
        if self.war.active:                                  # beaucoup de coups : arrêts sur image courts
            self.freeze = min(self.freeze, 0.07)
        if self.freeze > 0:                                  # hit-stop
            self.freeze -= dt
            pdt = 0.0
        for p in self.pets:
            p.shake = self.freeze if (p.hurt > 0 and self.freeze > 0) else 0.0
            p.tick(pdt)
        for k in self.family.people:
            k.tick(pdt)
        for k in list(self.fanmeet.idols):
            k.tick(pdt)
        if not self.war.active:                              # la vie du village s'arrête pendant la guerre
            self.family.tick(pdt)
        self.fanmeet.tick(pdt)
        self.windows_tick(dt)
        self.toys.tick(pdt)
        self.war.tick(pdt)
        if not self.headless:
            self.backups.tick(dt)
        self.link_tick(dt)
        self.online.tick(dt)
        self.props_tick(pdt)
        self.hunt_tick(pdt)
        self.run_shots(pdt)
        self.run_duo(pdt)
        self.misc_tick(pdt)

    def bubble_ok(self):
        return self.now - self.last_bubble > self.cfg["bubble"]

    def misc_tick(self, dt):
        self.greet_cd = max(0.0, self.greet_cd - dt)
        self.climb_cd = max(0.0, self.climb_cd - dt)
        for p in self.everyone():
            # ouverture de coffre en cours
            if p.opening is not None:
                if p.open_phase == "anim" and p.open_t <= 0:
                    p.open_phase = "wait"
                    p.loot_wait = 1.6
                    if self.is_arbiter():
                        self.grant_chest(p.opening, self.link.iid, p.name)
                    else:
                        self.link.emit(type="claim", to="arb", chest=p.opening, pet=p.name)
                elif p.open_phase == "wait" and p.loot_wait <= 0:
                    p.opening, p.open_phase = None, None
                    p.say(random.choice(HUNT["empty"]), 1.6)
                    p.set_expr("pout", 1.5)
                elif p.open_phase is None and self.role is None:
                    self.seek_chest(p, dt, radius=99999)
            # salut aux voisins pacifiques
            if self.role is None and self.remote and self.greet_cd <= 0 and p.state in ("idle", "walk"):
                for r in self.remote:
                    if r.active() and dist2(p.cx(), p.feet(), r.cx(), r.feet()) < 130:
                        p.face(r)
                        p.say(random.choice(["Salut !", "Yo !", "Encore vous ?"]), 1.6)
                        p.set_expr("happy", 1.5)
                        p.arm_up = True
                        QTimer.singleShot(1200, lambda p=p: setattr(p, "arm_up", False))
                        self.greet_cd = 20
                        break
        for entry in list(self.respawn_q):
            entry[1] -= dt
            if entry[1] <= 0:
                self.respawn_q.remove(entry)
                seg = self.terrain.segs[0]
                entry[0].respawn(self.terrain.random_x(seg), seg)
                entry[0].role = self.role
                entry[0].busy = self.role is not None
        if self.quit_t is not None:
            self.quit_t -= dt
            if self.quit_t <= 0:
                self.quit_t = None
                self.dead = True
                if not self.headless:
                    self.app.quit()

    # ---------- liaison entre instances ----------
    def link_tick(self, dt):
        self.link_acc += dt
        hz = ECO_LINK_HZ if self.eco and not self.link.peers else LINK_HZ
        if self.link_acc < 1.0 / hz:
            return
        self.link_acc = 0.0
        arrived, gone = self.link.poll()
        self.update_roles(arrived, gone)
        self.rebuild_remote()
        self.process_inbox()
        self.link.publish(self.state_dict())

    def state_dict(self):
        d = dict(pets=[p.snapshot() for p in self.pets], role=self.role,
                 hunt=self.hunt_enabled, arb=self.arbiter)
        if self.is_arbiter():
            d["chests"] = [dict(id=c["id"], x=round(c["x"]), y=round(c["y"]), taken=c["taken"])
                           for c in self.chests.values()]
            d["drops"] = [dict(id=k, x=round(v["x"]), y=round(v["y"]), kind=v["kind"])
                          for k, v in self.drops.items()]
        return d

    def rebuild_remote(self):
        self.remote = []
        for iid, pr in self.link.peers.items():
            role = self.peer_roles.get(iid)
            for pd in pr["state"].get("pets", []):
                self.remote.append(RemotePet(iid, role, pd, pr["seen"]))

    def update_roles(self, arrived, gone):
        live = [(self.link.born, self.link.iid)]
        for iid, pr in self.link.peers.items():
            live.append((pr["state"].get("born", 0), iid))
        live.sort()
        self.arbiter = live[0][1]
        if self.is_arbiter() and not self.family.active:
            self.family.activate()
        elif not self.is_arbiter() and self.family.active:
            self.family.deactivate()
        if self.is_arbiter():
            hunt_on = self.hunt_enabled
        else:
            hunt_on = bool(self.link.peers[self.arbiter]["state"].get("hunt", True))
        game = len(live) > 1 and hunt_on
        for iid in self.link.peers:
            self.peer_roles[iid] = ("hunter" if iid == self.arbiter else "prey") if game else None
        new_role = None
        if game:
            new_role = "hunter" if self.is_arbiter() else "prey"
        if new_role != self.role:
            self.set_role(new_role)
        elif new_role == "hunter" and arrived:
            for p in self.pets:
                if p.active():
                    p.say(random.choice(HUNT["alert"]), 2)
                    p.set_expr("surprised", 1.0)
                    p.hop(300)
            self.hunt["last_seen"] = None

    def set_role(self, role):
        old = self.role
        self.role = role
        self.cancel_duo()
        if self.family.scene is not None:
            self.family.end_scene()
        self.fanmeet.end(quiet=True)
        for p in self.pets:
            p.role = role
            p.ai = {}
            p.busy = role is not None
            p.camo = False
            p.opening, p.open_phase = None, None
            if p.state == "sleep":
                p.wake("Hm ?!")
            if p.state == "ride":
                p.dismount(True)
        for k in self.kids:
            k.camo = role == "prey"
            if k.state == "ride":
                k.dismount(True)
            if role == "prey":
                k.say("Chut...", 1.5)
            elif role == "hunter":
                k.say(random.choice(["Allez !", "Attrapez-les !", "Go go go !"]), 1.8)
                k.hop(200)
        if role == "hunter":
            self.hunt = dict(phase="ally", t=0.0, last_seen=None, kills=0, t0=self.now)
            a, b = self.pets
            a.say(random.choice(HUNT["alert"]), 2)
            b.say(random.choice(HUNT["ally"]), 2)
            for p in self.pets:
                p.mood = "hunt"
                p.set_expr("surprised", 0.8)
                p.hop(320)
            self.chest_timer = min(self.chest_timer, rnd(5, 15))
        elif role == "prey":
            self.hunt = dict(phase="flee", t=0.0, last_seen=None, kills=0)
            for i, p in enumerate(self.pets):
                p.mood = "scared"
                p.say(HUNT["prey_alert"][i % 2] if i < 2 else random.choice(HUNT["prey_alert"]), 2)
                p.set_expr("surprised", 1.2)
                p.hop(360)
        else:
            for p in self.pets:
                p.mood = None
                p.busy = False
                if p.state == "idle":
                    p.timer = rnd(1, 3)
            if old == "hunter" and self.hunt.get("kills", 0) > 0:
                for p in self.pets:
                    if p.active():
                        p.say(random.choice(HUNT["win"]), 2.6)
                        p.set_expr("happy", 3)
                        p.emit("heart", 5, y=GROUND - 80)
                        p.hop(400)
            elif old == "prey":
                for p in self.pets:
                    if p.active():
                        p.say(random.choice(["Ouf... ils sont partis.", "On a survécu !", "Libres !"]), 2.4)
                        p.set_expr("happy", 2)
            self.hunt = dict(phase=None, t=0.0, last_seen=None, kills=0)

    def process_inbox(self):
        for iid, ev in self.link.inbox:
            t = ev.get("type")
            if t == "hit":
                p = self.pet_by_name(ev.get("pet"))
                if p and p.active() and p.state not in ("drag", "tunnel"):
                    self.damage(p, ev.get("dmg", 10), ev.get("dirn", 1), remote=True, by=ev.get("by"))
            elif t == "claim" and self.is_arbiter():
                self.grant_chest(ev.get("chest"), iid, ev.get("pet"))
            elif t == "loot":
                p = self.pet_by_name(ev.get("pet"))
                if p and p.active():
                    p.give_item(ev.get("item"))
                    self.after_loot(p)
            elif t == "drop" and self.is_arbiter():
                self.add_drop(ev.get("kind", "banane"), ev.get("x", 0), ev.get("y", 0), (iid, ev.get("pet")))
            elif t == "slip":
                p = self.pet_by_name(ev.get("pet"))
                if p and p.active():
                    p.slip()
            elif t == "spawn" and self.is_arbiter():
                self.spawn_chest(ev.get("x"), ev.get("y"))
            elif t == "hunt" and self.is_arbiter():
                self.hunt_enabled = bool(ev.get("on", True))
                if hasattr(self, "hunt_act"):
                    self.hunt_act.blockSignals(True)
                    self.hunt_act.setChecked(self.hunt_enabled)
                    self.hunt_act.blockSignals(False)
            elif t == "killed" and self.role == "hunter":
                self.hunt["kills"] = self.hunt.get("kills", 0) + 1
                for p in self.pets:
                    if p.active():
                        p.say(random.choice(HUNT["caught"]), 2)
                        p.set_expr("happy", 2)
                        p.spark = 0.5
        self.link.inbox = []

    # ---------- coffres, pièges, objets ----------
    def chest_list(self):
        if self.is_arbiter():
            return [c for c in self.chests.values() if not c["taken"]]
        pr = self.link.peers.get(self.arbiter)
        if not pr:
            return []
        return [c for c in pr["state"].get("chests", []) if not c.get("taken")]

    def spawn_chest(self, x=None, y=None):
        T = self.terrain
        if x is None:
            seg = T.random_seg()
            x = T.random_x(seg)
        else:
            seg = T.ground_at(x, y if y is not None else T.min_top) or T.seg_near(x, y or 0)
            x = T.clamp_x(x, seg)
        cid = self.new_id()
        self.chests[cid] = dict(id=cid, x=x, y=seg.yb, item=roll_item(), taken=False, t=0.0)
        if self.visible and not self.paused:
            self.props[cid] = Prop("chest", x, seg.yb)
        return cid

    def sow(self, n=1, at_cursor=False):
        """Semer des coffres (menu)."""
        for _ in range(n):
            x = y = None
            if at_cursor:
                c = QCursor.pos()
                x, y = c.x() + rnd(-20, 20), c.y()
            if self.is_arbiter():
                self.spawn_chest(x, y)
            else:
                self.link.emit(type="spawn", to="arb", x=x, y=y)

    def grant_chest(self, cid, iid, pet_name):
        c = self.chests.get(cid)
        if c is None or c["taken"]:
            return
        c["taken"], c["t"] = True, 0.0
        self.opened += 1
        pr = self.props.get(cid)
        if pr is not None:
            pr.opened = True
        if self.visible and not self.paused:
            self.props[self.new_id()] = Prop("loot", c["x"], c["y"], item=c["item"])
        if iid == self.link.iid:
            p = self.pet_by_name(pet_name)
            if p:
                p.give_item(c["item"])
                self.after_loot(p)
        else:
            self.link.emit(type="loot", to=iid, chest=cid, pet=pet_name, item=c["item"])

    def after_loot(self, p):
        p.fun = min(100.0, p.fun + 15)
        o = p.partner
        if o is not None and self.role is None and p.item and ITEMS[p.item]["kind"] == "potion" and o.active() \
                and o.state in ("idle", "walk") and random.random() < 0.6 and not self.duo:
            self.start_duo("share", giver=p)

    def drop_trap(self, kind, x, y, pet):
        if self.is_arbiter():
            self.add_drop(kind, x, y, (self.link.iid, pet.name))
        else:
            self.link.emit(type="drop", to="arb", kind=kind, x=x, y=y, pet=pet.name)

    def add_drop(self, kind, x, y, by):
        T = self.terrain
        seg = T.ground_at(x, y + 2) or T.seg_near(x, y)
        did = self.new_id()
        self.drops[did] = dict(id=did, x=T.clamp_x(x, seg), y=seg.yb, kind=kind, by=tuple(by), t=0.0)
        if self.visible and not self.paused:
            self.props[did] = Prop(kind, self.drops[did]["x"], seg.yb)

    def ensure_props(self):
        """(Re)crée les fenêtres des coffres et pièges après une pause ou un masquage."""
        if not self.visible or self.paused:
            return
        for cid, c in self.chests.items():
            if cid not in self.props and not c["taken"]:
                self.props[cid] = Prop("chest", c["x"], c["y"])
        for did, d in self.drops.items():
            if did not in self.props:
                self.props[did] = Prop(d["kind"], d["x"], d["y"])
        for pr in self.props.values():
            pr.setVisible(True)
        self.family.set_visible(True)
        self.fanmeet.set_visible(True)

    def props_tick(self, dt):
        if self.is_arbiter():
            self.chest_timer -= dt
            if self.chest_timer <= 0:
                if len([c for c in self.chests.values() if not c["taken"]]) < 4:
                    self.spawn_chest()
                hunting = any(r.role == "prey" for r in self.remote)
                self.chest_timer = rnd(20, 45) if hunting else rnd(120, 240)
            for cid, c in list(self.chests.items()):
                c["t"] += dt
                if (c["taken"] and c["t"] > 2.5) or (not c["taken"] and c["t"] > 240):
                    pr = self.props.pop(cid, None)
                    if pr:
                        pr.kill()
                    del self.chests[cid]
            for did, d in list(self.drops.items()):
                d["t"] += dt
                victim = None
                if d["t"] > 0.8:
                    for p in self.pets:
                        if p.active() and p.grounded() and p.moving() and abs(p.cx() - d["x"]) < 26 \
                                and abs(p.feet() - d["y"]) < 8 \
                                and not (d["by"] == (self.link.iid, p.name) and d["t"] < 3):
                            victim = p
                            break
                    if victim is None:
                        for r in self.remote:
                            if r.active() and r.moving() and abs(r.cx() - d["x"]) < 26 \
                                    and abs(r.feet() - d["y"]) < 8 \
                                    and not (d["by"] == (r.iid, r.name) and d["t"] < 3):
                                victim = r
                                break
                if victim is not None or d["t"] > 90:
                    pr = self.props.pop(did, None)
                    if pr:
                        pr.kill()
                    del self.drops[did]
                    if isinstance(victim, Pet):
                        victim.slip()
                    elif victim is not None:
                        self.link.emit(type="slip", to=victim.iid, pet=victim.name)
        elif self.props or self.chests or self.drops:
            for pr in self.props.values():
                pr.kill()
            self.props, self.chests, self.drops = {}, {}, {}
        for pid, pr in list(self.props.items()):
            pr.step(dt)
            if pr.kind == "loot" and pr.age > 1.4:
                pr.kill()
                del self.props[pid]

    def seek_chest(self, p, dt, radius=600, safe_from=(), safe_d=0):
        """Aller ouvrir un coffre. Renvoie True si le pet est occupé par un coffre."""
        a = p.ai
        a["walk_cd"] = max(0.0, a.get("walk_cd", 0) - dt)
        chests = self.chest_list()
        T = self.terrain
        if p.opening is not None:
            if p.open_phase is not None:
                return True                                   # animation / attente du loot
            c = next((c for c in chests if c["id"] == p.opening), None)
            if c is None:
                p.opening = None
                return False
            if abs(p.cx() - c["x"]) < 34 and abs(p.feet() - c["y"]) < 8 and p.grounded():
                p.facing = 1 if c["x"] >= p.cx() else -1
                p.go_idle(1.3)
                p.open_phase, p.open_t = "anim", 0.8
                return True
            if a["walk_cd"] <= 0 and p.state in ("idle", "walk"):
                a["walk_cd"] = 0.5
                seg = T.ground_at(c["x"], c["y"] + 2) or T.seg_near(c["x"], c["y"])
                if not p.go_to(c["x"], seg, RUN_SPEED if self.role else 90) and p.state == "idle":
                    p.opening = None                          # inaccessible pour l'instant
                    return False
            return True
        best, bd = None, None
        for c in chests:
            d = dist2(p.cx(), p.feet(), c["x"], c["y"])
            if d > radius:
                continue
            if any(dist2(c["x"], c["y"], r.cx(), r.feet()) < safe_d for r in safe_from):
                continue
            if p.partner is not None and p.partner.opening == c["id"]:
                continue
            if bd is None or d < bd:
                best, bd = c, d
        if best is None:
            return False
        p.opening, p.open_phase = best["id"], None
        if random.random() < 0.5:
            p.say(random.choice(HUNT["loot"]), 1.5)
        return True

    # ---------- chasse : la Garde contre les intrus ----------
    def hunt_tick(self, dt):
        if self.role is None:
            return
        hs = self.hunt
        hs["t"] = hs.get("t", 0.0) + dt
        if self.role == "hunter":
            if hs.get("phase") == "ally":
                if hs["t"] > 1.8:
                    hs["phase"] = "hunt"
                    for p in self.pets:
                        p.spark = 0.5
                        p.emit("sparkle", 5, y=GROUND - 90)
                return
            for p in self.pets:
                if p.active():
                    self.hunter_ai(p, dt)
        else:
            for p in self.pets:
                if p.active():
                    self.prey_ai(p, dt)

    def can_see(self, p, r):
        if not r.active():
            return False
        d = dist2(p.cx(), p.feet(), r.cx(), r.feet())
        if r.hid:
            return d < 130
        return d < 760 or (r.moving() and d < 1200)

    def ai_timers(self, p, dt):
        a = p.ai
        for k in ("cd", "walk_cd", "say_cd", "patrol_cd", "item_cd", "jump_cd", "goal_cd"):
            a[k] = max(0.0, a.get(k, 0.0) - dt)
        return a

    def hunter_ai(self, p, dt):
        a = self.ai_timers(p, dt)
        hs = self.hunt
        T = self.terrain
        if p.state not in ("idle", "walk"):
            return
        p.mood = "hunt"
        preys = [r for r in self.remote if r.role == "prey" and r.active()]
        visible = [r for r in preys if self.can_see(p, r)]
        if visible:
            tgt = min(visible, key=lambda r: dist2(p.cx(), p.feet(), r.cx(), r.feet()))
            hs["last_seen"] = (tgt.cx(), tgt.feet(), self.now)
            if a.get("target") != tgt.key:
                a["target"] = tgt.key
                if a["say_cd"] <= 0:
                    p.say(random.choice(HUNT["found"]), 1.5)
                    a["say_cd"] = 6
            d = dist2(p.cx(), p.feet(), tgt.cx(), tgt.feet())
            dx = tgt.cx() - p.cx()
            side = 1 if dx > 0 else -1
            elev = p.feet() - tgt.feet()                     # > 0 : la cible est en l'air
            mate = p.partner
            leader = (not mate.active() or mate.role != "hunter"
                      or d <= dist2(mate.cx(), mate.feet(), tgt.cx(), tgt.feet()))
            # objets : vol pour rattraper un fuyard en l'air ou trop loin
            if p.item in FLIGHT_ITEMS and not p.flying() and a["item_cd"] <= 0 \
                    and (elev > 80 or d > 700 or tgt.fly):
                p.use_item()
                a["item_cd"] = 4
                return
            if p.flying():
                p.fly_alt = tgt.feet() - 20
                goal = tgt.cx() - side * 40
            elif elev > 80:
                goal = tgt.cx() - side * (20 if leader else -60)
                if a["say_cd"] <= 0 and random.random() < 0.02:
                    p.say(random.choice(HUNT["fly_taunt"]), 1.6)
                    a["say_cd"] = 7
            else:
                goal = tgt.cx() - side * 30 if leader else tgt.cx() + side * 170
            if a["walk_cd"] <= 0:
                a["walk_cd"] = 0.3
                p.go_to(goal, T.seg_near(tgt.cx(), tgt.feet()), RUN_SPEED)
            if a["cd"] <= 0:
                p.facing = side
                if self.attack(p, tgt, abs(dx), elev):
                    a["cd"] = rnd(1.2, 1.9)
            return
        a["target"] = None
        if self.seek_chest(p, dt, radius=450):
            return
        ls = hs.get("last_seen")
        if ls and self.now - ls[2] < 25 and a.get("checked") != ls[2]:
            if abs(p.cx() - ls[0]) < 70 and abs(p.feet() - ls[1]) < 60:
                a["checked"] = ls[2]
                p.go_idle(1.2)
                if a["say_cd"] <= 0:
                    p.say(random.choice(HUNT["search"]), 1.6)
                    a["say_cd"] = 6
                return
            if a["walk_cd"] <= 0:
                a["walk_cd"] = 0.5
                dest = ls[0] + (0 if p is self.pets[0] else rnd(-260, 260))
                p.go_to(dest, T.seg_near(ls[0], ls[1]), RUN_SPEED * 0.9)
            return
        if p.state == "idle" and a["patrol_cd"] <= 0:                 # patrouille
            a["patrol_cd"] = rnd(2, 5)
            if a["say_cd"] <= 0 and random.random() < 0.4:
                p.say(random.choice(HUNT["search"]), 1.6)
                a["say_cd"] = 8
            lost = self.now - (ls[2] if ls else hs.get("t0", self.now))
            if preys and lost > 30 and random.random() < 0.5:      # flair : vague indice
                r = random.choice(preys)
                p.go_to(r.cx() + rnd(-320, 320), T.seg_near(r.cx(), r.feet()), 120)
                if a["say_cd"] <= 0:
                    p.say("Je sens un intrus...", 1.6)
                    a["say_cd"] = 8
                return
            seg = T.random_seg(exclude=p.seg) if (random.random() < 0.45 and len(T.segs) > 1) else p.seg
            p.go_to(T.random_x(seg), seg, 120)

    # ---- intrus ----
    def prey_ai(self, p, dt):
        a = self.ai_timers(p, dt)
        T = self.terrain
        if p.state not in ("idle", "walk"):
            return
        if p.hp < 45 and p.item == "potion_sang":
            p.use_item()
        if p.hp < 30 and not a.get("second_wind"):             # sursaut d'adrénaline
            a["second_wind"] = True
            p.speed_t = max(p.speed_t, 7.0)
            p.stamina = 100.0
            p.say(random.choice(["Pas aujourd'hui !", "Jamais !", "Tu m'auras pas !"]), 1.6)
        hunters = [r for r in self.remote if r.role == "hunter" and r.active()]
        threats = [r for r in hunters if dist2(p.cx(), p.feet(), r.cx(), r.feet()) < 850]
        weapon = p.item in WEAPONS and p.ammo > 0
        if threats:
            p.camo = False
            near = min(threats, key=lambda r: dist2(p.cx(), p.feet(), r.cx(), r.feet()))
            dn = dist2(p.cx(), p.feet(), near.cx(), near.feet())
            if p.flying():
                return self.prey_fly(p, hunters, near, dn, a, dt)
            # s'envoler si on peut
            if p.item in FLIGHT_ITEMS and a["item_cd"] <= 0 and dn < 480:
                if p.use_item():
                    a["item_cd"] = 4
                    return
            brave = (weapon and p.hp > 35 and (p.shield > 0 or p.hp > 55 or dn > 240)
                     and not (len(threats) >= 2 and p.hp < 60 and p.shield == 0))
            if brave:
                return self.prey_fight(p, near, dn, a, dt)
            a["brave_said"] = False
            p.mood = "scared"
            if a["say_cd"] <= 0 and random.random() < 0.3:
                p.say(random.choice(HUNT["prey_flee"]), 1.5)
                a["say_cd"] = 5
            if a["item_cd"] <= 0:                              # objets défensifs
                if p.item == "fumigene" and dn < 320:
                    p.use_item()
                    a["item_cd"] = 8
                elif p.item == "banane" and dn < 280:
                    p.use_item()
                    a["item_cd"] = 6
                elif p.item == "potion_invisible" and dn < 380:
                    p.use_item()
                    a["item_cd"] = 15
            return self.prey_flee(p, hunters, near, dn, a, dt)
        # personne à moins de 850 px
        a["brave_said"] = False
        p.mood = "scared" if hunters else None
        if p.flying():
            if p.state == "idle" and a["walk_cd"] <= 0:       # continuer à s'éloigner en vol
                a["walk_cd"] = 1.0
                far = T.farthest_point([(r.cx(), r.feet()) for r in hunters]) if hunters else None
                p.walk_to(far[0] if far else T.random_x(), p.fly_speed)
            return
        if self.seek_chest(p, dt, radius=800, safe_from=hunters, safe_d=650):
            return
        if not hunters:
            return
        self.prey_hide(p, hunters, weapon, a, dt)

    def prey_fight(self, p, near, dn, a, dt):
        """Armé : on tient tête (blaster à distance, marteau au contact)."""
        T = self.terrain
        side = 1 if near.cx() > p.cx() else -1
        p.mood = "war"
        if not a.get("brave_said"):
            a["brave_said"] = True
            p.say(random.choice(HUNT["brave"]), 1.6)
            p.set_expr("wink", 1.2)
        if a.get("retreat", 0) > 0:
            a["retreat"] -= dt
            if a["walk_cd"] <= 0:
                a["walk_cd"] = 0.3
                p.walk_to(p.cx() - side * 220, PREY_SPEED)
            return
        if p.item == "blaster":
            if dn < 190:
                if T.room(p.seg, p.cx(), -side) > 120:
                    if a["walk_cd"] <= 0:
                        a["walk_cd"] = 0.3
                        p.walk_to(p.cx() - side * 240, PREY_SPEED)
                elif a["jump_cd"] <= 0:
                    p.hop(620)
                    p.walk_to(p.cx() + side * 520, PREY_SPEED)
                    a["jump_cd"] = 2.5
            elif dn > 480:
                if a["walk_cd"] <= 0:
                    a["walk_cd"] = 0.4
                    p.walk_to(near.cx() - side * 330, PREY_SPEED * 0.8)
            elif p.state == "walk":
                p.go_idle(0.5)
            if a["cd"] <= 0 and dn < 560:
                p.facing = side
                self.shoot(p, near, kind="dart", speed=760, dmg=14)
                p.consume_use()
                a["cd"] = 1.1
        else:                                                  # marteau
            if dn > 85:
                if a["walk_cd"] <= 0:
                    a["walk_cd"] = 0.3
                    p.walk_to(near.cx() - side * 40, PREY_SPEED)
                if 120 < dn < 260 and a["jump_cd"] <= 0:
                    p.hop(420)
                    a["jump_cd"] = 1.5
            elif a["cd"] <= 0:
                p.facing = side
                self.hit(near, rnd(20, 26), side, "bonk", p)
                p.attack_t = 0.3
                p.consume_use()
                a["cd"] = 1.2
                a["retreat"] = 0.9

    def prey_flee(self, p, hunters, near, dn, a, dt):
        """Pas armé : filer vers le point le plus sûr, percer si coincé."""
        T = self.terrain
        side = 1 if near.cx() > p.cx() else -1
        away = -side
        pts = [(r.cx(), r.feet()) for r in hunters]
        far = T.farthest_point(pts)
        toward = far is not None and (far[0] - p.cx()) * side > 0
        room = T.room(p.seg, p.cx(), away)
        if far and far[1] is not p.seg and not T.reachable(p.seg, far[1]) and p.tunnel_cd <= 0 \
                and (toward or room < 220 or dn < 320):
            p.tunnel_to(far[0], far[1])
            return
        cornered = room < 200 or toward
        if cornered:
            if p.tunnel_cd <= 0 and len(T.segs) > 1 and dn < 420:   # creuser pour disparaître
                seg = T.hunter_free_seg(pts, exclude=p.seg) or (far[1] if far else None)
                if seg is not None and seg is not p.seg:
                    p.tunnel_to(T.random_x(seg), seg)
                    p.tunnel_cd = 9.0
                    return
            if p.veh_t > 0 and a["jump_cd"] <= 0 and far:      # percée en trottinette
                p.hop(500)
                p.go_to(far[0], far[1], PREY_SPEED)
                a["jump_cd"] = 2.5
                if random.random() < 0.6:
                    p.say(random.choice(HUNT["dash"]), 1.2)
                return
            if dn < 260 and a["jump_cd"] <= 0:                 # saut par-dessus
                p.hop(620)
                p.walk_to(p.cx() + side * 560, PREY_SPEED)
                a["jump_cd"] = 2.5
                if random.random() < 0.5:
                    p.say("Hop !", 1.0)
                return
            # percée : on fonce vers le point sûr tant qu'il reste de la place
            others = [r for r in hunters if r is not near and (r.cx() - p.cx()) * side > 0]
            if a["walk_cd"] <= 0:
                a["walk_cd"] = 0.35
                if far and dn > 320 and not others:
                    p.go_to(far[0], far[1], PREY_SPEED)
                else:
                    p.walk_to(p.cx() + away * 300, PREY_SPEED)
            if dn < 500 and a["jump_cd"] <= 0 and random.random() < dt * 1.5:
                p.hop(400)
                a["jump_cd"] = 1.0
            return
        if a["walk_cd"] <= 0:
            a["walk_cd"] = 0.4
            if far and far[1] is not p.seg:
                p.go_to(far[0], far[1], PREY_SPEED)
            else:
                p.walk_to(p.cx() + away * 450, PREY_SPEED)
        if dn < 450 and a["jump_cd"] <= 0 and random.random() < dt * 1.2:   # zigzag
            p.hop(380)
            a["jump_cd"] = 1.0

    def prey_fly(self, p, hunters, near, dn, a, dt):
        """En vol : rester hors de portée et bombarder."""
        T = self.terrain
        pts = [(r.cx(), r.feet()) for r in hunters]
        far = T.farthest_point(pts)
        flyers = [r for r in hunters if r.fly]
        if a["walk_cd"] <= 0:
            a["walk_cd"] = 0.6
            if flyers and dn < 300:
                p.walk_to(p.cx() + (1 if p.cx() > near.cx() else -1) * 600, p.fly_speed)
            elif dn < 380 or p.state == "idle":
                p.walk_to(far[0] if far else T.random_x(), p.fly_speed)
        if p.fly_kind != "ballon" and dn < 520 and a["cd"] <= 0 and random.random() < 0.7:
            p.facing = 1 if near.cx() > p.cx() else -1
            if p.item == "blaster" and p.ammo > 0:
                self.shoot(p, near, kind="dart", speed=760, dmg=14)
                p.consume_use()
            else:
                self.shoot(p, near, arc=True, T=0.7)
            a["cd"] = 1.3
            if a["say_cd"] <= 0 and random.random() < 0.4:
                p.say(random.choice(HUNT["bomb"]), 1.4)
                a["say_cd"] = 6

    def prey_hide(self, p, hunters, weapon, a, dt):
        """Hors de vue : embuscade si armé, sinon changer de planque et se camoufler."""
        T = self.terrain
        pts = [(r.cx(), r.feet()) for r in hunters]
        near = min(hunters, key=lambda r: dist2(p.cx(), p.feet(), r.cx(), r.feet()))
        dn = dist2(p.cx(), p.feet(), near.cx(), near.feet())
        same_screen = any(T.seg_near(r.cx(), r.feet()) is p.seg for r in hunters)
        a["relocate"] = a.get("relocate", rnd(30, 55)) - dt
        if weapon:                                             # embuscade
            if p.state == "idle" and p.still_t > 1.0 and not p.camo:
                p.camo = True
                if a["say_cd"] <= 0 and random.random() < 0.5:
                    p.say("Embuscade...", 1.4)
                    a["say_cd"] = 10
            return
        must_move = (same_screen and dn < 1300) or a["relocate"] <= 0
        if must_move and p.state == "idle" and a["goal_cd"] <= 0:
            a["goal_cd"] = 3.0
            a["relocate"] = rnd(30, 55)
            seg = T.hunter_free_seg(pts, exclude=p.seg if same_screen else None)
            if seg is not None:
                p.go_to(T.random_x(seg), seg, PREY_SPEED * 0.85)
            else:
                far = T.farthest_point(pts, prefer=p.seg)
                if far and dist2(far[0], far[1].yb, p.cx(), p.feet()) > 150:
                    p.go_to(far[0] + rnd(-120, 120), far[1], PREY_SPEED * 0.85)
            return
        if p.state == "idle" and p.still_t > 1.2 and not p.camo:
            p.camo = True
            if a["say_cd"] <= 0 and random.random() < 0.5:
                p.say(random.choice(HUNT["prey_hide"]), 1.4)
                a["say_cd"] = 10

    # ---------- combat ----------
    def attack(self, p, tgt, d, elev=0.0):
        if p.item == "blaster" and d < 560:
            self.shoot(p, tgt, kind="dart", speed=760, dmg=14)
            p.consume_use()
            if random.random() < 0.3:
                p.say("Pan !", 1.0)
            return True
        if p.item == "marteau" and d < 80 and abs(elev) < 60:
            self.hit(tgt, rnd(22, 28), p.facing, "bonk", p)
            p.attack_t = 0.3
            p.consume_use()
            return True
        if d < 60 and abs(elev) < 60:
            self.hit(tgt, rnd(10, 14), p.facing, "tackle", p)
            p.attack_t = 0.3
            p.hop(240)
            return True
        if d < 440 and random.random() < 0.45:
            self.shoot(p, tgt, arc=(d > 260 or abs(elev) > 60), T=max(0.6, d / 420),
                       spread=70 if abs(elev) > 60 else 15)
            return True
        return False

    def hit(self, target, dmg, dirn, kind, attacker):
        if isinstance(target, Pet):
            self.damage(target, dmg, dirn, by=attacker.name)
        else:
            self.link.emit(type="hit", to=target.iid, pet=target.name, dmg=round(dmg, 1),
                           dirn=dirn, kind=kind, by=attacker.name)
            attacker.emit("sparkle", 3, x=W / 2 + 40 * attacker.facing, y=GROUND - 40)

    def shoot(self, f, o, arc=False, T=0.8, kind=None, speed=520.0, dmg=None, spread=15):
        f.attack_t = 0.3
        sx = f.cx() + f.facing * 38
        sy = f.feet() - 36
        tx, ty = o.cx() + rnd(-spread, spread), o.feet() - 38
        if arc:
            g = 900.0
            vx = (tx - sx) / T
            vy = (ty - sy - 0.5 * g * T * T) / T
            dmg = dmg if dmg is not None else rnd(6, 9)
        elif kind == "dart":                                   # visée directe
            dx, dy = tx - sx, ty - sy
            dd = math.hypot(dx, dy) or 1.0
            g, vx, vy = 0.0, speed * dx / dd, speed * dy / dd
            dmg = dmg if dmg is not None else 14
        else:
            g, vx, vy = 0.0, f.facing * speed, 0.0
            dmg = dmg if dmg is not None else rnd(9, 13)
        self.shots.append(Shot(f, o, sx, sy, vx, vy, g, dmg, kind))

    def run_shots(self, dt):
        T = self.terrain
        for s in list(self.shots):
            s.step(dt)
            o = s.target
            gx, gy = o.cx(), o.feet() - 38
            local = isinstance(o, Pet)
            if local and s.dodge and o.grounded() and o.state != "ko" and abs(s.x - gx) < 130:
                o.hop(440)
                s.dodge = False
            hit = (o.active() and o.state not in ("ko", "drag", "tunnel") and o.cloud_t <= 0
                   and abs(s.x - gx) < 26 and abs(s.y - gy) < 34)
            if hit and not local and not getattr(s, "rolled", False):
                s.rolled = True                                # esquive des cibles distantes
                miss = 0.55 if o.fly else 0.4 if o.moving() else 0.15
                if random.random() < miss:
                    s.missed = True
            if getattr(s, "missed", False):
                hit = False
            gone = (s.t > 4 or s.y > T.max_yb + 10 or s.x < T.x0 - 50 or s.x > T.x1 + 50)
            if hit:
                dirn = 1 if s.vx > 0 else -1
                if s.dmg <= 0:                                 # boule de neige d'enfant : surprise
                    if local:
                        o.emit("snow", 6, x=s.x - o.x, y=s.y - o.y, spread=6)
                        o.floaters.append(["POF !", 0.0])
                        o.set_expr("surprised", 1.2)
                        if o.grounded():
                            o.launch(dirn * 60, -140)
                        if random.random() < 0.5:
                            o.say(random.choice(["Hé !", "Petit garnement !", "Brrr !", "Toi, viens ici !"]), 1.4)
                elif local:
                    o.emit("feather" if s.kind == "pillow" else "snow", 6,
                           x=s.x - o.x, y=s.y - o.y, spread=6)
                    self.damage(o, s.dmg, dirn, by=s.owner.name)
                else:
                    self.link.emit(type="hit", to=o.iid, pet=o.name, dmg=round(s.dmg, 1),
                                   dirn=dirn, kind=s.kind, by=s.owner.name)
            if hit or gone:
                s.kill()
                self.shots.remove(s)

    def damage(self, o, dmg, dirn, by=None, remote=False):
        if o.shield > 0:
            o.shield -= 1
            o.floaters.append(["BLOQUÉ !", 0.0])
            o.emit("sparkle", 4, y=GROUND - 60)
            o.hp_show = 2
            o.launch(dirn * 60, -120)
            return
        crit = random.random() < (0.22 if self.war.active else 0.12)
        dmg = dmg * (1.6 if crit else 1)
        o.hp = max(0.0, o.hp - dmg)
        if self.war.active:
            self.war.on_hit(o, by)
        o.hurt = 0.35
        o.floaters.append(["SUPER BONK !" if crit else random.choice(HIT_WORDS), 0.0])
        o.emit("sparkle", 3, y=GROUND - 70)
        if o.hp <= 0:
            self.freeze = 0.3
            if remote:
                self.on_death(o, by)
            else:
                if self.war.active and not o.pending_ko:
                    self.war.on_ko(o, by)
                o.pending_ko = True
                o.launch(dirn * 300, -440)
                o.say("Pouf...", 1.4)
        elif o.fly_t > 0:                                      # touché en vol
            self.freeze = 0.12
            if o.fly_kind == "ballon":
                o.end_flight(popped=True)
            else:
                o.x += dirn * 40
                o.fly_alt += rnd(-40, 40)
        else:
            self.freeze = 0.2 if crit else 0.12
            o.launch(dirn * (230 if crit else 120), -300 if crit else -200)
            if random.random() < 0.25:
                o.say(random.choice(["Aïe !", "Ouille !", "Hé !"]), 1.2)

    def on_death(self, o, by=None):
        o.die()
        self.cancel_duo()
        if self.role == "prey":
            self.link.emit(type="killed", to="*", pet=o.name, by=by)
            mate = o.partner
            if mate.active():
                mate.say(random.choice(HUNT["prey_panic"]), 2.2)
                mate.set_expr("surprised", 1.5)
                mate.speed_t = max(mate.speed_t, 6.0)               # adrénaline
            if not any(p.active() for p in self.pets):
                self.quit_t = 4.0
        else:
            o.say("Je reviendrai...", 2.2)
            self.respawn_q.append([o, 20.0 if self.role == "hunter" else 8.0])

    # ---------- cerveau du duo (temps de paix) ----------
    def decide(self, p):
        if p.is_idol:
            p.go_idle(2)
            return
        if p.opening is not None:
            p.timer = 0.5
            return
        if self.war.active:                                  # la guerre pilote tout le monde
            p.timer = 0.3
            return
        if self.toys.decide(p):
            return
        if p.is_kid:
            return self.family.decide_person(p)
        cfg = self.cfg
        other = p.partner
        T = self.terrain
        if p.energy < 20 and random.random() < 0.6:
            p.say("*bâille*", 1.5)
            p.sleep(rnd(25, 45))
            return
        if self.family.founder_hook(p):
            return
        if (self.family.active and self.family.founders_can_lay() and self.bond >= BIRTH_BOND
                and p.energy > 50 and other.energy > 50 and other.active() and other.state in ("idle", "walk")
                and random.random() < 0.08 and self.start_duo("birth")):
            return
        duo_p = cfg["duo"] * (1.3 if p.fun < 40 else 1.0)
        if random.random() < duo_p and other.grounded() and other.state in ("idle", "walk") \
                and not other.busy and other.dizzy <= 0 and other.opening is None:
            kinds = {"highfive": 2, "chase": 2, "photo": 1, "race": 2, "hide_seek": 1,
                     "dance": 2 if p.fun < 50 else 1,
                     "bump": 1 if self.bond > 50 else 3,
                     "piggy": 2 if self.bond > 65 else 0.5}
            if self.bubble_ok():
                kinds["chat"] = 2
                kinds["debate"] = 1
            if cfg["war"] is not None and self.now - self.last_war > cfg["war"] \
                    and self.cursor_still > 45:
                kinds["war"] = 3 if self.bond < 40 else 1.5
            kind = random.choices(list(kinds), weights=list(kinds.values()))[0]
            if self.start_duo(kind):
                return
        if random.random() < 0.5 and self.seek_chest(p, 0.0, radius=900):
            return
        if p.item in FLIGHT_ITEMS and p.grounded() and random.random() < 0.5:
            if p.use_item():
                p.walk_to(T.random_x(), p.fly_speed)
                return
        if self.window_decide(p):
            return
        r = random.random()
        if len(T.segs) > 1 and r < 0.12:
            seg = T.random_seg(exclude=p.seg)
            p.go_to(T.random_x(seg), seg)
            if p.state == "tunnel" or random.random() < 0.3:
                p.say(random.choice(["Je vais voir à côté.", "Autre écran !", "Exploration !"]), 1.6)
        elif r < 0.55:
            near_kids = [k for k in self.kids if k.leaving is None and k.active()]
            if near_kids and random.random() < 0.7:            # rester près des petits
                kid = random.choice(near_kids)
                p.go_to(kid.cx() + rnd(-320, 320), kid.seg)
            else:
                p.walk_to(T.random_x(p.seg))
        elif r < 0.66 and self.bubble_ok():
            p.say(random.choice(SOLO_LINES[p.name]), 3.2)
            self.last_bubble = self.now
            p.go_idle(3.5)
        elif r < 0.74 or (self.cursor_still > 120 and r < 0.86):
            p.sleep()
        elif r < 0.86:
            p.hop(300)
            p.go_idle(2)
        else:
            p.go_idle(rnd(2, 4))

    def start_duo(self, kind=None, **data):
        a, b = self.pets
        if self.duo or self.role is not None or self.family.scene is not None or self.fanmeet.active \
                or not all(p.grounded() and p.active() for p in self.pets):
            return False
        for p in self.pets:
            if p.state == "sleep":
                p.wake("Hm ? J'arrive.")
            p.busy = True
        kind = kind or random.choice(["chat", "highfive", "chase", "bump"])
        if kind == "war":
            self.last_war = self.now
        T = self.terrain
        if kind == "chase":
            chaser, runner = random.sample(self.pets, 2)
            seg = runner.seg or T.seg_near(runner.cx(), runner.feet())
            d = 1 if runner.cx() >= chaser.cx() else -1
            tx = seg.x1 - 70 if d > 0 else seg.x0 + 70
            runner.walk_to(tx, RUN_SPEED)
            chaser.go_to(tx - d * 75, seg, RUN_SPEED * 0.9)
            chaser.say("Attends-moi !", 2)
            runner.set_expr("wink", 2)
            runner.say("Attrape-moi !", 2)
            self.duo = dict(kind=kind, phase="act", t=0.0, step=0, a=chaser, b=runner)
            return True
        if kind == "race":
            seg = a.seg or T.seg_near(a.cx(), a.feet())
            d = 1 if (seg.x1 - max(a.cx(), b.cx())) > (min(a.cx(), b.cx()) - seg.x0) else -1
            self.duo = dict(kind=kind, phase="act", t=0.0, step=0, a=a, b=b, d=d, seg=seg)
            return True
        if kind == "hide_seek":
            seeker, hider = random.sample(self.pets, 2)
            self.duo = dict(kind=kind, phase="act", t=0.0, step=0, a=seeker, b=hider)
            return True
        # duos qui commencent face à face
        left, right = sorted(self.pets, key=lambda p: p.cx())
        seg = left.seg or T.seg_near(left.cx(), left.feet())
        gap = 170 if kind == "war" else 36
        if right.seg is not seg and not T.reachable(right.seg, seg):
            seg = right.seg or seg
            mid = right.cx()
        else:
            mid = (left.cx() + right.cx()) / 2
        mid = max(seg.x0 + gap + 50, min(seg.x1 - gap - 50, mid))
        left.go_to(mid - gap, seg, 95)
        right.go_to(mid + gap, seg, 95)
        self.duo = dict(kind=kind, phase="approach", t=0.0, step=0, a=left, b=right, **data)
        return True

    def run_duo(self, dt):
        d = self.duo
        if not d:
            return
        a, b = d["a"], d["b"]
        d["t"] += dt
        if d["phase"] == "approach":
            if a.state == "idle" and b.state == "idle" and a.grounded() and b.grounded():
                a.face(b)
                b.face(a)
                d.update(phase="act", t=0.0, step=0)
            elif d["t"] > 18:
                self.end_duo()
            return
        fn = getattr(self, "duo_" + d["kind"], None)
        if fn is None:
            self.end_duo()
        else:
            fn(d, dt)

    @staticmethod
    def nxt(d, step):
        d.update(step=step, t=0.0)

    def reward(self, fun=0, bond=0):
        for p in self.pets:
            p.fun = min(100.0, p.fun + fun)
        self.bond = max(0.0, min(100.0, self.bond + bond))

    def duo_chat(self, d, dt):
        a, b, t, s = d["a"], d["b"], d["t"], d["step"]
        l1, l2 = d.setdefault("lines", random.choice(DUO_CHATS))
        if s == 0:
            a.say(l1, 2.6)
            self.last_bubble = self.now
            d["step"] = 1
        elif s == 1 and t > 2.6:
            b.say(l2, 2.8)
            d["step"] = 2
        elif s == 2 and t > 5.6:
            a.set_expr("happy", 1.2)
            self.reward(fun=5, bond=3)
            self.end_duo()

    def duo_debate(self, d, dt):
        a, b, t, s = d["a"], d["b"], d["t"], d["step"]
        lines = d.setdefault("lines", random.choice(DEBATES))
        if s < len(lines):
            if s == 0 or t > 2.3:
                spk, other = (a, b) if s % 2 == 0 else (b, a)
                spk.say(lines[s], 2.6)
                other.set_expr(random.choice(["pout", "surprised", "wink"]), 1.5)
                self.last_bubble = self.now
                self.nxt(d, s + 1)
        elif t > 2.6:
            loser = a if len(lines) % 2 == 0 else b
            loser.set_expr("pout", 2)
            loser.partner.set_expr("happy", 2)
            loser.partner.emit("note", 2, y=GROUND - 85)
            self.reward(fun=8, bond=2)
            self.end_duo()

    def duo_highfive(self, d, dt):
        a, b, t, s = d["a"], d["b"], d["t"], d["step"]
        if s == 0 and t > 0.25:
            a.arm_up = b.arm_up = True
            a.hop(380)
            b.hop(380)
            d["step"] = 1
        elif s == 1 and t > 0.45:
            a.spark = b.spark = 0.5
            for p in (a, b):
                p.set_expr("happy", 1.6)
                p.emit("sparkle", 5, x=W / 2 + 34 * p.facing, y=GROUND - 90)
            a.say("Yay !", 1.4)
            b.say("Yay !", 1.4)
            d["step"] = 2
        elif s == 2 and t > 1.8:
            self.reward(fun=6, bond=4)
            self.end_duo()

    def duo_bump(self, d, dt):
        a, b, t, s = d["a"], d["b"], d["t"], d["step"]
        if s == 0:
            pusher, target = random.choice([(a, b), (b, a)])
            d.update(p=pusher, q=target, step=1)
            pusher.set_expr("wink", 1.5)
            pusher.say("Bouh !", 1.2)
            pusher.hop(200)
        elif s == 1 and t > 0.35:
            pusher, target = d["p"], d["q"]
            dirn = 1 if target.cx() > pusher.cx() else -1
            target.launch(dirn * 240, -380)
            target.set_expr("surprised", 1.0)
            target.say("Iiih !", 1.4)
            target.land_msg = "Pas drôle !"
            d["step"] = 2
        elif s == 2 and t > 1.4:
            d["q"].set_expr("pout", 2)
            d["p"].say("Hihi.", 1.5)
            d["step"] = 3
        elif s == 3 and t > 3.4:
            self.reward(fun=4, bond=-4)
            self.end_duo()

    def duo_chase(self, d, dt):
        a, b, t = d["a"], d["b"], d["t"]
        if (a.state == "idle" and b.state == "idle") or t > 10:
            a.face(b)
            b.face(a)
            a.say("Pff... trop rapide.", 2)
            b.set_expr("happy", 1.5)
            b.say("Hihi !", 2)
            self.reward(fun=8, bond=2)
            self.end_duo()

    def duo_birth(self, d, dt):
        a, b, t, s = d["a"], d["b"], d["t"], d["step"]
        if s == 0:
            a.say(KID_LINES["birth"][0], 1.8)
            a.set_expr("happy", 4)
            self.nxt(d, 1)
        elif s == 1 and t > 1.7:
            b.say(KID_LINES["birth"][1], 1.8)
            b.set_expr("surprised", 1.2)
            b.hop(320)
            self.nxt(d, 2)
        elif s == 2 and t > 1.6:
            for p in (a, b):
                p.hugging = True
                p.set_expr("happy", 3)
                p.emit("heart", 5, x=W / 2 + 30 * p.facing, y=GROUND - 70)
            a.say(KID_LINES["birth"][2], 2)
            self.nxt(d, 3)
        elif s == 3 and t > 2.2:
            a.hugging = b.hugging = False
            seg = a.seg or self.terrain.segs[0]
            x = (a.cx() + b.cx()) / 2
            if not self.family.lay_egg(x, seg, self.pets, hatch=12 if d.get("quick") else None):
                return self.end_duo()
            for p in (a, b):
                p.walk_to(x + (-75 if p is a else 75), 80)
            self.nxt(d, 4)
        elif s == 4 and t > 2.5:
            b.say(KID_LINES["birth"][3], 2)
            e = self.family.egg
            for p in (a, b):
                p.facing = 1 if e and e["x"] > p.cx() else -1
            self.reward(fun=10, bond=5)
            self.end_duo()

    def kids_react(self, what):
        for k in self.kids:
            if k.leaving is not None or k.state not in ("idle", "walk"):
                continue
            if what == "flash":
                k.emit("flash", 1)
                k.set_expr("happy", 2)
            elif what == "beat":
                k.hop(220)
                k.set_expr("happy", 0.6)
                if random.random() < 0.5:
                    k.emit("note", 1, y=GROUND - 70)

    def duo_photo(self, d, dt):
        a, b, t, s = d["a"], d["b"], d["t"], d["step"]
        if s == 0:
            a.say("Photo souvenir !" if not self.kids else "Photo de famille !", 1.6)
            for p in (a, b):
                p.arm_up = True
                p.set_expr("happy", 3.5)
            for k in self.kids:
                if k.state in ("idle", "walk") and k.leaving is None:
                    k.go_to((a.cx() + b.cx()) / 2 + rnd(-90, 90), a.seg, k.run_speed())
            self.nxt(d, 1)
        elif s == 1 and t > 1.4:
            b.say("Cheese !", 1.4)
            self.nxt(d, 2)
        elif s == 2 and t > 0.8:
            for p in (a, b):
                p.emit("flash", 1)
                p.emit("sparkle", 6, y=GROUND - 90)
            self.kids_react("flash")
            self.nxt(d, 3)
        elif s == 3 and t > 1.6:
            a.arm_up = b.arm_up = False
            self.reward(fun=7, bond=4)
            self.end_duo()

    def duo_dance(self, d, dt):
        a, b, t, s = d["a"], d["b"], d["t"], d["step"]
        if s == 0:
            a.say("♪ On danse ? ♪", 1.8)
            b.say("♫ Toujours ! ♫", 1.8)
            self.nxt(d, 1)
        elif s == 1:
            beat = int(t * 2.2)
            if beat != d.get("beat"):
                d["beat"] = beat
                (a if beat % 2 == 0 else b).hop(300)
                if beat % 2 == 0:
                    self.kids_react("beat")
                for p in (a, b):
                    p.set_expr("happy", 0.6)
                    if random.random() < 0.6:
                        p.emit("note", 1, y=GROUND - 90)
            if t > 7:
                self.reward(fun=12, bond=3)
                self.end_duo()

    def duo_race(self, d, dt):
        a, b, t, s = d["a"], d["b"], d["t"], d["step"]
        seg, dirn = d["seg"], d["d"]
        if s == 0:
            for p in (a, b):
                p.facing = dirn
            a.say("Course jusqu'au bord !", 1.6)
            self.nxt(d, 1)
        elif s == 1 and t > 1.5:
            b.say("3, 2, 1... GO !", 1.4)
            edge = seg.x1 - 60 if dirn > 0 else seg.x0 + 60
            for p in (a, b):
                p.go_to(edge, seg, RUN_SPEED * rnd(0.92, 1.08))
            self.nxt(d, 2)
        elif s == 2:
            arrived = [p for p in (a, b) if p.state == "idle"]
            if arrived or t > 14:
                w = arrived[0] if arrived else random.choice((a, b))
                w.say("Gagné !", 1.8)
                w.set_expr("happy", 2)
                w.hop(380)
                w.partner.set_expr("pout", 2)
                w.partner.say("Pff.", 1.4)
                self.nxt(d, 3)
        elif s == 3 and t > 2.4:
            self.reward(fun=10, bond=1)
            self.end_duo()

    def duo_hide_seek(self, d, dt):
        seeker, hider, t, s = d["a"], d["b"], d["t"], d["step"]
        T = self.terrain
        if s == 0:
            seeker.say("Cache-cache ! Je compte.", 1.8)
            seeker.set_expr("closed", 6.5)
            hider.say("Hihi !", 1.2)
            far = T.farthest_point([(seeker.cx(), seeker.feet())])
            if far:
                hider.go_to(far[0] + rnd(-120, 120), far[1], RUN_SPEED)
            self.nxt(d, 1)
        elif s == 1:
            n = int(t / 1.6)
            if n != d.get("n") and n < 3:
                d["n"] = n
                seeker.say("%d..." % (n + 1), 1.2)
            if hider.state == "idle" and hider.still_t > 0.8:
                hider.camo = True
            if t > 6.2:
                seeker.set_expr(None, 0)
                seeker.say("J'arrive !", 1.4)
                hider.camo = True
                self.nxt(d, 2)
        elif s == 2:
            if hider.state == "idle":
                hider.camo = True
            dist = dist2(seeker.cx(), seeker.feet(), hider.cx(), hider.feet())
            if dist < 140 and seeker.state in ("idle", "walk"):
                seeker.say("Trouvé !", 1.8)
                seeker.set_expr("happy", 2)
                hider.camo = False
                hider.set_expr("surprised", 1.5)
                hider.say("Zut !", 1.4)
                hider.hop(260)
                self.nxt(d, 3)
                return
            if t > 30:
                hider.camo = False
                hider.say("Tu m'as pas trouvé !", 2)
                hider.set_expr("happy", 2)
                seeker.set_expr("pout", 2)
                self.nxt(d, 3)
                return
            d["scan"] = d.get("scan", 0) - dt
            if seeker.state == "idle" and d["scan"] <= 0:
                d["scan"] = rnd(1.5, 3)
                if random.random() < 0.6:
                    seg = hider.seg or T.seg_near(hider.cx(), hider.feet())
                    x = hider.cx() + rnd(-350, 350)
                else:
                    seg = T.random_seg()
                    x = T.random_x(seg)
                if random.random() < 0.3:
                    seeker.say(random.choice(["Où est-il ?", "Je te vois... non.", "Hmm..."]), 1.4)
                seeker.go_to(x, seg, 110)
        elif s == 3 and t > 2.4:
            self.reward(fun=14, bond=4)
            self.end_duo()

    def duo_piggy(self, d, dt):
        a, b, t, s = d["a"], d["b"], d["t"], d["step"]
        T = self.terrain
        if s == 0:
            b.say("Porte-moi !", 1.5)
            b.set_expr("happy", 2)
            self.nxt(d, 1)
        elif s == 1 and t > 1.2:
            a.say("Grimpe !", 1.2)
            if not b.mount(a):
                return self.end_duo()
            d["dur"] = rnd(9, 14)
            self.nxt(d, 2)
        elif s == 2:
            if b.state != "ride":
                return self.end_duo()
            if a.state == "idle":
                a.walk_to(T.random_x(a.seg), 80)
            if t > d["dur"]:
                b.dismount(True)
                a.say("Ouf, t'es lourd.", 1.6)
                b.say("Encore !", 1.4)
                for p in (a, b):
                    p.emit("heart", 3, y=GROUND - 80)
                self.nxt(d, 3)
        elif s == 3 and t > 2.2:
            self.reward(fun=10, bond=6)
            self.end_duo()

    def duo_share(self, d, dt):
        giver = d.get("giver") or d["a"]
        other = giver.partner
        t, s = d["t"], d["step"]
        if s == 0:
            if not giver.item:
                return self.end_duo()
            giver.say("Tiens, pour toi !", 1.8)
            giver.attack_t = 0.6
            self.nxt(d, 1)
        elif s == 1 and t > 1.2:
            if giver.item:
                other.give_item(giver.item)
                giver.item, giver.ammo = None, 0
            other.say("Merci !", 1.5)
            for p in (giver, other):
                p.set_expr("happy", 2)
                p.emit("heart", 3, y=GROUND - 80)
            self.nxt(d, 2)
        elif s == 2 and t > 2:
            self.reward(fun=4, bond=6)
            self.end_duo()

    # ---------- bataille de polochons (le duo entre eux) ----------
    def duo_war(self, d, dt):
        a, b, t, s = d["a"], d["b"], d["t"], d["step"]
        if s == 0:
            for p in self.pets:
                p.mood, p.hp, p.hp_show = "war", 100.0, 0.0
            a.set_expr("wink", 1.3)
            a.say("C'est la guerre !", 1.8)
            d["cd"] = {a.name: 1.3, b.name: 1.9}
            self.nxt(d, 1)
        elif s == 1 and t > 1.4:
            b.set_expr("wink", 1.3)
            b.say("Même pas peur !", 1.8)
            self.nxt(d, 2)
        elif s == 2 and t > 1.3:
            self.nxt(d, 3)
        elif s == 3:
            if d.get("cloud"):
                return self.run_cloud(d, dt)
            for p in self.pets:
                if p.state == "ko":
                    w = p.partner
                    self.score[w.name] += 1
                    w.mood, w.hp_show = None, 4
                    w.set_expr("happy", 3)
                    w.say(WIN_LINES[w.name], 2.6)
                    if self.tray:
                        self.tray.setToolTip("H13ris — Hybris %d · %d Iblis"
                                             % (self.score["Hybris"], self.score["Iblis"]))
                    self.clear_shots()
                    d.update(w=w, l=p)
                    return self.nxt(d, 4)
            if t > 60:
                a.say("Match nul !", 2)
                b.say("...Égalité.", 2)
                self.clear_shots()
                d.update(w=a, l=b)
                return self.nxt(d, 5)
            self.resolve_charge(d)
            for f in (a, b):
                o = f.partner
                if f.state == "idle":
                    f.face(o)
                d["cd"][f.name] -= dt
                if d["cd"][f.name] <= 0 and f.state == "idle" and f.grounded() \
                        and o.state != "ko" and d.get("charger") is None and not d.get("cloud"):
                    self.war_action(f, o, d)
        elif s == 4:
            w, l = d["w"], d["l"]
            if t > 0.3 and not d.get("h1"):
                d["h1"] = True
                w.hop(420)
            if t > 1.0 and not d.get("h2"):
                d["h2"] = True
                w.hop(420)
                w.spark = 0.5
                w.emit("sparkle", 7, y=GROUND - 90)
            if t > 2.6:
                l.go_idle(30)
                l.hp, l.mood, l.hp_show = 100.0, None, 2.5
                l.hop(220)
                l.set_expr("pout", 3.5)
                l.say("Hmpf...", 2.2)
                self.nxt(d, 5)
        elif s == 5 and t > 1.4:
            w, l = d["w"], d["l"]
            for p in self.pets:
                p.mood = None
            if w.state == "idle" and l.grounded():
                dirn = 1 if l.cx() > w.cx() else -1
                w.go_to(l.cx() - dirn * 34, l.seg)
                self.nxt(d, 6)
            elif t > 6:
                self.end_duo()
        elif s == 6 and ((d["w"].state == "idle" and t > 0.2) or t > 9):
            w, l = d["w"], d["l"]
            w.face(l)
            l.face(w)
            w.say("Désolé... câlin ?", 2)
            self.nxt(d, 7)
        elif s == 7 and t > 1.8:
            w, l = d["w"], d["l"]
            l.say("...Ok. Câlin.", 2)
            for p in (w, l):
                p.hugging = True
                p.set_expr("happy", 3.2)
                p.emit("heart", 4, x=W / 2 + 30 * p.facing, y=GROUND - 70)
            self.nxt(d, 8)
        elif s == 8:
            if dt > 0 and int(t * 3) != int((t - dt) * 3):
                for p in self.pets:
                    p.emit("heart", 1, x=W / 2 + 30 * p.facing, y=GROUND - 75)
            if t > 3.2:
                self.reward(fun=10, bond=-6)
                self.end_duo()

    def war_action(self, f, o, d):
        dist = o.cx() - f.cx()
        dirn = 1 if dist > 0 else -1
        f.facing = dirn
        d["cd"][f.name] = rnd(0.9, 1.9)
        names = ATTACKS[f.name]
        r = random.random()
        if abs(dist) < 150 and r < 0.5:
            f.walk_to(f.cx() - dirn * 170, 160)
            d["cd"][f.name] = 0.5
        elif r < 0.50:
            self.shoot(f, o, arc=False)
            if random.random() < 0.3:
                f.say(names[0], 1.2)
        elif r < 0.75:
            for T in (0.75, 0.95, 1.15):
                self.shoot(f, o, arc=True, T=T)
            f.say(names[1], 1.3)
            d["cd"][f.name] += 0.6
        elif r < 0.90 and abs(dist) > 160:
            f.walk_to(o.cx() - dirn * 45, 330)
            f.say(names[2], 1.3)
            d["charger"] = f
        else:
            f.set_expr("wink", 1.2)
            f.say(random.choice(WAR_TAUNTS[f.name]), 2)
            d["cd"][f.name] += 0.8

    def resolve_charge(self, d):
        c = d.get("charger")
        if c is None:
            return
        o = c.partner
        if c.state != "walk":
            d["charger"] = None
            return
        if abs(c.cx() - o.cx()) < 62 and abs(c.y - o.y) < 30 and o.state in ("idle", "walk"):
            c.go_idle(30)
            o.go_idle(30)
            c.hide()
            dur = rnd(1.6, 2.6)
            o.cloud_t = dur
            d["cloud"] = dict(t=0.0, dur=dur, c=c, o=o)
            d["charger"] = None

    def run_cloud(self, d, dt):
        cl = d["cloud"]
        cl["t"] += dt
        c, o = cl["c"], cl["o"]
        if random.random() < dt * 8:
            o.emit("dust", 1, y=GROUND - 10, spread=40)
        if cl["t"] < cl["dur"]:
            return
        o.cloud_t = 0.0
        side = random.choice((-1, 1))
        c.x = self.terrain.clamp_x(o.cx() + side * 55, o.seg) - W / 2
        c.y = o.y
        c.seg = o.seg
        c.move(int(c.x), int(c.y))
        c.setVisible(self.visible and not self.paused)
        loser = o if random.random() < 0.6 else c
        winner = loser.partner
        dirn = 1 if loser.cx() >= winner.cx() else -1
        winner.launch(-dirn * 120, -260)
        self.damage(loser, rnd(15, 20), dirn)
        d["cloud"] = None

    def clear_shots(self):
        for q in self.shots:
            q.kill()
        self.shots = []

    def end_duo(self):
        self.clear_shots()
        self.duo = None
        for p in self.pets:
            p.cloud_t = 0.0
            if not self.paused and not p.gone:
                p.setVisible(self.visible)
            p.mood = "hunt" if self.role == "hunter" else "scared" if self.role == "prey" else None
            p.pending_ko, p.hugging, p.camo = False, False, False
            if p.expr == "closed":
                p.set_expr(None, 0)
            if p.ride_on is not None:
                p.dismount(True)
            if p.hp < 100 or p.state == "ko":
                p.hp = 100.0
            if p.state == "ko":
                p.go_idle(2)
            p.busy, p.arm_up = self.role is not None, False
            if p.state == "idle":
                p.timer = rnd(2, 5)

    def cancel_duo(self):
        if self.duo:
            self.end_duo()

    # ---------- menu / tray ----------
    def build_menu(self):
        m = QMenu()
        m.setToolTipsVisible(True)

        def add(menu, text, fn, tip=None):
            act = menu.addAction(text)
            act.triggered.connect(fn)
            if tip:
                act.setToolTip(tip)
            return act

        def check(menu, text, on, fn, tip=None):
            act = menu.addAction(text)
            act.setCheckable(True)
            act.setChecked(bool(on))
            act.toggled.connect(fn)
            if tip:
                act.setToolTip(tip)
            return act

        def radio(menu, choices, current, fn):
            grp = QActionGroup(menu)
            for key, label in choices:
                act = menu.addAction(label)
                act.setCheckable(True)
                act.setChecked(key == current)
                grp.addAction(act)
                act.triggered.connect(lambda _=False, k=key: fn(k))

        # en-tête vivant (mis à jour à chaque ouverture)
        self.title_act = m.addAction("H13ris — Hybris && Iblis")
        self.title_act.setEnabled(False)
        self.status_act = m.addAction("")
        self.status_act.setEnabled(False)
        self.update_act = add(m, "⬆ Mettre à jour", lambda: self.online.start_update())
        self.update_act.setVisible(False)
        m.addSeparator()

        # interactions du duo
        inter = m.addMenu("🎭 Interactions")
        for label, kind in (("💬 Discussion", "chat"), ("🙌 Check !", "highfive"),
                            ("🏃 Course-poursuite", "chase"), ("🙈 Cache-cache", "hide_seek"),
                            ("🐣 Portage", "piggy"), ("🏁 Course", "race"), ("📸 Photo souvenir", "photo"),
                            ("💃 Danse", "dance"), ("💢 Bousculade", "bump")):
            add(inter, label, lambda _=False, k=kind: self.force_duo(k))
        inter.addSeparator()
        add(inter, "🍪 Donner une friandise (sous le curseur)", lambda: self.toys.feed(1, at_cursor=True))
        add(inter, "🍬 Pluie de friandises", lambda: self.toys.feed(5, at_cursor=False))
        add(inter, "⚽ Lancer la balle", lambda: self.toys.throw_ball(at_cursor=True),
            "La balle part du curseur ; attrape-la et relance-la à la souris, ils courent après.")
        self.ball_away_act = add(inter, "🧺 Ranger la balle", self.toys.put_away)
        inter.addSeparator()
        add(inter, "⚔ Bataille de polochons", lambda: self.force_duo("war"))
        self.peace_act = add(inter, "🕊 Armistice (câlin)", self.armistice)

        # coffres et objets
        loot = m.addMenu("📦 Coffres && objets")
        loot.setToolTipsVisible(True)
        add(loot, "📦 Semer un coffre ici", lambda: self.sow(1, at_cursor=True), "Un coffre apparaît sous le curseur.")
        add(loot, "📦 Semer 3 coffres", lambda: self.sow(3), "Trois coffres au hasard sur les écrans.")
        give = loot.addMenu("🎁 Donner un objet")
        for key in ("jetpack", "ballon", "fusee", "potion_vol", "trottinette", "blaster",
                    "marteau", "bouclier", "potion_sang", "fumigene", "banane"):
            give.addAction(ITEMS[key]["label"]).triggered.connect(lambda _=False, k=key: self.give(k))
        loot.addSeparator()
        self.explore_act = add(loot, "🖥 Explorer un autre écran", self.explore)

        # famille et village (contenu vivant)
        self.family_menu = m.addMenu("👨‍👩‍👧 Famille && village")
        self.family_menu.setToolTipsVisible(True)
        self.family_menu.aboutToShow.connect(lambda: self.family.fill_menu(self.family_menu))
        self.fan_menu = m.addMenu("🎤 Fan meeting")
        self.fan_menu.aboutToShow.connect(lambda: self.fanmeet.fill_menu(self.fan_menu))
        m.addSeparator()

        # actions rapides
        self.war_act = check(m, "💥 Guerre totale (berserk)", self.war.active, self.war.toggle,
                             "Tout le monde devient berserk et se bat contre tout le monde, sans quartier. "
                             "Le dernier debout gagne la manche, puis tout le monde se relève. Décoche pour l'armistice.")
        self.demo_act = check(m, "🎬 Mode démo", False, self.family.toggle_demo,
                              "Une vie entière du village en huit minutes : naissance, école, bêtises, mariage, "
                              "petits-enfants, vieillesse. La vraie famille revient ensuite, intacte.")
        self.sleep_act = add(m, "😴 Tout le monde au dodo", self.all_sleep)
        self.wake_act = add(m, "☀ Réveil !", self.wake_all)
        self.hide_act = add(m, "👁 Masquer", self.toggle)
        m.addSeparator()

        # état et réglages
        self.state_menu = m.addMenu("📊 État")
        self.state_menu.aboutToShow.connect(self.fill_state_menu)
        cfg = m.addMenu("⚙ Réglages")
        cfg.setToolTipsVisible(True)
        mood = cfg.addMenu("🙂 Humeur du duo")
        radio(mood, [(k, c["label"]) for k, c in MODES.items()], self.mode, self.set_mode)
        rhythm = cfg.addMenu("⏳ Rythme de vie du village")
        radio(rhythm, (("court", "Court — une vie ≈ 3 jours de bureau"), ("normal", "Normal — une vie ≈ 1 semaine"),
                       ("long", "Long — une vie ≈ 1 mois")),
              self.settings.value("life_scale", "normal"), self.family.set_scale)
        eco = cfg.addMenu("🍃 Mode éco")
        eco.setToolTipsVisible(True)
        eco.setToolTip("Moins d'images par seconde, moins de particules, sieste quand tu t'absentes, "
                       "pas de visite surprise d'idoles.")
        radio(eco, list(ECO_MODES.items()), self.eco_pref, self.set_eco)
        cfg.addSeparator()
        self.hunt_act = check(cfg, "🎯 Mode chasse entre instances", self.hunt_enabled, self.toggle_hunt,
                              "Lance le script une deuxième fois : la première instance devient la Garde, "
                              "les suivantes des intrus traqués.")
        self.win_act = check(cfg, "🪟 Marcher sur le haut des fenêtres", self.win_walk, self.set_win_walk,
                             "Ils grimpent sur tes fenêtres ouvertes, se laissent porter quand tu les déplaces "
                             "et tombent si tu les fermes (Windows).")
        self.decor_act = check(cfg, "🏡 Décor du village (maison, école, bureau)", self.family.decor_on,
                               self.family.toggle_decor)
        self.moon_act = check(cfg, "☾ Départs vers la lune (vieillesse)", self.family.death_mode == "lune",
                              self.family.set_death_mode, "Décoché : les aînés restent pour toujours.")
        self.idol_act = check(cfg, "🎤 Visites surprises d'idoles", self.fanmeet.surprise, self.fanmeet.set_surprise,
                              "De temps en temps, un groupe passe au village.")
        self.online_act = check(cfg, "🌐 Vérifier les mises à jour", self.online.enabled, self.online.set_enabled,
                                "Une requête HTTPS vers GitHub toutes les 6 h (version, annonces).")
        self.ads_act = check(cfg, "📢 Messages sponsorisés", self.online.ads_on, self.online.set_ads,
                             "De temps en temps, un démon glisse un message ; clic dessus pour ouvrir le lien.")
        self.toast_act = check(cfg, "🔔 Notifications du village", self.family.toasts_on, self.family.set_toasts,
                               "Naissances, mariages, départs… trois notifications par jour au maximum.")
        if sys.platform == "win32":
            self.auto_act = check(cfg, "🚀 Lancer au démarrage de Windows", autostart_get(), self.toggle_autostart)
        cfg.addSeparator()
        self.backup_menu = cfg.addMenu("💾 Sauvegardes du village")
        self.backup_menu.aboutToShow.connect(lambda: self.backups.fill_menu(self.backup_menu))
        add(cfg, "📝 Journal d'erreurs", self.open_error_log,
            "Les erreurs sont notées ici au lieu de faire planter les démons.")
        self.about_menu = m.addMenu("ℹ À propos — %s" % AUTHOR)
        self.about_menu.aboutToShow.connect(lambda: self.online.fill_about(self.about_menu))
        m.addSeparator()
        add(m, "✖ Quitter", self.app.quit)
        m.aboutToShow.connect(self.refresh_menu)
        return m

    def status_text(self):
        f = self.family
        n = len(self.link.peers) + 1
        role = {"hunter": "la Garde", "prey": "intrus", None: "en paix"}[self.role]
        bits = [role if n == 1 else "%s · %d instances" % (role, n)]
        if self.fanmeet.active:
            bits.append("%s en visite !" % self.fanmeet.group["name"])
        if f.demo:
            bits.append("démo en cours")
        elif f.active:
            bits.append("%d habitant%s" % (f.population(), "s" if f.population() > 1 else ""))
        segs = len(self.terrain.segs)
        bits.append("%d écran%s" % (segs, "s" if segs > 1 else ""))
        if self.eco:
            bits.append("🍃 éco")
        if self.duo and self.duo["kind"] == "war":
            bits.append("bataille !")
        if self.war.active:
            bits.insert(0, self.war.status())
        return " · ".join(bits)

    def refresh_menu(self):
        f = self.family

        def sync(act, on):
            act.blockSignals(True)
            act.setChecked(bool(on))
            act.blockSignals(False)

        self.status_act.setText(self.status_text())
        self.peace_act.setEnabled(bool(self.duo and self.duo["kind"] == "war"))
        self.explore_act.setEnabled(len(self.terrain.segs) > 1)
        alive = [p for p in self.everyone() if p.active()]
        self.sleep_act.setEnabled(any(p.state != "sleep" for p in alive))
        self.wake_act.setEnabled(any(p.state == "sleep" for p in alive))
        self.hide_act.setText("👁 Masquer" if self.visible else "👁 Afficher")
        self.demo_act.setEnabled(f.demo or (f.active and self.role is None))
        sync(self.demo_act, f.demo)
        sync(self.war_act, self.war.active)
        self.war_act.setEnabled(self.war.active or self.role is None)
        sync(self.win_act, self.win_walk)
        self.ball_away_act.setEnabled(self.toys.ball is not None)
        sync(self.hunt_act, self.hunt_enabled)
        sync(self.decor_act, f.decor_on)
        sync(self.moon_act, f.death_mode == "lune")
        sync(self.toast_act, f.toasts_on)
        sync(self.idol_act, self.fanmeet.surprise)
        sync(self.online_act, self.online.enabled)
        sync(self.ads_act, self.online.ads_on)
        u = self.online.update
        self.update_act.setVisible(u is not None)
        if u is not None:
            self.update_act.setText("⬆ Mettre à jour (v%s)" % u["version"])
        self.update_tray_tip()

    def update_tray_tip(self):
        if self.tray is not None:
            self.tray.setToolTip("H13ris — " + self.status_text())

    def fill_state_menu(self):
        sm = self.state_menu
        sm.clear()

        def line(text):
            sm.addAction(text).setEnabled(False)

        for p in self.pets:
            it = ITEMS[p.item]["label"] if p.item else "rien en main"
            what = {"sleep": "dort", "walk": "se balade", "ride": "porté", "ghost": "fantôme", "gone": "éliminé",
                    "tunnel": "creuse", "drag": "dans ta main", "ko": "K.-O."}.get(p.state, "flâne")
            if p.fly_t > 0:
                what = "vole"
            elif p.duty:
                what = {"school": "à l'école", "study": "devoirs", "work": "au travail", "meal": "à table",
                        "sleep": "au lit", "help": "aide aux devoirs"}.get(p.duty, what)
            line("%s — énergie %d · fun %d · faim %d · %s · %s" % (p.name, p.energy, p.fun, p.hunger, it, what))
        line("Complicité : %d / 100" % self.bond)
        sm.addSeparator()
        n = len(self.link.peers) + 1
        role = {"hunter": "la Garde", "prey": "intrus", None: "en paix"}[self.role]
        line("Instances : %d — %s%s" % (n, role, " (arbitre)" if self.is_arbiter() and n > 1 else ""))
        line("Écrans : %d · coffres : %d · ouverts : %d" % (len(self.terrain.segs), len(self.chest_list()), self.opened))
        line("Humeur : %s" % self.cfg["label"])
        if self.eco:
            why = "batterie" if self.eco_pref == "auto" else "toujours"
            line("Mode éco : actif (%s) · %d images/s au plus" % (why, ECO_FPS_ACTIVE))
        else:
            line("Mode éco : %s" % ("en attente de la batterie" if self.eco_pref == "auto" else "désactivé"))
        f = self.family
        if f.active:
            sm.addSeparator()
            line("Village : %d habitant%s · %.1f h de vie · %d parti%s vers la lune"
                 % (f.population(), "s" if f.population() > 1 else "", f.hours,
                    len(f.memorial), "s" if len(f.memorial) > 1 else ""))
            c = f.slot
            when = ("%s %02d:%02d" % ("semaine" if c.get("weekday") else "week-end", int(c["h"]), int((c["h"] % 1) * 60))
                    if c else "")
            line("Journée : %s%s" % (f.slot_label(), " (%s)" % when if when else ""))

    def set_mode(self, k):
        self.mode = k
        self.settings.setValue("mode", k)

    def toggle_hunt(self, on):
        self.hunt_enabled = on
        self.settings.setValue("hunt", on)
        if not self.is_arbiter():
            self.link.emit(type="hunt", to="arb", on=on)

    def toggle_autostart(self, on):
        ok = autostart_set(on)
        if not ok:
            self.auto_act.blockSignals(True)
            self.auto_act.setChecked(autostart_get())
            self.auto_act.blockSignals(False)
        p = random.choice(self.pets)
        p.say(("À demain matin !" if on else "Ok, je reste sage.") if ok else "Oups, registre refusé.", 2.4)
        if ok and on:
            p.set_expr("happy", 1.5)

    def on_tray(self, reason):
        if reason == QSystemTrayIcon.ActivationReason.DoubleClick:
            self.toggle()

    def force_duo(self, kind):
        self.cancel_duo()
        for p in self.pets:
            if p.state == "walk":
                p.go_idle()
            p.dizzy = 0.0
        if not self.start_duo(kind):
            random.choice(self.pets).say("Pas maintenant !", 1.5)

    def give(self, kind):
        pool = [p for p in self.pets if p.active() and p.state in ("idle", "walk", "sleep")]
        if not pool:
            return
        p = random.choice(pool)
        p.wake("Oh ?")
        p.give_item(kind)
        if self.role is not None and p.item in FLIGHT_ITEMS:
            p.use_item()

    def explore(self):
        T = self.terrain
        if len(T.segs) < 2:
            random.choice(self.pets).say("Il n'y a qu'un écran !", 1.8)
            return
        self.cancel_duo()
        for p in self.pets:
            if p.state in ("idle", "walk", "sleep"):
                p.wake("On bouge !")
                seg = T.random_seg(exclude=p.seg)
                p.go_to(T.random_x(seg), seg)

    def armistice(self):
        if self.duo and self.duo["kind"] == "war":
            self.end_duo()
            for p in self.pets:
                p.say("Paix !", 2)
                p.set_expr("happy", 2)
                p.emit("heart", 4, y=GROUND - 80)

    def all_sleep(self):
        self.cancel_duo()
        self.fanmeet.end()
        for p in self.everyone():
            if p.grounded():
                p.sleep(rnd(60, 120))

    def wake_all(self):
        for p in self.everyone():
            p.wake("Debout !")

    def toggle(self):
        self.visible = not self.visible
        if not self.visible:
            self.cancel_duo()
        for p in self.everyone():
            p.setVisible(self.visible and not self.paused and not p.gone)
        if self.visible:
            self.ensure_props()
        else:
            for pr in self.props.values():
                pr.hide()
            self.family.set_visible(False)
            self.fanmeet.set_visible(False)
        self.toys.set_visible(self.visible)

    def open_error_log(self):
        if not os.path.exists(ERRORS.path):
            ERRORS.info("journal créé (aucune erreur pour l'instant)")
        open_path(ERRORS.path)

    @staticmethod
    def make_icon(pet):
        pm = QPixmap(W, H)
        pm.fill(Qt.GlobalColor.transparent)
        p = QPainter(pm)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        state, seg = pet.state, pet.seg
        pet.state, pet.seg = "idle", Seg(0, 0, pet.feet() + 1000, 0)     # pas d'ombre
        pet.paint_all(p, bubble=False)
        pet.state, pet.seg = state, seg
        p.end()
        return QIcon(pm.copy(int(W / 2 - 46), GROUND - 92, 92, 92))


def main():
    if "--autostart" in sys.argv:
        i = sys.argv.index("--autostart")
        on = (sys.argv[i + 1:i + 2] or ["on"])[0].lower() != "off"
        ok = autostart_set(on)
        try:                                                   # pas de console dans l'exe
            print(("Démarrage auto " + ("activé" if on else "désactivé")) if ok
                  else "Impossible (Windows uniquement).")
        except Exception:
            pass
        app_settings().setValue("autostart_init", True)
        return
    signal.signal(signal.SIGINT, signal.SIG_DFL)
    ERRORS.install()
    ERRORS.info("démarrage v%s (%s, Python %s)" % (APP_VERSION, sys.platform, sys.version.split()[0]))
    app = QApplication(sys.argv)
    app.setQuitOnLastWindowClosed(False)
    world = World(app)  # noqa: F841 (garder la référence)
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
