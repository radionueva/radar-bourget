#!/usr/bin/env python3
"""Tests simples du relevé : python3 scripts/test_releve.py
(aucun appel réseau : on fabrique de faux avions)."""

import csv
import json
import sys
import tempfile
import unittest
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import releve  # noqa: E402

CONFIG = json.loads(releve.FICHIER_CONFIG.read_text(encoding="utf-8"))


def avion(lat, lon, alt, t="FA7X", rate=0, r="F-HABC", hexa="39abcd"):
    return {"hex": hexa, "r": r, "t": t, "lat": lat, "lon": lon,
            "alt_baro": alt, "baro_rate": rate, "flight": "TEST1   "}


class TestRegle(unittest.TestCase):
    def test_au_sol_au_bourget(self):
        self.assertEqual(releve.est_mouvement_bourget(avion(48.966, 2.437, "ground"), CONFIG), "au sol")

    def test_au_sol_a_roissy_ignore(self):
        self.assertIsNone(releve.est_mouvement_bourget(avion(49.009, 2.548, "ground"), CONFIG))

    def test_arrivee_finale_est_du_bourget(self):
        # 3 km à l'est du Bourget, 900 ft, en descente
        self.assertEqual(releve.est_mouvement_bourget(avion(48.972, 2.482, 900, rate=-700), CONFIG), "arrivée")

    def test_depart_ouest(self):
        self.assertEqual(releve.est_mouvement_bourget(avion(48.963, 2.405, 1200, rate=1500), CONFIG), "départ")

    def test_approche_roissy_au_nord_du_bourget_ignoree(self):
        # Sur l'axe des pistes sud de Roissy, à la verticale nord du Bourget
        self.assertIsNone(releve.est_mouvement_bourget(avion(48.992, 2.440, 1100, rate=-700), CONFIG))

    def test_trop_haut(self):
        self.assertIsNone(releve.est_mouvement_bourget(avion(48.97, 2.44, 5000), CONFIG))

    def test_pas_un_jet_affaires(self):
        self.assertIsNone(releve.est_mouvement_bourget(avion(48.966, 2.437, "ground", t="A320"), CONFIG))

    def test_bourget_hors_couloir(self):
        aero = CONFIG["aeroport"]
        ecart = releve.ecart_axe_km(aero["lat"], aero["lon"], CONFIG["journal"]["couloir_roissy"])
        self.assertGreater(ecart, CONFIG["journal"]["couloir_roissy"]["demi_largeur_km"])


class TestDoublons(unittest.TestCase):
    def setUp(self):
        self.dossier = tempfile.TemporaryDirectory()
        releve.FICHIER_CSV = Path(self.dossier.name) / "mouvements.csv"

    def tearDown(self):
        self.dossier.cleanup()

    def lancer(self, avions, quand):
        releve.telecharger_avions = lambda config: (avions, "test")
        return releve.releve_unique(CONFIG, quand)

    def test_une_fois_par_jour(self):
        a = [avion(48.966, 2.437, "ground")]
        self.assertEqual(self.lancer(a, datetime(2026, 7, 1, 10, 0, tzinfo=releve.PARIS)), 1)
        self.assertEqual(self.lancer(a, datetime(2026, 7, 1, 18, 0, tzinfo=releve.PARIS)), 0)
        self.assertEqual(self.lancer(a, datetime(2026, 7, 2, 9, 0, tzinfo=releve.PARIS)), 1)
        with releve.FICHIER_CSV.open(encoding="utf-8") as f:
            lignes = list(csv.DictReader(f))
        self.assertEqual([l["date"] for l in lignes], ["2026-07-01", "2026-07-02"])

    def test_heure_paris_ete_hiver(self):
        from datetime import timezone
        ete = datetime(2026, 7, 1, 8, 0, tzinfo=timezone.utc).astimezone(releve.PARIS)
        hiver = datetime(2026, 12, 1, 8, 0, tzinfo=timezone.utc).astimezone(releve.PARIS)
        self.assertEqual(ete.strftime("%H:%M"), "10:00")
        self.assertEqual(hiver.strftime("%H:%M"), "09:00")


if __name__ == "__main__":
    unittest.main(verbosity=2)
