"""Un habitant du village (enfant, conjoint, descendant)."""
import datetime
import math
import random

from PyQt6.QtCore import QPointF, QRectF
from PyQt6.QtGui import QColor, QPolygonF

from .config import KID_NAMES, LIFESPAN, PERSONAS, SKINS, STAGES, VILLAGE_NAMES
from .util import NO_PEN, mkpen, rnd
from .pet import Pet


# --------------------------------------------------------------------------- #
# Un habitant : enfant des fondateurs, conjoint venu du village, ou descendant.
# Il naît, grandit (bébé → enfant → ado → adulte → aîné), a des traits de
# caractère, des besoins, des relations, se marie, a des enfants, vieillit et
# finit par partir vers la lune. Tout est sauvegardé entre les lancements.
# --------------------------------------------------------------------------- #
def stage_of(age_h, scale=1.0):
    for name, end, size in STAGES:
        if age_h < end * scale:
            return name, size
    return STAGES[-1][0], STAGES[-1][2]


class Person(Pet):
    @staticmethod
    def make_traits(world, parents=None, village=False, gen=1):
        family = world.family
        used = {p.name for p in family.people} | {"Hybris", "Iblis"} | {m["name"] for m in family.memorial}
        if village:
            names = [n for n in VILLAGE_NAMES if n not in used] or VILLAGE_NAMES
            h, s, l = rnd(0, 360), rnd(0.45, 0.75), rnd(0.5, 0.68)
            pa, pb = random.choice(("Hybris", "Iblis")), random.choice(("Hybris", "Iblis"))
            persona = random.sample(PERSONAS, 2)
            pnames = []
        else:
            names = [n for n in KID_NAMES if n not in used] or KID_NAMES
            pa_sk, pb_sk = parents[0].sk["body"], parents[1].sk["body"]
            t = rnd(0.25, 0.75)
            dh = ((pb_sk[0] - pa_sk[0] + 180) % 360) - 180
            h = (pa_sk[0] + dh * t) % 360
            s = (pa_sk[1] + pb_sk[1]) / 2 * rnd(0.9, 1.1)
            l = min(0.72, (pa_sk[2] + pb_sk[2]) / 2 + rnd(0.04, 0.12))
            pa = parents[0].sk.get("horn_src", parents[0].name if parents[0].name in SKINS else "Hybris")
            pb = parents[1].sk.get("horn_src", parents[1].name if parents[1].name in SKINS else "Iblis")
            inherited = [tr for par in parents for tr in getattr(par, "persona", [])]
            persona = []
            if inherited and random.random() < 0.6:
                persona.append(random.choice(inherited))
            while len(persona) < 2:
                tr = random.choice(PERSONAS)
                if tr not in persona:
                    persona.append(tr)
            pnames = [par.name for par in parents]
        return dict(name=random.choice(names), hue=round(h, 1), sat=round(min(0.85, s), 3),
                    lig=round(l, 3), horn=random.choice((pa, pb)), tail=random.choice((pa, pb)),
                    iris=random.choice(("Hybris", "Iblis")),
                    acc=random.choice(["noeud", "helice", "lunettes", None]),
                    age=0.0, gen=gen, parents=pnames, persona=persona,
                    lifespan=round(rnd(*LIFESPAN), 1), born=datetime.date.today().isoformat(),
                    spouse=None, visitor=village, grade=2.0, obedience=50.0,
                    rel={}, romance={}, hunger=80.0, social=80.0, stories=0)

    @staticmethod
    def skin_from(tr):
        base = SKINS.get(tr.get("horn"), SKINS["Hybris"])
        other = SKINS["Iblis" if tr.get("iris") == "Hybris" else "Hybris"]
        h, s, l = tr["hue"], tr["sat"], tr["lig"]
        return dict(body=(h, s, l), belly=(h, s * 0.9, min(0.82, l + 0.12)),
                    horn=base["horn"], horn_line=base["horn_line"],
                    tail_tip=SKINS.get(tr.get("tail"), SKINS["Iblis"])["tail_tip"],
                    horn_shape=base["horn_shape"], horn_src=tr.get("horn", "Hybris"),
                    blush="#FF9ECF", iris_top=SKINS.get(tr.get("iris"), SKINS["Hybris"])["iris_top"],
                    iris_bot=other["iris_bot"], mark="")

    def __init__(self, world, traits):
        super().__init__(traits["name"], world, skin=self.skin_from(traits), size=0.55)
        self.is_kid = True                         # « habitant » (pas un fondateur)
        self.traits = traits
        self.age = float(traits.get("age", 0.0))
        self.accessory = traits.get("acc")
        self.persona = list(traits.get("persona", []))
        self.gen = int(traits.get("gen", 1))
        self.parents = list(traits.get("parents", []))
        self.spouse = traits.get("spouse")
        self.visitor = bool(traits.get("visitor", False))
        self.lifespan = float(traits.get("lifespan", 47.0))
        self.grade = float(traits.get("grade", 2.0))
        self.obedience = float(traits.get("obedience", 50.0))
        self.rel = dict(traits.get("rel", {}))
        self.romance = dict(traits.get("romance", {}))
        self.hunger = float(traits.get("hunger", 80.0))
        self.social = float(traits.get("social", 80.0))
        self.stories = int(traits.get("stories", 0))
        self.attach = random.randrange(2)
        self.lonely_t = self.cry_cd = self.ride_t = 0.0
        self.leaving = None
        self.duty = None
        self.study_t = self.work_t = self.punished_t = self.ribbon_t = 0.0
        self.stay_h = 0.0
        self.farewell = False
        self.dead = False
        self.moodlets = []
        self.mischief_cd = rnd(300, 900)
        self.court_cd = 0.0
        self.engaged = False
        self.energy = rnd(50, 90)
        self.stage = None
        self.apply_stage()

    # ---- étapes de vie ----
    def apply_stage(self):
        stage, size = stage_of(self.age, self.world.family.scale)
        changed = stage != self.stage
        self.stage, self.size = stage, size
        self.eye_k = {"bébé": 1.3, "enfant": 1.15, "ado": 1.05, "adulte": 1.0, "aîné": 1.0}[stage]
        base = SKINS.get(self.traits.get("horn"), SKINS["Hybris"])
        if stage == "aîné":                                   # cornes pâlies
            c = QColor(base["horn"])
            self.c_horn = QColor((c.red() + 200) // 2, (c.green() + 200) // 2, (c.blue() + 205) // 2)
        else:
            self.c_horn = QColor(base["horn"])
        return changed

    def is_minor(self):
        return self.stage in ("bébé", "enfant", "ado")

    def is_adult(self):
        return self.stage in ("adulte", "aîné")

    def walk_speed(self):
        return {"bébé": 56, "enfant": 66, "ado": 76, "adulte": 62, "aîné": 42}[self.stage]

    def run_speed(self):
        return {"bébé": 115, "enfant": 135, "ado": 155, "adulte": 170, "aîné": 95}[self.stage]

    def has(self, trait):
        return trait in self.persona

    def lineage(self):
        """Noms des ascendants connus (2 générations) pour éviter les mariages consanguins."""
        fam = self.world.family
        out = set(self.parents)
        for pn in self.parents:
            par = fam.by_name(pn)
            if par is not None and hasattr(par, "parents"):
                out |= set(par.parents)
        return out

    def related(self, other):
        if other.name in self.parents or self.name in getattr(other, "parents", []):
            return True
        la, lb = self.lineage(), getattr(other, "lineage", lambda: set())()
        return bool(la & lb) or other.name in la or self.name in lb

    def mood_score(self):
        base = (self.energy + self.fun + self.social + self.hunger) / 4
        return max(0.0, min(100.0, base + sum(v for v, _ in self.moodlets)))

    def add_moodlet(self, value, hours=4.0):
        self.moodlets.append([value, self.world.family.hours + hours])

    def opinion(self, name):
        return self.rel.get(name, 0.0)

    def like(self, name, delta, cap=100.0):
        self.rel[name] = max(-100.0, min(cap, self.rel.get(name, 0.0) + delta))

    def to_dict(self):
        d = dict(self.traits)
        d.update(age=round(self.age, 3), spouse=self.spouse, visitor=self.visitor,
                 grade=round(self.grade, 2), obedience=round(self.obedience, 1),
                 rel={k: round(v, 1) for k, v in self.rel.items()},
                 romance={k: round(v, 1) for k, v in self.romance.items()},
                 hunger=round(self.hunger, 1), social=round(self.social, 1),
                 persona=self.persona, gen=self.gen, parents=self.parents,
                 lifespan=self.lifespan, stories=self.stories)
        return d

    def snapshot(self):
        d = Pet.snapshot(self)
        d["kid"] = True
        return d

    # ---- dessin : lunettes, canne, ruban, cartable, livre, ordinateur ----
    def draw_accessory(self, p):
        st = self.stage
        t = self.t
        if st == "aîné":
            p.setPen(mkpen(QColor("#6A5A80"), 1.6))
            p.setBrush(QColor(255, 255, 255, 60))
            for ex in (-12, 13):
                p.drawEllipse(QPointF(ex, -36), 9.5, 9.5)
            p.drawLine(QPointF(-2.5, -36), QPointF(3.5, -36))
            p.setPen(mkpen(QColor("#8A5A2B"), 3.2))                  # canne
            p.drawLine(QPointF(40, -30), QPointF(44, -2))
            p.setPen(mkpen(QColor("#8A5A2B"), 3.2))
            p.drawArc(QRectF(34, -38, 12, 10), 0, 180 * 16)
        else:
            Pet.draw_accessory(self, p)
        if self.ribbon_t > 0:                                       # ruban de deuil
            p.setPen(NO_PEN)
            p.setBrush(QColor("#2A2A36"))
            p.drawPolygon(QPolygonF([QPointF(-24, -30), QPointF(-16, -20), QPointF(-20, -12),
                                     QPointF(-28, -22)]))
        if self.visitor and self.state in ("idle", "walk"):         # petite valise
            p.setPen(mkpen(QColor("#7A4E24"), 1.3))
            p.setBrush(QColor("#C98A4B"))
            p.drawRoundedRect(QRectF(-48, -22, 16, 12), 2, 2)
            p.drawLine(QPointF(-43, -22), QPointF(-37, -22))
        if self.duty in ("school", "study") and self.state in ("idle", "sleep"):   # livre
            p.save()
            p.translate(36, -40 + math.sin(t * 2) * 1.5)
            p.rotate(-12)
            p.setPen(mkpen(QColor("#2B5FB3"), 1.3))
            p.setBrush(QColor("#4A90FF"))
            p.drawRoundedRect(QRectF(-9, -7, 18, 14), 2, 2)
            p.setPen(mkpen(QColor("#FFFFFF"), 1.0))
            p.drawLine(QPointF(0, -6), QPointF(0, 6))
            p.drawLine(QPointF(-6, -3), QPointF(-2, -3))
            p.drawLine(QPointF(2, -3), QPointF(6, -3))
            p.restore()
        if self.duty == "work" and self.state == "idle":            # ordinateur portable
            p.setPen(mkpen(QColor("#3A3F52"), 1.3))
            p.setBrush(QColor("#5A6078"))
            p.drawRoundedRect(QRectF(26, -12, 26, 4), 1, 1)
            p.setBrush(QColor("#1E2233"))
            p.drawRoundedRect(QRectF(28, -30, 22, 18), 2, 2)
            p.setPen(NO_PEN)
            p.setBrush(QColor("#3DDC84") if int(t * 3) % 2 else QColor("#5EE6FF"))
            for i in range(3):
                p.drawRect(QRectF(31, -27 + i * 4, 6 + (i * 5 + int(t * 4)) % 12, 2))
