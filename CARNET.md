# Carnet de bord du projet (Agent Tennis)

Notes de la conversation de développement, pour reprendre le fil dans n'importe quelle conversation.
L'utilisateur est francophone, suit tout depuis son téléphone, et veut **comprendre** le sport, pas parier.
Le **tennis est le sujet principal** de la conversation de développement (décidé le 24/11/2026).

## Ce qui tourne tout seul
- **Agent Tennis** : page https://claude.ai/artifact/BsY8JZsWu9VTGpaWPXJPJo (slug 5809c1d2-e8e8-4936-a77a-68b05e01f228).
  Tâche planifiée trig_01WphPXSuprpFbyGGYR6fWcj, 8 h 40 (Paris) : routine `agent/ROUTINE.md`, puis conversation du jour.
- **Agent Foot** : page https://claude.ai/artifact/2uZ8SEppTThr2bp9F1KGMQ (slug 0f6f9d49-7112-44f9-864d-07547f0a6ecb).
  Tâche planifiée trig_01PbtsJPXpwqPJMmpaiQv5Mb, 8 h 50 : routine `foot/ROUTINE.md`, puis conversation Foot du jour.
- **GitHub Action** `.github/workflows/api-football.yml`, 6 h 15 : API-Football (offre gratuite, 100 requêtes/jour,
  clé dans le secret API_FOOTBALL_KEY, jamais dans le chat) -> `foot/data/apifootball/`.

## Tennis : décisions et leçons
- Modèle : Elo global + surface, 20 critères appris sur 2012-2022 (`data/poids.json`). Ajustement de l'agent ±5 pts, seulement sur faits vérifiés.
- Bilan au 22/11/2026 : 28/34. Le 17/11 compte 1/2 (l'agent avait Jodar).
- Règles ajoutées après discussion : alerte physique seulement si confirmée (déclaration rassurante = pas d'ajustement) ;
  reprise après longue pause, série de défaites, premier match après un titre affichés ;
  BJK Cup / Coupe Davis : simples conditionnels quand le double passe en premier à 2-0 (leçon du 22/11 : 6 simples annulés).
- Tests faits : fatigue des qualifiés, premier match du tournoi, retour vs service selon la vitesse du court
  (retour > service seulement sur dur vraiment lent ; court moyen = service ~2× plus important).
- Coupe Davis 2026 : Bologne, nouvelle salle, dur indoor « légèrement plus lent que Turin » (SuperTennis) -> court moyen.
- Pronostics de l'utilisateur : `agent/data/pronos_utilisateur.csv` (duel utilisateur vs agent).
- Feuille de route décembre (`agent/ROADMAP.md`) : United Cup (entry list dans `agent/data/united_cup_2027_entry_list.csv`),
  premier match de la saison, chaleur en Australie, blessures et changements de coach, jeunes en progression, points derrière la 1re balle.

## Foot : décisions et leçons
- Pronostics publiés : Big Five, Süper Lig, Ligue des champions, Ligue Europa, Ligue Conférence (choix du 24/11).
  Eredivisie, Liga Portugal, Pro League : résultats en arrière-plan seulement (niveau des clubs en Coupe d'Europe).
- Modèle v3 : Elo des clubs (échelle ClubElo) + forme aux tirs cadrés et tirs (5 matchs) + volume de buts. Test 2023-2025 : 53,0 % (bookmakers 54,4 %).
- Testés et NON retenus : avantage du terrain par club, profil à l'extérieur, repos, face-à-face, enjeu au classement, corners.
- Favori < 45 % : juste ~4 fois sur 10 -> la page affiche la double chance.
- Règle d'ajustement stricte (leçon Brentford 4-0 Everton) : ≥ 3 titulaires absents, gardien absent, entraîneur limogé < 10 j, équipe B.
- Vérifier pour chaque équipe un changement d'entraîneur depuis le début de saison (leçon Çorum / Burak Yılmaz).
- xG, xGOT, compositions, notes des joueurs : via API-Football, en contexte seulement (pas dans les probabilités) tant qu'il n'y a pas assez d'historique.
- Pas de collecte automatique sur Flashscore / Sofascore / FotMob / FBref (interdite par leurs règles).

### 26/11 — Vitesse du court ajoutée « coûte que coûte » (demande utilisateur)
- Stats des 4 simples de Bologne (agent/data/davis_bologne_stats.csv) : aces 7,8 % (dur 9,1 %, Turin 9,8 %), 1re 69 %, 2e 50 %, BP sauvées 72 %.
- Test exp_vitesse_v2.py : mesurer la vitesse de l'édition EN COURS améliore légèrement (WTA 66,20→66,27 %, ATP stable) ; interactions service/retour × vitesse inutiles.
- Retenu : speed_ratio() mélange édition précédente + semaine en cours, + fichier manuel vitesse_courts.csv. Poids style×vitesse doublé (ATP 0,044→0,088).
- Norrie–Struff : utilisateur Norrie (retour), agent Struff 51,6 %.


### 06/12 — Agent Foot arrêté et supprimé (demande utilisateur)
- Tâche planifiée foot supprimée, GitHub Action API-Football et dossier foot/ retirés du dépôt (restent dans l'historique git), page Agent Foot supprimée.
- Reste à faire par l'utilisateur : supprimer le secret API_FOOTBALL_KEY sur GitHub et, s'il le souhaite, son compte API-Football.
- Les sections Foot ci-dessus sont conservées pour mémoire uniquement.

### 07/12 — Test 5 : 2e balle et retour sur 2e balle (agent/exp_deuxieme_balle.py)
- Variantes testées (entraînement 2012-2022, test 2023+) : ajout 2e balle + retour sur 2e ; détail complet 1re/2e ; détail à la place du global ; duels croisés.
- Résultat : aucune amélioration nette (écarts ≤ 0,2 pt de précision, Brier identique, bruit statistique ±0,45 pt). Modèle inchangé.
- Enseignement : quand on découpe, les poids les plus forts sont la solidité de SA 2e balle et le retour sur la 1re adverse (cohérent avec Bologne), mais l'info est déjà contenue dans service/retour globaux + Elo.
- Utile en revanche pour l'explication des matchs (à afficher dans les raisons plus tard).

### 07/12 — Tests 1, 2, 3, 4, 6 (agent/exp_tests_bologne.py)
- 1 Séries de défaites (brute, « mauvaises », surprise cumulée) : aucun gain, la forme pondérée par l'adversaire suffit. Affichage corrigé : la raison précise si les défaites étaient attendues.
- 2 Domicile : bonus constant suffisant (≈ +0,13 ATP / +0,09 WTA) ; aucune interaction avec l'écart de niveau. Attention : home × Elo est symétrique → fuite (résultat factice +1,7 pt écarté). Pas de Coupe Davis « à domicile » dans l'historique.
- 3 Outsider : pas d'effet ; calibration ATP Coupe Davis favoris 75-85 % : 75 % réel pour 80 % annoncé (n=132, non significatif). WTA : favoris légèrement sous-estimés (réel +2-3 pts) → à surveiller.
- 4 Points importants : corrélation d'une saison à l'autre ≈ +0,03 (BP sauvées/converties au-delà du niveau au service/retour) → pas un trait stable, surtout du hasard. Aucun gain.
- 6 Face-à-face : 1, 2, 3, 5 ans ou aucun → équivalents ; on garde 3 ans. Pauses par tranches (45-90 j, 3-6 mois, > 6 mois) MIEUX que « > 45 j » → ADOPTÉ (Brier ATP 0,2107 → 0,2101).

### 07/12 — Calibration par circuit (demande utilisateur : « WTA favorites sous-estimées, plus de surprises à l'ATP »)
- fit.py apprend un facteur a par circuit : p' = sigmoïde(a × logit(p)), appliqué dans predict.full_model (tous les poids × a).
- ATP a = 0,923 : validé (appris 2023-24, vérifié 2025-26 : Brier 0,21208 → 0,21188 ; favoris > 75 % annoncés 84 %, réels 81 %).
- WTA a = 1,083 : l'effet existe sur 2023+ (favorites > 75 % : 82 % annoncé, 84 % réel en 2025-26) mais varie d'une année à l'autre ; gain non confirmé sur 2025-26 → à vérifier à l'Open d'Australie.
- La précision (bon favori) ne change pas : seules les probabilités sont recalées.

### 07/12 — Onglet « Joueurs » sur la page Agent Tennis
- agent/stats_joueurs.py : % de bons pronos par joueur depuis 2024 (modèle entraîné 2012-2022, hors échantillon), par saison, surface, catégorie, tournoi (noms d'épreuves unifiés), 5 plus grosses erreurs. Sortie agent/data/stats_joueurs.json.
- Publié dans la base de la page, collection `joueurs` (format compact : listes [nom, matchs, %, bilan]) ; onglet « Joueurs » : clic sur un joueur = détail dépliable.
- 10 joueurs pour commencer (Sinner, Alcaraz, Zverev, Djokovic, Cobolli ; Sabalenka, Swiatek, Gauff, Rybakina, Paolini). Moyenne de l'agent depuis 2024 : 66,1 % ATP, 65,9 % WTA.
- Pour ajouter des joueurs : éditer JOUEURS dans stats_joueurs.py, relancer, réécrire les documents `joueurs/<id>`.
- Étendu le 07/12 aux 120 premiers du classement Elo de chaque circuit (240 joueurs). Les données sont dans le fichier agent/page/joueurs.js publié avec la page (index.html + joueurs.js) ; la collection `joueurs` de la base (10 joueurs) ne sert plus que de secours.
- Onglet : recherche, tri (classement Elo, plus / moins prévisibles, matchs), 30 joueurs puis « voir plus ». Moins de 30 matchs = échantillon réduit.
- Mise à jour : relancer stats_joueurs.py puis republier index.html + joueurs.js (publish_files, mode patch). Toujours publier les DEUX fichiers.

### 07/12 — Fiches joueurs : vue « Performances du joueur » (points 1 à 6)
- 1 victoires vs attentes (somme des probabilités), par saison/surface/catégorie/tournoi ; 2 service et retour (11 stats, par surface, vs moyenne du circuit) ;
  3 moments qui comptent (TB, sets décisifs, BP) ; 4 bilan selon le classement de l'adversaire + surprises ; 5 physique (lendemain d'un match long/rapide, premiers tours vs QF+, matchs longs) ; 6 retournements (remontées après 1er set perdu, défaites après 1er set gagné, moyenne ≈ 20 %).
- Tout est filtrable par saison. Données dans page/joueurs.js (~1,8 Mo, ~330 Ko compressé).
- Constats : Cobolli +16 victoires vs attentes depuis 2024 (le plus sous-estimé de l'ATP), 67 % de sets décisifs gagnés, 4-18 contre le top 10 ; Sinner remonte 80 % des matchs après un 1er set perdu (20/25).

### 07/12 — Premier match du tournoi / têtes de série exemptées (question utilisateur)
- exp_premier_match.py : dans 20-23 % des matchs, l'un débute dans le tournoi (souvent tête de série exemptée au 2e tour) et l'autre a déjà joué.
- ATP test 2023+ : celui qui débute gagne 61,5 % pour 63,7 % attendus (≈ −2 pts, léger « rouille du 1er match ») ; WTA : 62,9 % pour 62,0 % → pas d'effet.
- Critère ajouté au modèle : aucun gain global (précision −0,1 pt) → NON adopté. À garder comme contexte ATP (pas d'ajustement automatique).
- Fiches joueurs : « Premiers tours » remplacé par « Premier match du tournoi (exemptés compris) » + « Matchs suivants, avant les quarts ».

### 08/12 — Next Gen ATP Finals (Reggio de Calabre, 9-13/12) : fiches des 8 joueurs avec Challengers
- stats_joueurs.py : AVEC_CHALLENGERS (Landaluce, Kouamé, Sakamoto, Cina, Blanch, Kumstat, Schwärzler, Basile) → matchs Challenger + qualifications depuis 2024, prédits par le même modèle (entraîné sur le circuit principal). Catégories « Challenger », « Qualifications », « Next Gen Finals ».
- Onglet Joueurs : bouton « Next Gen » pour les afficher.
- Vitesse : éditions passées ≈ +1,5-2 pts au service vs dur moyen (format en sets de 4 jeux) ; Reggio jamais mesuré → saisir les stats du 1er jour dans vitesse_courts.csv.
