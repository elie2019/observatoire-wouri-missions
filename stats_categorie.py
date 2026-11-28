"""MISSION 2, ÉTAPE 10 : LES 4 CHIFFRES DE LA CATÉGORIE SUIVIE
CE QUE FAIT CE FICHIER : lit observatoire.db (aucune requête au site) → nombre de titres, prix moyen, ruptures,
  top 3 (meilleure note, à note égale le moins cher), contre-vérifié en SQL.
RÉSULTATS ATTENDUS (code MatchemeKeyce, après mission2.py avec PAGES = 20) : Roman → 36 titres, 16 938 FCFA,
  14 ruptures, top 3 : Les Voix du Mont Cameroun ; Le Marché de Bafoussam, tome 2 ; Le Pont d'Ebolowa, tome 2.
IMPORTANT : ligne CATEGORIE = nom exact affiché sur la page « Mon compte ».
Lancer : python stats_categorie.py
"""
import sqlite3
from pathlib import Path

CATEGORIE = "Roman"            # ta catégorie suivie (page « Mon compte » du site, code MatchemeKeyce)

con = sqlite3.connect(Path(__file__).parent / "observatoire.db")
con.row_factory = sqlite3.Row
cat = [dict(r) for r in con.execute("SELECT * FROM livres WHERE categorie = ?", (CATEGORIE,))]

if not cat:
    raise SystemExit(f"Aucun livre de la catégorie {CATEGORIE!r} dans la base : vérifie l'orthographe.")

nb = len(cat)
prix_moyen = sum(l["prix"] for l in cat) / nb
ruptures = sum(1 for l in cat if l["stock"] == 0)
top3 = sorted(cat, key=lambda l: (-l["note"], l["prix"]))[:3]        # meilleure note d'abord, puis moins cher

print(f"Catégorie : {CATEGORIE}")
print(f"  Nombre de titres   : {nb}")
print(f"  Prix moyen         : {prix_moyen:,.0f} FCFA".replace(",", " "))
print(f"  Ruptures de stock  : {ruptures}")
print("  Top 3 (Python)     :")
for i, l in enumerate(top3, 1):
    print(f"    {i}. {l['titre']} — note {l['note']}/5 — {l['prix']} FCFA")

# Contre-vérification : le même top 3 calculé par SQL doit être identique
sql = con.execute("SELECT titre FROM livres WHERE categorie = ? ORDER BY note DESC, prix ASC LIMIT 3",
                  (CATEGORIE,)).fetchall()
print("  Top 3 identique en SQL :", [r["titre"] for r in sql] == [l["titre"] for l in top3])
