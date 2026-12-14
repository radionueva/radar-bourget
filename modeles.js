// =====================================================================
//  Fiches des modèles d'avions d'affaires
//  Clé = code type OACI (celui que renvoie l'API dans le champ "t").
//  Valeurs INDICATIVES, arrondies, d'après les données publiques des
//  constructeurs : autonomie en km, passagers en configuration courante,
//  année de mise en service du premier exemplaire de la famille.
//  Pour ajouter un modèle : copier une ligne et l'adapter.
// =====================================================================
const MODELES = {
  // --- Dassault (France) ---
  FA7X: { constructeur: "Dassault", nom: "Falcon 7X", autonomie_km: 11000, passagers: "12 à 16", service: 2007 },
  FA8X: { constructeur: "Dassault", nom: "Falcon 8X", autonomie_km: 11900, passagers: "12 à 16", service: 2016 },
  FA6X: { constructeur: "Dassault", nom: "Falcon 6X", autonomie_km: 10200, passagers: "12 à 16", service: 2022 },
  FA50: { constructeur: "Dassault", nom: "Falcon 50", autonomie_km: 5800, passagers: "9", service: 1979 },
  F900: { constructeur: "Dassault", nom: "Falcon 900", autonomie_km: 8800, passagers: "12 à 14", service: 1986 },
  F2TH: { constructeur: "Dassault", nom: "Falcon 2000", autonomie_km: 6000, passagers: "8 à 10", service: 1995 },
  F2TS: { constructeur: "Dassault", nom: "Falcon 2000S / LXS", autonomie_km: 7400, passagers: "8 à 10", service: 2013 },

  // --- Bombardier (Canada) ---
  GLEX: { constructeur: "Bombardier", nom: "Global Express / 6000 / 6500", autonomie_km: 11100, passagers: "13 à 17", service: 1999 },
  GL5T: { constructeur: "Bombardier", nom: "Global 5000 / 5500", autonomie_km: 10700, passagers: "13 à 16", service: 2005 },
  // Le Global 8000 partage le plus souvent le code GL7T avec le 7500 dans les bases de données.
  GL7T: { constructeur: "Bombardier", nom: "Global 7500 / 8000", autonomie_km: 14200, passagers: "14 à 19", service: 2018 },
  GL8T: { constructeur: "Bombardier", nom: "Global 8000", autonomie_km: 14800, passagers: "14 à 19", service: 2025 },
  CL30: { constructeur: "Bombardier", nom: "Challenger 300", autonomie_km: 5700, passagers: "8 à 10", service: 2004 },
  CL35: { constructeur: "Bombardier", nom: "Challenger 350 / 3500", autonomie_km: 5900, passagers: "8 à 10", service: 2014 },
  CL60: { constructeur: "Bombardier", nom: "Challenger 600 à 650", autonomie_km: 7400, passagers: "10 à 12", service: 1980 },
  LJ45: { constructeur: "Bombardier", nom: "Learjet 45", autonomie_km: 3700, passagers: "8", service: 1998 },
  LJ60: { constructeur: "Bombardier", nom: "Learjet 60", autonomie_km: 4500, passagers: "7", service: 1993 },
  LJ75: { constructeur: "Bombardier", nom: "Learjet 75", autonomie_km: 3800, passagers: "8", service: 2013 },

  // --- Gulfstream (États-Unis) ---
  GLF4: { constructeur: "Gulfstream", nom: "G-IV / G450", autonomie_km: 7800, passagers: "12 à 16", service: 1987 },
  GLF5: { constructeur: "Gulfstream", nom: "G-V / G550", autonomie_km: 12500, passagers: "14 à 19", service: 1997 },
  GLF6: { constructeur: "Gulfstream", nom: "G650 / G650ER", autonomie_km: 13900, passagers: "14 à 19", service: 2012 },
  GA5C: { constructeur: "Gulfstream", nom: "G500 (nouvelle génération)", autonomie_km: 9800, passagers: "13 à 19", service: 2018 },
  GA6C: { constructeur: "Gulfstream", nom: "G600", autonomie_km: 12000, passagers: "13 à 19", service: 2019 },
  GA7C: { constructeur: "Gulfstream", nom: "G700", autonomie_km: 14400, passagers: "14 à 19", service: 2024 },
  GA8C: { constructeur: "Gulfstream", nom: "G800", autonomie_km: 15000, passagers: "14 à 19", service: 2025 },
  G280: { constructeur: "Gulfstream", nom: "G280", autonomie_km: 6700, passagers: "8 à 10", service: 2012 },
  G150: { constructeur: "Gulfstream", nom: "G150", autonomie_km: 5500, passagers: "6 à 8", service: 2006 },
  GALX: { constructeur: "Gulfstream", nom: "G200 (Galaxy)", autonomie_km: 6200, passagers: "8 à 10", service: 1999 },

  // --- Embraer (Brésil) ---
  E50P: { constructeur: "Embraer", nom: "Phenom 100", autonomie_km: 2200, passagers: "4 à 6", service: 2008 },
  E55P: { constructeur: "Embraer", nom: "Phenom 300", autonomie_km: 3700, passagers: "6 à 9", service: 2009 },
  E35L: { constructeur: "Embraer", nom: "Legacy 600 / 650", autonomie_km: 7200, passagers: "13", service: 2002 },
  E545: { constructeur: "Embraer", nom: "Legacy 450 / Praetor 500", autonomie_km: 6000, passagers: "7 à 9", service: 2015 },
  E550: { constructeur: "Embraer", nom: "Legacy 500 / Praetor 600", autonomie_km: 7400, passagers: "8 à 12", service: 2014 },

  // --- Cessna / Textron (États-Unis) ---
  C510: { constructeur: "Cessna", nom: "Citation Mustang", autonomie_km: 2100, passagers: "4 à 5", service: 2006 },
  C525: { constructeur: "Cessna", nom: "CitationJet / CJ1", autonomie_km: 2400, passagers: "4 à 5", service: 1993 },
  C25M: { constructeur: "Cessna", nom: "Citation M2", autonomie_km: 2600, passagers: "4 à 7", service: 2013 },
  C25A: { constructeur: "Cessna", nom: "Citation CJ2", autonomie_km: 2800, passagers: "6 à 7", service: 2000 },
  C25B: { constructeur: "Cessna", nom: "Citation CJ3", autonomie_km: 3800, passagers: "6 à 9", service: 2004 },
  C25C: { constructeur: "Cessna", nom: "Citation CJ4", autonomie_km: 4000, passagers: "7 à 9", service: 2010 },
  C56X: { constructeur: "Cessna", nom: "Citation Excel / XLS", autonomie_km: 3900, passagers: "7 à 9", service: 1998 },
  C680: { constructeur: "Cessna", nom: "Citation Sovereign", autonomie_km: 5900, passagers: "8 à 12", service: 2004 },
  C68A: { constructeur: "Cessna", nom: "Citation Latitude", autonomie_km: 5000, passagers: "7 à 9", service: 2015 },
  C700: { constructeur: "Cessna", nom: "Citation Longitude", autonomie_km: 6500, passagers: "8 à 12", service: 2019 },
  C750: { constructeur: "Cessna", nom: "Citation X", autonomie_km: 6000, passagers: "8 à 12", service: 1996 },

  // --- Autres ---
  H25B: { constructeur: "Hawker Beechcraft", nom: "Hawker 800 / 900XP", autonomie_km: 4800, passagers: "8", service: 1984 },
  PRM1: { constructeur: "Beechcraft", nom: "Premier I", autonomie_km: 2500, passagers: "6", service: 2001 },
  HDJT: { constructeur: "Honda Aircraft", nom: "HondaJet", autonomie_km: 2600, passagers: "4 à 6", service: 2015 },
  SF50: { constructeur: "Cirrus", nom: "Vision Jet", autonomie_km: 2200, passagers: "5 à 7", service: 2016 },
  PC24: { constructeur: "Pilatus", nom: "PC-24", autonomie_km: 3700, passagers: "6 à 10", service: 2018 },
};
