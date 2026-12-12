#!/usr/bin/env python3
"""Tests du relevé et du complément : python3 scripts/test_releve.py
(aucun appel réseau : on fabrique de faux avions et de faux vols OpenSky)."""

import json
import sys
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import complement  # noqa: E402
import journal  # noqa: E402
import releve  # noqa: E402

CONFIG = json.loads(releve.FICHIER_CONFIG.read_text(encoding="utf-8"))
P = journal.PARIS


def avion(lat, lon, alt, t="FA7X", rate=0, r="F-HABC", hexa="39abcd", track=None):
    return {"hex": hexa, "r": r, "t": t, "lat": lat, "lon": lon, "track": track,
            "alt_baro": alt, "baro_rate": rate, "flight": "TEST1   "}


class TestRegle(unittest.TestCase):
    def test_au_sol_non_note(self):
        self.assertIsNone(releve.est_mouvement_bourget(avion(48.966, 2.437, "ground"), CONFIG))

    def test_arrivee_finale_est_du_bourget(self):
        # 3 km à l'est du Bourget, 900 ft, en descente
        self.assertEqual(releve.est_mouvement_bourget(avion(48.972, 2.482, 900, rate=-700), CONFIG), "arrivée")

    def test_depart_ouest(self):
        self.assertEqual(releve.est_mouvement_bourget(avion(48.963, 2.405, 1200, rate=1500), CONFIG), "départ")

    def test_palier_vers_le_bourget(self):
        # À l'est, en palier, cap ouest (270°) : il va vers le Bourget
        self.assertEqual(releve.est_mouvement_bourget(avion(48.972, 2.482, 1500, track=268), CONFIG), "arrivée")

    def test_palier_en_s_eloignant(self):
        self.assertEqual(releve.est_mouvement_bourget(avion(48.972, 2.482, 1500, track=85), CONFIG), "départ")

    def test_approche_roissy_au_nord_du_bourget_ignoree(self):
        self.assertIsNone(releve.est_mouvement_bourget(avion(48.992, 2.440, 1100, rate=-700), CONFIG))

    def test_trop_haut(self):
        self.assertIsNone(releve.est_mouvement_bourget(avion(48.97, 2.44, 5000, rate=-700), CONFIG))

    def test_pas_un_jet_affaires(self):
        self.assertIsNone(releve.est_mouvement_bourget(avion(48.972, 2.482, 900, t="A320", rate=-700), CONFIG))

    def test_bourget_hors_couloir(self):
        aero = CONFIG["aeroport"]
        ecart = releve.ecart_axe_km(aero["lat"], aero["lon"], CONFIG["journal"]["couloir_roissy"])
        self.assertGreater(ecart, CONFIG["journal"]["couloir_roissy"]["demi_largeur_km"])


class AvecJournalTemporaire(unittest.TestCase):
    def setUp(self):
        self.dossier = tempfile.TemporaryDirectory()
        journal.FICHIER_CSV = Path(self.dossier.name) / "mouvements.csv"
        complement.FICHIER_AEROPORTS = Path(self.dossier.name) / "aeroports.json"
        complement.FICHIER_DERNIER = Path(self.dossier.name) / "dernier.txt"

    def tearDown(self):
        self.dossier.cleanup()

    def lancer(self, avions, h, m, jour=1):
        releve.telecharger_avions = lambda config: (avions, "test")
        return releve.releve_unique(CONFIG, datetime(2026, 7, jour, h, m, tzinfo=P))


class TestJournal(AvecJournalTemporaire):
    def test_arrivee_puis_depart_puis_retour(self):
        arrivee = [avion(48.972, 2.482, 900, rate=-700)]
        depart = [avion(48.963, 2.405, 1200, rate=1500)]
        self.assertEqual(self.lancer(arrivee, 10, 0), 1)
        self.assertEqual(self.lancer(arrivee, 10, 1), 0)   # même approche, vue à nouveau
        self.assertEqual(self.lancer(depart, 14, 0), 1)    # décollage : noté aussi
        self.assertEqual(self.lancer(arrivee, 19, 30), 1)  # retour le soir : nouvelle arrivée
        sens = [l["sens"] for l in journal.lire()]
        self.assertEqual(sens, ["arrivée", "départ", "arrivée"])

    def test_ancien_format_relu_et_converti(self):
        journal.FICHIER_CSV.write_text(
            "date,heure_paris,immatriculation,indicatif,type,sens\n"
            "2026-07-01,08:00,D-COPI,PTN15H,PC24,arrivée\n", encoding="utf-8")
        self.lancer([avion(48.963, 2.405, 1200, rate=1500)], 12, 0)
        texte = journal.FICHIER_CSV.read_text(encoding="utf-8").splitlines()
        self.assertEqual(texte[0], ",".join(journal.COLONNES))
        self.assertTrue(texte[1].startswith("2026-07-01,08:00,D-COPI,PTN15H,PC24,arrivée,,,"))

    def test_heure_paris_ete_hiver(self):
        ete = datetime(2026, 7, 1, 8, 0, tzinfo=timezone.utc).astimezone(P)
        hiver = datetime(2026, 12, 1, 8, 0, tzinfo=timezone.utc).astimezone(P)
        self.assertEqual(ete.strftime("%H:%M"), "10:00")
        self.assertEqual(hiver.strftime("%H:%M"), "09:00")


class TestComplement(AvecJournalTemporaire):
    def vol(self, h, m, depart=None, arrivee=None, hexa="39abcd", cs="TEST1"):
        t = int(datetime(2026, 7, 1, h, m, tzinfo=P).timestamp())
        return {"icao24": hexa, "callsign": cs + "   ", "firstSeen": t, "lastSeen": t,
                "estDepartureAirport": depart, "estArrivalAirport": arrivee}

    def test_complete_et_ajoute(self):
        self.lancer([avion(48.972, 2.482, 900, rate=-700)], 10, 0)
        lignes = journal.lire()
        types = {t.upper() for t in CONFIG["jets_affaires"]}
        fiches = {"4b1805": ("HB-JGE", "GLEX"), "3c6444": ("D-AIBA", "A319")}
        # Arrivée vue par le relevé à 10:00, OpenSky dit 10:04 depuis Nice
        r1 = complement.traiter_vol(self.vol(10, 4, depart="LFMN", arrivee="LFPB"), "arrivée", lignes, types, fiches)
        # Départ raté par le relevé : un Global Express vers Genève -> ajouté
        r2 = complement.traiter_vol(self.vol(15, 0, depart="LFPB", arrivee="LSGG", hexa="4b1805", cs="EXJ15"),
                                    "départ", lignes, types, fiches)
        # Un avion de ligne : ignoré
        r3 = complement.traiter_vol(self.vol(16, 0, depart="LFPB", arrivee="EDDF", hexa="3c6444"),
                                    "départ", lignes, types, fiches)
        self.assertEqual((r1, r2, r3), ("complété", "ajouté", None))
        journal.ecrire(lignes)
        relu = journal.lire()
        self.assertEqual([(l["immatriculation"], l["sens"], l["aeroport"], l["source"]) for l in relu],
                         [("F-HABC", "arrivée", "LFMN", "radar"), ("HB-JGE", "départ", "LSGG", "opensky")])

    def test_recoupement_par_indicatif_pour_les_anciennes_lignes(self):
        journal.FICHIER_CSV.write_text(
            "date,heure_paris,immatriculation,indicatif,type,sens\n"
            "2026-07-01,15:50,D-COPI,PTN15H,PC24,arrivée\n", encoding="utf-8")
        lignes = journal.lire()
        r = complement.traiter_vol(self.vol(15, 55, depart="EDDM", hexa="3d0001", cs="PTN15H"),
                                   "arrivée", lignes, set(), {})
        self.assertEqual(r, "complété")
        self.assertEqual((lignes[0]["aeroport"], lignes[0]["hex"]), ("EDDM", "3d0001"))

    def test_avion_absent_de_la_base_ignore(self):
        types = {t.upper() for t in CONFIG["jets_affaires"]}
        lignes = []
        r = complement.traiter_vol(self.vol(9, 0, arrivee="LSGG", hexa="ffffff"), "départ", lignes, types, {})
        self.assertIsNone(r)
        self.assertEqual(lignes, [])

    def test_lecture_base_aeroports(self):
        texte = ('"id","ident","type","name","latitude_deg","longitude_deg","elevation_ft","continent",'
                 '"iso_country","iso_region","municipality"\n'
                 '1,"EGLF","medium_airport","Farnborough Airport",0,0,0,"EU","GB","GB-ENG","Farnborough, Hampshire"\n'
                 '2,"LSGG","large_airport","Geneva International Airport",0,0,0,"EU","CH","CH-GE","Geneva"\n')
        base = complement.lire_base_aeroports(texte, {"EGLF", "KTEB"})
        self.assertEqual(base, {"EGLF": {"nom": "Farnborough Airport", "ville": "Farnborough", "pays": "GB"}})

    def test_bornes_jour_paris(self):
        from datetime import date
        debut, fin = complement.bornes_jour_paris(date(2026, 12, 12))
        self.assertEqual(datetime.fromtimestamp(debut, timezone.utc).strftime("%d %H:%M"), "11 23:00")
        self.assertEqual(fin - debut, 86399)

    def test_sans_identifiants_rien_a_faire(self):
        import os
        os.environ.pop("OPENSKY_CLIENT_ID", None)
        complement.main(forcer=True)  # ne doit pas planter ni écrire
        self.assertFalse(complement.FICHIER_DERNIER.exists())


if __name__ == "__main__":
    unittest.main(verbosity=2)
