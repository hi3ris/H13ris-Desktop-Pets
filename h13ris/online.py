"""En ligne : mises à jour, annonces, messages sponsorisés."""
import json
import queue
import random
import re
import ssl
import threading
import urllib.request
import webbrowser

from PyQt6.QtWidgets import QSystemTrayIcon

from .config import AD_PREFIX, APP_VERSION, AUTHOR, AUTHOR_SITE, CHECK_EVERY, FEED_URL, REPO_URL
from .util import rnd


# --------------------------------------------------------------------------- #
# En ligne (désactivable) : une requête HTTPS vers le flux du dépôt GitHub
# toutes les 6 h. Le flux annonce la dernière version (avec empreintes
# des messages sponsorisés et des annonces. Quand une version plus récente
# existe, Hybris prévient ; « Mettre à jour » ouvre la page de téléchargement.
# Rien n'est téléchargé ni exécuté automatiquement.
# --------------------------------------------------------------------------- #



def vtuple(v):
    nums = [int(x) for x in re.findall(r"\d+", str(v))[:3]]
    return tuple(nums + [0] * (3 - len(nums)))


def http_get(url, timeout=15, limit=80 * 1024 * 1024):
    if not url.startswith("https://"):
        raise ValueError("HTTPS obligatoire")
    req = urllib.request.Request(url, headers={"User-Agent": "H13risDesktopPets/" + APP_VERSION})
    with urllib.request.urlopen(req, timeout=timeout, context=ssl.create_default_context()) as r:
        data = r.read(limit + 1)
    if len(data) > limit:
        raise ValueError("fichier trop gros")
    return data


class Online:
    def __init__(self, world):
        self.w = world
        st = world.settings
        self.enabled = st.value("online", True, type=bool)
        self.ads_on = st.value("ads", True, type=bool)
        self.q = queue.Queue()
        self.busy = False
        self.feed = {}
        self.update = None
        self.status = None                    # texte d'état pour le menu
        self.check_t = 25.0
        self.nag_t = 8.0
        self.ad_t = rnd(600, 1200)
        self.last_ad = None
        self.told = set()
        try:
            self.apply_feed(json.loads(st.value("feed_cache", "{}")), quiet=True)
        except (TypeError, ValueError):
            pass

    # ---------- réglages ----------
    def set_enabled(self, on):
        self.enabled = bool(on)
        self.w.settings.setValue("online", self.enabled)
        if self.enabled:
            self.check_t = 1.0

    def set_ads(self, on):
        self.ads_on = bool(on)
        self.w.settings.setValue("ads", self.ads_on)

    # ---------- flux ----------
    def check_now(self, manual=False):
        if self.busy:
            return
        self.busy = True
        if manual:
            self.status = "Recherche en cours…"

        def job():
            try:
                self.q.put(("feed", json.loads(http_get(FEED_URL).decode("utf-8")), manual))
            except Exception as exc:
                self.q.put(("feed_err", str(exc), manual))
        threading.Thread(target=job, daemon=True).start()

    def apply_feed(self, feed, quiet=False):
        if not isinstance(feed, dict):
            return
        self.feed = feed
        v = feed.get("version", "0")
        page = feed.get("page") or REPO_URL + "/releases/latest"
        if vtuple(v) > vtuple(APP_VERSION) and page.startswith("https://"):
            new = self.update is None or self.update["version"] != v
            self.update = dict(version=v, page=page, notes=feed.get("notes", ""))
            if new and not quiet:
                self.nag_t = 3.0
                self.toast("Mise à jour disponible", "Hybris & Iblis v%s — clic droit → Mettre à jour" % v)
        else:
            self.update = None
        ann = feed.get("announce") or {}
        if isinstance(ann, dict) and ann.get("id") and ann.get("text") \
                and ann["id"] != self.w.settings.value("announce_seen", ""):
            self.pending_announce = ann
        else:
            self.pending_announce = None

    def toast(self, title, text):
        tray = self.w.tray
        if tray is not None:
            try:
                tray.showMessage("H13ris — " + title, text, QSystemTrayIcon.MessageIcon.Information, 6000)
            except Exception:
                pass

    # ---------- boucle ----------
    def speaker(self, prefer=0):
        pets = [p for p in self.w.pets if p.active() and p.state in ("idle", "walk") and not p.busy]
        if not pets:
            return None
        pets.sort(key=lambda p: p is not self.w.pets[prefer])
        return pets[0]

    def calm(self):
        w = self.w
        return (w.role is None and w.duo is None and w.family.scene is None and not w.fanmeet.active
                and w.visible and not w.paused)

    def tick(self, dt):
        while True:
            try:
                kind, data, manual = self.q.get_nowait()
            except queue.Empty:
                break
            self.on_result(kind, data, manual)
        if dt <= 0:
            return
        if self.enabled:
            self.check_t -= dt
            if self.check_t <= 0:
                self.check_t = CHECK_EVERY
                self.check_now()
        if not self.calm():
            return
        if self.update:                                           # Hybris prévient
            self.nag_t -= dt
            if self.nag_t <= 0:
                p = self.speaker(0)
                if p is not None:
                    self.nag_t = 25 * 60
                    p.say("Psst ! Mise à jour v%s dispo : clic droit → Mettre à jour !" % self.update["version"], 5)
                    p.set_expr("surprised", 1.2)
                    p.hop(320)
                    p.spark = 0.5
        ann = getattr(self, "pending_announce", None)
        if ann:
            p = self.speaker(1)
            if p is not None:
                p.say(ann["text"][:60], 5)
                url = ann.get("url")
                p.ad_url = url if isinstance(url, str) and url.startswith("https://") else None
                p.set_expr("happy", 2)
                self.w.settings.setValue("announce_seen", ann["id"])
                self.pending_announce = None
        ads = [a for a in self.feed.get("ads", []) if isinstance(a, dict) and a.get("text")]
        if self.ads_on and ads:
            self.ad_t -= dt
            if self.ad_t <= 0:
                every = max(10.0, float(self.feed.get("ad_every_min", 45))) * 60
                self.ad_t = every * rnd(0.8, 1.2)
                p = self.speaker(random.randrange(2))
                if p is not None:
                    ad = random.choices(ads, weights=[float(a.get("weight", 1)) for a in ads])[0]
                    p.say(AD_PREFIX + ad["text"][:48], 6)
                    url = ad.get("url")
                    p.ad_url = url if isinstance(url, str) and url.startswith("https://") else None
                    p.set_expr("wink", 1.5)
                    self.last_ad = ad

    def on_result(self, kind, data, manual):
        if kind == "feed":
            self.busy = False
            self.w.settings.setValue("feed_cache", json.dumps(data))
            self.apply_feed(data)
            if manual:
                self.status = None
                if self.update is None:
                    p = self.speaker(0)
                    if p is not None:
                        p.say("Tout est à jour (v%s) !" % APP_VERSION, 2.4)
        elif kind == "feed_err":
            self.busy = False
            if manual:
                self.status = None
                p = self.speaker(0)
                if p is not None:
                    p.say("Pas de réseau... je réessaierai.", 2.4)

    # ---------- mise à jour : ouvre la page de téléchargement ----------
    def start_update(self):
        u = self.update
        if u is None:
            return
        webbrowser.open(u.get("page") or REPO_URL + "/releases/latest")
        p = self.w.pets[0]
        p.say("Télécharge la v%s, puis relance-moi !" % u["version"], 3)
        p.set_expr("happy", 2)

    # ---------- menu ----------
    def fill_about(self, am):
        am.clear()
        am.addAction("Hybris & Iblis — v%s" % APP_VERSION).setEnabled(False)
        am.addAction("Créé par %s" % AUTHOR).setEnabled(False)
        am.addSeparator()
        am.addAction("🌐 %s" % AUTHOR_SITE.replace("https://", "")).triggered.connect(
            lambda: webbrowser.open(AUTHOR_SITE))
        am.addAction("⭐ Code source (GitHub)").triggered.connect(lambda: webbrowser.open(REPO_URL))
        am.addSeparator()
        if self.update:
            am.addAction("⬆ Télécharger la v%s" % self.update["version"]).triggered.connect(self.start_update)
        a = am.addAction(self.status or "🔄 Rechercher une mise à jour")
        a.triggered.connect(lambda: self.check_now(manual=True))
        a.setEnabled(not self.busy)
        if self.last_ad and str(self.last_ad.get("url", "")).startswith("https://"):
            am.addAction("📢 " + self.last_ad["text"][:40]).triggered.connect(
                lambda: webbrowser.open(self.last_ad["url"]))
