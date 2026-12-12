"""
Lecture et écriture du journal data/mouvements.csv.
Partagé par le relevé (releve.py) et le complément de nuit (complement.py).

Colonnes du journal :
  date, heure_paris   jour et heure (heure de Paris) du mouvement
  immatriculation     ex. F-HDLM (ou "hex:xxxxxx" si l'avion la masque)
  indicatif           indicatif radio du vol, ex. NJE2ZP
  type                code type OACI, ex. FA7X
  sens                "arrivée" ou "départ"
  aeroport            code OACI de la provenance (arrivée) ou de la
                      destination (départ), rempli la nuit suivante par
                      OpenSky ; vide si inconnu
  hex                 identifiant unique du transpondeur (sert à recouper)
  source              "radar" (relevé adsb.lol) ou "opensky" (ajouté la nuit)
"""

import csv
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

RACINE = Path(__file__).resolve().parent.parent
FICHIER_CSV = RACINE / "data" / "mouvements.csv"
COLONNES = ["date", "heure_paris", "immatriculation", "indicatif", "type",
            "sens", "aeroport", "hex", "source"]
PARIS = ZoneInfo("Europe/Paris")

# Deux observations du même avion, dans le même sens, à moins de 90 minutes
# d'écart, sont le même mouvement (une approche dure quelques minutes, mais
# le relevé peut voir l'avion plusieurs fois).
ECART_MEME_MOUVEMENT_MIN = 90


def lire():
    """Toutes les lignes du journal (liste de dictionnaires). Les anciennes
    lignes, d'avant l'ajout de colonnes, sont complétées par des vides."""
    if not FICHIER_CSV.exists():
        return []
    with FICHIER_CSV.open(newline="", encoding="utf-8") as f:
        return [{c: (ligne.get(c) or "") for c in COLONNES} for ligne in csv.DictReader(f)]


def ecrire(lignes):
    """Réécrit tout le journal, trié par date et heure."""
    FICHIER_CSV.parent.mkdir(parents=True, exist_ok=True)
    lignes = sorted(lignes, key=lambda l: (l["date"], l["heure_paris"]))
    with FICHIER_CSV.open("w", newline="", encoding="utf-8") as f:
        ecrivain = csv.DictWriter(f, fieldnames=COLONNES, extrasaction="ignore")
        ecrivain.writeheader()
        ecrivain.writerows(lignes)


def moment(ligne):
    """Date et heure d'une ligne, à l'heure de Paris."""
    return datetime.strptime(f"{ligne['date']} {ligne['heure_paris']}", "%Y-%m-%d %H:%M").replace(tzinfo=PARIS)


def meme_avion(ligne, immat, hexa):
    if hexa and ligne["hex"]:
        return ligne["hex"].lower() == hexa.lower()
    return bool(immat) and ligne["immatriculation"].upper() == immat.upper()


def trouver(lignes, immat, hexa, sens, quand, ecart_min=ECART_MEME_MOUVEMENT_MIN):
    """La ligne qui correspond au même mouvement (même avion, même sens,
    heure proche), ou None."""
    for ligne in lignes:
        if ligne["sens"] != sens or not meme_avion(ligne, immat, hexa):
            continue
        if abs((moment(ligne) - quand).total_seconds()) <= ecart_min * 60:
            return ligne
    return None
