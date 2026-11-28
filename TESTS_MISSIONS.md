# Tests des missions 2 à 4 : Observatoire Wouri (code MatchemeKeyce)

Tous les résultats attendus ci-dessous ont été obtenus en réel le 28/11/2026 sur le site lancé avec la fiche `MatchemeKeyce`.

## Avant chaque séance de tests

1. **Lancer le site** (PowerShell n° 1, à laisser ouvert) :
   ```powershell
   cd "C:\Users\hp\Desktop\scrapping de données\site_wouri\Librairie_Wouri"
   ..\.venv_site\Scripts\python.exe serveur.py
   ```
   Attendu : `Librairie Wouri (étudiant MatchemeKeyce, version 1) : http://127.0.0.1:8000`
2. **Ouvrir le terminal de VS Code** : menu **Terminal → Nouveau terminal**. L'invite doit finir par `\Mission2>`, sinon :
   ```powershell
   cd "C:\Users\hp\Desktop\scrapping de données\Mission2"
   ```
3. **Vérifier `.env`** : `WOURI_MATRICULE`, `WOURI_COURRIEL`, `WOURI_MOT_DE_PASSE=<mot de passe du site>`, `EOL_API_KEY`.

Pour aller à une ligne : **Ctrl+G**, taper le numéro, **Entrée**. Pour enregistrer : **Ctrl+S**. Pour arrêter un programme : clic dans le terminal, puis **Ctrl+C**. Un programme est terminé quand l'invite `PS …\Mission2>` réapparaît.

---

## MISSION 2 : catalogue (`mission2.py`, `schema_livre.py`, `stats_categorie.py`)

### Test 2.1 : collecte sur 1 page
- **Modifier :** rien (`mission2.py` ligne 29 : `PAGES = 1`).
- **▶ Lancer :** taper `python mission2.py` dans le terminal. Durée : 25 s.
- **✅ Attendu :** `VALIDES : 20 | REJETS : 0 | 21 requêtes | 0 réponses 429` et `reconnu comme : ['MatchemeKeyce']`.

### Test 2.2 : Pydantic rejette un prix faux
- **Modifier :** `mission2.py` ligne 99 : ajouter ` * -1` avant la virgule finale → `"prix": int(re.sub(r"\D", "", prix_texte)) * -1,`, puis **Ctrl+S**.
- **▶ Lancer :** `python mission2.py`
- **✅ Attendu :** 20 lignes `REJET : … → ['prix']`, `VALIDES : 0 | REJETS : 20` ; les raisons sont dans `rejets.log` (clic dans l'explorateur).
- **↩️ Annuler :** retirer ` * -1`, puis **Ctrl+S**.

### Test 2.3 : repartir d'une base vide
- **▶ Lancer :** taper les deux commandes une par une :
  ```powershell
  Remove-Item observatoire.db, livres.jsonl
  python mission2.py
  ```
- **✅ Attendu :** `Base SQLite : 20 livres, 21 contrôles` ; les fichiers réapparaissent dans l'explorateur.

### Test 2.4 : collecte complète et chiffres de la catégorie (obligatoire avant la mission 4)
- **Modifier :** `mission2.py` ligne 29 : `PAGES = 20`, puis **Ctrl+S**.
- **▶ Lancer :** `python mission2.py`. Durée : environ 8 min.
- **✅ Attendu :** `VALIDES : 400 | REJETS : 0 | 420 requêtes | 0 réponses 429` et `Base SQLite : 400 livres, 420 contrôles`.
- **▶ Lancer ensuite :** `python stats_categorie.py` (immédiat, aucune requête).
- **✅ Attendu :**
  ```
  Catégorie : Roman
    Nombre de titres   : 36
    Prix moyen         : 16 938 FCFA
    Ruptures de stock  : 14
    1. Les Voix du Mont Cameroun — note 5/5 — 13500 FCFA
    2. Le Marché de Bafoussam, tome 2 — note 5/5 — 17000 FCFA
    3. Le Pont d'Ebolowa, tome 2 — note 5/5 — 17250 FCFA
    Top 3 identique en SQL : True
  ```

---

## MISSION 3 : espace client et inventaire (`mission3.py`)

### Test 3.1 : exécution normale (navigateur invisible)
- **Modifier :** rien (ligne 27 : `VISIBLE = False`).
- **▶ Lancer :** `python mission3.py`. Durée : 15 s.
- **✅ Attendu :**
  ```
  Connecté. URL : http://127.0.0.1:8000/compte
  Catégorie suivie : Roman | 6 factures
    Facture 2026-9865 : 4 lignes, total affiché 234250 FCFA
    Facture 2026-6937 : 4 lignes, total affiché 82000 FCFA
    Facture 2026-3765 : 5 lignes, total affiché 224500 FCFA
    Facture 2026-2631 : 4 lignes, total affiché 198750 FCFA
    Facture 2026-5123 : 4 lignes, total affiché 123000 FCFA
    Facture 2026-6055 : 5 lignes, total affiché 152500 FCFA
  Inventaire : requête interne http://127.0.0.1:8000/dsi/api/inventaire → 6 composants
    Journal incident-2026-11-03.log : 32286 lignes
  RÉSUMÉ : catégorie Roman | 6 factures | 26 lignes | 6 composants | 9 jetons notés
  ```
  Le nombre de lignes de `mes-acces.log` augmente à chaque exécution : c'est normal, c'est ton propre trafic.
- **Vérifier :** dans l'explorateur, les dossiers `factures` (6 PDF) et `journaux` (2 fichiers), et le fichier `inventaire.json`.

### Test 3.2 : voir le navigateur travailler
- **Modifier :** ligne 27 : `VISIBLE = True`, puis **Ctrl+S**.
- **▶ Lancer :** `python mission3.py`. Une fenêtre Chrome s'ouvre ; ne touche pas la souris.
- **✅ Attendu :** remplissage du formulaire de connexion, page « Mon compte », puis ouverture de l'inventaire (le tableau apparaît après « Chargement… »), et fermeture. Même résumé que le test 3.1.
- **↩️ Annuler :** remettre `VISIBLE = False`.

### Test 3.3 : contrôler les données en SQL
- **▶ Lancer :**
  ```powershell
  python -c "import sqlite3; c=sqlite3.connect('observatoire.db'); print(c.execute('select count(*), sum(total_ligne) from lignes_facture').fetchone()); print(c.execute('select produit, version, exposition from inventaire').fetchall())"
  ```
- **✅ Attendu :** `(26, 1011000)` (26 lignes, somme 1 011 000 FCFA, soit 4 000 de moins que la somme des totaux affichés à cause de la facture 2026-2631) puis les 6 composants : nginx 1.26.3, postgresql 15.13, python 3.12.11, php 7.4.33, redis 6.2.19, wordpress 6.8.2.

---

## MISSION 4 : rapprochement et rapport (`mission4.py`)

**Prérequis :** tests 2.4 (400 livres) et 3.1 faits.

### Test 4.1 : produire le rapport quotidien
- **▶ Lancer :** `python mission4.py`. Durée : environ 10 s (6 appels endoflife.ai le premier jour, 0 ensuite grâce au cache).
- **✅ Attendu :**
  - Catégorie Roman : 36 titres, 16 938 FCFA, 14 ruptures.
  - **3 écarts de prix** :

    | Facture | Ligne | Facturé | Catalogue | Écart |
    |---|---|---|---|---|
    | 2026-5123 | 2 | 15 250 | 14 250 | +1 000 |
    | 2026-6055 | 1 | 25 250 | 25 500 | -250 |
    | 2026-6937 | 1 | 19 000 | 17 500 | +1 500 |

  - **1 total faux** : 2026-2631, total affiché 198 750, somme des lignes 194 750, écart +4 000.
  - **Fin de vie** : 1. PHP 7.4.33 (fin le 28/11/2022) ; 2. nginx 1.26.3 (fin le 23/04/2025) ; 3. Redis 6.2 (fin proche, le 01/04/2027).
  - **Vulnérabilités** : 1 avis remonte (CERTFR-2026-AVI-1630). C'est un **faux positif** (produit Synology qui contient PHP), à commenter.
  - **Trafic** : 102.85.138.94, 30 500 requêtes de 09:38 à 10:59, pic de 408 req/min à 10:46, User-Agent `python-httpx/0.28.1`.
- **Voir le rapport :** cliquer sur `rapport_quotidien.md` dans l'explorateur, puis **Ctrl+Maj+V** (aperçu mis en forme).

### Test 4.2 : effet du seuil d'alerte
- **Modifier :** `mission4.py` ligne 31 : `SEUIL_REQ_MINUTE = 500`, puis **Ctrl+S**.
- **▶ Lancer :** `python mission4.py`
- **✅ Attendu :** section 5 : `Aucune adresse au-dessus du seuil.`, car le pic est de 408. **Leçon :** un seuil mal réglé fait disparaître l'incident.
- **↩️ Annuler :** remettre `60`.

---

## Récapitulatif des réponses aux questions du rapport (section 8 du sujet)

| Question | Où trouver la réponse |
|---|---|
| Q1 : factures en anomalie | test 4.1, section 2 du rapport |
| Q3 : requêtes et réponses 429 | test 2.4 (420 requêtes, 0 réponse 429) + 9 requêtes pour la mission 3 + 6 appels endoflife.ai |
| Q4 : composants en fin de vie et ordre | test 4.1, section 3 du rapport |
| Q6 : dépendances à la structure du site | sélecteurs de `mission2.py` (`article.livre`, `table.infos`, `p.prix`, `aria-label`), de `mission3.py` (libellés du formulaire, `.categorie-suivie`, `table.factures`, URL `/dsi/api/inventaire`), format du texte des PDF |
