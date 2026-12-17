#!/usr/bin/env python3
"""
H13ris Desktop Pets — Hybris & Iblis
Deux petits démons tout ronds qui vivent sur ton bureau, sur TOUS tes écrans.

Installation :  pip install PyQt6
Lancement    :  pythonw h13ris_pets.py        (pythonw = pas de console)
Démarrage auto (Windows) : activé au premier lancement, décochable dans le menu.
                           En ligne de commande : --autostart on | off

MULTI-ÉCRANS
  Chaque écran est un sol. Ils marchent d'un écran à l'autre, tombent sur un
  écran plus bas, sautent sur un écran plus haut, et creusent un tunnel pour
  rejoindre un écran qui n'est pas accessible à pied.

INTERACTIONS DU DUO
  Discussion, check, course-poursuite, bousculade, bataille de polochons,
  cache-cache, portage (l'un grimpe sur l'autre), course, photo, danse,
  partage de potion... Choisies selon leur énergie, leur ennui et leur
  complicité (visibles dans le menu « État »).

COFFRES ET OBJETS (semés sur les écrans, ou via le menu « Semer » / « Donner »)
  Blaster Nerf, marteau-jouet, BlueShield, potion de sang, potion de vitesse,
  potion d'invisibilité, trottinette, peau de banane, fumigène, et pour voler :
  potion de vol (ailes), jetpack, ballon, fusée.

VIE DE FAMILLE ET DE COMMUNAUTÉ (menu « Famille & village »)
  Le village vit sur l'écran principal : une maison, un bureau, une école.
  Hybris et Iblis sont les fondateurs, immortels ; quand leur complicité est
  haute, un œuf apparaît, couve, éclot. Chaque habitant a une couleur héritée,
  deux traits de caractère (espiègle, sage, gourmand, timide, sportif, rêveur,
  grognon, sociable, curieux, artiste), des besoins (énergie, faim, fun, lien)
  et des relations. Les âges se comptent en heures d'activité (application
  ouverte) : bébé → enfant → ado → adulte → aîné, une vie ≈ une semaine de
  bureau (réglable : rythme court / normal / long).
  La journée suit ta vraie horloge : école en semaine (8h-15h), devoirs à
  15h30 (les parents viennent aider, la note progresse F → A), goûter, repas,
  travail des adultes au bureau (ordinateur), coucher des petits à 20h30, des
  ados à 21h30, des adultes à 23h. Les enfants jouent, se chamaillent, font
  des bêtises (gribouillis, chapardage, réveil des dormeurs, boules de neige,
  école buissonnière) et se font gronder : coin, obéissance qui monte.
  Les adultes célibataires se font la cour (compliments, fleur, danse, balade),
  demandent en mariage (refus possible), et tout le village se rassemble pour
  la noce sous l'arche fleurie ; des visiteurs du village arrivent avec leur
  valise pour se marier ici. Les couples ont des œufs (génération 2, 3...).
  Anniversaires avec gâteau à chaque étape, fêtes du village (calendrier ou
  menu), histoires des aînés aux petits. Les aînés font leurs adieux entourés
  des leurs puis « partent vers la lune » ; une tombe fleurie reste, la famille
  porte le deuil. Tout est sauvegardé ; le « livre de famille » (HTML) raconte
  la chronique, l'arbre et le mémorial. Jusqu'à 8 habitants.
  Mode démo (menu) : une vie entière en huit minutes, sans toucher à la vraie
  famille, pour tout voir d'un coup.

FAN MEETING (menu « 🎤 Fan meeting », ou visite surprise de temps en temps)
  Un groupe d'idoles FICTIF débarque avec sa banderole : NOVA 7 (7 garçons) ou
  LUMI (5 filles), chaque membre reconnaissable à sa coiffure, sa couleur de
  cheveux, son accessoire, sa tenue, son rôle et sa pose signature. Les démons
  et tout le village deviennent des fans surexcités : cris, lightsticks aux
  couleurs du groupe, photos, selfies, autographes, cadeaux, cœurs avec les
  doigts, évanouissements (un autre fan vient les réveiller), larmes de joie,
  fanchant avec le nom des membres, chorégraphie synchronisée, adieux déchirants.
  « Créer un groupe… » : ton propre groupe (nom, fandom, couleur, membres).

MODE CHASSE (lance le script plusieurs fois !)
  La première instance devient la Garde : ses deux démons s'allient pour
  traquer et éliminer les intrus. Chaque instance suivante est un duo d'intrus
  qui sait qu'il est pris en chasse : il file vers le point le plus sûr, saute
  par-dessus les gardes, creuse un tunnel, se camoufle, change de planque,
  cherche des coffres... et armé, il tient tête (embuscade, blaster, marteau),
  ou s'envole et bombarde depuis le ciel. Un intrus éliminé
  devient un fantôme ; quand les deux sont éliminés, leur processus se ferme.
  Si la Garde quitte, les plus anciens intrus survivants deviennent la Garde.
  (« Mode chasse » se désactive dans le menu.)

GUERRE TOTALE (menu « 💥 Guerre totale (berserk) »)
  Tout le monde devient berserk, aura de rage, et se bat contre tout le monde,
  sans quartier : corps à corps, salves, onde de choc, vengeance, armes larguées.
  Le dernier debout gagne la manche, puis tout le monde se relève. Les bébés
  dorment à l'abri. Décoche pour l'armistice.

JOUETS (menu « 🎭 Interactions »)
  Friandises (sous le curseur ou en pluie) : ils courent les manger.
  Balle : attrape-la et lance-la à la souris, ils jouent au foot avec.

HAUTS DES FENÊTRES (Windows, réglable)
  Ils grimpent sur tes fenêtres ouvertes, voyagent avec quand tu les déplaces
  et tombent quand tu les fermes ou les réduis.

SAUVEGARDES ET JOURNAL (menu « ⚙ Réglages »)
  Copie du village toutes les 6 h (10 gardées), exporter / importer / restaurer.
  Les erreurs sont notées dans erreurs.log au lieu de faire planter les démons.
  Dossier : %APPDATA%\\H13risDesktopPets

INTERACTIONS
  - Clic gauche      : caresse (cœurs). Trop de clics d'affilée : il boude.
  - Glisser-lâcher   : tu les attrapes et tu peux les lancer (gare au tournis)
  - Clic droit       : menu complet
  - Icône système    : même menu ; double-clic pour masquer / afficher
Politesse : jamais de vol de focus ni du curseur ; ils se cachent tout seuls
quand une application passe en plein écran (Windows).

CODE
  Ce fichier lance l'application ; le code vit dans le paquet h13ris/ :
  config (réglages, textes), util, system (Windows, données, journal),
  terrain, pet, person, overlays, link, family, backups, fanmeet, online,
  toys, war, world (boucle, menu, main).
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

# tout le paquet est réexporté ici (compatibilité : `import h13ris_pets as hp` dans les tests et scripts)
from h13ris.config import *  # noqa: E402,F401,F403
from h13ris.util import *  # noqa: E402,F401,F403
from h13ris.system import *  # noqa: E402,F401,F403
from h13ris.terrain import *  # noqa: E402,F401,F403
from h13ris.pet import *  # noqa: E402,F401,F403
from h13ris.person import *  # noqa: E402,F401,F403
from h13ris.overlays import *  # noqa: E402,F401,F403
from h13ris.link import *  # noqa: E402,F401,F403
from h13ris.family import *  # noqa: E402,F401,F403
from h13ris.backups import *  # noqa: E402,F401,F403
from h13ris.fanmeet import *  # noqa: E402,F401,F403
from h13ris.online import *  # noqa: E402,F401,F403
from h13ris.toys import *  # noqa: E402,F401,F403
from h13ris.war import *  # noqa: E402,F401,F403
from h13ris.world import *  # noqa: E402,F401,F403
from h13ris import config, util, system, terrain, pet, person, overlays, link, family, backups, fanmeet, online, toys, war, world  # noqa: E402,F401

MODULES = (config, util, system, terrain, pet, person, overlays, link, family, backups, fanmeet, online, toys, war, world)

if __name__ == "__main__":
    main()  # noqa: F405
