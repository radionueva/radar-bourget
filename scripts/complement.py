#!/usr/bin/env python3
"""
Complément de nuit : provenance et destination des vols, grâce à OpenSky.

Lancé par la tâche "Relevé" (.github/workflows/releve.yml) : une fois par
jour, au premier relevé après 6 h (heure de Paris), ou à chaque lancement
manuel de la tâche.
OpenSky calcule chaque nuit, pour chaque aéroport, la liste des arrivées et
des départs de la veille, avec l'aéroport de départ et d'arrivée estimé de
chaque vol. Ce script :
  1. récupère les arrivées et départs du Bourget (LFPB) des 2 derniers jours ;
  2. complète les lignes du journal qui correspondent (même avion, même sens,
     heure proche) avec la provenance (arrivée) ou la destination (départ) ;
  3. ajoute les mouvements de jets d'affaires que le relevé a ratés (le type
     de l'avion vient de la base publique tar1090-db, celle d'adsb.lol) ;
  4. met à jour data/aeroports.json (code OACI -> nom de l'aéroport), d'après
     la base publique OurAirports (domaine public).

Identifiants OpenSky : deux "secrets" GitHub, OPENSKY_CLIENT_ID et
OPENSKY_CLIENT_SECRET (voir README). Sans eux, le script ne fait rien.
Aucune bibliothèque à installer : uniquement Python standard.
"""

import csv
import gzip
import io
import json
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timedelta
from pathlib import Path

import journal

RACINE = Path(__file__).resolve().parent.parent
FICHIER_CONFIG = RACINE / "config.json"
FICHIER_AEROPORTS = RACINE / "data" / "aeroports.json"
FICHIER_DERNIER = RACINE / "data" / "complement_dernier.txt"  # date du dernier complément réussi
HEURE_MIN = 6  # OpenSky calcule les vols de la veille pendant la nuit
PARIS = journal.PARIS

URL_JETON = "https://auth.opensky-network.org/auth/realms/opensky-network/protocol/openid-connect/token"
URL_API = "https://opensky-network.org/api"
# Base publique des aéroports (domaine public) : https://ourairports.com ~12 Mo
URL_BASE_AEROPORTS = "https://raw.githubusercontent.com/davidmegginson/ourairports-data/main/airports.csv"
# Base publique des avions (code hexadécimal -> immatriculation, type) :
# https://github.com/wiedehopf/tar1090-db, utilisée par adsb.lol. ~9 Mo.
URL_BASE_AVIONS = "https://raw.githubusercontent.com/wiedehopf/tar1090-db/csv/aircraft.csv.gz"
ENTETES = {"User-Agent": "radar-bourget (projet perso)"}
NB_JOURS = 2           # on (re)traite hier et avant-hier : OpenSky a parfois du retard
ECART_RECOUPEMENT_MIN = 60


# ---------------------------------------------------------------------------
#  Appels réseau
# ---------------------------------------------------------------------------
def requete_json(url, entetes=None, donnees=None):
    """GET (ou POST si donnees) et décodage JSON. Renvoie None si 404."""
    corps = urllib.parse.urlencode(donnees).encode() if donnees else None
    req = urllib.request.Request(url, data=corps, headers=dict(ENTETES, **(entetes or {})))
    try:
        with urllib.request.urlopen(req, timeout=60) as rep:
            return json.load(rep)
    except urllib.error.HTTPError as e:
        if e.code == 404:  # OpenSky répond 404 quand il n'y a aucun vol
            return None
        raise


def jeton_opensky(client_id, client_secret):
    """Jeton d'accès OpenSky (connexion OAuth2 "client credentials")."""
    rep = requete_json(URL_JETON, donnees={
        "grant_type": "client_credentials",
        "client_id": client_id,
        "client_secret": client_secret,
    })
    return rep["access_token"]


def vols_opensky(jeton, sens, aeroport, debut, fin):
    """Arrivées (sens='arrival') ou départs (sens='departure') d'un aéroport
    entre deux instants (secondes Unix)."""
    params = urllib.parse.urlencode({"airport": aeroport, "begin": debut, "end": fin})
    return requete_json(f"{URL_API}/flights/{sens}?{params}",
                        {"Authorization": f"Bearer {jeton}"}) or []


def charger_base_avions(types_utiles):
    """Télécharge la base tar1090-db et renvoie {hex: (immatriculation, type)},
    limitée aux types qui nous intéressent (jets d'affaires) pour rester légère.
    Format d'une ligne : 4D0212;LX-ICE;GLF6;0001;GULFSTREAM G650;;;"""
    req = urllib.request.Request(URL_BASE_AVIONS, headers=ENTETES)
    with urllib.request.urlopen(req, timeout=120) as rep:
        donnees = gzip.decompress(rep.read()).decode("utf-8", errors="replace")
    base = {}
    for ligne in csv.reader(io.StringIO(donnees), delimiter=";"):
        if len(ligne) >= 3 and ligne[2].upper() in types_utiles:
            base[ligne[0].lower()] = (ligne[1].upper(), ligne[2].upper())
    return base


def lire_base_aeroports(texte_csv, codes):
    """Lit le CSV OurAirports et renvoie {code: {nom, ville, pays}} pour les
    codes demandés. La ville est coupée avant la virgule :
    "Farnborough, Hampshire" -> "Farnborough"."""
    base = {}
    for a in csv.DictReader(io.StringIO(texte_csv)):
        code = a.get("ident", "")
        if code in codes:
            base[code] = {"nom": a.get("name", ""),
                          "ville": (a.get("municipality") or "").split(",")[0].strip(),
                          "pays": a.get("iso_country", "")}
    return base


def charger_base_aeroports(codes):
    req = urllib.request.Request(URL_BASE_AEROPORTS, headers=ENTETES)
    with urllib.request.urlopen(req, timeout=120) as rep:
        return lire_base_aeroports(rep.read().decode("utf-8", errors="replace"), codes)


# ---------------------------------------------------------------------------
#  Recoupement avec le journal
# ---------------------------------------------------------------------------
def trouver_ligne(lignes, hexa, indicatif, sens, quand):
    """La ligne du journal qui correspond à ce vol OpenSky, ou None.
    On compare le code hexadécimal ; pour les anciennes lignes qui n'en ont
    pas, on compare l'indicatif."""
    for ligne in lignes:
        if ligne["sens"] != sens:
            continue
        if ligne["hex"]:
            if ligne["hex"].lower() != hexa:
                continue
        elif not indicatif or ligne["indicatif"].upper() != indicatif.upper():
            continue
        if abs((journal.moment(ligne) - quand).total_seconds()) <= ECART_RECOUPEMENT_MIN * 60:
            return ligne
    return None


def traiter_vol(vol, sens, lignes, types_jets, base_avions):
    """Complète ou ajoute une ligne pour un vol OpenSky. Renvoie 'complété',
    'ajouté' ou None. base_avions : {hex: (immatriculation, type)}."""
    hexa = (vol.get("icao24") or "").lower()
    indicatif = (vol.get("callsign") or "").strip()
    if sens == "arrivée":
        instant, autre = vol.get("lastSeen"), vol.get("estDepartureAirport")
    else:
        instant, autre = vol.get("firstSeen"), vol.get("estArrivalAirport")
    if not hexa or not instant:
        return None
    quand = datetime.fromtimestamp(instant, PARIS).replace(second=0, microsecond=0)
    autre = (autre or "").upper()

    ligne = trouver_ligne(lignes, hexa, indicatif, sens, quand)
    if ligne:
        modifie = False
        if autre and not ligne["aeroport"]:
            ligne["aeroport"] = autre
            modifie = True
        if not ligne["hex"]:
            ligne["hex"] = hexa
            modifie = True
        return "complété" if modifie else None

    # Mouvement raté par le relevé : on l'ajoute seulement si c'est un jet
    # d'affaires. Le type vient de la base d'avions, ou du journal (avion déjà vu).
    fiche = base_avions.get(hexa)
    if not fiche:
        deja_vu = next((l for l in lignes if l["hex"].lower() == hexa and l["type"]), None)
        fiche = (deja_vu["immatriculation"], deja_vu["type"]) if deja_vu else ("", "")
    immat, type_oaci = fiche
    if type_oaci not in types_jets:
        return None
    lignes.append({
        "date": quand.strftime("%Y-%m-%d"),
        "heure_paris": quand.strftime("%H:%M"),
        "immatriculation": immat or f"HEX:{hexa.upper()}",
        "indicatif": indicatif,
        "type": type_oaci,
        "sens": sens,
        "aeroport": autre,
        "hex": hexa,
        "source": "opensky",
    })
    return "ajouté"


def bornes_jour_paris(jour):
    """Début et fin (secondes Unix) d'un jour, à l'heure de Paris."""
    debut = datetime(jour.year, jour.month, jour.day, tzinfo=PARIS)
    fin = debut + timedelta(days=1) - timedelta(seconds=1)
    return int(debut.timestamp()), int(fin.timestamp())


def mettre_a_jour_aeroports(lignes):
    """Reconstruit data/aeroports.json pour tous les aéroports du journal.
    Si la base OurAirports est indisponible, l'ancien fichier est gardé."""
    codes = {l["aeroport"] for l in lignes if l["aeroport"]}
    if not codes:
        return
    try:
        base = charger_base_aeroports(codes)
    except Exception as e:
        print(f"  ! base des aéroports indisponible ({e}) : noms inchangés.")
        return
    inconnus = sorted(codes - set(base))
    print(f"Aéroports : {len(base)} nommés" + (f", inconnus : {', '.join(inconnus)}" if inconnus else ""))
    FICHIER_AEROPORTS.write_text(json.dumps(base, ensure_ascii=False, indent=1, sort_keys=True) + "\n",
                                 encoding="utf-8")


def main(forcer=False):
    aujourdhui = datetime.now(PARIS).date()
    dernier = FICHIER_DERNIER.read_text().strip() if FICHIER_DERNIER.exists() else ""
    if not forcer and (dernier == aujourdhui.isoformat() or datetime.now(PARIS).hour < HEURE_MIN):
        print(f"Complément OpenSky : pas maintenant (dernier : {dernier or 'jamais'}).")
        return
    client_id = os.environ.get("OPENSKY_CLIENT_ID", "")
    client_secret = os.environ.get("OPENSKY_CLIENT_SECRET", "")
    if not client_id or not client_secret:
        print("Identifiants OpenSky absents (secrets OPENSKY_CLIENT_ID / OPENSKY_CLIENT_SECRET) : rien à faire.")
        return

    config = json.loads(FICHIER_CONFIG.read_text(encoding="utf-8"))
    types_jets = {t.upper() for t in config["jets_affaires"]}
    code_aeroport = config["aeroport"].get("code_oaci", "LFPB")
    jeton = jeton_opensky(client_id, client_secret)
    lignes = journal.lire()
    try:
        base_avions = charger_base_avions(types_jets)
        print(f"Base d'avions : {len(base_avions)} jets d'affaires connus.")
    except Exception as e:
        # Sans la base, on complète quand même provenances et destinations
        print(f"  ! base d'avions indisponible ({e}) : pas d'ajout de mouvements cette fois.")
        base_avions = {}
    bilan = {"complété": 0, "ajouté": 0}

    for n in range(NB_JOURS, 0, -1):
        jour = aujourdhui - timedelta(days=n)
        debut, fin = bornes_jour_paris(jour)
        for sens_api, sens in (("arrival", "arrivée"), ("departure", "départ")):
            vols = vols_opensky(jeton, sens_api, code_aeroport, debut, fin)
            print(f"{jour} · {sens}s OpenSky : {len(vols)} vol(s)")
            for vol in vols:
                resultat = traiter_vol(vol, sens, lignes, types_jets, base_avions)
                if resultat:
                    bilan[resultat] += 1
            time.sleep(1)

    journal.ecrire(lignes)
    mettre_a_jour_aeroports(lignes)
    FICHIER_DERNIER.write_text(aujourdhui.isoformat() + "\n")
    print(f"Terminé : {bilan['complété']} ligne(s) complétée(s), {bilan['ajouté']} mouvement(s) ajouté(s).")


if __name__ == "__main__":
    try:
        main(forcer="--forcer" in sys.argv)
    except urllib.error.HTTPError as e:
        print(f"Erreur OpenSky : HTTP {e.code} {e.reason}")
        if e.code in (400, 401, 403):
            print("Vérifiez les identifiants OpenSky (secrets GitHub).")
        # On n'arrête pas le relevé pour autant : nouvel essai au prochain passage
    except Exception as e:
        print(f"Complément OpenSky impossible : {e}")
