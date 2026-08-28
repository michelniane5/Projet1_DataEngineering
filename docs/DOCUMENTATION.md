# Dashboard Élections Présidentielles en Temps Réel — Documentation

Projet académique (Master 1 Data Engineering) — pipeline complet, du référentiel
d'inscrits jusqu'au dashboard, pour suivre en quasi temps réel une élection
présidentielle simulée. **Candidats, partis et données personnelles sont
entièrement fictifs.**

## 1. Contexte et objectifs

Une agence indépendante veut suivre, le jour du scrutin, l'évolution d'une
élection présidentielle au Sénégal (5-6 candidats fictifs) via un dashboard
interactif. Les votes doivent apparaître en quasi temps réel, avec des
agrégations automatiques (candidat en tête et voix) au niveau global, par
pays (diaspora incluse), par région et par bureau de vote. Le projet couvre
la génération de données fictives, l'ingestion, l'ETL, l'agrégation et la
visualisation.

## 2. Architecture

### 2.1 Composants (flux de données)

1. **Génération des inscrits** (Faker) → `candidats.csv` / `votants.csv`, produits une fois avant le jour J.
2. **Producteur** → simule l'arrivée des bulletins bureau par bureau, publie sur le topic **`votes_bruts`**.
3. **Cluster de streaming (Kafka / Redpanda)** → découple producteurs et consommateurs, absorbe les pics (ouverture, mi-journée, fermeture).
4. **Consommateur ETL** → valide (CNI connu, candidat connu, pas de double vote), enrichit (âge, sexe, tranche d'âge), route les rejets vers **`votes_rejetes`**.
5. **Stockage (PostgreSQL)** → table `votes` validée, prête pour l'agrégation.
6. **Moteur d'agrégation** → recalcule toutes les 15s les classements, la participation et les anomalies.
7. **Dashboard (Streamlit)** → lit les agrégats, se rafraîchit automatiquement (< 30s).

> **Note d'implémentation (sandbox académique sans réseau) :** la démonstration
> jointe à ce document remplace Kafka par un fichier JSONL append-only et
> PostgreSQL par SQLite, avec exactement le même contrat de message et le même
> schéma relationnel. Migrer vers l'architecture cible ci-dessus ne change
> aucune logique métier (voir §6, « Aucun changement de code »).

### 2.2 Choix technologiques

| Brique | Techno choisie | Alternative envisagée | Justification |
|---|---|---|---|
| Génération de données | Faker (Python) | Mockaroo | S'intègre nativement en Python, permet des règles de cohérence sur mesure (régions du Sénégal, format CNI) sans dépendance payante |
| Ingestion temps réel | Kafka | Redpanda | Écosystème standard le plus documenté pour un projet académique ; Redpanda reste l'option plus légère si les ressources machine sont limitées |
| Stockage | PostgreSQL | ClickHouse | Largement suffisant pour quelques milliers de votes/jour, avec du SQL d'agrégation plus simple qu'un moteur OLAP dédié |
| Traitement / agrégation | Batch réactualisé (Python + SQL, toutes les 15s) | Kafka Streams / ksqlDB | Bien plus simple à développer/déboguer pour ce périmètre, tout en restant très sous la contrainte des 30s |
| Dashboard | Streamlit | Dash / Power BI | Lit directement Postgres en quelques lignes, sans étape de publication ni licence contrairement à Power BI |
| Orchestration | Cron / boucle Python | Airflow | Un pipeline linéaire unique ne justifie pas la complexité opérationnelle d'Airflow |

### 2.3 Modèle de données

```
candidats(id_candidat PK, nom, prenom, parti, bureau_vote_principal, region, couleur_affichage)
votants(numero_cni PK, nom, prenom, sexe, age, region, departement, bureau_vote, pays_vote)
votes(numero_cni PK/FK→votants, id_candidat FK→candidats, bureau_vote, region,
      pays_vote, sexe, age, tranche_age, timestamp_vote)
votes_rejetes(numero_cni, id_candidat, bureau_vote, region, pays_vote,
              timestamp_vote, raison_rejet)      -- "dead letter queue"
agregats_candidat(portee[global|pays|region|bureau], cle_portee, id_candidat,
                   voix, pourcentage, calcule_le)
participation(portee, cle_portee, votants, inscrits, taux_participation_pct, calcule_le)
anomalies(type, bureau_vote, detail, detecte_le)
```

### 2.4 Risques et limites

1. Le remplacement de Kafka/Postgres par un fichier JSONL/SQLite (contrainte
   du sandbox académique sans réseau) doit être revalidé en charge avant un
   vrai déploiement.
2. Un seul point d'ingestion : en cas de pic national réel, il faudrait
   partitionner le topic par région pour paralléliser les consommateurs.
3. Aucune authentification/chiffrement démontrée ici : un déploiement réel
   exigerait une signature des événements de vote et un contrôle d'accès
   strict à la base (intégrité électorale).

## 3. Description des données

### `candidats.csv` (6 lignes)

| Colonne | Type | Description | Contrainte |
|---|---|---|---|
| id_candidat | string | Identifiant du candidat | Unique, format `C<n>` |
| nom | string | Nom de famille (fictif) | — |
| prenom | string | Prénom (fictif) | — |
| parti | string | Parti politique (fictif) | — |
| bureau_vote_principal | string | Bureau de vote de rattachement du candidat | Doit exister dans `votants.bureau_vote` |
| region | string | Région d'origine du candidat | Une des 14 régions du Sénégal |
| couleur_affichage | string | Couleur hexadécimale pour les graphiques | Format `#RRGGBB` |

### `votants.csv` (5 200 lignes)

| Colonne | Type | Description | Contrainte |
|---|---|---|---|
| numero_cni | string | Numéro de carte d'identité | Unique, format `[A-H]` + 12 chiffres |
| nom | string | Nom de famille | — |
| prenom | string | Prénom | — |
| sexe | string | Sexe | `M` ou `F` |
| age | integer | Âge | 18 – 100 |
| region | string | Région de vote | 14 régions du Sénégal, ou `Diaspora` |
| departement | string | Département / circonscription de vote | — |
| bureau_vote | string | Code du bureau de vote | Cohérent avec `region` / `pays_vote` |
| pays_vote | string | Pays où le votant est inscrit | `Sénégal` (~90%) ou pays de diaspora (~10%) |

## 4. Pipeline (schéma texte)

```
Faker ──► candidats.csv / votants.csv
                       │
                       ▼
        Producteur (débit variable, profil de charge horaire)
                       │  JSON : numero_cni, id_candidat, bureau_vote,
                       │         region, pays_vote, timestamp_vote
                       ▼
              topic "votes_bruts" (Kafka)
                       │
                       ▼
     ETL : validation (CNI, candidat, doublon) + enrichissement
          ┌────────────┴────────────┐
          ▼                         ▼
   table "votes" (Postgres)   topic "votes_rejetes" (raison du rejet)
          │
          ▼
   Agrégation (toutes les 15s) : classements, participation, anomalies
          │
          ▼
   Dashboard Streamlit (auto-refresh < 30s)
```

## 5. Installation et lancement

Environnement cible (production / soutenance avec accès réseau) :

```bash
pip install faker pandas streamlit plotly streamlit-autorefresh
```

Étapes, dans l'ordre :

```bash
# 1. Génération des données fictives
python3 scripts/01_generation_donnees.py

# 2. Simulation des votes (producteur) — écrit storage/votes_bruts.jsonl
python3 scripts/02_producteur_votes.py 0.68     # 0.68 = taux de participation simulé

# 3. ETL : validation + enrichissement + stockage
python3 scripts/03_etl_consumer.py

# 4. Agrégation (une fois, ou en continu avec --loop toutes les 15s)
python3 scripts/04_agregation.py
python3 scripts/04_agregation.py --loop         # option : recalcul continu

# 5. Dashboard interactif
streamlit run dashboard/app_streamlit.py
```

Une démonstration autonome (`dashboard/dashboard_demo.html`), sans dépendance
à installer, est fournie séparément : elle intègre les résultats déjà calculés
et permet de rejouer l'évolution de la journée (bouton « Rejouer la journée »).

## 6. Limites connues et pistes d'amélioration

- **Aucun changement de code requis** pour migrer vers l'architecture cible :
  remplacer l'écriture/lecture du fichier JSONL par un producteur/consumer
  Kafka (`kafka-python` ou `confluent-kafka`), et la connexion SQLite par une
  connexion `psycopg2`/SQLAlchemy vers PostgreSQL — le schéma des tables reste identique.
- La détection d'anomalie « pic en 5 secondes » est volontairement simple
  (seuil fixe) ; une version avancée utiliserait une moyenne mobile et un
  écart-type par bureau plutôt qu'un seuil unique.
- Le nombre d'inscrits est figé au démarrage (`votants.csv`) ; un vrai
  système devrait gérer les inscriptions tardives / radiations.
- La carte géographique par région/pays n'est pas implémentée (tableau
  utilisé à la place) ; une intégration `pydeck`/`folium` est possible si une
  librairie de cartographie est disponible.
