"""
ÉTAPE 4 — ETL et stockage
Consomme le topic "votes_bruts", valide/enrichit, route les rejets vers
"votes_rejetes" et écrit les votes valides dans le stockage final (SQLite,
choix retenu à l'étape 1 pour un contexte académique sans serveur dédié :
même modèle relationnel qu'un Postgres, migration triviale plus tard).

Règles de validation (résumé, cf. tableau dans la documentation finale) :
  R1. Le numero_cni doit exister dans le référentiel votants
  R2. Le id_candidat doit exister dans le référentiel candidats
  R3. Un même numero_cni ne peut pas voter deux fois (le 1er vote gagne,
      les suivants sont rejetés et tracés comme doublon)
"""

import csv
import json
import sqlite3
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"
STORAGE_DIR = BASE_DIR / "storage"

TOPIC_VOTES_BRUTS = STORAGE_DIR / "votes_bruts.jsonl"
TOPIC_VOTES_REJETES = STORAGE_DIR / "votes_rejetes.jsonl"
DB_PATH = STORAGE_DIR / "elections.db"


def tranche_age(age: int) -> str:
    if age < 25:
        return "18-24"
    if age < 35:
        return "25-34"
    if age < 50:
        return "35-49"
    if age < 65:
        return "50-64"
    return "65+"


def charger_referentiels():
    with open(DATA_DIR / "candidats.csv", encoding="utf-8") as f:
        candidats = {row["id_candidat"]: row for row in csv.DictReader(f)}
    with open(DATA_DIR / "votants.csv", encoding="utf-8") as f:
        votants = {row["numero_cni"]: row for row in csv.DictReader(f)}
    return candidats, votants


def init_db(conn: sqlite3.Connection):
    conn.executescript("""
    DROP TABLE IF EXISTS votes;
    CREATE TABLE votes (
        numero_cni     TEXT PRIMARY KEY,
        id_candidat    TEXT NOT NULL,
        bureau_vote    TEXT NOT NULL,
        region         TEXT NOT NULL,
        pays_vote      TEXT NOT NULL,
        sexe           TEXT NOT NULL,
        age            INTEGER NOT NULL,
        tranche_age    TEXT NOT NULL,
        timestamp_vote TEXT NOT NULL
    );
    CREATE INDEX idx_votes_candidat ON votes(id_candidat);
    CREATE INDEX idx_votes_region ON votes(region);
    CREATE INDEX idx_votes_bureau ON votes(bureau_vote);
    """)
    conn.commit()


def executer_etl():
    candidats, votants = charger_referentiels()
    conn = sqlite3.connect(DB_PATH)
    init_db(conn)

    stats = {"lus": 0, "valides": 0, "rejetes": 0}
    rejets_par_raison = {}

    with open(TOPIC_VOTES_BRUTS, encoding="utf-8") as topic_in, \
         open(TOPIC_VOTES_REJETES, "w", encoding="utf-8") as topic_rejets:

        for ligne in topic_in:
            stats["lus"] += 1
            evt = json.loads(ligne)
            raison = None

            # R1 : CNI connu ?
            votant = votants.get(evt["numero_cni"])
            if votant is None:
                raison = "cni_inconnu"
            # R2 : candidat connu ?
            elif evt["id_candidat"] not in candidats:
                raison = "candidat_inconnu"
            # R3 : double vote ?
            else:
                existe_deja = conn.execute(
                    "SELECT 1 FROM votes WHERE numero_cni = ?", (evt["numero_cni"],)
                ).fetchone()
                if existe_deja:
                    raison = "double_vote"

            if raison:
                stats["rejetes"] += 1
                rejets_par_raison[raison] = rejets_par_raison.get(raison, 0) + 1
                topic_rejets.write(json.dumps({**evt, "raison_rejet": raison}, ensure_ascii=False) + "\n")
                continue

            # Enrichissement à partir du référentiel votant
            age = int(votant["age"])
            conn.execute(
                """INSERT INTO votes
                   (numero_cni, id_candidat, bureau_vote, region, pays_vote,
                    sexe, age, tranche_age, timestamp_vote)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (evt["numero_cni"], evt["id_candidat"], evt["bureau_vote"],
                 evt["region"], evt["pays_vote"], votant["sexe"], age,
                 tranche_age(age), evt["timestamp_vote"]),
            )
            stats["valides"] += 1

    conn.commit()
    conn.close()
    return stats, rejets_par_raison


if __name__ == "__main__":
    stats, rejets = executer_etl()
    print(f"[OK] Événements lus     : {stats['lus']}")
    print(f"[OK] Votes valides      : {stats['valides']} -> {DB_PATH.relative_to(BASE_DIR)} (table votes)")
    print(f"[OK] Votes rejetés      : {stats['rejetes']} -> {TOPIC_VOTES_REJETES.relative_to(BASE_DIR)}")
    for raison, n in rejets.items():
        print(f"      - {raison}: {n}")
