"""Choisit la version à publier après un build sur main (appelé par build-exe.yml).

- APP_VERSION plus récente que la dernière release : on publie APP_VERSION ;
- sinon : dernière release + 1 sur le dernier chiffre (5.2.0 -> 5.2.1) ;
- rien à publier si le programme n'a pas changé depuis la dernière release,
  ou si ce commit est plus ancien qu'elle (vieux build relancé).

La version choisie est écrite dans h13ris/config.py (pour ce build seulement) et affichée ;
rien n'est affiché s'il n'y a rien à publier.
"""
import re
import subprocess
import sys

CONFIG = "h13ris/config.py"
APP_FILES = ["h13ris", "h13ris_pets.py", "requirements.txt", "docs/icon.ico"]
VERSION_RE = re.compile(r'^APP_VERSION = "(\d+)\.(\d+)\.(\d+)"', re.M)


def git(*args):
    return subprocess.run(["git", *args], capture_output=True, text=True)


def main():
    with open(CONFIG, encoding="utf-8", newline="") as f:
        source = f.read()
    found = VERSION_RE.search(source)
    if not found:
        sys.exit("APP_VERSION introuvable dans " + CONFIG)
    version = tuple(map(int, found.groups()))

    listing = git("tag", "--list", "v*")
    if listing.returncode:
        sys.exit(listing.stderr)
    tags = [tuple(map(int, m.groups())) for m in
            (re.fullmatch(r"v(\d+)\.(\d+)\.(\d+)", t) for t in listing.stdout.split()) if m]
    if tags:
        last = max(tags)
        tag = "v%d.%d.%d" % last
        if git("merge-base", "--is-ancestor", tag, "HEAD").returncode:
            print("%s n'est pas dans l'historique de ce commit : rien à publier" % tag, file=sys.stderr)
            return
        if version <= last:
            diff = git("diff", "--quiet", tag, "HEAD", "--", *APP_FILES).returncode
            if diff == 0:
                print("programme inchangé depuis %s : rien à publier" % tag, file=sys.stderr)
                return
            if diff != 1:
                sys.exit("git diff a échoué")
            version = (last[0], last[1], last[2] + 1)

    text = "%d.%d.%d" % version
    with open(CONFIG, "w", encoding="utf-8", newline="") as f:
        f.write(VERSION_RE.sub('APP_VERSION = "%s"' % text, source, count=1))
    print(text)


if __name__ == "__main__":
    # la console Windows n'est pas toujours en UTF-8
    sys.stderr.reconfigure(errors="replace")
    main()
