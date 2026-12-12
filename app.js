// =====================================================================
//  Radar Le Bourget — carte en direct
//  Déroulé : on charge les réglages (config.json), on affiche la carte,
//  puis toutes les 15 s on demande à l'API la liste des avions autour
//  du Bourget et on met à jour les icônes.
// =====================================================================

// Comment on obtient les avions :
//  1. par le RELAIS (adresse dans config.json, champ "relais") : c'est le
//     chemin normal. adsb.lol n'autorise pas les appels venant directement
//     d'une page web (pas d'en-tête CORS, vérifié en décembre 2026) ; le
//     relais fait l'appel à notre place, puis passe à airplanes.live
//     (secours, clé API nécessaire) si adsb.lol ne répond pas ;
//  2. en direct sur adsb.lol, au cas où ils autoriseraient un jour les
//     appels depuis le navigateur. Après un échec, on ne réessaie pas
//     cette voie avant 5 minutes.
const ADSB_LOL = (lat, lon, nm) => `https://api.adsb.lol/v2/point/${lat}/${lon}/${nm}`;
const PAUSE_APRES_PANNE_MS = 5 * 60 * 1000;

let config;                 // contenu de config.json
let carte;                  // la carte Leaflet
let cercle;                 // le cercle du rayon de recherche
let jetsAffaires;           // ensemble des codes types "jets d'affaires"
let filtreJets = localStorage.getItem("filtreJets") !== "non"; // actif par défaut
let rayonNm;                // rayon de recherche en milles nautiques
let minuterie = null;       // la minuterie de rafraîchissement
let avionSelectionne = null;// code "hex" de l'avion touché
let derniersAvions = [];    // dernière liste reçue
let panneDirect = 0;        // heure du dernier échec de l'appel direct
const marqueurs = new Map();   // hex -> icône sur la carte

// ---------------------------------------------------------------------
//  Démarrage
// ---------------------------------------------------------------------
demarrer().catch((e) => afficherEtat("Erreur : " + e.message, true));

async function demarrer() {
  config = await chargerConfig();
  jetsAffaires = new Set(config.jets_affaires.map((t) => t.toUpperCase()));
  rayonNm = Number(localStorage.getItem("rayonNm")) || config.carte.rayon_nm_defaut;

  // Carte centrée sur Le Bourget, fond sombre CARTO (OpenStreetMap)
  const { lat, lon } = config.aeroport;
  carte = L.map("carte", { zoomControl: false, attributionControl: true })
           .setView([lat, lon], config.carte.zoom_initial);
  // Fond de carte OpenStreetMap : gratuit et sans clé (CARTO exige
  // désormais une clé). Il est clair à l'origine : style.css l'assombrit
  // avec un filtre (classe "fond-sombre"), sans toucher aux avions.
  L.tileLayer("https://tile.openstreetmap.org/{z}/{x}/{y}.png", {
    maxZoom: 19,
    className: "fond-sombre",
    // Crédits obligatoires : données avions (licence ODbL) + fond de carte
    attribution:
      'Données <a href="https://adsb.lol" target="_blank" rel="noopener">adsb.lol</a> ' +
      '(<a href="https://opendatacommons.org/licenses/odbl/1-0/" target="_blank" rel="noopener">ODbL</a>) · ' +
      'secours <a href="https://airplanes.live" target="_blank" rel="noopener">airplanes.live</a> · ' +
      'Carte © <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>',
  }).addTo(carte);
  carte.attributionControl.setPrefix(false);

  // Repère de l'aéroport
  L.circleMarker([lat, lon], { radius: 6, color: "#ffd166", fillOpacity: 1 })
    .addTo(carte).bindTooltip("LFPB");
  cercle = L.circle([lat, lon], { radius: rayonNm * 1852, color: "#4cc9f0",
                                  weight: 1, fill: false, dashArray: "6 6" }).addTo(carte);

  // Boutons
  document.getElementById("btn-filtre").onclick = basculerFiltre;
  document.getElementById("btn-rayon").onclick = changerRayon;
  document.getElementById("btn-centrer").onclick = () =>
    carte.fitBounds(cercle.getBounds());
  document.getElementById("fiche-fermer").onclick = fermerFiche;
  carte.on("click", fermerFiche);
  mettreAJourBoutons();

  // Pause quand l'appli passe en arrière-plan (batterie + respect de l'API)
  document.addEventListener("visibilitychange", () => {
    if (document.hidden) arreterMinuterie();
    else lancerMinuterie();
  });
  lancerMinuterie();
}

function lancerMinuterie() {
  arreterMinuterie();
  rafraichir();
  minuterie = setInterval(rafraichir, config.carte.rafraichissement_s * 1000);
}

function arreterMinuterie() {
  if (minuterie) clearInterval(minuterie);
  minuterie = null;
}

// ---------------------------------------------------------------------
//  Récupération des avions
// ---------------------------------------------------------------------
async function rafraichir() {
  try {
    const { avions, source } = await telechargerAvions();
    derniersAvions = avions;
    dessinerAvions();
    const heure = new Date().toLocaleTimeString("fr-FR");
    afficherEtat(`Mis à jour à ${heure} · ${source}`);
  } catch (e) {
    afficherEtat(config.relais
      ? "Pas de données pour l'instant (nouvel essai dans " + config.carte.rafraichissement_s + " s)"
      : "Relais non configuré : voir le README", true);
  }
}

// Essaie le relais (s'il est réglé), puis l'appel direct à adsb.lol.
async function telechargerAvions() {
  const { lat, lon } = config.aeroport;
  if (config.relais) {
    try {
      const d = await telechargerJson(`${config.relais}?lat=${lat}&lon=${lon}&rayon=${rayonNm}`);
      return { avions: d.ac || [], source: d.source || "relais" }; // le relais dit quelle API il a utilisée
    } catch (e) {
      console.warn("Relais indisponible", e);
    }
  }
  if (Date.now() - panneDirect > PAUSE_APRES_PANNE_MS) {
    try {
      const d = await telechargerJson(ADSB_LOL(lat, lon, rayonNm));
      return { avions: d.ac || [], source: "adsb.lol" };
    } catch (e) {
      console.warn("Appel direct refusé (CORS probable)", e);
      panneDirect = Date.now();
    }
  }
  throw new Error(config.relais ? "Aucune source disponible" : "Relais non configuré");
}

// Téléchargement avec délai maximum de 10 s
async function telechargerJson(url) {
  const controle = new AbortController();
  const delai = setTimeout(() => controle.abort(), 10000);
  try {
    const reponse = await fetch(url, { signal: controle.signal });
    if (!reponse.ok) throw new Error("HTTP " + reponse.status);
    return await reponse.json();
  } finally {
    clearTimeout(delai);
  }
}

// ---------------------------------------------------------------------
//  Affichage des avions
// ---------------------------------------------------------------------
function estJetAffaires(avion) {
  return jetsAffaires.has(String(avion.t || "").toUpperCase());
}

function dessinerAvions() {
  const visibles = derniersAvions.filter((a) =>
    typeof a.lat === "number" && typeof a.lon === "number" &&
    (!filtreJets || estJetAffaires(a)));

  const presents = new Set();
  for (const avion of visibles) {
    presents.add(avion.hex);
    const icone = creerIcone(avion);
    let marqueur = marqueurs.get(avion.hex);
    if (!marqueur) {
      marqueur = L.marker([avion.lat, avion.lon], { icon: icone }).addTo(carte);
      marqueur.on("click", (e) => {
        L.DomEvent.stopPropagation(e);
        avionSelectionne = avion.hex;
        dessinerAvions(); // pour surligner l'avion choisi
      });
      marqueurs.set(avion.hex, marqueur);
    } else {
      marqueur.setLatLng([avion.lat, avion.lon]);
      marqueur.setIcon(icone);
    }
  }
  // On retire les avions qui ne sont plus dans la liste
  for (const [hex, marqueur] of marqueurs) {
    if (!presents.has(hex)) { marqueur.remove(); marqueurs.delete(hex); }
  }

  document.getElementById("compteur").textContent =
    `${visibles.length} ${filtreJets ? "jet" + (visibles.length > 1 ? "s" : "") : "avion" + (visibles.length > 1 ? "s" : "")}`;
  afficherFiche();
}

// Icône d'avion tournée selon le cap ("track"), couleur selon la catégorie
function creerIcone(avion) {
  const cap = Math.round(avion.track ?? avion.true_heading ?? 0);
  const classes = ["avion"];
  if (estJetAffaires(avion)) classes.push("jet");
  if (avion.alt_baro === "ground") classes.push("sol");
  if (avion.hex === avionSelectionne) classes.push("choisi");
  const etiquette = echapper(avion.r || (avion.flight || "").trim() || "");
  return L.divIcon({
    className: "",
    iconSize: [36, 36],
    iconAnchor: [18, 18],
    html: `<div class="${classes.join(" ")}">
             <svg viewBox="0 0 24 24" style="transform:rotate(${cap}deg)">
               <path d="M12 2c.8 0 1.3.9 1.3 2v5.2l7.7 4.6v2l-7.7-2.3v4.6l2.2 1.7V21L12 20l-3.5 1v-1.2l2.2-1.7v-4.6L3 15.8v-2l7.7-4.6V4c0-1.1.5-2 1.3-2z"/>
             </svg>
             ${filtreJets && etiquette ? `<span class="etiquette">${etiquette}</span>` : ""}
           </div>`,
  });
}

// ---------------------------------------------------------------------
//  Fiche de l'avion touché
// ---------------------------------------------------------------------
function afficherFiche() {
  const fiche = document.getElementById("fiche");
  if (!avionSelectionne) { fiche.classList.add("cachee"); return; }
  const avion = derniersAvions.find((a) => a.hex === avionSelectionne);
  const contenu = document.getElementById("fiche-contenu");
  fiche.classList.remove("cachee");

  if (!avion) {
    contenu.innerHTML = `<p class="discret">Signal perdu pour cet avion.</p>`;
    return;
  }

  // Altitude : l'API donne des pieds, ou "ground" si l'avion est au sol
  let altitude = "inconnue";
  if (avion.alt_baro === "ground") altitude = "au sol";
  else if (typeof avion.alt_baro === "number") {
    altitude = `${nombreFr(avion.alt_baro)} ft (${nombreFr(Math.round(avion.alt_baro * 0.3048))} m)`;
  }
  const vitesse = typeof avion.gs === "number"
    ? `${Math.round(avion.gs)} nœuds (${nombreFr(Math.round(avion.gs * 1.852))} km/h)` : "inconnue";
  const distance = distanceKm(config.aeroport.lat, config.aeroport.lon, avion.lat, avion.lon);
  const type = String(avion.t || "").toUpperCase();
  const modele = MODELES[type];

  let html = `
    <div class="fiche-titre">${echapper(avion.r || "Immat. inconnue")}</div>
    <div class="fiche-grille">
      <div><span>Indicatif</span>${echapper((avion.flight || "–").trim())}</div>
      <div><span>Type</span>${echapper(type || "–")}</div>
      <div><span>Altitude</span>${altitude}</div>
      <div><span>Vitesse</span>${vitesse}</div>
      <div><span>Distance LFPB</span>${distance.toFixed(1).replace(".", ",")} km</div>
      <div><span>Exploitant</span>${echapper(avion.ownOp || "–")}</div>
    </div>`;

  if (modele) {
    html += `
    <div class="fiche-modele">
      <div class="fiche-sous-titre">${echapper(modele.constructeur)} ${echapper(modele.nom)}</div>
      <div class="fiche-grille">
        <div><span>Autonomie</span>≈ ${nombreFr(modele.autonomie_km)} km</div>
        <div><span>Passagers</span>${echapper(modele.passagers)}</div>
        <div><span>Mise en service</span>${modele.service}</div>
      </div>
      <p class="discret">Valeurs indicatives.</p>
    </div>`;
  } else {
    html += `<p class="discret">${echapper(avion.desc || "")} — pas de fiche pour ce type.</p>`;
  }
  contenu.innerHTML = html;
}

function fermerFiche() {
  avionSelectionne = null;
  dessinerAvions();
}

// ---------------------------------------------------------------------
//  Boutons
// ---------------------------------------------------------------------
function basculerFiltre() {
  filtreJets = !filtreJets;
  localStorage.setItem("filtreJets", filtreJets ? "oui" : "non");
  mettreAJourBoutons();
  dessinerAvions();
}

function changerRayon() {
  // Passe au rayon suivant de la liste (10 → 25 → 50 → 10…)
  const liste = config.carte.rayons_proposes_nm;
  const i = liste.indexOf(rayonNm);
  rayonNm = liste[(i + 1) % liste.length];
  localStorage.setItem("rayonNm", rayonNm);
  cercle.setRadius(rayonNm * 1852);
  carte.fitBounds(cercle.getBounds());
  mettreAJourBoutons();
  lancerMinuterie(); // nouvelle requête tout de suite
}

function mettreAJourBoutons() {
  const btn = document.getElementById("btn-filtre");
  btn.textContent = filtreJets ? "Jets d'affaires" : "Tout le trafic";
  btn.classList.toggle("actif", filtreJets);
  document.getElementById("btn-rayon").textContent = `${rayonNm} NM`;
}

function afficherEtat(texte, erreur = false) {
  const el = document.getElementById("etat");
  el.textContent = texte;
  el.classList.toggle("erreur", erreur);
}
