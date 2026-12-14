# Radar Le Bourget ✈️

Petite appli web perso pour suivre l'aviation d'affaires autour de l'aéroport de
Paris–Le Bourget (LFPB), pensée pour l'iPhone.

**Adresse de l'appli :** https://radionueva.github.io/radar-bourget/
(une fois GitHub Pages **et le relais Vercel** activés, voir « Mise en route »)

Astuce iPhone : ouvrir l'adresse dans Safari, bouton Partager, puis
**« Sur l'écran d'accueil »**. L'appli s'ouvre alors en plein écran, comme une vraie appli.

---

## Ce que fait l'appli

| Écran | Contenu |
|---|---|
| **Carte** | Les avions autour du Bourget, mis à jour toutes les 15 s. Les jets d'affaires sont en orange, le reste en gris-bleu. |
| Bouton **Jets d'affaires / Tout le trafic** | Affiche seulement les jets d'affaires (réglage par défaut) ou tout le trafic. |
| Bouton **25 NM** | Change le rayon : 10, 25 puis 50 milles nautiques (1 NM = 1,852 km). |
| Bouton **◎** | Recentre la carte sur Le Bourget. |
| Toucher un avion | Immatriculation, indicatif, type, altitude, vitesse, distance au Bourget, et fiche du modèle (constructeur, autonomie, passagers, mise en service). |
| **Historique** | Arrivées (← provenance) et départs (→ destination) du jour et de la veille, bilan des 7 derniers jours, top des modèles et des provenances/destinations du mois. |

L'appli retient tes choix (filtre et rayon) sur le téléphone. Elle se met en pause
quand elle n'est pas à l'écran, ce qui économise la batterie et ménage l'API.

---

## Les fichiers, en bref

| Fichier | Rôle |
|---|---|
| `config.json` | **Tous les réglages** (rayon, liste des jets, règles du journal). C'est le fichier à modifier. |
| `modeles.js` | Les fiches des modèles (autonomie, passagers…). |
| `index.html`, `app.js` | La carte. |
| `historique.html`, `historique.js` | La page Historique. |
| `style.css` | Les couleurs et la mise en page (mode sombre). |
| `commun.js` | Petites fonctions partagées. |
| `data/mouvements.csv` | Le journal, rempli automatiquement. Il s'ouvre dans Excel ou Numbers. |
| `data/aeroports.json` | Noms des aéroports de provenance/destination, rempli automatiquement. |
| `scripts/releve.py` | Le programme du relevé automatique (arrivées et départs). |
| `scripts/complement.py` | Le complément du matin : provenances, destinations et mouvements manqués (OpenSky). |
| `scripts/journal.py` | Lecture et écriture du journal (partagé par les deux programmes). |
| `scripts/test_releve.py` | Les tests du relevé. |
| `.github/workflows/releve.yml` | La tâche planifiée qui lance le relevé toutes les 15 minutes (et le complément une fois par jour). |
| `api/avions.js` | Le relais Vercel, indispensable à la carte (voir « Pourquoi un relais »). |
| `vendor/` | Leaflet, la bibliothèque libre qui affiche la carte (copiée ici pour ne dépendre de personne). |

---

## Modifier les réglages (sans être développeur)

Tout se fait dans **`config.json`**, directement sur le site GitHub :
ouvrir le fichier, cliquer sur le crayon ✏️ (« Edit this file »), modifier, puis
**Commit changes**. L'appli est mise à jour en une à deux minutes.

⚠️ Il faut garder les guillemets `"…"`, les virgules entre les éléments, et pas de virgule
après le dernier élément d'une liste. En cas d'erreur, la carte affiche « Erreur : … ».

### Changer le rayon
```json
"carte": {
  "rayon_nm_defaut": 25,
  "rayons_proposes_nm": [10, 25, 50],
```
- `rayon_nm_defaut` : le rayon au premier lancement (en milles nautiques).
- `rayons_proposes_nm` : les rayons que le bouton fait défiler (100 au maximum, limite du relais).
- `rafraichissement_s` : délai entre deux mises à jour. **Ne pas descendre sous 10 s** par respect pour l'API gratuite.

Le téléphone garde en mémoire le dernier rayon choisi avec le bouton.

### Ajouter ou retirer un type de jet
La liste `jets_affaires` contient des **codes types OACI** (4 caractères), par exemple :
```json
"jets_affaires": [ "FA7X", "FA8X", ..., "PC24" ]
```
Pour ajouter un modèle, il suffit d'ajouter son code entre guillemets, suivi d'une virgule.
Pour trouver le code d'un avion, on peut le toucher sur la carte en mode « Tout le trafic » :
la ligne « Type » affiche ce code.

Liste fournie au départ, vérifiée et complétée :
- **Dassault** : FA7X, FA8X, FA6X, FA50, F900, F2TH (Falcon 2000), F2TS (2000S/LXS)
- **Bombardier** : GLEX (Global Express/6000/6500), GL5T, GL7T (Global 7500/8000), GL8T (Global 8000), CL30, CL35, CL60, LJ45, LJ60, LJ75
- **Gulfstream** : GLF4, GLF5 (G550), GLF6 (G650), GA5C (G500), GA6C (G600), GA7C (G700), GA8C (G800), G280, G150, GALX (G200)
- **Embraer** : E50P (Phenom 100), E55P (Phenom 300), E35L (Legacy 600/650), E545 (Praetor 500), E550 (Praetor 600)
- **Cessna** : C510, C525 (CJ/CJ1), C25M (M2), C25A, C25B, C25C (CJ2/CJ3/CJ4), C56X (Excel), C680 (Sovereign), C68A (Latitude), C700 (Longitude), C750 (Citation X)
- **Autres** : H25B (Hawker 800), PRM1 (Premier), HDJT (HondaJet), SF50 (Vision Jet), PC24 (Pilatus PC-24)

Ta liste de départ était correcte. Le PC-12 (turbopropulseur) n'est volontairement pas inclus.

### Ajouter une fiche de modèle
Dans `modeles.js`, copier une ligne et l'adapter :
```js
PC24: { constructeur: "Pilatus", nom: "PC-24", autonomie_km: 3700, passagers: "6 à 10", service: 2018 },
```
Les valeurs sont **indicatives** (chiffres publics des constructeurs, arrondis).

### Régler le journal
Section `journal` de `config.json` :
- `rayon_vol_km` (4) et `altitude_max_ft` (2000) : un jet **en vol** à moins de 4 km et sous 2 000 pieds (≈ 600 m) est noté, comme arrivée ou comme départ.
- `couloir_roissy` : voir ci-dessous.
- `nb_releves_par_execution` (10) et `pause_entre_releves_s` (60) : à chaque lancement, le relevé regarde 10 fois, une fois par minute.

---

## Arrivées, départs, provenances et destinations

**Toutes les 15 minutes**, le relevé (adsb.lol) note chaque jet d'affaires qui vole bas près du Bourget :
- **arrivée** s'il descend, ou s'il se dirige vers le Bourget en palier ;
- **départ** s'il monte, ou s'il s'en éloigne en palier.

Un même avion peut être noté plusieurs fois dans la journée (arrivée le matin, départ l'après-midi,
retour le soir). Plusieurs observations du même mouvement, à moins de 90 minutes d'écart, ne comptent qu'une fois.

**Chaque matin** (premier relevé après 6 h), le complément interroge **OpenSky**, qui calcule chaque nuit
les vols de la veille avec leur aéroport de départ et d'arrivée. Il :
- ajoute la **provenance** des arrivées et la **destination** des départs d'hier et d'avant-hier ;
- ajoute les mouvements de jets d'affaires que le relevé a ratés (colonne `source` = `opensky`) ; le type
  de chaque avion vient de la base publique [tar1090-db](https://github.com/wiedehopf/tar1090-db), celle d'adsb.lol ;
- remplit `data/aeroports.json` avec le nom des aéroports (base publique OurAirports).

Pourquoi le lendemain ? Les signaux des avions ne contiennent ni provenance ni destination, et la base
d'itinéraires d'adsb.lol ne couvre que les lignes régulières, pas les jets d'affaires (testé).

### Activer OpenSky (une seule fois)
1. Créer un compte gratuit sur https://opensky-network.org (bouton « Login » → « Register »).
2. Une fois connecté : menu du compte → **Account** → section **API Client** → **Create**
   (ou « Reset Credential »). Noter le **client_id** et le **client_secret** affichés
   (un fichier `credentials.json` peut aussi être téléchargé : il contient les deux).
3. Sur GitHub : Settings → **Secrets and variables** → **Actions** → **New repository secret**, deux fois :
   - nom `OPENSKY_CLIENT_ID`, valeur : le client_id ;
   - nom `OPENSKY_CLIENT_SECRET`, valeur : le client_secret.
4. Pour tester tout de suite : onglet Actions → « Relevé » → **Run workflow**. Le lancement manuel force
   le complément ; son résultat apparaît dans l'étape « Complément OpenSky ».

Sans ces secrets, tout fonctionne comme avant, mais sans provenances ni destinations.

**Colonnes du journal** : `date, heure_paris, immatriculation, indicatif, type, sens` (arrivée/départ),
`aeroport` (code OACI de la provenance ou de la destination, vide si inconnu), `hex` (identifiant du
transpondeur) et `source` (radar ou opensky). Les lignes d'avant ce changement (« au sol », « en vol »)
restent affichées telles quelles.

## Comment on distingue Le Bourget de Roissy

Roissy-CDG est à une dizaine de kilomètres. Ses avions qui arrivent par l'ouest sur les
**pistes sud** survolent la zone juste au nord du Bourget, à basse altitude. Le relevé applique donc
trois règles :

1. **Seulement les jets d'affaires** : les avions de ligne de Roissy sont déjà exclus.
2. **En vol, on exclut un « couloir Roissy »** : une bande de 1,2 km de part et d'autre de l'axe des
   pistes sud de Roissy, prolongé vers l'ouest. Un jet bas dans cette bande est considéré comme du trafic de Roissy.

Le sens du mouvement (arrivée ou départ) est expliqué dans la section précédente.

---

## Limites à connaître

- **GitHub ne garantit pas l'heure des tâches planifiées.** Le relevé « toutes les 15 minutes » est
  souvent retardé de 5 à 30 minutes, et des lancements peuvent être sautés quand GitHub est chargé.
  Le journal est donc **incomplet**.
- **GitHub met en pause les tâches planifiées après 60 jours sans activité** dans le dépôt.
  Les enregistrements du journal comptent comme de l'activité, mais si rien n'est noté pendant
  deux mois, il faudra réactiver la tâche (onglet Actions, bouton « Enable workflow »).
  GitHub prévient par e-mail avant.
- **Avions invisibles** : certains jets masquent leur identité (programmes LADD/PIA) ou ne sont pas
  captés par les récepteurs bénévoles. Sans immatriculation, le journal note le code hexadécimal (`hex:…`).
- **Tri Bourget/Roissy géométrique** : quelques erreurs restent possibles. Une approche du Bourget
  par le nord-est (piste 21) peut passer dans le couloir Roissy : le relevé peut alors la rater, mais le complément OpenSky la rattrape le lendemain.
- **Provenance et destination le lendemain seulement**, et parfois absentes : OpenSky les estime d'après
  ses propres récepteurs ; si un vol n'est pas capté jusqu'au bout (océan, zone mal couverte), l'aéroport reste vide.
  OpenSky (compte gratuit) est réservé à un usage non commercial et limite le nombre de requêtes par jour
  (largement suffisant ici : environ 4 requêtes par jour).
- **Avions au sol non notés par le relevé** : impossible de savoir s'ils arrivent ou partent ;
  le complément OpenSky rattrape ces mouvements le lendemain.
- **API gratuites sans garantie** : adsb.lol annonce qu'une clé (obtenue en hébergeant un récepteur)
  pourrait devenir obligatoire un jour. Ses limites de requêtes ne sont pas chiffrées (« selon la charge »).
- **Secours airplanes.live** : en décembre 2026, son API **exige une clé**. Sans clé, l'appli fonctionne
  avec adsb.lol seul ; si adsb.lol tombe, la carte et le journal attendent son retour.
  Usage non commercial uniquement.
- **Vercel gratuit (plan Hobby)** : largement suffisant pour un usage perso (une requête toutes les 15 s
  par écran ouvert), réservé à un usage non commercial.

## Pourquoi un relais (vérifié)

J'ai testé les deux API depuis les serveurs de GitHub, en me faisant passer pour une page web :
- **adsb.lol** répond, mais **sans l'autorisation « CORS »** : Safari refuse alors de transmettre la
  réponse à une page web. GitHub Pages ne peut donc pas appeler adsb.lol directement.
- **airplanes.live** autorise les pages web, mais **demande maintenant une clé API**.

Le relais est une minuscule fonction (le fichier `api/avions.js`) hébergée gratuitement par Vercel :
le téléphone lui demande les avions, elle interroge adsb.lol puis renvoie la réponse.
Elle garde aussi la réponse 10 s en mémoire, ce qui ménage l'API.
Le journal, lui, n'a pas besoin du relais : il tourne sur les serveurs de GitHub, où le CORS ne s'applique pas.

Si la carte affiche « Relais non configuré », c'est que le champ `relais` de `config.json` est vide.

## Mise en route (réglages à faire une seule fois)

Voir aussi le récapitulatif en fin de conversation. Ordre conseillé :
1. **Fusionner** la branche de travail dans `main` (via une « pull request »).
2. **GitHub Pages** : Settings → Pages → Source « Deploy from a branch » → Branch `main`, dossier `/ (root)` → Save.
3. **Droits d'écriture du relevé** : Settings → Actions → General → Workflow permissions →
   « Read and write permissions » → Save.
4. **Relais Vercel** : sur vercel.com, se connecter avec GitHub → Add New… → Project → importer
   `radar-bourget` → Deploy (aucun réglage à changer). Noter l'adresse obtenue, par exemple `https://radar-bourget.vercel.app`.
5. Dans `config.json` sur GitHub, mettre : `"relais": "https://radar-bourget.vercel.app/api/avions"` (adapter le nom).
6. Onglet **Actions** → « Relevé » → **Run workflow** pour lancer un premier relevé à la main.
7. *(Facultatif)* Clé airplanes.live pour le secours : la ranger dans Vercel (Settings → Environment
   Variables → `AIRPLANES_LIVE_KEY`) **et** dans GitHub (Settings → Secrets and variables → Actions →
   New repository secret → `AIRPLANES_LIVE_KEY`). Jamais dans un fichier du dépôt.

---

## Respect des sources

- Données avions : **[adsb.lol](https://adsb.lol)**, sous licence
  **[ODbL 1.0](https://opendatacommons.org/licenses/odbl/1-0/)**. Secours facultatif :
  **[airplanes.live](https://airplanes.live)** (une requête par seconde au maximum ; le relais en fait
  au plus une toutes les 15 s par écran, et le relevé une par minute).
- Provenances, destinations et mouvements complémentaires : **[The OpenSky Network](https://opensky-network.org)**
  (usage non commercial). Noms des aéroports : [OurAirports](https://ourairports.com) (domaine public).
- Le journal `data/mouvements.csv` est dérivé de ces données : il reste sous licence ODbL.
- Fond de carte : © OpenStreetMap contributors (tuiles openstreetmap.org, usage personnel modéré). Affichage : Leaflet (licence BSD).

## Pour vérifier le relevé (facultatif)
```bash
python3 scripts/test_releve.py
```
