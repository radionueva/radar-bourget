// =====================================================================
//  Relais Vercel — NÉCESSAIRE : adsb.lol n'autorise pas les appels venant
//  directement d'une page web (pas d'en-tête CORS). Le relais, lui, est
//  un petit serveur : il appelle l'API et renvoie la réponse au téléphone.
//  Adresse une fois déployé : https://<votre-projet>.vercel.app/api/avions
//  Paramètres : ?lat=48.9694&lon=2.4419&rayon=25
//  Il essaie adsb.lol puis airplanes.live, et garde la réponse 10 s en
//  cache pour ménager les API si plusieurs écrans sont ouverts.
// =====================================================================
const SOURCES = [
  ["adsb.lol", (la, lo, r) => `https://api.adsb.lol/v2/point/${la}/${lo}/${r}`],
  // Secours : airplanes.live exige une clé API. Elle se range dans Vercel
  // (Settings > Environment Variables > AIRPLANES_LIVE_KEY), jamais dans le code.
  // Sans clé, le secours est simplement sauté.
  ["airplanes.live", (la, lo, r) => `https://api.airplanes.live/v2/point/${la}/${lo}/${r}`],
];
const CLE_AIRPLANES_LIVE = process.env.AIRPLANES_LIVE_KEY || "";

module.exports = async function handler(req, res) {
  // Valeurs bornées : on n'accepte que des nombres raisonnables
  const lat = Math.min(90, Math.max(-90, Number(req.query.lat) || 48.9694)).toFixed(4);
  const lon = Math.min(180, Math.max(-180, Number(req.query.lon) || 2.4419)).toFixed(4);
  const rayon = Math.min(100, Math.max(1, Math.round(Number(req.query.rayon) || 25)));

  res.setHeader("Access-Control-Allow-Origin", "*");
  for (const [nom, url] of SOURCES) {
    const entetes = { "User-Agent": "radar-bourget (projet perso)" };
    if (nom === "airplanes.live") {
      if (!CLE_AIRPLANES_LIVE) continue;
      entetes["X-API-Key"] = CLE_AIRPLANES_LIVE;
    }
    try {
      const r = await fetch(url(lat, lon, rayon), {
        headers: entetes,
        signal: AbortSignal.timeout(8000),
      });
      if (!r.ok) continue;
      const donnees = await r.json();
      res.setHeader("Cache-Control", "s-maxage=10, stale-while-revalidate=5");
      return res.status(200).json({ ac: donnees.ac || [], source: nom });
    } catch (e) {
      // on passe à la source suivante
    }
  }
  return res.status(502).json({ ac: [], erreur: "Aucune source disponible" });
}
