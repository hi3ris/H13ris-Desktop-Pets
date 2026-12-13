"""Lance tous les tests (tests/test_*.py), chacun dans son propre processus, sans écran.

    python tests/run_all.py            # tout (en parallèle)
    python tests/run_all.py eco v4     # seulement test_eco.py et test_v4.py
    python tests/run_all.py -j 1       # un par un
Chaque test a ses propres réglages, son village et son dossier de liaison (voir isolate.py) :
ils ne touchent jamais tes vrais démons et peuvent tourner en même temps.
Code de sortie 1 si un test échoue (ou dépasse le délai).
"""
import concurrent.futures as cf
import glob
import os
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
TIMEOUT = int(os.environ.get("TEST_TIMEOUT", "900"))


def run_one(path):
    env = dict(os.environ, QT_QPA_PLATFORM="offscreen", PYTHONIOENCODING="utf-8")
    t0 = time.time()
    try:
        r = subprocess.run([sys.executable, path], env=env, capture_output=True, text=True,
                           encoding="utf-8", errors="replace", timeout=TIMEOUT)
        ok, out = r.returncode == 0, r.stdout + r.stderr
    except subprocess.TimeoutExpired as e:
        out = e.stdout.decode("utf-8", "replace") if isinstance(e.stdout, bytes) else (e.stdout or "")
        ok, out = False, "DÉLAI DÉPASSÉ (%d s)\n%s" % (TIMEOUT, out)
    return os.path.basename(path), ok, time.time() - t0, out


def main(argv):
    jobs = os.cpu_count() or 2
    if "-j" in argv:
        i = argv.index("-j")
        jobs = int(argv[i + 1])
        argv = argv[:i] + argv[i + 2:]
    files = sorted(glob.glob(os.path.join(HERE, "test_*.py")))
    if argv:
        files = [f for f in files if any(os.path.basename(f) in ("test_%s.py" % a, a) for a in argv)]
    # les plus longs d'abord
    files.sort(key=lambda f: 0 if "natural" in f else 1)
    failed = []
    with cf.ThreadPoolExecutor(max_workers=max(1, jobs)) as ex:
        for name, ok, dur, out in ex.map(run_one, files):
            print("%s %-22s %6.1f s" % ("OK   " if ok else "ÉCHEC", name, dur), flush=True)
            if not ok:
                failed.append(name)
                lines = [ln for ln in out.strip().splitlines() if "does not support raise" not in ln]
                print("\n".join("    " + ln for ln in lines[-40:]), flush=True)
    print("\n%d/%d tests passent%s" % (len(files) - len(failed), len(files),
                                       (" — échecs : " + ", ".join(failed)) if failed else ""))
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
