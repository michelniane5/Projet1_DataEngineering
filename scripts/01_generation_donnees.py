"""
ÉTAPE 2 — Génération des données fictives
Projet : Dashboard Élections Présidentielles en Temps Réel (Sénégal, simulation académique)

Produit :
  - data/candidats.csv
  - data/votants.csv

Remarque importante :
  Candidats, partis et données personnelles sont ENTIÈREMENT FICTIFS.
  Toute ressemblance avec des personnes ou partis réels serait fortuite.

Dépendance :
  Le script utilise la librairie Faker si elle est installée (pip install Faker).
  S'il ne la trouve pas, il bascule automatiquement sur un petit générateur
  interne (mêmes garanties statistiques) pour rester exécutable hors-ligne.
  -> En environnement normal avec accès réseau : `pip install Faker` puis relancer,
     le script utilisera Faker nativement sans aucune modification de code.
"""

import csv
import random
from pathlib import Path

random.seed(42)  # reproductibilité pour la démo académique

# ---------------------------------------------------------------------------
# 0. Faker si disponible, sinon repli local
# ---------------------------------------------------------------------------
try:
    from faker import Faker
    fake = Faker("fr_FR")
    Faker.seed(42)
    USING_FAKER = True
except ImportError:
    USING_FAKER = False

    class _FakerFallback:
        """Générateur minimal, même interface que Faker, pour tourner sans réseau."""
        PRENOMS_H = ["Moussa", "Ibrahima", "Cheikh", "Amadou", "Ousmane", "Modou",
                     "Mamadou", "Alioune", "Babacar", "Serigne", "Souleymane", "Pape"]
        PRENOMS_F = ["Fatou", "Aïssatou", "Mariama", "Awa", "Khady", "Ndeye",
                     "Coumba", "Astou", "Ramatoulaye", "Sokhna", "Bineta", "Adama"]
        NOMS = ["Diop", "Ndiaye", "Fall", "Sow", "Diallo", "Diouf", "Sarr", "Gueye",
                "Ba", "Sy", "Kane", "Sy", "Faye", "Cissé", "Thiam", "Mbaye", "Seck", "Camara"]

        def first_name_male(self): return random.choice(self.PRENOMS_H)
        def first_name_female(self): return random.choice(self.PRENOMS_F)
        def last_name(self): return random.choice(self.NOMS)

    fake = _FakerFallback()

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"
DATA_DIR.mkdir(exist_ok=True)

# ---------------------------------------------------------------------------
# 1. Référentiel géographique (14 régions officielles du Sénégal)
# ---------------------------------------------------------------------------
REGIONS = ["Dakar", "Thiès", "Diourbel", "Fatick", "Kaolack", "Kaffrine",
           "Kédougou", "Kolda", "Louga", "Matam", "Saint-Louis", "Sédhiou",
           "Tambacounda", "Ziguinchor"]

PAYS_DIASPORA = ["France", "Italie", "États-Unis", "Gambie"]

# 4 bureaux de vote par région (56 bureaux domestiques) + 2 par pays de diaspora (8 bureaux)
def code_region(region: str) -> str:
    return "".join(c for c in region.upper() if c.isalpha())[:3]

BUREAUX_PAR_REGION = {
    region: [f"{code_region(region)}-{n:02d}" for n in range(1, 5)]
    for region in REGIONS
}
BUREAUX_PAR_PAYS = {
    pays: [f"{pays[:3].upper()}-{n:02d}" for n in range(1, 3)]
    for pays in PAYS_DIASPORA
}

DEPARTEMENTS_PAR_REGION = {
    region: [f"{region} - Département {n}" for n in range(1, 3)]
    for region in REGIONS
}

# ---------------------------------------------------------------------------
# 2. candidats.csv (6 candidats fictifs, répartis sur 6 régions différentes)
# ---------------------------------------------------------------------------
CANDIDATS_FICTIFS = [
    # (nom, prenom, parti, region_origine)
    ("Diagne",  "Moussa",     "Alliance pour le Renouveau Citoyen (ARC)",        "Dakar"),
    ("Sarr",    "Fatou",      "Union pour le Progrès Partagé (UPP)",             "Thiès"),
    ("Diouf",   "Cheikh",     "Mouvement National pour l'Émergence (MNE)",       "Kaolack"),
    ("Ndiaye",  "Aïssatou",   "Convergence Citoyenne pour le Sénégal (CCS)",     "Saint-Louis"),
    ("Sow",     "Ibrahima",   "Rassemblement pour une Nouvelle Espérance (RNE)", "Ziguinchor"),
    ("Diallo",  "Mariama",    "Parti de l'Unité et du Travail (PUT)",            "Kolda"),
]

COULEURS = ["#2563eb", "#dc2626", "#16a34a", "#d97706", "#7c3aed", "#0891b2"]

candidats_rows = []
for i, (nom, prenom, parti, region) in enumerate(CANDIDATS_FICTIFS, start=1):
    bureau_principal = BUREAUX_PAR_REGION[region][0]
    candidats_rows.append({
        "id_candidat": f"C{i}",
        "nom": nom,
        "prenom": prenom,
        "parti": parti,
        "bureau_vote_principal": bureau_principal,
        "region": region,
        "couleur_affichage": COULEURS[i - 1],
    })

with open(DATA_DIR / "candidats.csv", "w", newline="", encoding="utf-8") as f:
    writer = csv.DictWriter(f, fieldnames=list(candidats_rows[0].keys()))
    writer.writeheader()
    writer.writerows(candidats_rows)

# ---------------------------------------------------------------------------
# 3. votants.csv (>= 5000 lignes)
# ---------------------------------------------------------------------------
N_VOTANTS = 5200
PART_DIASPORA = 0.10  # ~10% des votants à l'étranger

used_cni = set()

def generate_cni() -> str:
    """Format plausible pour un numéro de carte d'identité sénégalaise : 1 lettre + 12 chiffres."""
    while True:
        cni = f"{random.choice('ABCDEFGH')}{random.randint(0, 10**12 - 1):012d}"
        if cni not in used_cni:
            used_cni.add(cni)
            return cni

votants_rows = []
for _ in range(N_VOTANTS):
    sexe = random.choice(["M", "F"])
    prenom = fake.first_name_male() if sexe == "M" else fake.first_name_female()
    nom = fake.last_name()
    age = random.randint(18, 100)

    is_diaspora = random.random() < PART_DIASPORA
    if is_diaspora:
        pays_vote = random.choice(PAYS_DIASPORA)
        bureau_vote = random.choice(BUREAUX_PAR_PAYS[pays_vote])
        region = "Diaspora"
        departement = f"Circonscription {pays_vote}"
    else:
        pays_vote = "Sénégal"
        region = random.choice(REGIONS)
        bureau_vote = random.choice(BUREAUX_PAR_REGION[region])
        departement = random.choice(DEPARTEMENTS_PAR_REGION[region])

    votants_rows.append({
        "numero_cni": generate_cni(),
        "nom": nom,
        "prenom": prenom,
        "sexe": sexe,
        "age": age,
        "region": region,
        "departement": departement,
        "bureau_vote": bureau_vote,
        "pays_vote": pays_vote,
    })

with open(DATA_DIR / "votants.csv", "w", newline="", encoding="utf-8") as f:
    writer = csv.DictWriter(f, fieldnames=list(votants_rows[0].keys()))
    writer.writeheader()
    writer.writerows(votants_rows)

# ---------------------------------------------------------------------------
# 4. Résumé console
# ---------------------------------------------------------------------------
print(f"[OK] Mode génération : {'Faker (fr_FR)' if USING_FAKER else 'repli interne hors-ligne'}")
print(f"[OK] candidats.csv : {len(candidats_rows)} lignes")
print(f"[OK] votants.csv   : {len(votants_rows)} lignes "
      f"({sum(1 for v in votants_rows if v['pays_vote'] != 'Sénégal')} en diaspora)")
