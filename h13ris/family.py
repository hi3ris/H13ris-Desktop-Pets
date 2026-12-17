"""Vie de famille et de communauté."""
import datetime
import json
import os
import random
import tempfile
import time
import webbrowser

from PyQt6.QtCore import QTimer
from PyQt6.QtWidgets import QSystemTrayIcon

from .config import (BIRTH_BOND, BIRTH_COOLDOWN, BOOK_KINDS, DEMO_AGE, DEMO_DAY, DEMO_MAX, DUO_CHATS,
    EGG_HATCH, FAREWELL_H, GROUND, HOMEWORK_MIN, ITEMS, KID_LINES, LIFE_SCALES, PERSONAS, POP_MAX, ROUTINE,
    SKINS, SOLO_LINES, W, WALK_SPEED)
from .util import dist2, rnd
from .person import Person
from .overlays import Prop


# --------------------------------------------------------------------------- #
# Vie de famille et de communauté (dans l'instance arbitre uniquement) :
# journée réelle (école, devoirs, travail, repas, dodo), besoins et caractères,
# bêtises et punitions, amours, mariages, œufs, visiteurs du village,
# anniversaires, vieillesse, départs vers la lune, deuil, chronique et livre.
# --------------------------------------------------------------------------- #
GRADE_LETTERS = ["F", "D", "C", "B", "A"]


def grade_letter(g):
    return GRADE_LETTERS[max(0, min(4, int(round(g))))]


class Family:
    def __init__(self, world):
        self.w = world
        self.people = []
        self.memorial = []
        self.events = []
        self.graves = []
        self.egg = None
        self.scene = None
        self.queue = []
        self.decor = {}
        self.dyn = {}
        self.active = False
        st = world.settings
        self.hours = float(st.value("hours", 0.0))
        self.scale = LIFE_SCALES.get(st.value("life_scale", "normal"), 1.0)
        self.decor_on = st.value("decor", True, type=bool)
        self.death_mode = st.value("death_mode", "lune")
        self.toasts_on = st.value("toasts", True, type=bool)
        self.last_birth = float(st.value("last_birth", 0.0))
        self.visitor_cd = float(st.value("visitor_cd", rnd(1200, 2400)))
        self.egg_cd = 0.0
        self.save_t = 30.0
        self.assign_t = 0.0
        self.slot = {}
        self.today = None
        self.toasts = 0
        self.scene_cd = 0.0
        self.festival_done = None
        self.bubble_cd = 0.0
        self.story_cd = 0.0
        self.hw_reminded = None
        self.toast_cap = 3
        # mode démo : une vie entière en quelques minutes, sans toucher à la vraie famille
        self.demo = False
        self.demo_t = 0.0
        self.demo_done = None
        self.demo_fest = False

    # ---------- activation / sauvegarde ----------
    def activate(self):
        if self.active:
            return
        self.active = True
        w, st = self.w, self.w.settings
        for p in w.pets:
            key = "persona_" + p.name
            saved = st.value(key, "")
            p.persona = [x for x in str(saved).split(",") if x in PERSONAS] if saved else random.sample(PERSONAS, 2)
            st.setValue(key, ",".join(p.persona))
        self.load()
        self.assign_duties(force=True)

    def load(self):
        """Recharge habitants, mémorial, chronique et tombes depuis la sauvegarde."""
        w, st = self.w, self.w.settings
        for key, default in (("people", "[]"), ("memorial", "[]"), ("events", "[]"), ("graves", "[]")):
            try:
                data = json.loads(st.value(key, default))
            except (TypeError, ValueError):
                data = []
            setattr(self, key, data)
        loaded = []
        for tr in self.people[:POP_MAX]:
            try:
                loaded.append(Person(w, tr))
            except Exception:
                continue
        self.people = loaded
        home = w.terrain.segs[0]
        for p in self.people:
            p.x = w.terrain.clamp_x(self.home_x() + rnd(-200, 200), home) - W / 2
            p.y = home.yb - GROUND
            p.seg = home
            p.state = "idle"
            p.timer = rnd(1, 3)
            p.setVisible(w.visible and not w.paused)
        self.build_decor()

    def clear_cast(self):
        """Retire tous les habitants et objets de l'écran (sans rien sauvegarder)."""
        self.end_scene()
        for p in self.people:
            p.hide()
        self.people = []
        for pr in list(self.decor.values()) + list(self.dyn.values()):
            pr.kill()
        self.decor, self.dyn = {}, {}
        if self.egg and self.egg.get("prop"):
            self.egg["prop"].kill()
        self.egg, self.queue = None, []
        for p in self.w.pets:
            p.duty, p.helping, p.ribbon_t = None, None, 0.0

    def deactivate(self):
        """Une instance plus ancienne est arbitre : on lui laisse la famille (sans écraser la sauvegarde)."""
        if not self.active:
            return
        self.demo = False
        self.active = False
        self.clear_cast()

    # ---------- mode démo ----------
    def start_demo(self):
        """Une vie entière en ~8 minutes : naissance, école, bêtises, mariage, petits-enfants, vieillesse."""
        w = self.w
        if not self.active or self.demo:
            return
        self.save()                                             # la vraie famille est à l'abri
        w.cancel_duo()
        self.clear_cast()
        self.memorial, self.graves, self.events = [], [], []
        self.build_decor()
        self.demo, self.demo_t, self.demo_done, self.demo_fest = True, 0.0, None, False
        self.toast_cap, self.toasts = 12, 0
        self.visitor_cd, self.egg_cd, self.scene_cd, self.story_cd = 15.0, 0.0, 0.0, 0.0
        for p in w.pets:
            p.hunger = p.energy = 100.0
            if p.state == "sleep":
                p.wake("Action !")
        self.assign_duties(force=True)
        self.log("fete", "Mode démo : une vie entière en huit minutes.", toast=True)
        self.force_birth()
        self.sync_demo_act()

    def stop_demo(self, msg=True):
        if not self.demo:
            return
        self.demo = False
        self.toast_cap = 3
        self.clear_cast()
        self.load()                                             # retour de la vraie famille
        self.assign_duties(force=True)
        self.sync_demo_act()
        if msg and self.w.tray is not None:
            try:
                self.w.tray.showMessage("H13ris — démo", "Fin de la démo : la vraie famille est de retour.",
                                        QSystemTrayIcon.MessageIcon.Information, 5000)
            except Exception:
                pass

    def demo_tick(self, dt):
        self.demo_t += dt
        t = self.demo_t
        if t > 25 and not self.people and self.egg is None:      # sécurité : ponte directe
            a = self.w.pets[0]
            self.lay_egg(a.cx() + 60 * a.facing, self.home_seg(), self.w.pets, hatch=8)
        if not self.demo_fest and t > 330 and self.scene is None and not self.queue:
            self.demo_fest = True
            self.force_festival(" (démo)")
        if self.memorial and self.demo_done is None:
            self.demo_done = t
        if (self.demo_done is not None and t - self.demo_done > 40 and self.scene is None) or t > DEMO_MAX:
            self.stop_demo()

    def demo_clock(self):
        """Journée en tranches de quelques secondes ; chaque « jour » de démo change de date."""
        total = sum(d for _, d in DEMO_DAY)
        day, rem = divmod(self.demo_t, total)
        h = DEMO_DAY[-1][0]
        for hour, dur in DEMO_DAY:
            if rem < dur:
                h = hour
                break
            rem -= dur
        base = datetime.datetime.now().replace(hour=int(h), minute=int((h % 1) * 60), second=0, microsecond=0)
        return base + datetime.timedelta(days=int(day) + 1)

    def cool(self, lo, hi, demo_lo=None, demo_hi=None):
        """Délai aléatoire, raccourci en mode démo."""
        if self.demo:
            return rnd(demo_lo if demo_lo is not None else lo / 10, demo_hi if demo_hi is not None else hi / 10)
        return rnd(lo, hi)

    def save(self):
        if not self.active or self.demo:
            return
        st = self.w.settings
        try:
            st.setValue("people", json.dumps([p.to_dict() for p in self.people if not p.dead]))
            st.setValue("memorial", json.dumps(self.memorial[-40:]))
            st.setValue("events", json.dumps(self.events[-400:]))
            st.setValue("graves", json.dumps(self.graves[-8:]))
            st.setValue("hours", self.hours)
            st.setValue("visitor_cd", self.visitor_cd)
            st.setValue("last_birth", self.last_birth)
        except Exception:
            pass

    def by_name(self, name):
        for p in self.w.pets + self.people:
            if p.name == name:
                return p
        return None

    def alive(self):
        return [p for p in self.people if not p.dead and p.leaving is None]

    def population(self):
        return len(self.w.pets) + len(self.alive())

    def minors(self):
        return [p for p in self.alive() if p.is_minor()]

    def adults(self):
        return [p for p in self.alive() if p.is_adult()]

    def parents_of(self, p):
        out = [self.by_name(n) for n in getattr(p, "parents", [])]
        out = [q for q in out if q is not None and q.active() and not getattr(q, "dead", False)]
        return out or [q for q in self.w.pets if q.active()]

    def children_of(self, p):
        return [k for k in self.alive() if p.name in k.parents]

    def home_seg(self):
        return self.w.terrain.segs[0]

    def home_x(self):
        seg = self.home_seg()
        return seg.x0 + seg.width * 0.22

    def desk_x(self):
        seg = self.home_seg()
        return seg.x0 + seg.width * 0.42

    def school_x(self):
        seg = self.home_seg()
        return seg.x0 + seg.width * 0.80

    def cemetery_x(self, i):
        seg = self.home_seg()
        return seg.x0 + 110 + i * 46

    # ---------- décor ----------
    def build_decor(self):
        for pr in self.decor.values():
            pr.kill()
        self.decor = {}
        if not (self.decor_on and self.w.visible and not self.w.paused):
            return
        seg = self.home_seg()
        self.decor["maison"] = Prop("maison", self.home_x(), seg.yb)
        self.decor["bureau"] = Prop("bureau", self.desk_x(), seg.yb)
        self.decor["ecole"] = Prop("ecole", self.school_x(), seg.yb)
        for i, g in enumerate(self.graves[-6:]):
            pr = Prop("tombe", self.cemetery_x(i), seg.yb, label=g.get("name", ""))
            pr.flowers = int(g.get("flowers", 1))
            self.decor["tombe%d" % i] = pr

    def set_visible(self, on):
        if not self.active:
            return
        for pr in list(self.decor.values()) + list(self.dyn.values()):
            pr.setVisible(on)
        if self.egg and self.egg.get("prop"):
            self.egg["prop"].setVisible(on)
        if on and self.decor_on and not self.decor:
            self.build_decor()

    def toggle_decor(self, on):
        self.decor_on = on
        self.w.settings.setValue("decor", on)
        self.build_decor()

    def set_scale(self, key):
        self.scale = LIFE_SCALES.get(key, 1.0)
        self.w.settings.setValue("life_scale", key)
        for p in self.people:
            p.apply_stage()

    def set_death_mode(self, on):
        self.death_mode = "lune" if on else "jamais"
        self.w.settings.setValue("death_mode", self.death_mode)

    def set_toasts(self, on):
        self.toasts_on = bool(on)
        self.w.settings.setValue("toasts", self.toasts_on)

    def slot_label(self):
        """Moment de la journée du village, pour le menu."""
        c = self.slot
        if not c:
            return "—"
        if c.get("night"):
            return "nuit"
        for key, lab in (("school", "école"), ("homework", "devoirs"), ("lunch", "déjeuner"), ("snack", "goûter"),
                         ("dinner", "dîner"), ("work", "travail"), ("evening", "soirée")):
            if c.get(key):
                return lab
        return "temps libre"

    def person_label(self, p):
        """Une ligne par habitant : nom — étape, âge · caractère · note/mariage · activité."""
        duty = {"school": "à l'école", "study": "fait ses devoirs", "work": "au travail", "meal": "à table",
                "sleep": "au lit", "help": "aide aux devoirs"}
        bits = ["%s/%s" % tuple(p.persona) if len(p.persona) == 2 else "/".join(p.persona)]
        if p.is_minor() and p.stage != "bébé":
            bits.append("note %s" % grade_letter(p.grade))
        if p.spouse:
            bits.append("marié%s à %s" % ("e" if p.name[-1] == "a" else "", p.spouse))
        if p.visitor:
            bits.append("visiteur")
        if p.punished_t > 0:
            bits.append("au coin")
        elif p.state == "sleep":
            bits.append("dort")
        elif p.duty in duty:
            bits.append(duty[p.duty])
        elif p.farewell:
            bits.append("fait ses adieux")
        return "%s — %s, %.1f h · %s" % (p.name, p.stage, p.age, " · ".join(bits))

    def add_dyn(self, kind, x, y, **kw):
        did = "%s-%d" % (kind, self.w.new_id_int())
        if self.w.visible and not self.w.paused:
            self.dyn[did] = Prop(kind, x, y, **kw)
        return did

    def drop_dyn(self, did):
        pr = self.dyn.pop(did, None)
        if pr is not None:
            pr.kill()

    # ---------- chronique ----------
    def log(self, kind, text, toast=False):
        stamp = datetime.datetime.now().strftime("%Y-%m-%d %H:%M")
        self.events.append(dict(t=stamp, k=kind, s=text))
        self.events = self.events[-400:]
        today = datetime.date.today().isoformat()
        if self.today != today:
            self.today, self.toasts = today, 0
        if toast and self.toasts_on and self.w.tray is not None and self.toasts < self.toast_cap:
            self.toasts += 1
            try:
                self.w.tray.showMessage("H13ris — %s" % kind, text, QSystemTrayIcon.MessageIcon.Information, 6000)
            except Exception:
                pass

    def famsay(self, p, text, dur=2.0, force=False):
        if force or self.bubble_cd <= 0:
            p.say(text, dur)
            self.bubble_cd = 10.0
            return True
        return False

    # ---------- boucle ----------
    def tick(self, dt):
        if not self.active or dt <= 0:
            return
        self.hours += dt / 3600.0
        self.save_t -= dt
        self.bubble_cd = max(0.0, self.bubble_cd - dt)
        self.story_cd = max(0.0, self.story_cd - dt)
        self.scene_cd = max(0.0, self.scene_cd - dt)
        self.assign_t -= dt
        if self.assign_t <= 0:
            self.assign_t = 1.0 if self.demo else 5.0
            self.assign_duties()
        if self.demo:
            self.demo_tick(dt)
            if not self.active:
                return
        self.needs_tick(dt)
        self.egg_tick(dt)
        self.people_tick(dt)
        self.scene_tick(dt)
        self.social_tick(dt)
        for did, pr in list(self.dyn.items()):
            pr.step(dt)
            if pr.kind in ("gribouillis",) and pr.age > 600:
                self.drop_dyn(did)
            elif pr.kind == "gateau" and pr.age > 90:
                self.drop_dyn(did)
            elif pr.kind == "cadeau" and pr.age > 60:
                self.drop_dyn(did)
        for pr in self.decor.values():
            pr.step(dt)
        if self.egg and self.egg.get("prop") is not None:
            self.egg["prop"].step(dt)
        if self.save_t <= 0:
            self.save_t = 30.0
            self.save()

    # ---------- journée réelle ----------
    def clock(self):
        if self.demo:
            now, wd = self.demo_clock(), True
        else:
            now = datetime.datetime.now()
            wd = now.weekday() < 5
        h = now.hour + now.minute / 60.0
        r = ROUTINE
        return dict(h=h, weekday=wd, today=now.date().isoformat(),
                    night=(h >= r["bed_adult"] or h < r["wake"]),
                    bed_kid=(h >= r["bed_kid"] or h < r["wake"]),
                    bed_teen=(h >= r["bed_teen"] or h < r["wake"]),
                    school=wd and r["school"][0] <= h < r["school"][1],
                    work=wd and (r["work"][0] <= h < r["work"][1] or r["work"][2] <= h < r["work"][3]),
                    homework=wd and r["homework"] <= h < r["homework"] + 1.5,
                    lunch=r["lunch"] <= h < r["lunch"] + 0.5,
                    snack=r["snack"] <= h < r["snack"] + 0.5,
                    dinner=r["dinner"] <= h < r["dinner"] + 0.5,
                    evening=(20.0 <= h < 22.0))

    def assign_duties(self, force=False):
        w = self.w
        self.slot = c = self.clock()
        busy_scene = self.scene is not None or w.role is not None
        for p in w.pets + self.alive():
            if p.duty == "help" and not force:
                continue
            duty = None
            kid = getattr(p, "is_kid", False)
            stage = getattr(p, "stage", "adulte")
            if busy_scene:
                duty = None
            elif stage == "bébé":
                duty = "sleep" if c["bed_kid"] else None
            elif stage in ("enfant", "ado"):
                if (c["bed_kid"] if stage == "enfant" else c["bed_teen"]):
                    duty = "sleep"
                elif c["school"] and not getattr(p, "skip_day", None) == c["today"]:
                    duty = "school"
                elif c["homework"] and p.hw_day != c["today"]:
                    duty = "study"
                elif c["snack"] or c["dinner"]:
                    duty = "meal"
            else:                                             # adultes, aînés, fondateurs
                if c["night"]:
                    duty = "sleep"
                elif c["lunch"] or c["dinner"]:
                    duty = "meal"
                elif c["work"] and stage == "adulte" and not getattr(p, "visitor", False) \
                        and ((not kid and c["h"] < 12) if self.demo
                             else ((self.hours * 60 + hash(p.name) % 40) % 40) < 12):
                    duty = "work"
                elif stage == "aîné" and 14.0 <= c["h"] < 15.0:
                    duty = "sleep"
            if duty != p.duty:
                p.duty = duty
                p.study_t = 0.0
                if duty != "sleep" and p.state == "sleep" and not c["night"] and (duty or p.energy > 40):
                    p.wake("Hm ? Déjà ?" if duty is None else random.choice(
                        ["Debout !", "C'est l'heure !", "*bâille* J'arrive.", "Hm... oui oui."]))
                if duty == "school" and kid and self.bubble_cd <= 0:
                    self.famsay(p, random.choice(KID_LINES["school"]), 1.8)

    def duty_target(self, p):
        """Position à rejoindre pour le devoir en cours (x, seg)."""
        seg = self.home_seg()
        d = p.duty
        if d in ("sleep", "meal"):
            return self.home_x() + ((hash(p.name) % 7) - 3) * 34, seg
        if d in ("study", "work", "help"):
            return self.desk_x() + ((hash(p.name) % 5) - 2) * 26, seg
        if d == "school":
            return self.school_x() + ((hash(p.name) % 5) - 2) * 40, seg
        return None, seg

    def do_duty(self, p):
        """Renvoie True si le devoir occupe le pet."""
        d = p.duty
        if d is None:
            return False
        tx, seg = self.duty_target(p)
        near = tx is not None and abs(p.cx() - tx) < 40 and p.seg is seg
        if not near:
            if p.state in ("idle", "walk") and p.fam_cd <= 0:
                p.fam_cd = 1.5
                sp = getattr(p, "walk_speed", lambda: WALK_SPEED)()
                p.go_to(tx, seg, sp if d != "school" else sp * 1.3)
            return True
        if d == "sleep":
            if p.state != "sleep":
                p.facing = 1 if p.cx() < self.home_x() else -1
                p.sleep(rnd(600, 1200))
                if p.energy < 30 and self.bubble_cd <= 0:
                    self.famsay(p, random.choice(KID_LINES["sleep"]), 1.5)
            return True
        if d == "meal":
            if p.state == "idle" and p.fam_cd <= 0:
                p.fam_cd = rnd(20, 40)
                p.hunger = 100.0
                p.social = min(100.0, p.social + 15)
                p.show_item, p.show_item_t = "biscuit", 1.4
                self.famsay(p, random.choice(KID_LINES["meal"]), 1.6)
                p.set_expr("happy", 2)
                p.go_idle(rnd(20, 40))
            elif p.state == "walk":
                pass
            return True
        if d == "school":
            if p.state == "idle":
                p.facing = 1 if p.cx() < self.school_x() else -1
                if p.timer < 0.5:
                    p.go_idle(rnd(15, 40))
                if self.bubble_cd <= 0 and random.random() < 0.02:
                    self.famsay(p, random.choice(KID_LINES["school"]), 1.8)
                    p.arm_up = True
                    QTimer.singleShot(1200, lambda p=p: setattr(p, "arm_up", False))
            return True
        if d == "study":
            if p.state == "idle":
                p.facing = 1 if p.cx() < self.desk_x() else -1
                if p.timer < 0.5:
                    p.go_idle(rnd(10, 25))
                if self.bubble_cd <= 0 and random.random() < 0.015:
                    self.famsay(p, random.choice(KID_LINES["homework"]), 1.8)
            return True
        if d == "work":
            if p.state == "idle":
                p.facing = 1 if p.cx() < self.desk_x() else -1
                if p.timer < 0.5:
                    p.go_idle(rnd(10, 25))
                if self.bubble_cd <= 0 and random.random() < 0.01:
                    self.famsay(p, random.choice(KID_LINES["work"]), 1.8)
            return True
        if d == "help":
            kid = self.by_name(p.helping) if p.helping else None
            if kid is None or kid.duty != "study":
                p.duty, p.helping = None, None
                return False
            if p.state == "idle":
                p.facing = 1 if kid.cx() > p.cx() else -1
                if p.timer < 0.5:
                    p.go_idle(rnd(8, 15))
                if self.bubble_cd <= 0 and random.random() < 0.02:
                    self.famsay(p, random.choice(KID_LINES["help"]), 1.6)
            return True
        return False

    # ---------- besoins ----------
    def needs_tick(self, dt):
        w = self.w
        for p in w.pets + self.alive():
            p.fam_cd = max(0.0, getattr(p, "fam_cd", 0.0) - dt)
            if p.state == "sleep":
                p.hunger = max(0.0, p.hunger - 0.002 * dt)
                continue
            gour = 1.4 if "gourmand" in p.persona else 1.0
            soc = 1.5 if "sociable" in p.persona else 0.6 if "timide" in p.persona else 1.0
            p.hunger = max(0.0, p.hunger - 0.005 * gour * dt)          # ~5 h entre deux repas
            near = any(q is not p and q.active() and dist2(p.cx(), p.feet(), q.cx(), q.feet()) < 160
                       for q in w.pets + self.alive())
            p.social = max(0.0, min(100.0, p.social + (0.25 if near else -0.04 * soc) * dt))
            if getattr(p, "is_kid", False) and p.is_minor():
                p.fun = max(0.0, p.fun - 0.01 * dt)
            if p.duty == "study" and p.state == "idle":
                helper = any(q.duty == "help" and q.helping == p.name for q in w.pets + self.adults())
                sage = 0.7 if "sage" in p.persona else 1.0
                p.study_t += dt * (2.1 if helper else 1.0) / sage
                if p.study_t >= (12.0 if self.demo else HOMEWORK_MIN[0] * 60):
                    self.finish_homework(p, helper)
            if p.duty == "work" and p.state == "idle":
                p.fun = max(0.0, p.fun - 0.01 * dt)
        for p in self.alive():
            p.moodlets = [m for m in p.moodlets if m[1] > self.hours]

    def finish_homework(self, p, helped):
        p.hw_day = self.slot.get("today")
        p.duty, p.study_t = None, 0.0
        old = grade_letter(p.grade)
        p.grade = min(4.0, p.grade + (0.5 if p.mood_score() >= 50 else 0.34))
        p.fun = min(100.0, p.fun + 15)
        p.add_moodlet(6, 4)
        self.famsay(p, random.choice(KID_LINES["homework_done"]), 2.2, force=True)
        p.set_expr("happy", 2.5)
        p.emit("sparkle", 5, y=GROUND - 60)
        for q in self.w.pets + self.adults():
            if q.duty == "help" and q.helping == p.name:
                q.duty, q.helping = None, None
                q.say("Bravo !", 1.6)
                q.emit("heart", 2, y=GROUND - 80)
                p.like(q.name, 4)
        new = grade_letter(p.grade)
        if new != old:
            self.famsay(p, KID_LINES["grade"][4 - GRADE_LETTERS.index(new)], 2.4, force=True)
            self.log("ecole", "%s est passé%s à %s en classe." % (p.name, "" if p.name[-1] != "a" else "e", new))
        elif random.random() < 0.3:
            self.log("ecole", "%s a fini ses devoirs%s." % (p.name, " avec de l'aide" if helped else " tout seul"))

    # ---------- œufs ----------
    def lay_egg(self, x, seg, parents, hatch=None):
        if self.egg is not None or self.population() >= POP_MAX:
            return False
        gen = 1 + max([getattr(par, "gen", 0) for par in parents] + [0])
        traits = Person.make_traits(self.w, parents=parents, gen=gen)
        x = self.w.terrain.clamp_x(x, seg)
        prop = Prop("egg", x, seg.yb, hue=traits["hue"]) if (self.w.visible and not self.w.paused) else None
        self.egg = dict(x=x, seg=seg, t=0.0, hatch=hatch if hatch else (8.0 if self.demo else rnd(*EGG_HATCH)),
                        traits=traits,
                        prop=prop, done=False, parents=[par.name for par in parents])
        self.last_birth = time.time()
        self.w.settings.setValue("last_birth", self.last_birth)
        return True

    def egg_tick(self, dt):
        e = self.egg
        if e is None:
            return
        e["t"] += dt
        pr = e.get("prop")
        if not e["done"]:
            if pr is not None:
                pr.crack = min(1.0, e["t"] / e["hatch"])
            if e["t"] >= e["hatch"]:
                self.hatch_egg()
        elif e["t"] >= e["hatch"] + 1.5:
            if pr is not None:
                pr.kill()
            self.egg = None

    def hatch_egg(self):
        e = self.egg
        if e is None:
            return
        pr = e.get("prop")
        if pr is not None:
            pr.opened = True
        e["done"] = True
        k = Person(self.w, e["traits"])
        k.x = e["x"] - W / 2
        k.y = e["seg"].yb - GROUND
        k.seg = e["seg"]
        k.state = "idle"
        k.timer = 2.0
        k.setVisible(self.w.visible and not self.w.paused)
        k.emit("sparkle", 8, y=GROUND - 60)
        k.hop(280)
        k.say(random.choice(KID_LINES["hello"]), 2.4)
        k.set_expr("happy", 3)
        self.people.append(k)
        parents = [self.by_name(n) for n in e["parents"]]
        for par in parents:
            if par is not None and par.active():
                par.say(random.choice(KID_LINES["welcome"]) % k.name, 2.8)
                par.set_expr("happy", 3)
                par.emit("heart", 5, y=GROUND - 80)
                k.like(par.name, 30)
                par.rel = getattr(par, "rel", {})
        self.log("naissance", "%s est né%s : %s, %s." % (k.name, "" if k.name[-1] != "a" else "e",
                                                        " et ".join(e["parents"]), "/".join(k.persona)), toast=True)
        self.save()

    def force_birth(self):
        w = self.w
        if self.egg is not None or self.population() >= POP_MAX:
            random.choice(w.pets).say("On a déjà les mains pleines !", 2)
            return
        w.cancel_duo()
        if not w.start_duo("birth", quick=True):
            a = w.pets[0]
            self.lay_egg(a.cx() + 60 * a.facing, a.seg or self.home_seg(), w.pets, hatch=12)

    def couple_eggs(self, dt):
        """Les couples mariés (hors fondateurs) ont aussi des œufs."""
        self.egg_cd -= dt
        if self.egg_cd > 0 or self.egg is not None or self.population() >= POP_MAX or self.scene is not None:
            return
        self.egg_cd = 12.0 if self.demo else 300.0
        for p in self.adults():
            if p.stage != "adulte" or not p.spouse:
                continue
            q = self.by_name(p.spouse)
            if q is None or not q.active() or getattr(q, "dead", False) or getattr(q, "stage", "") != "adulte":
                continue
            kids = [k for k in self.alive() if p.name in k.parents and q.name in k.parents]
            if len(kids) >= 2 or p.hunger < 30 or q.hunger < 30:
                continue
            if random.random() < 0.25:
                self.lay_egg((p.cx() + q.cx()) / 2, self.home_seg(), [p, q])
                p.say(random.choice(KID_LINES["birth"][:2]), 2)
                q.set_expr("happy", 3)
                q.emit("heart", 4, y=GROUND - 80)
                return

    # ---------- habitants : vieillissement, pleurs, punitions, adieux ----------
    def people_tick(self, dt):
        w = self.w
        for p in list(self.people):
            if p.dead:
                continue
            p.age += dt / 3600.0 * (DEMO_AGE if self.demo else 1.0)
            p.cry_cd = max(0.0, p.cry_cd - dt)
            p.mischief_cd = max(0.0, p.mischief_cd - dt)
            p.court_cd = max(0.0, p.court_cd - dt)
            p.ribbon_t = max(0.0, p.ribbon_t - dt)
            if p.punished_t > 0:
                p.punished_t -= dt
                if p.punished_t <= 0:
                    p.set_expr("happy", 2)
                    self.famsay(p, "Je peux sortir du coin ?", 1.8)
            if p.state == "ride":
                p.ride_t += dt
                if p.ride_t > 13:
                    p.ride_t = 0.0
                    p.dismount(True)
            if p.leaving is not None:                          # visiteur qui s'en va
                p.leaving += dt
                if p.leaving > 8:
                    p.hide()
                    self.people.remove(p)
                    self.save()
                continue
            if p.visitor:
                p.stay_h += dt / 3600.0
            if p.apply_stage():
                self.queue.append(("birthday", p))
            # adieux et départ vers la lune
            if not p.visitor and p.stage == "aîné" and self.death_mode == "lune":
                if p.age >= p.lifespan * self.scale - FAREWELL_H * self.scale and not p.farewell:
                    p.farewell = True
                    self.famsay(p, random.choice(KID_LINES["farewell"]), 3, force=True)
                    self.log("famille", "%s sent que l'heure approche et fait ses adieux." % p.name, toast=True)
                if p.age >= p.lifespan * self.scale and not any(q is p for _, q in self.queue) \
                        and not (self.scene and self.scene.get("who") is p):
                    self.queue.insert(0, ("depart", p))
            # bébés seuls
            parents = self.parents_of(p)
            if w.role is None and p.is_minor() and parents and p.state in ("idle", "walk") and p.duty is None:
                dmin = min(dist2(p.cx(), p.feet(), q.cx(), q.feet()) for q in parents)
                if dmin > 380 and p.stage == "bébé":
                    p.lonely_t += dt
                else:
                    p.lonely_t = max(0.0, p.lonely_t - dt * 2)
                if p.lonely_t > 4 and p.cry_t <= 0 and p.cry_cd <= 0:
                    p.cry_t, p.cry_cd = 4.0, 7.0
                    p.say(random.choice(KID_LINES["cry"]), 2.2)
                if p.cry_t > 0 and random.random() < dt * 4:
                    p.emit("tear", 1, x=W / 2 + rnd(-10, 10), y=GROUND - 40 * p.size - 8)
            else:
                p.lonely_t = 0.0

    # ---------- cérémonies ----------
    def scene_tick(self, dt):
        w = self.w
        if self.scene is None:
            if self.queue and self.scene_cd <= 0 and w.role is None and not w.fanmeet.active:
                if w.duo is not None:
                    if self.queue[0][0] != "depart":              # les adieux n'attendent pas
                        return
                    w.cancel_duo()
                kind, who = self.queue.pop(0)
                if isinstance(who, Person) and (who.dead or who.leaving is not None):
                    return
                self.start_scene(kind, who)
            return
        sc = self.scene
        sc["t"] += dt
        fn = getattr(self, "scene_" + sc["kind"], None)
        if fn is None:
            self.end_scene()
        else:
            fn(sc, dt)

    def cast(self):
        return [p for p in self.w.pets + self.alive() if p.active() and p.state not in ("drag", "ghost", "gone")]

    def start_scene(self, kind, who):
        w = self.w
        w.cancel_duo()
        seg = self.home_seg()
        center = self.home_x() + 260
        sc = dict(kind=kind, who=who, t=0.0, step=0, seg=seg, cx=center, props=[])
        self.scene = sc
        cast = self.cast()
        for p in cast:
            p.busy = True
            p.duty = None
            if p.state == "sleep":
                p.wake("Oh ?")
            if p.state == "ride":
                p.dismount(True)
            p.camo = False
        self.gather(sc, cast)

    def gather(self, sc, cast, spacing=64):
        who = sc.get("who")
        i = 0
        for p in cast:
            if p is who or (isinstance(who, tuple) and p in who):
                continue
            side = -1 if i % 2 == 0 else 1
            k = i // 2 + 1
            p.go_to(sc["cx"] + side * (70 + k * spacing), sc["seg"], 110)
            i += 1
        if isinstance(who, tuple):
            who[0].go_to(sc["cx"] - 44, sc["seg"], 90)
            who[1].go_to(sc["cx"] + 44, sc["seg"], 90)
        elif who is not None:
            who.go_to(sc["cx"], sc["seg"], 90)

    def gathered(self, sc):
        cast = self.cast()
        return sc["t"] > 22 or all(p.state != "walk" for p in cast)

    def end_scene(self):
        sc, self.scene = self.scene, None
        if sc is None:
            return
        for did in sc.get("props", []):
            self.drop_dyn(did)
        for p in self.cast():
            p.busy = self.w.role is not None
            p.arm_up = p.hugging = False
            if p.state == "idle":
                p.timer = rnd(1, 3)
        self.scene_cd = 6.0 if self.demo else 120.0
        self.assign_duties(force=True)

    def nxt(self, sc, step):
        sc.update(step=step, t=0.0)

    def scene_birthday(self, sc, dt):
        p, t, s = sc["who"], sc["t"], sc["step"]
        if s == 0:
            if self.gathered(sc):
                sc["props"].append(self.add_dyn("gateau", sc["cx"] + 60, sc["seg"].yb))
                for q in self.cast():
                    q.face(p) if q is not p else None
                    if q is not p and random.random() < 0.5:
                        q.say(random.choice(KID_LINES["birthday"]), 2)
                    q.set_expr("happy", 3)
                self.nxt(sc, 1)
        elif s == 1 and t > 2.5:
            p.say("Souffle !", 1.4)
            p.set_expr("surprised", 0.8)
            self.nxt(sc, 2)
        elif s == 2 and t > 1.5:
            for did in sc["props"]:
                pr = self.dyn.get(did)
                if pr is not None:
                    pr.opened = True
            p.emit("sparkle", 10, y=GROUND - 70)
            p.squash = 1.3
            p.hop(340)
            p.say("J'ai grandi !" if p.stage != "aîné" else "Je suis un aîné, maintenant.", 2.4)
            for q in self.cast():
                q.emit("sparkle" if q is p else "heart", 3, y=GROUND - 80)
                q.hop(240)
                if isinstance(q, Person):
                    q.add_moodlet(4, 4)
            p.fun = min(100.0, p.fun + 30)
            self.log("anniversaire", "%s est maintenant %s (%d h)." % (p.name, p.stage, p.age), toast=True)
            self.nxt(sc, 3)
        elif s == 3 and t > 4:
            self.end_scene()

    def scene_wedding(self, sc, dt):
        a, b = sc["who"]
        t, s = sc["t"], sc["step"]
        if s == 0:
            if self.gathered(sc):
                sc["props"].append(self.add_dyn("arche", sc["cx"], sc["seg"].yb))
                a.face(b)
                b.face(a)
                for q in self.cast():
                    if q not in (a, b):
                        q.face(a)
                        q.set_expr("happy", 6)
                self.nxt(sc, 1)
        elif s == 1 and t > 1.5:
            a.say(random.choice(KID_LINES["vows"]), 2.6)
            self.nxt(sc, 2)
        elif s == 2 and t > 2.8:
            b.say(random.choice(KID_LINES["vows"]), 2.6)
            self.nxt(sc, 3)
        elif s == 3 and t > 2.8:
            for q in (a, b):
                q.show_item, q.show_item_t = "anneau", 1.6
                q.hugging = True
                q.emit("heart", 6, x=W / 2 + 30 * q.facing, y=GROUND - 70)
            self.nxt(sc, 4)
        elif s == 4 and t > 2.0:
            for did in sc["props"]:
                pr = self.dyn.get(did)
                if pr is not None:
                    pr.opened = True
            for q in self.cast():
                if q not in (a, b):
                    q.say(random.choice(KID_LINES["wedding"]), 2)
                    q.hop(300)
                    q.emit("sparkle", 4, y=GROUND - 90)
            a.hugging = b.hugging = False
            a.spouse, b.spouse = b.name, a.name
            a.engaged = b.engaged = False
            for q in (a, b):
                if isinstance(q, Person):
                    q.visitor = False
                    q.add_moodlet(10, 24)
                    q.like(q.spouse, 40)
            if isinstance(b, Person) and isinstance(a, Person):
                if a.gen == 0 and b.gen == 0:
                    a.gen = b.gen = 1
                elif a.gen == 0:
                    a.gen = b.gen
                elif b.gen == 0:
                    b.gen = a.gen
            sc["props"].append(self.add_dyn("gateau", sc["cx"] + 90, sc["seg"].yb))
            self.log("mariage", "%s et %s se sont mariés sous l'arche fleurie." % (a.name, b.name), toast=True)
            self.nxt(sc, 5)
        elif s == 5:
            beat = int(t * 2.2)
            if beat != sc.get("beat"):
                sc["beat"] = beat
                for i, q in enumerate(self.cast()):
                    if (i + beat) % 2 == 0:
                        q.hop(260)
                    if random.random() < 0.4:
                        q.emit("note", 1, y=GROUND - 85)
            if t > 9:
                self.save()
                self.end_scene()

    def scene_depart(self, sc, dt):
        p, t, s = sc["who"], sc["t"], sc["step"]
        if s == 0:
            if self.gathered(sc):
                for q in self.cast():
                    if q is not p:
                        q.face(p)
                p.say(random.choice(KID_LINES["farewell"]), 3, )
                self.nxt(sc, 1)
        elif s == 1 and t > 3.2:
            for q in self.cast():
                if q is not p:
                    q.say(random.choice(KID_LINES["mourn"]), 2.6)
                    q.set_expr("pout", 5)
                    q.emit("tear", 3, y=GROUND - 45)
            p.say(random.choice(KID_LINES["depart"]), 3)
            p.set_expr("happy", 4)
            self.nxt(sc, 2)
        elif s == 2 and t > 3.0:
            p.die(line="☾")
            p.ghost_t = 7.0
            p.dead = True
            p.emit("sparkle", 12, y=GROUND - 60)
            self.memorial.append(dict(name=p.name, gen=p.gen, persona=p.persona, born=p.traits.get("born", ""),
                                      died=datetime.date.today().isoformat(), age=round(p.age, 1),
                                      hue=p.traits.get("hue", 300), parents=p.parents, spouse=p.spouse))
            self.graves.append(dict(name=p.name, flowers=2))
            self.graves = self.graves[-6:]
            for q in self.alive() + self.w.pets:
                if q is p:
                    continue
                rel = (p.name in getattr(q, "parents", [])) or q.name in p.parents or q.spouse == p.name \
                    if isinstance(q, Person) else True
                if rel:
                    q.ribbon_t = 7200.0 if isinstance(q, Person) else 0.0
                    if isinstance(q, Person):
                        q.add_moodlet(-12, 6)
                if isinstance(q, Person) and q.spouse == p.name:
                    q.spouse = None
            self.log("depart", "%s est parti%s vers la lune, entouré%s des siens, à %d h." % (
                p.name, "" if p.name[-1] != "a" else "e", "" if p.name[-1] != "a" else "e", p.age), toast=True)
            self.nxt(sc, 3)
        elif s == 3 and t > 8:
            if p in self.people:
                self.people.remove(p)
            self.build_decor()
            self.save()
            self.end_scene()

    def scene_festival(self, sc, dt):
        t, s = sc["t"], sc["step"]
        if s == 0:
            if self.gathered(sc):
                sc["props"].append(self.add_dyn("gateau", sc["cx"], sc["seg"].yb))
                for q in self.cast():
                    q.say(random.choice(KID_LINES["festival"]), 2)
                    q.set_expr("happy", 8)
                self.nxt(sc, 1)
        elif s == 1:
            beat = int(t * 2.2)
            if beat != sc.get("beat"):
                sc["beat"] = beat
                for i, q in enumerate(self.cast()):
                    if (i + beat) % 2 == 0:
                        q.hop(260)
                    if random.random() < 0.5:
                        q.emit("note" if beat % 3 else "sparkle", 1, y=GROUND - 85)
            if t > 20:
                for q in self.cast():
                    q.fun = min(100.0, q.fun + 25)
                    q.social = min(100.0, q.social + 25)
                self.log("fete", "Tout le village a fait la fête%s." % sc.get("label", ""))
                self.end_scene()

    def force_festival(self, label=""):
        if self.scene is None:
            self.queue.append(("festival", None))
            self.scene_cd = 0.0

    # ---------- vie sociale : bêtises, amours, visiteurs, fêtes ----------
    def social_tick(self, dt):
        w = self.w
        if w.role is not None or self.scene is not None or w.fanmeet.active:
            return
        # fêtes du calendrier (une fois par jour de fête, le soir)
        today = datetime.date.today()
        key = today.isoformat()
        c = self.slot
        if self.festival_done != key and c.get("evening") and (
                (today.month == 12 and today.day >= 20) or (today.month == 10 and today.day == 31)
                or (today.weekday() == 5 and today.day <= 7)):
            self.festival_done = key
            self.w.settings.setValue("festival_done", key)
            self.queue.append(("festival", None))
        # bêtises
        for p in self.minors():
            if p.stage == "bébé" or p.punished_t > 0 or p.state not in ("idle", "walk") or p.mischief_cd > 0:
                continue
            base = 0.0006 * (8 if self.demo else 1)
            base *= 4 if "espiègle" in p.persona else 0.3 if "sage" in p.persona else 1
            base *= 1.5 if p.fun < 40 else 1
            base *= 0.5 if p.obedience > 70 else 1
            if random.random() < base * dt * 60:
                self.do_mischief(p)
        # amours
        singles = [p for p in self.adults() if p.stage == "adulte" and not p.spouse and p.leaving is None
                   and not p.engaged]
        for p in singles:
            if p.court_cd > 0 or p.state not in ("idle", "walk") or p.duty is not None:
                continue
            cands = [q for q in singles if q is not p and not p.related(q)
                     and dist2(p.cx(), p.feet(), q.cx(), q.feet()) < 900 and q.state in ("idle", "walk")]
            if not cands:
                continue
            q = max(cands, key=lambda q: p.romance.get(q.name, 0))
            p.court_cd = self.cool(45, 90, 4, 7)
            self.court(p, q)
        # visiteurs du village
        self.visitor_cd -= dt
        if self.visitor_cd <= 0:
            self.visitor_cd = self.cool(1500, 3000, 20, 30)
            visitors = [p for p in self.alive() if p.visitor]
            if singles and not visitors and self.population() < POP_MAX:
                self.arrive_visitor()
        for p in [p for p in self.alive() if p.visitor and p.leaving is None]:
            if p.stay_h > 2.5 and not p.spouse and p.state in ("idle", "walk") and self.scene is None:
                p.leaving = 0.0
                p.say(random.choice(["Je repasserai !", "Merci pour l'accueil.", "À la prochaine !"]), 2.6)
                p.go_to(self.home_seg().x1 - 60, self.home_seg(), p.run_speed())
                self.log("visite", "%s est reparti%s au village." % (p.name, "" if p.name[-1] != "a" else "e"))
        self.couple_eggs(dt)
        # chamailleries entre frères et sœurs
        kids = [p for p in self.minors() if p.stage != "bébé" and p.state == "idle" and p.duty is None]
        if len(kids) >= 2 and random.random() < dt * 0.004:
            a, b = random.sample(kids, 2)
            if dist2(a.cx(), a.feet(), b.cx(), b.feet()) < 140 and a.fun < 60:
                a.say(random.choice(KID_LINES["sibling"]), 1.6)
                b.say(random.choice(KID_LINES["sibling"]), 1.6)
                b.launch((1 if b.cx() > a.cx() else -1) * 160, -260)
                a.set_expr("pout", 2)
                b.set_expr("pout", 2)
                a.like(b.name, -3)
                b.like(a.name, -3)
                self.scold_near(a, both=b)

    def do_mischief(self, p):
        w = self.w
        kinds = ["gribouillis", "chipe", "chahut", "boule"]
        if p.duty == "school" and p.stage == "ado" and "espiègle" in p.persona:
            kinds.append("seche")
        kind = random.choice(kinds)
        p.mischief_cd = self.cool(1800, 4800, 20, 40)
        others = [q for q in w.pets + self.alive() if q is not p and q.active()]
        done = None
        if kind == "gribouillis":
            self.add_dyn("gribouillis", p.cx() + p.facing * 40, p.feet(), hue=rnd(0, 999))
            p.attack_t = 0.8
            done = "a gribouillé sur le bureau"
        elif kind == "chipe":
            victims = [q for q in others if q.item and dist2(p.cx(), p.feet(), q.cx(), q.feet()) < 300]
            if victims:
                v = random.choice(victims)
                p.item, p.ammo, v.item, v.ammo = v.item, v.ammo, None, 0
                v.say("Hé ! Mon %s !" % ITEMS[p.item]["label"].lower(), 1.8)
                v.set_expr("surprised", 1.5)
                done = "a chipé le %s de %s" % (ITEMS[p.item]["label"].lower(), v.name)
        elif kind == "chahut":
            victims = [q for q in others if q.state == "sleep" and dist2(p.cx(), p.feet(), q.cx(), q.feet()) < 400]
            if victims:
                v = random.choice(victims)
                p.go_to(v.cx() - 40, v.seg, p.run_speed())
                v.wake("Hein ?! Quoi ?!")
                v.set_expr("pout", 2)
                done = "a réveillé %s en sautant à côté" % v.name
        elif kind == "boule":
            victims = [q for q in others if q.state in ("idle", "walk") and dist2(p.cx(), p.feet(), q.cx(), q.feet()) < 500]
            if victims:
                v = random.choice(victims)
                p.facing = 1 if v.cx() > p.cx() else -1
                w.shoot(p, v, arc=True, T=0.8, dmg=0)
                done = "a lancé une boule de neige sur %s" % v.name
        elif kind == "seche":
            p.skip_day = self.slot.get("today")
            p.duty = None
            p.go_to(self.w.terrain.random_x(p.seg), p.seg, p.run_speed())
            done = "a séché l'école"
        if done is None:
            return
        p.set_expr("wink", 2)
        self.famsay(p, random.choice(KID_LINES["mischief"]), 1.8, force=True)
        p.fun = min(100.0, p.fun + 15)
        caught = self.scold_near(p)
        self.log("betise", "%s %s%s." % (p.name, done, " et s'est fait attraper" if caught else " sans se faire voir"))

    def scold_near(self, kid, both=None):
        """Un parent à proximité gronde (60 %). Renvoie True si l'enfant est puni."""
        parents = [q for q in self.parents_of(kid) if q.state in ("idle", "walk")
                   and dist2(kid.cx(), kid.feet(), q.cx(), q.feet()) < 450]
        if not parents or random.random() > 0.6:
            return False
        par = random.choice(parents)
        par.face(kid)
        par.say(random.choice(KID_LINES["scold"]), 2.2)
        par.set_expr("pout", 2.5)
        for k in (kid, both):
            if k is None:
                continue
            k.punished_t = self.cool(40, 60, 10, 15)
            k.obedience = min(100.0, k.obedience + 10)
            k.like(par.name, -3)
            k.set_expr("pout", 3)
            k.say(random.choice(KID_LINES["caught"]), 1.8)
            k.cancel = True
            corner = k.seg.x0 + 70 if kid.cx() < (k.seg.x0 + k.seg.x1) / 2 else k.seg.x1 - 70
            k.go_to(corner, k.seg, k.walk_speed())
        return True

    def court(self, p, q):
        """Un pas de plus vers le mariage : compliment, fleur, danse ou balade."""
        w = self.w
        d = dist2(p.cx(), p.feet(), q.cx(), q.feet())
        if d > 120:
            p.go_to(q.cx() - (1 if q.cx() > p.cx() else -1) * 60, q.seg, p.walk_speed())
            return
        p.face(q)
        q.face(p)
        act = random.choice(["compliment", "fleur", "danse", "balade"])
        gain = 8
        if act == "fleur":
            p.show_item, p.show_item_t = "fleur", 1.6
            gain = 10
        elif act == "danse":
            p.hop(280)
            q.hop(280)
            p.emit("note", 2, y=GROUND - 85)
        elif act == "balade":
            x = w.terrain.random_x(p.seg)
            p.go_to(x - 40, p.seg, p.walk_speed())
            q.go_to(x + 40, p.seg, q.walk_speed())
        p.say(random.choice(KID_LINES["court"]), 2)
        q.set_expr("happy", 2.5)
        q.emit("heart", 2, y=GROUND - 80)
        p.romance[q.name] = min(100.0, p.romance.get(q.name, 0) + gain)
        q.romance[p.name] = min(100.0, q.romance.get(p.name, 0) + gain * rnd(0.6, 1.1))
        p.like(q.name, 3)
        q.like(p.name, 3)
        p.social = min(100.0, p.social + 15)
        q.social = min(100.0, q.social + 15)
        if p.romance[q.name] >= 60 and q.romance.get(p.name, 0) >= 45 and p.opinion(q.name) >= 30:
            self.propose(p, q)

    def propose(self, p, q):
        p.show_item, p.show_item_t = "anneau", 2.0
        p.say(random.choice(KID_LINES["propose"]), 2.6)
        p.set_expr("surprised", 2)
        if self.demo or (q.mood_score() >= 45 and random.random() < 0.85):
            q.say(random.choice(KID_LINES["accept"]), 2.4)
            q.set_expr("happy", 4)
            for r in (p, q):
                r.emit("heart", 6, y=GROUND - 80)
                r.court_cd = 999999
                r.engaged = True
            self.queue.append(("wedding", (p, q)))
            self.log("mariage", "%s a demandé %s en mariage : oui !" % (p.name, q.name), toast=True)
        else:
            q.say(random.choice(KID_LINES["refuse"]), 2.2)
            q.set_expr("pout", 2)
            p.romance[q.name] = max(0.0, p.romance[q.name] - 15)
            p.court_cd = self.cool(600, 600, 20, 20)
            self.log("famille", "%s a demandé %s en mariage... pas encore." % (p.name, q.name))

    def arrive_visitor(self):
        w = self.w
        traits = Person.make_traits(w, village=True, gen=0)
        v = Person(w, traits)
        v.age = 14.5 * self.scale + rnd(0, 8)                   # jeune adulte
        v.apply_stage()
        seg = self.home_seg()
        v.x = seg.x1 - 70 - W / 2
        v.y = seg.yb - GROUND
        v.seg = seg
        v.state = "idle"
        v.timer = 1.0
        v.setVisible(w.visible and not w.paused)
        v.say(random.choice(KID_LINES["visitor"]), 3)
        v.go_to(self.home_x() + 300, seg, v.walk_speed())
        self.people.append(v)
        self.log("visite", "%s, %s, arrive du village avec sa valise." % (v.name, "/".join(v.persona)), toast=True)

    # ---------- décisions des habitants ----------
    def decide_person(self, p):
        w = self.w
        if w.role is not None:                                  # chasse : on se fait tout petit
            p.camo = w.role == "prey"
            p.go_idle(rnd(2, 4))
            return
        p.camo = False
        if p.dead or p.leaving is not None or self.scene is not None:
            p.go_idle(1.5)
            return
        if p.punished_t > 0:
            if self.bubble_cd <= 0 and random.random() < 0.3:
                self.famsay(p, random.choice(KID_LINES["corner"]), 1.6)
            p.go_idle(rnd(2, 4))
            return
        if self.do_duty(p):
            return
        parents = self.parents_of(p)
        if p.energy < 20 and random.random() < 0.7:
            self.famsay(p, random.choice(KID_LINES["sleep"]), 1.5)
            p.sleep(rnd(60, 180))
            return
        if p.hunger < 30 and p.fam_cd <= 0:
            p.fam_cd = 60.0
            if abs(p.cx() - self.home_x()) > 60:
                p.go_to(self.home_x() + rnd(-40, 40), self.home_seg(), p.run_speed())
                self.famsay(p, random.choice(KID_LINES["hungry"]), 1.5)
            else:
                p.hunger = min(100.0, p.hunger + 45)
                p.show_item, p.show_item_t = "biscuit", 1.4
                p.say("Miam.", 1.2)
                p.go_idle(3)
            return
        if p.farewell and random.random() < 0.5:
            self.famsay(p, random.choice(KID_LINES["farewell"]), 2.4)
            p.go_idle(rnd(3, 6))
            return
        if p.is_minor():
            return self.decide_minor(p, parents)
        return self.decide_adult(p)

    def decide_minor(self, p, parents):
        T = self.w.terrain
        # aider ? non. suivre les parents (surtout bébé), jouer, siestes, ados qui râlent
        if not parents:
            p.walk_to(T.random_x(p.seg), p.walk_speed())
            return
        if random.random() < 0.15:
            p.attach += 1
        par = parents[p.attach % len(parents)]
        d = dist2(p.cx(), p.feet(), par.cx(), par.feet())
        if par.state == "sleep" and d < 220 and random.random() < 0.4 and p.stage != "ado":
            p.sleep(rnd(15, 30))
            return
        follow = 140 if p.stage == "bébé" else 320 if p.stage == "enfant" else 700
        if d > follow:
            p.go_to(par.cx() - par.facing * rnd(50, 90), par.seg, p.run_speed() if d > 400 else p.walk_speed())
            return
        r = random.random()
        sibs = [o for o in self.alive() if o is not p and o.is_minor() and o.stage != "bébé"]
        if r < 0.22:
            p.hop(240 if p.stage == "bébé" else 300)
            if random.random() < 0.35:
                self.famsay(p, random.choice(KID_LINES["play"]), 1.4)
            p.set_expr("happy", 1.5)
            p.fun = min(100.0, p.fun + 3)
            p.go_idle(1.5)
        elif r < 0.42 and sibs and p.stage != "bébé":
            o = random.choice(sibs)
            p.go_to(o.cx() + rnd(-60, 60), o.seg, p.run_speed())
            p.set_expr("happy", 2)
            p.fun = min(100.0, p.fun + 4)
            p.social = min(100.0, p.social + 5)
        elif r < 0.6:
            p.walk_to(p.cx() + rnd(-180, 180), p.walk_speed())
        elif r < 0.7 and p.stage == "ado" and self.bubble_cd <= 0:
            self.famsay(p, random.choice(KID_LINES["teen"]), 2.2)
            p.set_expr("pout", 2.5)
            p.go_idle(3)
        elif r < 0.78 and self.bubble_cd <= 0:
            self.famsay(p, random.choice(KID_LINES["hello"] if p.stage == "bébé" else KID_LINES["play"]), 2)
            p.go_idle(2.5)
        else:
            p.go_idle(rnd(2, 4))

    def decide_adult(self, p):
        w, T = self.w, self.w.terrain
        if p.stage == "aîné" and self.story_cd <= 0 and random.random() < 0.25:
            kids = [k for k in self.minors() if dist2(p.cx(), p.feet(), k.cx(), k.feet()) < 350]
            if kids:
                self.story_cd = 30.0 if self.demo else 240.0
                p.say(random.choice(KID_LINES["story"]), 3)
                p.stories += 1
                for k in kids:
                    k.set_expr("happy", 3)
                    k.fun = min(100.0, k.fun + 10)
                    if random.random() < 0.5:
                        k.say("Encore !", 1.5)
                p.go_idle(5)
                return
        if p.stage == "aîné" and random.random() < 0.2 and self.bubble_cd <= 0:
            self.famsay(p, random.choice(KID_LINES["elder"]), 2)
            p.go_idle(4)
            return
        if p.spouse and random.random() < 0.25:
            q = self.by_name(p.spouse)
            if q is not None and q.active():
                if dist2(p.cx(), p.feet(), q.cx(), q.feet()) > 200:
                    p.go_to(q.cx() - (1 if q.cx() > p.cx() else -1) * 50, q.seg, p.walk_speed())
                else:
                    p.face(q)
                    p.emit("heart", 1, y=GROUND - 80)
                    p.go_idle(3)
                return
        kids = self.children_of(p)
        if kids and self.parent_hook(p):
            return
        if p.social < 35 and random.random() < 0.6:
            others = [q for q in w.pets + self.alive() if q is not p and q.active() and q.state in ("idle", "walk")]
            if others:
                q = random.choice(others)
                if dist2(p.cx(), p.feet(), q.cx(), q.feet()) > 150:
                    p.go_to(q.cx() + rnd(-70, 70), q.seg, p.walk_speed())
                else:
                    p.face(q)
                    self.famsay(p, random.choice(DUO_CHATS)[0], 2)
                    p.social = min(100.0, p.social + 20)
                    q.social = min(100.0, q.social + 10)
                    p.like(q.name, 2)
                    p.go_idle(3)
                return
        r = random.random()
        if r < 0.45:
            near_home = self.home_x() + rnd(-350, 350) if p.visitor else T.random_x(p.seg)
            p.walk_to(near_home, p.walk_speed())
        elif r < 0.55 and "curieux" in p.persona and len(T.segs) > 1:
            seg = T.random_seg(exclude=p.seg)
            p.go_to(T.random_x(seg), seg, p.walk_speed())
        elif r < 0.65 and w.chest_list() and w.seek_chest(p, 0.0, radius=700):
            return
        elif r < 0.75 and "sportif" in p.persona:
            p.hop(330)
            p.go_idle(1.5)
        elif r < 0.82 and self.bubble_cd <= 0:
            self.famsay(p, random.choice(SOLO_LINES["Hybris"] + SOLO_LINES["Iblis"]), 2.2)
            p.go_idle(3)
        else:
            p.go_idle(rnd(2, 5))

    def parent_hook(self, p):
        """Un parent (fondateur ou habitant) s'occupe des petits. Renvoie True s'il est occupé."""
        w = self.w
        mine = [k for k in self.alive() if p.name in k.parents] or (self.minors() if p in w.pets else [])
        if not mine:
            return False
        kid = next((k for k in mine if (k.cry_t > 0 or k.lonely_t > 3) and k.leaving is None), None)
        if kid is not None:
            d = dist2(p.cx(), p.feet(), kid.cx(), kid.feet())
            if d > 100:
                p.go_to(kid.cx() - (1 if kid.cx() > p.cx() else -1) * 40, kid.seg, 120)
                if random.random() < 0.4:
                    p.say(random.choice(KID_LINES["parent_fetch"]), 1.6)
            else:
                kid.cry_t, kid.lonely_t = 0.0, 0.0
                kid.set_expr("happy", 2)
                kid.emit("heart", 3, y=GROUND - 60)
                p.emit("heart", 2, y=GROUND - 80)
                p.face(kid)
                kid.like(p.name, 3)
                if random.random() < 0.5 and kid.mount(p):
                    kid.ride_t = 0.0
                    p.say("Allez, hop !", 1.4)
                p.go_idle(2)
            return True
        studying = [k for k in mine if k.duty == "study" and k.state == "idle"
                    and not any(q.duty == "help" and q.helping == k.name for q in w.pets + self.adults())]
        if studying and p.duty is None and random.random() < 0.5:
            k = random.choice(studying)
            p.duty, p.helping = "help", k.name
            self.famsay(p, random.choice(KID_LINES["help"]), 1.8, force=True)
            return True
        if self.egg is not None and not self.egg["done"] and p.name in self.egg["parents"] and random.random() < 0.3:
            e = self.egg
            if abs(p.cx() - e["x"]) > 90:
                p.go_to(e["x"] + random.choice((-70, 70)), e["seg"], 90)
            else:
                p.facing = 1 if e["x"] > p.cx() else -1
                p.say(random.choice(["Ça bouge !", "Chut, il dort.", "Bientôt..."]), 1.8)
                p.set_expr("happy", 2)
                p.go_idle(3)
            return True
        near = [k for k in mine if k.leaving is None and k.state in ("idle", "walk") and k.punished_t <= 0
                and k.duty is None and dist2(p.cx(), p.feet(), k.cx(), k.feet()) < 400]
        if near and random.random() < 0.12:
            kid = random.choice(near)
            d = dist2(p.cx(), p.feet(), kid.cx(), kid.feet())
            if d > 80:
                p.go_to(kid.cx() - (1 if kid.cx() > p.cx() else -1) * 45, kid.seg, 90)
            else:
                p.face(kid)
                p.attack_t = 0.6
                p.say(random.choice(KID_LINES["parent_play"]), 1.8)
                kid.set_expr("happy", 2.5)
                kid.say("Hihihi !", 1.5)
                kid.hop(220)
                kid.emit("heart", 3, y=GROUND - 60)
                kid.like(p.name, 2)
                p.go_idle(2.5)
            return True
        return False

    def founder_hook(self, p):
        """Les fondateurs vivent aussi la journée : dodo, travail, repas, enfants, adieux."""
        if not self.active or self.w.role is not None or self.scene is not None:
            return False
        if self.do_duty(p):
            return True
        if p.hunger < 30 and p.fam_cd <= 0:                     # petit creux : un biscuit à la maison
            p.fam_cd = 60.0
            if abs(p.cx() - self.home_x()) > 60:
                p.go_to(self.home_x() + rnd(-40, 40), self.home_seg(), 90)
                self.famsay(p, random.choice(KID_LINES["hungry"]), 1.5)
            else:
                p.hunger = min(100.0, p.hunger + 45)
                p.show_item, p.show_item_t = "biscuit", 1.4
                p.say("Miam.", 1.2)
                p.go_idle(3)
            return True
        elders = [q for q in self.alive() if q.farewell]
        if elders and random.random() < 0.3:
            q = elders[0]
            if dist2(p.cx(), p.feet(), q.cx(), q.feet()) > 90:
                p.go_to(q.cx() - (1 if q.cx() > p.cx() else -1) * 40, q.seg, 100)
            else:
                p.face(q)
                p.hugging = True
                QTimer.singleShot(2500, lambda p=p: setattr(p, "hugging", False))
                p.say(random.choice(KID_LINES["mourn"][:2]), 2)
                p.emit("heart", 2, y=GROUND - 80)
                p.go_idle(3)
            return True
        if self.graves and random.random() < 0.03 and self.decor_on:
            i = len(self.graves[-6:]) - 1
            gx = self.cemetery_x(i)
            if abs(p.cx() - gx) > 60:
                p.go_to(gx + 40, self.home_seg(), 80)
            else:
                p.facing = -1
                p.say(random.choice(KID_LINES["mourn"]), 2.2)
                p.set_expr("pout", 2.5)
                pr = self.decor.get("tombe%d" % i)
                if pr is not None:
                    pr.flowers = min(4, pr.flowers + 1)
                p.go_idle(4)
            return True
        return self.parent_hook(p) if (self.people or self.egg) else False

    def founders_can_lay(self):
        return (self.egg is None and self.population() < POP_MAX and self.scene is None
                and time.time() - self.last_birth > BIRTH_COOLDOWN)

    # ---------- livre de famille ----------
    def write_book(self):
        w = self.w
        path = os.path.join(tempfile.gettempdir(), "h13ris_livre_de_famille.html")
        def avatar(hue, size=28):
            return ('<span class="av" style="width:%dpx;height:%dpx;background:hsl(%d,55%%,62%%)"></span>'
                    % (size, size, int(hue)))
        rows = []
        for p in w.pets:
            h = SKINS[p.name]["body"][0]
            rows.append("<div class='card'>%s<b>%s</b> — fondateur immortel · %s</div>"
                        % (avatar(h), p.name, "/".join(p.persona) or "—"))
        for p in sorted(self.alive(), key=lambda q: (q.gen, q.age)):
            extra = []
            if p.is_minor():
                extra.append("note %s" % grade_letter(p.grade))
            if p.spouse:
                extra.append("marié%s à %s" % ("e" if p.name[-1] == "a" else "", p.spouse))
            if p.parents:
                extra.append("enfant de %s" % " et ".join(p.parents))
            if p.visitor:
                extra.append("visiteur du village")
            rows.append("<div class='card'>%s<b>%s</b> — %s, %.1f h, génération %d · %s%s</div>"
                        % (avatar(p.traits.get("hue", 300)), p.name, p.stage, p.age, p.gen,
                           "/".join(p.persona), (" · " + ", ".join(extra)) if extra else ""))
        mem = "".join("<div class='card dim'>%s<b>%s</b> — parti%s vers la lune le %s à %s h (génération %s%s)</div>"
                      % (avatar(m.get("hue", 300)), m["name"], "e" if m["name"][-1] == "a" else "",
                         m.get("died", "?"), m.get("age", "?"), m.get("gen", "?"),
                         (", enfant de " + " et ".join(m["parents"])) if m.get("parents") else "")
                      for m in reversed(self.memorial)) or "<p class='dim'>Personne n'est encore parti.</p>"
        evs = "".join("<li><span class='k'>%s</span> <span class='t'>%s</span> %s</li>"
                      % (BOOK_KINDS.get(e["k"], "•"), e["t"], e["s"]) for e in reversed(self.events[-200:])) \
            or "<li class='dim'>Rien encore. Laissez-les vivre.</li>"
        html = """<!doctype html><html lang="fr"><head><meta charset="utf-8"><title>Livre de famille — H13ris</title>
<style>
body{font-family:Segoe UI,system-ui,sans-serif;background:#1d2030;color:#e9e9f2;margin:0;padding:28px;max-width:900px;margin:auto}
h1{font-weight:700;margin:0 0 4px}h2{margin-top:32px;border-bottom:1px solid #3a3f55;padding-bottom:6px}
.sub{color:#9aa0b8;margin-bottom:20px}.card{display:flex;align-items:center;gap:12px;background:#262a3c;border-radius:12px;padding:10px 14px;margin:6px 0}
.av{display:inline-block;border-radius:50%%;flex:none;box-shadow:inset -3px -3px 0 rgba(0,0,0,.15)}
.dim{opacity:.6}ul{list-style:none;padding:0}li{padding:6px 0;border-bottom:1px dashed #33384d}.k{margin-right:6px}.t{color:#9aa0b8;font-size:.85em;margin-right:8px}
</style></head><body>
<h1>📖 Livre de famille d'Hybris &amp; Iblis</h1>
<div class="sub">%s · %d habitant(s) · %.1f h de vie commune · %d parti(s) vers la lune</div>
<h2>Habitants</h2>%s
<h2>Mémorial</h2>%s
<h2>Chronique</h2><ul>%s</ul>
</body></html>""" % (datetime.datetime.now().strftime("%d/%m/%Y %H:%M"), self.population(), self.hours,
                     len(self.memorial), "".join(rows), mem, evs)
        try:
            with open(path, "w", encoding="utf-8") as f:
                f.write(html)
            webbrowser.open("file:///" + path.replace("\\", "/"))
        except Exception:
            pass
        return path

    # ---------- menu ----------
    def toggle_demo(self, on):
        if on:
            self.start_demo()
            if not self.demo:
                random.choice(self.w.pets).say("La famille vit dans la première instance !" if not self.active
                                               else "Pas maintenant !", 2.4)
                self.sync_demo_act()
        else:
            self.stop_demo()

    def sync_demo_act(self):
        act = getattr(self.w, "demo_act", None)
        if act is not None:
            act.blockSignals(True)
            act.setChecked(self.demo)
            act.blockSignals(False)

    def fill_menu(self, fm):
        w = self.w
        fm.clear()

        def add(text, fn, enabled=True, tip=None):
            act = fm.addAction(text)
            act.triggered.connect(fn)
            act.setEnabled(enabled)
            if tip:
                act.setToolTip(tip)
            return act

        ok = self.active and w.role is None
        add("📖 Livre de famille", self.write_book, self.active,
            "Ouvre la chronique, l'arbre et le mémorial dans le navigateur.")
        add("🥚 Avoir un bébé maintenant", self.force_birth,
            ok and self.egg is None and self.population() < POP_MAX, "Hybris et Iblis pondent un œuf tout de suite.")
        add("🎒 Inviter un visiteur du village", self.arrive_visitor, ok and self.population() < POP_MAX,
            "Un jeune adulte arrive avec sa valise, prêt à se marier ici.")
        add("🎉 Organiser une fête", lambda: self.force_festival(" (à ta demande)"), ok and self.scene is None)
        add("📸 Photo de famille", lambda: w.force_duo("photo"), ok)
        fm.addSeparator()
        if not self.active:
            fm.addAction("Le village vit dans la première instance lancée.").setEnabled(False)
            return
        if self.demo:
            fm.addAction("🎬 Démo en cours (%d s) — la vraie famille reviendra ensuite." % self.demo_t).setEnabled(False)
        if self.egg is not None and not self.egg["done"]:
            fm.addAction("🥚 Un œuf couve : éclosion dans %d s" % max(0, self.egg["hatch"] - self.egg["t"])).setEnabled(False)
        people = sorted(self.alive(), key=lambda q: (q.gen, q.age))
        if not people:
            fm.addAction("Pas encore d'habitant (complicité %d / %d)" % (w.bond, BIRTH_BOND)).setEnabled(False)
        else:
            fm.addAction("Habitants (%d / %d) :" % (self.population(), POP_MAX)).setEnabled(False)
            for p in people:
                fm.addAction("    " + self.person_label(p)).setEnabled(False)
        if self.memorial:
            names = ", ".join(m["name"] for m in self.memorial[-4:])
            fm.addAction("☾ Partis vers la lune : %s%s" % (names, "…" if len(self.memorial) > 4 else "")).setEnabled(False)
