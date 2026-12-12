// =====================================================================
//  Page Historique : lit data/mouvements.csv (rempli par le relevé
//  automatique) et affiche le jour, la semaine et le top du mois.
// =====================================================================

afficherHistorique().catch((e) => {
  document.getElementById("maj").textContent = "Impossible de lire le journal : " + e.message;
});

async function afficherHistorique() {
  const reponse = await fetch("data/mouvements.csv", { cache: "no-cache" });
  if (!reponse.ok) throw new Error("HTTP " + reponse.status);
  const lignes = lireCsv(await reponse.text());

  const aujourdhui = dateParis(new Date());
  const duJour = lignes.filter((l) => l.date === aujourdhui);

  // --- Aujourd'hui : nombre + liste (la plus récente en haut) ---
  document.getElementById("nb-jour").textContent =
    `${duJour.length} passage${duJour.length > 1 ? "s" : ""}`;
  document.getElementById("liste-jour").innerHTML = duJour.length
    ? duJour.slice().reverse().map((l) => `
        <div class="ligne">
          <div><strong>${echapper(l.immatriculation)}</strong>
               <span class="petit">${echapper(nomModele(l.type))}</span></div>
          <div class="petit">${echapper(l.heure_paris)} · ${echapper(l.sens)}</div>
        </div>`).join("")
    : `<p class="discret">Aucun passage relevé pour l'instant aujourd'hui.</p>`;

  // --- 7 derniers jours : un total par jour, avec une barre ---
  const jours = [];
  for (let i = 0; i < 7; i++) {
    const d = new Date(Date.now() - i * 86400000);
    const cle = dateParis(d);
    jours.push({ cle, libelle: libelleJour(d), nb: lignes.filter((l) => l.date === cle).length });
  }
  const maxJour = Math.max(1, ...jours.map((j) => j.nb));
  const totalSemaine = jours.reduce((s, j) => s + j.nb, 0);
  document.getElementById("semaine").innerHTML =
    `<div class="discret">Total : ${totalSemaine}</div>` +
    jours.map((j) => `
      <div class="ligne" style="display:block">
        <div style="display:flex;justify-content:space-between"><span>${j.libelle}</span><strong>${j.nb}</strong></div>
        <div class="barre" style="width:${(j.nb / maxJour) * 100}%"></div>
      </div>`).join("");

  // --- Top des modèles du mois en cours ---
  const mois = aujourdhui.slice(0, 7); // "AAAA-MM"
  const compte = {};
  lignes.filter((l) => l.date.startsWith(mois))
        .forEach((l) => { compte[l.type] = (compte[l.type] || 0) + 1; });
  const top = Object.entries(compte).sort((a, b) => b[1] - a[1]).slice(0, 10);
  const maxTop = top.length ? top[0][1] : 1;
  document.getElementById("top-mois").innerHTML = top.length
    ? top.map(([type, nb], i) => `
        <div class="ligne" style="display:block">
          <div style="display:flex;justify-content:space-between">
            <span>${i + 1}. ${echapper(nomModele(type))} <span class="petit">${echapper(type)}</span></span>
            <strong>${nb}</strong>
          </div>
          <div class="barre" style="width:${(nb / maxTop) * 100}%"></div>
        </div>`).join("")
    : `<p class="discret">Pas encore de données ce mois-ci.</p>`;

  const dernier = lignes[lignes.length - 1];
  document.getElementById("maj").textContent = dernier
    ? `Dernier passage noté : ${dernier.date.split("-").reverse().join("/")} à ${dernier.heure_paris}`
    : "Le journal est encore vide : le premier relevé arrivera bientôt.";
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
