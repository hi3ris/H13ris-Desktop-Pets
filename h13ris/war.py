"""Guerre totale : mode berserk, tous contre tous."""
import random

from PyQt6.QtWidgets import QSystemTrayIcon

from .config import GROUND, RUN_SPEED, WEAPONS
from .util import rnd


# --------------------------------------------------------------------------- #
# Guerre totale : tout le monde passe en mode berserk et se bat contre tout le
# monde, sans quartier (façon dessin animé). Manches : le dernier debout gagne,
# puis tout le monde se relève pour la suivante.
# --------------------------------------------------------------------------- #
WAR_CRIES = ["RAAAAH !", "SANS QUARTIER !", "BERSERK !", "Tous contre tous !", "GRRRR !",
             "Personne n'est mon ami !", "À L'ATTAQUE !", "Je vais tout casser !"]
WAR_HITS = ["Prends ça !", "Et BIM !", "Encore !", "RAAH !", "Tu es à moi !", "Pas de pitié !"]
WAR_SLAM = ["ONDE DE CHOC !", "SÉISME !", "RAAAAAH !"]
WAR_KO = ["Gnééé...", "x_x", "Je reviendrai...", "Pas juste...", "Aïe aïe aïe..."]
WAR_WIN = ["DERNIER DEBOUT !", "Qui d'autre ?!", "CHAMPION !", "Invincible !"]
WAR_ROUND_PAUSE = 4.5
WAR_ROUND_MAX = 120.0
WAR_RAGE = 1.35            # dégâts au corps à corps
WAR_ARMS_EVERY = (12.0, 22.0)


class TotalWar:
    def __init__(self, world):
        self.w = world
        self.active = False
        self.round = 0
        self.t = 0.0
        self.pause_t = 0.0
        self.winner = None
        self.score = {}
        self.kos = {}
        self.cd = {}
        self.arms_t = 0.0
        self.sheltered = []

    def fighters(self):
        w = self.w
        return [p for p in w.pets + w.family.alive()
                if p.active() and getattr(p, "stage", "adulte") != "bébé"]

    def standing(self):
        return [p for p in self.fighters() if p.state != "ko" and not p.pending_ko]

    # ---------- marche / arrêt ----------
    def start(self):
        w = self.w
        if self.active:
            return True
        if w.role is not None:
            p = random.choice(w.pets)
            p.say("Pas pendant la chasse !", 2)
            return False
        if w.family.demo:
            w.family.stop_demo(msg=False)
        w.cancel_duo()
        w.fanmeet.end(quiet=True)
        w.family.end_scene()
        w.toys.put_away()
        self.active = True
        self.round, self.score, self.kos = 0, {}, {}
        self.sheltered = []
        for p in w.family.alive():
            if getattr(p, "stage", "") == "bébé":               # les bébés sont à l'abri (ils dorment)
                self.sheltered.append(p)
                p.duty = None
                if p.state in ("idle", "walk"):
                    p.sleep(9999)
        self.new_round()
        if w.tray is not None:
            try:
                w.tray.showMessage("H13ris — GUERRE TOTALE", "Mode berserk : tous contre tous, sans quartier !",
                                   QSystemTrayIcon.MessageIcon.Warning, 4000)
            except Exception:
                pass
        return True

    def stop(self, quiet=False):
        w = self.w
        if not self.active:
            return
        self.active = False
        w.clear_shots()
        for p in w.pets + w.family.people:
            p.berserk = False
            p.pending_ko = False
            p.mood = "hunt" if w.role == "hunter" else "scared" if w.role == "prey" else None
            p.hp, p.hp_show = 100.0, 1.5
            p.item, p.ammo = (None, 0) if p.item in WEAPONS else (p.item, p.ammo)
            if p.state == "ko":
                p.go_idle(rnd(1.5, 3))
                p.hop(220)
        for p in self.sheltered:
            if p.state == "sleep":
                p.wake(None)
        self.sheltered = []
        if w.family.active:
            w.family.assign_duties(force=True)
        if not quiet:
            a, b = w.pets
            if a.active():
                a.say("Armistice... on se fait un câlin ?", 2.4)
            if b.active():
                b.set_expr("happy", 2.5)
                b.emit("heart", 3, y=GROUND - 80)

    def toggle(self, on):
        if on:
            ok = self.start()
            if not ok:
                self.w.sync_war_act()
        else:
            self.stop()

    def new_round(self):
        self.round += 1
        self.t, self.pause_t, self.winner = 0.0, 0.0, None
        self.arms_t = rnd(*WAR_ARMS_EVERY) * 0.5
        self.cd = {}
        for i, p in enumerate(self.fighters()):
            if p.state == "sleep":
                p.wake(None)
            if p.state == "ko":
                p.go_idle(0.2)
            if p.ride_on is not None:
                p.dismount(False)
            p.berserk, p.mood = True, "war"
            p.hp, p.hp_show, p.pending_ko = 100.0, 2.5, False
            p.duty, p.helping, p.busy = None, None, False
            p.ai["war_tgt"] = None
            p.ai["hit_by"] = None
            self.cd[p.name] = rnd(0.8, 1.8) + i * 0.1
            self.score.setdefault(p.name, 0)
            self.kos.setdefault(p.name, 0)
            p.set_expr(None, 0)
            p.emit("flame", 6, y=GROUND - 10, spread=26)
            if random.random() < 0.6 or p in self.w.pets:
                p.say(("Manche %d ! " % self.round if self.round > 1 and random.random() < 0.5 else "")
                      + random.choice(WAR_CRIES), 2.0)
        self.w.update_tray_tip()

    # ---------- événements ----------
    def on_hit(self, o, by):
        if by and o is not None:
            o.ai["hit_by"] = by

    def on_ko(self, o, by):
        self.kos[o.name] = self.kos.get(o.name, 0) + 1
        if random.random() < 0.6:
            o.say(random.choice(WAR_KO), 1.8)
        if by:
            killer = self.w.pet_by_name(by)
            if killer is not None and killer.state != "ko" and random.random() < 0.5:
                killer.say(random.choice(["K.-O. !", "Au suivant !", "Un de moins !", "QUI EST LE PROCHAIN ?"]), 1.6)

    # ---------- boucle ----------
    def tick(self, dt):
        if not self.active or dt <= 0:
            return
        self.t += dt
        fighters = self.fighters()
        standing = [p for p in fighters if p.state != "ko" and not p.pending_ko]
        if self.winner is not None or len(standing) <= 1:
            if self.winner is None:
                self.end_round(standing[0] if standing else None)
            self.pause_t += dt
            win = self.winner
            if win is not None and win.active() and win.grounded() and int(self.pause_t * 1.5) != int((self.pause_t - dt) * 1.5):
                win.hop(380)
                win.emit("sparkle", 5, y=GROUND - 90)
            if self.pause_t >= WAR_ROUND_PAUSE:
                self.new_round()
            return
        if self.t > WAR_ROUND_MAX:                               # manche trop longue : le plus en forme gagne
            self.end_round(max(standing, key=lambda q: q.hp))
            return
        self.arms_t -= dt
        if self.arms_t <= 0:                                    # largage d'armes
            self.arms_t = rnd(*WAR_ARMS_EVERY)
            lucky = random.choice(standing)
            if lucky.item not in WEAPONS:
                lucky.give_item(random.choice(WEAPONS))
        for f in standing:
            self.brain(f, standing, dt)

    def end_round(self, win):
        w = self.w
        self.winner = win if win is not None else self.w.pets[0]
        self.pause_t = 0.0
        w.clear_shots()
        if win is not None:
            self.score[win.name] = self.score.get(win.name, 0) + 1
            win.set_expr("happy", WAR_ROUND_PAUSE)
            win.say(random.choice(WAR_WIN), 2.6)
            win.spark = 0.6
            win.ai["war_tgt"] = None
            if win.state == "walk":
                win.go_idle(WAR_ROUND_PAUSE)
        w.update_tray_tip()

    def pick_target(self, f, standing):
        others = [q for q in standing if q is not f]
        if not others:
            return None
        cur = f.ai.get("war_tgt")
        hb = f.ai.get("hit_by")
        if hb:                                                  # vengeance immédiate
            q = next((o for o in others if o.name == hb), None)
            f.ai["hit_by"] = None
            if q is not None and random.random() < 0.75:
                f.ai["war_tgt"] = q
                if random.random() < 0.25:
                    f.say("Toi !! " + random.choice(["Tu vas voir !", "GRRR !", "Viens là !"]), 1.4)
                return q
        if cur in others and random.random() > 0.004:
            return cur
        f.ai["war_tgt"] = q = min(others, key=lambda o: abs(o.cx() - f.cx()) + abs(o.feet() - f.feet()) * 1.5
                                 + rnd(0, 220))
        return q

    def brain(self, f, standing, dt):
        w = self.w
        if random.random() < dt * 2.5:                         # vapeur de rage
            f.emit("smoke", 1, y=GROUND - 92, spread=14)
        if f.state not in ("idle", "walk") or f.ride_on is not None or f.opening is not None:
            return
        tgt = self.pick_target(f, standing)
        if tgt is None:
            return
        self.cd[f.name] = self.cd.get(f.name, 1.0) - dt
        dx = tgt.cx() - f.cx()
        d = abs(dx)
        elev = tgt.feet() - f.feet()
        dirn = 1 if dx > 0 else -1
        if f.state == "idle":
            f.facing = dirn
        if self.cd[f.name] > 0 or not f.grounded():
            if f.state == "idle" and d > 90 and f.grounded() and self.cd[f.name] < 0.5:
                f.go_to(tgt.cx() - dirn * 50, tgt.seg, RUN_SPEED * 1.2)
            return
        f.facing = dirn
        near = [q for q in standing if q is not f and abs(q.cx() - f.cx()) < 140 and abs(q.feet() - f.feet()) < 70]
        r = random.random()
        if len(near) >= 2 and r < 0.35:                         # onde de choc berserk
            f.say(random.choice(WAR_SLAM), 1.4)
            f.hop(420)
            f.emit("flame", 8, y=GROUND - 6, spread=40)
            f.emit("dust", 8, y=GROUND - 2, spread=60)
            for q in near:
                qd = 1 if q.cx() > f.cx() else -1
                w.hit(q, rnd(10, 15), qd, "slam", f)
            self.cd[f.name] = rnd(1.6, 2.4)
            return
        if f.item in WEAPONS and w.attack(f, tgt, d, elev):
            self.cd[f.name] = rnd(0.45, 0.9)
            return
        if d < 66 and abs(elev) < 60:                           # corps à corps
            w.hit(tgt, rnd(10, 15) * WAR_RAGE, dirn, "tackle", f)
            f.attack_t = 0.3
            f.hop(240)
            if random.random() < 0.2:
                f.say(random.choice(WAR_HITS), 1.1)
            self.cd[f.name] = rnd(0.35, 0.75)
        elif d < 520 and r < 0.55:
            if r < 0.2 and d > 180:                             # salve en cloche
                for T_ in (0.7, 0.9, 1.1):
                    w.shoot(f, tgt, arc=True, T=T_ * max(0.8, d / 420), dmg=rnd(7, 10))
                self.cd[f.name] = rnd(1.0, 1.6)
            else:
                w.shoot(f, tgt, arc=(d > 260 or abs(elev) > 60), T=max(0.6, d / 420),
                        spread=60 if abs(elev) > 60 else 12, dmg=rnd(9, 13))
                self.cd[f.name] = rnd(0.5, 1.0)
        else:                                                   # charge
            f.go_to(tgt.cx() - dirn * 40, tgt.seg, RUN_SPEED * 1.35)
            if random.random() < 0.15:
                f.say(random.choice(WAR_CRIES), 1.2)
            self.cd[f.name] = rnd(0.25, 0.5)

    def status(self):
        if not self.active:
            return None
        top = sorted(self.score.items(), key=lambda kv: -kv[1])[:3]
        return "⚔ Guerre totale — manche %d · %s" % (
            self.round, " · ".join("%s %d" % kv for kv in top) if top else "")
