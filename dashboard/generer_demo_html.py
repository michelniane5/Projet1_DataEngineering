"""
Génère dashboard/dashboard_demo.html : une démonstration interactive et
autonome du dashboard (utilisée pour la présentation, en complément de
l'app Streamlit qui, elle, se lance en local avec un serveur).
Les données injectées sont les VRAIES sorties du pipeline (aucune valeur
inventée) : storage/agregats_snapshot.json et storage/replay_temps_reel.json.
"""

import json
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
STORAGE_DIR = BASE_DIR / "storage"

snapshot = json.loads((STORAGE_DIR / "agregats_snapshot.json").read_text(encoding="utf-8"))
replay = json.loads((STORAGE_DIR / "replay_temps_reel.json").read_text(encoding="utf-8"))

DATA_JSON = json.dumps({"snapshot": snapshot, "replay": replay["etapes"]}, ensure_ascii=False)

HTML = """<!DOCTYPE html>
<html lang="fr">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>Résultats — Élection Présidentielle</title>
<style>
  :root{
    --bg:#0e1a2b; --panel:#16233a; --panel-2:#1c2c47; --line:#2a3b58;
    --text:#eaf0f7; --muted:#93a4be;
    --sn-green:#00853f; --sn-yellow:#fdef42; --sn-red:#e31b1b;
    --live:#22c55e;
  }
  *{box-sizing:border-box;}
  body{
    margin:0; background:var(--bg); color:var(--text);
    font-family:-apple-system,"Segoe UI",Roboto,sans-serif;
  }
  .flag-strip{height:5px; display:flex;}
  .flag-strip div{flex:1;}
  header{
    padding:28px 32px 18px; border-bottom:1px solid var(--line);
    display:flex; justify-content:space-between; align-items:flex-end; flex-wrap:wrap; gap:12px;
  }
  h1{
    font-family:Georgia,'Times New Roman',serif; font-weight:600;
    font-size:28px; margin:0 0 6px 0; letter-spacing:.2px;
  }
  .subtitle{color:var(--muted); font-size:13.5px;}
  .live{
    display:flex; align-items:center; gap:8px; font-size:13px; color:var(--live);
    font-family:'Consolas','SFMono-Regular',monospace; letter-spacing:.5px;
  }
  .dot{width:9px;height:9px;border-radius:50%;background:var(--live);
       box-shadow:0 0 0 0 rgba(34,197,94,.6); animation:pulse 1.8s infinite;}
  @keyframes pulse{
    0%{box-shadow:0 0 0 0 rgba(34,197,94,.55);}
    70%{box-shadow:0 0 0 9px rgba(34,197,94,0);}
    100%{box-shadow:0 0 0 0 rgba(34,197,94,0);}
  }
  main{padding:24px 32px 48px; max-width:1180px; margin:0 auto;}
  .kpis{display:grid; grid-template-columns:repeat(auto-fit,minmax(150px,1fr)); gap:14px; margin-bottom:22px;}
  .kpi{background:var(--panel); border:1px solid var(--line); border-radius:10px; padding:16px 18px;}
  .kpi .label{font-size:12px; color:var(--muted); text-transform:uppercase; letter-spacing:.6px;}
  .kpi .value{
    font-family:'Consolas','SFMono-Regular',monospace; font-size:30px; font-weight:700;
    margin-top:6px; font-variant-numeric:tabular-nums;
  }
  .grid-2{display:grid; grid-template-columns:1.3fr 1fr; gap:18px; align-items:start;}
  @media (max-width:900px){ .grid-2{grid-template-columns:1fr;} }
  .panel{background:var(--panel); border:1px solid var(--line); border-radius:12px; padding:20px;}
  .panel h2{font-family:Georgia,serif; font-size:16px; margin:0 0 14px 0; font-weight:600;}
  .replay-controls{display:flex; align-items:center; gap:12px; margin-bottom:14px;}
  button{
    background:var(--panel-2); color:var(--text); border:1px solid var(--line);
    padding:8px 16px; border-radius:8px; cursor:pointer; font-size:13px; font-weight:600;
  }
  button:hover{border-color:var(--sn-green);}
  .replay-time{font-family:'Consolas',monospace; font-size:13px; color:var(--muted);}
  .tabs{display:flex; gap:6px; margin-bottom:12px; flex-wrap:wrap;}
  .tab{
    padding:6px 12px; border-radius:20px; font-size:12.5px; cursor:pointer;
    border:1px solid var(--line); color:var(--muted);
  }
  .tab.active{background:var(--sn-green); color:#fff; border-color:var(--sn-green);}
  table{width:100%; border-collapse:collapse; font-size:13px;}
  th,td{text-align:left; padding:7px 8px; border-bottom:1px solid var(--line);}
  th{color:var(--muted); font-weight:600; font-size:11.5px; text-transform:uppercase;}
  .swatch{display:inline-block; width:10px; height:10px; border-radius:3px; margin-right:6px; vertical-align:middle;}
  .anomaly{
    background:rgba(227,27,27,.12); border:1px solid rgba(227,27,27,.4);
    border-radius:8px; padding:10px 12px; font-size:12.5px; margin-bottom:8px;
  }
  .ok-msg{color:var(--muted); font-size:13px;}
  .search{
    width:100%; padding:8px 10px; border-radius:8px; border:1px solid var(--line);
    background:var(--panel-2); color:var(--text); margin-bottom:10px; font-size:13px;
  }
  .scroll-64{max-height:260px; overflow-y:auto; overflow-x:auto;}
  table{min-width:480px;}
  footer{color:var(--muted); font-size:11.5px; text-align:center; padding:20px; border-top:1px solid var(--line);}

  /* Bar chart maison (aucune dépendance externe) */
  .bar-chart{display:flex; flex-direction:column; gap:12px; margin-top:6px;}
  .bar-row{display:grid; grid-template-columns:150px 1fr 110px; align-items:center; gap:10px;}
  .bar-name{font-size:13px; white-space:nowrap; overflow:hidden; text-overflow:ellipsis;}
  .bar-track{background:var(--panel-2); border-radius:6px; height:22px; overflow:hidden;}
  .bar-fill{height:100%; border-radius:6px; width:0%; transition:width .3s ease;}
  .bar-value{font-family:'Consolas',monospace; font-size:12.5px; color:var(--muted); text-align:right; font-variant-numeric:tabular-nums;}
  .error-msg{background:rgba(227,27,27,.12); border:1px solid rgba(227,27,27,.4); border-radius:8px; padding:10px 12px; font-size:12.5px;}

  /* ---- Carte des résultats (grille de tuiles schématique) ---- */
  .map-caption{font-size:11.5px; color:var(--muted); font-style:italic;}
  .map-wrap{display:flex; gap:24px; align-items:flex-start; margin-top:10px; flex-wrap:wrap;}
  #mapSvg{flex:1 1 380px; min-width:280px; max-width:520px; height:auto;}
  .map-tile{
    fill-opacity:.92; stroke:var(--bg); stroke-width:2; cursor:pointer;
    transition:transform .18s ease, fill .35s ease, fill-opacity .35s ease;
    transform-box:fill-box; transform-origin:center;
  }
  .map-tile:hover{transform:scale(1.07); stroke:#fff;}
  .map-tile-label{
    font-size:11px; fill:#0e1a2b; font-weight:700; pointer-events:none;
    text-anchor:middle; dominant-baseline:middle;
  }
  .map-divider-line{stroke:var(--muted); stroke-dasharray:4 4; stroke-width:1.2; opacity:.6;}
  .map-divider-label{font-size:10.5px; fill:var(--muted); text-anchor:middle; font-style:italic;}
  .map-side{flex:0 0 190px; display:flex; flex-direction:column; gap:14px; min-width:170px;}
  .map-side-title{font-size:12px; color:var(--muted); text-transform:uppercase; letter-spacing:.6px; font-weight:600;}
  .diaspora-list{display:flex; flex-direction:column; gap:8px;}
  .diaspora-node{
    display:flex; align-items:center; gap:8px; padding:6px 10px; border-radius:20px;
    background:var(--panel-2); border:1px solid var(--line); cursor:pointer;
    transition:transform .15s ease, border-color .3s ease;
  }
  .diaspora-node:hover{transform:translateX(3px); border-color:#fff;}
  .diaspora-dot{width:12px; height:12px; border-radius:50%; flex-shrink:0; transition:background .35s ease;}
  .diaspora-name{font-size:12.5px;}
  .map-legend{display:flex; flex-direction:column; gap:5px; padding-top:6px; border-top:1px solid var(--line);}
  .map-legend-item{display:flex; align-items:center; gap:7px; font-size:11.5px; color:var(--muted);}
  .map-hint{font-size:11px; color:var(--muted); line-height:1.4;}
  .map-tooltip{
    position:fixed; background:#08111f; border:1px solid var(--line); border-radius:8px;
    padding:9px 12px; font-size:12px; pointer-events:none; z-index:50; max-width:220px;
    box-shadow:0 8px 24px rgba(0,0,0,.4); opacity:0; transition:opacity .12s ease;
  }
  .map-tooltip.visible{opacity:1;}
  .map-tooltip b{display:block; margin-bottom:3px; font-size:12.5px;}

  @media (max-width:480px){
    header{padding:20px 18px 14px;}
    main{padding:16px 18px 36px;}
    .panel{padding:14px;}
    .bar-row{grid-template-columns:1fr auto; grid-template-areas:"name value" "track track"; row-gap:4px;}
    .bar-name{grid-area:name; white-space:normal;}
    .bar-value{grid-area:value;}
    .bar-track{grid-area:track;}
    .map-wrap{flex-direction:column;}
    .map-side{flex-basis:auto; width:100%;}
    #mapSvg{flex:0 0 auto; width:100%; max-width:100%; height:auto;}
  }
</style>
</head>
<body>

<div class="map-tooltip" id="mapTooltip"></div>

<div class="flag-strip"><div style="background:var(--sn-green)"></div><div style="background:var(--sn-yellow)"></div><div style="background:var(--sn-red)"></div></div>

<header>
  <div>
    <h1>Résultats — Élection Présidentielle</h1>
    <div class="subtitle">Démonstration du pipeline temps réel — données simulées, candidats fictifs</div>
  </div>
  <div class="live"><span class="dot"></span> DÉPOUILLEMENT EN COURS</div>
</header>

<main>
  <div class="kpis" id="kpis"></div>

  <div class="grid-2">
    <div class="panel">
      <h2>Classement global</h2>
      <div class="replay-controls">
        <button id="btnPlay">▶ Rejouer la journée</button>
        <span class="replay-time" id="replayTime">08:00 — ouverture des bureaux</span>
      </div>
      <div class="bar-chart" id="barChart"></div>
    </div>

    <div class="panel">
      <h2>Anomalies détectées</h2>
      <div id="anomalies"></div>
    </div>
  </div>

  <br>

  <div class="panel">
    <div style="display:flex; justify-content:space-between; align-items:baseline; flex-wrap:wrap; gap:8px;">
      <h2>Carte des résultats par région</h2>
      <span class="map-caption">Carte schématique (positions relatives) — pas une projection géographique exacte</span>
    </div>
    <div class="map-wrap">
      <svg id="mapSvg" viewBox="0 0 520 360" preserveAspectRatio="xMidYMid meet"></svg>
      <div class="map-side">
        <div class="map-side-title">Diaspora</div>
        <div id="diasporaNodes" class="diaspora-list"></div>
        <div class="map-legend" id="mapLegend"></div>
        <div class="map-hint">Survolez une région · cliquez pour filtrer le tableau ci-dessous</div>
      </div>
    </div>
  </div>

  <br>

  <div class="panel">
    <h2>Résultats par région / pays / bureau de vote</h2>
    <div class="tabs">
      <div class="tab active" data-scope="region">Par région</div>
      <div class="tab" data-scope="pays">Par pays</div>
      <div class="tab" data-scope="bureau">Par bureau de vote</div>
    </div>
    <input class="search" id="search" placeholder="Filtrer (région, pays ou code bureau)...">
    <div class="scroll-64">
      <table>
        <thead><tr><th id="colKey">Région</th><th>Candidat en tête</th><th>Voix</th><th>Participation</th></tr></thead>
        <tbody id="tblBody"></tbody>
      </table>
    </div>
  </div>
</main>

<footer>Projet académique — Dashboard Élections Présidentielles en Temps Réel · Pipeline Faker → topic simulé → ETL/SQLite → agrégation → dashboard</footer>

<script>
const DATA = __DATA_JSON__;
const snap = DATA.snapshot;
const replaySteps = DATA.replay;
const candidats = snap.candidats;
const candList = Object.keys(candidats);

function nomComplet(id){ const c = candidats[id]; return c.prenom + " " + c.nom; }
function couleur(id){ return candidats[id].couleur_affichage; }

// ---------- KPIs ----------
function renderKPIs(totalVotes, participationPct, inscrits){
  document.getElementById('kpis').innerHTML = `
    <div class="kpi"><div class="label">Votes comptabilisés</div><div class="value">${totalVotes.toLocaleString('fr-FR')}</div></div>
    <div class="kpi"><div class="label">Inscrits</div><div class="value">${inscrits.toLocaleString('fr-FR')}</div></div>
    <div class="kpi"><div class="label">Taux de participation</div><div class="value">${participationPct}%</div></div>
    <div class="kpi"><div class="label">Bureaux de vote suivis</div><div class="value">${Object.keys(snap.classement_par_bureau).length}</div></div>
  `;
}

let totalInscrits = 0;
Object.values(snap.participation.par_pays).forEach(p => totalInscrits += p.inscrits);

// ---------- Bar chart maison (HTML/CSS pur, aucune lib externe -> aucun point de défaillance réseau) ----------
// Ordre fixe = classement final, pour que les barres grandissent sans jamais se réordonner (évite les sauts visuels).
const ordreFinal = snap.classement_global.map(c => c.id_candidat);
const maxVotesFinal = Math.max(1, snap.classement_global[0].voix);

function initBarChart(){
  const box = document.getElementById('barChart');
  box.innerHTML = ordreFinal.map(id => `
    <div class="bar-row">
      <div class="bar-name"><span class="swatch" style="background:${couleur(id)}"></span>${nomComplet(id)}</div>
      <div class="bar-track"><div class="bar-fill" id="fill-${id}" style="background:${couleur(id)}"></div></div>
      <div class="bar-value" id="val-${id}">0</div>
    </div>
  `).join('');
}

function setChartValues(voixParCandidat){
  const total = Object.values(voixParCandidat).reduce((s,v) => s+v, 0);
  ordreFinal.forEach(id => {
    const v = voixParCandidat[id] || 0;
    const pct = total ? Math.round(1000*v/total)/10 : 0;
    const fillEl = document.getElementById(`fill-${id}`);
    const valEl = document.getElementById(`val-${id}`);
    if (fillEl) fillEl.style.width = Math.min(100, (v / maxVotesFinal) * 100) + '%';
    if (valEl) valEl.textContent = `${v.toLocaleString('fr-FR')} (${pct}%)`;
  });
}

// ---------- Carte des résultats (grille de tuiles HTML/SVG maison) ----------
// Aucune librairie de cartographie externe : positions relatives approximatives
// (pas une projection géographique exacte), mais 100% autonome et interactive.
const TILE_W = 100, TILE_H = 56;
const REGION_POS = [
  ["Saint-Louis", 140, 10],  ["Louga", 264, 10],      ["Matam", 388, 10],
  ["Dakar", 16, 84],         ["Thiès", 140, 84],      ["Diourbel", 264, 84],  ["Tambacounda", 388, 84],
  ["Fatick", 140, 158],      ["Kaolack", 264, 158],   ["Kaffrine", 388, 158],
  ["Ziguinchor", 16, 250],   ["Sédhiou", 140, 250],   ["Kolda", 264, 250],    ["Kédougou", 388, 250],
];
const DIASPORA_LIST = Object.keys(snap.participation.par_pays).filter(p => p !== "Sénégal");
const tileState = {};

function computeLeader(votesObj){
  let leaderId = null, leaderVotes = 0, total = 0;
  Object.entries(votesObj || {}).forEach(([id, v]) => {
    total += v;
    if (v > leaderVotes){ leaderVotes = v; leaderId = id; }
  });
  return { leaderId, leaderVotes, totalVotes: total };
}

function toVotesMap(arr){
  const m = {}; (arr || []).forEach(c => m[c.id_candidat] = c.voix); return m;
}

function buildMap(){
  const svg = document.getElementById('mapSvg');
  let html = REGION_POS.map(([name, x, y], i) => `
    <rect id="tile-${i}" class="map-tile" x="${x}" y="${y}" width="${TILE_W}" height="${TILE_H}" rx="10" fill="#33415c"></rect>
    <text class="map-tile-label" x="${x + TILE_W/2}" y="${y + TILE_H/2}">${name}</text>
  `).join('');
  html += `<line class="map-divider-line" x1="16" y1="222" x2="488" y2="222"></line>
           <text class="map-divider-label" x="252" y="215">La Gambie (pays voisin)</text>`;
  svg.innerHTML = html;

  REGION_POS.forEach(([name], i) => {
    const el = document.getElementById(`tile-${i}`);
    el.addEventListener('mouseenter', e => showTooltip(e, name));
    el.addEventListener('mousemove', moveTooltip);
    el.addEventListener('mouseleave', hideTooltip);
    el.addEventListener('click', () => focusScope('region', name));
  });

  document.getElementById('diasporaNodes').innerHTML = DIASPORA_LIST.map((pays, i) => `
    <div class="diaspora-node" data-pays="${pays}">
      <span class="diaspora-dot" id="dia-${i}" style="background:#33415c"></span>
      <span class="diaspora-name">${pays}</span>
    </div>
  `).join('');
  document.querySelectorAll('.diaspora-node').forEach(node => {
    const pays = node.dataset.pays;
    node.addEventListener('mouseenter', e => showTooltip(e, pays));
    node.addEventListener('mousemove', moveTooltip);
    node.addEventListener('mouseleave', hideTooltip);
    node.addEventListener('click', () => focusScope('pays', pays));
  });

  document.getElementById('mapLegend').innerHTML = candList.map(id => `
    <div class="map-legend-item"><span class="swatch" style="background:${couleur(id)}"></span>${nomComplet(id)}</div>
  `).join('');
}

function updateMap(voixParRegion, voixParPays){
  REGION_POS.forEach(([name], i) => {
    const { leaderId, totalVotes } = computeLeader(voixParRegion[name]);
    const inscrits = (snap.participation.par_region[name] || {}).inscrits || 0;
    const pct = inscrits ? Math.min(100, 100 * totalVotes / inscrits) : 0;
    const opacity = totalVotes > 0 ? Math.max(0.35, Math.min(1, 0.35 + 0.0065 * pct)) : 0.18;
    const rectEl = document.getElementById(`tile-${i}`);
    if (rectEl){ rectEl.setAttribute('fill', leaderId ? couleur(leaderId) : '#33415c'); rectEl.style.fillOpacity = opacity; }
    tileState[name] = { leaderId, totalVotes, pct: Math.round(pct * 10) / 10 };
  });
  DIASPORA_LIST.forEach((pays, i) => {
    const { leaderId, totalVotes } = computeLeader(voixParPays[pays]);
    const inscrits = (snap.participation.par_pays[pays] || {}).inscrits || 0;
    const pct = inscrits ? Math.min(100, 100 * totalVotes / inscrits) : 0;
    const dot = document.getElementById(`dia-${i}`);
    if (dot){ dot.style.background = leaderId ? couleur(leaderId) : '#33415c'; dot.style.opacity = totalVotes > 0 ? Math.max(.4, Math.min(1, .4 + .006 * pct)) : .3; }
    tileState[pays] = { leaderId, totalVotes, pct: Math.round(pct * 10) / 10 };
  });
}

function showTooltip(e, key){
  const tip = document.getElementById('mapTooltip');
  const s = tileState[key] || { leaderId: null, totalVotes: 0, pct: 0 };
  const corps = s.leaderId
    ? `${nomComplet(s.leaderId)} en tête — ${s.totalVotes.toLocaleString('fr-FR')} voix dépouillées<br>Participation : ${s.pct}%`
    : `Aucun vote dépouillé pour le moment`;
  tip.innerHTML = `<b>${key}</b>${corps}`;
  tip.classList.add('visible');
  moveTooltip(e);
}
function moveTooltip(e){
  const tip = document.getElementById('mapTooltip');
  tip.style.left = (e.clientX + 16) + 'px';
  tip.style.top = (e.clientY + 16) + 'px';
}
function hideTooltip(){ document.getElementById('mapTooltip').classList.remove('visible'); }

function focusScope(scope, valeur){
  document.querySelectorAll('.tab').forEach(t => t.classList.toggle('active', t.dataset.scope === scope));
  currentScope = scope;
  const search = document.getElementById('search');
  search.value = valeur;
  renderTable();
  search.scrollIntoView({ behavior: 'smooth', block: 'center' });
}

// ---------- Anomalies ----------
function renderAnomalies(){
  const box = document.getElementById('anomalies');
  if (snap.anomalies.length === 0){
    box.innerHTML = '<div class="ok-msg">✅ Aucune anomalie détectée sur ce jeu de données (règles actives : participation &gt; 100%, pic &gt; 5 votes / 5s par bureau).</div>';
    return;
  }
  box.innerHTML = snap.anomalies.map(a => `<div class="anomaly"><b>${a.type}</b> — bureau ${a.bureau_vote}<br>${a.detail}</div>`).join('');
}

// ---------- Table région / pays / bureau ----------
let currentScope = 'region';

function scopeData(scope){
  if (scope === 'region') return {cls: snap.classement_par_region, part: snap.participation.par_region, label: 'Région'};
  if (scope === 'pays') return {cls: snap.classement_par_pays, part: snap.participation.par_pays, label: 'Pays'};
  return {cls: snap.classement_par_bureau, part: snap.participation.par_bureau, label: 'Bureau de vote'};
}

function renderTable(){
  const {cls, part, label} = scopeData(currentScope);
  document.getElementById('colKey').textContent = label;
  const filtre = document.getElementById('search').value.trim().toLowerCase();
  const rows = Object.keys(cls).sort().filter(k => k.toLowerCase().includes(filtre)).map(key => {
    const classementKey = cls[key].slice().sort((a,b) => b.voix - a.voix)[0];
    const p = part[key] || {};
    const tauxTxt = (p.taux_participation_pct !== undefined && p.taux_participation_pct !== null) ? p.taux_participation_pct + '%' : '—';
    return `<tr>
      <td>${key}</td>
      <td><span class="swatch" style="background:${couleur(classementKey.id_candidat)}"></span>${nomComplet(classementKey.id_candidat)}</td>
      <td>${classementKey.voix}</td>
      <td>${tauxTxt}</td>
    </tr>`;
  }).join('');
  document.getElementById('tblBody').innerHTML = rows || '<tr><td colspan="4" class="ok-msg">Aucun résultat</td></tr>';
}

document.querySelectorAll('.tab').forEach(tab => {
  tab.addEventListener('click', () => {
    document.querySelectorAll('.tab').forEach(t => t.classList.remove('active'));
    tab.classList.add('active');
    currentScope = tab.dataset.scope;
    renderTable();
  });
});
document.getElementById('search').addEventListener('input', renderTable);

// ---------- État final (au chargement) ----------
function afficherEtatFinal(){
  const totalVotes = snap.classement_global.reduce((s,c) => s + c.voix, 0);
  const pct = totalInscrits ? Math.round(1000*totalVotes/totalInscrits)/10 : 0;
  renderKPIs(totalVotes, pct, totalInscrits);
  const voixMap = {}; snap.classement_global.forEach(c => voixMap[c.id_candidat] = c.voix);
  setChartValues(voixMap);

  const finalVoixParRegion = {}, finalVoixParPays = {};
  Object.keys(snap.classement_par_region).forEach(r => finalVoixParRegion[r] = toVotesMap(snap.classement_par_region[r]));
  Object.keys(snap.classement_par_pays).forEach(p => finalVoixParPays[p] = toVotesMap(snap.classement_par_pays[p]));
  updateMap(finalVoixParRegion, finalVoixParPays);

  document.getElementById('replayTime').textContent = '18:00 — bureaux fermés (résultat final)';
}

// ---------- Rejeu temps réel ----------
let replayRunning = false;
document.getElementById('btnPlay').addEventListener('click', () => {
  if (replayRunning) return;
  replayRunning = true;
  const btn = document.getElementById('btnPlay');
  btn.disabled = true;
  btn.style.opacity = '0.5';
  btn.style.cursor = 'not-allowed';
  btn.textContent = '⏸ Lecture en cours...';
  let i = 0;
  const total = totalInscrits;
  const timer = setInterval(() => {
    if (i >= replaySteps.length){
      clearInterval(timer);
      replayRunning = false;
      btn.disabled = false;
      btn.style.opacity = '1';
      btn.style.cursor = 'pointer';
      btn.textContent = '▶ Rejouer la journée';
      afficherEtatFinal();
      return;
    }
    const step = replaySteps[i];
    setChartValues(step.voix);
    updateMap(step.voix_par_region, step.voix_par_pays);
    const pct = total ? Math.round(1000*step.total_votes/total)/10 : 0;
    renderKPIs(step.total_votes, pct, total);
    const h = new Date(step.horodatage);
    document.getElementById('replayTime').textContent =
      h.toLocaleTimeString('fr-FR',{hour:'2-digit',minute:'2-digit'}) + ' — ' + step.total_votes.toLocaleString('fr-FR') + ' votes dépouillés';
    i++;
  }, 350);
});

// ---------- Init (chaque bloc est isolé : une erreur dans l'un n'empêche pas les autres de s'afficher) ----------
function safeRun(nomEtape, fn){
  try { fn(); }
  catch (e) {
    console.error(`Erreur dans ${nomEtape} :`, e);
    const box = document.getElementById('kpis');
    if (box) box.insertAdjacentHTML('beforeend', `<div class="error-msg">⚠️ Erreur d'affichage (${nomEtape}) : ${e.message}</div>`);
  }
}

safeRun('graphique', initBarChart);
safeRun('carte', buildMap);
safeRun('état final', afficherEtatFinal);
safeRun('anomalies', renderAnomalies);
safeRun('tableau', renderTable);
</script>
</body>
</html>
"""

output = HTML.replace("__DATA_JSON__", DATA_JSON)
out_path = BASE_DIR / "dashboard" / "dashboard_demo.html"
out_path.write_text(output, encoding="utf-8")
print(f"[OK] {out_path.relative_to(BASE_DIR)} généré ({len(output):,} caractères)".replace(",", " "))
