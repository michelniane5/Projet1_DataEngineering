"""
ÉTAPE 6 — Dashboard interactif (Streamlit)

Choix retenu : Streamlit, plutôt que Dash ou Power BI.
Justification (1 phrase) : Streamlit lit directement le SQLite/JSON produits
par les étapes précédentes en quelques lignes de Python, sans étape de
publication/licence (contrairement à Power BI) et avec moins de code
boilerplate que Dash pour un dashboard mono-page comme celui-ci.

Lancement :
    pip install streamlit plotly
    streamlit run dashboard/app_streamlit.py

Rafraîchissement automatique :
    Le bouton "Rafraîchir" relit le SQLite ; en production, planifier
    scripts/04_agregation.py --loop (toutes les 15s, cf. étape 5) en tâche
    de fond et laisser `st_autorefresh` (streamlit-autorefresh) déclencher
    un re-rendu toutes les 15s pour rester sous la contrainte "< 30s" de
    l'étape 1.
"""

import sqlite3
from pathlib import Path

import pandas as pd
import plotly.express as px
import streamlit as st

BASE_DIR = Path(__file__).resolve().parent.parent
DB_PATH = BASE_DIR / "storage" / "elections.db"
CANDIDATS_CSV = BASE_DIR / "data" / "candidats.csv"
VOTANTS_CSV = BASE_DIR / "data" / "votants.csv"

REFRESH_INTERVAL_MS = 15_000  # cf. justification étape 5 : 15s

st.set_page_config(page_title="Élection Présidentielle — Résultats en direct", layout="wide")

# --- Rafraîchissement automatique (nécessite `pip install streamlit-autorefresh`) ---
try:
    from streamlit_autorefresh import st_autorefresh
    st_autorefresh(interval=REFRESH_INTERVAL_MS, key="auto_refresh")
except ImportError:
    st.sidebar.warning(
        "streamlit-autorefresh non installé : rafraîchissement manuel uniquement "
        "(pip install streamlit-autorefresh pour l'auto-refresh)."
    )
if st.sidebar.button("🔄 Rafraîchir maintenant"):
    st.rerun()


@st.cache_data(ttl=REFRESH_INTERVAL_MS / 1000)
def charger_donnees():
    candidats = pd.read_csv(CANDIDATS_CSV)
    votants = pd.read_csv(VOTANTS_CSV)
    conn = sqlite3.connect(DB_PATH)
    votes = pd.read_sql_query("SELECT * FROM votes", conn)
    conn.close()
    return candidats, votants, votes


candidats, votants, votes = charger_donnees()
candidats_map = candidats.set_index("id_candidat")

st.title("🗳️ Élection Présidentielle — Résultats en temps réel")
st.caption(f"Dernière lecture des données : agrégats recalculés côté pipeline "
           f"toutes les {REFRESH_INTERVAL_MS // 1000}s — {len(votes)} votes comptabilisés.")

# --- KPIs ---
col1, col2, col3 = st.columns(3)
total_inscrits = len(votants)
total_votants = len(votes)
taux_global = round(100 * total_votants / total_inscrits, 2) if total_inscrits else 0
col1.metric("Votes comptabilisés", f"{total_votants:,}".replace(",", " "))
col2.metric("Inscrits", f"{total_inscrits:,}".replace(",", " "))
col3.metric("Taux de participation global", f"{taux_global} %")

# --- Classement global ---
st.subheader("Classement global")
classement = (votes.groupby("id_candidat").size()
              .reindex(candidats["id_candidat"], fill_value=0)
              .rename("voix").reset_index())
classement["candidat"] = classement["id_candidat"].map(
    lambda cid: f"{candidats_map.loc[cid, 'prenom']} {candidats_map.loc[cid, 'nom']}")
classement["parti"] = classement["id_candidat"].map(candidats_map["parti"])
classement["couleur"] = classement["id_candidat"].map(candidats_map["couleur_affichage"])
classement = classement.sort_values("voix", ascending=False)
classement["pourcentage"] = (100 * classement["voix"] / classement["voix"].sum()).round(2)

fig_global = px.bar(classement, x="candidat", y="voix", color="candidat",
                     color_discrete_map=dict(zip(classement["candidat"], classement["couleur"])),
                     text="pourcentage", labels={"voix": "Voix", "candidat": "Candidat"})
fig_global.update_traces(texttemplate="%{text}%", textposition="outside")
fig_global.update_layout(showlegend=False)
st.plotly_chart(fig_global, use_container_width=True)

# --- Par région / par pays ---
col_region, col_pays = st.columns(2)

with col_region:
    st.subheader("Résultats par région")
    par_region = (votes.groupby(["region", "id_candidat"]).size().rename("voix").reset_index())
    tete_region = (par_region.sort_values("voix", ascending=False)
                   .groupby("region").first().reset_index())
    tete_region["candidat_en_tete"] = tete_region["id_candidat"].map(
        lambda cid: f"{candidats_map.loc[cid, 'prenom']} {candidats_map.loc[cid, 'nom']}")
    st.dataframe(tete_region[["region", "candidat_en_tete", "voix"]]
                 .rename(columns={"voix": "voix (candidat en tête)"}),
                 use_container_width=True, hide_index=True)

with col_pays:
    st.subheader("Résultats par pays (diaspora incluse)")
    par_pays = (votes.groupby(["pays_vote", "id_candidat"]).size().rename("voix").reset_index())
    tete_pays = (par_pays.sort_values("voix", ascending=False)
                 .groupby("pays_vote").first().reset_index())
    tete_pays["candidat_en_tete"] = tete_pays["id_candidat"].map(
        lambda cid: f"{candidats_map.loc[cid, 'prenom']} {candidats_map.loc[cid, 'nom']}")
    st.dataframe(tete_pays[["pays_vote", "candidat_en_tete", "voix"]]
                 .rename(columns={"voix": "voix (candidat en tête)"}),
                 use_container_width=True, hide_index=True)

st.caption(
    "Checklist démo : (1) classement global qui bouge après un nouveau lancement du "
    "producteur+ETL, (2) tableau région/pays cohérent avec le classement global, "
    "(3) taux de participation crédible (<100%), (4) bouton de rafraîchissement, "
    "(5) exécuter scripts/04_agregation.py pour voir les anomalies dans la console."
)
