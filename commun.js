// =====================================================================
//  Petites fonctions partagées par la carte et la page Historique
// =====================================================================

// Charge config.json (le fichier de réglages). "no-cache" : on veut
// toujours la dernière version après une modification.
async function chargerConfig() {
  const reponse = await fetch("config.json", { cache: "no-cache" });
  if (!reponse.ok) throw new Error("config.json introuvable");
  return reponse.json();
}

// Distance en kilomètres entre deux points (formule de haversine).
function distanceKm(lat1, lon1, lat2, lon2) {
  const R = 6371; // rayon de la Terre en km
  const rad = (d) => (d * Math.PI) / 180;
  const dLat = rad(lat2 - lat1);
  const dLon = rad(lon2 - lon1);
  const a = Math.sin(dLat / 2) ** 2 +
            Math.cos(rad(lat1)) * Math.cos(rad(lat2)) * Math.sin(dLon / 2) ** 2;
  return 2 * R * Math.asin(Math.sqrt(a));
}

// Nombre avec espace des milliers à la française : 11000 -> "11 000"
function nombreFr(n) {
  return Number(n).toLocaleString("fr-FR");
}

// Protège un texte avant de l'insérer dans la page (évite toute injection
// de code si l'API renvoyait un contenu inattendu).
function echapper(texte) {
  return String(texte ?? "").replace(/[&<>"']/g, (c) => ({
    "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;",
  }[c]));
}
