// =====================================================================
//  Page Historique : lit data/mouvements.csv (rempli par le relevé
//  automatique et complété chaque matin par OpenSky) et
//  data/aeroports.json (noms des aéroports).
// =====================================================================

let AEROPORTS = {}; // code OACI -> { nom, ville, pays }

afficherHistorique().catch((e) => {
  document.getElementById("maj").textContent = "Impossible de lire le journal : " + e.message;
});

async function afficherHistorique() {
  const [reponse, reponseAeroports] = await Promise.all([
    fetch("data/mouvements.csv", { cache: "no-cache" }),
    fetch("data/aeroports.json", { cache: "no-cache" }).catch(() => null),
  ]);
  if (!reponse.ok) throw new Error("HTTP " + reponse.status);
  if (reponseAeroports && reponseAeroports.ok) AEROPORTS = await reponseAeroports.json();
  const lignes = lireCsv(await reponse.text());

  const aujourdhui = dateParis(new Date());
  const hier = dateParis(new Date(Date.now() - 86400000));

  // --- Aujourd'hui ---
  const duJour = lignes.filter((l) => l.date === aujourdhui);
  document.getElementById("nb-jour").textContent =
    `${duJour.length} mouvement${duJour.length > 1 ? "s" : ""}`;
  document.getElementById("detail-jour").textContent = duJour.length
    ? `${compter(duJour, "arrivée")} arrivée(s) · ${compter(duJour, "départ")} départ(s) · provenances et destinations ajoutées demain matin`
    : "";
  document.getElementById("liste-jour").innerHTML = duJour.length
    ? listeMouvements(duJour)
    : `<p class="discret">Aucun mouvement relevé pour l'instant aujourd'hui.</p>`;

  // --- Hier (complété par OpenSky) ---
  const dHier = lignes.filter((l) => l.date === hier);
  document.getElementById("detail-hier").textContent = dHier.length
    ? `${compter(dHier, "arrivée")} arrivée(s) · ${compter(dHier, "départ")} départ(s)`
    : "";
  document.getElementById("liste-hier").innerHTML = dHier.length
    ? listeMouvements(dHier)
    : `<p class="discret">Aucun mouvement relevé hier.</p>`;

  // --- 7 derniers jours : arrivées / départs par jour ---
  const jours = [];
  for (let i = 0; i < 7; i++) {
    const d = new Date(Date.now() - i * 86400000);
    const cle = dateParis(d);
    const duJourI = lignes.filter((l) => l.date === cle);
    jours.push({ libelle: libelleJour(d), nb: duJourI.length,
                 arr: compter(duJourI, "arrivée"), dep: compter(duJourI, "départ") });
  }
  const maxJour = Math.max(1, ...jours.map((j) => j.nb));
  const totalSemaine = jours.reduce((s, j) => s + j.nb, 0);
  document.getElementById("semaine").innerHTML =
    `<div class="discret">Total : ${totalSemaine} mouvement(s)</div>` +
    jours.map((j) => `
      <div class="ligne" style="display:block">
        <div style="display:flex;justify-content:space-between">
          <span>${j.libelle}</span>
          <span><span class="petit">← ${j.arr} · → ${j.dep}</span> <strong>${j.nb}</strong></span>
        </div>
        <div class="barre" style="width:${(j.nb / maxJour) * 100}%"></div>
      </div>`).join("");

  // --- Top des modèles du mois ---
  const mois = aujourdhui.slice(0, 7); // "AAAA-MM"
  const duMois = lignes.filter((l) => l.date.startsWith(mois));
  document.getElementById("top-mois").innerHTML =
    classement(duMois.map((l) => l.type), (type) =>
      `${echapper(nomModele(type))} <span class="petit">${echapper(type)}</span>`) ||
    `<p class="discret">Pas encore de données ce mois-ci.</p>`;

  // --- Provenances et destinations du mois ---
  document.getElementById("top-aeroports").innerHTML =
    classement(duMois.filter((l) => l.aeroport).map((l) => l.aeroport), (code) =>
      nomAeroport(code) === code ? echapper(code)
        : `${echapper(nomAeroport(code))} <span class="petit">${echapper(code)}</span>`) ||
    `<p class="discret">Pas encore de données : elles arrivent chaque matin avec OpenSky.</p>`;

  const dernier = lignes[lignes.length - 1];
  document.getElementById("maj").textContent = dernier
    ? `Dernier mouvement noté : ${dernier.date.split("-").reverse().join("/")} à ${dernier.heure_paris}`
    : "Le journal est encore vide : le premier relevé arrivera bientôt.";
}

// Liste des mouvements, le plus récent en haut
function listeMouvements(lignes) {
  return lignes.slice().reverse().map((l) => {
    const arrivee = l.sens === "arrivée";
    let trajet;
    if (l.aeroport) trajet = `${arrivee ? "← de" : "→ vers"} ${echapper(nomAeroport(l.aeroport))}`;
    else if (l.sens === "arrivée" || l.sens === "départ") trajet = arrivee ? "← arrivée" : "→ départ";
    else trajet = echapper(l.sens); // anciennes lignes ("au sol", "en vol")
    return `
      <div class="ligne">
        <div><strong>${echapper(l.immatriculation)}</strong>
             <span class="petit">${echapper(nomModele(l.type))}</span><br>
             <span class="petit">${trajet}</span></div>
        <div class="petit" style="text-align:right">${echapper(l.heure_paris)}</div>
      </div>`;
  }).join("");
}

// Classement (top 10) avec barres
function classement(valeurs, libelle) {
  const compte = {};
  valeurs.forEach((v) => { compte[v] = (compte[v] || 0) + 1; });
  const top = Object.entries(compte).sort((a, b) => b[1] - a[1]).slice(0, 10);
  if (!top.length) return "";
  const max = top[0][1];
  return top.map(([v, nb], i) => `
    <div class="ligne" style="display:block">
      <div style="display:flex;justify-content:space-between">
        <span>${i + 1}. ${libelle(v)}</span><strong>${nb}</strong>
      </div>
      <div class="barre" style="width:${(nb / max) * 100}%"></div>
    </div>`).join("");
}

function compter(lignes, sens) {
  return lignes.filter((l) => l.sens === sens).length;
}

// Lecture d'un CSV simple (pas de virgule dans les valeurs)
function lireCsv(texte) {
  const [entete, ...reste] = texte.trim().split(/\r?\n/);
  const colonnes = entete.split(",");
  return reste.filter(Boolean).map((ligne) => {
    const valeurs = ligne.split(",");
    return Object.fromEntries(colonnes.map((c, i) => [c, valeurs[i] ?? ""]));
  });
}

// Date "AAAA-MM-JJ" à l'heure de Paris (le format du CSV)
function dateParis(d) {
  return d.toLocaleDateString("sv-SE", { timeZone: "Europe/Paris" });
}

function libelleJour(d) {
  const t = d.toLocaleDateString("fr-FR", { timeZone: "Europe/Paris", weekday: "long", day: "numeric", month: "short" });
  return t.charAt(0).toUpperCase() + t.slice(1);
}

function nomModele(type) {
  const m = MODELES[type];
  return m ? `${m.constructeur} ${m.nom}` : type;
}

// "Nice" plutôt que le nom complet quand la ville est connue
function nomAeroport(code) {
  const a = AEROPORTS[code];
  if (!a) return code;
  return a.ville || a.nom;
}
