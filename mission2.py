"""MISSION 2 : CATALOGUE
CE QUE DEMANDE LE SUJET : collecter les 20 pages du catalogue en suivant la pagination, puis les fiches des livres ;
  valider chaque livre (Pydantic), journaliser les rejets ; stocker en JSON Lines + SQLite avec date de collecte
  et jeton de contrôle ; pour la catégorie suivie : nb de titres, prix moyen, ruptures, top 3 (note puis moins cher).
CE QUE FAIT CE FICHIER : pages → liens des fiches → fiches (ISBN, auteur, catégorie, prix, stock) → Livre (schema_livre.py)
  → livres.jsonl + observatoire.db (tables livres, controles). Les 4 chiffres : stats_categorie.py.
RÉSULTATS ATTENDUS (code MatchemeKeyce) : PAGES = 1 → 20 livres, 21 requêtes ; PAGES = 20 → 400 livres, 420 requêtes,
  0 rejet, 0 réponse 429, 420 contrôles, reconnu comme MatchemeKeyce. Durée : ~8 min (1 requête/s).
IMPORTANT : site lancé ; .env rempli (matricule, courriel) ; ne jamais retirer la pause de 1 s (Crawl-delay).
Lancer : python mission2.py
"""
import json
import logging
import os
import re
import sqlite3
import time
from datetime import date, datetime
from pathlib import Path
from urllib.parse import urljoin, urlparse

import requests
from bs4 import BeautifulSoup
from pydantic import ValidationError

from schema_livre import Livre

# ---------------------------------------------------------------- réglages
PAGES = 1                                     # TEST : 1 page. Collecte complète : 20
BASE = "http://127.0.0.1:8000"
ICI = Path(__file__).parent
FICHIER_JSONL = ICI / "livres.jsonl"
BASE_SQLITE = ICI / "observatoire.db"
logging.basicConfig(filename=ICI / "rejets.log", level=logging.WARNING, encoding="utf-8",
                    format="%(asctime)s %(message)s")

for ligne in (ICI / ".env").read_text(encoding="utf-8-sig").splitlines():  # -sig : ignore le BOM
    if "=" in ligne and not ligne.startswith("#"):
        cle, valeur = ligne.split("=", 1)
        os.environ.setdefault(cle.strip(), valeur.strip())

MATRICULE = os.environ["WOURI_MATRICULE"]
COURRIEL = os.environ["WOURI_COURRIEL"]

session = requests.Session()
session.headers["User-Agent"] = f"ObservatoireWouri/1.0 (+{MATRICULE}; {COURRIEL})"

controles = []                                # (chemin, jeton, jour) de chaque page visitée
compteur = {"requetes": 0, "429": 0}


# ---------------------------------------------------------------- étape 6 : une requête polie
def telecharger(url):
    """Télécharge une page en respectant le site : pause de 1 s, gestion du 429."""
    for essai in range(1, 5):                 # 4 essais au maximum
        time.sleep(1)                         # Crawl-delay : 1 seconde avant chaque requête
        r = session.get(url, timeout=10)
        compteur["requetes"] += 1
        if r.status_code == 429:              # « trop de requêtes » : on attend ce que dit le site
            compteur["429"] += 1
            attente = int(r.headers.get("Retry-After", "5"))
            print(f"   429 reçu, attente {attente} s (essai {essai})")
            time.sleep(attente)
            continue
        r.raise_for_status()                  # 404, 500… → erreur visible
        soup = BeautifulSoup(r.text, "html.parser")
        noter_jeton(url, soup)                # étape 5 : on garde le jeton de CHAQUE page
        return soup
    raise RuntimeError(f"Échec après 4 essais : {url}")


# ---------------------------------------------------------------- étape 5 : le jeton de contrôle
def noter_jeton(url, soup):
    meta = soup.select_one('meta[name="wouri-controle"]')
    if meta is None:
        print("   ATTENTION : pas de jeton sur", url)
        return None
    chemin = urlparse(url).path
    if urlparse(url).query:
        chemin += "?" + urlparse(url).query
    controles.append({"chemin": chemin, "jeton": meta["content"],
                      "jour": date.today().isoformat(), "reconnu": meta["data-matricule"]})
    return meta["content"]


# ---------------------------------------------------------------- étape 4 : lire une fiche livre
def lire_fiche(url_fiche):
    fiche = telecharger(url_fiche)
    infos = {}
    for tr in fiche.select("table.infos tr"):
        infos[tr.th.get_text(strip=True)] = tr.td.get_text(strip=True)
    prix_texte = fiche.select_one("p.prix").get_text(strip=True)
    m = re.search(r"(\d+)", infos.get("Disponibilité", ""))
    return {
        "isbn": infos.get("ISBN"),
        "auteur": infos.get("Auteur"),
        "categorie": infos.get("Catégorie"),
        "parution": infos.get("Parution", "").replace("Publié le", "").strip(),
        "prix": int(re.sub(r"\D", "", prix_texte)),
        "stock": int(m.group(1)) if m else 0,
        "jeton": controles[-1]["jeton"],      # le jeton de la fiche qu'on vient de lire
    }


# ---------------------------------------------------------------- étape 8 : stockage
def stocker(valides):
    with open(FICHIER_JSONL, "w", encoding="utf-8") as f:               # JSON Lines : 1 livre par ligne
        for l in valides:
            f.write(json.dumps(l, ensure_ascii=False) + "\n")
    con = sqlite3.connect(BASE_SQLITE)
    con.executescript("""
        CREATE TABLE IF NOT EXISTS livres (isbn TEXT PRIMARY KEY, titre TEXT, auteur TEXT, categorie TEXT,
            parution TEXT, prix INTEGER, note INTEGER, stock INTEGER, url TEXT, jeton TEXT, collecte_le TEXT);
        CREATE TABLE IF NOT EXISTS controles (chemin TEXT, jeton TEXT, jour TEXT, PRIMARY KEY (chemin, jour));
    """)
    with con:
        con.executemany("""INSERT OR REPLACE INTO livres VALUES
            (:isbn,:titre,:auteur,:categorie,:parution,:prix,:note,:stock,:url,:jeton,:collecte_le)""", valides)
        con.executemany("INSERT OR REPLACE INTO controles VALUES (:chemin,:jeton,:jour)", controles)
    nb_livres = con.execute("SELECT COUNT(*) FROM livres").fetchone()[0]
    nb_ctrl = con.execute("SELECT COUNT(*) FROM controles").fetchone()[0]
    con.close()
    return nb_livres, nb_ctrl


# ---------------------------------------------------------------- étapes 3 + 7 : boucle principale
valides, rejets = [], 0
for page in range(1, PAGES + 1):
    url = f"{BASE}/catalogue/page-{page}.html"
    soup = telecharger(url)
    for carte in soup.select("article.livre"):
        url_fiche = urljoin(url, carte.select_one("h3 a")["href"])
        brut = {
            "titre": carte.select_one("h3 a").get_text(strip=True),
            "note": int(re.search(r"\d", carte.select_one("p.note")["aria-label"]).group()),
            "url": url_fiche,
            "collecte_le": datetime.now().isoformat(timespec="seconds"),
        }
        brut.update(lire_fiche(url_fiche))
        try:
            livre = Livre(**brut)                                          # étape 7 : validation
        except ValidationError as e:
            rejets += 1
            logging.warning("REJET %s : %s", brut.get("url"), e.errors())   # on note la raison
            print(f"   REJET : {brut['titre']} → {[x['loc'][0] for x in e.errors()]}")
            continue
        d = json.loads(livre.json())                                       # types → JSON (dates ISO)
        valides.append(d)
        print(f"{len(valides):3} | {d['isbn']} | {d['titre'][:28]:28} | {d['categorie']:12} | "
              f"{d['prix']:>6} | note {d['note']} | stock {d['stock']}")

nb_livres, nb_ctrl = stocker(valides)
print(f"\nVALIDES : {len(valides)} | REJETS : {rejets} | {compteur['requetes']} requêtes | {compteur['429']} réponses 429")
print(f"Base SQLite : {nb_livres} livres, {nb_ctrl} contrôles | reconnu comme : {sorted({c['reconnu'] for c in controles})}")
