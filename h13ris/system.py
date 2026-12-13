"""Intégration système : démarrage auto, plein écran, batterie, fenêtres, données, journal d'erreurs."""
import os
import sys
import tempfile
import time

from PyQt6.QtCore import QSettings
from PyQt6.QtGui import QGuiApplication

from .config import APP_VERSION


# --------------------------------------------------------------------------- #
# Démarrage automatique (Windows : clé Run de l'utilisateur, pas besoin d'admin)
# --------------------------------------------------------------------------- #
RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"
RUN_NAME = "H13risPets"
# script de lancement (h13ris_pets.py, à côté du paquet h13ris/)
ENTRY_SCRIPT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "h13ris_pets.py")


def autostart_command():
    if getattr(sys, "frozen", False):                 # exe PyInstaller
        return '"%s"' % sys.executable
    exe = sys.executable
    pyw = os.path.join(os.path.dirname(exe), "pythonw.exe")
    if os.path.exists(pyw):                            # pas de console au démarrage
        exe = pyw
    return '"%s" "%s"' % (exe, ENTRY_SCRIPT)


def autostart_get():
    if sys.platform != "win32":
        return False
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY) as k:
            winreg.QueryValueEx(k, RUN_NAME)
            return True
    except OSError:
        return False


def autostart_set(on):
    if sys.platform != "win32":
        return False
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY, 0, winreg.KEY_SET_VALUE) as k:
            if on:
                winreg.SetValueEx(k, RUN_NAME, 0, winreg.REG_SZ, autostart_command())
            else:
                try:
                    winreg.DeleteValue(k, RUN_NAME)
                except FileNotFoundError:
                    pass
        return True
    except OSError:
        return False


def foreground_is_fullscreen():
    """Windows : vrai si l'application au premier plan occupe tout l'écran."""
    if sys.platform != "win32":
        return False
    try:
        import ctypes
        from ctypes import wintypes as wt
        u = ctypes.windll.user32
        hwnd = u.GetForegroundWindow()
        if not hwnd:
            return False
        pid = wt.DWORD()
        u.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
        if pid.value == os.getpid():
            return False
        buf = ctypes.create_unicode_buffer(64)
        u.GetClassNameW(hwnd, buf, 64)
        if buf.value in ("WorkerW", "Progman", "Shell_TrayWnd"):
            return False
        r = wt.RECT()
        u.GetWindowRect(hwnd, ctypes.byref(r))

        class MONITORINFO(ctypes.Structure):
            _fields_ = [("cbSize", wt.DWORD), ("rcMonitor", wt.RECT),
                        ("rcWork", wt.RECT), ("dwFlags", wt.DWORD)]
        mi = MONITORINFO()
        mi.cbSize = ctypes.sizeof(mi)
        u.GetMonitorInfoW(u.MonitorFromWindow(hwnd, 2), ctypes.byref(mi))
        m = mi.rcMonitor
        return r.left <= m.left and r.top <= m.top and r.right >= m.right and r.bottom >= m.bottom
    except Exception:
        return False


def on_battery():
    """Windows : vrai sur batterie ou avec l'économiseur de batterie actif."""
    if sys.platform != "win32":
        return False
    try:
        import ctypes
        from ctypes import wintypes as wt

        class SYSTEM_POWER_STATUS(ctypes.Structure):
            _fields_ = [("ACLineStatus", wt.BYTE), ("BatteryFlag", wt.BYTE),
                        ("BatteryLifePercent", wt.BYTE), ("SystemStatusFlag", wt.BYTE),
                        ("BatteryLifeTime", wt.DWORD), ("BatteryFullLifeTime", wt.DWORD)]
        ps = SYSTEM_POWER_STATUS()
        if not ctypes.windll.kernel32.GetSystemPowerStatus(ctypes.byref(ps)):
            return False
        return ps.ACLineStatus == 0 or ps.SystemStatusFlag == 1
    except Exception:
        return False


def input_idle_seconds():
    """Windows : secondes depuis la dernière touche ou souris (None ailleurs)."""
    if sys.platform != "win32":
        return None
    try:
        import ctypes
        from ctypes import wintypes as wt

        class LASTINPUTINFO(ctypes.Structure):
            _fields_ = [("cbSize", wt.UINT), ("dwTime", wt.DWORD)]
        li = LASTINPUTINFO()
        li.cbSize = ctypes.sizeof(li)
        if not ctypes.windll.user32.GetLastInputInfo(ctypes.byref(li)):
            return None
        return ((ctypes.windll.kernel32.GetTickCount() - li.dwTime) & 0xFFFFFFFF) / 1000.0
    except Exception:
        return None


def window_rects():
    """Windows : fenêtres visibles des autres applications, de la plus haute (ordre Z) à la plus basse.

    Renvoie [(hwnd, gauche, haut, droite, bas), ...] en coordonnées Qt (pixels logiques)."""
    if sys.platform != "win32":
        return []
    try:
        import ctypes
        from ctypes import wintypes as wt
        u, dwm = ctypes.windll.user32, ctypes.windll.dwmapi
        me = os.getpid()
        raw = []
        proc_t = ctypes.WINFUNCTYPE(wt.BOOL, wt.HWND, wt.LPARAM)

        def cb(hwnd, _):
            try:
                if not u.IsWindowVisible(hwnd) or u.IsIconic(hwnd) or u.IsZoomed(hwnd):
                    return True
                if u.GetWindowTextLengthW(hwnd) == 0 or u.GetWindowLongW(hwnd, -20) & 0x80:   # WS_EX_TOOLWINDOW
                    return True
                cloaked = ctypes.c_int(0)                     # fenêtres UWP cachées / autres bureaux
                dwm.DwmGetWindowAttribute(hwnd, 14, ctypes.byref(cloaked), 4)
                if cloaked.value:
                    return True
                pid = wt.DWORD()
                u.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
                if pid.value == me:
                    return True
                r = wt.RECT()                                 # sans les bordures invisibles de Windows 10/11
                if dwm.DwmGetWindowAttribute(hwnd, 9, ctypes.byref(r), ctypes.sizeof(r)) != 0:
                    u.GetWindowRect(hwnd, ctypes.byref(r))
                if r.right - r.left > 40 and r.bottom - r.top > 40:
                    raw.append((int(hwnd or 0), r.left, r.top, r.right, r.bottom))
            except Exception:
                pass
            return len(raw) < 40

        u.EnumWindows(proc_t(cb), 0)
    except Exception:
        return []
    # pixels physiques -> pixels logiques de Qt (l'origine de chaque écran est conservée)
    scr = []
    for s in QGuiApplication.screens():
        g, k = s.geometry(), s.devicePixelRatio() or 1.0
        scr.append((g.x(), g.y(), g.width() * k, g.height() * k, k))

    def logical(x, y):
        for ox, oy, nw, nh, k in scr:
            if ox <= x < ox + nw and oy <= y < oy + nh:
                return ox + (x - ox) / k, oy + (y - oy) / k
        return float(x), float(y)

    out = []
    for hwnd, l, t, r, b in raw:
        lx, ty = logical(l, t)
        rx, by = logical(max(l, r - 1), max(t, b - 1))
        out.append((hwnd, lx, ty, rx + 1, by + 1))
    return out


def app_settings():
    """Réglages et village (registre sous Windows). H13RIS_SETTINGS_DIR : fichier .ini à part (tests)."""
    d = os.environ.get("H13RIS_SETTINGS_DIR")
    if d:
        os.makedirs(d, exist_ok=True)
        return QSettings(os.path.join(d, "DesktopPets.ini"), QSettings.Format.IniFormat)
    return QSettings("H13ris", "DesktopPets")


# --------------------------------------------------------------------------- #
# Dossier de données (journal d'erreurs, sauvegardes du village)
# --------------------------------------------------------------------------- #
LOG_MAX = 256 * 1024       # taille max du journal avant rotation
LOG_KEEP = 3               # anciens journaux conservés


def data_dir():
    base = os.environ.get("H13RIS_DATA_DIR")
    if not base:
        if sys.platform == "win32":
            base = os.path.join(os.environ.get("APPDATA") or os.path.expanduser("~"), "H13risDesktopPets")
        else:
            base = os.path.join(os.environ.get("XDG_DATA_HOME") or os.path.expanduser("~/.local/share"),
                                "H13risDesktopPets")
    try:
        os.makedirs(base, exist_ok=True)
    except OSError:
        base = os.path.join(tempfile.gettempdir(), "H13risDesktopPets")
        os.makedirs(base, exist_ok=True)
    return base


class ErrorLog:
    """Journal d'erreurs : toute exception non rattrapée est écrite (sans faire planter les pets).

    Une même erreur qui se répète à chaque image n'est écrite qu'une fois par minute."""

    def __init__(self, path=None):
        self._path = path
        self.seen = {}
        self.count = 0
        self._prev_hook = None

    @property
    def path(self):
        if self._path is None:
            self._path = os.path.join(data_dir(), "erreurs.log")
        return self._path

    def write(self, text):
        p = self.path
        try:
            if os.path.exists(p) and os.path.getsize(p) > LOG_MAX:
                for i in range(LOG_KEEP, 1, -1):
                    if os.path.exists("%s.%d" % (p, i - 1)):
                        os.replace("%s.%d" % (p, i - 1), "%s.%d" % (p, i))
                os.replace(p, p + ".1")
            with open(p, "a", encoding="utf-8") as f:
                f.write(text if text.endswith("\n") else text + "\n")
        except OSError:
            pass

    def info(self, msg):
        self.write("%s  INFO  %s" % (time.strftime("%Y-%m-%d %H:%M:%S"), msg))

    def exception(self, etype, value, tb, where=""):
        import traceback
        lines = traceback.format_exception(etype, value, tb)
        key = "".join(lines[-3:])
        now = time.monotonic()
        last = self.seen.get(key)
        self.count += 1
        if last is not None and now - last[0] < 60:
            last[1] += 1
            return
        repeats = last[1] if last else 0
        self.seen[key] = [now, 0]
        head = "%s  ERREUR%s (v%s)%s" % (time.strftime("%Y-%m-%d %H:%M:%S"), " " + where if where else "",
                                         APP_VERSION,
                                         "  [+%d répétitions]" % repeats if repeats else "")
        self.write(head + "\n" + "".join(lines))

    def hook(self, etype, value, tb):
        if issubclass(etype, KeyboardInterrupt):
            return (self._prev_hook or sys.__excepthook__)(etype, value, tb)
        self.exception(etype, value, tb)
        try:                                                  # garder une trace en console aussi
            sys.__excepthook__(etype, value, tb)
        except Exception:
            pass

    def install(self):
        self._prev_hook = sys.excepthook
        sys.excepthook = self.hook                            # PyQt6 ne plante plus sur une erreur de slot
        try:
            import threading
            threading.excepthook = lambda a: self.exception(a.exc_type, a.exc_value, a.exc_traceback, "(thread)")
        except Exception:
            pass
        return self

    def tail(self, n=40):
        try:
            with open(self.path, encoding="utf-8", errors="replace") as f:
                return f.readlines()[-n:]
        except OSError:
            return []


ERRORS = ErrorLog()                                          # installé par main()
