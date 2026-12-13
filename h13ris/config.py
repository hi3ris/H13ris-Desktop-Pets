"""Réglages, textes et constantes (aucune logique)."""

from PyQt6.QtGui import QColor


# --------------------------------------------------------------------------- #
# Réglages
# --------------------------------------------------------------------------- #
W, H = 220, 200          # taille de la fenêtre de chaque pet
GROUND = H - 14          # position des pieds dans la fenêtre
GRAVITY = 1800.0
WALK_SPEED = 62.0
RUN_SPEED = 170.0        # chasseurs
PREY_SPEED = 200.0       # fuyards (un peu plus rapides, mais ils fatiguent)
FPS_ACTIVE = 30
FPS_SLEEP = 10           # quand les deux dorment : quasi zéro CPU
# ---- Mode éco : moins de CPU, de GPU et d'écritures disque ----
ECO_MODES = {"off": "Désactivé", "auto": "Automatique — sur batterie", "on": "Toujours activé"}
DEFAULT_ECO = "auto"
ECO_FPS_ACTIVE = 15      # animation deux fois moins fréquente
ECO_FPS_SLEEP = 4
ECO_FPS_IDLE = 6         # personne devant l'écran
ECO_IDLE = 180           # s sans clavier ni souris avant de ralentir encore
ECO_DOZE = 600           # s d'absence : le duo fait la sieste
ECO_LINK_HZ = 2          # instance seule : état publié moins souvent
ECO_PARTICLES = 24       # particules max par pet
ECO_POWER_CHECK = 30.0   # s entre deux lectures de l'alimentation
SHOT = 60                # taille des fenêtres projectiles
PROP = 80                # taille des fenêtres coffres / objets
LINK_HZ = 12             # fréquence d'échange entre instances
MAX_HOP = 520            # hauteur max d'un saut vers un écran plus haut

# ---- Famille et communauté (âges en heures d'activité, application ouverte) ----
LIFE_SCALES = {"court": 0.5, "normal": 1.0, "long": 4.0}
STAGES = [("bébé", 1.5, 0.55), ("enfant", 8.0, 0.70), ("ado", 14.0, 0.85),
          ("adulte", 40.0, 1.0), ("aîné", 999.0, 0.95)]        # (nom, fin d'étape en h, taille)
LIFESPAN = (48.0, 56.0)   # heures d'activité avant le départ vers la lune (≈ une semaine de bureau)
# mode démo : une vie entière en ~8 minutes (journée en tranches, vieillissement ×400)
DEMO_DAY = [(7.2, 10), (8.6, 40), (12.6, 14), (14.0, 22), (15.6, 34), (17.5, 50), (19.6, 14), (22.0, 20), (23.6, 14)]
DEMO_AGE = 400.0
DEMO_MAX = 720.0
FAREWELL_H = 1.0          # dernière heure : les adieux
POP_MAX = 8               # habitants (fondateurs compris)
KID_MAX = 6               # compatibilité
BIRTH_BOND = 85           # complicité minimale pour un œuf des fondateurs
BIRTH_COOLDOWN = 1200     # s entre deux naissances spontanées (fondateurs)
EGG_HATCH = (35.0, 60.0)  # s d'incubation
KID_NAMES = ["Pixel", "Bit", "Nano", "Byte", "Chip", "Kilo", "Octet", "Bug", "Ping",
             "Pong", "Cookie", "Token", "Nova", "Mimi", "Hylis", "Ibri", "Hybi", "Lili",
             "Zéro", "Sudo", "Root", "Kern", "Nyx", "Lux", "Echo", "Vega", "Juno", "Rune"]
VILLAGE_NAMES = ["Ada", "Grace", "Hedy", "Linus", "Tux", "Alan", "Kali", "Zed", "Pixie",
                 "Sol", "Mika", "Neo", "Kira", "Orion", "Rune", "Vega", "Juno", "Echo",
                 "Nyx", "Lux", "Ravi", "Koffi", "Ama", "Yao", "Sena", "Efua"]
PERSONAS = ["espiègle", "sage", "gourmand", "timide", "sportif", "rêveur", "grognon",
            "sociable", "curieux", "artiste"]
# journée type (heure locale) ; le week-end : pas d'école ni de travail
ROUTINE = dict(wake=7.0, school=(8.0, 15.0), work=(9.0, 12.0, 13.5, 17.0),
               lunch=12.5, snack=16.5, dinner=19.5, homework=15.5,
               bed_kid=20.5, bed_teen=21.5, bed_adult=23.0)
HOMEWORK_MIN = (25.0, 12.0)   # minutes seul / avec un parent
KID_LINES = dict(
    hello=["Coucou !", "Areuh ?", "Papa ! Papa !", "Bonjour le monde !"],
    play=["Hihi !", "Encore !", "Attrape-moi !", "Regarde !", "Youpi !"],
    cry=["Ouiiin !", "Bouhou...", "Où vous êtes ?!", "Snif..."],
    sleep=["*bâille*", "Dodo...", "Zzz"],
    teen=["Pff.", "Trop nul.", "Je fais ce que je veux.", "Laisse-moi.", "Ok boomer."],
    parent_fetch=["Là, là...", "Je suis là.", "Viens par ici."],
    parent_play=["Guili guili !", "Qui c'est le plus mignon ?", "Attention, je t'attrape !"],
    birth=["Devine quoi ?", "Un bébé !!", "On va être parents !", "Chut, il dort."],
    welcome=["Bienvenue, %s !", "Coucou, %s !", "Il te ressemble, %s !"],
    school=["À l'école !", "Bonjour maîtresse.", "2 + 2 = ... 4 !", "Je lève la main !",
            "C'est quoi un pare-feu ?", "Récré !"],
    homework=["Devoirs...", "Je comprends rien.", "Papa, aide-moi !", "Presque fini.",
              "Les fractions, beurk."],
    homework_done=["Devoirs finis !", "J'ai tout bon !", "Fini, je peux jouer ?"],
    help=["Je t'aide.", "Regarde, c'est facile.", "Bravo, continue !"],
    mischief=["Hihi... personne ne regarde ?", "Oups.", "C'est pas moi !", "Bêtise en cours..."],
    scold=["Au coin !", "Hé ! Ça suffit.", "On ne fait pas ça.", "Va réfléchir dans le coin."],
    corner=["...", "C'est pas juste.", "Pardon...", "Je m'ennuie."],
    caught=["Zut, grillé.", "Pardon !", "C'était pour rire..."],
    grade=["J'ai eu un A !", "Un B, pas mal.", "Bof, un C.", "...un D.", "Un F. Chut."],
    work=["Je surveille le SIEM.", "Ticket fermé.", "Réunion... zzz.", "Faux positif.",
          "Pause café !", "Je patche."],
    meal=["Miam !", "À table !", "C'est bon !", "Encore des biscuits ?", "J'ai faim."],
    story=["Il était une fois un ping...", "Avant, les modems chantaient.",
           "J'ai connu Windows 95, moi.", "Écoutez bien, les petits."],
    elder=["Mes cornes me font mal.", "Doucement...", "Quelle belle journée.", "Où sont mes lunettes ?"],
    farewell=["Bientôt l'heure pour moi.", "Prenez soin de vous.", "Je veillerai depuis la lune.",
              "Ma plus belle aventure."],
    depart=["Adieu, mes chéris.", "À bientôt, là-haut.", "Je pars vers la lune."],
    mourn=["Tu nous manques.", "Snif...", "Regarde, c'est son étoile.", "Il aurait aimé ça."],
    visitor=["Bonjour, je viens du village.", "Il paraît que c'est joli ici.", "Je peux rester un peu ?"],
    court=["Tu as de belles cornes.", "On se balade ?", "Tiens, une fleur.", "Tu danses ?",
           "J'aime bien ton rire."],
    propose=["Veux-tu... m'épouser ?", "Toi et moi, pour toujours ?"],
    accept=["Oui !!", "Mille fois oui !"],
    refuse=["Pas encore...", "Laisse-moi réfléchir."],
    wedding=["Vive les mariés !", "Youpi !", "Bravo !", "Trop beau !"],
    vows=["Je patcherai tes bugs.", "Le dernier biscuit sera à toi.",
          "Je te trouverai à cache-cache.", "Je veillerai sur nos ports."],
    birthday=["Joyeux anniversaire !", "Souffle !", "Hip hip hip hourra !", "Un gâteau !"],
    sibling=["C'est à moi !", "Non, à moi !", "T'es nul.", "Maman !"],
    festival=["C'est la fête !", "On danse !", "Regarde le ciel !", "Des lanternes !"],
    hungry=["J'ai faim.", "Mon ventre gargouille."],
    lonely=["Quelqu'un veut jouer ?", "Je m'ennuie."],
)
BOOK_KINDS = dict(naissance="🥚", anniversaire="🎂", ecole="📚", betise="😈", mariage="💍",
                  visite="🎒", depart="🌙", fete="🎉", exploit="⭐", famille="💞", fanmeet="🎤")

# ---- Fan meeting : groupes d'idoles FICTIFS (aucun groupe réel) ----
HAIR_STYLES = {            # style -> (masse arrière, frange)
    "rideau": (None, "rideau"), "meche": (None, "meche"), "frange": (None, "frange"),
    "pointes": (None, "pointes"), "rase": (None, "rase"), "mulet": ("mulet", "pointes"),
    "boucles": ("boucles", "boucles"), "long": ("long", "rideau"), "carre": ("carre", "frange"),
    "couettes": ("couettes", "frange"), "queue": ("queue", "meche"), "chignon": ("chignon", "rideau"),
}
HAIR_COLORS = {"noir": "#1E1B24", "brun": "#5A3825", "chatain": "#8A5A3B", "blond": "#F2D27A",
               "platine": "#EFEDE6", "argent": "#B9C0CC", "rose": "#FF8FC2", "rouge": "#D8323C",
               "orange": "#FF8A3D", "menthe": "#7FE0C4", "bleu": "#3D6BFF", "violet": "#8E5BD9",
               "lavande": "#B9A6F2", "vert": "#3FA86B"}
IDOL_ACCS = ["aucun", "lunettes", "piercing", "casquette", "bandana", "bonnet", "oreillette",
             "noeud", "serre_tete", "grain", "pansement", "etoile"]
IDOL_OUTFITS = ["costume", "veste", "sweat", "crop", "robe"]
IDOL_ROLES = ["leader", "chant", "rap", "danse", "visual", "maknae"]
IDOL_POSES = ["point", "heart", "peace", "arms_up", "wink", "wave", "big_heart"]
SKIN_TONES = ["#FFE3CF", "#F6D2B6", "#E9BC96", "#C98E66"]
IDOL_GROUPS = {
    "nova7": dict(name="NOVA 7", fandom="Novas", hue=228, stick="etoile",
                  greet="Say the name... NOVA 7 !", chant="NO-VA SE-VEN !",
                  members=[
                      dict(name="Doha", hair="rideau", hc="noir", acc="lunettes", role="leader",
                           outfit="costume", oc="#26306B", skin=1, sig="point"),
                      dict(name="Rion", hair="meche", hc="platine", acc="oreillette", role="chant",
                           outfit="veste", oc="#F4F4F8", skin=0, sig="heart"),
                      dict(name="Seyun", hair="mulet", hc="rouge", acc="piercing", role="rap",
                           outfit="sweat", oc="#22222A", skin=2, sig="peace"),
                      dict(name="Kaen", hair="boucles", hc="brun", acc="casquette", role="danse",
                           outfit="sweat", oc="#FFC93D", skin=3, sig="arms_up"),
                      dict(name="Iseul", hair="long", hc="argent", acc="grain", role="visual",
                           outfit="costume", oc="#ECE9F7", skin=0, sig="wink"),
                      dict(name="Taeo", hair="rase", hc="bleu", acc="pansement", role="chant",
                           outfit="veste", oc="#3FA86B", skin=2, sig="wave"),
                      dict(name="Minu", hair="frange", hc="rose", acc="bonnet", role="maknae",
                           outfit="sweat", oc="#B9A6F2", skin=1, sig="big_heart"),
                  ]),
    "lumi": dict(name="LUMI", fandom="Lumies", hue=330, stick="coeur",
                 greet="Un, deux, trois... on est LUMI !", chant="LU-MI ! LU-MI !",
                 members=[
                     dict(name="Aerin", hair="carre", hc="noir", acc="serre_tete", role="leader",
                          outfit="crop", oc="#FF7FB2", skin=1, sig="point"),
                     dict(name="Nari", hair="long", hc="lavande", acc="etoile", role="chant",
                          outfit="robe", oc="#FFFFFF", skin=0, sig="heart"),
                     dict(name="Dain", hair="couettes", hc="rouge", acc="piercing", role="rap",
                          outfit="veste", oc="#22222A", skin=2, sig="peace"),
                     dict(name="Chaeon", hair="queue", hc="blond", acc="casquette", role="danse",
                          outfit="crop", oc="#7FE0C4", skin=3, sig="arms_up"),
                     dict(name="Yul", hair="chignon", hc="menthe", acc="noeud", role="maknae",
                          outfit="robe", oc="#FFB38A", skin=0, sig="big_heart"),
                 ]),
}
FAN_LINES = dict(
    notice=["C'est... C'est %s ?!", "NON. C'EST %s !!", "Je rêve ou c'est %s ?!"],
    scream=["KYAAAA !!", "AAAAAH !!", "OMG !!", "OPPAAA !!", "JE MEURS !!"],
    rush=["Attendez-moi !!", "Poussez-vous !", "Mon lightstick !!"],
    photo=["Regarde par ici !!", "Juste une photo !!", "Souriiis !"],
    photo_after=["TROP BEAU !!", "Elle est floue... ENCORE !", "Fond d'écran à vie."],
    selfie=["Un selfie ?? S'il te plaît !!", "On fait un selfie ?!"],
    selfie_after=["J'ai un selfie avec %s !!!", "Personne va me croire !!", "Je l'encadre."],
    autograph=["Tu peux signer ici ?!", "Un autographe !! S'il te plaît !"],
    autograph_after=["Je me lave plus jamais les mains.", "Il a signé !!! IL A SIGNÉ !!", "Trésor national."],
    heart=["IL M'A FAIT UN CŒUR !!", "C'était pour moi ?!", "Mon cœur..."],
    faint=["Il m'a... regardé...", "*s'évanouit*", "Trop... de... charisme..."],
    wake=["Hein ? J'ai rêvé ?", "Où je suis ?", "C'était pas un rêve ?!"],
    fan_help=["Réveille-toi !!", "Respire !!", "Tiens bon !"],
    cry=["Je vais pleurer...", "*sanglote de joie*", "C'est le plus beau jour de ma vie."],
    shy=["...b-bonjour...", "*se cache*", "J'ose pas..."],
    gift=["C'est pour toi !!", "Je l'ai fait moi-même !"],
    bye=["NOOOON restez !!", "Revenez vite !!", "On vous aime !!"],
)
IDOL_LINES = dict(
    hello=["Bonjour !", "Coucou !", "Merci d'être là !"],
    photo=["Cheese !", "Comme ça ?", "Encore une ?"],
    selfie=["Oh, bien sûr !", "Viens !", "Tu es où sur la photo ?"],
    sign=["Voilà !", "Avec un petit cœur.", "Pour toi !"],
    heart=["Saranghae !", "Pour toi !", "♥"],
    comfort=["Ne pleure pas !", "Merci, vraiment.", "Hé, ça va aller !"],
    shy=["Salut toi !", "N'aie pas peur !"],
    gift=["Merci !! Je le garde !", "Trop mignon !!"],
    bye=["Merci ! On vous aime !", "À bientôt !", "Prenez soin de vous !"],
)

# Humeurs : fréquence des duos, délai mini entre deux bulles spontanées (s),
# délai mini entre deux batailles automatiques (s, None = jamais)
MODES = {
    "calme":  dict(duo=0.12, bubble=240, war=None, label="Calme"),
    "normal": dict(duo=0.30, bubble=90, war=900, label="Normal"),
    "chaos":  dict(duo=0.55, bubble=25, war=120, label="Chaotique"),
}
DEFAULT_MODE = "normal"

SKINS = {
    "Hybris": dict(body=(235, 0.46, 0.44), belly=(235, 0.50, 0.58),
                   horn="#F6DB8C", horn_line="#C99F45", tail_tip="heart",
                   horn_shape="crescent", blush="#FF9ECF",
                   iris_top="#141338", iris_bot="#58E1FF", mark="H"),
    "Iblis":  dict(body=(354, 0.74, 0.63), belly=(354, 0.85, 0.75),
                   horn="#FFE6D8", horn_line="#D99585", tail_tip="drop",
                   horn_shape="bump", blush="#E0305F",
                   iris_top="#3D0B1C", iris_bot="#FFB547", mark="13"),
}
INK = QColor("#241733")      # traits du visage (jamais du noir pur)

ITEMS = {
    "blaster":          dict(label="Blaster Nerf", kind="weapon", uses=6, w=3),
    "marteau":          dict(label="Marteau-jouet", kind="weapon", uses=8, w=3),
    "bouclier":         dict(label="BlueShield", kind="shield", w=2),
    "potion_sang":      dict(label="Potion de sang", kind="potion", w=3),
    "potion_vitesse":   dict(label="Potion de vitesse", kind="potion", w=2),
    "potion_invisible": dict(label="Potion d'invisibilité", kind="potion", w=2),
    "trottinette":      dict(label="Trottinette", kind="vehicle", w=2),
    "banane":           dict(label="Peau de banane", kind="trap", w=2),
    "fumigene":         dict(label="Fumigène", kind="smoke", w=2),
    "potion_vol":       dict(label="Potion de vol", kind="potion", w=2),
    "jetpack":          dict(label="Jetpack", kind="flight", w=1.5),
    "ballon":           dict(label="Ballon", kind="flight", w=1.5),
    "fusee":            dict(label="Fusée", kind="flight", w=1.5),
}
WEAPONS = ("blaster", "marteau")
FLIGHT_ITEMS = ("jetpack", "ballon", "fusee", "potion_vol")
# vol : durée (s), vitesse horizontale, vitesse verticale, altitude (min, max) au-dessus du sol
FLIGHT = {
    "potion_vol": (14.0, 250.0, 170.0, (170, 300)),
    "jetpack":    (12.0, 330.0, 220.0, (140, 260)),
    "ballon":     (22.0, 70.0, 55.0, (330, 430)),
    "fusee":      (2.4, 640.0, 200.0, (90, 140)),
}
FLY_LINES = {"potion_vol": "Je vole !", "jetpack": "Jetpack !", "ballon": "Wiii !", "fusee": "3, 2, 1... !"}

SOLO_LINES = {
    "Hybris": ["whoami → H13ris", "Tout est vert sur le SIEM.", "Pause café ?",
               "T'as bu de l'eau ?", "Encore un faux positif...",
               "Je veille sur tes ports <3", "Cet écran est à moi."],
    "Iblis": ["sudo make me a sandwich", "Qui a ouvert le port 445 ?",
              "Ce ticket peut attendre.", "Windows Update... encore ?",
              "ping... pong !", "On fait un CTF ?", "J'ai vu un coffre par là."],
}
PET_LINES = ["Hihi !", "Ça chatouille !", "Encore !", "Coucou !",
             "Accès autorisé <3", "Ronron..."]
DUO_CHATS = [("T'as vu cette alerte ?", "Faux positif. Encore."),
             ("On pentest quoi ?", "Le frigo."),
             ("CTF ce soir ?", "Toujours !"),
             ("git push --force ?", "Jamais un vendredi."),
             ("Qui a le plus de flags ?", "Moi. Évidemment."),
             ("Tu dors ?", "Je veille. Nuance.")]
DEBATES = [
    ["Tabs ou espaces ?", "Espaces. Évidemment.", "Hérétique.", "Dit celui qui code sur Notepad."],
    ["Le meilleur port ?", "22.", "443, voyons.", "...445 ?", "NON."],
    ["On patch quand ?", "Vendredi 17h.", "T'es un monstre.", "Un démon, nuance."],
    ["Nmap ou masscan ?", "Les deux.", "Réponse de politicien.", "Réponse de SOC."],
]
ATTACKS = {  # tir direct, salve en cloche, charge (-> nuage de bagarre)
    "Hybris": ("Ping de neige !", "DDoS de flocons !", "Brute-câlin !"),
    "Iblis": ("Oreiller-ball !", "Botnet d'oreillers !", "Ransom-bonk !"),
}
WAR_TAUNTS = {
    "Hybris": ["Ton firewall est en carton !", "Scan terminé. Cible molle.",
               "Patch-toi d'abord !", "Je t'ai dans mes logs !"],
    "Iblis": ["Même pas mal !", "Ton SOC dort ?", "Je vais te chiffrer !",
              "Viens, si t'es root !"],
}
WIN_LINES = {"Hybris": "Menace neutralisée !", "Iblis": "Root obtenu. GG !"}
HIT_WORDS = ["POF !", "BONK !", "PAF !", "BIM !"]
HUNT = dict(
    alert=["Intrusion détectée !", "Processus inconnu !", "Alerte rouge !"],
    ally=["Alliance !", "On les traque.", "Chasse ouverte."],
    search=["Où sont-ils ?", "Scan en cours...", "Ils se cachent.", "Je sens un intrus..."],
    found=["Là-bas !", "Cible acquise !", "Je les vois !", "Par ici !"],
    caught=["Neutralisé.", "kill -9 !", "Fin de processus.", "Un de moins."],
    win=["Mission accomplie !", "Bureau sécurisé !", "Menace éradiquée !"],
    respawn=["Respawn !", "Je reviens !", "Rollback réussi."],
    prey_alert=["On est repérés !", "Cours !!", "La Garde !", "Sépare-toi !"],
    prey_flee=["Pas par là !", "Plus vite !", "Ils arrivent !", "Trouve un coffre !"],
    prey_hide=["Chut...", "Ils me voient pas.", "Planqué.", "..."],
    prey_dead=["Argh... SIGKILL", "Process terminé...", "Nooon !", "x_x"],
    prey_panic=["NOOON !", "Je te vengerai !", "Pas lui !"],
    prey_fight=["Prends ça !", "Reculez !", "J'ai un blaster !"],
    loot=["Un coffre !", "Jackpot !", "Oh, un cadeau !", "À moi !"],
    fly_taunt=["Descends de là !", "Tricheur !", "Reviens au sol !"],
    brave=["Surprise !", "Approche, pour voir.", "J'ai plus peur !", "C'est mon tour !"],
    bomb=["Bombardement !", "Cadeau du ciel !", "Oups, ma main a glissé."],
    dash=["Poussez-vous !", "Vroooum !", "Trop lent !"],
    empty=["Zut, vide !", "Trop tard...", "Raté."],
    tunnel=["Je creuse !", "Tunnel !", "À plus !"],
)

# version et adresses
APP_VERSION = "5.2.0"
AUTHOR = "H13ris"
AUTHOR_SITE = "https://ramses.dagban.tg"
REPO_URL = "https://github.com/hi3ris/H13ris-Desktop-Pets"
FEED_URL = "https://raw.githubusercontent.com/hi3ris/H13ris-Desktop-Pets/main/feed.json"
CHECK_EVERY = 6 * 3600
AD_PREFIX = "📢 "
