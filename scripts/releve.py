#!/usr/bin/env python3
"""
Relevé automatique des jets d'affaires au Bourget.

Lancé toutes les 15 minutes par GitHub Actions (.github/workflows/releve.yml).
À chaque lancement, il interroge l'API plusieurs fois (par défaut 10 fois,
une fois par minute) pour ne pas rater les atterrissages, qui ne restent
que quelques minutes à basse altitude.

Un mouvement (arrivée ou départ) est noté dans data/mouvements.csv si :
  - c'est un jet d'affaires (code type dans la liste de config.json),
  - ET il vole bas près du Bourget (moins de 4 km, sous 2 000 ft),
  - ET il n'est pas dans le couloir d'approche des pistes sud de Roissy
    (Roissy n'est qu'à 10 km : sans ce test, on noterait ses avions).
Arrivée ou départ : d'après la vitesse verticale (descend / monte), ou, en
palier, selon que l'avion se dirige vers le Bourget ou s'en éloigne.
Un avion peut être noté plusieurs fois par jour (aller-retour) ; plusieurs
observations du même mouvement ne comptent qu'une fois.
La provenance / destination est ajoutée la nuit suivante (complement.py).

Aucune bibliothèque à installer : uniquement Python standard.
"""

import json
import math
import os
import sys
import time
import urllib.request
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import journal

RACINE = Path(__file__).resolve().parent.parent
FICHIER_CONFIG = RACINE / "config.json"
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


def cap_vers(lat1, lon1, lat2, lon2):
    """Cap (degrés, 0 = nord) pour aller du point 1 au point 2."""
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dl = math.radians(lon2 - lon1)
    y = math.sin(dl) * math.cos(p2)
    x = math.cos(p1) * math.sin(p2) - math.sin(p1) * math.cos(p2) * math.cos(dl)
    return math.degrees(math.atan2(y, x)) % 360


# ---------------------------------------------------------------------------
#  Règle "c'est un mouvement du Bourget"
# ---------------------------------------------------------------------------
def est_mouvement_bourget(avion, config):
    """Renvoie 'arrivée' ou 'départ' si l'avion doit être noté, sinon None.
    Les avions au sol ne sont pas notés : impossible de savoir s'ils
    viennent d'arriver ou vont partir (le complément de nuit les rattrape)."""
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

    if not isinstance(alt, (int, float)):  # "ground" (au sol) ou inconnu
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
    # En palier : l'avion se dirige-t-il vers le Bourget ?
    cap = avion.get("track")
    if cap is None:
        return None
    vers_bourget = cap_vers(lat, lon, aero["lat"], aero["lon"])
    ecart = abs((cap - vers_bourget + 180) % 360 - 180)  # 0 = pile vers le Bourget
    return "arrivée" if ecart < 90 else "départ"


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
    maintenant = (maintenant or datetime.now(PARIS)).replace(second=0, microsecond=0)
    lignes = journal.lire()
    nouvelles = []
    for avion in avions:
        sens = est_mouvement_bourget(avion, config)
        if not sens:
            continue
        hexa = str(avion.get("hex", "")).lower()
        # L'immatriculation, ou à défaut le code hexadécimal
        immat = (avion.get("r") or f"hex:{hexa}").strip().upper()
        if journal.trouver(lignes, immat, hexa, sens, maintenant):
            continue  # même mouvement déjà noté
        ligne = {
            "date": maintenant.strftime("%Y-%m-%d"),
            "heure_paris": maintenant.strftime("%H:%M"),
            "immatriculation": immat,
            "indicatif": (avion.get("flight") or "").strip(),
            "type": str(avion.get("t", "")).upper(),
            "sens": sens,
            "aeroport": "",
            "hex": hexa,
            "source": "radar",
        }
        lignes.append(ligne)
        nouvelles.append(ligne)
    if nouvelles:
        journal.ecrire(lignes)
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
