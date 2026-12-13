"""Isolation des tests : à importer avant h13ris_pets.

Les tests n'utilisent jamais tes vrais réglages, ton vrai village, ton journal d'erreurs ni la liaison
avec des démons qui tournent déjà sur ta machine : tout va dans un dossier temporaire jetable."""
import atexit
import os
import shutil
import tempfile

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
ROOT = tempfile.mkdtemp(prefix="h13ris_test_")
os.environ["H13RIS_SETTINGS_DIR"] = os.path.join(ROOT, "reglages")
os.environ["H13RIS_DATA_DIR"] = os.path.join(ROOT, "donnees")
tempfile.tempdir = ROOT                         # dossier de liaison entre instances (h13ris_pets/)
atexit.register(shutil.rmtree, ROOT, True)
