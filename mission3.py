"""MISSION 3 : ESPACE CLIENT ET INVENTAIRE
CE QUE DEMANDE LE SUJET : se connecter avec Playwright ; relever la catégorie suivie et la liste des factures ;
  télécharger les factures et en extraire les lignes (ISBN, titre, quantité, prix unitaire, total) et le total affiché ;
  récupérer l'inventaire (page rendue en JavaScript : identifier la requête qui fournit les données, justifier) ;
  télécharger le journal du 3 novembre et le journal de vos accès.
CE QUE FAIT CE FICHIER : 1. connexion (formulaire) → 2. catégorie + factures → 3. PDF dans factures/, lus avec pypdf
  → 4. inventaire : capture de la réponse JSON de /dsi/api/inventaire (la requête que fait le JavaScript de la page)
  → 5. journaux dans journaux/ → tables compte, factures, lignes_facture, inventaire, controles + inventaire.json.
RÉSULTATS ATTENDUS (code MatchemeKeyce) : catégorie Roman ; 6 factures ; 26 lignes ; 6 composants ;
  journal du 3/11 : 32 286 lignes ; 9 jetons notés. Durée : ~15 s.
IMPORTANT : site lancé avec ..\\.venv_site (sinon les PDF renvoient 500) ; .env : matricule + mot de passe <mot de passe du site> ;
  Chrome installé (Chromium de Playwright bloqué sur ce poste) ; /compte et /dsi/ sont interdits aux robots par
  robots.txt : accès justifié par le compte fourni pour la mission ; session.json ne doit jamais être publié.
Lancer : python mission3.py            (VISIBLE = True : fenêtre Chrome visible et ralentie)
"""
import json
import os
import re
import sqlite3
from datetime import date, datetime
from pathlib import Path

from playwright.sync_api import sync_playwright
from pypdf import PdfReader

# ---------------------------------------------------------------- réglages
VISIBLE = False                               # True : fenêtre Chrome visible et ralentie (démonstration)
BASE = "http://127.0.0.1:8000"
ICI = Path(__file__).parent
DOSSIER_FACTURES = ICI / "factures"
DOSSIER_JOURNAUX = ICI / "journaux"
BASE_SQLITE = ICI / "observatoire.db"

for ligne in (ICI / ".env").read_text(encoding="utf-8-sig").splitlines():
    if "=" in ligne and not ligne.startswith("#"):
        cle, valeur = ligne.split("=", 1)
        os.environ.setdefault(cle.strip(), valeur.strip())

MATRICULE = os.environ["WOURI_MATRICULE"]
MOT_DE_PASSE = os.environ["WOURI_MOT_DE_PASSE"]
COURRIEL = os.environ["WOURI_COURRIEL"]
USER_AGENT = f"ObservatoireWouri/1.0 (+{MATRICULE}; {COURRIEL})"
JOUR = date.today().isoformat()
MAINTENANT = datetime.now().isoformat(timespec="seconds")
controles = []


def pause(page):
    page.wait_for_timeout(1000)               # Crawl-delay : 1 s entre deux requêtes


def jeton_page(page):
    """Jeton de contrôle de la page affichée (balise <meta name="wouri-controle">)."""
    return page.locator('meta[name="wouri-controle"]').get_attribute("content")


def noter(chemin, jeton):
    controles.append({"chemin": chemin, "jeton": jeton, "jour": JOUR})


# ---------------------------------------------------------------- étape 3 : lire une facture PDF
MOTIF_ISBN = re.compile(r"^97[89]-[\d-]{13}$")


def montant(texte):
    return int(re.sub(r"\D", "", texte))      # "19 000 FCFA" → 19000


def lire_facture(chemin_pdf, numero):
    """Le PDF donne une cellule par ligne de texte : ISBN, titre, quantité, prix unitaire, total."""
    texte = "\n".join(p.extract_text() for p in PdfReader(chemin_pdf).pages)
    lignes_txt = [l.strip() for l in texte.splitlines() if l.strip()]
    lignes = []
    for i, l in enumerate(lignes_txt):
        if MOTIF_ISBN.match(l):                                   # début d'une ligne de facture
            isbn, titre, qte, pu, total = lignes_txt[i:i + 5]
            lignes.append({"numero": numero, "rang": len(lignes) + 1, "isbn": isbn, "titre": titre,
                           "quantite": int(qte), "prix_unitaire": montant(pu), "total_ligne": montant(total)})
    total_affiche = montant(re.search(r"Total TTC\s*:\s*([\d\s]+FCFA)", texte).group(1))
    jeton = re.search(r"Contrôle\s*:\s*(\w+)", texte).group(1)
    return lignes, total_affiche, jeton


# ---------------------------------------------------------------- programme principal
with sync_playwright() as p:
    navigateur = p.chromium.launch(channel="chrome", headless=not VISIBLE, slow_mo=400 if VISIBLE else 0)
    contexte = navigateur.new_context(user_agent=USER_AGENT)
    page = contexte.new_page()

    # 1. Connexion ------------------------------------------------------------------------------
    page.goto(f"{BASE}/connexion")
    page.get_by_label("Matricule").fill(MATRICULE)
    page.get_by_label("Mot de passe").fill(MOT_DE_PASSE)
    pause(page)
    page.get_by_role("button", name="Se connecter").click()
    page.wait_for_url(f"{BASE}/compte")                           # on ATTEND un événement, pas un délai fixe
    contexte.storage_state(path=ICI / "session.json")             # session réutilisable (jamais versionnée)
    noter("/compte", jeton_page(page))
    print("Connecté. URL :", page.url)

    # 2. Catégorie suivie + liste des factures --------------------------------------------------
    categorie = page.locator(".categorie-suivie").inner_text().strip()
    factures = []
    for tr in page.locator("table.factures tr").all()[1:]:       # [1:] : on saute la ligne d'en-tête
        cellules = [c.inner_text().strip() for c in tr.locator("td").all()]
        factures.append({"numero": cellules[0], "date": cellules[1], "total_liste": montant(cellules[2]),
                         "url": tr.locator("a").get_attribute("href")})
    print(f"Catégorie suivie : {categorie} | {len(factures)} factures")

    # 3. Téléchargement et lecture des factures --------------------------------------------------
    DOSSIER_FACTURES.mkdir(exist_ok=True)
    toutes_lignes = []
    for f in factures:
        pause(page)
        reponse = contexte.request.get(BASE + f["url"])           # même session (cookies) que le navigateur
        assert reponse.ok, f"facture {f['numero']} : statut {reponse.status}"
        chemin_pdf = DOSSIER_FACTURES / f"{f['numero']}.pdf"
        chemin_pdf.write_bytes(reponse.body())
        lignes, f["total_affiche"], f["jeton"] = lire_facture(chemin_pdf, f["numero"])
        noter(f["url"], f["jeton"])
        toutes_lignes += lignes
        print(f"  Facture {f['numero']} : {len(lignes)} lignes, total affiché {f['total_affiche']} FCFA")

    # 4. Inventaire : la page est remplie par JavaScript ------------------------------------------
    #    On ouvre la page ET on capture la réponse de la requête interne qui apporte les données.
    pause(page)
    with page.expect_response(lambda r: "/dsi/api/inventaire" in r.url) as attente:
        page.goto(f"{BASE}/dsi/inventaire")
    api = attente.value
    donnees = api.json()
    noter("/dsi/inventaire", jeton_page(page))
    noter("/dsi/api/inventaire", donnees["controle"])
    inventaire = donnees["composants"]
    print(f"Inventaire : requête interne {api.url} → {len(inventaire)} composants")

    # 5. Journaux ----------------------------------------------------------------------------------
    DOSSIER_JOURNAUX.mkdir(exist_ok=True)
    for chemin, nom in (("/dsi/journaux/incident-2026-11-03.log", "incident-2026-11-03.log"),
                        ("/dsi/journaux/mes-acces.log", "mes-acces.log")):
        pause(page)
        r = contexte.request.get(BASE + chemin)
        assert r.ok, f"{chemin} : statut {r.status}"
        (DOSSIER_JOURNAUX / nom).write_bytes(r.body())
        print(f"  Journal {nom} : {len(r.text().splitlines())} lignes")

    if VISIBLE:
        page.wait_for_timeout(3000)
    navigateur.close()

# ---------------------------------------------------------------- stockage SQLite + JSON
con = sqlite3.connect(BASE_SQLITE)
con.executescript("""
    CREATE TABLE IF NOT EXISTS compte (cle TEXT PRIMARY KEY, valeur TEXT, collecte_le TEXT);
    CREATE TABLE IF NOT EXISTS factures (numero TEXT PRIMARY KEY, date TEXT, total_affiche INTEGER,
        total_liste INTEGER, jeton TEXT, collecte_le TEXT);
    CREATE TABLE IF NOT EXISTS lignes_facture (numero TEXT, rang INTEGER, isbn TEXT, titre TEXT, quantite INTEGER,
        prix_unitaire INTEGER, total_ligne INTEGER, PRIMARY KEY (numero, rang));
    CREATE TABLE IF NOT EXISTS inventaire (produit TEXT, libelle TEXT, version TEXT, serveur TEXT, exposition TEXT,
        collecte_le TEXT, PRIMARY KEY (produit, serveur));
    CREATE TABLE IF NOT EXISTS controles (chemin TEXT, jeton TEXT, jour TEXT, PRIMARY KEY (chemin, jour));
""")
for d in factures + inventaire:
    d["collecte_le"] = MAINTENANT                                 # date de collecte sur chaque donnée
with con:
    con.execute("INSERT OR REPLACE INTO compte VALUES ('categorie_suivie', ?, ?)", (categorie, MAINTENANT))
    con.executemany("INSERT OR REPLACE INTO factures VALUES "
                    "(:numero,:date,:total_affiche,:total_liste,:jeton,:collecte_le)", factures)
    con.execute("DELETE FROM lignes_facture")                     # relance : pas de lignes en double
    con.executemany("INSERT INTO lignes_facture VALUES "
                    "(:numero,:rang,:isbn,:titre,:quantite,:prix_unitaire,:total_ligne)", toutes_lignes)
    con.execute("DELETE FROM inventaire")
    con.executemany("INSERT INTO inventaire VALUES "
                    "(:produit,:libelle,:version,:serveur,:exposition,:collecte_le)", inventaire)
    con.executemany("INSERT OR REPLACE INTO controles VALUES (:chemin,:jeton,:jour)", controles)
con.close()
(ICI / "inventaire.json").write_text(json.dumps(inventaire, ensure_ascii=False, indent=2), encoding="utf-8")

print(f"\nRÉSUMÉ : catégorie {categorie} | {len(factures)} factures | {len(toutes_lignes)} lignes | "
      f"{len(inventaire)} composants | {len(controles)} jetons notés")
