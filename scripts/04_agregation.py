"""
ÉTAPE 5 — Agrégation temps réel
Calcule, à partir de la table "votes" (déjà validée/enrichie par l'étape 4) :
  - le classement des candidats (voix + %) : global / par pays / par région / par bureau
  - le taux de participation (nombre d'inscrits = lignes de votants.csv, connu)
  - 2 règles de détection d'anomalie
  - un export JSON consommé par le dashboard (snapshot + rejeu temporel pour la démo)

Fréquence de rafraîchissement retenue : recalcul complet toutes les 15 secondes.
Justification : avec quelques milliers de votes, une requête SQLite complète
(GROUP BY sur table indexée) s'exécute en quelques millisecondes ; 15s est donc
très confortable pour respecter la contrainte "< 30s" de l'étape 1 tout en
évitant de solliciter le disque en continu (choix médian entre fraîcheur et coût).
Ce script peut être lancé une fois (mode batch) ou en boucle (`--loop`) pour
recalculer toutes les 15s, ce qui correspond au modèle "batch réactualisé"
retenu à l'étape 1 (plus simple à opérer qu'un vrai streaming fenêtré pour
un projet académique, cf. tableau de l'étape 1).
"""

import csv
import json
import sqlite3
import time
from collections import defaultdict
from datetime import datetime
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"
STORAGE_DIR = BASE_DIR / "storage"
DB_PATH = STORAGE_DIR / "elections.db"
SNAPSHOT_PATH = STORAGE_DIR / "agregats_snapshot.json"
REPLAY_PATH = STORAGE_DIR / "replay_temps_reel.json"

FREQUENCE_RAFRAICHISSEMENT_SEC = 15

# Seuil de la règle d'anomalie "pic anormal" : nb de votes max plausibles
# pour UN bureau sur UNE fenêtre de 5 secondes (vote manuel, pas de machine).
SEUIL_PIC_5S = 5


def compter_inscrits():
    """Nombre d'inscrits (votants.csv) par bureau / région / pays -> base du taux de participation."""
    inscrits_bureau, inscrits_region, inscrits_pays = defaultdict(int), defaultdict(int), defaultdict(int)
    with open(DATA_DIR / "votants.csv", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            inscrits_bureau[row["bureau_vote"]] += 1
            inscrits_region[row["region"]] += 1
            inscrits_pays[row["pays_vote"]] += 1
    return inscrits_bureau, inscrits_region, inscrits_pays


def charger_candidats():
    with open(DATA_DIR / "candidats.csv", encoding="utf-8") as f:
        return {row["id_candidat"]: row for row in csv.DictReader(f)}


def classement(conn, group_by: str | None):
    """Retourne le classement voix + % pour une dimension donnée ('region', 'pays_vote',
    'bureau_vote') ou global si group_by est None."""
    if group_by:
        rows = conn.execute(f"""
            SELECT {group_by} AS cle, id_candidat, COUNT(*) AS voix
            FROM votes GROUP BY {group_by}, id_candidat
        """).fetchall()
    else:
        rows = conn.execute("""
            SELECT 'GLOBAL' AS cle, id_candidat, COUNT(*) AS voix
            FROM votes GROUP BY id_candidat
        """).fetchall()

    par_cle = defaultdict(list)
    total_par_cle = defaultdict(int)
    for cle, id_candidat, voix in rows:
        par_cle[cle].append((id_candidat, voix))
        total_par_cle[cle] += voix

    resultat = {}
    for cle, liste in par_cle.items():
        liste.sort(key=lambda x: x[1], reverse=True)
        total = total_par_cle[cle]
        resultat[cle] = [
            {"id_candidat": cid, "voix": v, "pourcentage": round(100 * v / total, 2) if total else 0.0}
            for cid, v in liste
        ]
    return resultat


def taux_participation(conn, inscrits_bureau, inscrits_region, inscrits_pays):
    def calc(group_by, inscrits_map):
        rows = conn.execute(f"SELECT {group_by}, COUNT(*) FROM votes GROUP BY {group_by}").fetchall()
        out = {}
        for cle, votes in rows:
            inscrits = inscrits_map.get(cle, 0)
            out[cle] = {
                "votants": votes,
                "inscrits": inscrits,
                "taux_participation_pct": round(100 * votes / inscrits, 2) if inscrits else None,
            }
        return out

    return {
        "par_bureau": calc("bureau_vote", inscrits_bureau),
        "par_region": calc("region", inscrits_region),
        "par_pays": calc("pays_vote", inscrits_pays),
    }


def detecter_anomalies(conn, participation):
    anomalies = []

    # Règle 1 : participation > 100% dans un bureau (physiquement impossible -> fraude/erreur de saisie)
    for bureau, infos in participation["par_bureau"].items():
        if infos["taux_participation_pct"] is not None and infos["taux_participation_pct"] > 100:
            anomalies.append({
                "type": "participation_superieure_100",
                "bureau_vote": bureau,
                "detail": f"{infos['votants']} votes pour {infos['inscrits']} inscrits "
                          f"({infos['taux_participation_pct']}%)",
            })

    # Règle 2 : pic anormal de votes sur une fenêtre de 5 secondes, par bureau
    rows = conn.execute("SELECT bureau_vote, timestamp_vote FROM votes").fetchall()
    par_bureau_ts = defaultdict(list)
    for bureau, ts in rows:
        par_bureau_ts[bureau].append(datetime.fromisoformat(ts))

    for bureau, timestamps in par_bureau_ts.items():
        timestamps.sort()
        for i in range(len(timestamps)):
            fin_fenetre = timestamps[i]
            debut_fenetre_idx = i
            while debut_fenetre_idx > 0 and \
                    (fin_fenetre - timestamps[debut_fenetre_idx - 1]).total_seconds() <= 5:
                debut_fenetre_idx -= 1
            taille_fenetre = i - debut_fenetre_idx + 1
            if taille_fenetre > SEUIL_PIC_5S:
                anomalies.append({
                    "type": "pic_anormal_5s",
                    "bureau_vote": bureau,
                    "detail": f"{taille_fenetre} votes en 5s autour de {fin_fenetre.isoformat()} "
                              f"(seuil={SEUIL_PIC_5S})",
                })
                break  # un signalement suffit par bureau pour la démo

    return anomalies


def construire_replay(conn, candidats, pas_minutes: int = 30):
    """Agrégats cumulés par tranche de temps -> alimente l'animation 'temps réel' du
    dashboard (graphique global ET carte par région/pays, qui se recolorent au fil du rejeu)."""
    rows = conn.execute(
        "SELECT id_candidat, region, pays_vote, timestamp_vote FROM votes ORDER BY timestamp_vote"
    ).fetchall()
    if not rows:
        return []

    timestamps = [datetime.fromisoformat(ts) for _, _, _, ts in rows]
    debut, fin = min(timestamps), max(timestamps)

    paliers = []
    palier = debut
    while palier <= fin:
        paliers.append(palier)
        palier = palier.fromtimestamp(palier.timestamp() + pas_minutes * 60)
    paliers.append(fin)

    toutes_regions = sorted({r for _, r, _, _ in rows})
    tous_pays = sorted({p for _, _, p, _ in rows})

    cumul_global = {cid: 0 for cid in candidats}
    cumul_region = {reg: {cid: 0 for cid in candidats} for reg in toutes_regions}
    cumul_pays = {pays: {cid: 0 for cid in candidats} for pays in tous_pays}

    replay = []
    idx = 0
    for palier in paliers:
        while idx < len(rows) and datetime.fromisoformat(rows[idx][3]) <= palier:
            cid, region, pays, _ = rows[idx]
            cumul_global[cid] += 1
            cumul_region[region][cid] += 1
            cumul_pays[pays][cid] += 1
            idx += 1
        total = sum(cumul_global.values())
        replay.append({
            "horodatage": palier.isoformat(),
            "total_votes": total,
            "voix": dict(cumul_global),
            "voix_par_region": {reg: dict(v) for reg, v in cumul_region.items()},
            "voix_par_pays": {pays: dict(v) for pays, v in cumul_pays.items()},
        })
    return replay


def executer_agregation():
    conn = sqlite3.connect(DB_PATH)
    candidats = charger_candidats()
    inscrits_bureau, inscrits_region, inscrits_pays = compter_inscrits()

    resultats = {
        "genere_le": datetime.now().isoformat(),
        "candidats": candidats,
        "classement_global": classement(conn, None)["GLOBAL"],
        "classement_par_pays": classement(conn, "pays_vote"),
        "classement_par_region": classement(conn, "region"),
        "classement_par_bureau": classement(conn, "bureau_vote"),
    }
    participation = taux_participation(conn, inscrits_bureau, inscrits_region, inscrits_pays)
    resultats["participation"] = participation
    resultats["anomalies"] = detecter_anomalies(conn, participation)

    with open(SNAPSHOT_PATH, "w", encoding="utf-8") as f:
        json.dump(resultats, f, ensure_ascii=False, indent=2)

    replay = construire_replay(conn, candidats)
    with open(REPLAY_PATH, "w", encoding="utf-8") as f:
        json.dump({"candidats": candidats, "etapes": replay}, f, ensure_ascii=False, indent=2)

    conn.close()
    return resultats


if __name__ == "__main__":
    import sys
    resultats = executer_agregation()
    print(f"[OK] Snapshot -> {SNAPSHOT_PATH.relative_to(BASE_DIR)}")
    print(f"[OK] Replay   -> {REPLAY_PATH.relative_to(BASE_DIR)}")
    print(f"[OK] Total votes comptabilisés : {sum(c['voix'] for c in resultats['classement_global'])}")
    print(f"[OK] Anomalies détectées : {len(resultats['anomalies'])}")
    for a in resultats["anomalies"]:
        print("      -", a["type"], "|", a["bureau_vote"], "|", a["detail"])

    if "--loop" in sys.argv:
        print(f"[..] Mode boucle activé (toutes les {FREQUENCE_RAFRAICHISSEMENT_SEC}s, Ctrl+C pour arrêter)")
        while True:
            time.sleep(FREQUENCE_RAFRAICHISSEMENT_SEC)
            executer_agregation()
            print(f"[OK] Recalcul effectué à {datetime.now().isoformat()}")
