"""Nouveautés : hauts de fenêtres, friandises, balle, guerre totale, sauvegardes, journal d'erreurs."""
import os, sys, shutil, tempfile, random, json
os.environ["QT_QPA_PLATFORM"] = "offscreen"
DATA = tempfile.mkdtemp(prefix="h13ris_test_")
shutil.rmtree(os.path.join(tempfile.gettempdir(), "h13ris_pets"), ignore_errors=True)
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import isolate  # noqa: F401  (réglages, village et liaison jetables)
import h13ris_pets as hp
from PyQt6.QtWidgets import QApplication
app = QApplication(sys.argv)
hp.app_settings().clear()
random.seed(7)
FLOOR = hp.Seg(0, 1920, 1040, 0, "A")
w = hp.World(app, headless=True, fake_terrain=[FLOOR])
a, b = w.pets
DT = 1 / 30


def run(sec, each=None):
    for _ in range(int(sec / DT)):
        w.now += DT
        w.advance(DT)
        if each:
            each()


def calm():
    w.cancel_duo()
    for p in w.pets + w.family.people:
        if p.state == "sleep":
            p.wake(None)
        p.busy = False


run(3)

# ---------------------------------------------------------------- fenêtres
T = w.terrain
# deux fenêtres : la 1re (au-dessus) cache la moitié droite du bord haut de la 2e
rects = [(11, 900, 300, 1500, 800), (22, 300, 600, 1200, 1000)]
pl = T.set_windows(rects)
assert [p.hwnd for p in pl] == [11, 22], pl
p22 = T.plat_for(22)
assert p22.x0 == 300 and p22.x1 == 900 and p22.yb == 600, p22     # partie visible seulement
assert T.set_windows([(5, 100, 40, 600, 500)]) == []                 # collée en haut de l'écran : pas de place
assert T.set_windows([(5, 100, 600, 200, 900)]) == []                # trop étroite

# un démon lâché au-dessus d'une fenêtre atterrit dessus
w.window_source = lambda: rects
w.win_check = 0
calm()
a.x, a.y = 600 - hp.W / 2, 300
a.launch(0, 0)
run(2)
assert a.seg is not None and a.seg.hwnd == 22 and abs(a.feet() - 600) < 2, (a.seg, a.feet())
# la fenêtre bouge : il suit
rects = [(11, 900, 300, 1500, 800), (22, 250, 650, 1150, 1050)]
w.window_source = lambda: rects
w.win_check = 0
run(0.5)
assert a.seg is not None and a.seg.hwnd == 22 and abs(a.feet() - 650) < 2, (a.seg, a.feet())
# la fenêtre se ferme : il tombe au sol
rects = [(11, 900, 300, 1500, 800)]
w.window_source = lambda: rects
w.win_check = 0
run(3)
assert a.seg is FLOOR and abs(a.feet() - 1040) < 2, (a.seg, a.feet())
# il saute tout seul sur une fenêtre proche
rects = [(33, 200, 700, 1700, 1000)]
w.window_source = lambda: rects
w.win_check = 0
run(0.3)
calm()
a.x = 800 - hp.W / 2
a.go_idle(5)
assert w.jump_onto(a, T.plat_for(33))
run(3)
assert a.seg is not None and a.seg.hwnd == 33, (a.seg, a.feet(), a.state)
print("fenêtres : OK", a.seg)
# réglage désactivé : plus de plateformes, il redescend
w.set_win_walk(False)
run(3)
assert not T.plats and a.seg is FLOOR, (T.plats, a.seg)
w.set_win_walk(True)
w.window_source = lambda: []

# ---------------------------------------------------------------- friandises
calm()
before = (a.hunger, b.hunger)
a.hunger = b.hunger = 30
for p in w.pets:
    p.go_idle(0.2)
snacks = w.toys.feed(3, at_cursor=False)
assert len(snacks) == 3
run(25)
assert not w.toys.snacks, [(s.x, s.landed, s.eater) for s in w.toys.snacks]
assert w.toys.fed == 3 and max(a.hunger, b.hunger) > 60, (w.toys.fed, a.hunger, b.hunger)
print("friandises : OK, mangées", w.toys.fed, "faim", round(a.hunger), round(b.hunger))

# ---------------------------------------------------------------- balle
calm()
for p in w.pets:
    p.fun, p.stamina = 40, 100
    p.go_idle(0.2)
ball = w.toys.throw_ball(at_cursor=False)
xs = []
run(20, lambda: xs.append(ball.x))
assert abs(ball.bottom() - 1040) < 3 or ball.vy != 0, ball.bottom()
assert max(xs) - min(xs) > 300, (min(xs), max(xs))
assert any(p.fun > 45 for p in w.pets), [p.fun for p in w.pets]
w.toys.put_away()
assert w.toys.ball is None
print("balle : OK, amplitude", int(max(xs) - min(xs)))

# ---------------------------------------------------------------- guerre totale
calm()


def person(age, x):
    tr = hp.Person.make_traits(w, parents=w.pets, gen=1)
    tr.update(age=age)
    k = hp.Person(w, tr)
    k.seg = FLOOR
    k.x, k.y = x - hp.W / 2, FLOOR.yb - hp.GROUND
    k.state = "idle"
    k.apply_stage()
    w.family.people.append(k)
    k.show()
    return k


baby = person(0.5, 300)
kids = [person(age, x) for age, x in ((4, 500), (20, 900), (30, 1300), (45, 1600))]
assert baby.stage == "bébé"
run(1)
assert w.war.start()
assert baby not in w.war.fighters() and baby.state == "sleep"
assert all(k in w.war.fighters() for k in kids)
# rendu : aura de rage, balle et friandise se dessinent sans erreur
from PyQt6.QtGui import QPixmap, QPainter
pm = QPixmap(hp.W, hp.H)
pt = QPainter(pm)
kids[0].paint_all(pt)
a.paint_all(pt)
pt.end()
hp.Ball(w, 500, 500).grab()
for kind in hp.SNACKS:
    hp.Snack(kind, 500, 500).grab()
assert all(p.berserk and p.mood == "war" for p in w.war.fighters())
rounds_seen = set()
run(150, lambda: rounds_seen.add(w.war.round))
sc = dict(w.war.score)
print("guerre totale : manches", sorted(rounds_seen), "score", sc, "K.-O.", w.war.kos)
assert max(rounds_seen) >= 2, rounds_seen
assert sum(sc.values()) >= 1 and sum(w.war.kos.values()) >= 1
assert sum(w.war.kos.get(k.name, 0) for k in kids) >= 1, w.war.kos      # le village se bat aussi
assert all(k.seg is not None for k in w.war.fighters())
assert "Guerre totale" in w.status_text()
w.war.stop()
assert not w.war.active and all(not p.berserk and p.hp == 100 and p.state != "ko" for p in w.pets + kids)
run(2)
assert baby.state != "sleep" or baby.timer < 9000

# ---------------------------------------------------------------- sauvegardes
bk = w.backups
st = w.settings
st.setValue("people", json.dumps([]))
f1 = bk.backup()
assert f1 and os.path.exists(f1)
data = json.load(open(f1, encoding="utf-8"))
assert data["format"] == "h13ris-village" and "people" in data["settings"]
for i in range(hp.BACKUP_KEEP + 3):
    os.utime(f1)
    bk.write(os.path.join(bk.folder, "village-2020010%d-0000%02d-auto.json" % (i % 9, i)), data)
bk.backup()
assert len(bk.files()) <= hp.BACKUP_KEEP + 1, len(bk.files())          # rotation : pas d'accumulation
exp = bk.export_to(os.path.join(DATA, "export"))
assert exp.endswith(".json") and os.path.exists(exp)
d2 = json.load(open(exp, encoding="utf-8"))
d2["settings"]["hours"] = 123.5
d2["settings"]["persona_Hybris"] = "sage,artiste"
bk.write(exp, d2)
n = bk.import_from(exp)
assert abs(w.family.hours - 123.5) < 1e-6 and a.persona == ["sage", "artiste"], (w.family.hours, a.persona)
assert any("avant-import" in f for f in bk.files())
bad = os.path.join(DATA, "bad.json")
open(bad, "w").write('{"hello": 1}')
try:
    bk.import_from(bad)
    raise AssertionError("un fichier quelconque ne doit pas être importé")
except ValueError:
    pass
print("sauvegardes : OK", len(bk.files()), "fichiers")

# ---------------------------------------------------------------- journal d'erreurs
log = hp.ErrorLog(os.path.join(DATA, "erreurs.log"))
import io, contextlib
for _ in range(5):
    try:
        1 / 0
    except ZeroDivisionError as e:
        with contextlib.redirect_stderr(io.StringIO()):
            log.hook(type(e), e, e.__traceback__)
txt = open(log.path, encoding="utf-8").read()
assert txt.count("ZeroDivisionError") == 1 and log.count == 5, txt     # répétitions regroupées
big = "x" * 1000
for i in range(400):
    log.write(big)
assert os.path.getsize(log.path) <= hp.LOG_MAX + 2000 and os.path.exists(log.path + ".1")
print("journal d'erreurs : OK")

run(2)
shutil.rmtree(DATA, ignore_errors=True)
print("OK")
