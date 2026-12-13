"""Mode éco : images/s réduites, particules plafonnées, sieste en ton absence, liaison ralentie."""
import os, sys, shutil, tempfile, random
os.environ["QT_QPA_PLATFORM"] = "offscreen"
shutil.rmtree(os.path.join(tempfile.gettempdir(), "h13ris_pets"), ignore_errors=True)
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import isolate  # noqa: F401  (réglages, village et liaison jetables)
import h13ris_pets as hp
from PyQt6.QtWidgets import QApplication
app = QApplication(sys.argv)
hp.app_settings().clear()
random.seed(3)
IDLE = [0.0]
hp.input_idle_seconds = lambda: IDLE[0]
w = hp.World(app, headless=True, fake_terrain=[hp.Seg(0, 1920, 1040, 0, "A")])
a, b = w.pets
DT = 1 / 30


def run(sec):
    for _ in range(int(sec / DT)):
        w.now += DT
        w.eco_tick(DT)
        w.advance(DT)


def calm():
    w.cancel_duo()
    for p in w.pets:
        p.wake(None)
        p.busy = False


# 1. par défaut : automatique, inactif sur secteur
assert w.eco_pref == "auto" and not w.eco
a.particles.clear(); a.emit("heart", 10)
assert len(a.particles) == 10
run(5)

# 2. passage sur batterie : éco actif, annoncé par un démon
w.on_batt = True
w.eco_tick(0.0)
assert w.eco
assert any(p.bubble and "éco" in p.bubble for p in w.pets)
a.particles.clear(); a.emit("heart", 10)
assert len(a.particles) == 5, len(a.particles)
for _ in range(10):
    a.emit("sparkle", 8)
assert len(a.particles) <= hp.ECO_PARTICLES, len(a.particles)
assert "éco" in w.status_text()

# 3. images par seconde : 15 éveillés, 6 si personne devant l'écran, 4 quand tout dort
calm(); run(0.5)
w.step()
awake = any(p.state != "sleep" for p in w.everyone() if p.active())
assert w.interval == (1000 // hp.ECO_FPS_ACTIVE if awake else 1000 // hp.ECO_FPS_SLEEP), w.interval
IDLE[0] = hp.ECO_IDLE + 5
w.step()
assert w.interval in (1000 // hp.ECO_FPS_IDLE, 1000 // hp.ECO_FPS_SLEEP), w.interval

# 4. longue absence : le duo fait la sieste, puis se réveille à ton retour
IDLE[0] = hp.ECO_DOZE + 5
for _ in range(20):
    calm(); run(0.3)
    if all(p.state == "sleep" for p in w.pets):
        break
assert all(p.state == "sleep" for p in w.pets), [p.state for p in w.pets]
w.step()
assert w.interval == 1000 // hp.ECO_FPS_SLEEP, w.interval
IDLE[0] = 0.5
w.eco_tick(0.0)
assert all(p.state != "sleep" for p in w.pets), [p.state for p in w.pets]
assert any(p.bubble == "Te revoilà !" for p in w.pets)
print("sieste et réveil : ok")

# 5. instance seule : l'état est publié 2 fois/s au lieu de 12
count = [0]
orig = w.link.publish
w.link.publish = lambda st: (count.__setitem__(0, count[0] + 1), orig(st))
run(3)
assert count[0] <= 3 * hp.ECO_LINK_HZ + 1, count[0]
print("publications en 3 s (éco) :", count[0])

# 6. pas de visite surprise d'idoles en mode éco
w.fanmeet.surprise = True
w.fanmeet.visit_cd = 0.01
calm(); run(2)
assert not w.fanmeet.active

# 7. réglage manuel, enregistré
w.set_eco("off")
assert not w.eco and hp.app_settings().value("eco") == "off"
count[0] = 0
run(3)
assert count[0] >= 25, count[0]               # ≈ 10/s à 30 images/s
w.step()
assert w.interval in (1000 // hp.FPS_ACTIVE, 1000 // hp.FPS_SLEEP), w.interval
w.on_batt = False
w.set_eco("on")
assert w.eco
w.set_eco("auto")
assert not w.eco

# 8. menu : sous-menu Réglages → Mode éco
labels = []
def walk(menu):
    for act in menu.actions():
        labels.append(act.text())
        if act.menu():
            walk(act.menu())
walk(w.menu)
for t in ("🍃 Mode éco", *hp.ECO_MODES.values()):
    assert t in labels, t
w.fill_state_menu()
assert any("Mode éco" in act.text() for act in w.state_menu.actions())
w.link.close()
print("mode éco : tous les tests passent")
