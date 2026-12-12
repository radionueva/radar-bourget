#!/usr/bin/env python3
"""
Relevé automatique des jets d'affaires au Bourget.

Lancé toutes les 15 minutes par GitHub Actions (.github/workflows/releve.yml).
À chaque lancement, il interroge l'API plusieurs fois (par défaut 10 fois,
une fois par minute) pour ne pas rater les atterrissages, qui ne restent
que quelques minutes à basse altitude.

Un avion est noté dans data/mouvements.csv si :
  - c'est un jet d'affaires (code type dans la liste de config.json),
  - ET il est près du Bourget :
       * au sol à moins de 2 km de l'aéroport,
       * ou en vol, à moins de 4 km et sous 2 000 ft,
  - ET il n'est pas dans le couloir d'approche des pistes sud de Roissy
    (Roissy n'est qu'à 10 km : sans ce test, on noterait ses avions).
Chaque immatriculation n'est notée qu'une fois par jour (heure de Paris).

Aucune bibliothèque à installer : uniquement Python standard.
"""

import csv
import json
import math
import os
import sys
import time
import urllib.request
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

RACINE = Path(__file__).resolve().parent.parent
FICHIER_CONFIG = RACINE / "config.json"
FICHIER_CSV = RACINE / "data" / "mouvements.csv"
COLONNES = ["date", "heure_paris", "immatriculation", "indicatif", "type", "sens"]
PARIS = ZoneInfo("Europe/Paris")

# Sources, dans l'ordre d'essai. airplanes.live = secours : 1 requête/s max
# (on l'appelle au plus une fois par minute) et une clé API est exigée.
# La clé se range dans un "secret" GitHub nommé AIRPLANES_LIVE_KEY ; sans
# clé, le secours est sauté.
CLE_AIRPLANES_LIVE = os.environ.get("AIRPLANES_LIVE_KEY", "")
SOURCES = [
    ("adsb.lol", "https://api.adsb.lol/v2/point/{lat}/{lon}/{nm}"),
    ("airplanes.live", "https://api.airplanes.live/v2/point/{lat}/{lon}/{nm}"),
]
RAYON_REQUETE_NM = 5  # petite zone : suffisant pour le journal, et léger pour l'API


# ---------------------------------------------------------------------------
#  Géométrie
# ---------------------------------------------------------------------------
def distance_km(lat1, lon1, lat2, lon2):
    """Distance entre deux points (formule de haversine)."""
    r = 6371.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp, dl = p2 - p1, math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.asin(math.sqrt(a))


def ecart_axe_km(lat, lon, axe):
    """Distance (km) entre un point et une droite passant par (axe.lat, axe.lon)
    orientée selon axe.cap_deg. Calcul sur un plan local : précis à
    quelques mètres près sur une dizaine de kilomètres."""
    kx = 111.32 * math.cos(math.radians(axe["lat"]))  # km par degré de longitude
    ky = 110.57                                       # km par degré de latitude
    x = (lon - axe["lon"]) * kx
    y = (lat - axe["lat"]) * ky
    cap = math.radians(axe["cap_deg"])
    dx, dy = math.sin(cap), math.cos(cap)  # direction de l'axe (est, nord)
    return abs(x * dy - y * dx)


# ---------------------------------------------------------------------------
#  Règle "c'est un mouvement du Bourget"
# ---------------------------------------------------------------------------
def est_mouvement_bourget(avion, config):
    """Renvoie le sens ('au sol', 'arrivée', 'départ', 'en vol') si l'avion
    doit être noté, sinon None."""
    types = {t.upper() for t in config["jets_affaires"]}
    if str(avion.get("t", "")).upper() not in types:
        return None
    lat, lon = avion.get("lat"), avion.get("lon")
    if lat is None or lon is None:
        return None

    aero = config["aeroport"]
    regle = config["journal"]
    d = distance_km(aero["lat"], aero["lon"], lat, lon)
    alt = avion.get("alt_baro")

    if alt == "ground":
        return "au sol" if d <= regle["rayon_sol_km"] else None

    if not isinstance(alt, (int, float)):
        return None
    if d > regle["rayon_vol_km"] or alt > regle["altitude_max_ft"]:
        return None
    if ecart_axe_km(lat, lon, regle["couloir_roissy"]) < regle["couloir_roissy"]["demi_largeur_km"]:
        return None  # dans le couloir de Roissy : on ignore

    vario = avion.get("baro_rate") or avion.get("geom_rate") or 0
    if vario <= -300:
        return "arrivée"
    if vario >= 300:
        return "départ"
    return "en vol"


# ---------------------------------------------------------------------------
#  Fichier CSV
# ---------------------------------------------------------------------------
def lire_deja_notes(date_du_jour):
    """Ensemble des immatriculations déjà notées aujourd'hui."""
    if not FICHIER_CSV.exists():
        return set()
    with FICHIER_CSV.open(newline="", encoding="utf-8") as f:
        return {ligne["immatriculation"] for ligne in csv.DictReader(f)
                if ligne["date"] == date_du_jour}


def ajouter_lignes(lignes):
    FICHIER_CSV.parent.mkdir(parents=True, exist_ok=True)
    nouveau = not FICHIER_CSV.exists()
    with FICHIER_CSV.open("a", newline="", encoding="utf-8") as f:
        ecrivain = csv.DictWriter(f, fieldnames=COLONNES)
        if nouveau:
            ecrivain.writeheader()
        ecrivain.writerows(lignes)


# ---------------------------------------------------------------------------
#  API
# ---------------------------------------------------------------------------
def telecharger_avions(config):
    aero = config["aeroport"]
    for nom, modele_url in SOURCES:
        url = modele_url.format(lat=aero["lat"], lon=aero["lon"], nm=RAYON_REQUETE_NM)
        entetes = {"User-Agent": "radar-bourget (projet perso)"}
        if nom == "airplanes.live":
            if not CLE_AIRPLANES_LIVE:
                continue
            entetes["X-API-Key"] = CLE_AIRPLANES_LIVE
        try:
            req = urllib.request.Request(url, headers=entetes)
            with urllib.request.urlopen(req, timeout=20) as rep:
                return json.load(rep).get("ac") or [], nom
        except Exception as e:  # réseau, quota, panne…
            print(f"  ! {nom} indisponible : {e}")
    return [], None


def releve_unique(config, maintenant=None):
    """Un passage : interroge l'API et ajoute les nouveaux mouvements."""
    avions, source = telecharger_avions(config)
    maintenant = maintenant or datetime.now(PARIS)
    date = maintenant.strftime("%Y-%m-%d")
    deja = lire_deja_notes(date)
    nouvelles = []
    for avion in avions:
        sens = est_mouvement_bourget(avion, config)
        if not sens:
            continue
        # Clé du jour : l'immatriculation, ou à défaut le code hexadécimal
        immat = (avion.get("r") or f"hex:{avion.get('hex', '?')}").strip().upper()
        if immat in deja:
            continue
        deja.add(immat)
        nouvelles.append({
            "date": date,
            "heure_paris": maintenant.strftime("%H:%M"),
            "immatriculation": immat,
            "indicatif": (avion.get("flight") or "").strip(),
            "type": str(avion.get("t", "")).upper(),
            "sens": sens,
        })
    if nouvelles:
        ajouter_lignes(nouvelles)
    print(f"{maintenant:%H:%M:%S} · {source or 'aucune source'} · "
          f"{len(avions)} avion(s) dans la zone · {len(nouvelles)} nouveau(x)")
    for l in nouvelles:
        print(f"  + {l['immatriculation']} {l['type']} {l['sens']}")
    return len(nouvelles)


def main():
    config = json.loads(FICHIER_CONFIG.read_text(encoding="utf-8"))
    regle = config["journal"]
    nb = int(sys.argv[1]) if len(sys.argv) > 1 else regle["nb_releves_par_execution"]
    total = 0
    for i in range(nb):
        total += releve_unique(config)
        if i < nb - 1:
            time.sleep(regle["pause_entre_releves_s"])
    print(f"Terminé : {total} mouvement(s) ajouté(s).")


if __name__ == "__main__":
    main()
