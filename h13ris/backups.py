"""Sauvegardes du village : copies tournantes, exporter, importer."""
import datetime
import json
import os
import random
import time

from .config import APP_VERSION, LIFE_SCALES, PERSONAS
from .system import ERRORS, data_dir


# --------------------------------------------------------------------------- #
# Sauvegardes du village : copies tournantes (JSON) + exporter / importer
# --------------------------------------------------------------------------- #
BACKUP_KEEP = 10                 # copies automatiques conservées
BACKUP_EVERY = 6 * 3600          # s entre deux copies automatiques
BACKUP_SKIP = ("autostart_init", "feed_cache", "announce_seen")
BACKUP_FORMAT = "h13ris-village"


class Backups:
    def __init__(self, world):
        self.w = world
        self.check_t = 90.0                      # première vérification peu après le lancement
        self.last_error = None

    @property
    def folder(self):
        d = os.path.join(data_dir(), "sauvegardes")
        os.makedirs(d, exist_ok=True)
        return d

    # ---------- contenu ----------
    def snapshot(self):
        fam = self.w.family
        if fam.active:
            fam.save()                                         # écrire l'état courant d'abord
        st = self.w.settings
        values = {}
        for k in st.allKeys():
            if k in BACKUP_SKIP:
                continue
            v = st.value(k)
            if not isinstance(v, (str, int, float, bool)) and v is not None:
                v = str(v)
            values[k] = v
        try:
            people = [p.get("name") for p in json.loads(values.get("people") or "[]")]
        except (TypeError, ValueError):
            people = []
        return dict(format=BACKUP_FORMAT, version=APP_VERSION,
                    date=datetime.datetime.now().isoformat(timespec="seconds"),
                    habitants=people, settings=values)

    @staticmethod
    def read(path):
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
        if not isinstance(data, dict) or data.get("format") != BACKUP_FORMAT \
                or not isinstance(data.get("settings"), dict):
            raise ValueError("ce fichier n'est pas une sauvegarde du village")
        json.loads(data["settings"].get("people") or "[]")    # habitants lisibles ?
        return data

    @staticmethod
    def write(path, data):
        tmp = path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=1)
        os.replace(tmp, path)

    # ---------- copies tournantes ----------
    def files(self):
        try:
            names = [n for n in os.listdir(self.folder) if n.startswith("village-") and n.endswith(".json")]
        except OSError:
            return []
        return [os.path.join(self.folder, n) for n in sorted(names, reverse=True)]

    def backup(self, tag="auto"):
        """Copie datée du village ; les plus anciennes au-delà de BACKUP_KEEP sont supprimées."""
        if not self.w.family.active or self.w.family.demo:
            return None
        try:
            stamp = datetime.datetime.now().strftime("%Y%m%d-%H%M%S")
            path = os.path.join(self.folder, "village-%s-%s.json" % (stamp, tag))
            self.write(path, self.snapshot())
            autos = [f for f in self.files()]
            for old in autos[BACKUP_KEEP:]:
                os.remove(old)
            return path
        except (OSError, TypeError, ValueError) as e:
            self.last_error = str(e)
            ERRORS.info("sauvegarde impossible : %s" % e)
            return None

    def tick(self, dt):
        self.check_t -= dt
        if self.check_t > 0:
            return
        self.check_t = 600.0
        files = self.files()
        try:
            age = time.time() - os.path.getmtime(files[0]) if files else None
        except OSError:
            age = None
        if age is None or age >= BACKUP_EVERY:
            self.backup()

    # ---------- exporter / importer ----------
    def export_to(self, path):
        if not path.lower().endswith(".json"):
            path += ".json"
        self.write(path, self.snapshot())
        return path

    def import_from(self, path):
        """Remplace le village par celui du fichier (le village actuel est d'abord sauvegardé)."""
        data = self.read(path)
        w, fam = self.w, self.w.family
        if fam.demo:
            fam.stop_demo(msg=False)
        self.backup("avant-import")
        w.cancel_duo()
        if w.war.active:
            w.war.stop(quiet=True)
        st = w.settings
        for k, v in data["settings"].items():
            if k not in BACKUP_SKIP:
                st.setValue(k, v)
        st.sync()
        if fam.active:
            fam.clear_cast()
            fam.hours = float(st.value("hours", 0.0))
            fam.last_birth = float(st.value("last_birth", 0.0))
            fam.visitor_cd = float(st.value("visitor_cd", 1800.0))
            fam.scale = LIFE_SCALES.get(st.value("life_scale", "normal"), 1.0)
            fam.death_mode = st.value("death_mode", "lune")
            fam.decor_on = st.value("decor", True, type=bool)
            for p in w.pets:
                saved = str(st.value("persona_" + p.name, "") or "")
                p.persona = [x for x in saved.split(",") if x in PERSONAS] or p.persona
            fam.load()
            fam.assign_duties(force=True)
            fam.log("fete", "Le village a été restauré depuis une sauvegarde.", toast=False)
        return len(fam.alive())

    def fill_menu(self, m):
        m.clear()
        w = self.w
        ok = w.family.active
        m.addAction("💾 Sauvegarder maintenant").triggered.connect(lambda: self.ui_backup())
        m.addAction("📤 Exporter le village…").triggered.connect(lambda: self.ui_export())
        imp = m.addAction("📥 Importer un village…")
        imp.triggered.connect(lambda: self.ui_import())
        imp.setEnabled(ok)
        files = self.files()
        rest = m.addMenu("⏪ Restaurer une sauvegarde")
        rest.setEnabled(ok and bool(files))
        for f in files:
            label = os.path.basename(f)[8:-5]
            try:
                d = datetime.datetime.strptime(label[:15], "%Y%m%d-%H%M%S")
                label = d.strftime("%d/%m %H:%M") + ("  (avant import)" if "avant-import" in label else "")
            except ValueError:
                pass
            rest.addAction(label).triggered.connect(lambda _=False, f=f: self.ui_import(f))
        m.addSeparator()
        m.addAction("📂 Ouvrir le dossier des sauvegardes").triggered.connect(
            lambda: open_path(self.folder))
        m.addAction("Copies automatiques : toutes les 6 h, %d gardées" % BACKUP_KEEP).setEnabled(False)

    # ---------- dialogues (application réelle seulement) ----------
    def notify(self, text):
        p = random.choice([q for q in self.w.pets if q.active()] or self.w.pets)
        p.say(text, 2.6)

    def ui_backup(self):
        path = self.backup("manuel")
        self.notify("Village sauvegardé !" if path else "Sauvegarde impossible...")

    def ui_export(self):
        from PyQt6.QtWidgets import QFileDialog
        name = "village-h13ris-%s.json" % datetime.date.today().isoformat()
        path, _ = QFileDialog.getSaveFileName(None, "Exporter le village", os.path.join(os.path.expanduser("~"), name),
                                              "Sauvegarde du village (*.json)")
        if path:
            try:
                self.export_to(path)
                self.notify("Village exporté !")
            except OSError as e:
                ERRORS.info("export impossible : %s" % e)
                self.notify("Export impossible...")

    def ui_import(self, path=None):
        from PyQt6.QtWidgets import QFileDialog, QMessageBox
        if path is None:
            path, _ = QFileDialog.getOpenFileName(None, "Importer un village", os.path.expanduser("~"),
                                                  "Sauvegarde du village (*.json)")
            if not path:
                return
        try:
            data = self.read(path)
        except (OSError, ValueError) as e:
            QMessageBox.warning(None, "Importer un village", "Fichier illisible : %s" % e)
            return
        who = ", ".join(data.get("habitants") or []) or "aucun habitant"
        if QMessageBox.question(None, "Importer un village",
                                "Remplacer le village actuel par celui du %s ?\n\nHabitants : %s\n\n"
                                "Le village actuel est sauvegardé avant (menu Sauvegardes)."
                                % (str(data.get("date", "?")).replace("T", " à "), who)) \
                != QMessageBox.StandardButton.Yes:
            return
        try:
            n = self.import_from(path)
            self.notify("Village restauré : %d habitant%s !" % (n, "s" if n > 1 else ""))
        except Exception as e:
            ERRORS.exception(type(e), e, e.__traceback__, "(import)")
            QMessageBox.warning(None, "Importer un village", "Import impossible : %s" % e)


def open_path(path):
    """Ouvre un fichier ou un dossier avec l'application par défaut."""
    from PyQt6.QtCore import QUrl
    from PyQt6.QtGui import QDesktopServices
    QDesktopServices.openUrl(QUrl.fromLocalFile(path))
