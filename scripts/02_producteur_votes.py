"""
ÉTAPE 3 — Producteur de votes en temps réel
Simule l'arrivée des votes vers le topic "votes_bruts".

Choix retenu sur les doublons (imposé par le contrat de l'étape) :
  -> Le producteur INJECTE volontairement ~1,5% de doublons (un même
     numero_cni vote 2 fois), plutôt que de les empêcher à la source.
     Justification (1 phrase) : la règle de détection du double vote
     de l'étape 4 doit être réellement exercée par au moins un cas de
     fraude, sinon elle ne serait jamais testée de bout en bout.

Technologie de topic (cf. étape 1) :
  En production -> Kafka/Redpanda. Ici, en environnement académique
  sans broker disponible, le topic est simulé par un fichier JSONL en
  écriture append-only (storage/votes_bruts.jsonl) : le contrat de
  message (1 JSON par ligne, immuable, lu séquentiellement par un
  consommateur qui retient son offset) est strictement identique à un
  vrai topic Kafka, ce qui permet de rebrancher un vrai broker plus
  tard sans changer la logique métier.

Débit :
  Paramétrable en événements/seconde, avec un profil de charge qui
  simule une journée électorale : calme le matin, pic à midi, second
  pic à la fermeture des bureaux.
"""

import csv
import json
import random
import time
from datetime import datetime, timedelta
from pathlib import Path

random.seed(7)

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"
STORAGE_DIR = BASE_DIR / "storage"
STORAGE_DIR.mkdir(exist_ok=True)

TOPIC_FILE = STORAGE_DIR / "votes_bruts.jsonl"

# Profil de charge d'une journée électorale (8h -> 18h), en part du volume total
# (fraction_de_la_journee, evenements_par_seconde_relatif)
PROFIL_CHARGE = [
    (0.10, 1),   # 8h-9h   : ouverture, calme
    (0.15, 2),   # 9h-10h30
    (0.25, 4),   # 10h30-13h : pic de la matinée / mi-journée
    (0.15, 2),   # 13h-14h30 : creux post-déjeuner
    (0.20, 3),   # 14h30-17h
    (0.15, 5),   # 17h-18h : ruée de fermeture
]


def charger_referentiels():
    with open(DATA_DIR / "candidats.csv", encoding="utf-8") as f:
        candidats = list(csv.DictReader(f))
    with open(DATA_DIR / "votants.csv", encoding="utf-8") as f:
        votants = list(csv.DictReader(f))
    return candidats, votants


def produire(taux_participation: float = 0.68, taux_doublons: float = 0.015,
             heure_debut=datetime(2026, 8, 27, 8, 0, 0),
             acceleration: float = 1800.0):
    """
    taux_participation : proportion des inscrits (votants.csv) qui se déplacent
                          réellement voter (réalisme : la participation n'est
                          jamais de 100%, sinon le KPI "taux de participation"
                          de l'étape 5 n'aurait aucun intérêt à être calculé)
    taux_doublons       : proportion des votants venus voter qui votent une 2e
                          fois (fraude simulée)
    heure_debut         : heure fictive d'ouverture des bureaux
    acceleration        : facteur de compression du temps réel pour la démo
                          (1.0 = temps réel ; 1800 = 1 journée simulée en ~... secondes,
                          utile uniquement pour rejouer la démo rapidement en sandbox)
    """
    candidats, votants = charger_referentiels()
    ids_candidats = [c["id_candidat"] for c in candidats]

    # Poids de popularité fictifs par candidat pour un résultat réaliste (non uniforme)
    poids = {cid: w for cid, w in zip(ids_candidats, [22, 19, 18, 16, 14, 11])}

    n_votants_uniques = int(len(votants) * taux_participation)
    n_doublons = int(n_votants_uniques * taux_doublons)

    votants_tirage = random.sample(votants, k=n_votants_uniques)
    # votants qui voteront deux fois (fraude) : réutilisés une 2e fois plus tard
    votants_fraude = random.sample(votants_tirage, k=n_doublons)

    file_evenements = list(votants_tirage) + list(votants_fraude)
    random.shuffle(file_evenements)

    total_secondes_journee = 10 * 3600  # 8h -> 18h
    horodatage_courant = heure_debut
    ecrits = 0

    with open(TOPIC_FILE, "w", encoding="utf-8") as topic:
        for i, votant in enumerate(file_evenements):
            # Position dans la journée -> tranche du profil de charge -> débit local
            fraction = i / max(len(file_evenements) - 1, 1)
            cumul = 0.0
            rate_relatif = PROFIL_CHARGE[-1][1]
            for part, rate in PROFIL_CHARGE:
                cumul += part
                if fraction <= cumul:
                    rate_relatif = rate
                    break

            # écart temporel inversement proportionnel au débit (plus de débit = arrivées plus rapprochées)
            ecart_secondes = (total_secondes_journee / len(file_evenements)) / max(rate_relatif / 3, 0.3)
            horodatage_courant += timedelta(seconds=ecart_secondes)

            id_candidat = random.choices(ids_candidats, weights=[poids[c] for c in ids_candidats])[0]

            evenement = {
                "numero_cni": votant["numero_cni"],
                "id_candidat": id_candidat,
                "bureau_vote": votant["bureau_vote"],
                "region": votant["region"],
                "pays_vote": votant["pays_vote"],
                "timestamp_vote": horodatage_courant.isoformat(),
            }
            topic.write(json.dumps(evenement, ensure_ascii=False) + "\n")
            ecrits += 1

            # Pause réelle uniquement si on veut une démo "live" ; en mode accéléré on saute directement.
            if acceleration < 5:
                time.sleep(ecart_secondes / max(acceleration, 1))

    return ecrits, n_doublons


if __name__ == "__main__":
    import sys
    taux_participation = float(sys.argv[1]) if len(sys.argv) > 1 else 0.68
    # acceleration=1800 => génère un flux "journée entière" quasi instantanément (mode démo/test)
    # pour rejouer en quasi temps réel : relancer avec acceleration=1.0 (bien plus lent)
    total, doublons = produire(taux_participation=taux_participation, acceleration=1800.0)
    print(f"[OK] {total} événements écrits dans {TOPIC_FILE.relative_to(BASE_DIR)}")
    print(f"[OK] dont {doublons} doublons volontaires (fraude simulée pour l'étape 4)")
