<!-- ============================================================== -->
<!--  H13ris Desktop Pets  ·  design system: Hi3ris "Intercept"     -->
<!--  bg #0c0c0a · text #ece8de · acc #f4d03f (gold) · #ff6b3d      -->
<!--  type: Space Grotesk / JetBrains Mono · theme: specimen dossier -->
<!-- ============================================================== -->

<div align="center">

<img src="https://readme-typing-svg.demolab.com?font=JetBrains+Mono&weight=600&size=26&pause=1200&color=F4D03F&center=true&vCenter=true&width=680&height=55&lines=H13ris+Desktop+Pets;specimens%3A+Hybris+%26+Iblis;two+demons+live+on+your+desktop" alt="H13ris Desktop Pets" />

<p><img src="docs/gif_duo.gif" alt="Hybris and Iblis: high five and dance" width="640"></p>

![Python](https://img.shields.io/badge/Python-0c0c0a?style=flat-square&logo=python&logoColor=f4d03f)
![PyQt6](https://img.shields.io/badge/PyQt6-0c0c0a?style=flat-square&logo=qt&logoColor=f4d03f)
![Platform](https://img.shields.io/badge/PLATFORM-Windows-0c0c0a?style=flat-square&logo=windows&logoColor=ece8de&labelColor=0c0c0a&color=8a877d)
![Single file](https://img.shields.io/badge/1_FILE-vector_drawn-0c0c0a?style=flat-square&labelColor=0c0c0a&color=ff6b3d)
[![Release](https://img.shields.io/github/v/release/hi3ris/H13ris-Desktop-Pets?style=flat-square&labelColor=0c0c0a&color=f4d03f)](https://github.com/hi3ris/H13ris-Desktop-Pets/releases)
![License](https://img.shields.io/badge/LICENSE-MIT-0c0c0a?style=flat-square&labelColor=0c0c0a&color=f4d03f)

</div>

```
┌─[ SPECIMEN DOSSIER ]─────────────────────────────────────────┐
│ SPECIMEN 01 :  HYBRIS  (bleu)   ·  hubris demon              │
│ SPECIMEN 02 :  IBLIS   (rouge)  ·  the whisperer            │
│ HABITAT     :  Windows desktop  ·  all monitors             │
│ BEHAVIOUR   :  walk · race · pillow-fight · fly · raise a   │
│                family · hunt intruders · host K-pop idols   │
│ CONTAINMENT :  1 Python file · 0 open ports · MIT           │
└───────────────────────────────────────────────────────────────┘
```

**English** · Two tiny demons that live on your Windows desktop, across all your monitors.
They chat, race, fight with pillows, open treasure chests and fly; run the script twice
and the first pair hunts the intruders. Fictional K-pop idol groups drop by for a fan meeting
(screams, selfies, autographs, fainting fans, a synchronized dance) — or design your own group. On the main screen they raise a family: eggs,
school and homework on your real clock, mischief and scolding, courtship, weddings under
a flower arch, grandchildren, old age and a farewell to the moon — everything saved
between sessions, with a demo mode that plays a whole life in eight minutes.
Pure Python (PyQt6), vector-drawn, no open port, MIT. Its only network use is an optional HTTPS check of `feed.json` on GitHub every 6 h (update notice, sponsored messages).

```bat
pip install PyQt6
pythonw h13ris_pets.py
```

Prefer a single `.exe`? Grab it from the [Releases](https://github.com/hi3ris/H13ris-Desktop-Pets/releases)
page (Windows may show a SmartScreen warning for unsigned apps: *More info → Run anyway*).
Right-click a demon for the menu. On a laptop, **Eco mode** (⚙ Réglages → 🍃 Mode éco) halves the frame rate,
caps particles and lets the duo nap while you're away; by default it turns on by itself on battery.
New: **total war** (berserk free-for-all), treats and a ball to throw, walking on top of your windows,
rotating village backups with export/import, and an error log. The documentation below is in French.

---

Deux petits démons tout ronds qui vivent sur ton bureau Windows, sur tous tes écrans.
Pur Python (PyQt6), zéro port ouvert. Seul accès réseau : la lecture de `feed.json` sur GitHub toutes les 6 h (désactivable).

## `▚` Installation

```bat
pip install PyQt6
pythonw h13ris_pets.py
```

Ou l'exécutable `H13risDesktopPets.exe` des [Releases](https://github.com/hi3ris/H13ris-Desktop-Pets/releases),
sans rien installer (Windows peut afficher un avertissement SmartScreen : *Informations
complémentaires → Exécuter quand même*).

`activer_demarrage.bat` active le lancement automatique au démarrage de Windows
(décochable dans le menu, ou `python h13ris_pets.py --autostart off`).

Clic droit sur un démon (ou sur l'icône près de l'horloge) ouvre le menu.

## `▚` Le duo

Hybris (bleu) et Iblis (rouge) marchent, dorment, discutent, se chamaillent,
font la course, se portent, dansent, prennent des photos et se livrent des
batailles de polochons — selon leur énergie, leur ennui et leur complicité.
Ils passent d'un écran à l'autre : chute vers un écran plus bas, saut vers un
écran plus haut, tunnel vers un écran inaccessible à pied.

<p align="center"><img src="docs/gif_polochons.gif" alt="Bataille de polochons" width="720"></p>

## `▚` Coffres, objets et vol

Des coffres apparaissent sur les écrans : blaster Nerf, marteau-jouet,
BlueShield, potions (sang, vitesse, invisibilité, vol), trottinette, peau de
banane, fumigène, jetpack, ballon, fusée.

<p align="center"><img src="docs/gif_vol.gif" alt="Jetpack et potion de vol" width="640"></p>

![Objets et modes de vol](docs/apercu_vol.png)

## `▚` Mode chasse

Lance le script une deuxième fois : la première instance devient *la Garde* et
traque les intrus ; chaque instance suivante est un duo d'intrus qui fuit, se
camoufle, creuse, s'envole ou tient tête quand il est armé. Les instances se
parlent par de petits fichiers JSON dans le dossier temporaire — pas de réseau.

<p align="center"><img src="docs/gif_chasse.gif" alt="La Garde contre les intrus" width="760"></p>

![Mode chasse](docs/apercu_chasse.png)

## `▚` Vie de famille et de communauté

Sur l'écran principal : une maison, un bureau, une école. Quand la complicité
est haute, un œuf éclot. Chaque habitant a une couleur héritée, deux traits de
caractère, des besoins et des relations. La journée suit la vraie horloge :
école en semaine, devoirs à 15h30 (les parents aident, la note monte de F à A),
repas, travail des adultes, coucher échelonné. Les enfants jouent, se
chamaillent, font des bêtises et se font gronder. Les adultes se font la cour,
se marient sous l'arche fleurie, ont des enfants ; des visiteurs du village
arrivent avec leur valise. Les âges se comptent en heures d'activité :
bébé → enfant → ado → adulte → aîné, puis départ « vers la lune », tombe fleurie
et deuil. Tout est sauvegardé ; le livre de famille (HTML) raconte la
chronique, l'arbre et le mémorial.

| École et devoirs | Bêtise et gronderie |
| :---: | :---: |
| ![École et devoirs](docs/gif_ecole.gif) | ![Boule de neige et coin](docs/gif_betise.gif) |
| **Anniversaire** | **Mariage** |
| ![Anniversaire](docs/gif_anniversaire.gif) | ![Mariage sous l'arche](docs/gif_mariage.gif) |

![Étapes de vie, poses et décor du village](docs/apercu_vie.png)

**Mode démo** : une vie entière du village en huit minutes, sans toucher à la
vraie famille.

## `▚` Fan meeting

Un groupe d'idoles **fictif** débarque avec sa banderole — NOVA 7 (7 garçons) ou LUMI
(5 filles) — et tout le village devient fan : cris, lightsticks aux couleurs du groupe,
photos, selfies, autographes, cadeaux, cœurs avec les doigts, évanouissements (un autre
fan vient réveiller la victime), larmes de joie, fanchant avec les noms des membres,
chorégraphie synchronisée, adieux déchirants. Chaque membre se reconnaît à sa coiffure,
sa couleur de cheveux, son accessoire, sa tenue, son rôle et sa pose signature.
« Créer un groupe… » permet d'inventer le sien. Visites surprises de temps en temps
(désactivables dans les réglages).

<p align="center"><img src="docs/gif_fanmeeting.gif" alt="Fan meeting NOVA 7" width="820"></p>

| LUMI en visite | Les membres et leurs poses |
| :---: | :---: |
| ![LUMI](docs/gif_fanmeeting_lumi.gif) | ![Membres et poses](docs/apercu_idoles.png) |

## `▚` Guerre totale (berserk)

**💥 Guerre totale (berserk)** dans le menu : Hybris, Iblis et tout le village passent en mode
berserk (aura de rage, vapeur) et se battent **tous contre tous, sans quartier**, façon dessin animé :
corps à corps, tirs et salves en cloche, onde de choc quand ils sont encerclés, vengeance contre
le dernier qui les a frappés, armes larguées de temps en temps. Le dernier debout gagne la manche,
tout le monde se relève et ça repart ; le score est dans l'infobulle de l'icône. Les bébés dorment
à l'abri. Décocher = armistice (câlin, puis la vie du village reprend).

## `▚` Jouets : friandises et balle

**🎭 Interactions** : *Donner une friandise* (elle tombe du curseur), *Pluie de friandises*,
*Lancer la balle*. Ils courent manger (la faim remonte), et jouent au foot avec la balle ;
tu peux attraper la balle à la souris et la relancer, ils foncent dessus.

## `▚` Sur le haut des fenêtres

Sous Windows, le bord haut de tes fenêtres ouvertes devient une plateforme : les démons sautent
dessus, se laissent transporter quand tu déplaces la fenêtre, et tombent quand tu la fermes ou la
réduis. Seule la partie visible du bord compte (une fenêtre posée par-dessus la coupe).
Désactivable : **⚙ Réglages → 🪟 Marcher sur le haut des fenêtres**.

## `▚` Sauvegardes et journal d'erreurs

**⚙ Réglages → 💾 Sauvegardes du village** : une copie est faite toutes les 6 h (les 10 dernières
sont gardées), *Sauvegarder maintenant*, *Exporter le village…* (un fichier `.json` à garder ou à
copier sur un autre PC), *Importer un village…*, *Restaurer une sauvegarde*. Avant un import, le
village actuel est sauvegardé.

**📝 Journal d'erreurs** : si quelque chose plante, l'erreur est notée dans `erreurs.log` et les
démons continuent de vivre. Tout est dans `%APPDATA%\H13risDesktopPets`.

## `▚` Menu et réglages

![Menu](docs/apercu_menu.png)

Humeur du duo (calme / normal / chaotique), rythme de vie du village (court /
normal / long), mode chasse, décor, départs vers la lune, notifications,
démarrage automatique. Les démons se cachent tout seuls quand une application
passe en plein écran et ne volent jamais le focus.

## `▚` Mode éco

**⚙ Réglages → 🍃 Mode éco** : *Désactivé*, *Toujours activé* ou *Automatique — sur batterie*
(par défaut : il s'allume tout seul quand le portable passe sur batterie ou en économiseur de batterie).

- 15 images/s au lieu de 30, 4 au lieu de 10 quand tout le monde dort ;
- 6 images/s quand personne n'a touché au clavier ni à la souris depuis 3 min ;
- après 10 min d'absence le duo fait la sieste, et se réveille à ton retour (« Te revoilà ! ») ;
- moitié moins de particules (cœurs, étincelles, fumée), 24 au plus par démon ;
- instance seule : son état est écrit sur le disque 2 fois/s au lieu de 12 ;
- pas de visite surprise d'idoles (le fan meeting reste disponible depuis le menu).

Mesuré sur 20 s (rendu logiciel, hors Windows) : ~11 % de CPU sans éco, ~6 % en éco, ~2 % quand tu t'absentes.
La simulation avance au même rythme : seules les images sont plus espacées.

## `▚` Mises à jour, annonces et messages sponsorisés

Le programme lit [`feed.json`](feed.json) (HTTPS, toutes les 6 h, désactivable dans ⚙ Réglages) :

- `version` : si elle est plus récente que celle installée, Hybris prévient
  (« Psst ! Mise à jour dispo ») et **⬆ Mettre à jour** apparaît en haut du menu ; le clic ouvre `page`
  (par défaut la dernière release). Rien n'est téléchargé ni exécuté automatiquement.
- `ads` : messages courts glissés dans les bulles toutes les `ad_every_min` minutes ;
  un clic sur le démon qui parle ouvre le lien (liens `https://` uniquement ; désactivables).
- `announce` : un message dit une seule fois (changer `id` pour en publier un nouveau).

**Publier une mise à jour** : rien à faire, chaque changement du programme qui arrive sur `main` crée
une release avec le `.exe` dès que le build a réussi. Le dernier chiffre monte tout seul
(5.2.0 → 5.2.1) ; pour choisir le numéro, monter `APP_VERSION` dans `h13ris/config.py`.

**Prévenir les utilisateurs** : une release seule n'affiche rien chez eux. Pour l'annoncer, monter
`APP_VERSION`, attendre la release, puis mettre la même `version` dans `feed.json`.

**À propos** (menu ℹ) : créé par H13ris — [ramses.dagban.tg](https://ramses.dagban.tg).

## `▚` Tests

Simulations accélérées, sans affichage (`QT_QPA_PLATFORM=offscreen`). Ils tournent sur GitHub
à chaque push (workflow **Tests**). Chaque test utilise des réglages, un village et un dossier de
liaison jetables (`tests/isolate.py`) : lancer les tests ne touche jamais à ton vrai village.

```bash
python tests/run_all.py        # tous, en parallèle (code de sortie 1 si un test échoue)
python tests/run_all.py eco v4 # seulement certains
python tests/test_extras.py    # guerre totale, balle, friandises, fenêtres, sauvegardes, journal
python tests/test_life.py      # cycle de vie complet : école, devoirs, bêtises, mariage, départ
python tests/test_natural.py   # une journée réelle du village
python tests/test_demo.py      # mode démo de bout en bout
python tests/test_online.py    # flux simulé : annonce de mise à jour, messages, à propos
python tests/test_fanmeet.py   # fan meeting : chaque groupe, groupe perso, interruptions
python tests/test_release.py   # choix du numéro de la release automatique
python tests/test_eco.py       # mode éco : images/s, particules, sieste, liaison, réglage
python tests/test_v3.py        # duos, coffres, chasse entre trois instances
python tests/test_v4.py        # vol et intrus armés
python tests/render_life.py    # régénère docs/apercu_vie.png
python tests/make_gifs.py      # régénère les GIF de docs/
```

## `▚` Structure

- `h13ris_pets.py` — lance l'application (à garder à côté du dossier `h13ris/`)
- `h13ris/` — le programme (PyQt6, dessin vectoriel, aucune ressource externe) :
  `config` (réglages, textes), `util`, `system` (Windows, données, journal d'erreurs), `terrain`,
  `pet`, `person`, `overlays`, `link`, `family`, `backups`, `fanmeet`, `online`, `toys`, `war`,
  `world` (boucle, menu, `main`)
- `docs/` — aperçus, GIF, icône et les deux notes de recherche qui ont guidé le design
  (mascottes mignonnes, vie de famille simulée)
- `tests/` — simulations et générateurs d'aperçus
- `.github/workflows/build-exe.yml` — compile le `.exe` (PyInstaller) à chaque push et le publie en release sur `main`
- `.github/workflows/tests.yml` — lance les tests à chaque push

<div align="center">

<br/>

`⟨ Hi3ris // Intercept ⟩`  ·  Licence MIT  ·  [ramses.dagban.tg](https://ramses.dagban.tg)

</div>
