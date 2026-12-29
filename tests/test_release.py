"""Choix de la version publiée automatiquement (.github/release_version.py), dans un dépôt jetable."""
import os
import subprocess
import sys
import tempfile

SCRIPT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), ".github", "release_version.py")

with tempfile.TemporaryDirectory() as repo:
    def git(*args):
        subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", "-c", "commit.gpgsign=false",
                        "-c", "tag.gpgsign=false", *args], cwd=repo, check=True, capture_output=True)

    def write(path, text):
        path = os.path.join(repo, path)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            f.write(text)

    def commit():
        git("add", "-A")
        git("commit", "-m", "x")

    def app(version, extra=""):
        write("h13ris/config.py", '# é\nAPP_VERSION = "%s"\n%s' % (version, extra))
        commit()

    def pick():
        r = subprocess.run([sys.executable, SCRIPT], cwd=repo, capture_output=True, text=True, check=True)
        out = r.stdout.strip()
        with open(os.path.join(repo, "h13ris/config.py"), encoding="utf-8") as f:
            stamped = 'APP_VERSION = "%s"' % out in f.read()
        assert stamped or not out, "version non écrite dans config.py"
        git("checkout", "--", ".")
        return out

    git("init", "-q")
    app("5.2.0")
    assert pick() == "5.2.0"                      # aucune release encore
    git("tag", "v5.2.0")
    assert pick() == ""                           # déjà publié
    write("tests/a.py", "x = 1\n")
    commit()
    assert pick() == ""                           # seul un test a changé
    app("5.2.0", "A = 1\n")
    assert pick() == "5.2.1"                      # code changé, version non montée
    git("tag", "v5.2.9")
    app("5.2.0", "A = 2\n")
    assert pick() == "5.2.10"                     # tri numérique, pas alphabétique
    app("5.3.0")
    assert pick() == "5.3.0"                      # version montée à la main
    git("tag", "v5.3.0")
    git("checkout", "-q", "HEAD~1")
    assert pick() == ""                           # vieux build relancé

print("release OK")
