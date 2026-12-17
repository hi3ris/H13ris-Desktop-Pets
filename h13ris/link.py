"""Liaison entre instances (fichiers JSON dans le dossier temporaire)."""
import json
import os
import random
import tempfile
import time


# --------------------------------------------------------------------------- #
# Liaison entre instances : chaque processus publie son état ~12 fois/s dans
# un petit fichier JSON du dossier temporaire et lit ceux des autres.
# Zéro réseau, zéro port ouvert. L'instance la plus ancienne est l'« arbitre » :
# elle sème les coffres, tranche qui les ouvre, et ses démons forment la Garde.
# --------------------------------------------------------------------------- #
class RemotePet:
    """Vue locale d'un pet d'une autre instance (position extrapolée)."""

    def __init__(self, iid, role, d, t_recv):
        self.iid, self.role = iid, role
        self.name = d.get("n", "?")
        self.x0, self.y0, self.vx = d.get("x", 0), d.get("y", 0), d.get("vx", 0)
        self.state = d.get("st", "idle")
        self.hp = d.get("hp", 100)
        self.hid = bool(d.get("hid", False))
        self.gone = bool(d.get("gone", False))
        self.facing = d.get("f", 1)
        self.item = d.get("it")
        self.veh = bool(d.get("veh", False))
        self.shield = d.get("sh", 0)
        self.fly = d.get("fly")
        self.t_recv = t_recv
        self.cloud_t = 0.0
        self.key = (iid, self.name)

    def cx(self):
        return self.x0 + self.vx * min(0.3, max(0.0, time.monotonic() - self.t_recv))

    def feet(self):
        return self.y0

    def moving(self):
        return abs(self.vx) > 20 or self.state in ("walk", "fall")

    def active(self):
        return not self.gone and self.state not in ("ghost", "gone")


class Link:
    STALE = 4.0          # s sans nouvelles : l'instance est considérée partie

    def __init__(self):
        self.dir = os.path.join(tempfile.gettempdir(), "h13ris_pets")
        self.iid = "%x%04x" % (os.getpid(), random.randrange(65536))
        self.born = time.time()
        self.path = os.path.join(self.dir, "inst_%s.json" % self.iid)
        self.seq = 0
        self.events = []
        self.peers = {}          # iid -> dict(state, seen, last_seq)
        self.inbox = []          # (iid, event)
        self.ok = True
        try:
            os.makedirs(self.dir, exist_ok=True)
            self.cleanup()
        except OSError:
            self.ok = False

    def cleanup(self):
        now = time.time()
        for fn in os.listdir(self.dir):
            fp = os.path.join(self.dir, fn)
            try:
                if now - os.path.getmtime(fp) > 30:
                    os.remove(fp)
            except OSError:
                pass

    def emit(self, **ev):
        self.seq += 1
        ev["seq"] = self.seq
        self.events.append(ev)
        self.events = self.events[-40:]

    def publish(self, state):
        if not self.ok:
            return
        state.update(iid=self.iid, born=self.born, t=time.time(), ev=self.events)
        tmp = self.path + ".tmp"
        try:
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump(state, f, separators=(",", ":"))
            os.replace(tmp, self.path)
        except OSError:
            pass

    def poll(self):
        """Lit les autres instances. Renvoie (arrivées, départs)."""
        if not self.ok:
            return [], []
        now = time.time()
        found = set()
        try:
            names = os.listdir(self.dir)
        except OSError:
            return [], []
        for fn in names:
            if not fn.startswith("inst_") or not fn.endswith(".json"):
                continue
            iid = fn[5:-5]
            if iid == self.iid:
                continue
            fp = os.path.join(self.dir, fn)
            try:
                with open(fp, "r", encoding="utf-8") as f:
                    st = json.load(f)
            except (OSError, ValueError):
                continue
            if now - st.get("t", 0) > self.STALE:
                if now - st.get("t", 0) > 20:
                    try:
                        os.remove(fp)
                    except OSError:
                        pass
                continue
            found.add(iid)
            peer = self.peers.get(iid)
            if peer is None:
                last = max([e.get("seq", 0) for e in st.get("ev", [])] or [0])
                peer = self.peers[iid] = dict(state=st, seen=time.monotonic(), last_seq=last, new=True)
            peer["state"], peer["seen"] = st, time.monotonic()
            top = peer["last_seq"]
            for ev in st.get("ev", []):
                sq = ev.get("seq", 0)
                if sq > peer["last_seq"]:
                    top = max(top, sq)
                    to = ev.get("to")
                    if to in (None, "*", "arb", self.iid):
                        self.inbox.append((iid, ev))
            peer["last_seq"] = top
        arrived = [iid for iid, pr in self.peers.items() if pr.pop("new", False)]
        gone = [iid for iid in list(self.peers) if iid not in found]
        for iid in gone:
            del self.peers[iid]
        return arrived, gone

    def close(self):
        try:
            os.remove(self.path)
        except OSError:
            pass
