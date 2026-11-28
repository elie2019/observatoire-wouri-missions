"""MISSION 4 : RAPPROCHEMENT ET RAPPORT
CE QUE DEMANDE LE SUJET : rapprocher chaque ligne de facture du catalogue par l'ISBN ; lister les écarts de prix et
  les factures dont le total diffère de la somme des lignes ; produire un rapport quotidien d'une page : catégorie
  suivie, écarts de facturation, composants en fin de vie, vulnérabilités critiques, anomalies de trafic.
CE QUE FAIT CE FICHIER : lit observatoire.db (missions 2 et 3) → écarts → appelle endoflife.ai (1 fois/composant/jour,
  cache eol_cache.json) → cherche les avis CERT-FR (base du corrigé IA) → analyse le journal → rapport_quotidien.md.
RÉSULTATS ATTENDUS (code MatchemeKeyce) : Roman 36 titres, prix moyen 16 938 FCFA, 14 ruptures ; 3 écarts de prix
  (2026-5123 l.2 +1 000 ; 2026-6055 l.1 -250 ; 2026-6937 l.1 +1 500) ; 1 total faux (2026-2631 : +4 000) ;
  fin de vie : PHP 7.4, nginx 1.26, Redis 6.2 bientôt ; trafic : 102.85.138.94, 30 500 requêtes, pic 408 req/min.
IMPORTANT : lancer d'abord mission2.py (PAGES = 20) et mission3.py ; .env : EOL_API_KEY (150 requêtes/jour) ;
  section vulnérabilités = correspondance par nom, à vérifier (faux positifs possibles).
Lancer : python mission4.py
"""
import json
import os
import re
import sqlite3
import time
from collections import Counter, defaultdict
from datetime import date
from pathlib import Path

import requests

ICI = Path(__file__).parent
BASE_SQLITE = ICI / "observatoire.db"
BASE_CERTFR = ICI.parent / "Corrige_type_Volet_IA_Claude" / "data" / "observatoire.db"
JOURNAL = ICI / "journaux" / "incident-2026-11-03.log"
CACHE_EOL = ICI / "eol_cache.json"
RAPPORT = ICI / "rapport_quotidien.md"
SEUIL_REQ_MINUTE = 60                         # au-delà : trafic anormal pour un seul client

for ligne in (ICI / ".env").read_text(encoding="utf-8-sig").splitlines():
    if "=" in ligne and not ligne.startswith("#"):
        cle, valeur = ligne.split("=", 1)
        os.environ.setdefault(cle.strip(), valeur.strip())

con = sqlite3.connect(BASE_SQLITE)
con.row_factory = sqlite3.Row
fcfa = lambda n: f"{n:,}".replace(",", " ") + " FCFA"
signe = lambda n: f"{n:+,}".replace(",", " ")  # +1 500 / -2 000

# ---------------------------------------------------------------- 1. rapprochement par ISBN
catalogue = {r["isbn"]: dict(r) for r in con.execute("SELECT * FROM livres")}
ecarts_prix, isbn_inconnus, lignes_fausses = [], [], []
for l in con.execute("SELECT * FROM lignes_facture ORDER BY numero, rang"):
    livre = catalogue.get(l["isbn"])
    if livre is None:
        isbn_inconnus.append(dict(l))
        continue
    if l["prix_unitaire"] != livre["prix"]:
        ecarts_prix.append({**dict(l), "prix_catalogue": livre["prix"], "ecart": l["prix_unitaire"] - livre["prix"]})
    if l["quantite"] * l["prix_unitaire"] != l["total_ligne"]:
        lignes_fausses.append(dict(l))

totaux_faux = [dict(r) for r in con.execute("""
    SELECT f.numero, f.total_affiche, SUM(l.total_ligne) AS somme_lignes, f.total_affiche - SUM(l.total_ligne) AS ecart
    FROM factures f JOIN lignes_facture l ON l.numero = f.numero
    GROUP BY f.numero HAVING f.total_affiche <> SUM(l.total_ligne)""")]

# ---------------------------------------------------------------- 2. catégorie suivie
categorie = con.execute("SELECT valeur FROM compte WHERE cle = 'categorie_suivie'").fetchone()["valeur"]
cat = [dict(r) for r in con.execute("SELECT * FROM livres WHERE categorie = ?", (categorie,))]
top3 = sorted(cat, key=lambda l: (-l["note"], l["prix"]))[:3]

# ---------------------------------------------------------------- 3. fin de vie (endoflife.ai)
PARTIES_VERSION = {"postgresql": 1}           # PostgreSQL : cycle = version majeure (15) ; sinon majeure.mineure


def cycle(produit, version):
    return ".".join(version.split(".")[:PARTIES_VERSION.get(produit, 2)])


cache = json.loads(CACHE_EOL.read_text(encoding="utf-8")) if CACHE_EOL.exists() else {}
session = requests.Session()
session.headers.update({"User-Agent": f"ObservatoireWouri/1.0 (+{os.environ['WOURI_MATRICULE']}; observatoire)",
                        "X-API-Key": os.environ.get("EOL_API_KEY", "")})
inventaire = [dict(r) for r in con.execute("SELECT * FROM inventaire")]
eol, requetes_eol = [], 0
for c in inventaire:
    cle = f"{c['produit']}/{cycle(c['produit'], c['version'])}"
    if cache.get(cle, {}).get("jour") != date.today().isoformat():     # 1 appel par composant et par jour
        r = session.get(f"https://api.endoflife.ai/v1/status/{cle}", timeout=15)
        requetes_eol += 1
        cache[cle] = {"jour": date.today().isoformat(), "statut_http": r.status_code,
                      "donnees": r.json() if r.ok else None,
                      "quota_restant": r.headers.get("X-RateLimit-Remaining")}
        time.sleep(1)
    d = cache[cle]["donnees"] or {}
    eol.append({**c, "cycle": cle, "is_eol": d.get("is_eol"), "eol_date": d.get("eol_date"),
                "days_past_eol": d.get("days_past_eol"), "eol_approaching": d.get("eol_approaching"),
                "latest_release": d.get("latest_release"), "statut_http": cache[cle]["statut_http"]})
CACHE_EOL.write_text(json.dumps(cache, ensure_ascii=False, indent=2), encoding="utf-8")
# Plan de mise à jour : d'abord exposé à Internet ET en fin de vie, puis fin de vie la plus ancienne
plan = sorted([e for e in eol if e["is_eol"] or e["eol_approaching"]],
              key=lambda e: (not e["is_eol"], e["exposition"] != "Internet", -(e["days_past_eol"] or 0)))

# ---------------------------------------------------------------- 4. vulnérabilités (avis CERT-FR)
MOTS = {"nginx": "nginx", "postgresql": "PostgreSQL", "python": "Python", "php": "PHP",
        "redis": "Redis", "wordpress": "WordPress"}
vulns = []
base_certfr = Path(os.environ.get("CERTFR_DB", BASE_CERTFR))   # chemin modifiable dans .env
if base_certfr.exists():
    cf = sqlite3.connect(base_certfr)
    for c in inventaire:
        mot = MOTS.get(c["produit"], c["produit"])
        for ref, titre in cf.execute("""
                SELECT DISTINCT a.reference, a.titre FROM avis a JOIN avis_produit p ON p.reference = a.reference
                WHERE p.produit LIKE ? AND EXISTS (SELECT 1 FROM avis_risque r WHERE r.reference = a.reference
                      AND r.risque = 'Exécution de code arbitraire à distance')""", (f"%{mot}%",)):
            vulns.append({"produit": c["produit"], "serveur": c["serveur"], "exposition": c["exposition"],
                          "reference": ref, "titre": titre})
    cf.close()
vulns.sort(key=lambda v: v["exposition"] != "Internet")       # exposés à Internet d'abord

# ---------------------------------------------------------------- 5. anomalies de trafic (3 novembre)
MOTIF_LOG = re.compile(r'^(\S+) \S+ \S+ \[(\d+/\w+/\d+):(\d+:\d+):\d+ [^\]]+\] "(\S+) (\S+)[^"]*" (\d{3}) \S+ "[^"]*" "([^"]*)"')
par_ip, par_minute, ua_ip = Counter(), defaultdict(Counter), {}
for ligne in JOURNAL.read_text(encoding="utf-8").splitlines():
    m = MOTIF_LOG.match(ligne)
    if m:
        ip, minute, ua = m.group(1), m.group(3), m.group(7)
        par_ip[ip] += 1
        par_minute[ip][minute] += 1
        ua_ip[ip] = ua
total_req = sum(par_ip.values())
anomalies = []
for ip, n in par_ip.most_common():
    minute, pic = par_minute[ip].most_common(1)[0]
    if pic > SEUIL_REQ_MINUTE:
        heures = sorted(par_minute[ip])
        anomalies.append({"ip": ip, "requetes": n, "pic": pic, "minute_pic": minute,
                          "debut": heures[0], "fin": heures[-1], "ua": ua_ip[ip]})

# ---------------------------------------------------------------- 6. rapport d'une page
L = [f"# Observatoire Wouri : rapport du {date.today():%d/%m/%Y}", ""]
L += [f"## 1. Catégorie suivie : {categorie}",
      f"{len(cat)} titres · prix moyen {fcfa(round(sum(l['prix'] for l in cat) / len(cat)))} · "
      f"{sum(1 for l in cat if l['stock'] == 0)} en rupture de stock · top 3 : "
      + " ; ".join(f"{l['titre']} ({l['note']}/5, {fcfa(l['prix'])})" for l in top3), ""]
L += ["## 2. Écarts de facturation",
      f"{len(ecarts_prix)} ligne(s) au prix différent du catalogue, {len(totaux_faux)} facture(s) au total faux, "
      f"{len(isbn_inconnus)} ISBN inconnu(s)."]
if ecarts_prix:
    L += ["", "| Facture | Ligne | ISBN | Titre | Facturé | Catalogue | Écart |", "|---|---|---|---|---|---|---|"]
    L += [f"| {e['numero']} | {e['rang']} | {e['isbn']} | {e['titre']} | {fcfa(e['prix_unitaire'])} | "
          f"{fcfa(e['prix_catalogue'])} | {signe(e['ecart'])} |" for e in ecarts_prix]
if totaux_faux:
    L += ["", "| Facture | Total affiché | Somme des lignes | Écart |", "|---|---|---|---|"]
    L += [f"| {t['numero']} | {fcfa(t['total_affiche'])} | {fcfa(t['somme_lignes'])} | {signe(t['ecart'])} |"
          for t in totaux_faux]
L += ["", "## 3. Composants en fin de vie (source : endoflife.ai)"]
L += [f"{i}. **{e['libelle']} {e['version']}** ({e['serveur']}, {e['exposition']}) : "
      + (f"fin de support le {e['eol_date']}, dépassée de {e['days_past_eol']} jours" if e["is_eol"]
         else f"fin de support proche ({e['eol_date']})")
      + f" → mettre à jour (dernière version du cycle : {e['latest_release']})" for i, e in enumerate(plan, 1)] \
    or ["Aucun composant en fin de vie."]
L += ["", "## 4. Vulnérabilités critiques (avis CERT-FR, exécution de code à distance)",
      "*Correspondance par nom de produit, sans contrôle de version : chaque avis est à vérifier "
      "(ex. un avis Synology « DSM avec PHP » remonte pour PHP).*"]
L += [f"- {v['produit']} ({v['serveur']}, {v['exposition']}) : {v['reference']}, {v['titre']}" for v in vulns[:8]] \
    or ["Aucun avis CERT-FR récent ne cite les composants de l'inventaire avec ce risque."]
L += ["", "## 5. Anomalies de trafic (journal du 3 novembre)",
      f"{total_req} requêtes, {len(par_ip)} adresses IP. Seuil d'alerte : plus de {SEUIL_REQ_MINUTE} requêtes par minute."]
L += [f"- **{a['ip']}** : {a['requetes']} requêtes de {a['debut']} à {a['fin']}, pic de {a['pic']} req/min à {a['minute_pic']}, "
      f"User-Agent « {a['ua'][:60]} »" for a in anomalies] or ["Aucune adresse au-dessus du seuil."]
RAPPORT.write_text("\n".join(L) + "\n", encoding="utf-8")

print("\n".join(L))
print(f"\n[rapport écrit dans {RAPPORT.name} | appels endoflife.ai aujourd'hui : {requetes_eol}]")
